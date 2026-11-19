"""
Modelos do sistema - Alunos, professores, turmas, etc.
Inclui os enums e as classes principais.
"""
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from src.utils import (
    normalizar_cep,
    normalizar_cpf,
    normalizar_telefone,
    validar_ano_letivo,
    validar_cep,
    validar_cpf,
    validar_data_iso,
    validar_data_nascimento_iso,
    validar_email,
    validar_horario_hhmm,
    validar_matricula_aluno,
    validar_matricula_funcionario,
    validar_telefone_br,
    validar_uf,
)


# --- Enums (tipos fixos) ---

class Bimester(Enum):
    """Os 4 bimestres do ano letivo."""
    PRIMEIRO = "PRIMEIRO"
    SEGUNDO = "SEGUNDO"
    TERCEIRO = "TERCEIRO"
    QUARTO = "QUARTO"

    def __str__(self):
        return self.value


class AssessmentType(Enum):
    """Tipos de avaliação (prova, trabalho, seminário, etc)."""
    PROVA = "PROVA"
    TRABALHO = "TRABALHO"
    SEMINARIO = "SEMINARIO"
    PARTICIPACAO = "PARTICIPACAO"
    ATIVIDADE_PRATICA = "ATIVIDADE_PRATICA"
    PROJETO = "PROJETO"

    def __str__(self):
        return self.value


class EducationLevel(Enum):
    """Níveis de ensino (Infantil, Fundamental I/II, Médio)."""
    INFANTIL = "INFANTIL"
    FUNDAMENTAL_I = "FUNDAMENTAL_I"
    FUNDAMENTAL_II = "FUNDAMENTAL_II"
    MEDIO = "MEDIO"

    def __str__(self):
        return self.value


class Shift(Enum):
    """Turnos escolares disponíveis."""
    MANHA = "MANHA"
    TARDE = "TARDE"
    NOITE = "NOITE"
    INTEGRAL = "INTEGRAL"

    def __str__(self):
        return self.value


# --- Alunos, Professores, Responsáveis ---

class Student:
    """Dados do aluno."""

    def __init__(
        self,
        name: str = "",
        email: str = "",
        registration: str = "",
        student_id: Optional[int] = None,
        active: bool = True,
        classroom_id: Optional[int] = None,
        phone: Optional[str] = None,
    ):
        self.id = student_id
        self.name = name.strip() if name else ""
        self.active = active
        self.classroom_id = classroom_id
        self.phone = phone.strip() if phone and phone.strip() else None
        self.parents: List['Parent'] = []

        # Validação de email
        if email:
            email_limpo = email.strip().lower()
            if not validar_email(email_limpo):
                raise ValueError(f"Email inválido: '{email}'")
            self.email = email_limpo
        else:
            self.email = ""

        # Validação de matrícula
        if not registration or not registration.strip():
            raise ValueError("Matrícula não pode estar vazia.")
        self.registration = registration.strip()

    def add_parent(self, parent: 'Parent') -> None:
        if parent in self.parents:
            raise ValueError("Responsável já vinculado a este estudante.")
        self.parents.append(parent)

    def remove_parent(self, parent: 'Parent') -> None:
        if parent not in self.parents:
            raise ValueError("Responsável não está vinculado a este estudante.")
        self.parents.remove(parent)

    def deactivate(self):
        self.active = False

    def activate(self):
        self.active = True

    def __repr__(self):
        return (
            f"Student(id={self.id}, name={self.name}, "
            f"registration={self.registration}, active={self.active})"
        )


class Teacher:
    """Dados do professor."""

    def __init__(
        self,
        name: str = "",
        email: str = "",
        registration: Optional[str] = None,
        subjects: Optional[List[str]] = None,
        teacher_id: Optional[int] = None,
        active: bool = True,
        phone: Optional[str] = None,
    ):
        self.id = teacher_id
        self.name = name.strip() if name else ""
        self.subjects: List[str] = subjects.copy() if subjects else []
        self.registration = registration.strip() if registration else ""
        self.active = bool(active)
        self.phone = phone.strip() if phone and phone.strip() else None

        # Validação de email
        if email:
            email_limpo = email.strip().lower()
            if not validar_email(email_limpo):
                raise ValueError(f"Email inválido: '{email}'")
            self.email = email_limpo
        else:
            self.email = ""

    def add_subject(self, subject: str) -> None:
        subject = subject.strip()
        if not subject:
            raise ValueError("Nome da disciplina não pode estar vazio.")
        if subject in self.subjects:
            raise ValueError(f"Disciplina '{subject}' já cadastrada para este professor.")
        self.subjects.append(subject)

    def remove_subject(self, subject: str) -> None:
        if subject not in self.subjects:
            raise ValueError(f"Disciplina '{subject}' não encontrada para este professor.")
        self.subjects.remove(subject)

    def teaches_subject(self, subject: str) -> bool:
        return subject in self.subjects

    def __repr__(self):
        subjects_str = ", ".join(self.subjects) if self.subjects else "Nenhuma"
        return (
            f"Teacher(id={self.id}, name={self.name}, "
            f"registration={self.registration}, subjects=[{subjects_str}])"
        )


class Parent:
    """Dados do responsável (pai, mãe, etc)."""

    def __init__(
        self,
        name: str = "",
        email: str = "",
        cpf: Optional[str] = None,
        phone: Optional[str] = None,
        parent_id: Optional[int] = None
    ):
        self.id = parent_id
        self.name = name
        self.email = email
        self.phone = phone.strip() if phone else None
        self.students: List['Student'] = []

        # Validação de CPF
        if cpf:
            if not validar_cpf(cpf):
                raise ValueError(f"CPF inválido: '{cpf}'")
            self.cpf = normalizar_cpf(cpf)
        else:
            self.cpf = None

    def add_student(self, student: 'Student') -> None:
        if student in self.students:
            raise ValueError("Estudante já vinculado a este responsável.")
        self.students.append(student)

    def remove_student(self, student: 'Student') -> None:
        if student not in self.students:
            raise ValueError("Estudante não está vinculado a este responsável.")
        self.students.remove(student)

    def __repr__(self):
        return (
            f"Parent(id={self.id}, name={self.name}, "
            f"email={self.email}, cpf={self.cpf})"
        )


# --- Turmas ---

class Classroom:
    """Dados da turma."""

    def __init__(
        self,
        year: str,
        identifier: str,
        shift: Shift,
        level: EducationLevel,
        teacher_id: Optional[int] = None,
        classroom_id: Optional[int] = None
    ):
        self.id = classroom_id
        self.shift = shift
        self.level = level
        self.teacher_id = teacher_id
        self.students: List[int] = []

        # Validação de ano/série
        if not year or len(year.strip()) < 2:
            raise ValueError("Ano/série deve ter pelo menos 2 caracteres.")
        self.year = year.strip()

        # Validação do identificador (uma letra)
        identifier = identifier.strip().upper()
        if len(identifier) != 1 or not identifier.isalpha():
            raise ValueError("Identificador deve ser uma única letra.")
        self.identifier = identifier

    def add_student(self, student_id: int) -> None:
        if student_id in self.students:
            raise ValueError("Estudante já matriculado nesta turma.")
        self.students.append(student_id)

    def remove_student(self, student_id: int) -> None:
        if student_id not in self.students:
            raise ValueError("Estudante não está matriculado nesta turma.")
        self.students.remove(student_id)

    def get_full_name(self) -> str:
        """Nome completo da turma com rótulos (BE-13): "9º Ano A - Manhã - Fundamental II"."""
        from src.domain.labels import classroom_label

        return classroom_label(self.year, self.identifier, self.shift, self.level)

    def __str__(self):
        return self.get_full_name()


# --- Avaliações, Notas, Frequência ---

class Assessment:
    """Dados de uma prova/trabalho."""

    def __init__(
        self,
        assessment_id: Optional[int] = None,
        title: str = "",
        description: str = "",
        subject: str = "",
        assessment_type: AssessmentType = AssessmentType.PROVA,
        max_score: float = 10.0,
        weight: float = 1.0,
        bimester: Bimester = Bimester.PRIMEIRO,
        assessment_date: Optional[date] = None,
        academic_year: Optional[int] = None
    ):
        self.id = assessment_id
        self.assessment_type = assessment_type
        self.bimester = bimester
        self.assessment_date = assessment_date
        self.description = description.strip() if description else ""

        # Ano letivo (usa o informado ou o ano atual)
        self.academic_year = academic_year or date.today().year

        # Validação do título
        if not title or len(title.strip()) < 3:
            raise ValueError("Título deve ter pelo menos 3 caracteres.")
        self.title = title.strip()

        # Validação da disciplina
        if not subject or not subject.strip():
            raise ValueError("Disciplina não pode estar vazia.")
        self.subject = subject.strip()

        # Validação da nota máxima
        if max_score <= 0 or max_score > 100:
            raise ValueError("Nota máxima deve estar entre 0 e 100.")
        self.max_score = float(max_score)

        # Validação do peso
        if weight <= 0 or weight > 10:
            raise ValueError("Peso deve estar entre 0 e 10.")
        self.weight = float(weight)

    def is_valid_score(self, score: float) -> bool:
        """Verifica se a nota está dentro do permitido."""
        return 0 <= score <= self.max_score

    def __str__(self):
        return (
            f"Assessment({self.title}, {self.subject}, "
            f"{self.assessment_type}, Bimestre: {self.bimester})"
        )


class Grade:
    """Nota do aluno em uma avaliação."""

    def __init__(
        self,
        grade_id: Optional[int] = None,
        student: Optional['Student'] = None,
        assessment: Optional['Assessment'] = None,
        score: float = 0.0,
        graded_at: Optional[datetime] = None,
        graded_by: Optional[str] = None
    ):
        self.id = grade_id
        self.student = student
        self.assessment = assessment
        self.graded_at = graded_at or datetime.now()
        self.graded_by = graded_by

        # Validação simples da nota
        if score < 0:
            raise ValueError("Nota não pode ser negativa.")
        if assessment and not assessment.is_valid_score(score):
            raise ValueError(
                f"Nota {score} excede o máximo permitido "
                f"({assessment.max_score}) para esta avaliação."
            )
        self.score = float(score)

    def __str__(self):
        student_name = self.student.name if self.student else "N/A"
        assessment_title = self.assessment.title if self.assessment else "N/A"
        return f"Grade({student_name}, {assessment_title}, {self.score})"


class Attendance:
    """Registro de presença/falta do aluno (suporta aulas parciais e justificativas)."""

    def __init__(
        self,
        attendance_id: Optional[int] = None,
        student: Optional['Student'] = None,
        attendance_date: Optional[date] = None,
        subject: str = "",
        is_present: bool = True,
        justified: bool = False,
        justification: Optional[str] = None,
        recorded_at: Optional[datetime] = None,
        lessons_count: int = 1,
        present_lessons: Optional[int] = None,
        absent_lessons: Optional[int] = None,
    ):
        self.id = attendance_id
        self.student = student
        self.attendance_date = attendance_date
        self.lessons_count = max(1, int(lessons_count))
        if present_lessons is None and absent_lessons is None:
            self.present_lessons = self.lessons_count if is_present else 0
            self.absent_lessons = 0 if is_present else self.lessons_count
        else:
            p_val = int(present_lessons) if present_lessons is not None else max(0, self.lessons_count - int(absent_lessons or 0))
            a_val = int(absent_lessons) if absent_lessons is not None else max(0, self.lessons_count - p_val)
            self.present_lessons = max(0, p_val)
            self.absent_lessons = max(0, a_val)
            self.lessons_count = max(1, self.present_lessons + self.absent_lessons)
        self.is_present = bool(is_present) if absent_lessons is None else (self.absent_lessons == 0)
        self.justified = bool(justified)
        self.justification = justification
        self.recorded_at = recorded_at or datetime.now()

        # Validação de disciplina
        if not subject or not subject.strip():
            raise ValueError("Disciplina não pode estar vazia.")
        self.subject = subject.strip()

        # Validação de consistência: sem nenhuma falta não pode haver justificativa
        if self.is_present and self.absent_lessons == 0 and (self.justified or self.justification):
            raise ValueError("Aluno presente não pode ter justificativa de falta.")

    def justify(self, justification_text: str) -> None:
        """Justifica uma falta."""
        if self.is_present:
            raise ValueError("Não é possível justificar presença.")
        if self.justified:
            raise ValueError("Falta já foi justificada anteriormente.")
        if not justification_text or not justification_text.strip():
            raise ValueError("Justificativa não pode estar vazia.")

        self.justified = True
        self.justification = justification_text.strip()

    def __str__(self):
        student_name = self.student.name if self.student else "N/A"
        status = "Presente" if self.is_present else (
            "Falta Justificada" if self.justified else "Falta"
        )
        return f"Attendance({student_name}, {self.subject}, {self.attendance_date}, {status})"


# --- Novos Enums e Entidades: Secretaria e Recursos Humanos ---

class RegistrationKind(str, Enum):
    """Tipo de matrícula diferenciada para impedir colisão entre alunos e funcionários."""

    ALUNO = "ALUNO"
    FUNCIONARIO = "FUNCIONARIO"


class BloodType(str, Enum):
    """Tipos sanguíneos aceitos para ficha de saúde escolar."""

    A_POS = "A+"
    A_NEG = "A-"
    B_POS = "B+"
    B_NEG = "B-"
    AB_POS = "AB+"
    AB_NEG = "AB-"
    O_POS = "O+"
    O_NEG = "O-"
    # FE-21: quem cadastra pode não saber; melhor registrar isso do que um tipo presumido
    NAO_INFORMADO = "NAO_INFORMADO"


class DisabilityCategory(str, Enum):
    """Categorias de deficiência e altas habilidades."""

    FISICA = "FISICA"
    VISUAL = "VISUAL"
    SURDEZ = "SURDEZ"
    INTELECTUAL = "INTELECTUAL"
    TEA = "TEA"
    SUPERDOTACAO = "SUPERDOTACAO"
    SURDOCEGUEIRA = "SURDOCEGUEIRA"
    DEFICIENCIA_MULTIPLA = "DEFICIENCIA_MULTIPLA"
    OUTRAS = "OUTRAS"


class EmergencyContactRelationship(str, Enum):
    """Graus de parentesco padronizados para Contato de Emergência do estudante."""

    PAI = "PAI"
    MAE = "MAE"
    AVO = "AVO"
    IRMAO_IRMA = "IRMAO_IRMA"
    TIO_TIA = "TIO_TIA"
    RESPONSAVEL_LEGAL = "RESPONSAVEL_LEGAL"
    OUTRO = "OUTRO"


@dataclass
class EmergencyContact:
    """Contato de emergência do estudante (Nome, Telefone e Parentesco)."""

    name: str
    phone: str
    relationship: str

    def __post_init__(self) -> None:
        self.name = (self.name or "").strip()
        self.phone = (self.phone or "").strip()
        self.relationship = (self.relationship or "").strip()
        if len(self.name) < 3:
            raise ValueError("Nome do contato de emergência deve ter pelo menos 3 caracteres.")
        if not validar_telefone_br(self.phone):
            raise ValueError(f"Telefone do contato de emergência inválido: '{self.phone}'.")
        if len(self.relationship) < 2:
            raise ValueError("Informe o parentesco do contato de emergência (ex.: Pai, Mãe, Avó, Irmã, Tio).")


class VisualSuboption(str, Enum):
    """Subopções para deficiência visual."""

    CEGUEIRA = "CEGUEIRA"
    BAIXA_VISAO = "BAIXA_VISAO"
    VISAO_MONOCULAR = "VISAO_MONOCULAR"


class HearingSuboption(str, Enum):
    """Subopções para surdez / perda auditiva."""

    BILATERAL = "BILATERAL"
    UNILATERAL = "UNILATERAL"


class MobilityAidType(str, Enum):
    """Equipamentos assistivos de locomoção e tecnologia corporal."""

    CADEIRA_RODAS = "CADEIRA_RODAS"
    MULETA = "MULETA"
    ANDADOR = "ANDADOR"
    ORTESE = "ORTESE"
    PROTESE = "PROTESE"


class AccessibilityResourceType(str, Enum):
    """Recursos de acessibilidade educacional e laboral."""

    TEXTO_AMPLIADO = "TEXTO_AMPLIADO"
    TEXTO_BRAILE = "TEXTO_BRAILE"
    LEDOR = "LEDOR"
    TRANSCRITOR = "TRANSCRITOR"
    INTERPRETE_LIBRAS = "INTERPRETE_LIBRAS"
    CUIDADOR = "CUIDADOR"
    TECNOLOGIAS_ASSISTIVAS = "TECNOLOGIAS_ASSISTIVAS"
    ADAPTACAO_ESPACOS = "ADAPTACAO_ESPACOS"
    OUTROS = "OUTROS"


class LearningNeedType(str, Enum):
    """Necessidades específicas de aprendizagem."""

    DISLEXIA = "DISLEXIA"
    TDHA = "TDHA"
    TDAH = "TDAH"
    DISCALCULIA = "DISCALCULIA"
    DISGRAFIA = "DISGRAFIA"
    TPA = "TPA"
    OUTRAS = "OUTRAS"


class GuardianRole(str, Enum):
    """Papéis de filiação e responsabilidade vinculados ao estudante."""

    MAE = "MAE"
    PAI = "PAI"
    RESPONSAVEL_LEGAL = "RESPONSAVEL_LEGAL"
    RESPONSAVEL_FINANCEIRO = "RESPONSAVEL_FINANCEIRO"


class EmployeeRole(str, Enum):
    """Cargos oficiais suportados no módulo de Recursos Humanos."""

    PROFESSOR = "PROFESSOR"
    SECRETARIO = "SECRETARIO"
    PSICOLOGO = "PSICOLOGO"
    PEDAGOGO = "PEDAGOGO"
    CUIDADOR = "CUIDADOR"
    INTERPRETE_LIBRAS = "INTERPRETE_LIBRAS"
    TRANSCRITOR = "TRANSCRITOR"
    AUDIODESCRITOR = "AUDIODESCRITOR"
    LEDOR = "LEDOR"
    ASSISTENTE_SOCIAL = "ASSISTENTE_SOCIAL"
    TECNICO_INFORMATICA = "TECNICO_INFORMATICA"
    TECNICO_LABORATORIO = "TECNICO_LABORATORIO"
    SERVENTE = "SERVENTE"
    FAXINEIRO = "FAXINEIRO"
    COPEIRO = "COPEIRO"
    ZELADOR = "ZELADOR"
    COZINHEIRO = "COZINHEIRO"
    FUNCIONARIO_LIMPEZA = "FUNCIONARIO_LIMPEZA"
    SEGURANCA = "SEGURANCA"
    TECNICO_SOM = "TECNICO_SOM"
    COORDENADOR = "COORDENADOR"
    DIRETOR = "DIRETOR"
    SUPERVISOR_PEDAGOGICO = "SUPERVISOR_PEDAGOGICO"
    CONTADOR = "CONTADOR"
    OUTROS = "OUTROS"


class SchoolSector(str, Enum):
    """Setores para cargos de coordenação e direção."""

    GERAL = "GERAL"
    PEDAGOGICO = "PEDAGOGICO"
    ADMINISTRATIVO = "ADMINISTRATIVO"
    FINANCEIRO = "FINANCEIRO"
    EDUCACAO_ESPECIAL = "EDUCACAO_ESPECIAL"
    INFANTIL = "INFANTIL"
    FUNDAMENTAL_I = "FUNDAMENTAL_I"
    FUNDAMENTAL_II = "FUNDAMENTAL_II"
    MEDIO = "MEDIO"


class EmploymentLinkType(str, Enum):
    """Tipos de vínculo funcional."""

    EFETIVO = "EFETIVO"
    ESTAGIO_REMUNERADO = "ESTAGIO_REMUNERADO"
    ESTAGIO_NAO_REMUNERADO = "ESTAGIO_NAO_REMUNERADO"
    VOLUNTARIO = "VOLUNTARIO"


class ContractType(str, Enum):
    """Regimes de contratação."""

    CLT = "CLT"
    TERCEIRIZADO_HORA = "TERCEIRIZADO_HORA"
    TERCEIRIZADO_POSTO = "TERCEIRIZADO_POSTO"


def format_registration(kind: RegistrationKind, year: int, sequence_number: int) -> str:
    """Gera o código de matrícula padronizado diferenciando aluno e funcionário."""
    if sequence_number < 1:
        raise ValueError("Número sequencial da matrícula deve ser positivo.")
    prefix = "ALU" if kind == RegistrationKind.ALUNO else "FUN"
    return f"{prefix}-{int(year):04d}-{int(sequence_number):06d}"


@dataclass
class Address:
    """Endereço residencial completo padronizado."""

    street: str
    number: str
    neighborhood: str
    cep: str
    city: str
    state: str
    complement: Optional[str] = None

    def __post_init__(self) -> None:
        self.street = self.street.strip()
        self.number = self.number.strip()
        self.neighborhood = self.neighborhood.strip()
        self.city = self.city.strip()
        self.state = self.state.strip().upper()
        self.complement = self.complement.strip() if self.complement and self.complement.strip() else None

        if len(self.street) < 2:
            raise ValueError("Logradouro (rua) deve ter pelo menos 2 caracteres.")
        if not self.number:
            raise ValueError("Número do endereço é obrigatório.")
        if len(self.neighborhood) < 2:
            raise ValueError("Bairro deve ter pelo menos 2 caracteres.")
        if not validar_cep(self.cep):
            raise ValueError("CEP deve conter exatamente 8 dígitos numéricos.")
        self.cep = normalizar_cep(self.cep)
        if len(self.city) < 2:
            raise ValueError("Cidade deve ter pelo menos 2 caracteres.")
        if not validar_uf(self.state):
            raise ValueError(f"UF inválida: '{self.state}'.")


@dataclass
class DisabilityEntry:
    """Registro individual de condição de deficiência permitindo múltipla seleção."""

    category: DisabilityCategory
    suboption: Optional[str] = None
    details: Optional[str] = None

    def __post_init__(self) -> None:
        self.suboption = self.suboption.strip().upper() if self.suboption and self.suboption.strip() else None
        self.details = self.details.strip() if self.details and self.details.strip() else None

        if self.category == DisabilityCategory.FISICA and not self.details:
            raise ValueError("Deficiência física exige especificação do tipo.")
        if self.category == DisabilityCategory.VISUAL:
            valid = {item.value for item in VisualSuboption}
            if self.suboption not in valid:
                raise ValueError("Deficiência visual exige subopção: CEGUEIRA, BAIXA_VISAO ou VISAO_MONOCULAR.")
        if self.category == DisabilityCategory.SURDEZ:
            valid = {item.value for item in HearingSuboption}
            if self.suboption not in valid:
                raise ValueError("Surdez exige subopção: BILATERAL ou UNILATERAL.")
        if self.category == DisabilityCategory.OUTRAS and not self.details:
            raise ValueError("Categoria OUTRAS exige especificação da deficiência.")
        # BE-32: subopção só existe para deficiência visual e surdez
        if self.suboption and self.category not in (DisabilityCategory.VISUAL, DisabilityCategory.SURDEZ):
            raise ValueError(
                f"A categoria {self.category.value} não tem subopção. Subopções existem apenas para "
                "VISUAL (CEGUEIRA, BAIXA_VISAO, VISAO_MONOCULAR) e SURDEZ (BILATERAL, UNILATERAL)."
            )


@dataclass
class MobilityAidEntry:
    """Uso de tecnologia assistiva de locomoção, órtese ou prótese."""

    aid_type: MobilityAidType
    limb_location: Optional[str] = None

    def __post_init__(self) -> None:
        self.limb_location = (
            self.limb_location.strip() if self.limb_location and self.limb_location.strip() else None
        )
        if self.aid_type in (MobilityAidType.ORTESE, MobilityAidType.PROTESE) and not self.limb_location:
            raise ValueError(f"{self.aid_type.value} exige informar em qual membro é utilizada.")


@dataclass
class AccessibilityNeedEntry:
    """Recurso de acessibilidade necessário ao estudante ou servidor."""

    resource_type: AccessibilityResourceType
    details: Optional[str] = None

    def __post_init__(self) -> None:
        self.details = self.details.strip() if self.details and self.details.strip() else None
        if self.resource_type == AccessibilityResourceType.OUTROS and not self.details:
            raise ValueError("Recurso de acessibilidade OUTROS exige especificação.")


@dataclass
class GuardianEntry:
    """Dados de filiação (mãe/pai) ou responsável legal/financeiro."""

    role: GuardianRole
    name: str
    cpf: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    has_disability: bool = False
    disability_details: Optional[str] = None
    parent_id: Optional[int] = None
    # BE-22: a mãe ou o pai pode ser também o responsável legal (sem segundo registro da mesma pessoa)
    is_legal_guardian: bool = False

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if self.role == GuardianRole.RESPONSAVEL_LEGAL:
            self.is_legal_guardian = True
        elif self.is_legal_guardian and self.role not in (GuardianRole.MAE, GuardianRole.PAI):
            raise ValueError("Somente a mãe ou o pai podem ser marcados como responsável legal.")
        self.phone = self.phone.strip() if self.phone and self.phone.strip() else None
        self.email = self.email.strip().lower() if self.email and self.email.strip() else None
        self.disability_details = (
            self.disability_details.strip() if self.disability_details and self.disability_details.strip() else None
        )
        if len(self.name) < 3:
            raise ValueError(f"Nome do vínculo {self.role.value} deve ter pelo menos 3 caracteres.")
        if self.phone and not validar_telefone_br(self.phone):
            raise ValueError(f"Telefone inválido para {self.role.value}.")
        if self.email and not validar_email(self.email):
            raise ValueError(f"E-mail inválido para {self.role.value}.")

        if self.is_legal_guardian or self.role == GuardianRole.RESPONSAVEL_FINANCEIRO:
            if not self.cpf or not validar_cpf(self.cpf):
                raise ValueError(f"CPF obrigatório e válido para {self.role.value}.")
            self.cpf = normalizar_cpf(self.cpf)
        elif self.cpf:
            if not validar_cpf(self.cpf):
                raise ValueError(f"CPF inválido para {self.role.value}.")
            self.cpf = normalizar_cpf(self.cpf)
        else:
            self.cpf = None

        if self.has_disability and not self.disability_details:
            raise ValueError(f"Informe qual deficiência possui ({self.role.value}).")
        if not self.has_disability:
            self.disability_details = None


@dataclass
class MedicalReportMetadata:
    """Metadados de laudo ou atestado médico comprobatório."""

    owner_kind: RegistrationKind
    owner_id: int
    file_name: str
    mime_type: str
    file_size: int
    storage_path: str
    sha256: str
    report_id: Optional[int] = None
    uploaded_at: Optional[str] = None


@dataclass
class StudentDossier:
    """Ficha cadastral completa do estudante no módulo Secretaria."""

    name: str
    cpf: str
    registration: str
    birth_date: str
    nationality: str
    birthplace: str
    blood_type: BloodType
    address: Address
    student_id: Optional[int] = None
    social_name: Optional[str] = None
    email: str = ""
    phone: str = ""
    emergency_contact: Optional[EmergencyContact] = None
    active: bool = True
    has_food_allergy: bool = False
    food_allergy_details: Optional[str] = None
    has_learning_need: bool = False
    learning_needs: List[str] = field(default_factory=list)
    learning_need_other: Optional[str] = None
    disabilities: List[DisabilityEntry] = field(default_factory=list)
    mobility_aids: List[MobilityAidEntry] = field(default_factory=list)
    accessibility_resources: List[AccessibilityNeedEntry] = field(default_factory=list)
    guardians: List[GuardianEntry] = field(default_factory=list)
    classroom_id: Optional[int] = None
    academic_year: Optional[int] = None
    allow_legacy_registration: bool = False

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        self.social_name = self.social_name.strip() if self.social_name and self.social_name.strip() else None
        self.nationality = self.nationality.strip()
        self.birthplace = self.birthplace.strip()
        self.registration = self.registration.strip().upper()
        self.email = self.email.strip().lower() if self.email else ""
        self.phone = self.phone.strip() if self.phone else ""

        if len(self.name) < 3:
            raise ValueError("Nome do aluno deve ter pelo menos 3 caracteres.")
        if not validar_cpf(self.cpf):
            raise ValueError(f"CPF do aluno inválido: '{self.cpf}'.")
        self.cpf = normalizar_cpf(self.cpf)
        if not self.registration:
            raise ValueError("Matrícula do aluno é obrigatória.")
        if not self.allow_legacy_registration and not validar_matricula_aluno(self.registration):
            raise ValueError("Matrícula do aluno deve seguir o padrão ALU-AAAA-NNNNNN.")
        if not validar_data_nascimento_iso(self.birth_date):
            raise ValueError("Data de nascimento inválida (use YYYY-MM-DD, não futura).")
        if self.email and not validar_email(self.email):
            raise ValueError(f"Email inválido: '{self.email}'.")
        if self.phone and not validar_telefone_br(self.phone):
            raise ValueError(f"Telefone do aluno inválido: '{self.phone}'.")
        if self.has_food_allergy and not (self.food_allergy_details and self.food_allergy_details.strip()):
            raise ValueError("Informe qual alergia ou intolerância alimentar.")
        if self.has_learning_need and not self.learning_needs and not (
            self.learning_need_other and self.learning_need_other.strip()
        ):
            raise ValueError("Informe ao menos uma necessidade específica de aprendizagem.")


@dataclass
class Employee:
    """Ficha cadastral completa de professores e demais funcionários no módulo RH."""

    name: str
    cpf: str
    registration: str
    role: EmployeeRole
    employment_link: EmploymentLinkType
    contract_type: ContractType
    birth_date: str
    nationality: str
    birthplace: str
    blood_type: BloodType
    address: Address
    mother_name: str
    employee_id: Optional[int] = None
    social_name: Optional[str] = None
    email: str = ""
    phone: str = ""
    role_other: Optional[str] = None
    sector: Optional[SchoolSector] = None
    contract_company: Optional[str] = None
    has_food_allergy: bool = False
    food_allergy_details: Optional[str] = None
    subjects: List[str] = field(default_factory=list)
    is_multifunctional_room_teacher: bool = False
    is_aee_teacher: bool = False
    disabilities: List[DisabilityEntry] = field(default_factory=list)
    mobility_aids: List[MobilityAidEntry] = field(default_factory=list)
    accessibility_resources: List[AccessibilityNeedEntry] = field(default_factory=list)
    active: bool = True

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        self.social_name = self.social_name.strip() if self.social_name and self.social_name.strip() else None
        self.nationality = self.nationality.strip()
        self.birthplace = self.birthplace.strip()
        self.mother_name = self.mother_name.strip()
        self.registration = self.registration.strip().upper()
        self.email = self.email.strip().lower() if self.email else ""
        self.phone = self.phone.strip() if self.phone else ""
        self.role_other = self.role_other.strip() if self.role_other and self.role_other.strip() else None
        self.contract_company = (
            self.contract_company.strip() if self.contract_company and self.contract_company.strip() else None
        )

        if len(self.name) < 3:
            raise ValueError("Nome do funcionário deve ter pelo menos 3 caracteres.")
        if not validar_cpf(self.cpf):
            raise ValueError(f"CPF do funcionário inválido: '{self.cpf}'.")
        self.cpf = normalizar_cpf(self.cpf)
        if not validar_matricula_funcionario(self.registration):
            raise ValueError("Matrícula do funcionário deve seguir o padrão FUN-AAAA-NNNNNN.")
        if not validar_data_nascimento_iso(self.birth_date):
            raise ValueError("Data de nascimento inválida (use YYYY-MM-DD, não futura).")
        if len(self.mother_name) < 3:
            raise ValueError("Nome da mãe deve ter pelo menos 3 caracteres.")
        if self.email and not validar_email(self.email):
            raise ValueError(f"Email inválido: '{self.email}'.")
        if self.phone and not validar_telefone_br(self.phone):
            raise ValueError(f"Telefone do funcionário inválido: '{self.phone}'.")

        if self.role in (EmployeeRole.COORDENADOR, EmployeeRole.DIRETOR) and self.sector is None:
            raise ValueError(f"O cargo {self.role.value} exige seleção de setor.")
        if self.role == EmployeeRole.OUTROS and not self.role_other:
            raise ValueError("Cargo OUTROS exige especificação do cargo.")
        if self.contract_type in (ContractType.TERCEIRIZADO_HORA, ContractType.TERCEIRIZADO_POSTO):
            if not self.contract_company:
                raise ValueError("Contrato terceirizado exige informar a empresa responsável pelo contrato.")
        if self.has_food_allergy and not (self.food_allergy_details and self.food_allergy_details.strip()):
            raise ValueError("Informe qual alergia ou intolerância alimentar.")

        cleaned_subjects: List[str] = []
        for subj in self.subjects:
            s = subj.strip()
            if s and s not in cleaned_subjects:
                cleaned_subjects.append(s)
        self.subjects = cleaned_subjects

        if self.role != EmployeeRole.PROFESSOR:
            self.is_multifunctional_room_teacher = False
            self.is_aee_teacher = False
            self.subjects = []


# =============================================
# EXPANSÃO AEE — ATENDIMENTO EDUCACIONAL ESPECIALIZADO
# =============================================


class AEESupportCategory(str, Enum):
    """Categorias oficiais de atividades, suportes e atendimentos no AEE."""

    ATENDIMENTO_INDIVIDUAL = "ATENDIMENTO_INDIVIDUAL"
    ATENDIMENTO_GRUPO = "ATENDIMENTO_GRUPO"
    SALA_RECURSOS = "SALA_RECURSOS"
    INTERPRETE_LIBRAS = "INTERPRETE_LIBRAS"
    TECNOLOGIA_ASSISTIVA = "TECNOLOGIA_ASSISTIVA"
    ADAPTACAO_MATERIAL = "ADAPTACAO_MATERIAL"
    ARTICULACAO_FAMILIA = "ARTICULACAO_FAMILIA"
    ORIENTACAO_DOCENTE = "ORIENTACAO_DOCENTE"
    OUTRO = "OUTRO"


class Weekday(str, Enum):
    """Dias úteis escolares para escalas e horários do AEE."""

    SEGUNDA = "SEGUNDA"
    TERCA = "TERCA"
    QUARTA = "QUARTA"
    QUINTA = "QUINTA"
    SEXTA = "SEXTA"
    SABADO = "SABADO"


class AEEServiceRequestType(str, Enum):
    """Tipos de solicitação/chamado para horários disponibilizados no AEE."""

    REUNIAO = "REUNIAO"
    ATENDIMENTO_ALUNO = "ATENDIMENTO_ALUNO"
    INTERPRETE_LIBRAS = "INTERPRETE_LIBRAS"
    APOIO_ESCOLAR = "APOIO_ESCOLAR"
    ADAPTACAO_MATERIAL = "ADAPTACAO_MATERIAL"
    OUTRO_PROFISSIONAL = "OUTRO_PROFISSIONAL"


class AEEAppointmentStatus(str, Enum):
    """Ciclo de vida de agendamentos e chamados no AEE."""

    PENDENTE = "PENDENTE"
    CONFIRMADO = "CONFIRMADO"
    CONCLUIDO = "CONCLUIDO"
    CANCELADO = "CANCELADO"


class AEEStatus(str, Enum):
    """Status do vínculo de acompanhamento do aluno no AEE."""

    ATIVO = "ATIVO"
    CONCLUIDO = "CONCLUIDO"
    SUSPENSO = "SUSPENSO"


class PEIDocumentStatus(str, Enum):
    """Estado de publicação do PEI e relatórios pedagógicos."""

    RASCUNHO = "RASCUNHO"
    PUBLICADO = "PUBLICADO"
    FINALIZADO = "FINALIZADO"


class AEERequesterRole(str, Enum):
    """Perfis que interagem com mensagens, documentos e agendamentos do AEE."""

    AEE_TEACHER = "AEE_TEACHER"
    TEACHER = "TEACHER"
    PARENT = "PARENT"
    STUDENT = "STUDENT"


class PEIConclusiveOpinion(str, Enum):
    """Pareceres conclusivos padronizados no Relatório Anual do PEI."""

    PERMANENCIA_AEE = "PERMANENCIA_AEE"
    ADAPTACOES_CONTINUAS = "ADAPTACOES_CONTINUAS"
    ALTA_COM_ACOMPANHAMENTO = "ALTA_COM_ACOMPANHAMENTO"
    REAVALIACAO = "REAVALIACAO"


def _validate_time_window(start_time: str, end_time: str, label: str = "horário") -> Tuple[str, str]:
    """Normaliza e valida faixa de horário HH:MM garantindo término após início."""
    s = (start_time or "").strip()
    e = (end_time or "").strip()
    if not validar_horario_hhmm(s) or not validar_horario_hhmm(e):
        raise ValueError(f"Informe {label} inicial e final válidos no formato HH:MM.")
    if s >= e:
        raise ValueError(f"Horário final ({e}) deve ser posterior ao inicial ({s}).")
    return s, e


@dataclass
class AEEProfessionalSchedule:
    """Escala semanal de atuação dos profissionais lotados/vinculados ao AEE."""

    employee_id: int
    role_in_aee: str
    weekday: Weekday
    shift: Shift
    start_time: str
    end_time: str
    location: str = "Sala de Recursos Multifuncionais"
    notes: Optional[str] = None
    active: bool = True
    schedule_id: Optional[int] = None

    def __post_init__(self) -> None:
        if int(self.employee_id) < 1:
            raise ValueError("employee_id deve ser positivo.")
        self.role_in_aee = self.role_in_aee.strip()
        if len(self.role_in_aee) < 2:
            raise ValueError("Função/especialidade no AEE é obrigatória.")
        self.start_time, self.end_time = _validate_time_window(self.start_time, self.end_time, "escala")
        self.location = (self.location or "Sala de Recursos Multifuncionais").strip()
        self.notes = self.notes.strip() if self.notes and self.notes.strip() else None


@dataclass
class AEESupportType:
    """Tipo de atividade, suporte necessário ou atendimento realizado no AEE."""

    name: str
    category: AEESupportCategory
    description: str = ""
    active: bool = True
    support_type_id: Optional[int] = None

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if len(self.name) < 3:
            raise ValueError("Nome do tipo de atividade/suporte deve ter pelo menos 3 caracteres.")
        self.description = (self.description or "").strip()


@dataclass
class AEEStudentEnrollment:
    """Cadastro/vínculo do estudante no acompanhamento do AEE."""

    student_id: int
    start_date: str
    weekly_frequency: int = 2
    responsible_employee_id: Optional[int] = None
    status: AEEStatus = AEEStatus.ATIVO
    notes: Optional[str] = None
    aee_enrollment_id: Optional[int] = None

    def __post_init__(self) -> None:
        if int(self.student_id) < 1:
            raise ValueError("student_id inválido.")
        if not validar_data_iso(self.start_date):
            raise ValueError("Data de ingresso no AEE inválida (use YYYY-MM-DD).")
        if int(self.weekly_frequency) < 1 or int(self.weekly_frequency) > 5:
            raise ValueError("Frequência semanal no AEE deve estar entre 1 e 5.")
        self.notes = self.notes.strip() if self.notes and self.notes.strip() else None


@dataclass
class AEEStudentSchedule:
    """Horário semanal de atendimento de um estudante no AEE."""

    student_id: int
    employee_id: int
    weekday: Weekday
    start_time: str
    end_time: str
    support_type_id: Optional[int] = None
    room: str = "Sala de Recursos Multifuncionais"
    active: bool = True
    item_id: Optional[int] = None

    def __post_init__(self) -> None:
        if int(self.student_id) < 1 or int(self.employee_id) < 1:
            raise ValueError("Identificadores de aluno e profissional são obrigatórios.")
        self.start_time, self.end_time = _validate_time_window(self.start_time, self.end_time, "atendimento")
        self.room = (self.room or "Sala de Recursos Multifuncionais").strip()


@dataclass
class AEEAvailabilitySlot:
    """Horário disponibilizado pela equipe AEE para agendamentos e chamados."""

    employee_id: int
    service_type: AEEServiceRequestType
    slot_date: str
    start_time: str
    end_time: str
    target_audience: str = "TODOS"
    notes: Optional[str] = None
    is_available: bool = True
    slot_id: Optional[int] = None

    def __post_init__(self) -> None:
        if int(self.employee_id) < 1:
            raise ValueError("employee_id inválido.")
        if not validar_data_iso(self.slot_date):
            raise ValueError("Data do horário disponível inválida (use YYYY-MM-DD).")
        self.start_time, self.end_time = _validate_time_window(self.start_time, self.end_time, "slot")
        self.target_audience = (self.target_audience or "TODOS").strip().upper()
        if self.target_audience not in {"TODOS", "DOCENTES", "PAIS_ESTUDANTES"}:
            raise ValueError("Público-alvo do horário inválido.")
        self.notes = self.notes.strip() if self.notes and self.notes.strip() else None


@dataclass
class AEEAppointment:
    """Agendamento / chamado para reuniões, atendimentos ou solicitação de profissionais (ex.: Libras)."""

    requester_role: AEERequesterRole
    requester_name: str
    requested_service: AEEServiceRequestType
    justification: str
    appointment_date: str
    start_time: str
    end_time: str
    requester_id: Optional[int] = None
    student_id: Optional[int] = None
    slot_id: Optional[int] = None
    professional_id: Optional[int] = None
    status: AEEAppointmentStatus = AEEAppointmentStatus.PENDENTE
    team_response: Optional[str] = None
    appointment_id: Optional[int] = None

    def __post_init__(self) -> None:
        self.requester_name = self.requester_name.strip()
        self.justification = self.justification.strip()
        if len(self.requester_name) < 2:
            raise ValueError("Nome do solicitante deve ter pelo menos 2 caracteres.")
        if len(self.justification) < 3:
            raise ValueError("Justificativa/descrição da solicitação é obrigatória.")
        if not validar_data_iso(self.appointment_date):
            raise ValueError("Data do agendamento inválida (use YYYY-MM-DD).")
        self.start_time, self.end_time = _validate_time_window(self.start_time, self.end_time, "agendamento")
        self.team_response = self.team_response.strip() if self.team_response and self.team_response.strip() else None


@dataclass
class AEESessionLog:
    """Registro de atendimento efetivamente realizado no AEE."""

    student_id: int
    professional_id: int
    session_date: str
    bimester: int
    semester: int
    academic_year: int
    support_type_id: Optional[int] = None
    present: bool = True
    summary: str = ""
    evolution_notes: Optional[str] = None
    session_id: Optional[int] = None

    def __post_init__(self) -> None:
        if int(self.student_id) < 1 or int(self.professional_id) < 1:
            raise ValueError("Aluno e profissional do atendimento são obrigatórios.")
        if not validar_data_iso(self.session_date):
            raise ValueError("Data do atendimento inválida (use YYYY-MM-DD).")
        if int(self.bimester) not in (1, 2, 3, 4):
            raise ValueError("Bimestre deve ser 1, 2, 3 ou 4.")
        if int(self.semester) not in (1, 2):
            raise ValueError("Semestre deve ser 1 ou 2.")
        if not validar_ano_letivo(int(self.academic_year)):
            raise ValueError("Ano letivo inválido.")
        self.summary = self.summary.strip()
        if len(self.summary) < 3:
            raise ValueError("Resumo da atividade realizada deve ter pelo menos 3 caracteres.")
        self.evolution_notes = (
            self.evolution_notes.strip() if self.evolution_notes and self.evolution_notes.strip() else None
        )


@dataclass
class PEIPlan:
    """Plano Educacional Individualizado (PEI) completo alinhado às diretrizes do MEC/AEE."""

    student_id: int
    academic_year: int
    responsible_aee_employee_id: int
    regular_teacher_name: str
    case_study_anamnesis: str
    student_strengths: str
    barriers_identified: str
    aee_plan_strategies: str
    short_term_goals: str
    school_name: str = "Escola Municipal TrAcEs"
    support_professionals: Optional[str] = None
    cid_or_diagnosis: Optional[str] = None
    external_therapies: Optional[str] = None
    communication_profile: Optional[str] = None
    assistive_technologies: Optional[str] = None
    srm_activities: Optional[str] = None
    weekly_frequency: int = 2
    curricular_adaptations: List[Dict[str, str]] = field(default_factory=list)
    medium_term_goals: Optional[str] = None
    long_term_goals: Optional[str] = None
    family_agreements: Optional[str] = None
    evaluation_criteria: Optional[str] = None
    monitoring_notes: Optional[str] = None
    status: PEIDocumentStatus = PEIDocumentStatus.PUBLICADO
    pei_id: Optional[int] = None

    def __post_init__(self) -> None:
        if int(self.student_id) < 1 or int(self.responsible_aee_employee_id) < 1:
            raise ValueError("Aluno e docente do AEE responsável são obrigatórios para o PEI.")
        if not validar_ano_letivo(int(self.academic_year)):
            raise ValueError("Ano letivo do PEI inválido.")
        for fname, val in (
            ("professor regente", self.regular_teacher_name),
            ("anamnese/estudo de caso", self.case_study_anamnesis),
            ("potencialidades do estudante", self.student_strengths),
            ("barreiras identificadas", self.barriers_identified),
            ("estratégias do plano AEE", self.aee_plan_strategies),
            ("metas de curto prazo", self.short_term_goals),
        ):
            if not val or len(val.strip()) < 3:
                raise ValueError(f"O campo '{fname}' do PEI deve ter pelo menos 3 caracteres.")
        self.regular_teacher_name = self.regular_teacher_name.strip()
        self.case_study_anamnesis = self.case_study_anamnesis.strip()
        self.student_strengths = self.student_strengths.strip()
        self.barriers_identified = self.barriers_identified.strip()
        self.aee_plan_strategies = self.aee_plan_strategies.strip()
        self.short_term_goals = self.short_term_goals.strip()
        self.school_name = (self.school_name or "Escola Municipal TrAcEs").strip()


@dataclass
class PEIAnnualReport:
    """Relatório Anual consolidado de acompanhamento do PEI no AEE."""

    student_id: int
    academic_year: int
    responsible_aee_employee_id: int
    regular_teacher_name: str
    attendance_period: str
    initial_cognitive_synthesis: str
    pei_objectives_summary: str
    aee_actions_and_resources: str
    academic_progress: str
    conclusive_opinion: PEIConclusiveOpinion = PEIConclusiveOpinion.PERMANENCIA_AEE
    pei_id: Optional[int] = None
    weekly_frequency: int = 2
    initial_communication_synthesis: Optional[str] = None
    initial_motor_synthesis: Optional[str] = None
    initial_socioaffective_synthesis: Optional[str] = None
    regular_class_and_family_articulation: Optional[str] = None
    autonomy_and_socialization_progress: Optional[str] = None
    persistent_challenges: Optional[str] = None
    referrals_and_recommendations: Optional[str] = None
    report_id: Optional[int] = None

    def __post_init__(self) -> None:
        if int(self.student_id) < 1 or int(self.responsible_aee_employee_id) < 1:
            raise ValueError("Aluno e docente do AEE são obrigatórios no Relatório Anual do PEI.")
        if not validar_ano_letivo(int(self.academic_year)):
            raise ValueError("Ano letivo inválido.")
        for fname, val in (
            ("professor regente", self.regular_teacher_name),
            ("período de atendimento", self.attendance_period),
            ("síntese inicial cognitiva", self.initial_cognitive_synthesis),
            ("objetivos do PEI", self.pei_objectives_summary),
            ("ações e recursos do AEE", self.aee_actions_and_resources),
            ("evolução acadêmica", self.academic_progress),
        ):
            if not val or len(val.strip()) < 3:
                raise ValueError(f"O campo '{fname}' do Relatório Anual deve ter pelo menos 3 caracteres.")
        self.regular_teacher_name = self.regular_teacher_name.strip()
        self.attendance_period = self.attendance_period.strip()
        self.initial_cognitive_synthesis = self.initial_cognitive_synthesis.strip()
        self.pei_objectives_summary = self.pei_objectives_summary.strip()
        self.aee_actions_and_resources = self.aee_actions_and_resources.strip()
        self.academic_progress = self.academic_progress.strip()


@dataclass
class InclusivePractice:
    """Registro de prática educacional acessível realizada por professor regente."""

    student_id: int
    teacher_name: str
    subject: str
    academic_year: int
    practice_date: str
    practice_title: str
    adapted_methodology: str
    teacher_id: Optional[int] = None
    classroom_id: Optional[int] = None
    accessibility_resources_used: Optional[str] = None
    student_engagement: Optional[str] = None
    observations: Optional[str] = None
    practice_id: Optional[int] = None

    def __post_init__(self) -> None:
        if int(self.student_id) < 1:
            raise ValueError("student_id inválido.")
        if not validar_ano_letivo(int(self.academic_year)):
            raise ValueError("Ano letivo inválido.")
        if not validar_data_iso(self.practice_date):
            raise ValueError("Data da prática inválida (use YYYY-MM-DD).")
        for fname, val in (
            ("nome do docente", self.teacher_name),
            ("disciplina", self.subject),
            ("título da prática", self.practice_title),
            ("metodologia adaptada", self.adapted_methodology),
        ):
            if not val or len(val.strip()) < 2:
                raise ValueError(f"O campo '{fname}' é obrigatório.")
        self.teacher_name = self.teacher_name.strip()
        self.subject = self.subject.strip()
        self.practice_title = self.practice_title.strip()
        self.adapted_methodology = self.adapted_methodology.strip()


@dataclass
class FinalStrategyReport:
    """Relatório Final de Estratégias Educacionais Acessíveis elaborado por professor regente."""

    student_id: int
    teacher_name: str
    subject: str
    academic_year: int
    strategies_summary: str
    curricular_flexibilizations_applied: str
    evaluation_adaptations_applied: str
    results_achieved: str
    teacher_id: Optional[int] = None
    classroom_id: Optional[int] = None
    recommendations_next_year: Optional[str] = None
    report_id: Optional[int] = None

    def __post_init__(self) -> None:
        if int(self.student_id) < 1:
            raise ValueError("student_id inválido.")
        if not validar_ano_letivo(int(self.academic_year)):
            raise ValueError("Ano letivo inválido.")
        for fname, val in (
            ("nome do docente", self.teacher_name),
            ("disciplina", self.subject),
            ("resumo das estratégias", self.strategies_summary),
            ("flexibilizações curriculares", self.curricular_flexibilizations_applied),
            ("adaptações avaliativas", self.evaluation_adaptations_applied),
            ("resultados alcançados", self.results_achieved),
        ):
            if not val or len(val.strip()) < 3:
                raise ValueError(f"O campo '{fname}' deve ter pelo menos 3 caracteres.")
        self.teacher_name = self.teacher_name.strip()
        self.subject = self.subject.strip()
        self.strategies_summary = self.strategies_summary.strip()
        self.curricular_flexibilizations_applied = self.curricular_flexibilizations_applied.strip()
        self.evaluation_adaptations_applied = self.evaluation_adaptations_applied.strip()
        self.results_achieved = self.results_achieved.strip()
