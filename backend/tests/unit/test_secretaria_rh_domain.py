"""
Testes unitários da Etapa 2: regras de matrícula diferenciada, modelos de Secretaria e RH,
invariantes de inclusão/acessibilidade e migração idempotente no SQLite.
"""
import sqlite3
import pytest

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
    HearingSuboption,
    MobilityAidEntry,
    MobilityAidType,
    RegistrationKind,
    SchoolSector,
    StudentDossier,
    VisualSuboption,
    format_registration,
)
from src.infrastructure.database import get_database


def _valid_address() -> Address:
    return Address(
        street="Rua das Flores",
        number="123",
        neighborhood="Centro",
        cep="63010-000",
        city="Juazeiro do Norte",
        state="ce",
        complement="Casa B",
    )


def test_format_registration_diferencia_aluno_e_funcionario():
    reg_aluno = format_registration(RegistrationKind.ALUNO, 2026, 1)
    reg_func = format_registration(RegistrationKind.FUNCIONARIO, 2026, 1)
    assert reg_aluno == "ALU-2026-000001"
    assert reg_func == "FUN-2026-000001"
    assert reg_aluno != reg_func


def test_student_dossier_valido_com_multiplas_deficiencias_e_acessibilidade():
    dossier = StudentDossier(
        name="Mariana Costa",
        social_name="Mari Costa",
        cpf="52998224725",
        registration="ALU-2026-000001",
        birth_date="2012-05-10",
        nationality="Brasileira",
        birthplace="Crato - CE",
        blood_type=BloodType.O_POS,
        address=_valid_address(),
        has_food_allergy=True,
        food_allergy_details="Intolerância à lactose",
        has_learning_need=True,
        learning_needs=["DISLEXIA", "TDAH"],
        disabilities=[
            DisabilityEntry(DisabilityCategory.FISICA, details="Paraparesia membros inferiores"),
            DisabilityEntry(DisabilityCategory.VISUAL, suboption=VisualSuboption.BAIXA_VISAO.value),
            DisabilityEntry(DisabilityCategory.SURDEZ, suboption=HearingSuboption.UNILATERAL.value),
        ],
        mobility_aids=[
            MobilityAidEntry(MobilityAidType.CADEIRA_RODAS),
            MobilityAidEntry(MobilityAidType.ORTESE, limb_location="Membro inferior direito"),
        ],
        accessibility_resources=[
            AccessibilityNeedEntry(AccessibilityResourceType.TEXTO_AMPLIADO),
            AccessibilityNeedEntry(AccessibilityResourceType.INTERPRETE_LIBRAS),
        ],
        guardians=[
            GuardianEntry(GuardianRole.MAE, name="Clara Costa", has_disability=False),
            GuardianEntry(
                GuardianRole.RESPONSAVEL_LEGAL,
                name="Roberto Costa",
                cpf="12345678909",
                has_disability=True,
                disability_details="Baixa visão",
            ),
        ],
    )
    assert dossier.address.cep == "63010000"
    assert dossier.address.state == "CE"
    assert len(dossier.disabilities) == 3
    assert dossier.mobility_aids[1].limb_location == "Membro inferior direito"


def test_dossier_rejeita_matricula_de_funcionario_e_regras_condicionais():
    with pytest.raises(ValueError, match="ALU-AAAA-NNNNNN"):
        StudentDossier(
            name="Aluno Teste",
            cpf="52998224725",
            registration="FUN-2026-000001",
            birth_date="2014-01-01",
            nationality="Brasileira",
            birthplace="Juazeiro do Norte - CE",
            blood_type=BloodType.A_POS,
            address=_valid_address(),
        )

    with pytest.raises(ValueError, match="qual membro"):
        MobilityAidEntry(MobilityAidType.PROTESE)

    with pytest.raises(ValueError, match="CEGUEIRA"):
        DisabilityEntry(DisabilityCategory.VISUAL, suboption="INVALIDO")


def test_employee_rh_valida_cargos_setor_terceirizacao_e_docente_aee():
    prof = Employee(
        name="Prof. Beatriz Lima",
        cpf="52998224725",
        registration="FUN-2026-000010",
        role=EmployeeRole.PROFESSOR,
        employment_link=EmploymentLinkType.EFETIVO,
        contract_type=ContractType.CLT,
        birth_date="1988-09-20",
        nationality="Brasileira",
        birthplace="Fortaleza - CE",
        blood_type=BloodType.B_POS,
        address=_valid_address(),
        mother_name="Helena Lima",
        subjects=["Matemática", "Libras"],
        is_multifunctional_room_teacher=True,
        is_aee_teacher=True,
    )
    assert prof.is_aee_teacher is True
    assert prof.is_multifunctional_room_teacher is True

    with pytest.raises(ValueError, match="setor"):
        Employee(
            name="Coord. Pedro",
            cpf="52998224725",
            registration="FUN-2026-000011",
            role=EmployeeRole.COORDENADOR,
            employment_link=EmploymentLinkType.EFETIVO,
            contract_type=ContractType.CLT,
            birth_date="1985-03-15",
            nationality="Brasileira",
            birthplace="Barbalha - CE",
            blood_type=BloodType.O_NEG,
            address=_valid_address(),
            mother_name="Rosa Alves",
        )

    with pytest.raises(ValueError, match="empresa responsável"):
        Employee(
            name="Porteiro Marcos",
            cpf="52998224725",
            registration="FUN-2026-000012",
            role=EmployeeRole.SEGURANCA,
            employment_link=EmploymentLinkType.EFETIVO,
            contract_type=ContractType.TERCEIRIZADO_POSTO,
            birth_date="1980-07-02",
            nationality="Brasileira",
            birthplace="Crato - CE",
            blood_type=BloodType.AB_POS,
            address=_valid_address(),
            mother_name="Lúcia Souza",
        )

    coord = Employee(
        name="Coord. Sandra",
        cpf="52998224725",
        registration="FUN-2026-000013",
        role=EmployeeRole.DIRETOR,
        sector=SchoolSector.PEDAGOGICO,
        employment_link=EmploymentLinkType.EFETIVO,
        contract_type=ContractType.CLT,
        birth_date="1982-11-11",
        nationality="Brasileira",
        birthplace="Crato - CE",
        blood_type=BloodType.A_NEG,
        address=_valid_address(),
        mother_name="Maria José",
    )
    assert coord.sector == SchoolSector.PEDAGOGICO


def test_migracao_incremental_preserva_tabela_teachers_legada(tmp_path):
    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(legacy_db)
    conn.executescript("""
        CREATE TABLE students (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            registration TEXT NOT NULL UNIQUE,
            email TEXT UNIQUE,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE teachers (
            teacher_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO students (name, registration, email) VALUES ('Aluno Legado', '2024001', 'a@escola.edu.br');
        INSERT INTO teachers (name, email) VALUES ('Prof Legado', 'p@escola.edu.br');
    """)
    conn.commit()
    conn.close()

    db = get_database(str(legacy_db))
    assert db.initialize_database() is True

    conn = db.get_connection()
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(teachers)").fetchall()}
    tables = {
        r["name"]
        for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    student_count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    teacher_name = conn.execute("SELECT name FROM teachers WHERE teacher_id = 1").fetchone()[0]
    conn.close()

    assert "registration" in cols
    assert "employee_id" in cols
    assert {"registration_sequences", "student_profiles", "employees", "medical_reports"}.issubset(tables)
    assert student_count == 1
    assert teacher_name == "Prof Legado"
