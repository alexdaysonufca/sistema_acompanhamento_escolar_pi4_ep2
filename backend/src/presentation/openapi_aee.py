"""
Definição OpenAPI 3.0.3 modularizada para todas as rotas do módulo
Atendimento Educacional Especializado (AEE) do Sistema TrAcEs.
"""
from typing import Any, Callable, Dict, List


AEE_OPENAPI_TAGS: List[Dict[str, str]] = [
    {
        "name": "AEE - Gestão e Equipe",
        "description": (
            "Catálogo inclusivo, equipe AEE, escalas de profissionais, tipos de suporte/atendimento, "
            "matrículas e horários no AEE, sincronização de deficiência com a Secretaria e laudos médicos"
        ),
    },
    {
        "name": "AEE - Agendamentos e Comunicação",
        "description": (
            "Disponibilização de horários, chamados de agendamento (reuniões, atendimentos, intérprete de Libras "
            "e outros profissionais) com proteção transacional 409, mensagens e compartilhamento de documentos"
        ),
    },
    {
        "name": "AEE - PEI, Sessões e Inclusão",
        "description": (
            "Registro de sessões de atendimento, relatórios multi-filtro, PEI com exportação (HTML/DOC/MD), "
            "Relatório Anual do PEI, consulta de turma inclusiva para regentes, práticas acessíveis e relatório final"
        ),
    },
]


def _query_param(name: str, description: str, schema: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": name,
        "in": "query",
        "required": False,
        "description": description,
        "schema": schema,
    }


AEE_OPENAPI_SCHEMAS: Dict[str, Any] = {
    "AEEProfessionalScheduleInput": {
        "type": "object",
        "additionalProperties": False,
        "required": ["employee_id", "role_in_aee", "weekday", "shift", "start_time", "end_time"],
        "properties": {
            "employee_id": {"type": "integer", "minimum": 1, "example": 3},
            "role_in_aee": {"type": "string", "minLength": 2, "example": "Professor(a) de AEE / SRM"},
            "weekday": {"type": "string", "enum": ["SEGUNDA", "TERCA", "QUARTA", "QUINTA", "SEXTA", "SABADO"]},
            "shift": {"type": "string", "enum": ["MANHA", "TARDE", "NOITE", "INTEGRAL"]},
            "start_time": {"type": "string", "pattern": "^\\d{2}:\\d{2}$", "example": "08:00"},
            "end_time": {"type": "string", "pattern": "^\\d{2}:\\d{2}$", "example": "12:00"},
            "location": {"type": "string", "nullable": True, "example": "Sala de Recursos Multifuncionais 01"},
            "notes": {"type": "string", "nullable": True},
            "active": {"type": "boolean", "example": True},
        },
    },
    "AEESupportTypeInput": {
        "type": "object",
        "additionalProperties": False,
        "required": ["name", "category"],
        "properties": {
            "name": {"type": "string", "minLength": 3, "example": "Atendimento em Sala de Recursos Multifuncionais"},
            "category": {
                "type": "string",
                "enum": [
                    "ATENDIMENTO_INDIVIDUAL",
                    "ATENDIMENTO_GRUPO",
                    "SALA_RECURSOS",
                    "INTERPRETE_LIBRAS",
                    "TECNOLOGIA_ASSISTIVA",
                    "ADAPTACAO_MATERIAL",
                    "ARTICULACAO_FAMILIA",
                    "ORIENTACAO_DOCENTE",
                    "OUTRO",
                ],
            },
            "description": {"type": "string", "nullable": True},
            "active": {"type": "boolean", "example": True},
        },
    },
    "AEEStudentEnrollmentCreateInput": {
        "type": "object",
        "additionalProperties": False,
        "required": ["student_id"],
        "properties": {
            "student_id": {"type": "integer", "minimum": 1, "example": 1},
            "responsible_employee_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 3},
            "start_date": {"type": "string", "format": "date", "example": "2026-03-01"},
            "weekly_frequency": {"type": "integer", "minimum": 1, "maximum": 5, "example": 2},
            "status": {"type": "string", "enum": ["ATIVO", "CONCLUIDO", "SUSPENSO"], "example": "ATIVO"},
            "notes": {"type": "string", "nullable": True},
        },
    },
    "AEEStudentEnrollmentUpdateInput": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "responsible_employee_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 3},
            "start_date": {"type": "string", "format": "date", "example": "2026-03-01"},
            "weekly_frequency": {"type": "integer", "minimum": 1, "maximum": 5, "example": 3},
            "status": {"type": "string", "enum": ["ATIVO", "CONCLUIDO", "SUSPENSO"], "example": "ATIVO"},
            "notes": {"type": "string", "nullable": True},
        },
    },
    "AEEDisabilityProfileSyncInput": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "disabilities": {"type": "array", "items": {"type": "object"}},
            "mobility_aids": {"type": "array", "items": {"type": "object"}},
            "accessibility_resources": {"type": "array", "items": {"type": "object"}},
            "has_learning_need": {"type": "boolean", "example": True},
            "learning_needs": {"type": "array", "items": {"type": "string"}},
            "learning_need_other": {"type": "string", "nullable": True},
        },
    },
    "AEEStudentScheduleInput": {
        "type": "object",
        "additionalProperties": False,
        "required": ["student_id", "employee_id", "weekday", "start_time", "end_time"],
        "properties": {
            "student_id": {"type": "integer", "minimum": 1, "example": 1},
            "employee_id": {"type": "integer", "minimum": 1, "example": 3},
            "support_type_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 1},
            "weekday": {"type": "string", "enum": ["SEGUNDA", "TERCA", "QUARTA", "QUINTA", "SEXTA", "SABADO"]},
            "start_time": {"type": "string", "pattern": "^\\d{2}:\\d{2}$", "example": "14:00"},
            "end_time": {"type": "string", "pattern": "^\\d{2}:\\d{2}$", "example": "15:00"},
            "room": {"type": "string", "nullable": True, "example": "SRM 01"},
            "active": {"type": "boolean", "example": True},
        },
    },
    "AEEAvailabilitySlotInput": {
        "type": "object",
        "additionalProperties": False,
        "required": ["employee_id", "service_type", "slot_date", "start_time", "end_time"],
        "properties": {
            "employee_id": {"type": "integer", "minimum": 1, "example": 3},
            "service_type": {
                "type": "string",
                "enum": [
                    "REUNIAO",
                    "ATENDIMENTO_ALUNO",
                    "INTERPRETE_LIBRAS",
                    "APOIO_ESCOLAR",
                    "ADAPTACAO_MATERIAL",
                    "OUTRO_PROFISSIONAL",
                ],
            },
            "slot_date": {"type": "string", "format": "date", "example": "2026-04-15"},
            "start_time": {"type": "string", "pattern": "^\\d{2}:\\d{2}$", "example": "09:00"},
            "end_time": {"type": "string", "pattern": "^\\d{2}:\\d{2}$", "example": "10:00"},
            "target_audience": {"type": "string", "enum": ["TODOS", "DOCENTES", "PAIS_ESTUDANTES"], "example": "TODOS"},
            "notes": {"type": "string", "nullable": True},
            "is_available": {"type": "boolean", "example": True},
        },
    },
    "AEEAppointmentCreateInput": {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "requester_role",
            "requester_name",
            "requested_service",
            "justification",
        ],
        "description": "Ao reservar uma vaga (`slot_id`), data e horário podem ser omitidos: vêm da vaga. "
        "Sem vaga, `appointment_date`, `start_time` e `end_time` são obrigatórios.",
        "properties": {
            "requester_role": {"type": "string", "enum": ["AEE_TEACHER", "TEACHER", "PARENT", "STUDENT"]},
            "requester_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 2},
            "requester_name": {"type": "string", "minLength": 2, "example": "Prof. Helena Castro"},
            "student_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 1},
            "slot_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 1},
            "professional_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 3},
            "requested_service": {
                "type": "string",
                "enum": [
                    "REUNIAO",
                    "ATENDIMENTO_ALUNO",
                    "INTERPRETE_LIBRAS",
                    "APOIO_ESCOLAR",
                    "ADAPTACAO_MATERIAL",
                    "OUTRO_PROFISSIONAL",
                ],
            },
            "appointment_date": {"type": "string", "format": "date", "example": "2026-04-15"},
            "start_time": {"type": "string", "pattern": "^\\d{2}:\\d{2}$", "example": "09:00"},
            "end_time": {"type": "string", "pattern": "^\\d{2}:\\d{2}$", "example": "10:00"},
            "justification": {"type": "string", "minLength": 3, "example": "Solicitação de intérprete de Libras e alinhamento do PEI."},
        },
    },
    "AEEAppointmentUpdateInput": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "status": {"type": "string", "enum": ["PENDENTE", "CONFIRMADO", "CONCLUIDO", "CANCELADO"]},
            "team_response": {"type": "string", "nullable": True},
            "professional_id": {"type": "integer", "minimum": 1, "nullable": True},
            "appointment_date": {"type": "string", "format": "date"},
            "start_time": {"type": "string", "pattern": "^\\d{2}:\\d{2}$"},
            "end_time": {"type": "string", "pattern": "^\\d{2}:\\d{2}$"},
            "justification": {"type": "string", "minLength": 3},
        },
    },
    "AEEMessageInput": {
        "type": "object",
        "additionalProperties": False,
        "required": ["sender_role", "sender_name", "recipient_role", "subject", "content"],
        "properties": {
            "sender_role": {"type": "string", "enum": ["AEE_TEACHER", "TEACHER", "PARENT", "STUDENT"]},
            "sender_id": {"type": "integer", "minimum": 1, "nullable": True},
            "sender_name": {"type": "string", "minLength": 2, "example": "Carlos Almeida"},
            "recipient_role": {"type": "string", "enum": ["AEE_TEACHER", "TEACHER", "PARENT", "STUDENT"]},
            "student_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 1},
            "appointment_id": {"type": "integer", "minimum": 1, "nullable": True},
            "subject": {"type": "string", "minLength": 2, "example": "Dúvida sobre acompanhamento em SRM"},
            "content": {"type": "string", "minLength": 2, "example": "Gostaria de confirmar o horário de quarta-feira."},
        },
    },
    "AEEDocumentUploadInput": {
        "type": "object",
        "additionalProperties": False,
        "required": ["sender_role", "sender_name", "title", "file_name", "mime_type", "content_base64"],
        "properties": {
            "sender_role": {"type": "string", "enum": ["AEE_TEACHER", "TEACHER", "PARENT", "STUDENT"]},
            "sender_id": {"type": "integer", "minimum": 1, "nullable": True},
            "sender_name": {"type": "string", "minLength": 2, "example": "Prof. Helena Castro"},
            "student_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 1},
            "subject_name": {"type": "string", "nullable": True, "example": "Matemática"},
            "title": {"type": "string", "minLength": 2, "example": "Lista de Frações para Adaptação em Braile"},
            "description": {"type": "string", "nullable": True},
            "justification": {"type": "string", "nullable": True},
            "file_name": {"type": "string", "minLength": 1, "maxLength": 255, "example": "atividade_fracoes.pdf"},
            "mime_type": {
                "type": "string",
                "enum": [
                    "application/pdf",
                    "image/png",
                    "image/jpeg",
                    "image/jpg",
                    "text/plain",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ],
            },
            "content_base64": {"type": "string", "minLength": 4, "example": "JVBERi0xLjQK"},
        },
    },
    "AEEDocumentUpdateInput": {
        "type": "object",
        "additionalProperties": False,
        "required": ["accessibility_status"],
        "properties": {
            "accessibility_status": {"type": "string", "enum": ["PENDENTE", "EM_ADAPTACAO", "ACESSIBILIZADO"]},
            "accessible_notes": {"type": "string", "nullable": True},
        },
    },
    "AEESessionInput": {
        "type": "object",
        "additionalProperties": False,
        "required": ["student_id", "professional_id", "session_date", "summary"],
        "properties": {
            "student_id": {"type": "integer", "minimum": 1, "example": 1},
            "professional_id": {"type": "integer", "minimum": 1, "example": 3},
            "support_type_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 1},
            "session_date": {"type": "string", "format": "date", "example": "2026-04-10"},
            "bimester": {"type": "integer", "minimum": 1, "maximum": 4, "example": 2},
            "semester": {"type": "integer", "minimum": 1, "maximum": 2, "example": 1},
            "academic_year": {"type": "integer", "minimum": 2000, "maximum": 2100, "example": 2026},
            "present": {"type": "boolean", "example": True},
            "summary": {"type": "string", "minLength": 3, "example": "Atividade tátil com material dourado adaptado."},
            "evolution_notes": {"type": "string", "nullable": True},
        },
    },
    "PEICurricularAdaptationItem": {
        "type": "object",
        "additionalProperties": False,
        "required": ["subject", "adjusted_objectives", "methodological_strategies", "adapted_evaluation"],
        "properties": {
            "subject": {"type": "string", "minLength": 2, "example": "Matemática"},
            "adjusted_objectives": {"type": "string", "minLength": 2, "example": "Compreender frações simples com apoio concreto."},
            "methodological_strategies": {"type": "string", "minLength": 2, "example": "Uso de material dourado e prancha ampliada."},
            "adapted_evaluation": {"type": "string", "minLength": 2, "example": "Avaliação com fonte 18pt e tempo estendido."},
        },
    },
    "PEIPlanInput": {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "student_id",
            "academic_year",
            "responsible_aee_employee_id",
            "regular_teacher_name",
            "case_study_anamnesis",
            "student_strengths",
            "barriers_identified",
            "aee_plan_strategies",
            "short_term_goals",
        ],
        "properties": {
            "student_id": {"type": "integer", "minimum": 1, "example": 1},
            "academic_year": {"type": "integer", "minimum": 2000, "maximum": 2100, "example": 2026},
            "responsible_aee_employee_id": {"type": "integer", "minimum": 1, "example": 3},
            "school_name": {"type": "string", "nullable": True},
            "regular_teacher_name": {"type": "string", "minLength": 3, "example": "Prof. Helena Castro"},
            "support_professionals": {"type": "string", "nullable": True},
            "case_study_anamnesis": {"type": "string", "minLength": 3},
            "cid_or_diagnosis": {"type": "string", "nullable": True},
            "external_therapies": {"type": "string", "nullable": True},
            "communication_profile": {"type": "string", "nullable": True},
            "student_strengths": {"type": "string", "minLength": 3},
            "barriers_identified": {"type": "string", "minLength": 3},
            "aee_plan_strategies": {"type": "string", "minLength": 3},
            "assistive_technologies": {"type": "string", "nullable": True},
            "srm_activities": {"type": "string", "nullable": True},
            "weekly_frequency": {"type": "integer", "minimum": 1, "maximum": 5, "example": 2},
            "curricular_adaptations": {
                "type": "array",
                "items": {"$ref": "#/components/schemas/PEICurricularAdaptationItem"},
            },
            "short_term_goals": {"type": "string", "minLength": 3},
            "medium_term_goals": {"type": "string", "nullable": True},
            "long_term_goals": {"type": "string", "nullable": True},
            "family_agreements": {"type": "string", "nullable": True},
            "evaluation_criteria": {"type": "string", "nullable": True},
            "monitoring_notes": {"type": "string", "nullable": True},
            "status": {"type": "string", "enum": ["RASCUNHO", "PUBLICADO", "FINALIZADO"], "example": "PUBLICADO"},
        },
    },
    "PEIAnnualReportInput": {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "student_id",
            "academic_year",
            "responsible_aee_employee_id",
            "regular_teacher_name",
            "attendance_period",
            "initial_cognitive_synthesis",
            "pei_objectives_summary",
            "aee_actions_and_resources",
            "academic_progress",
        ],
        "properties": {
            "student_id": {"type": "integer", "minimum": 1, "example": 1},
            "academic_year": {"type": "integer", "minimum": 2000, "maximum": 2100, "example": 2026},
            "pei_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 1},
            "responsible_aee_employee_id": {"type": "integer", "minimum": 1, "example": 3},
            "regular_teacher_name": {"type": "string", "minLength": 3, "example": "Prof. Helena Castro"},
            "attendance_period": {"type": "string", "minLength": 3, "example": "Fevereiro a Dezembro de 2026"},
            "weekly_frequency": {"type": "integer", "minimum": 1, "maximum": 5, "example": 2},
            "initial_cognitive_synthesis": {"type": "string", "minLength": 3},
            "initial_communication_synthesis": {"type": "string", "nullable": True},
            "initial_motor_synthesis": {"type": "string", "nullable": True},
            "initial_socioaffective_synthesis": {"type": "string", "nullable": True},
            "pei_objectives_summary": {"type": "string", "minLength": 3},
            "aee_actions_and_resources": {"type": "string", "minLength": 3},
            "regular_class_and_family_articulation": {"type": "string", "nullable": True},
            "academic_progress": {"type": "string", "minLength": 3},
            "autonomy_and_socialization_progress": {"type": "string", "nullable": True},
            "persistent_challenges": {"type": "string", "nullable": True},
            "conclusive_opinion": {
                "type": "string",
                "enum": [
                    "PERMANENCIA_AEE",
                    "ADAPTACOES_CONTINUAS",
                    "ALTA_COM_ACOMPANHAMENTO",
                    "REAVALIACAO",
                ],
                "example": "PERMANENCIA_AEE",
            },
            "referrals_and_recommendations": {"type": "string", "nullable": True},
        },
    },
    "InclusivePracticeInput": {
        "type": "object",
        "additionalProperties": False,
        "required": ["student_id", "teacher_name", "subject", "practice_date", "practice_title", "adapted_methodology"],
        "properties": {
            "student_id": {"type": "integer", "minimum": 1, "example": 1},
            "teacher_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 1},
            "teacher_name": {"type": "string", "minLength": 2, "example": "Prof. Helena Castro"},
            "classroom_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 1},
            "subject": {"type": "string", "minLength": 2, "example": "Matemática"},
            "academic_year": {"type": "integer", "minimum": 2000, "maximum": 2100, "example": 2026},
            "practice_date": {"type": "string", "format": "date", "example": "2026-04-12"},
            "practice_title": {"type": "string", "minLength": 3, "example": "Estação de Frações com Texto Ampliado"},
            "adapted_methodology": {"type": "string", "minLength": 3},
            "accessibility_resources_used": {"type": "string", "nullable": True},
            "student_engagement": {"type": "string", "nullable": True},
            "observations": {"type": "string", "nullable": True},
        },
    },
    "FinalStrategyReportInput": {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "student_id",
            "teacher_name",
            "subject",
            "academic_year",
            "strategies_summary",
            "curricular_flexibilizations_applied",
            "evaluation_adaptations_applied",
            "results_achieved",
        ],
        "properties": {
            "student_id": {"type": "integer", "minimum": 1, "example": 1},
            "teacher_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 1},
            "teacher_name": {"type": "string", "minLength": 2, "example": "Prof. Helena Castro"},
            "classroom_id": {"type": "integer", "minimum": 1, "nullable": True, "example": 1},
            "subject": {"type": "string", "minLength": 2, "example": "Matemática"},
            "academic_year": {"type": "integer", "minimum": 2000, "maximum": 2100, "example": 2026},
            "strategies_summary": {"type": "string", "minLength": 3},
            "curricular_flexibilizations_applied": {"type": "string", "minLength": 3},
            "evaluation_adaptations_applied": {"type": "string", "minLength": 3},
            "results_achieved": {"type": "string", "minLength": 3},
            "recommendations_next_year": {"type": "string", "nullable": True},
        },
    },
}


def build_aee_openapi_paths(
    err_400: Callable[[str, str], Dict[str, Any]],
    err_404: Callable[[str], Dict[str, Any]],
    err_409: Callable[[str], Dict[str, Any]],
    path_int_param: Callable[[str, str], Dict[str, Any]],
    json_body: Callable[[Dict[str, Any], Any], Dict[str, Any]],
) -> Dict[str, Any]:
    """Constrói o mapa completo de endpoints OpenAPI 3.0.3 do módulo AEE."""
    tag_team = ["AEE - Gestão e Equipe"]
    tag_comm = ["AEE - Agendamentos e Comunicação"]
    tag_ped = ["AEE - PEI, Sessões e Inclusão"]

    return {
        "/api/aee/catalog": {
            "get": {
                "tags": tag_team,
                "summary": "Catálogo e Domínios do Módulo AEE",
                "description": "Retorna enums oficiais do AEE, profissionais lotados, tipos de suporte, estudantes e turmas.",
                "responses": {"200": {"description": "Catálogo completo do AEE"}},
            }
        },
        "/api/aee/professionals": {
            "get": {
                "tags": tag_team,
                "summary": "Consultar Equipe do AEE",
                "description": "Lista profissionais lotados no AEE, intérpretes de Libras, ledor/transcritor, cuidadores e SRM.",
                "responses": {"200": {"description": "Lista da equipe AEE"}},
            }
        },
        "/api/aee/professionals/schedules": {
            "get": {
                "tags": tag_team,
                "summary": "Listar Escalas dos Profissionais do AEE",
                "parameters": [_query_param("employee_id", "Filtrar por ID do profissional", {"type": "integer", "minimum": 1})],
                "responses": {"200": {"description": "Lista de escalas semanais"}, "400": err_400("employee_id", "Parâmetro inteiro inválido.")},
            },
            "post": {
                "tags": tag_team,
                "summary": "Cadastrar Escala de Profissional do AEE",
                "requestBody": json_body({"$ref": "#/components/schemas/AEEProfessionalScheduleInput"}, None),
                "responses": {
                    "201": {"description": "Escala cadastrada"},
                    "400": err_400("start_time", "Horário inválido."),
                    "404": err_404("Profissional não encontrado."),
                    "409": err_409("Choque de horário detectado para o profissional ou sala."),
                },
            },
        },
        "/api/aee/professionals/schedules/{schedule_id}": {
            "get": {
                "tags": tag_team,
                "summary": "Detalhar Escala de Profissional",
                "parameters": [path_int_param("schedule_id", "ID da escala")],
                "responses": {"200": {"description": "Escala encontrada"}, "400": err_400("schedule_id", "ID inválido."), "404": err_404("Escala não encontrada.")},
            },
            "put": {
                "tags": tag_team,
                "summary": "Atualizar Escala de Profissional",
                "parameters": [path_int_param("schedule_id", "ID da escala")],
                "requestBody": json_body({"$ref": "#/components/schemas/AEEProfessionalScheduleInput"}, None),
                "responses": {
                    "200": {"description": "Escala atualizada"},
                    "400": err_400("weekday", "Dia inválido."),
                    "404": err_404("Escala não encontrada."),
                    "409": err_409("Choque de horário detectado para o profissional ou sala."),
                },
            },
            "delete": {
                "tags": tag_team,
                "summary": "Remover Escala de Profissional",
                "parameters": [path_int_param("schedule_id", "ID da escala")],
                "responses": {"204": {"description": "Escala removida"}, "400": err_400("schedule_id", "ID inválido."), "404": err_404("Escala não encontrada.")},
            },
        },
        "/api/aee/support-types": {
            "get": {
                "tags": tag_team,
                "summary": "Listar Tipos de Atividade / Suporte do AEE",
                "parameters": [_query_param("active_only", "Somente tipos ativos", {"type": "boolean"})],
                "responses": {"200": {"description": "Tipos de suporte cadastrados"}, "400": err_400("active_only", "Parâmetro booleano inválido.")},
            },
            "post": {
                "tags": tag_team,
                "summary": "Cadastrar Tipo de Atividade / Suporte",
                "requestBody": json_body({"$ref": "#/components/schemas/AEESupportTypeInput"}, None),
                "responses": {"201": {"description": "Tipo de suporte cadastrado"}, "400": err_400("name", "Nome inválido.")},
            },
        },
        "/api/aee/support-types/{type_id}": {
            "get": {
                "tags": tag_team,
                "summary": "Detalhar Tipo de Suporte",
                "parameters": [path_int_param("type_id", "ID do tipo de suporte")],
                "responses": {"200": {"description": "Tipo encontrado"}, "400": err_400("type_id", "ID inválido."), "404": err_404("Tipo de suporte não encontrado.")},
            },
            "put": {
                "tags": tag_team,
                "summary": "Atualizar Tipo de Suporte",
                "parameters": [path_int_param("type_id", "ID do tipo de suporte")],
                "requestBody": json_body({"$ref": "#/components/schemas/AEESupportTypeInput"}, None),
                "responses": {"200": {"description": "Tipo atualizado"}, "400": err_400("category", "Categoria inválida."), "404": err_404("Tipo de suporte não encontrado.")},
            },
            "delete": {
                "tags": tag_team,
                "summary": "Remover Tipo de Suporte",
                "parameters": [path_int_param("type_id", "ID do tipo de suporte")],
                "responses": {"204": {"description": "Tipo removido"}, "400": err_400("type_id", "ID inválido."), "404": err_404("Tipo de suporte não encontrado.")},
            },
        },
        "/api/aee/students": {
            "get": {
                "tags": tag_team,
                "summary": "Consultar Alunos no AEE",
                "parameters": [
                    _query_param("q", "Busca por nome ou matrícula", {"type": "string"}),
                    _query_param("status", "Status no AEE", {"type": "string", "enum": ["ATIVO", "CONCLUIDO", "SUSPENSO"]}),
                    _query_param("disability_category", "Filtrar por categoria de deficiência", {"type": "string"}),
                ],
                "responses": {"200": {"description": "Estudantes acompanhados no AEE com pictogramas/deficiências e laudos"}},
            },
            "post": {
                "tags": tag_team,
                "summary": "Matricular Estudante no AEE",
                "requestBody": json_body({"$ref": "#/components/schemas/AEEStudentEnrollmentCreateInput"}, None),
                "responses": {
                    "201": {"description": "Estudante vinculado ao AEE"},
                    "400": err_400("student_id", "Identificador obrigatório."),
                    "404": err_404("Estudante não encontrado."),
                    "409": err_409("Estudante já cadastrado no AEE."),
                },
            },
        },
        "/api/aee/students/{student_id}": {
            "get": {
                "tags": tag_team,
                "summary": "Consultar Ficha Inclusiva Completa do Aluno no AEE",
                "parameters": [path_int_param("student_id", "ID do estudante")],
                "responses": {"200": {"description": "Ficha do aluno no AEE em sincronia com a Secretaria"}, "400": err_400("student_id", "ID inválido."), "404": err_404("Estudante não encontrado.")},
            },
            "put": {
                "tags": tag_team,
                "summary": "Atualizar Matrícula do Aluno no AEE",
                "parameters": [path_int_param("student_id", "ID do estudante")],
                "requestBody": json_body({"$ref": "#/components/schemas/AEEStudentEnrollmentUpdateInput"}, None),
                "responses": {"200": {"description": "Vínculo no AEE atualizado"}, "400": err_400("weekly_frequency", "Frequência semanal inválida."), "404": err_404("Matrícula no AEE não encontrada.")},
            },
            "delete": {
                "tags": tag_team,
                "summary": "Remover Vínculo do Aluno no AEE",
                "parameters": [path_int_param("student_id", "ID do estudante")],
                "responses": {"204": {"description": "Vínculo removido"}, "400": err_400("student_id", "ID inválido."), "404": err_404("Matrícula no AEE não encontrada.")},
            },
        },
        "/api/aee/students/{student_id}/disability-profile": {
            "put": {
                "tags": tag_team,
                "summary": "Editar Dados de Deficiência e Acessibilidade em Sincronia com a Secretaria",
                "parameters": [path_int_param("student_id", "ID do estudante")],
                "requestBody": json_body({"$ref": "#/components/schemas/AEEDisabilityProfileSyncInput"}, None),
                "responses": {"200": {"description": "Perfil inclusivo atualizado e sincronizado com a Secretaria"}, "400": err_400("disabilities", "Bloco inclusivo inválido."), "404": err_404("Estudante não encontrado.")},
            }
        },
        "/api/aee/students/{student_id}/medical-report": {
            "get": {
                "tags": tag_team,
                "summary": "Listar Laudos Médicos do Aluno (Sincronia AEE <-> Secretaria)",
                "parameters": [
                    path_int_param("student_id", "ID do estudante"),
                    _query_param("report_id", "Se informado, retorna download binário do laudo", {"type": "integer", "minimum": 1}),
                ],
                "responses": {"200": {"description": "Lista de laudos compartilhada com a Secretaria"}, "400": err_400("student_id", "ID inválido."), "404": err_404("Estudante não encontrado.")},
            },
            "post": {
                "tags": tag_team,
                "summary": "Anexar Laudo Médico via AEE (Sincronizado com a Secretaria)",
                "parameters": [path_int_param("student_id", "ID do estudante")],
                "requestBody": json_body({"$ref": "#/components/schemas/MedicalReportUpload"}, None),
                "responses": {"201": {"description": "Laudo médico anexado"}, "400": err_400("file_name", "Arquivo inválido."), "404": err_404("Estudante não encontrado.")},
            },
            "delete": {
                "tags": tag_team,
                "summary": "Remover Laudo Médico via AEE",
                "parameters": [
                    path_int_param("student_id", "ID do estudante"),
                    _query_param("report_id", "ID do laudo específico (opcional)", {"type": "integer", "minimum": 1}),
                ],
                "responses": {"204": {"description": "Laudo removido"}, "400": err_400("student_id", "ID inválido."), "404": err_404("Laudo médico não encontrado.")},
            },
        },
        "/api/aee/students/{student_id}/medical-report/{report_id}": {
            "delete": {
                "tags": tag_team,
                "summary": "Remover Laudo Médico Específico via AEE",
                "parameters": [path_int_param("student_id", "ID do estudante"), path_int_param("report_id", "ID do laudo")],
                "responses": {"204": {"description": "Laudo removido"}, "400": err_400("report_id", "ID inválido."), "404": err_404("Laudo médico não encontrado.")},
            }
        },
        "/api/aee/students/{student_id}/medical-report/{report_id}/download": {
            "get": {
                "tags": tag_team,
                "summary": "Download Binário de Laudo Médico via AEE",
                "parameters": [path_int_param("student_id", "ID do estudante"), path_int_param("report_id", "ID do laudo")],
                "responses": {"200": {"description": "Arquivo binário do laudo"}, "400": err_400("report_id", "ID inválido."), "404": err_404("Laudo médico não encontrado.")},
            }
        },
        "/api/aee/student-schedules": {
            "get": {
                "tags": tag_team,
                "summary": "Listar Horários de Atendimento dos Alunos no AEE",
                "parameters": [
                    _query_param("student_id", "Filtrar por aluno", {"type": "integer", "minimum": 1}),
                    _query_param("employee_id", "Filtrar por profissional", {"type": "integer", "minimum": 1}),
                ],
                "responses": {"200": {"description": "Grade de atendimentos no AEE"}},
            },
            "post": {
                "tags": tag_team,
                "summary": "Cadastrar Horário de Atendimento do Aluno no AEE",
                "requestBody": json_body({"$ref": "#/components/schemas/AEEStudentScheduleInput"}, None),
                "responses": {
                    "201": {"description": "Horário cadastrado"},
                    "400": err_400("start_time", "Horário inválido."),
                    "404": err_404("Estudante ou profissional não encontrado."),
                    "409": err_409("Choque de horário para estudante, profissional ou sala no mesmo dia."),
                },
            },
        },
        "/api/aee/student-schedules/{item_id}": {
            "get": {
                "tags": tag_team,
                "summary": "Detalhar Horário de Atendimento do Aluno",
                "parameters": [path_int_param("item_id", "ID do horário")],
                "responses": {"200": {"description": "Horário encontrado"}, "400": err_400("item_id", "ID inválido."), "404": err_404("Horário não encontrado.")},
            },
            "put": {
                "tags": tag_team,
                "summary": "Atualizar Horário de Atendimento do Aluno",
                "parameters": [path_int_param("item_id", "ID do horário")],
                "requestBody": json_body({"$ref": "#/components/schemas/AEEStudentScheduleInput"}, None),
                "responses": {
                    "200": {"description": "Horário atualizado"},
                    "400": err_400("start_time", "Horário inválido."),
                    "404": err_404("Horário não encontrado."),
                    "409": err_409("Choque de horário para estudante, profissional ou sala no mesmo dia."),
                },
            },
            "delete": {
                "tags": tag_team,
                "summary": "Remover Horário de Atendimento do Aluno",
                "parameters": [path_int_param("item_id", "ID do horário")],
                "responses": {"204": {"description": "Horário removido"}, "400": err_400("item_id", "ID inválido."), "404": err_404("Horário não encontrado.")},
            },
        },
        "/api/aee/slots": {
            "get": {
                "tags": tag_comm,
                "summary": "Listar Horários Disponibilizados para Chamados/Agendamentos",
                "parameters": [
                    _query_param("available_only", "Somente horários livres", {"type": "boolean"}),
                    _query_param("service_type", "Filtrar por tipo de serviço/profissional", {"type": "string"}),
                ],
                "responses": {"200": {"description": "Agenda disponível da equipe AEE"}},
            },
            "post": {
                "tags": tag_comm,
                "summary": "Disponibilizar Horário para Agendamento no AEE",
                "requestBody": json_body({"$ref": "#/components/schemas/AEEAvailabilitySlotInput"}, None),
                "responses": {"201": {"description": "Slot disponibilizado"}, "400": err_400("slot_date", "Data inválida."), "404": err_404("Profissional não encontrado.")},
            },
        },
        "/api/aee/slots/{slot_id}": {
            "get": {
                "tags": tag_comm,
                "summary": "Detalhar Slot Disponibilizado",
                "parameters": [path_int_param("slot_id", "ID do slot")],
                "responses": {"200": {"description": "Slot encontrado"}, "400": err_400("slot_id", "ID inválido."), "404": err_404("Slot não encontrado.")},
            },
            "put": {
                "tags": tag_comm,
                "summary": "Atualizar Slot Disponibilizado",
                "parameters": [path_int_param("slot_id", "ID do slot")],
                "requestBody": json_body({"$ref": "#/components/schemas/AEEAvailabilitySlotInput"}, None),
                "responses": {"200": {"description": "Slot atualizado"}, "400": err_400("slot_date", "Data inválida."), "404": err_404("Slot não encontrado.")},
            },
            "delete": {
                "tags": tag_comm,
                "summary": "Remover Slot Disponibilizado",
                "parameters": [path_int_param("slot_id", "ID do slot")],
                "responses": {"204": {"description": "Slot removido"}, "400": err_400("slot_id", "ID inválido."), "404": err_404("Slot não encontrado.")},
            },
        },
        "/api/aee/appointments": {
            "get": {
                "tags": tag_comm,
                "summary": "Listar Chamados e Agendamentos no AEE",
                "parameters": [
                    _query_param("student_id", "Filtrar por aluno", {"type": "integer", "minimum": 1}),
                    _query_param("requester_role", "Filtrar por papel solicitante", {"type": "string", "enum": ["AEE_TEACHER", "TEACHER", "PARENT", "STUDENT"]}),
                    _query_param("status", "Filtrar por status", {"type": "string", "enum": ["PENDENTE", "CONFIRMADO", "CONCLUIDO", "CANCELADO"]}),
                ],
                "responses": {"200": {"description": "Lista de agendamentos e solicitações"}},
            },
            "post": {
                "tags": tag_comm,
                "summary": "Solicitar Agendamento / Intérprete / Reunião no AEE",
                "description": "Reserva atomicamente um horário disponibilizado (`slot_id`) ou registra chamado livre, retornando 409 se o slot já estiver reservado.",
                "requestBody": json_body({"$ref": "#/components/schemas/AEEAppointmentCreateInput"}, None),
                "responses": {
                    "201": {"description": "Agendamento registrado"},
                    "400": err_400("justification", "Justificativa obrigatória ou horário divergente do slot."),
                    "403": {"description": "Perfil solicitante incompatível com o público-alvo do horário"},
                    "404": err_404("Slot ou aluno não encontrado."),
                    "409": err_409("Horário selecionado não está mais disponível para reserva."),
                },
            },
        },
        "/api/aee/appointments/{appointment_id}": {
            "get": {
                "tags": tag_comm,
                "summary": "Detalhar Agendamento",
                "parameters": [path_int_param("appointment_id", "ID do agendamento")],
                "responses": {"200": {"description": "Agendamento encontrado"}, "400": err_400("appointment_id", "ID inválido."), "404": err_404("Agendamento não encontrado.")},
            },
            "put": {
                "tags": tag_comm,
                "summary": "Responder ou Atualizar Status do Agendamento",
                "parameters": [path_int_param("appointment_id", "ID do agendamento")],
                "requestBody": json_body({"$ref": "#/components/schemas/AEEAppointmentUpdateInput"}, None),
                "responses": {"200": {"description": "Agendamento atualizado"}, "400": err_400("status", "Status inválido."), "404": err_404("Agendamento não encontrado.")},
            },
            "delete": {
                "tags": tag_comm,
                "summary": "Excluir Agendamento",
                "parameters": [path_int_param("appointment_id", "ID do agendamento")],
                "responses": {"204": {"description": "Agendamento excluído"}, "400": err_400("appointment_id", "ID inválido."), "404": err_404("Agendamento não encontrado.")},
            },
        },
        "/api/aee/messages": {
            "get": {
                "tags": tag_comm,
                "summary": "Consultar Mensagens do Módulo AEE",
                "parameters": [
                    _query_param("student_id", "Filtrar por aluno", {"type": "integer", "minimum": 1}),
                    _query_param("role", "Filtrar mensagens enviadas ou recebidas por papel", {"type": "string"}),
                ],
                "responses": {"200": {"description": "Caixa de mensagens do AEE"}},
            },
            "post": {
                "tags": tag_comm,
                "summary": "Enviar Mensagem ao/do AEE",
                "requestBody": json_body({"$ref": "#/components/schemas/AEEMessageInput"}, None),
                "responses": {"201": {"description": "Mensagem enviada"}, "400": err_400("content", "Mensagem obrigatória.")},
            },
        },
        "/api/aee/messages/{message_id}/read": {
            "post": {
                "tags": tag_comm,
                "summary": "Marcar Mensagem do AEE como Lida",
                "parameters": [path_int_param("message_id", "ID da mensagem")],
                "responses": {"200": {"description": "Mensagem marcada como lida"}, "400": err_400("message_id", "ID inválido."), "404": err_404("Mensagem não encontrada.")},
            }
        },
        "/api/aee/messages/{message_id}": {
            "delete": {
                "tags": tag_comm,
                "summary": "Excluir Mensagem do AEE",
                "parameters": [path_int_param("message_id", "ID da mensagem")],
                "responses": {"204": {"description": "Mensagem excluída"}, "400": err_400("message_id", "ID inválido."), "404": err_404("Mensagem não encontrada.")},
            }
        },
        "/api/aee/documents": {
            "get": {
                "tags": tag_comm,
                "summary": "Listar Documentos e Materiais Didáticos para Acessibilização",
                "parameters": [
                    _query_param("student_id", "Filtrar por aluno", {"type": "integer", "minimum": 1}),
                    _query_param("sender_role", "Filtrar por papel remetente", {"type": "string"}),
                ],
                "responses": {"200": {"description": "Documentos enviados ao AEE"}},
            },
            "post": {
                "tags": tag_comm,
                "summary": "Enviar Documento ou Material Didático para Acessibilização",
                "requestBody": json_body({"$ref": "#/components/schemas/AEEDocumentUploadInput"}, None),
                "responses": {
                    "201": {"description": "Arquivo enviado com checksum SHA-256"},
                    "400": err_400("file_name", "Arquivo inválido."),
                    "404": err_404("Estudante não encontrado."),
                    "413": {
                        "description": "Corpo da requisição excede o limite máximo de 8 MB",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/PayloadTooLargeError413"}
                            }
                        },
                    },
                },
            },
        },
        "/api/aee/documents/{doc_id}": {
            "put": {
                "tags": tag_comm,
                "summary": "Atualizar Status de Acessibilização do Material",
                "parameters": [path_int_param("doc_id", "ID do documento")],
                "requestBody": json_body({"$ref": "#/components/schemas/AEEDocumentUpdateInput"}, None),
                "responses": {"200": {"description": "Status atualizado"}, "400": err_400("accessibility_status", "Status inválido."), "404": err_404("Documento não encontrado.")},
            },
            "delete": {
                "tags": tag_comm,
                "summary": "Remover Documento Compartilhado",
                "parameters": [path_int_param("doc_id", "ID do documento")],
                "responses": {"204": {"description": "Documento removido"}, "400": err_400("doc_id", "ID inválido."), "404": err_404("Documento não encontrado.")},
            },
        },
        "/api/aee/documents/{doc_id}/download": {
            "get": {
                "tags": tag_comm,
                "summary": "Download Binário de Documento/Material Compartilhado",
                "parameters": [path_int_param("doc_id", "ID do documento")],
                "responses": {"200": {"description": "Conteúdo binário original"}, "400": err_400("doc_id", "ID inválido."), "404": err_404("Documento não encontrado.")},
            }
        },
        "/api/aee/sessions": {
            "get": {
                "tags": tag_ped,
                "summary": "Consultar Atendimentos Realizados no AEE",
                "parameters": [
                    _query_param("student_id", "Filtrar por aluno", {"type": "integer", "minimum": 1}),
                    _query_param("classroom_id", "Filtrar por turma", {"type": "integer", "minimum": 1}),
                    _query_param("series_year", "Filtrar por série (ex: 6º Ano)", {"type": "string"}),
                    _query_param("academic_year", "Filtrar por ano letivo", {"type": "integer"}),
                    _query_param("month", "Filtrar por mês (1-12)", {"type": "integer"}),
                    _query_param("bimester", "Filtrar por bimestre (1-4)", {"type": "integer"}),
                    _query_param("semester", "Filtrar por semestre (1-2)", {"type": "integer"}),
                    _query_param("disability_category", "Filtrar por deficiência", {"type": "string"}),
                    _query_param("support_type_id", "Filtrar por tipo de suporte", {"type": "integer"}),
                    _query_param("professional_id", "Filtrar por profissional", {"type": "integer"}),
                    _query_param("present", "Filtrar por presença", {"type": "boolean"}),
                ],
                "responses": {"200": {"description": "Sessões filtradas"}},
            },
            "post": {
                "tags": tag_ped,
                "summary": "Registrar Sessão de Atendimento no AEE",
                "requestBody": json_body({"$ref": "#/components/schemas/AEESessionInput"}, None),
                "responses": {"201": {"description": "Atendimento registrado"}, "400": err_400("summary", "Resumo obrigatório."), "404": err_404("Estudante ou profissional não encontrado.")},
            },
        },
        "/api/aee/sessions/{session_id}": {
            "get": {
                "tags": tag_ped,
                "summary": "Detalhar Sessão de Atendimento",
                "parameters": [path_int_param("session_id", "ID da sessão")],
                "responses": {"200": {"description": "Sessão encontrada"}, "400": err_400("session_id", "ID inválido."), "404": err_404("Sessão não encontrada.")},
            },
            "put": {
                "tags": tag_ped,
                "summary": "Atualizar Sessão de Atendimento",
                "parameters": [path_int_param("session_id", "ID da sessão")],
                "requestBody": json_body({"$ref": "#/components/schemas/AEESessionInput"}, None),
                "responses": {"200": {"description": "Sessão atualizada"}, "400": err_400("summary", "Resumo obrigatório."), "404": err_404("Sessão não encontrada.")},
            },
            "delete": {
                "tags": tag_ped,
                "summary": "Remover Sessão de Atendimento",
                "parameters": [path_int_param("session_id", "ID da sessão")],
                "responses": {"204": {"description": "Sessão removida"}, "400": err_400("session_id", "ID inválido."), "404": err_404("Sessão não encontrada.")},
            },
        },
        "/api/aee/reports/attendances": {
            "get": {
                "tags": tag_ped,
                "summary": "Relatório Consolidado Multi-Filtro de Atendimentos do AEE",
                "description": "Gera totais (presenças, faltas, taxa de presença) e agrupamentos por deficiência, aluno e mês/bimestre/semestre/série.",
                "parameters": [
                    _query_param("student_id", "Filtrar por aluno", {"type": "integer", "minimum": 1}),
                    _query_param("classroom_id", "Filtrar por turma", {"type": "integer", "minimum": 1}),
                    _query_param("series_year", "Filtrar por série", {"type": "string"}),
                    _query_param("academic_year", "Filtrar por ano letivo", {"type": "integer"}),
                    _query_param("month", "Filtrar por mês (1 a 12)", {"type": "integer", "minimum": 1, "maximum": 12}),
                    _query_param("bimester", "Filtrar por bimestre (1 a 4)", {"type": "integer", "minimum": 1, "maximum": 4}),
                    _query_param("semester", "Filtrar por semestre (1 ou 2)", {"type": "integer", "minimum": 1, "maximum": 2}),
                    _query_param("disability_category", "Filtrar por categoria de deficiência", {"type": "string"}),
                    _query_param("support_type_id", "Filtrar por tipo de suporte", {"type": "integer"}),
                    _query_param("professional_id", "Filtrar por profissional", {"type": "integer"}),
                    _query_param("present", "Filtrar por presença", {"type": "boolean"}),
                ],
                "responses": {
                    "200": {"description": "Relatório consolidado e lista de registros"},
                    "400": err_400("month", "Parâmetro de filtro fora da faixa permitida."),
                },
            }
        },
        "/api/aee/pei": {
            "get": {
                "tags": tag_ped,
                "summary": "Listar Planos Educacionais Individualizados (PEI)",
                "parameters": [
                    _query_param("student_id", "Filtrar por aluno", {"type": "integer", "minimum": 1}),
                    _query_param("academic_year", "Filtrar por ano letivo", {"type": "integer"}),
                ],
                "responses": {"200": {"description": "Lista de PEIs"}},
            },
            "post": {
                "tags": tag_ped,
                "summary": "Criar Plano Educacional Individualizado (PEI)",
                "requestBody": json_body({"$ref": "#/components/schemas/PEIPlanInput"}, None),
                "responses": {"201": {"description": "PEI salvo"}, "400": err_400("short_term_goals", "Metas obrigatórias."), "404": err_404("Estudante ou profissional não encontrado.")},
            },
        },
        "/api/aee/pei/{pei_id}": {
            "get": {
                "tags": tag_ped,
                "summary": "Visualizar PEI por ID",
                "parameters": [path_int_param("pei_id", "ID do PEI")],
                "responses": {"200": {"description": "PEI completo com adaptações curriculares"}, "400": err_400("pei_id", "ID inválido."), "404": err_404("PEI não encontrado.")},
            },
            "put": {
                "tags": tag_ped,
                "summary": "Atualizar PEI",
                "parameters": [path_int_param("pei_id", "ID do PEI")],
                "requestBody": json_body({"$ref": "#/components/schemas/PEIPlanInput"}, None),
                "responses": {"200": {"description": "PEI atualizado"}, "400": err_400("short_term_goals", "Metas obrigatórias."), "404": err_404("PEI não encontrado.")},
            },
            "delete": {
                "tags": tag_ped,
                "summary": "Remover PEI",
                "parameters": [path_int_param("pei_id", "ID do PEI")],
                "responses": {"204": {"description": "PEI removido"}, "400": err_400("pei_id", "ID inválido."), "404": err_404("PEI não encontrado.")},
            },
        },
        "/api/aee/pei/{pei_id}/export": {
            "get": {
                "tags": tag_ped,
                "summary": "Exportar Arquivo Oficial do PEI (HTML imprimível, DOC Word-HTML ou Markdown sanitizado)",
                "parameters": [
                    path_int_param("pei_id", "ID do PEI"),
                    _query_param("format", "Formato de saída (`html`, `doc` Word-HTML compatível ou `md` sanitizado)", {"type": "string", "enum": ["html", "doc", "md"], "default": "html"}),
                ],
                "responses": {"200": {"description": "Download do documento formatado do PEI"}, "400": err_400("format", "Formato inválido."), "404": err_404("PEI não encontrado.")},
            }
        },
        "/api/aee/pei-annual-reports": {
            "get": {
                "tags": tag_ped,
                "summary": "Listar Relatórios Anuais do PEI",
                "parameters": [
                    _query_param("student_id", "Filtrar por aluno", {"type": "integer", "minimum": 1}),
                    _query_param("academic_year", "Filtrar por ano letivo", {"type": "integer"}),
                ],
                "responses": {"200": {"description": "Relatórios anuais cadastrados"}},
            },
            "post": {
                "tags": tag_ped,
                "summary": "Elaborar Relatório Anual do PEI",
                "requestBody": json_body({"$ref": "#/components/schemas/PEIAnnualReportInput"}, None),
                "responses": {"201": {"description": "Relatório anual salvo"}, "400": err_400("academic_progress", "Campo obrigatório."), "404": err_404("Estudante, PEI ou profissional não encontrado.")},
            },
        },
        "/api/aee/pei-annual-reports/{report_id}": {
            "get": {
                "tags": tag_ped,
                "summary": "Detalhar Relatório Anual do PEI",
                "parameters": [path_int_param("report_id", "ID do relatório anual")],
                "responses": {"200": {"description": "Relatório anual"}, "400": err_400("report_id", "ID inválido."), "404": err_404("Relatório anual não encontrado.")},
            },
            "put": {
                "tags": tag_ped,
                "summary": "Atualizar Relatório Anual do PEI",
                "parameters": [path_int_param("report_id", "ID do relatório anual")],
                "requestBody": json_body({"$ref": "#/components/schemas/PEIAnnualReportInput"}, None),
                "responses": {"200": {"description": "Relatório anual atualizado"}, "400": err_400("academic_progress", "Campo obrigatório."), "404": err_404("Relatório anual não encontrado.")},
            },
            "delete": {
                "tags": tag_ped,
                "summary": "Remover Relatório Anual do PEI",
                "parameters": [path_int_param("report_id", "ID do relatório anual")],
                "responses": {"204": {"description": "Relatório anual removido"}, "400": err_400("report_id", "ID inválido."), "404": err_404("Relatório anual não encontrado.")},
            },
        },
        "/api/aee/pei-annual-reports/{report_id}/export": {
            "get": {
                "tags": tag_ped,
                "summary": "Exportar Relatório Anual do PEI (HTML, DOC ou Markdown)",
                "parameters": [
                    path_int_param("report_id", "ID do relatório anual"),
                    _query_param("format", "Formato de saída", {"type": "string", "enum": ["html", "doc", "md"], "default": "html"}),
                ],
                "responses": {"200": {"description": "Download do relatório anual formatado"}, "400": err_400("format", "Formato inválido."), "404": err_404("Relatório anual não encontrado.")},
            }
        },
        "/api/aee/teacher/students-with-disabilities": {
            "get": {
                "tags": tag_ped,
                "summary": "Consultar Alunos com Deficiência nas Turmas do Professor Regente",
                "parameters": [_query_param("teacher_id", "Filtrar turmas pelo docente", {"type": "integer", "minimum": 1})],
                "responses": {"200": {"description": "Alunos com deficiência das turmas e resumo do PEI"}},
            }
        },
        "/api/aee/inclusive-practices": {
            "get": {
                "tags": tag_ped,
                "summary": "Listar Práticas Educacionais Acessíveis Implementadas em Sala",
                "parameters": [
                    _query_param("student_id", "Filtrar por aluno", {"type": "integer", "minimum": 1}),
                    _query_param("teacher_id", "Filtrar por professor", {"type": "integer", "minimum": 1}),
                ],
                "responses": {"200": {"description": "Lista de práticas inclusivas registradas"}},
            },
            "post": {
                "tags": tag_ped,
                "summary": "Registrar Prática Educacional Acessível do Regente",
                "requestBody": json_body({"$ref": "#/components/schemas/InclusivePracticeInput"}, None),
                "responses": {"201": {"description": "Prática registrada"}, "400": err_400("practice_title", "Título obrigatório."), "404": err_404("Estudante ou turma não encontrado.")},
            },
        },
        "/api/aee/inclusive-practices/{practice_id}": {
            "get": {
                "tags": tag_ped,
                "summary": "Detalhar Prática Acessível",
                "parameters": [path_int_param("practice_id", "ID da prática")],
                "responses": {"200": {"description": "Prática encontrada"}, "400": err_400("practice_id", "ID inválido."), "404": err_404("Prática não encontrada.")},
            },
            "put": {
                "tags": tag_ped,
                "summary": "Atualizar Prática Acessível",
                "parameters": [path_int_param("practice_id", "ID da prática")],
                "requestBody": json_body({"$ref": "#/components/schemas/InclusivePracticeInput"}, None),
                "responses": {"200": {"description": "Prática atualizada"}, "400": err_400("adapted_methodology", "Metodologia obrigatória."), "404": err_404("Prática não encontrada.")},
            },
            "delete": {
                "tags": tag_ped,
                "summary": "Remover Prática Acessível",
                "parameters": [path_int_param("practice_id", "ID da prática")],
                "responses": {"204": {"description": "Prática removida"}, "400": err_400("practice_id", "ID inválido."), "404": err_404("Prática não encontrada.")},
            },
        },
        "/api/aee/final-strategy-reports": {
            "get": {
                "tags": tag_ped,
                "summary": "Listar Relatórios Finais de Estratégias Educacionais Acessíveis",
                "parameters": [
                    _query_param("student_id", "Filtrar por aluno", {"type": "integer", "minimum": 1}),
                    _query_param("teacher_id", "Filtrar por docente", {"type": "integer", "minimum": 1}),
                ],
                "responses": {"200": {"description": "Lista de relatórios finais de estratégias"}},
            },
            "post": {
                "tags": tag_ped,
                "summary": "Elaborar Relatório Final de Estratégias Acessíveis",
                "requestBody": json_body({"$ref": "#/components/schemas/FinalStrategyReportInput"}, None),
                "responses": {"201": {"description": "Relatório final salvo"}, "400": err_400("strategies_summary", "Resumo obrigatório."), "404": err_404("Estudante ou turma não encontrado.")},
            },
        },
        "/api/aee/final-strategy-reports/{report_id}": {
            "get": {
                "tags": tag_ped,
                "summary": "Detalhar Relatório Final de Estratégias",
                "parameters": [path_int_param("report_id", "ID do relatório")],
                "responses": {"200": {"description": "Relatório encontrado"}, "400": err_400("report_id", "ID inválido."), "404": err_404("Relatório não encontrado.")},
            },
            "put": {
                "tags": tag_ped,
                "summary": "Atualizar Relatório Final de Estratégias",
                "parameters": [path_int_param("report_id", "ID do relatório")],
                "requestBody": json_body({"$ref": "#/components/schemas/FinalStrategyReportInput"}, None),
                "responses": {"200": {"description": "Relatório atualizado"}, "400": err_400("results_achieved", "Resultados obrigatórios."), "404": err_404("Relatório não encontrado.")},
            },
            "delete": {
                "tags": tag_ped,
                "summary": "Remover Relatório Final de Estratégias",
                "parameters": [path_int_param("report_id", "ID do relatório")],
                "responses": {"204": {"description": "Relatório removido"}, "400": err_400("report_id", "ID inválido."), "404": err_404("Relatório não encontrado.")},
            },
        },
        "/api/aee/final-strategy-reports/{report_id}/export": {
            "get": {
                "tags": tag_ped,
                "summary": "Exportar Relatório Final de Estratégias (HTML, DOC ou Markdown)",
                "parameters": [
                    path_int_param("report_id", "ID do relatório"),
                    _query_param("format", "Formato de saída", {"type": "string", "enum": ["html", "doc", "md"], "default": "html"}),
                ],
                "responses": {"200": {"description": "Download do relatório final formatado"}, "400": err_400("format", "Formato inválido."), "404": err_404("Relatório não encontrado.")},
            }
        },
    }
