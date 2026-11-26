import sys
import os

if sys.platform == "win32":
    if sys.stdout.encoding != "utf-8":
        reconfig = getattr(sys.stdout, "reconfigure", None)
        if reconfig:
            reconfig(encoding="utf-8")

from datetime import date, datetime
from typing import Optional
from src.domain.models import (
    Student, Teacher, Parent, Classroom, Assessment, Grade, Attendance,
    EducationLevel, Shift, AssessmentType, Bimester
)
from src.infrastructure.database import (
    get_database,
    StudentRepository,
    TeacherRepository,
    ParentRepository,
    ClassroomRepository,
    AssessmentRepository,
    GradeRepository,
    AttendanceRepository,
    AnnouncementRepository,
    ScheduleRepository,
    AuthCredentialRepository,
)
from src.application.services import ServicosSecretaria, ServicosDoAluno
from src.application.auth_service import demo_accounts_enabled, hash_password


DEFAULT_DEMO_PASSWORD = "traces123"

# FE-04 / decisão D5: matrículas de exemplo no formato oficial (antes 2024001…2024003)
SEED_REGISTRATIONS = {
    "2024001": "ALU-2026-000001",
    "2024002": "ALU-2026-000002",
    "2024003": "ALU-2026-000003",
}


def migrate_seed_registrations(cursor) -> int:
    """
    Migração idempotente das matrículas de exemplo para o padrão ALU-AAAA-NNNNNN e da sequência
    de matrículas de 2026, para que o próximo aluno cadastrado não repita um número já usado.
    """
    migrated = 0
    for legacy, official in SEED_REGISTRATIONS.items():
        taken = cursor.execute("SELECT 1 FROM students WHERE registration = ?", (official,)).fetchone()
        if taken:
            continue
        cursor.execute("UPDATE students SET registration = ? WHERE registration = ?", (official, legacy))
        migrated += cursor.rowcount
    used = cursor.execute(
        "SELECT COUNT(*) AS n FROM students WHERE registration IN (?, ?, ?)", tuple(SEED_REGISTRATIONS.values())
    ).fetchone()["n"]
    if used:
        seq = cursor.execute(
            "SELECT last_number FROM registration_sequences WHERE entity_kind = 'ALUNO' AND year = 2026"
        ).fetchone()
        highest = len(SEED_REGISTRATIONS)
        if seq is None:
            cursor.execute(
                "INSERT INTO registration_sequences (entity_kind, year, last_number) VALUES ('ALUNO', 2026, ?)",
                (highest,),
            )
        elif int(seq["last_number"]) < highest:
            cursor.execute(
                "UPDATE registration_sequences SET last_number = ? WHERE entity_kind = 'ALUNO' AND year = 2026",
                (highest,),
            )
    return migrated


# Textos do PEI de exemplo gravados sem acentos em bancos de demonstração antigos (FE-12 / D5)
_PEI_TEXT_FIXES = {
    "case_study_anamnesis": (
        "Estudante do 9 Ano A com TEA e baixa visao; apresenta boa participacao oral e necessidade de rotina estruturada.",
        "Estudante do 9º Ano A com TEA e baixa visão; apresenta boa participação oral e necessidade de rotina estruturada.",
    ),
    "barriers_identified": (
        "Textos impressos com fonte reduzida, excesso de estimulos sonoros e enunciados longos sem mediacao.",
        "Textos impressos com fonte reduzida, excesso de estímulos sonoros e enunciados longos sem mediação.",
    ),
    "short_term_goals": (
        "Consolidar autonomia na leitura de problemas matematicos ampliados e ampliar interacao em dupla.",
        "Consolidar autonomia na leitura de problemas matemáticos ampliados e ampliar interação em dupla.",
    ),
}


def fix_demo_pei_texts(cursor) -> int:
    """Corrige, de forma idempotente, os textos de exemplo do PEI gravados sem acentuação."""
    fixed = 0
    for column, (old, new) in _PEI_TEXT_FIXES.items():
        cursor.execute(f"UPDATE aee_pei_plans SET {column} = ? WHERE {column} = ?", (new, old))
        fixed += cursor.rowcount
    return fixed


def remove_seed_weekend_attendance(cursor) -> int:
    """
    BE-21 / D5 (idempotente): bancos de demonstração antigos geravam a frequência de exemplo em dias
    corridos. Remove apenas os lançamentos de sábado e domingo dos três alunos de exemplo em
    Matemática, março de 2026 — nenhum outro registro é tocado.
    """
    cursor.execute(
        f"""
        DELETE FROM attendance
        WHERE subject = 'Matemática'
          AND attendance_date BETWEEN '2026-03-01' AND '2026-03-31'
          AND strftime('%w', attendance_date) IN ('0', '6')
          AND student_id IN (
              SELECT student_id FROM students WHERE registration IN ({",".join("?" * len(SEED_REGISTRATIONS))})
          )
        """,
        tuple(SEED_REGISTRATIONS.values()),
    )
    return cursor.rowcount


def ensure_seed_credentials_and_profiles(db_path: Optional[str] = None) -> None:
    """
    Garante credenciais de demonstração PBKDF2 para todos os perfis (BE-03) e
    enriquece registros seed legados com fichas de Secretaria e RH (BE-29) de forma idempotente.
    """
    db = get_database(db_path)
    auth_repo = AuthCredentialRepository(db)
    demo_hash = hash_password(DEFAULT_DEMO_PASSWORD)

    conn = db.get_connection()
    try:
        cursor = conn.cursor()

        # 1. Enriquecer student_profiles para os 3 alunos seed se ainda não possuírem ficha (incluindo phone e contato de emergência)
        seed_student_profiles = [
            ("ALU-2026-000001", "39053344705", "(88) 99101-2001", "2012-04-12", "O+", "Rua São Pedro", "145", "Centro", "63010010", "Juazeiro do Norte", "CE", "Maria Silva Oliveira", "(88) 99900-1001", "MAE"),
            ("ALU-2026-000002", "71428793860", "(88) 99101-2002", "2015-08-22", "A+", "Rua São Pedro", "145", "Centro", "63010010", "Juazeiro do Norte", "CE", "Maria Silva Oliveira", "(88) 99900-1001", "MAE"),
            ("ALU-2026-000003", "47832195088", "(88) 99101-2003", "2012-11-03", "B+", "Av. Padre Cícero", "820", "Salesianos", "63050295", "Juazeiro do Norte", "CE", "Maria Silva Oliveira", "(88) 99900-1001", "RESPONSAVEL_LEGAL"),
        ]
        migrate_seed_registrations(cursor)
        fix_demo_pei_texts(cursor)
        remove_seed_weekend_attendance(cursor)
        parent_row = cursor.execute("SELECT parent_id, name, cpf, email, phone FROM parents ORDER BY parent_id ASC LIMIT 1").fetchone()
        if parent_row and not parent_row["phone"]:
            cursor.execute("UPDATE parents SET phone = '(88) 99900-1001' WHERE parent_id = ?", (parent_row["parent_id"],))
            parent_row = cursor.execute("SELECT parent_id, name, cpf, email, phone FROM parents WHERE parent_id = ?", (parent_row["parent_id"],)).fetchone()
        for reg, cpf, phone, bdate, btype, street, num, neigh, cep, city, st, ec_name, ec_phone, ec_rel in seed_student_profiles:
            s_row = cursor.execute("SELECT student_id, phone FROM students WHERE registration = ?", (reg,)).fetchone()
            if not s_row:
                continue
            sid = s_row["student_id"]
            if not s_row["phone"]:
                cursor.execute("UPDATE students SET phone = ? WHERE student_id = ?", (phone, sid))
            has_prof = cursor.execute("SELECT student_id, phone, emergency_contact_name FROM student_profiles WHERE student_id = ?", (sid,)).fetchone()
            if not has_prof:
                cpf_used = cursor.execute("SELECT 1 FROM student_profiles WHERE cpf = ?", (cpf,)).fetchone()
                if not cpf_used:
                    cursor.execute(
                        """
                        INSERT INTO student_profiles (
                            student_id, social_name, cpf, phone, birth_date, nationality, birthplace, blood_type,
                            has_food_allergy, food_allergy_details, has_learning_need,
                            learning_needs_json, learning_need_other,
                            street, number, neighborhood, cep, city, state, complement,
                            emergency_contact_name, emergency_contact_phone, emergency_contact_relationship
                        ) VALUES (?, NULL, ?, ?, ?, 'Brasileira', 'Juazeiro do Norte', ?, 0, NULL, 0, '[]', NULL, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?)
                        """,
                        (sid, cpf, phone, bdate, btype, street, num, neigh, cep, city, st, ec_name, ec_phone, ec_rel),
                    )
            else:
                if not has_prof["phone"] or not has_prof["emergency_contact_name"]:
                    cursor.execute(
                        """
                        UPDATE student_profiles
                        SET phone = COALESCE(NULLIF(phone, ''), ?),
                            emergency_contact_name = COALESCE(NULLIF(emergency_contact_name, ''), ?),
                            emergency_contact_phone = COALESCE(NULLIF(emergency_contact_phone, ''), ?),
                            emergency_contact_relationship = COALESCE(NULLIF(emergency_contact_relationship, ''), ?)
                        WHERE student_id = ?
                        """,
                        (phone, ec_name, ec_phone, ec_rel, sid),
                    )
            has_guard = cursor.execute("SELECT 1 FROM student_guardians WHERE student_id = ?", (sid,)).fetchone()
            if not has_guard and parent_row:
                # BE-22: a mãe é também a responsável legal — um único registro com a marcação
                cursor.execute(
                    """
                    INSERT INTO student_guardians (
                        student_id, guardian_role, name, cpf, phone, email, has_disability, disability_details,
                        parent_id, is_legal_guardian
                    ) VALUES (?, 'MAE', ?, ?, ?, ?, 0, NULL, ?, 1)
                    """,
                    (sid, parent_row["name"], parent_row["cpf"], parent_row["phone"] or "(88) 99900-1001", parent_row["email"] or "maria.silva@email.com", parent_row["parent_id"]),
                )
            elif has_guard and parent_row:
                cursor.execute(
                    """
                    UPDATE student_guardians
                    SET phone = COALESCE(NULLIF(phone, ''), ?),
                        email = COALESCE(NULLIF(email, ''), ?)
                    WHERE student_id = ?
                    """,
                    (parent_row["phone"] or "(88) 99900-1001", parent_row["email"] or "maria.silva@email.com", sid),
                )

        # 2. Enriquecer employees para os professores iniciais se ainda não estiverem no RH
        seed_teachers_rh = [
            ("carlos.mendes@escola.edu.br", "83649201704", "(88) 99201-3001", "FUN-2026-000001", "1985-05-14", "A+", "Maria Mendes", ["Matemática", "Português"]),
            ("patricia.lima@escola.edu.br", "60412985306", "(88) 99201-3002", "FUN-2026-000002", "1988-09-20", "O+", "Cláudia Lima", ["História", "Ciências"]),
        ]
        for email, cpf, phone, reg, bdate, btype, mother, subjs in seed_teachers_rh:
            t_row = cursor.execute(
                "SELECT teacher_id, name, employee_id, phone FROM teachers WHERE LOWER(email) = LOWER(?)",
                (email,),
            ).fetchone()
            if not t_row:
                continue
            if not t_row["phone"]:
                cursor.execute("UPDATE teachers SET phone = ? WHERE teacher_id = ?", (phone, t_row["teacher_id"]))
            existing_emp = cursor.execute(
                "SELECT employee_id, phone FROM employees WHERE LOWER(email) = LOWER(?) OR cpf = ?",
                (email, cpf),
            ).fetchone()
            if not existing_emp:
                reg_in_use = cursor.execute(
                    "SELECT 1 FROM employees WHERE registration = ?",
                    (reg,),
                ).fetchone()
                assigned_reg = reg
                if reg_in_use:
                    seq_row = cursor.execute(
                        "SELECT last_number FROM registration_sequences WHERE entity_kind = 'FUNCIONARIO' AND year = 2026"
                    ).fetchone()
                    next_num = (seq_row["last_number"] if seq_row else 0) + 1
                    while cursor.execute(
                        "SELECT 1 FROM employees WHERE registration = ?",
                        (f"FUN-2026-{next_num:06d}",),
                    ).fetchone():
                        next_num += 1
                    assigned_reg = f"FUN-2026-{next_num:06d}"
                    cursor.execute(
                        """
                        INSERT INTO registration_sequences (entity_kind, year, last_number)
                        VALUES ('FUNCIONARIO', 2026, ?)
                        ON CONFLICT(entity_kind, year) DO UPDATE SET last_number = MAX(last_number, excluded.last_number)
                        """,
                        (next_num,),
                    )
                cursor.execute(
                    """
                    INSERT INTO employees (
                        name, social_name, cpf, registration, email, phone, role, role_other, sector,
                        employment_link, contract_type, contract_company,
                        birth_date, nationality, birthplace, blood_type,
                        has_food_allergy, food_allergy_details,
                        street, number, neighborhood, cep, city, state, complement,
                        mother_name, is_multifunctional_room_teacher, is_aee_teacher, active
                    ) VALUES (?, NULL, ?, ?, ?, ?, 'PROFESSOR', NULL, NULL, 'EFETIVO', 'CLT', NULL,
                              ?, 'Brasileira', 'Juazeiro do Norte', ?, 0, NULL,
                              'Rua São José', '310', 'Centro', '63010020', 'Juazeiro do Norte', 'CE', NULL,
                              ?, 0, 0, 1)
                    """,
                    (t_row["name"], cpf, assigned_reg, email, phone, bdate, btype, mother),
                )
                emp_id = cursor.lastrowid
                for s in subjs:
                    cursor.execute(
                        "INSERT OR IGNORE INTO employee_subjects (employee_id, subject) VALUES (?, ?)",
                        (emp_id, s),
                    )
                cursor.execute(
                    "UPDATE teachers SET employee_id = ?, phone = ?, registration = COALESCE(registration, ?), active = 1 WHERE teacher_id = ?",
                    (emp_id, phone, assigned_reg, t_row["teacher_id"]),
                )
                # Garante que a sequência de funcionários acompanhe as matrículas seed
                seq_num = int(assigned_reg.split("-")[-1])
                cursor.execute(
                    """
                    INSERT INTO registration_sequences (entity_kind, year, last_number)
                    VALUES ('FUNCIONARIO', 2026, ?)
                    ON CONFLICT(entity_kind, year) DO UPDATE SET last_number = MAX(last_number, excluded.last_number)
                    """,
                    (seq_num,),
                )
            elif not existing_emp["phone"]:
                cursor.execute("UPDATE employees SET phone = ? WHERE employee_id = ?", (phone, existing_emp["employee_id"]))

        # Garante telefone preenchido em funcionários AEE pré-existentes no school.db
        cursor.execute("UPDATE employees SET phone = '(88) 99201-3099' WHERE phone IS NULL OR TRIM(phone) = ''")

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    # 3. Credenciais PBKDF2 padrão para todos os 7 perfis (idempotente)
    demo_accounts = [
        ("maria.silva@email.com", "PARENT", "Maria Silva Oliveira", 1),
        ("joao.silva@aluno.escola.edu.br", "STUDENT", "João Silva Oliveira", 1),
        ("carlos.mendes@escola.edu.br", "TEACHER", "Prof. Carlos Mendes", 1),
        ("patricia.lima@escola.edu.br", "TEACHER", "Profa. Patrícia Lima", 2),
        ("secretaria@escola.edu.br", "SECRETARY", "Secretaria Escolar TrAcEs", 1),
        ("rh@escola.edu.br", "HR", "Recursos Humanos TrAcEs", 1),
        ("aee@escola.edu.br", "AEE", "Equipe AEE TrAcEs", 1),
        ("dev@traces.edu.br", "DEV", "Desenvolvedor TrAcEs", 1),
    ]
    if not demo_accounts_enabled():
        # Decisão D1: com ENV=production as contas de demonstração (senha pública) não são
        # criadas, e as que já existirem são desativadas.
        deactivate_conn = db.get_connection()
        try:
            deactivate_conn.executemany(
                "UPDATE auth_credentials SET active = 0 WHERE lower(email) = ?",
                [(email,) for email, *_ in demo_accounts],
            )
            deactivate_conn.commit()
        finally:
            deactivate_conn.close()
        return

    for email, role, display_name, entity_id in demo_accounts:
        if not auth_repo.find_by_email(email):
            auth_repo.upsert(
                email=email,
                role=role,
                password_hash=demo_hash,
                display_name=display_name,
                entity_id=entity_id,
                active=True,
            )


# Feriados nacionais de data fixa (mês, dia): as vagas de demonstração não caem nesses dias.
_FIXED_HOLIDAYS = {(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25)}


def _next_weekdays(count: int, start: Optional[date] = None) -> list:
    """Próximos dias úteis (segunda a sexta, sem feriados fixos) a partir de uma semana depois."""
    from datetime import timedelta

    current = (start or date.today()) + timedelta(days=7)
    days = []
    while len(days) < count:
        if current.weekday() < 5 and (current.month, current.day) not in _FIXED_HOLIDAYS:
            days.append(current)
        current += timedelta(days=1)
    return days


def ensure_seed_aee_demo(db_path: Optional[str] = None) -> bool:
    """
    BE-34 (reauditoria UX/QA): numa instalação nova o módulo AEE vinha vazio. Cria, pelos
    próprios controladores da API (mesmas validações das requisições), um conjunto coerente:
    professora do AEE, inclusão do João no AEE, tipo de apoio, escala da professora, horários
    semanais do aluno, PEI publicado e vagas futuras para reunião e atendimento.

    Idempotente: não faz nada se já existir algum profissional do AEE (preserva bancos em uso).
    Retorna True quando os dados foram criados.
    """
    from src.presentation.aee_controller import AEEController
    from src.presentation.controllers import AppContext, HRController

    ctx = AppContext(db_path)
    conn = ctx.db.get_connection()
    try:
        has_aee = conn.execute("SELECT 1 FROM employees WHERE is_aee_teacher = 1 LIMIT 1").fetchone()
        joao = conn.execute("SELECT student_id FROM students WHERE registration = 'ALU-2026-000001'").fetchone()
        carlos = conn.execute("SELECT name FROM teachers WHERE email = 'carlos.mendes@escola.edu.br'").fetchone()
    finally:
        conn.close()
    if has_aee or not joao:
        return False
    student_id = joao["student_id"]
    regular_teacher = carlos["name"] if carlos else "Prof. Carlos Mendes"

    def _ok(result: dict, what: str) -> dict:
        if isinstance(result, dict) and result.get("code") and result.get("error"):
            raise RuntimeError(f"Carga inicial do AEE falhou ao criar {what}: {result}")
        return result

    employee = _ok(HRController(ctx).create_employee({
        "name": "Profa. Helena Martins",
        "cpf": "859.030.651-80",
        "email": "helena.martins@escola.edu.br",
        "phone": "(88) 99201-3099",
        "role": "PROFESSOR",
        "employment_link": "EFETIVO",
        "contract_type": "CLT",
        "birth_date": "1985-05-15",
        "nationality": "Brasileira",
        "birthplace": "Juazeiro do Norte - CE",
        "blood_type": "O+",
        "address": {
            "street": "Rua das Flores", "number": "100", "neighborhood": "Centro",
            "cep": "63010-000", "city": "Juazeiro do Norte", "state": "CE",
        },
        "mother_name": "Lúcia Martins",
        "subjects": ["Educação Especial"],
        "is_multifunctional_room_teacher": True,
        "is_aee_teacher": True,
    }), "professora do AEE")
    helena_id = employee.get("employee_id") or employee.get("id")

    aee = AEEController(ctx)
    # Perfil de deficiência do João (baixa visão e TEA), sincronizado com a ficha da Secretaria:
    # é o que faz os pictogramas, o portal do regente e o PEI terem dados coerentes.
    _ok(aee.update_student_disability_profile(student_id, {
        "disabilities": [
            {"category": "VISUAL", "suboption": "BAIXA_VISAO"},
            {"category": "TEA"},
        ],
    }), "perfil de deficiência do estudante")
    _ok(aee.enroll_student({
        "student_id": student_id,
        "responsible_employee_id": helena_id,
        "start_date": "2026-02-02",
        "weekly_frequency": 2,
        "status": "ATIVO",
        "notes": "Atendimento na Sala de Recursos Multifuncionais às segundas e quartas-feiras.",
    }), "inclusão do estudante no AEE")
    support = _ok(aee.create_support_type({
        "name": "Atendimento individual na Sala de Recursos",
        "category": "SALA_RECURSOS",
        "description": "Atividades de leitura ampliada, organização da rotina e uso de tecnologia assistiva.",
    }), "tipo de apoio")
    support_id = support.get("support_type_id") or support.get("id")
    for weekday in ("SEGUNDA", "QUARTA"):
        _ok(aee.create_professional_schedule({
            "employee_id": helena_id,
            "role_in_aee": "Professora do AEE",
            "weekday": weekday,
            "shift": "TARDE",
            "start_time": "13:30",
            "end_time": "17:30",
            "location": "Sala de Recursos Multifuncionais",
        }), f"escala da professora ({weekday})")
        _ok(aee.create_student_schedule({
            "student_id": student_id,
            "employee_id": helena_id,
            "support_type_id": support_id,
            "weekday": weekday,
            "start_time": "16:00",
            "end_time": "17:00",
            "room": "Sala de Recursos Multifuncionais",
        }), f"horário do estudante ({weekday})")
    _ok(aee.create_pei_plan({
        "student_id": student_id,
        "academic_year": 2026,
        "responsible_aee_employee_id": helena_id,
        "regular_teacher_name": regular_teacher,
        "case_study_anamnesis": (
            "Estudante do 9º Ano A com baixa visão e Transtorno do Espectro Autista (TEA); participa bem "
            "oralmente e precisa de rotina estruturada e antecipação de mudanças."
        ),
        "communication_profile": "Comunicação oral fluente; prefere instruções curtas e apoio visual.",
        "student_strengths": "Raciocínio lógico-matemático, interesse por tecnologia e leitura com apoio visual ampliado.",
        "barriers_identified": "Textos impressos em fonte pequena, excesso de estímulos sonoros e enunciados longos sem mediação.",
        "aee_plan_strategies": "Material com fonte ampliada (18 pt), alto contraste, roteiros visuais e atendimento na Sala de Recursos duas vezes por semana.",
        "assistive_technologies": "Lupa eletrônica e leitor de tela NVDA.",
        "srm_activities": "Leitura ampliada, organização da agenda semanal e treino com leitor de tela.",
        "weekly_frequency": 2,
        "curricular_adaptations": [{
            "subject": "Matemática",
            "adjusted_objectives": "Resolver problemas com equações do 1º grau com apoio visual.",
            "methodological_strategies": "Material em fonte ampliada, contraste elevado e passo a passo ilustrado.",
            "adapted_evaluation": "Prova ampliada, 30 minutos adicionais e mediação na leitura dos enunciados.",
        }],
        "short_term_goals": "Ler com autonomia enunciados de problemas em material ampliado e ampliar a interação em dupla.",
        "medium_term_goals": "Usar o leitor de tela nas atividades de pesquisa em sala.",
        "long_term_goals": "Concluir o 9º ano com as adaptações incorporadas à rotina das disciplinas.",
        "family_agreements": "Reunião bimestral com a responsável e envio semanal da agenda de atividades.",
        "evaluation_criteria": "Registro de autonomia na leitura e participação nas atividades em dupla.",
        "status": "PUBLICADO",
    }), "PEI do estudante")
    meeting_day, service_day = _next_weekdays(2)
    _ok(aee.create_slot({
        "employee_id": helena_id,
        "service_type": "REUNIAO",
        "slot_date": meeting_day.isoformat(),
        "start_time": "14:00",
        "end_time": "15:00",
        "target_audience": "TODOS",
        "notes": "Reunião com a família ou com docentes sobre o atendimento.",
    }), "vaga de reunião")
    _ok(aee.create_slot({
        "employee_id": helena_id,
        "service_type": "ATENDIMENTO_ALUNO",
        "slot_date": service_day.isoformat(),
        "start_time": "15:30",
        "end_time": "16:30",
        "target_audience": "TODOS",
        "notes": "Atendimento individual na Sala de Recursos.",
    }), "vaga de atendimento")
    return True


def seed_database(db_path: Optional[str] = None, *, reset: bool = True) -> bool:
    """Popula o banco de dados com dados consistentes para o MVP."""
    db = get_database(db_path)
    if reset:
        db.reset_database()
    db.initialize_database()

    # Repositórios
    student_repo = StudentRepository(db)
    teacher_repo = TeacherRepository(db)
    parent_repo = ParentRepository(db)
    classroom_repo = ClassroomRepository(db)
    assessment_repo = AssessmentRepository(db)
    grade_repo = GradeRepository(db)
    attendance_repo = AttendanceRepository(db)

    # Serviços
    sec_service = ServicosSecretaria(student_repo, classroom_repo, parent_repo)
    student_service = ServicosDoAluno(grade_repo, assessment_repo, student_repo, attendance_repo)

    # 1. Criar Professores
    prof_carlos = Teacher(
        name="Prof. Carlos Mendes",
        email="carlos.mendes@escola.edu.br",
        subjects=["Matemática", "Português"]
    )
    prof_carlos = teacher_repo.save(prof_carlos)

    prof_patricia = Teacher(
        name="Profa. Patrícia Lima",
        email="patricia.lima@escola.edu.br",
        subjects=["História", "Ciências"]
    )
    prof_patricia = teacher_repo.save(prof_patricia)

    # 2. Criar Turmas
    turma_9a = Classroom(
        year="9º Ano",
        identifier="A",
        shift=Shift.MANHA,
        level=EducationLevel.FUNDAMENTAL_II,
        teacher_id=prof_carlos.id
    )
    turma_9a = classroom_repo.save(turma_9a)

    turma_6b = Classroom(
        year="6º Ano",
        identifier="B",
        shift=Shift.MANHA,
        level=EducationLevel.FUNDAMENTAL_II,
        teacher_id=prof_carlos.id
    )
    turma_6b = classroom_repo.save(turma_6b)

    # 3. Criar Estudantes
    joao = Student(
        name="João Silva Oliveira",
        registration="ALU-2026-000001",
        email="joao.silva@aluno.escola.edu.br",
        active=True
    )
    joao = student_repo.save(joao)

    ana = Student(
        name="Ana Silva Oliveira",
        registration="ALU-2026-000002",
        email="ana.silva@aluno.escola.edu.br",
        active=True
    )
    ana = student_repo.save(ana)

    pedro = Student(
        name="Pedro Costa Santos",
        registration="ALU-2026-000003",
        email="pedro.costa@aluno.escola.edu.br",
        active=True
    )
    pedro = student_repo.save(pedro)

    # 4. Matricular Estudantes nas Turmas
    sec_service.matricular_aluno(joao.id, turma_9a.id, 2026)
    sec_service.matricular_aluno(pedro.id, turma_9a.id, 2026)
    sec_service.matricular_aluno(ana.id, turma_6b.id, 2026)

    # 5. Criar Responsável e Vincular
    maria = Parent(
        name="Maria Silva Oliveira",
        email="maria.silva@email.com",
        cpf="123.456.789-09",
        phone="(88) 99900-1001",
    )
    maria = parent_repo.save(maria)

    sec_service.vincular_responsavel(maria.id, joao.id, "Mãe")
    sec_service.vincular_responsavel(maria.id, ana.id, "Mãe")
    sec_service.vincular_responsavel(maria.id, pedro.id, "Tutora")

    # 6. Criar Avaliações para 2026 (1 Avaliação Bimestral Principal por Disciplina e Bimestre)
    # Matemática - 9º Ano
    av_mat_1bim = assessment_repo.save(Assessment(
        title="Prova Bimestral (1º Bimestre) - Matemática",
        subject="Matemática",
        description="Álgebra, Equações e Geometria",
        assessment_type=AssessmentType.PROVA,
        max_score=10.0,
        weight=1.0,
        bimester=Bimester.PRIMEIRO,
        academic_year=2026,
        assessment_date=date(2026, 3, 15)
    ))

    av_mat_2bim = assessment_repo.save(Assessment(
        title="Prova Bimestral (2º Bimestre) - Matemática",
        subject="Matemática",
        description="Funções e Gráficos",
        assessment_type=AssessmentType.PROVA,
        max_score=10.0,
        weight=1.0,
        bimester=Bimester.SEGUNDO,
        academic_year=2026,
        assessment_date=date(2026, 6, 10)
    ))

    # Português - 9º Ano
    av_port_1bim = assessment_repo.save(Assessment(
        title="Prova Bimestral (1º Bimestre) - Português",
        subject="Português",
        description="Interpretação e Análise Sintática",
        assessment_type=AssessmentType.PROVA,
        max_score=10.0,
        weight=1.0,
        bimester=Bimester.PRIMEIRO,
        academic_year=2026,
        assessment_date=date(2026, 3, 20)
    ))

    # História - 9º Ano
    av_hist_1bim = assessment_repo.save(Assessment(
        title="Prova Bimestral (1º Bimestre) - História",
        subject="História",
        description="Brasil República e Cidadania",
        assessment_type=AssessmentType.PROVA,
        max_score=10.0,
        weight=1.0,
        bimester=Bimester.PRIMEIRO,
        academic_year=2026,
        assessment_date=date(2026, 3, 25)
    ))

    # Ciências - 9º Ano
    av_cien_1bim = assessment_repo.save(Assessment(
        title="Prova Bimestral (1º Bimestre) - Ciências",
        subject="Ciências",
        description="Química e Tabela Periódica",
        assessment_type=AssessmentType.PROVA,
        max_score=10.0,
        weight=1.0,
        bimester=Bimester.PRIMEIRO,
        academic_year=2026,
        assessment_date=date(2026, 3, 22)
    ))

    # 7. Lançar Notas Iniciais
    # João Silva (9º Ano A)
    student_service.lancar_nota(joao.id, av_mat_1bim.id, 8.5, "Prof. Carlos Mendes")
    student_service.lancar_nota(joao.id, av_mat_2bim.id, 7.5, "Prof. Carlos Mendes")
    student_service.lancar_nota(joao.id, av_port_1bim.id, 7.5, "Prof. Carlos Mendes")
    student_service.lancar_nota(joao.id, av_hist_1bim.id, 8.5, "Profa. Patrícia Lima")
    student_service.lancar_nota(joao.id, av_cien_1bim.id, 9.0, "Profa. Patrícia Lima")

    # Pedro Costa (9º Ano A)
    student_service.lancar_nota(pedro.id, av_mat_1bim.id, 7.0, "Prof. Carlos Mendes")
    student_service.lancar_nota(pedro.id, av_port_1bim.id, 7.5, "Prof. Carlos Mendes")
    student_service.lancar_nota(pedro.id, av_hist_1bim.id, 8.0, "Profa. Patrícia Lima")
    student_service.lancar_nota(pedro.id, av_cien_1bim.id, 8.5, "Profa. Patrícia Lima")

    # Ana Silva (6º Ano B)
    av_ana_mat = assessment_repo.save(Assessment(
        title="Prova Bimestral (1º Bimestre) - Matemática",
        subject="Matemática",
        description="Operações com Frações",
        assessment_type=AssessmentType.PROVA,
        max_score=10.0,
        weight=1.0,
        bimester=Bimester.PRIMEIRO,
        academic_year=2026,
        assessment_date=date(2026, 3, 18)
    ))
    av_ana_port = assessment_repo.save(Assessment(
        title="Prova Bimestral (1º Bimestre) - Português",
        subject="Português",
        description="Gramática e Produção de Texto",
        assessment_type=AssessmentType.PROVA,
        max_score=10.0,
        weight=1.0,
        bimester=Bimester.PRIMEIRO,
        academic_year=2026,
        assessment_date=date(2026, 3, 22)
    ))
    student_service.lancar_nota(ana.id, av_ana_mat.id, 5.5, "Prof. Carlos Mendes")
    student_service.lancar_nota(ana.id, av_ana_port.id, 5.0, "Prof. Carlos Mendes")

    # 8. Lançar Frequências (Março 2026) — somente nos dias letivos em que a turma tem Matemática
    #    na grade (item 11 abaixo), com o número de aulas de cada dia (BE-21 / D5).
    #    9º Ano A: segunda (2 aulas), quarta (2) e sexta (1) -> 13 dias, 22 aulas no mês.
    #    6º Ano B: terça (2 aulas) e quinta (2)              ->  9 dias, 18 aulas no mês.
    grade_9a = {0: 2, 2: 2, 4: 1}   # date.weekday(): 0 = segunda ... 4 = sexta
    grade_6b = {1: 2, 3: 2}

    def _dias_de_aula(grade):
        return [
            (date(2026, 3, dia), grade[date(2026, 3, dia).weekday()])
            for dia in range(1, 32)
            if date(2026, 3, dia).weekday() in grade
        ]

    # João: falta justificada na quarta 11/03 (atestado) e falta na sexta 20/03 -> 95,5%
    for d, aulas in _dias_de_aula(grade_9a):
        if d.day == 11:
            attendance_repo.save(Attendance(
                student=joao, subject="Matemática", attendance_date=d, lessons_count=aulas,
                is_present=False, justified=True, justification="Atestado médico odontológico",
            ))
        else:
            attendance_repo.save(Attendance(
                student=joao, subject="Matemática", attendance_date=d, lessons_count=aulas,
                is_present=d.day != 20, justified=False,
            ))

    # Ana: frequência crítica de 72,2% (abaixo do limite legal de 75%): faltas em 03/03 e 10/03 e
    # saída antecipada (1 das 2 aulas) em 17/03 -> 5 de 18 aulas
    for d, aulas in _dias_de_aula(grade_6b):
        if d.day == 17:
            attendance_repo.save(Attendance(
                student=ana, subject="Matemática", attendance_date=d, lessons_count=aulas,
                present_lessons=1, absent_lessons=1,
            ))
        else:
            attendance_repo.save(Attendance(
                student=ana, subject="Matemática", attendance_date=d, lessons_count=aulas,
                is_present=d.day not in (3, 10), justified=False,
            ))

    # Pedro: uma falta (1 aula) na sexta 06/03 -> 95,5%
    for d, aulas in _dias_de_aula(grade_9a):
        attendance_repo.save(Attendance(
            student=pedro, subject="Matemática", attendance_date=d, lessons_count=aulas,
            is_present=d.day != 6, justified=False,
        ))

    # 10. Criar Avisos e Comunicados Iniciais
    announcement_repo = AnnouncementRepository(db)
    announcements_data = [
        {
            "title": "Reunião de Pais e Mestres do 1º Bimestre",
            "content": "Prezados pais e responsáveis, convidamos todos para a Reunião Pedagógica Bimestral que ocorrerá no próximo sábado, às 09:00 no auditório da escola. Apresentaremos o balanço pedagógico e alinhamento de metas.",
            "category": "URGENT",
            "sender_role": "COORDENACAO",
            "sender_name": "Profa. Regina Vasconcelos",
            "sender": "Coordenação Pedagógica",
            "target_type": "ALL",
            "tags": [
                {"label": "Reunião de Pais", "color": "#1B4F8A", "bg": "#EEF2F7"},
                {"label": "Presencial", "color": "#059669", "bg": "#ECFDF5"}
            ],
            "date_published": "2026-06-20",
            "is_read": False
        },
        {
            "title": "Campanha de Vacinação Escolar 2026",
            "content": "A equipe de saúde municipal estará presente na escola para atualização das cadernetas de vacinação dos alunos do Ensino Fundamental. Tragam o cartão de vacina e autorização assinada.",
            "category": "EVENT",
            "sender_role": "SECRETARIA",
            "sender_name": "Fabiana Souza",
            "sender": "Secretaria Escolar",
            "target_type": "ALL",
            "tags": [
                {"label": "Saúde / Vacinação", "color": "#059669", "bg": "#ECFDF5"},
                {"label": "Documentação", "color": "#6366F1", "bg": "#EEF2FF"}
            ],
            "date_published": "2026-06-15",
            "is_read": False
        },
        {
            "title": "Plantão de Dúvidas de Álgebra e Geometria",
            "content": "Avisamos aos estudantes do 9º Ano A que realizaremos um plantão especial para esclarecimento de dúvidas sobre equações e polinômios todas as terças-feiras às 14:00.",
            "category": "GENERAL",
            "sender_role": "PROFESSOR",
            "sender_name": "Prof. Carlos Mendes",
            "sender": "Prof. Carlos Mendes — Matemática (9º Ano A)",
            "target_type": "CLASSROOM",
            "classroom_id": turma_9a.id,
            "subject": "Matemática",
            "tags": [
                {"label": "Plantão de Dúvidas", "color": "#D97706", "bg": "#FFFBEB"},
                {"label": "Reforço", "color": "#8B5CF6", "bg": "#F5F3FF"}
            ],
            "date_published": "2026-06-05",
            "is_read": True,
            "read_at": "2026-06-06 10:15:00"
        },
        {
            "title": "Aviso Individual: Entrega do Trabalho de Geometria",
            "content": "Parabéns ao estudante João Silva pela excelente pontuação na Avaliação 1. Lembramos que a entrega do trabalho complementar de geometria espacial está agendada para a próxima sexta-feira.",
            "category": "IMPORTANT",
            "sender_role": "PROFESSOR",
            "sender_name": "Prof. Carlos Mendes",
            "sender": "Prof. Carlos Mendes — Matemática (9º Ano A)",
            "target_type": "STUDENT",
            "classroom_id": turma_9a.id,
            "student_id": joao.id,
            "subject": "Matemática",
            "tags": [
                {"label": "Entrega de Trabalhos", "color": "#2563EB", "bg": "#EFF6FF"},
                {"label": "Elogio Acadêmico", "color": "#10B981", "bg": "#ECFDF5"}
            ],
            "date_published": "2026-06-10",
            "is_read": False
        }
    ]

    for a_data in announcements_data:
        announcement_repo.save(a_data)

    # 11. Grade horária padrão para persistência real do Diário Docente (FE-16)
    sched_repo = ScheduleRepository(db)
    sched_repo.save_schedule(
        turma_9a.id,
        "Matemática",
        [
            {"weekday": 1, "lessons_count": 2},  # Segunda
            {"weekday": 3, "lessons_count": 2},  # Quarta
            {"weekday": 5, "lessons_count": 1},  # Sexta
        ],
        valid_from="2026-02-01",
        valid_until="2026-12-18",
    )
    sched_repo.save_schedule(
        turma_6b.id,
        "Matemática",
        [
            {"weekday": 2, "lessons_count": 2},  # Terça
            {"weekday": 4, "lessons_count": 2},  # Quinta
        ],
        valid_from="2026-02-01",
        valid_until="2026-12-18",
    )

    # 12. Enriquecer fichas Secretaria/RH dos registros seed e criar credenciais PBKDF2
    ensure_seed_credentials_and_profiles(db_path)

    # 13. Dados de demonstração do AEE (BE-34): professora, inclusão, horários, PEI e vagas
    ensure_seed_aee_demo(db_path)

    print("🌱 Carga de dados pedagógicos (Seed Data) finalizada com sucesso!")
    return True


def ensure_database_initialized(db_path: Optional[str] = None, *, seed_if_new: bool = True) -> bool:
    """
    Inicializa o schema SQLite de forma idempotente sem apagar registros existentes.
    Popula os dados iniciais apenas quando o banco ainda não foi inicializado.
    """
    db = get_database(db_path)
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='students'"
    )
    already_initialized = cursor.fetchone() is not None
    conn.close()

    if already_initialized:
        db.initialize_database()
        ensure_seed_credentials_and_profiles(db_path)
        return True

    if seed_if_new:
        return seed_database(db_path, reset=False)

    return db.initialize_database()


if __name__ == "__main__":
    seed_database()

