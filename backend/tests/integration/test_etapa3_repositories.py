"""
Testes da Etapa 3: RegistrationGeneratorService, armazenamento seguro de laudos,
SecretaryStudentRepository, EmployeeRepository (sincronia docente) e MedicalDocumentRepository.
"""
import base64
import sqlite3
import pytest

from src.application.services import RegistrationGeneratorService
from src.domain.models import (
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
    GuardianEntry,
    GuardianRole,
    MedicalReportMetadata,
    MobilityAidEntry,
    MobilityAidType,
    RegistrationKind,
    SchoolSector,
    StudentDossier,
    VisualSuboption,
)
from src.infrastructure.database import (
    ClassroomRepository,
    EmployeeRepository,
    MedicalDocumentRepository,
    SecretaryStudentRepository,
    TeacherRepository,
    get_database,
)
from src.infrastructure.file_storage import MedicalReportStorage


def _addr() -> Address:
    return Address(
        street="Av. Padre Cícero",
        number="450",
        neighborhood="Triângulo",
        cep="63041-145",
        city="Juazeiro do Norte",
        state="CE",
    )


def test_registration_generator_diferencia_e_mantem_sequencia(tmp_path):
    db = get_database(str(tmp_path / "seq.db"))
    db.initialize_database()
    gen = RegistrationGeneratorService(db)

    a1 = gen.generate_student_registration(2026)
    a2 = gen.generate_student_registration(2026)
    f1 = gen.generate_employee_registration(2026)
    f2 = gen.generate_employee_registration(2026)

    assert a1 == "ALU-2026-000001"
    assert a2 == "ALU-2026-000002"
    assert f1 == "FUN-2026-000001"
    assert f2 == "FUN-2026-000002"


def test_secretary_repository_crud_matricula_imutavel_e_laudo(tmp_path):
    db = get_database(str(tmp_path / "sec.db"))
    db.initialize_database()
    gen = RegistrationGeneratorService(db)
    sec_repo = SecretaryStudentRepository(db)
    doc_repo = MedicalDocumentRepository(db)
    storage = MedicalReportStorage(tmp_path / "uploads")

    reg = gen.generate_student_registration(2026)
    dossier = StudentDossier(
        name="Gabriel Pereira",
        social_name="Gabi Pereira",
        cpf="52998224725",
        registration=reg,
        birth_date="2013-08-14",
        nationality="Brasileira",
        birthplace="Crato - CE",
        blood_type=BloodType.A_POS,
        address=_addr(),
        has_food_allergy=True,
        food_allergy_details="Alergia a amendoim",
        has_learning_need=True,
        learning_needs=["TDAH"],
        disabilities=[
            DisabilityEntry(DisabilityCategory.VISUAL, suboption=VisualSuboption.BAIXA_VISAO.value),
        ],
        mobility_aids=[
            MobilityAidEntry(MobilityAidType.ORTESE, limb_location="Tornozelo esquerdo"),
        ],
        accessibility_resources=[
            AccessibilityNeedEntry(AccessibilityResourceType.TEXTO_AMPLIADO),
        ],
        guardians=[
            GuardianEntry(GuardianRole.MAE, name="Patrícia Pereira", has_disability=False),
            GuardianEntry(
                GuardianRole.RESPONSAVEL_LEGAL,
                name="Marcos Pereira",
                cpf="12345678909",
                has_disability=True,
                disability_details="Deficiência auditiva unilateral",
            ),
        ],
    )

    created = sec_repo.create(dossier)
    assert created["registration"] == reg
    assert created["social_name"] == "Gabi Pereira"
    assert len(created["guardians"]) == 2

    # Mesmo passando outra matrícula no update, a matrícula vitalícia original é preservada
    updated_dossier = StudentDossier(
        name="Gabriel Pereira Atualizado",
        cpf="52998224725",
        registration="ALU-2026-999999",
        birth_date="2013-08-14",
        nationality="Brasileira",
        birthplace="Crato - CE",
        blood_type=BloodType.A_POS,
        address=_addr(),
        guardians=[GuardianEntry(GuardianRole.MAE, name="Patrícia Pereira")],
    )
    updated = sec_repo.update(created["student_id"], updated_dossier)
    assert updated["name"] == "Gabriel Pereira Atualizado"
    assert updated["registration"] == reg

    # Upload e leitura segura de laudo PDF
    pdf_b64 = base64.b64encode(b"%PDF-1.4\n%fake-medical-report\n").decode("ascii")
    clean_name, mime, rel_path, size, sha = storage.save_report(
        owner_kind="ALUNO",
        owner_id=created["student_id"],
        file_name="../../laudo médico.pdf",
        mime_type="application/pdf",
        content_base64=pdf_b64,
    )
    saved_meta = doc_repo.save(
        MedicalReportMetadata(
            owner_kind=RegistrationKind.ALUNO,
            owner_id=created["student_id"],
            file_name=clean_name,
            mime_type=mime,
            file_size=size,
            storage_path=rel_path,
            sha256=sha,
        )
    )
    assert storage.read_report(saved_meta["storage_path"]).startswith(b"%PDF-1.4")
    fetched = sec_repo.find_by_id(created["student_id"])
    assert len(fetched["medical_reports"]) == 1

    # Rejeita spoof de PDF inválido
    with pytest.raises(ValueError, match="PDF válido"):
        storage.save_report(
            owner_kind="ALUNO",
            owner_id=created["student_id"],
            file_name="falso.pdf",
            mime_type="application/pdf",
            content_base64=base64.b64encode(b"NOT_A_PDF").decode("ascii"),
        )


def test_employee_repository_sincroniza_professor_com_teachers_e_aee(tmp_path):
    db = get_database(str(tmp_path / "rh.db"))
    db.initialize_database()
    gen = RegistrationGeneratorService(db)
    emp_repo = EmployeeRepository(db)
    teacher_repo = TeacherRepository(db)

    reg = gen.generate_employee_registration(2026)
    emp = Employee(
        name="Prof. Renato Duarte",
        cpf="52998224725",
        registration=reg,
        email="renato.duarte@escola.edu.br",
        role=EmployeeRole.PROFESSOR,
        employment_link=EmploymentLinkType.EFETIVO,
        contract_type=ContractType.CLT,
        birth_date="1986-04-09",
        nationality="Brasileira",
        birthplace="Juazeiro do Norte - CE",
        blood_type=BloodType.O_POS,
        address=_addr(),
        mother_name="Sônia Duarte",
        subjects=["Física", "Robótica"],
        is_multifunctional_room_teacher=True,
        is_aee_teacher=True,
    )
    created = emp_repo.create(emp)
    assert created["registration"] == reg
    assert created["teacher_id"] is not None
    assert created["is_multifunctional_room_teacher"] is True
    assert created["is_aee_teacher"] is True

    synced_teacher = teacher_repo.find_by_id(created["teacher_id"])
    assert synced_teacher is not None
    assert synced_teacher.registration == reg
    assert synced_teacher.subjects == ["Física", "Robótica"]

    # Exclusão deve bloquear com IntegrityError se vinculado a uma turma ativa
    cls_repo = ClassroomRepository(db)
    from src.domain.models import Classroom, EducationLevel, Shift

    cls_repo.save(
        Classroom(
            year="9º Ano",
            identifier="C",
            shift=Shift.TARDE,
            level=EducationLevel.FUNDAMENTAL_II,
            teacher_id=created["teacher_id"],
        )
    )
    with pytest.raises(sqlite3.IntegrityError):
        emp_repo.delete(created["employee_id"])
