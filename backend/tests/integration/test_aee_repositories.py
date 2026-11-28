"""
Testes de integração da Etapa 3: AEERepository, sincronia bidirecional AEE <-> Secretaria,
armazenamento de materiais didáticos e geração de arquivos (PEI, Relatório Anual e Estratégias).
"""
import base64
import pytest

from src.application.aee_documents import (
    build_final_strategy_report_file,
    build_pei_annual_report_file,
    build_pei_export_file,
)
from src.application.services import RegistrationGeneratorService
from src.domain.models import (
    AEEAppointment,
    AEEAvailabilitySlot,
    AEEProfessionalSchedule,
    AEERequesterRole,
    AEEServiceRequestType,
    AEESessionLog,
    AEEStudentEnrollment,
    AEEStudentSchedule,
    AEESupportCategory,
    AEESupportType,
    AccessibilityNeedEntry,
    AccessibilityResourceType,
    Address,
    BloodType,
    ContractType,
    DisabilityCategory,
    DisabilityEntry,
    Employee,
    EmployeeRole,
    EmploymentLinkType,
    FinalStrategyReport,
    GuardianEntry,
    GuardianRole,
    InclusivePractice,
    MobilityAidEntry,
    MobilityAidType,
    PEIAnnualReport,
    PEIPlan,
    Shift,
    StudentDossier,
    Weekday,
)
from src.infrastructure.aee_repository import AEERepository
from src.infrastructure.database import (
    DatabaseManager,
    EmployeeRepository,
    SecretaryStudentRepository,
    load_student_disabilities_map,
)
from src.infrastructure.file_storage import MedicalReportStorage
from src.presentation.seed_data import seed_database


def test_storage_materiais_didaticos_docx_txt_pdf(tmp_path):
    storage = MedicalReportStorage(tmp_path / "uploads")

    docx_b64 = base64.b64encode(b"PK\x03\x04fake-docx-content").decode("ascii")
    name, mime, rel, size, _ = storage.save_shared_document(
        owner_id=1,
        file_name="atividade_adaptada.docx",
        mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        content_base64=docx_b64,
    )
    assert name.endswith(".docx")
    assert size > 0
    assert storage.read_report(rel).startswith(b"PK\x03\x04")

    txt_b64 = base64.b64encode("Material em texto simples".encode("utf-8")).decode("ascii")
    t_name, _, t_rel, _, _ = storage.save_shared_document(
        owner_id=1,
        file_name="roteiro.txt",
        mime_type="text/plain",
        content_base64=txt_b64,
    )
    assert t_name == "roteiro.txt"
    assert storage.read_report(t_rel) == "Material em texto simples".encode("utf-8")

    # Rejeita conteúdo mascarado
    with pytest.raises(ValueError, match="DOCX válido"):
        storage.save_shared_document(
            owner_id=1,
            file_name="falso.docx",
            mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            content_base64=base64.b64encode(b"not-a-zip").decode("ascii"),
        )


def test_aee_repository_fluxo_completo_sync_e_geracao_arquivos(tmp_path):
    db_file = str(tmp_path / "aee_repo.db")
    seed_database(db_file, reset=True)
    db = DatabaseManager(db_file)
    reg_service = RegistrationGeneratorService(db)
    emp_repo = EmployeeRepository(db)
    sec_repo = SecretaryStudentRepository(db)
    aee_repo = AEERepository(db)

    # 1. Cadastra docente AEE no RH
    emp_aee = emp_repo.create(
        Employee(
            name="Profa. Helena AEE",
            cpf="52998224725",
            registration=reg_service.generate_employee_registration(2026),
            email="helena.aee@escola.edu.br",
            role=EmployeeRole.PROFESSOR,
            employment_link=EmploymentLinkType.EFETIVO,
            contract_type=ContractType.CLT,
            birth_date="1985-05-10",
            nationality="Brasileira",
            birthplace="Crato - CE",
            blood_type=BloodType.A_POS,
            address=Address("Rua A", "10", "Centro", "63100000", "Crato", "CE"),
            mother_name="Ana AEE",
            subjects=["Educação Especial"],
            is_multifunctional_room_teacher=True,
            is_aee_teacher=True,
        )
    )
    professionals = aee_repo.list_aee_professionals()
    assert any(p["employee_id"] == emp_aee["employee_id"] for p in professionals)

    # 2. Cadastra estudante na Secretaria com deficiência inicial VISUAL (BAIXA_VISAO)
    student = sec_repo.create(
        StudentDossier(
            name="Lucas Inclusão",
            cpf="12345678909",
            registration=reg_service.generate_student_registration(2026),
            email="lucas.inclusao@aluno.escola.edu.br",
            birth_date="2013-04-12",
            nationality="Brasileira",
            birthplace="Juazeiro do Norte - CE",
            blood_type=BloodType.O_POS,
            address=Address("Rua B", "20", "Centro", "63010000", "Juazeiro do Norte", "CE"),
            disabilities=[DisabilityEntry(category=DisabilityCategory.VISUAL, suboption="BAIXA_VISAO")],
            guardians=[GuardianEntry(role=GuardianRole.MAE, name="Carla Inclusão")],
            classroom_id=1,
            academic_year=2026,
        )
    )
    sid = student["student_id"]

    # 3. Vincula estudante no AEE + escala + suporte + horário
    enrolled = aee_repo.upsert_aee_enrollment(
        AEEStudentEnrollment(
            student_id=sid,
            responsible_employee_id=emp_aee["employee_id"],
            start_date="2026-03-02",
            weekly_frequency=2,
        )
    )
    assert enrolled["aee_enrollment"]["responsible_employee_id"] == emp_aee["employee_id"]

    sched = aee_repo.create_professional_schedule(
        AEEProfessionalSchedule(
            employee_id=emp_aee["employee_id"],
            role_in_aee="Docente AEE",
            weekday=Weekday.SEGUNDA,
            shift=Shift.TARDE,
            start_time="13:00",
            end_time="17:00",
        )
    )
    assert sched["employee_name"] == "Profa. Helena AEE"

    stype = aee_repo.create_support_type(
        AEESupportType(name="Tecnologia Assistiva Visual", category=AEESupportCategory.TECNOLOGIA_ASSISTIVA)
    )
    st_sched = aee_repo.create_student_schedule(
        AEEStudentSchedule(
            student_id=sid,
            employee_id=emp_aee["employee_id"],
            support_type_id=stype["support_type_id"],
            weekday=Weekday.TERCA,
            start_time="14:00",
            end_time="15:00",
        )
    )
    assert st_sched["support_type_name"] == "Tecnologia Assistiva Visual"

    # 4. Sincronia bidirecional AEE -> Secretaria ao editar condição de deficiência
    aee_repo.sync_student_disability_profile(
        sid,
        disabilities=[
            DisabilityEntry(category=DisabilityCategory.VISUAL, suboption="BAIXA_VISAO"),
            DisabilityEntry(category=DisabilityCategory.TEA),
        ],
        mobility_aids=[MobilityAidEntry(aid_type=MobilityAidType.ANDADOR)],
        accessibility_resources=[AccessibilityNeedEntry(resource_type=AccessibilityResourceType.TEXTO_AMPLIADO)],
        has_learning_need=True,
        learning_needs=["TDAH"],
    )
    sec_refreshed = sec_repo.find_by_id(sid)
    assert sec_refreshed is not None
    assert {d["category"] for d in sec_refreshed["disabilities"]} == {"VISUAL", "TEA"}
    assert sec_refreshed["learning_needs"] == ["TDAH"]
    dis_map = load_student_disabilities_map(db, [sid])
    assert len(dis_map[sid]) == 2

    # 5. Slot + agendamento atômico com bloqueio de duplicidade e liberação ao cancelar
    slot = aee_repo.create_slot(
        AEEAvailabilitySlot(
            employee_id=emp_aee["employee_id"],
            service_type=AEEServiceRequestType.REUNIAO,
            slot_date="2026-09-20",
            start_time="15:00",
            end_time="16:00",
        )
    )
    appt = aee_repo.create_appointment(
        AEEAppointment(
            requester_role=AEERequesterRole.TEACHER,
            requester_name="Prof. Carlos Mendes",
            student_id=sid,
            slot_id=slot["slot_id"],
            requested_service=AEEServiceRequestType.REUNIAO,
            appointment_date="2026-09-20",
            start_time="15:00",
            end_time="16:00",
            justification="Alinhamento de adaptação da prova bimestral",
        )
    )
    with pytest.raises(RuntimeError, match="já está reservado"):
        aee_repo.create_appointment(
            AEEAppointment(
                requester_role=AEERequesterRole.PARENT,
                requester_name="Carla Inclusão",
                student_id=sid,
                slot_id=slot["slot_id"],
                requested_service=AEEServiceRequestType.REUNIAO,
                appointment_date="2026-09-20",
                start_time="15:00",
                end_time="16:00",
                justification="Tentativa concorrente no mesmo slot",
            )
        )
    aee_repo.update_appointment(appt["appointment_id"], status="CANCELADO")
    assert aee_repo.get_slot(slot["slot_id"])["is_available"] is True

    # 6. Registro de atendimento + relatório multi-filtro
    aee_repo.create_session(
        AEESessionLog(
            student_id=sid,
            professional_id=emp_aee["employee_id"],
            support_type_id=stype["support_type_id"],
            session_date="2026-08-14",
            bimester=3,
            semester=2,
            academic_year=2026,
            summary="Uso de leitor ampliado em atividades de interpretação.",
        )
    )
    report = aee_repo.query_attendance_report(
        {"academic_year": 2026, "bimester": 3, "disability_category": "TEA"}
    )
    assert report["summary"]["total_sessions"] == 1
    assert report["items"][0]["student_id"] == sid

    # 7. PEI, Relatório Anual, Prática/Estratégias Regente + Geração de Arquivos (HTML/DOC/MD)
    pei = aee_repo.create_pei_plan(
        PEIPlan(
            student_id=sid,
            academic_year=2026,
            responsible_aee_employee_id=emp_aee["employee_id"],
            regular_teacher_name="Prof. Carlos Mendes",
            case_study_anamnesis="Boa expressão oral com necessidade de ampliação visual.",
            student_strengths="Participação e raciocínio lógico.",
            barriers_identified="Fontes reduzidas e excesso de estímulos visuais.",
            aee_plan_strategies="Ampliação para fonte 18 e organização visual limpa.",
            short_term_goals="Leitura independente de enunciados.",
            curricular_adaptations=[
                {
                    "subject": "Matemática",
                    "adjusted_objectives": "Resolver equações básicas",
                    "methodological_strategies": "Material visual ampliado",
                    "adapted_evaluation": "Tempo estendido",
                }
            ],
        )
    )
    annual = aee_repo.create_annual_report(
        PEIAnnualReport(
            student_id=sid,
            academic_year=2026,
            pei_id=pei["pei_id"],
            responsible_aee_employee_id=emp_aee["employee_id"],
            regular_teacher_name="Prof. Carlos Mendes",
            attendance_period="03/2026 a 12/2026",
            initial_cognitive_synthesis="Raciocínio adequado à série.",
            pei_objectives_summary="Autonomia na leitura ampliada.",
            aee_actions_and_resources="Lupa eletrônica e contraste alto.",
            academic_progress="Evolução plena na leitura.",
        )
    )
    reg_students = aee_repo.list_students_with_disabilities_for_teacher(1)
    assert any(r["student_id"] == sid for r in reg_students)
    aee_repo.create_inclusive_practice(
        InclusivePractice(
            student_id=sid,
            teacher_id=1,
            teacher_name="Prof. Carlos Mendes",
            classroom_id=1,
            subject="Matemática",
            academic_year=2026,
            practice_date="2026-08-20",
            practice_title="Lista ampliada com guia de contraste",
            adapted_methodology="Fonte 18 sem poluição visual",
        )
    )
    final_strat = aee_repo.create_final_strategy_report(
        FinalStrategyReport(
            student_id=sid,
            teacher_id=1,
            teacher_name="Prof. Carlos Mendes",
            classroom_id=1,
            subject="Matemática",
            academic_year=2026,
            strategies_summary="Materiais visuais contrastados em sala comum.",
            curricular_flexibilizations_applied="Priorização de problemas essenciais.",
            evaluation_adaptations_applied="Provas ampliadas com tempo adicional.",
            results_achieved="Superação das barreiras de leitura.",
        )
    )

    for fn, obj in (
        (build_pei_export_file, pei),
        (build_pei_annual_report_file, annual),
        (build_final_strategy_report_file, final_strat),
    ):
        for fmt, expected_mime in (
            ("html", "text/html"),
            ("doc", "application/msword"),
            ("md", "text/markdown"),
        ):
            payload, mime, fname = fn(obj, sec_refreshed, fmt)
            assert len(payload) > 200
            assert expected_mime in mime
            assert fname.endswith(f".{fmt}")
