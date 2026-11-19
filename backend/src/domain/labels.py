"""
Rótulos em português para os códigos internos do domínio (BE-21 / BE-27).

Fonte única para tudo o que chega ao usuário: respostas da API, nomes de turma e documentos
exportados (PEI e relatório anual). Os códigos (`MANHA`, `BAIXA_VISAO`, `PUBLICADO`) continuam
sendo o contrato da API; aqui fica apenas a forma legível.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional

SHIFT_LABELS = {
    "MANHA": "Manhã",
    "TARDE": "Tarde",
    "NOITE": "Noite",
    "INTEGRAL": "Integral",
}

EDUCATION_LEVEL_LABELS = {
    "INFANTIL": "Educação Infantil",
    "FUNDAMENTAL_I": "Fundamental I",
    "FUNDAMENTAL_II": "Fundamental II",
    "MEDIO": "Ensino Médio",
}

DISABILITY_CATEGORY_LABELS = {
    "FISICA": "Deficiência física",
    "VISUAL": "Deficiência visual",
    "SURDEZ": "Surdez / deficiência auditiva",
    "INTELECTUAL": "Deficiência intelectual",
    "TEA": "Transtorno do Espectro Autista (TEA)",
    "SUPERDOTACAO": "Altas habilidades / superdotação",
    "SURDOCEGUEIRA": "Surdocegueira",
    "DEFICIENCIA_MULTIPLA": "Deficiência múltipla",
    "OUTRAS": "Outra condição",
}

DISABILITY_SUBOPTION_LABELS = {
    "CEGUEIRA": "cegueira",
    "BAIXA_VISAO": "baixa visão",
    "VISAO_MONOCULAR": "visão monocular",
    "BILATERAL": "bilateral",
    "UNILATERAL": "unilateral",
}

PEI_STATUS_LABELS = {
    "RASCUNHO": "Rascunho",
    "PUBLICADO": "Publicado",
    "FINALIZADO": "Finalizado",
}

WEEKDAY_LABELS = {
    "SEGUNDA": "Segunda-feira",
    "TERCA": "Terça-feira",
    "QUARTA": "Quarta-feira",
    "QUINTA": "Quinta-feira",
    "SEXTA": "Sexta-feira",
    "SABADO": "Sábado",
    "DOMINGO": "Domingo",
}


def _code(value: Any) -> str:
    raw = getattr(value, "value", value)
    return str(raw or "").strip().upper()


def label(mapping: Mapping[str, str], value: Any, default: str = "Não informado") -> str:
    """Rótulo de um código; devolve o próprio texto quando não for um código conhecido."""
    code = _code(value)
    if not code:
        return default
    return mapping.get(code, str(getattr(value, "value", value)))


def shift_label(value: Any) -> str:
    return label(SHIFT_LABELS, value)


def education_level_label(value: Any) -> str:
    return label(EDUCATION_LEVEL_LABELS, value)


def pei_status_label(value: Any) -> str:
    return label(PEI_STATUS_LABELS, value)


def weekday_label(value: Any) -> str:
    return label(WEEKDAY_LABELS, value)


def classroom_label(year: Any, identifier: Any, shift: Any, level: Optional[Any] = None) -> str:
    """Nome da turma para exibição: "9º Ano A - Manhã" (e o nível, quando informado)."""
    parts = [f"{str(year).strip()} {str(identifier).strip()}".strip(), shift_label(shift)]
    if level is not None:
        parts.append(education_level_label(level))
    return " - ".join(parts)


def disability_label(category: Any, suboption: Any = None) -> str:
    """Ex.: ("VISUAL", "BAIXA_VISAO") -> "Deficiência visual — baixa visão"."""
    text = label(DISABILITY_CATEGORY_LABELS, category)
    sub = _code(suboption)
    if sub:
        text = f"{text} — {DISABILITY_SUBOPTION_LABELS.get(sub, str(suboption))}"
    return text


def disabilities_label(items: Iterable[Mapping[str, Any]], default: str = "Não informado") -> str:
    labels = [disability_label(item.get("category"), item.get("suboption")) for item in items or []]
    return "; ".join(labels) if labels else default


# ─── BE-23: rótulos dos catálogos (/api/secretaria/catalog, /api/rh/catalog, /api/aee/catalog) ───
# Mesmos textos de frontend/src/features/shared/formatLabels.ts.
CATALOG_LABELS = {
    "blood_types": {
        "A+": "A+", "A-": "A-", "B+": "B+", "B-": "B-", "AB+": "AB+", "AB-": "AB-", "O+": "O+", "O-": "O-",
        "NAO_INFORMADO": "Não sabe informar",
    },
    "disability_categories": {
        "FISICA": "Física", "VISUAL": "Visual", "SURDEZ": "Surdez / Perda Auditiva",
        "INTELECTUAL": "Intelectual", "TEA": "Transtorno do Espectro Autista (TEA)",
        "SUPERDOTACAO": "Superdotação / Altas Habilidades", "SURDOCEGUEIRA": "Surdocegueira",
        "DEFICIENCIA_MULTIPLA": "Deficiência Múltipla", "OUTRAS": "Outras",
    },
    "visual_suboptions": {"CEGUEIRA": "Cegueira", "BAIXA_VISAO": "Baixa visão", "VISAO_MONOCULAR": "Visão monocular"},
    "hearing_suboptions": {"BILATERAL": "Perda auditiva bilateral", "UNILATERAL": "Perda auditiva unilateral"},
    "mobility_aids": {
        "CADEIRA_RODAS": "Cadeira de rodas", "MULETA": "Muleta", "ANDADOR": "Andador",
        "ORTESE": "Órtese (especificar membro)", "PROTESE": "Prótese (especificar membro)",
    },
    "accessibility_resources": {
        "TEXTO_AMPLIADO": "Texto ampliado", "TEXTO_BRAILE": "Texto em braile", "LEDOR": "Ledor(a)",
        "TRANSCRITOR": "Transcritor(a)", "INTERPRETE_LIBRAS": "Intérprete de Libras", "CUIDADOR": "Cuidador(a)",
        "TECNOLOGIAS_ASSISTIVAS": "Tecnologias assistivas", "ADAPTACAO_ESPACOS": "Adaptação de espaços",
        "OUTROS": "Outros (especificar)",
    },
    "learning_needs": {
        "DISLEXIA": "Dislexia", "TDAH": "TDAH", "DISCALCULIA": "Discalculia", "DISGRAFIA": "Disgrafia",
        "TPA": "TPA (Processamento Auditivo)", "OUTRAS": "Outras",
    },
    "guardian_roles": {
        "MAE": "Mãe", "PAI": "Pai", "RESPONSAVEL_LEGAL": "Responsável Legal",
        "RESPONSAVEL_FINANCEIRO": "Responsável Financeiro",
    },
    "emergency_contact_relationships": {
        "PAI": "Pai", "MAE": "Mãe", "AVO": "Avô / Avó", "IRMAO_IRMA": "Irmão / Irmã", "TIO_TIA": "Tio / Tia",
        "RESPONSAVEL_LEGAL": "Responsável Legal", "OUTRO": "Outro",
    },
    "roles": {
        "PROFESSOR": "Professor(a)", "SECRETARIO": "Secretário(a)", "PSICOLOGO": "Psicólogo(a)",
        "PEDAGOGO": "Pedagogo(a)", "CUIDADOR": "Cuidador(a)", "INTERPRETE_LIBRAS": "Intérprete de Libras",
        "TRANSCRITOR": "Transcritor(a)", "AUDIODESCRITOR": "Audiodescritor(a)", "LEDOR": "Ledor(a)",
        "ASSISTENTE_SOCIAL": "Assistente Social", "TECNICO_INFORMATICA": "Técnico de Informática",
        "TECNICO_LABORATORIO": "Técnico de Laboratório", "SERVENTE": "Servente", "FAXINEIRO": "Faxineiro(a)",
        "COPEIRO": "Copeiro(a)", "ZELADOR": "Zelador(a)", "COZINHEIRO": "Cozinheiro(a)",
        "FUNCIONARIO_LIMPEZA": "Funcionário(a) de Limpeza", "SEGURANCA": "Segurança",
        "TECNICO_SOM": "Técnico de Som", "COORDENADOR": "Coordenador(a)", "DIRETOR": "Diretor(a)",
        "SUPERVISOR_PEDAGOGICO": "Supervisor(a) Pedagógico(a)", "CONTADOR": "Contador(a)",
        "OUTROS": "Outros (especificar)",
    },
    "sectors": {
        "GERAL": "Direção / Coordenação Geral", "PEDAGOGICO": "Pedagógico", "ADMINISTRATIVO": "Administrativo",
        "FINANCEIRO": "Financeiro", "EDUCACAO_ESPECIAL": "Educação Especial / Inclusiva",
        "INFANTIL": "Educação Infantil", "FUNDAMENTAL_I": "Ensino Fundamental I",
        "FUNDAMENTAL_II": "Ensino Fundamental II", "MEDIO": "Ensino Médio",
    },
    "employment_links": {
        "EFETIVO": "Efetivo", "ESTAGIO_REMUNERADO": "Estágio remunerado",
        "ESTAGIO_NAO_REMUNERADO": "Estágio não remunerado", "VOLUNTARIO": "Voluntário",
    },
    "contract_types": {
        "CLT": "CLT", "TERCEIRIZADO_HORA": "Terceirizado por hora", "TERCEIRIZADO_POSTO": "Terceirizado por posto",
    },
    "support_categories": {
        "ATENDIMENTO_INDIVIDUAL": "Atendimento Individual", "ATENDIMENTO_GRUPO": "Atendimento em Grupo",
        "SALA_RECURSOS": "Sala de Recursos Multifuncionais (SRM)", "INTERPRETE_LIBRAS": "Intérprete de Libras",
        "TECNOLOGIA_ASSISTIVA": "Tecnologia Assistiva", "ADAPTACAO_MATERIAL": "Adaptação de Material Didático",
        "ARTICULACAO_FAMILIA": "Articulação com a Família", "ORIENTACAO_DOCENTE": "Orientação a Professores",
        "OUTRO": "Outro",
    },
    "weekdays": WEEKDAY_LABELS,
    "shifts": SHIFT_LABELS,
    "service_request_types": {
        "REUNIAO": "Reunião com Equipe AEE", "ATENDIMENTO_ALUNO": "Atendimento ao Aluno",
        "INTERPRETE_LIBRAS": "Pedido de Intérprete de Libras",
        "APOIO_ESCOLAR": "Solicitação de Ledor / Transcritor / Cuidador",
        "ADAPTACAO_MATERIAL": "Acessibilização de Material Didático",
        "OUTRO_PROFISSIONAL": "Outros Profissionais / Especialistas",
    },
    "appointment_statuses": {
        "PENDENTE": "Pendente", "CONFIRMADO": "Confirmado", "CONCLUIDO": "Concluído", "CANCELADO": "Cancelado",
    },
    "aee_statuses": {"ATIVO": "Ativo no AEE", "CONCLUIDO": "Concluído / Alta", "SUSPENSO": "Suspenso temporariamente"},
    "requester_roles": {
        "AEE_TEACHER": "Equipe do AEE", "TEACHER": "Docente", "PARENT": "Responsável", "STUDENT": "Estudante",
    },
    "pei_statuses": PEI_STATUS_LABELS,
    "pei_opinions": {
        "PERMANENCIA_AEE": "Permanência no AEE no próximo período",
        "ADAPTACOES_CONTINUAS": "Manutenção de adaptações curriculares contínuas",
        "ALTA_COM_ACOMPANHAMENTO": "Alta do AEE com acompanhamento preventivo",
        "REAVALIACAO": "Reavaliação multidisciplinar recomendada",
    },
}


def label_catalog(catalog: dict) -> dict:
    """
    BE-23: acrescenta rótulos em português ao catálogo sem mudar o contrato existente:
    itens objeto `{code, ...}` ganham `label`; listas de códigos simples ganham o dicionário
    `labels[lista][código]` no topo do catálogo.
    """
    labels: dict = {}
    for key, mapping in CATALOG_LABELS.items():
        items = catalog.get(key)
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, dict) and "code" in item:
                item["label"] = mapping.get(item["code"], item["code"])
        codes = [item["code"] if isinstance(item, dict) else item for item in items]
        labels[key] = {code: mapping.get(code, code) for code in codes if isinstance(code, str)}
    catalog["labels"] = labels
    return catalog
