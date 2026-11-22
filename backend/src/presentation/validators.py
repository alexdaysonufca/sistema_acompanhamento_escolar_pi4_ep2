"""
Módulo centralizado de validação de entradas e padronização de erros HTTP da API TrAcEs.
Garante verificação de obrigatoriedade, nulidade, tipos, textos vazios, enums,
limites numéricos e recusa de campos extras não permitidos (additionalProperties: false).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from src.domain.models import (
    AccessibilityNeedEntry,
    AccessibilityResourceType,
    Address,
    BloodType,
    DisabilityCategory,
    DisabilityEntry,
    HearingSuboption,
    MobilityAidEntry,
    MobilityAidType,
    VisualSuboption,
)
from src.utils import (
    validar_ano_letivo,
    validar_cep,
    validar_cpf,
    validar_data_iso,
    validar_data_nascimento_iso,
    validar_email,
    validar_horario_hhmm,
    validar_telefone_br,
    validar_uf,
)


@dataclass(frozen=True)
class FieldRule:
    """Regra declarativa de validação para um campo de entrada JSON."""

    field_type: str  # "str", "int", "float", "number", "bool", "list", "dict"
    required: bool = False
    nullable: bool = False
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    choices: Optional[Iterable[Any]] = None
    case_insensitive_choices: bool = False
    allow_empty: bool = False
    custom_validator: Optional[Callable[[Any], Optional[str]]] = None


def validation_error_response(
    message: str = "Dados de entrada inválidos.",
    errors: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Monta payload padronizado de erro HTTP 400."""
    return {
        "error": message,
        "mensagem": message,
        "errors": errors or {},
        "code": 400,
    }


# BE-12: limites de tamanho para textos. Valem para todo campo de texto que não declare o seu,
# conforme o nome do campo; a OpenAPI publica os mesmos valores (`maxLength`).
TEXT_LIMITS = {"name": 120, "title": 150, "justification": 1000, "default": 5000}
_JUSTIFICATION_FIELDS = {"justification", "reason", "cancellation_reason"}
_SHORT_TEXT_FIELDS = {"file_name": 255, "email": 254, "password": 128}


def _is_name_field(field_name: str) -> bool:
    """BE-15: nomes (de pessoas, turmas, tipos de apoio) não têm uso legítimo para < e >."""
    return (field_name == "name" or field_name.endswith("_name")) and field_name != "file_name"


def default_max_length(field_name: str) -> int:
    """Tamanho máximo de um campo de texto conforme o nome (BE-12)."""
    if field_name in _SHORT_TEXT_FIELDS:
        return _SHORT_TEXT_FIELDS[field_name]
    if field_name == "name" or field_name.endswith("_name"):
        return TEXT_LIMITS["name"]
    if field_name == "title" or field_name.endswith("_title"):
        return TEXT_LIMITS["title"]
    if field_name in _JUSTIFICATION_FIELDS:
        return TEXT_LIMITS["justification"]
    return TEXT_LIMITS["default"]


def not_found_response(message: str = "Registro não encontrado.") -> Dict[str, Any]:
    """Monta payload padronizado de erro HTTP 404."""
    return {
        "error": message,
        "mensagem": message,
        "code": 404,
    }


def _check_type(value: Any, expected_type: str) -> bool:
    """Valida tipo Python estrito (rejeitando bool como int/float)."""
    if expected_type == "str":
        return isinstance(value, str)
    if expected_type == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type in ("float", "number"):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "bool":
        return isinstance(value, bool)
    if expected_type == "list":
        return isinstance(value, list)
    if expected_type == "dict":
        return isinstance(value, dict)
    return True


def _type_label(expected_type: str) -> str:
    labels = {
        "str": "texto (string)",
        "int": "número inteiro (integer)",
        "float": "número (number)",
        "number": "número (number)",
        "bool": "booleano (boolean)",
        "list": "lista (array)",
        "dict": "objeto (object)",
    }
    return labels.get(expected_type, expected_type)


def validate_payload(
    data: Any,
    rules: Dict[str, FieldRule],
    *,
    allow_extra: bool = False,
    require_any: bool = False,
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """
    Valida um dicionário JSON contra um conjunto de FieldRule.

    Retorna:
        (dados_normalizados, None) se válido, ou
        (None, payload_erro_400) se houver violações.
    """
    if not isinstance(data, dict):
        return None, validation_error_response(
            "O corpo da requisição deve ser um objeto JSON válido.",
            {"_body": "Envie um objeto JSON válido."},
        )

    errors: Dict[str, str] = {}
    cleaned: Dict[str, Any] = {}

    if not allow_extra:
        extra_keys = sorted(k for k in data.keys() if k not in rules)
        for key in extra_keys:
            errors[key] = f"Campo '{key}' não é permitido nesta operação."

    for field_name, rule in rules.items():
        if field_name not in data:
            if rule.required:
                errors[field_name] = f"O campo '{field_name}' é obrigatório."
            continue

        value = data[field_name]

        if value is None:
            if not rule.nullable:
                errors[field_name] = f"O campo '{field_name}' não pode ser nulo (null)."
            else:
                cleaned[field_name] = None
            continue

        if not _check_type(value, rule.field_type):
            errors[field_name] = (
                f"O campo '{field_name}' deve ser do tipo {_type_label(rule.field_type)}."
            )
            continue

        if rule.field_type == "str":
            stripped = value.strip()
            if not stripped and not rule.allow_empty:
                errors[field_name] = (
                    f"O campo '{field_name}' não pode estar vazio ou conter apenas espaços."
                )
                continue
            if rule.min_length is not None and len(stripped) < rule.min_length:
                errors[field_name] = (
                    f"O campo '{field_name}' deve ter pelo menos {rule.min_length} caractere(s)."
                )
                continue
            max_length = rule.max_length if rule.max_length is not None else default_max_length(field_name)
            if len(stripped) > max_length:
                errors[field_name] = (
                    f"O campo '{field_name}' deve ter no máximo {max_length} caracteres."
                )
                continue
            if _is_name_field(field_name) and ("<" in stripped or ">" in stripped):
                errors[field_name] = (
                    f"O campo '{field_name}' não pode conter os caracteres < ou >."
                )
                continue
            value = stripped

        if rule.field_type in ("int", "float", "number"):
            numeric_val = float(value) if rule.field_type in ("float", "number") else int(value)
            if rule.min_value is not None and numeric_val < rule.min_value:
                errors[field_name] = (
                    f"O campo '{field_name}' deve ser maior ou igual a {rule.min_value}."
                )
                continue
            if rule.max_value is not None and numeric_val > rule.max_value:
                errors[field_name] = (
                    f"O campo '{field_name}' deve ser menor ou igual a {rule.max_value}."
                )
                continue
            value = numeric_val

        if rule.choices is not None:
            allowed = list(rule.choices)
            if rule.case_insensitive_choices and isinstance(value, str):
                allowed_upper = {str(c).upper(): c for c in allowed}
                if value.upper() not in allowed_upper:
                    errors[field_name] = (
                        f"Valor inválido para '{field_name}'. Valores permitidos: {', '.join(map(str, allowed))}."
                    )
                    continue
                value = allowed_upper[value.upper()]
            elif value not in allowed:
                errors[field_name] = (
                    f"Valor inválido para '{field_name}'. Valores permitidos: {', '.join(map(str, allowed))}."
                )
                continue

        if rule.custom_validator is not None:
            custom_err = rule.custom_validator(value)
            if custom_err:
                errors[field_name] = custom_err
                continue

        cleaned[field_name] = value

    if require_any and not cleaned and not errors:
        errors["_body"] = "Informe ao menos um campo válido para atualização."

    if errors:
        return None, validation_error_response(
            "Existem campos inválidos ou ausentes na requisição.",
            errors,
        )

    return cleaned, None


def check_email(value: str) -> Optional[str]:
    """Validador customizado de e-mail para FieldRule."""
    if not validar_email(value):
        return f"E-mail inválido: '{value}'."
    return None


def check_cpf(value: str) -> Optional[str]:
    """Validador customizado de CPF para FieldRule."""
    if not validar_cpf(value):
        return f"CPF inválido: '{value}'."
    return None


def check_academic_year(value: int) -> Optional[str]:
    """Validador customizado de ano letivo para FieldRule."""
    if not validar_ano_letivo(int(value)):
        return f"Ano letivo inválido: '{value}'."
    return None


def check_iso_date(value: str) -> Optional[str]:
    """Valida formato de data ISO-8601 (YYYY-MM-DD)."""
    try:
        date.fromisoformat(value)
        return None
    except ValueError:
        return f"Data inválida '{value}'. Utilize o formato ISO-8601 (YYYY-MM-DD)."


_CLASSROOM_YEAR_RE = re.compile(r"^([1-9]|1[0-2])\s*[ºª°]\s*(Ano|Série)$", re.IGNORECASE)


def check_classroom_year(value: str) -> Optional[str]:
    """BE-13: ano/série da turma no formato "9º Ano" (1º a 12º, "Ano" ou "Série")."""
    if not _CLASSROOM_YEAR_RE.match(value.strip()):
        return "Ano/série inválido. Use o formato \"9º Ano\" ou \"1ª Série\" (número de 1 a 12)."
    return None


def check_single_alpha(value: str) -> Optional[str]:
    """Valida identificador de turma como única letra A-Z."""
    if len(value) != 1 or not value.isalpha():
        return "O identificador da turma deve ser uma única letra (A-Z)."
    return None


def conflict_error_response(message: str) -> Dict[str, Any]:
    """Monta payload padronizado de erro HTTP 409."""
    return {
        "error": message,
        "mensagem": message,
        "code": 409,
    }


def check_cep(value: str) -> Optional[str]:
    """Valida CEP brasileiro com 8 dígitos numéricos."""
    if not validar_cep(value):
        return "CEP inválido. Informe exatamente 8 dígitos numéricos (ex.: 63010-000)."
    return None


def check_uf(value: str) -> Optional[str]:
    """Valida sigla de UF brasileira."""
    if not validar_uf(value):
        return f"UF inválida: '{value}'. Informe uma sigla estadual válida (ex.: CE, SP)."
    return None


def check_birth_date(value: str) -> Optional[str]:
    """Valida data de nascimento ISO-8601 (YYYY-MM-DD) não futura."""
    if not validar_data_nascimento_iso(value):
        return "Data de nascimento inválida. Use YYYY-MM-DD entre 1900-01-01 e a data atual."
    return None


def _age_on(birth: date, today: date) -> int:
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))


def check_student_birth_date(value: str) -> Optional[str]:
    """BE-19: estudante entre 3 e 25 anos na data de hoje."""
    base_error = check_birth_date(value)
    if base_error:
        return base_error
    age = _age_on(date.fromisoformat(value.strip()), date.today())
    if not 3 <= age <= 25:
        return (
            f"Data de nascimento fora da faixa esperada: a idade calculada é {age} anos. "
            "Estudantes devem ter entre 3 e 25 anos; confira o dia, o mês e o ano."
        )
    return None


def check_employee_birth_date(value: str) -> Optional[str]:
    """BE-19: funcionário com 16 anos ou mais."""
    base_error = check_birth_date(value)
    if base_error:
        return base_error
    age = _age_on(date.fromisoformat(value.strip()), date.today())
    if age < 16:
        return (
            f"Data de nascimento fora da faixa esperada: a idade calculada é {age} anos. "
            "Funcionários devem ter 16 anos ou mais; confira o dia, o mês e o ano."
        )
    return None


def validate_address_block(
    raw_address: Any,
    prefix: str = "address",
) -> Tuple[Optional[Address], Dict[str, str]]:
    """Valida bloco completo de endereço residencial e retorna Address ou dicionário de erros."""
    if not isinstance(raw_address, dict):
        return None, {prefix: "O campo 'address' é obrigatório e deve ser um objeto JSON."}

    cleaned, err = validate_payload(
        raw_address,
        {
            "street": FieldRule("str", required=True, min_length=2),
            "number": FieldRule("str", required=True, min_length=1),
            "neighborhood": FieldRule("str", required=True, min_length=2),
            "cep": FieldRule("str", required=True, custom_validator=check_cep),
            "city": FieldRule("str", required=True, min_length=2),
            "state": FieldRule("str", required=True, custom_validator=check_uf),
            "complement": FieldRule("str", required=False, nullable=True, allow_empty=True),
        },
    )
    if err:
        return None, {f"{prefix}.{k}": v for k, v in err["errors"].items()}

    try:
        addr = Address(
            street=cleaned["street"],
            number=cleaned["number"],
            neighborhood=cleaned["neighborhood"],
            cep=cleaned["cep"],
            city=cleaned["city"],
            state=cleaned["state"],
            complement=cleaned.get("complement"),
        )
        return addr, {}
    except ValueError as exc:
        return None, {prefix: str(exc)}


def validate_inclusive_blocks(
    data: Dict[str, Any],
) -> Tuple[
    List[DisabilityEntry],
    List[MobilityAidEntry],
    List[AccessibilityNeedEntry],
    Dict[str, str],
]:
    """Valida listas múltiplas de deficiência, locomoção/órtese/prótese e acessibilidade."""
    errors: Dict[str, str] = {}
    disabilities: List[DisabilityEntry] = []
    mobility_aids: List[MobilityAidEntry] = []
    accessibility_resources: List[AccessibilityNeedEntry] = []

    raw_dis = data.get("disabilities", [])
    if not isinstance(raw_dis, list):
        errors["disabilities"] = "O campo 'disabilities' deve ser uma lista."
    else:
        for idx, item in enumerate(raw_dis):
            c, cerr = validate_payload(
                item,
                {
                    "category": FieldRule(
                        "str",
                        required=True,
                        choices=[c.value for c in DisabilityCategory],
                        case_insensitive_choices=True,
                    ),
                    "suboption": FieldRule("str", required=False, nullable=True, allow_empty=True),
                    "details": FieldRule("str", required=False, nullable=True, allow_empty=True),
                },
            )
            if cerr:
                for k, v in cerr["errors"].items():
                    errors[f"disabilities[{idx}].{k}"] = v
                continue
            try:
                disabilities.append(
                    DisabilityEntry(
                        category=DisabilityCategory(c["category"]),
                        suboption=c.get("suboption"),
                        details=c.get("details"),
                    )
                )
            except ValueError as exc:
                errors[f"disabilities[{idx}]"] = str(exc)

    raw_mob = data.get("mobility_aids", [])
    if not isinstance(raw_mob, list):
        errors["mobility_aids"] = "O campo 'mobility_aids' deve ser uma lista."
    else:
        for idx, item in enumerate(raw_mob):
            c, cerr = validate_payload(
                item,
                {
                    "aid_type": FieldRule(
                        "str",
                        required=True,
                        choices=[m.value for m in MobilityAidType],
                        case_insensitive_choices=True,
                    ),
                    "limb_location": FieldRule("str", required=False, nullable=True, allow_empty=True),
                },
            )
            if cerr:
                for k, v in cerr["errors"].items():
                    errors[f"mobility_aids[{idx}].{k}"] = v
                continue
            try:
                mobility_aids.append(
                    MobilityAidEntry(
                        aid_type=MobilityAidType(c["aid_type"]),
                        limb_location=c.get("limb_location"),
                    )
                )
            except ValueError as exc:
                errors[f"mobility_aids[{idx}]"] = str(exc)

    raw_acc = data.get("accessibility_resources", [])
    if not isinstance(raw_acc, list):
        errors["accessibility_resources"] = "O campo 'accessibility_resources' deve ser uma lista."
    else:
        for idx, item in enumerate(raw_acc):
            c, cerr = validate_payload(
                item,
                {
                    "resource_type": FieldRule(
                        "str",
                        required=True,
                        choices=[a.value for a in AccessibilityResourceType],
                        case_insensitive_choices=True,
                    ),
                    "details": FieldRule("str", required=False, nullable=True, allow_empty=True),
                },
            )
            if cerr:
                for k, v in cerr["errors"].items():
                    errors[f"accessibility_resources[{idx}].{k}"] = v
                continue
            try:
                accessibility_resources.append(
                    AccessibilityNeedEntry(
                        resource_type=AccessibilityResourceType(c["resource_type"]),
                        details=c.get("details"),
                    )
                )
            except ValueError as exc:
                errors[f"accessibility_resources[{idx}]"] = str(exc)

    return disabilities, mobility_aids, accessibility_resources, errors


def validate_medical_report_payload(data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """Valida JSON de upload de laudo/atestado médico."""
    return validate_payload(
        data,
        {
            "file_name": FieldRule("str", required=True, min_length=1, max_length=255),
            "mime_type": FieldRule(
                "str",
                required=True,
                choices=["application/pdf", "image/png", "image/jpeg", "image/jpg"],
                case_insensitive_choices=True,
            ),
            "content_base64": FieldRule("str", required=True, min_length=4),
        },
    )


def check_date_iso(value: str) -> Optional[str]:
    """Valida data no calendário formato YYYY-MM-DD."""
    if not validar_data_iso(value):
        return f"Data inválida '{value}'. Utilize o formato YYYY-MM-DD."
    return None


def check_time_hhmm(value: str) -> Optional[str]:
    """Valida horário 24h no formato HH:MM."""
    if not validar_horario_hhmm(value):
        return f"Horário inválido '{value}'. Utilize o formato HH:MM (ex.: 14:00)."
    return None


def check_phone_br(value: str) -> Optional[str]:
    """Valida telefone/celular brasileiro (DDD + 8 ou 9 dígitos)."""
    if not validar_telefone_br(value):
        return (
            f"Telefone inválido '{value}'. "
            "Informe DDD + número brasileiro válido (ex.: (88) 99999-8888)."
        )
    return None


def get_shared_inclusive_catalog() -> Dict[str, Any]:
    """Retorna catálogos oficiais compartilhados entre Secretaria e RH."""
    return {
        "blood_types": [b.value for b in BloodType],
        "disability_categories": [
            {"code": c.value, "requires_details": c in (DisabilityCategory.FISICA, DisabilityCategory.OUTRAS)}
            for c in DisabilityCategory
        ],
        "visual_suboptions": [v.value for v in VisualSuboption],
        "hearing_suboptions": [h.value for h in HearingSuboption],
        "mobility_aids": [
            {"code": m.value, "requires_limb": m in (MobilityAidType.ORTESE, MobilityAidType.PROTESE)}
            for m in MobilityAidType
        ],
        "accessibility_resources": [
            {"code": a.value, "requires_details": a == AccessibilityResourceType.OUTROS}
            for a in AccessibilityResourceType
        ],
    }
