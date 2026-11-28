"""
Testes unitários das entidades de domínio e migração SQLite do módulo AEE (Etapa 2).
"""
import sqlite3
import pytest

from src.domain.models import (
    AEEAppointment,
    AEEAvailabilitySlot,
    AEEProfessionalSchedule,
    AEERequesterRole,
    AEEServiceRequestType,
    AEESessionLog,
    AEEStatus,
    AEEStudentEnrollment,
    AEEStudentSchedule,
    AEESupportCategory,
    AEESupportType,
    FinalStrategyReport,
    InclusivePractice,
    PEIConclusiveOpinion,
    PEIAnnualReport,
    PEIDocumentStatus,
    PEIPlan,
    Shift,
    Weekday,
)
from src.infrastructure.database import DatabaseManager
from src.presentation.seed_data import ensure_database_initialized
from src.utils import validar_data_iso, validar_horario_hhmm


def test_utils_data_iso_e_horario_hhmm():
    assert validar_data_iso("2026-08-15") is True
    assert validar_data_iso("2026-02-30") is False
    assert validar_horario_hhmm("08:30") is True
    assert validar_horario_hhmm("24:00") is False
    assert validar_horario_hhmm("08:60") is False


def test_aee_domain_entities_validos_e_invariantes():
    sched = AEEProfessionalSchedule(
        employee_id=1,
        role_in_aee="Docente AEE",
        weekday=Weekday.SEGUNDA,
        shift=Shift.TARDE,
        start_time="13:30",
        end_time="17:00",
    )
    assert sched.location == "Sala de Recursos Multifuncionais"

    with pytest.raises(ValueError, match="posterior"):
        AEEProfessionalSchedule(
            employee_id=1,
            role_in_aee="Docente AEE",
            weekday=Weekday.SEGUNDA,
            shift=Shift.TARDE,
            start_time="17:00",
            end_time="13:30",
        )

    sup = AEESupportType(
        name="Estimulação Cognitiva",
        category=AEESupportCategory.ATENDIMENTO_INDIVIDUAL,
        description="Atendimento em Sala de Recursos Multifuncionais",
    )
    assert sup.name == "Estimulação Cognitiva"

    enr = AEEStudentEnrollment(student_id=1, start_date="2026-03-01", weekly_frequency=2)
    assert enr.status == AEEStatus.ATIVO

    with pytest.raises(ValueError, match="Frequência semanal"):
        AEEStudentEnrollment(student_id=1, start_date="2026-03-01", weekly_frequency=6)

    st_sched = AEEStudentSchedule(
        student_id=1,
        employee_id=1,
        weekday=Weekday.QUARTA,
        start_time="14:00",
        end_time="15:00",
    )
    assert st_sched.weekday == Weekday.QUARTA

    slot = AEEAvailabilitySlot(
        employee_id=1,
        service_type=AEEServiceRequestType.INTERPRETE_LIBRAS,
        slot_date="2026-09-10",
        start_time="09:00",
        end_time="10:00",
        target_audience="docentes",
    )
    assert slot.target_audience == "DOCENTES"

    appt = AEEAppointment(
        requester_role=AEERequesterRole.TEACHER,
        requester_name="Prof. Carlos Mendes",
        requested_service=AEEServiceRequestType.INTERPRETE_LIBRAS,
        justification="Seminário de Ciências com aluno surdo",
        appointment_date="2026-09-10",
        start_time="09:00",
        end_time="10:00",
    )
    assert appt.status.value == "PENDENTE"

    sess = AEESessionLog(
        student_id=1,
        professional_id=1,
        session_date="2026-09-10",
        bimester=3,
        semester=2,
        academic_year=2026,
        summary="Atividade com prancha de comunicação alternativa.",
    )
    assert sess.present is True


def test_pei_relatorio_anual_e_estrategias_regente():
    pei = PEIPlan(
        student_id=1,
        academic_year=2026,
        responsible_aee_employee_id=1,
        regular_teacher_name="Prof. Carlos Mendes",
        case_study_anamnesis="Estudante em alfabetização com baixa visão e bom raciocínio lógico.",
        student_strengths="Participação oral ativa e interesse em jogos de lógica.",
        barriers_identified="Necessidade de ampliação de fontes e alto contraste em impressos.",
        aee_plan_strategies="Uso de lupa eletrônica, material ampliado fonte 18 e audiodescrição.",
        short_term_goals="Ampliar autonomia na leitura de enunciados matemáticos.",
        curricular_adaptations=[
            {
                "subject": "Matemática",
                "adjusted_objectives": "Resolver equações com apoio visual ampliado",
                "methodological_strategies": "Uso de material concreto e gráficos contrastados",
                "adapted_evaluation": "Tempo estendido e leitura assistida",
            }
        ],
    )
    assert pei.status == PEIDocumentStatus.PUBLICADO

    annual = PEIAnnualReport(
        student_id=1,
        academic_year=2026,
        responsible_aee_employee_id=1,
        regular_teacher_name="Prof. Carlos Mendes",
        attendance_period="03/2026 a 12/2026",
        initial_cognitive_synthesis="Boa compreensão conceitual com barreira de leitura visual.",
        pei_objectives_summary="Acesso autônomo a textos e resolução de problemas.",
        aee_actions_and_resources="Sala de Recursos com ampliador e pranchas contrastadas.",
        academic_progress="Evolução consistente em leitura interpretativa e cálculo.",
        conclusive_opinion=PEIConclusiveOpinion.PERMANENCIA_AEE,
    )
    assert annual.conclusive_opinion == PEIConclusiveOpinion.PERMANENCIA_AEE

    prac = InclusivePractice(
        student_id=1,
        teacher_name="Prof. Carlos Mendes",
        subject="Matemática",
        academic_year=2026,
        practice_date="2026-09-12",
        practice_title="Avaliação com fonte ampliada e contraste",
        adapted_methodology="Enunciados em corpo 18 e tempo adicional de 25 minutos.",
    )
    assert prac.subject == "Matemática"

    final_rep = FinalStrategyReport(
        student_id=1,
        teacher_name="Prof. Carlos Mendes",
        subject="Matemática",
        academic_year=2026,
        strategies_summary="Materiais visuais contrastados e dupla de apoio.",
        curricular_flexibilizations_applied="Priorização de objetivos conceituais essenciais.",
        evaluation_adaptations_applied="Avaliações ampliadas e exposição oral complementar.",
        results_achieved="Aprovação em todos os bimestres com autonomia.",
    )
    assert final_rep.academic_year == 2026


def test_schema_migration_cria_37_tabelas_preservando_dados(tmp_path):
    db_file = str(tmp_path / "migration_aee.db")
    assert ensure_database_initialized(db_file) is True
    # Executa segunda vez de forma idempotente
    assert ensure_database_initialized(db_file) is True

    conn = sqlite3.connect(db_file)
    tables = {
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    }
    student_count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    conn.close()

    assert len(tables) >= 40
    assert {
        "auth_credentials",
        "classroom_schedules",
        "classroom_schedule_exceptions",
        "aee_professionals_schedule",
        "aee_support_types",
        "aee_student_enrollments",
        "aee_student_schedules",
        "aee_availability_slots",
        "aee_appointments",
        "aee_session_logs",
        "aee_messages",
        "aee_shared_documents",
        "aee_pei_plans",
        "aee_pei_annual_reports",
        "aee_inclusive_practices",
        "aee_final_strategy_reports",
    }.issubset(tables)
    assert student_count >= 3
