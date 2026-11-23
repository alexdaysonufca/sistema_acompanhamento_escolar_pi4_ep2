"""
Controladores REST da aplicação TrAcEs.
Orquestram chamadas aos serviços e repositórios da Clean Architecture.
"""
from pathlib import Path
from datetime import date, datetime
from typing import Callable, Dict, Any, List, Optional, Tuple
import calendar
import sqlite3

from src.domain.labels import classroom_label, label_catalog
from src.domain.models import (
    Student, Teacher, Parent, Classroom, Assessment, Grade, Attendance,
    EducationLevel, Shift, AssessmentType, Bimester,
    BloodType, ContractType, EmergencyContact, EmergencyContactRelationship,
    Employee, EmployeeRole, EmploymentLinkType,
    GuardianEntry, GuardianRole, MedicalReportMetadata,
    RegistrationKind, SchoolSector, StudentDossier,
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
    SecretaryStudentRepository,
    EmployeeRepository,
    MedicalDocumentRepository,
    load_student_disabilities_map,
)
from src.infrastructure.aee_repository import AEERepository
from src.infrastructure.file_storage import MedicalReportStorage
from src.application.auth_service import (
    VALID_ROLES,
    create_jwt_token,
    get_auth_mode,
    verify_password,
)
from src.application.services import (
    ServicosSecretaria,
    ServicosDoAluno,
    RegistrationGeneratorService,
)
from src.presentation.validators import (
    FieldRule,
    check_academic_year,
    check_birth_date,
    check_classroom_year,
    check_employee_birth_date,
    check_student_birth_date,
    check_cpf,
    check_email,
    check_phone_br,
    check_iso_date,
    check_single_alpha,
    conflict_error_response,
    get_shared_inclusive_catalog,
    not_found_response,
    validate_address_block,
    validate_inclusive_blocks,
    validate_medical_report_payload,
    validate_payload,
    validation_error_response,
)
from src.utils import UF_BRASILEIRAS, validar_matricula_aluno


class AppContext:
    """Contêiner de Injeção de Dependências para os controladores."""

    def __init__(self, db_path: Optional[str] = None):
        self.db = get_database(db_path)
        self.student_repo = StudentRepository(self.db)
        self.teacher_repo = TeacherRepository(self.db)
        self.parent_repo = ParentRepository(self.db)
        self.classroom_repo = ClassroomRepository(self.db)
        self.assessment_repo = AssessmentRepository(self.db)
        self.grade_repo = GradeRepository(self.db)
        self.attendance_repo = AttendanceRepository(self.db)
        self.announcement_repo = AnnouncementRepository(self.db)
        self.schedule_repo = ScheduleRepository(self.db)
        self.auth_repo = AuthCredentialRepository(self.db)
        self.sec_student_repo = SecretaryStudentRepository(self.db)
        self.employee_repo = EmployeeRepository(self.db)
        self.medical_doc_repo = MedicalDocumentRepository(self.db)
        self.aee_repo = AEERepository(self.db)
        storage_dir = (Path(db_path).resolve().parent / "uploads_medical_reports") if db_path else None
        self.medical_storage = MedicalReportStorage(storage_dir)

        self.reg_service = RegistrationGeneratorService(self.db)
        self.sec_service = ServicosSecretaria(
            self.student_repo, self.classroom_repo, self.parent_repo
        )
        self.student_service = ServicosDoAluno(
            self.grade_repo, self.assessment_repo, self.student_repo, self.attendance_repo
        )


class AuthController:
    """Controlador de Autenticação e Sessão."""

    def __init__(self, ctx: AppContext):
        self.ctx = ctx

    def login(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "email": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "password": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "role": FieldRule(
                    "str",
                    required=False,
                    choices=list(VALID_ROLES),
                    case_insensitive_choices=True,
                ),
            },
        )
        if err:
            return err

        email = (cleaned.get("email") or "").strip().lower()
        password = cleaned.get("password")
        requested_role = (cleaned.get("role") or "").upper() or None
        auth_mode = get_auth_mode()

        # BE-03: e-mail e senha são sempre obrigatórios (não existe mais login sem senha
        # nem entrada automática como "primeiro usuário" do perfil).
        missing = {}
        if not email:
            missing["email"] = "Informe o e-mail."
        if not password:
            missing["password"] = "Informe a senha."
        if missing:
            return validation_error_response("Informe e-mail e senha para entrar.", missing)

        invalid_credentials = {
            "error": "Credenciais inválidas.",
            "mensagem": "E-mail ou senha incorretos.",
            "code": 401,
        }
        credential = self.ctx.auth_repo.find_by_email(email)
        if not credential or not verify_password(password, credential["password_hash"]):
            return invalid_credentials
        if not credential.get("active"):
            return {
                "error": "Conta desativada.",
                "mensagem": "Esta conta está inativa e não pode realizar login.",
                "code": 403,
            }
        # O perfil vem da credencial; se o cliente informar outro, a resposta é a mesma de
        # credencial inválida (não revela quais e-mails existem em cada perfil).
        if requested_role and requested_role != credential["role"]:
            return invalid_credentials
        role = credential["role"]

        def _check_password_if_needed(target_email: str) -> Optional[Dict[str, Any]]:
            # A senha já foi verificada acima; garante apenas que a entidade corresponde à credencial.
            if (target_email or "").strip().lower() != email:
                return invalid_credentials
            return None

        if role == "TEACHER":
            all_teachers = self.ctx.teacher_repo.list_all(only_active=False)
            if email:
                teacher = next((t for t in all_teachers if t.email.lower() == email), None)
                if teacher and not teacher.active:
                    return {
                        "error": "Docente inativo.",
                        "mensagem": "Este docente está inativo ou não exerce mais o cargo de professor.",
                        "code": 403,
                    }
            else:
                active_teachers = [t for t in all_teachers if t.active]
                teacher = active_teachers[0] if active_teachers else None

            if not teacher:
                return not_found_response("Professor não encontrado.")

            pwd_err = _check_password_if_needed(teacher.email)
            if pwd_err:
                return pwd_err

            token = create_jwt_token(
                subject_id=teacher.id,
                role="TEACHER",
                name=teacher.name,
                email=teacher.email,
            )
            return {
                "token": token,
                "token_type": "Bearer",
                "auth_mode": auth_mode,
                "user": {
                    "id": teacher.id,
                    "name": teacher.name,
                    "email": teacher.email,
                    "role": "TEACHER",
                    "subjects": teacher.subjects,
                },
            }

        if role == "STUDENT":
            students = self.ctx.student_repo.list_all()
            student = next((s for s in students if (s.email or "").lower() == email), None) if email else (students[0] if students else None)
            if not student:
                return not_found_response("Estudante não encontrado.")
            pwd_err = _check_password_if_needed(student.email or "")
            if pwd_err:
                return pwd_err
            token = create_jwt_token(
                subject_id=student.id,
                role="STUDENT",
                name=student.name,
                email=student.email or "",
            )
            return {
                "token": token,
                "token_type": "Bearer",
                "auth_mode": auth_mode,
                "user": {
                    "id": student.id,
                    "student_id": student.id,
                    "name": student.name,
                    "email": student.email or "",
                    "registration": student.registration,
                    "role": "STUDENT",
                },
            }

        if role in ("SECRETARY", "HR", "AEE", "DEV"):
            cred = self.ctx.auth_repo.find_by_email(email) if email else self.ctx.auth_repo.find_first_by_role(role)
            if cred and cred["role"] != role and email:
                # Permite buscar funcionário/docente AEE quando logando como AEE ou institucional
                cred = None
            if not cred and role == "AEE" and email:
                emps = self.ctx.employee_repo.list_all({"is_aee_teacher": True, "active": True})
                aee_emp = next((e for e in emps if (e.get("email") or "").lower() == email), None)
                if aee_emp:
                    pwd_err = _check_password_if_needed(email)
                    if pwd_err:
                        return pwd_err
                    token = create_jwt_token(
                        subject_id=aee_emp["employee_id"],
                        role="AEE",
                        name=aee_emp["name"],
                        email=aee_emp.get("email") or email,
                    )
                    return {
                        "token": token,
                        "token_type": "Bearer",
                        "auth_mode": auth_mode,
                        "user": {
                            "id": aee_emp["employee_id"],
                            "name": aee_emp["name"],
                            "email": aee_emp.get("email") or email,
                            "role": "AEE",
                        },
                    }
            if not cred:
                return not_found_response(f"Usuário para o perfil '{role}' não encontrado.")
            pwd_err = _check_password_if_needed(cred["email"])
            if pwd_err:
                return pwd_err
            uid = int(cred.get("entity_id") or cred["credential_id"])
            token = create_jwt_token(
                subject_id=uid,
                role=role,
                name=cred["display_name"],
                email=cred["email"],
            )
            return {
                "token": token,
                "token_type": "Bearer",
                "auth_mode": auth_mode,
                "user": {
                    "id": uid,
                    "name": cred["display_name"],
                    "email": cred["email"],
                    "role": role,
                },
            }

        # Default: PARENT
        parents = self.ctx.parent_repo.list_all()
        if email:
            parent = next((p for p in parents if p.email.lower() == email), None)
        else:
            parent = parents[0] if parents else None

        if not parent:
            return not_found_response("Responsável não encontrado.")

        pwd_err = _check_password_if_needed(parent.email)
        if pwd_err:
            return pwd_err

        dependents_ids = self.ctx.parent_repo.get_students(parent.id)
        token = create_jwt_token(
            subject_id=parent.id,
            role="PARENT",
            name=parent.name,
            email=parent.email,
        )
        return {
            "token": token,
            "token_type": "Bearer",
            "auth_mode": auth_mode,
            "user": {
                "id": parent.id,
                "name": parent.name,
                "email": parent.email,
                "role": "PARENT",
                "dependents": dependents_ids,
            },
        }


class StudentController:
    """Controlador CRUD de Estudantes."""

    def __init__(self, ctx: AppContext):
        self.ctx = ctx

    @staticmethod
    def _serialize(student: Student, disabilities: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        return {
            "id": student.id,
            "student_id": student.id,
            "name": student.name,
            "registration": student.registration,
            "email": student.email,
            "phone": student.phone or "",
            "active": student.active,
            "disabilities": disabilities if disabilities is not None else [],
        }

    def list_students(self) -> List[Dict[str, Any]]:
        students = self.ctx.student_repo.list_all()
        dis_map = load_student_disabilities_map(self.ctx.db, [s.id for s in students if s.id is not None])
        return [self._serialize(s, dis_map.get(s.id, [])) for s in students]

    def get_student(self, student_id: int) -> Dict[str, Any]:
        student = self.ctx.student_repo.find_by_id(student_id)
        if not student:
            return not_found_response("Estudante não encontrado.")
        dis_map = load_student_disabilities_map(self.ctx.db, [student_id])
        return self._serialize(student, dis_map.get(student_id, []))

    def create_student(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "name": FieldRule("str", required=True, min_length=3),
                "registration": FieldRule("str", required=True, min_length=3),
                "email": FieldRule("str", required=True, custom_validator=check_email),
                "phone": FieldRule("str", required=True, custom_validator=check_phone_br),
                "active": FieldRule("bool", required=False),
            },
        )
        if err:
            return err

        student = Student(
            name=cleaned["name"],
            registration=cleaned["registration"],
            email=cleaned["email"],
            phone=cleaned["phone"],
            active=cleaned.get("active", True),
        )
        try:
            saved = self.ctx.student_repo.save(student)
        except sqlite3.IntegrityError as exc:
            msg = str(exc).lower()
            if "registration" in msg:
                return conflict_error_response("Já existe um estudante com esta matrícula.")
            if "email" in msg:
                return conflict_error_response("Já existe um estudante com este e-mail.")
            return conflict_error_response("Conflito de unicidade ao cadastrar estudante.")

        return self._serialize(saved)

    def update_student(self, student_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        existing = self.ctx.student_repo.find_by_id(student_id)
        if not existing:
            return not_found_response("Estudante não encontrado.")

        cleaned, err = validate_payload(
            data,
            {
                "name": FieldRule("str", required=True, min_length=3),
                "registration": FieldRule("str", required=True, min_length=3),
                "email": FieldRule("str", required=True, custom_validator=check_email),
                "phone": FieldRule("str", required=True, custom_validator=check_phone_br),
                "active": FieldRule("bool", required=False),
            },
        )
        if err:
            return err

        if (
            validar_matricula_aluno(existing.registration)
            and cleaned["registration"].strip().upper() != existing.registration.strip().upper()
        ):
            return validation_error_response(
                "A matrícula vitalícia do estudante (ALU-AAAA-NNNNNN) é imutável e não pode ser alterada.",
                {"registration": "Matrícula vitalícia ALU-AAAA-NNNNNN não pode ser alterada."},
            )

        updated = Student(
            student_id=student_id,
            name=cleaned["name"],
            registration=cleaned["registration"],
            email=cleaned["email"],
            phone=cleaned["phone"],
            active=cleaned.get("active", existing.active),
        )
        try:
            saved = self.ctx.student_repo.save(updated)
        except sqlite3.IntegrityError as exc:
            msg = str(exc).lower()
            if "registration" in msg:
                return conflict_error_response("Já existe outro estudante com esta matrícula.")
            if "email" in msg:
                return conflict_error_response("Já existe outro estudante com este e-mail.")
            return conflict_error_response("Conflito de unicidade ao atualizar estudante.")

        return self._serialize(saved)

    def delete_student(self, student_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.student_repo.find_by_id(student_id):
            return not_found_response("Estudante não encontrado.")
        return _delete_owner_with_report_cleanup(
            self.ctx,
            RegistrationKind.ALUNO,
            student_id,
            self.ctx.student_repo.delete,
            "Não é possível excluir estudante com histórico de avaliações/matrículas protegidas.",
        )


class ParentController:
    """Controlador de Acesso do Responsável."""

    def __init__(self, ctx: AppContext):
        self.ctx = ctx

    def _resolve_subject_teachers_map(self) -> Dict[str, str]:
        """BE-15: Mapeia disciplina -> nome do docente ativo diretamente do SQLite."""
        conn = self.ctx.db.get_connection()
        try:
            rows = conn.execute(
                """
                SELECT ts.subject, t.name
                FROM teacher_subjects ts
                JOIN teachers t ON t.teacher_id = ts.teacher_id
                WHERE t.active = 1
                ORDER BY t.teacher_id ASC
                """
            ).fetchall()
            mapping: Dict[str, str] = {}
            for r in rows:
                subj = r["subject"]
                if subj not in mapping:
                    mapping[subj] = r["name"]
            return mapping
        finally:
            conn.close()

    def get_dependents(self, parent_id: int) -> List[Dict[str, Any]]:
        # BE-17: uma única conexão para as dezenas de consultas curtas do painel da família
        with self.ctx.db.shared_connection():
            return self._build_dependents(parent_id)

    def _build_dependents(self, parent_id: int) -> List[Dict[str, Any]]:
        student_ids = self.ctx.parent_repo.get_students(parent_id)
        dis_map = load_student_disabilities_map(self.ctx.db, student_ids)
        result = []
        for sid in student_ids:
            student = self.ctx.student_repo.find_by_id(sid)
            if not student:
                continue

            # Buscar turma ativa e disciplinas/frequência reais no SQLite (BE-15)
            conn = self.ctx.db.get_connection()
            try:
                cursor = conn.cursor()
                c_row = cursor.execute(
                    """
                    SELECT c.year, c.identifier, c.shift, ce.academic_year
                    FROM classroom_enrollments ce
                    JOIN classrooms c ON ce.classroom_id = c.classroom_id
                    WHERE ce.student_id = ? AND ce.status = 'ACTIVE'
                    ORDER BY ce.academic_year DESC, ce.enrollment_id DESC LIMIT 1
                    """,
                    (sid,),
                ).fetchone()

                subj_rows = cursor.execute(
                    """
                    SELECT DISTINCT a.subject, a.academic_year
                    FROM grades g
                    JOIN assessments a ON a.assessment_id = g.assessment_id
                    WHERE g.student_id = ?
                    ORDER BY a.academic_year DESC
                    """,
                    (sid,),
                ).fetchall()

                att_row = cursor.execute(
                    """
                    SELECT COALESCE(SUM(lessons_count), 0) AS total_lessons,
                           COALESCE(SUM(present_lessons), 0) AS present_lessons,
                           COALESCE(SUM(CASE WHEN is_justified = 0 THEN absent_lessons ELSE 0 END), 0) AS unjust_abs,
                           COALESCE(SUM(CASE WHEN is_justified = 1 THEN absent_lessons ELSE 0 END), 0) AS just_abs
                    FROM attendance
                    WHERE student_id = ?
                    """,
                    (sid,),
                ).fetchone()
            finally:
                conn.close()

            classroom_name = f"{c_row['year']} {c_row['identifier']}" if c_row else "Não enturmado"
            shift_name = c_row["shift"] if c_row else None

            # Calcular média real sobre disciplinas com notas lançadas
            medias = []
            seen_pairs = set()
            target_year = int(c_row["academic_year"]) if c_row else (int(subj_rows[0]["academic_year"]) if subj_rows else 2026)
            for sr in subj_rows:
                pair = (sr["subject"], int(sr["academic_year"]))
                if pair[1] != target_year or pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                b = self.ctx.student_service.gerar_boletim(sid, sr["subject"], target_year)
                if b.media_anual is not None:
                    medias.append(b.media_anual)

            avg_grade = round(sum(medias) / len(medias), 2) if medias else None

            total_lessons = int(att_row["total_lessons"] or 0) if att_row else 0
            present_lessons = int(att_row["present_lessons"] or 0) if att_row else 0
            unjust_abs = int(att_row["unjust_abs"] or 0) if att_row else 0
            just_abs = int(att_row["just_abs"] or 0) if att_row else 0
            att_rate = round(((present_lessons + just_abs) / total_lessons) * 100.0, 1) if total_lessons > 0 else None
            faltas_count = unjust_abs

            has_critical_attendance = (att_rate is not None and att_rate < 75.0)
            has_low_grades = (avg_grade is not None and avg_grade < 6.0)

            result.append({
                "student_id": student.id,
                "name": student.name,
                "registration": student.registration,
                "email": student.email,
                "classroom": classroom_name,
                "shift": shift_name,
                "average_grade": avg_grade,
                "attendance_rate": att_rate,
                "total_absences": faltas_count,
                "disabilities": dis_map.get(sid, []),
                "alerts": {
                    "critical_attendance": has_critical_attendance,
                    "low_grades": has_low_grades
                }
            })
        return result

    def get_report_card(self, student_id: int, year: int = 2026) -> Dict[str, Any]:
        # BE-17: uma única conexão para as consultas por disciplina e bimestre
        with self.ctx.db.shared_connection():
            return self._build_report_card(student_id, year)

    def _build_report_card(self, student_id: int, year: int = 2026) -> Dict[str, Any]:
        student = self.ctx.student_repo.find_by_id(student_id)
        if not student:
            return not_found_response("Estudante não encontrado.")

        # Buscar dados reais da turma ativa e frequência agregada (BE-15)
        conn = self.ctx.db.get_connection()
        try:
            cursor = conn.cursor()
            c_row = cursor.execute(
                """
                SELECT c.year, c.identifier, c.shift
                FROM classroom_enrollments ce
                JOIN classrooms c ON ce.classroom_id = c.classroom_id
                WHERE ce.student_id = ? AND ce.status = 'ACTIVE'
                ORDER BY ce.academic_year DESC, ce.enrollment_id DESC LIMIT 1
                """,
                (student_id,),
            ).fetchone()
            att_row = cursor.execute(
                """
                SELECT COALESCE(SUM(lessons_count), 0) AS total_lessons,
                       COALESCE(SUM(present_lessons), 0) AS present_lessons,
                       COALESCE(SUM(CASE WHEN is_justified = 1 THEN absent_lessons ELSE 0 END), 0) AS just_abs
                FROM attendance
                WHERE student_id = ? AND substr(attendance_date, 1, 4) = ?
                """,
                (student_id, str(year)),
            ).fetchone()
        finally:
            conn.close()

        classroom_name = f"{c_row['year']} {c_row['identifier']}" if c_row else "Não enturmado"
        shift_name = c_row["shift"] if c_row else None
        total_lessons = int(att_row["total_lessons"] or 0) if att_row else 0
        present_lessons = int(att_row["present_lessons"] or 0) if att_row else 0
        just_abs = int(att_row["just_abs"] or 0) if att_row else 0
        overall_att_rate = round(((present_lessons + just_abs) / total_lessons) * 100.0, 1) if total_lessons > 0 else None

        teacher_map = self._resolve_subject_teachers_map()
        subjects = ["Matemática", "Português", "História", "Ciências", "Geografia", "Artes", "Educação Física", "Inglês"]
        report_rows = []

        for subj in subjects:
            boletim = self.ctx.student_service.gerar_boletim(student_id, subj, year)
            teacher_name = teacher_map.get(subj, "Professor(a) a definir")  # FE-12

            # FE-09: situação final só com os 4 bimestres lançados; antes disso, a situação é parcial
            bimesters = [boletim.media_1bim, boletim.media_2bim, boletim.media_3bim, boletim.media_4bim]
            launched = sum(1 for grade in bimesters if grade is not None)
            if boletim.media_anual is None:
                status = "Em andamento"
            elif launched < 4:
                status = "Parcial: acima da média" if boletim.media_anual >= 6.0 else "Parcial: abaixo da média"
            elif boletim.media_anual >= 6.0:
                status = "Aprovado"
            elif boletim.media_anual >= 4.0:
                status = "Recuperação"
            else:
                status = "Reprovado"

            report_rows.append({
                "subject": subj,
                "teacher": teacher_name,
                "bimester_grades": {
                    "1": boletim.media_1bim,
                    "2": boletim.media_2bim,
                    "3": boletim.media_3bim,
                    "4": boletim.media_4bim
                },
                "final_average": boletim.media_anual,
                "status": status
            })

        return {
            "student_id": student.id,
            "student_name": student.name,
            "registration": student.registration,
            "classroom": classroom_name,
            "shift": shift_name,
            "academic_year": year,
            "attendance_rate": overall_att_rate,
            "disabilities": load_student_disabilities_map(self.ctx.db, [student_id]).get(student_id, []),
            "report": report_rows
        }

    def get_detailed_assessments(self, student_id: int, subject: str = "Matemática", year: int = 2026) -> Dict[str, Any]:
        student = self.ctx.student_repo.find_by_id(student_id)
        if not student:
            return not_found_response("Estudante não encontrado.")

        bim_names = {
            Bimester.PRIMEIRO: "1º Bimestre",
            Bimester.SEGUNDO: "2º Bimestre",
            Bimester.TERCEIRO: "3º Bimestre",
            Bimester.QUARTO: "4º Bimestre"
        }

        bimesters_data = []
        for bim in [Bimester.PRIMEIRO, Bimester.SEGUNDO, Bimester.TERCEIRO, Bimester.QUARTO]:
            grades = self.ctx.grade_repo.find_by_student_and_bimester(student_id, subject, bim, year)
            items = []
            for idx, g in enumerate(grades):
                status = "Aprovado" if g.score >= 6.0 else ("Recuperação" if g.score >= 4.0 else "Reprovado")
                seq_title = f"Avaliação {idx + 1}"
                items.append({
                    "id": g.id,
                    "assessment_id": g.assessment.id if g.assessment else 0,
                    "seq_title": seq_title,
                    "title": seq_title,
                    "original_title": g.assessment.title if g.assessment else seq_title,
                    "type": g.assessment.assessment_type.value if g.assessment else "Prova",
                    "description": g.assessment.description if g.assessment else "",
                    "max_score": g.assessment.max_score if g.assessment else 10.0,
                    "weight": g.assessment.weight if g.assessment else 1.0,
                    "score": g.score,
                    "status": status,
                    "date": g.assessment.assessment_date.isoformat() if (g.assessment and g.assessment.assessment_date) else None
                })
            
            media_bim = self.ctx.student_service.calcular_media_bimestral(student_id, subject, bim, year)
            bimesters_data.append({
                "bimester": bim.value,
                "bimester_name": bim_names[bim],
                "next_seq_title": f"Avaliação {len(items) + 1}",
                "average": media_bim,
                "assessments": items
            })

        boletim = self.ctx.student_service.gerar_boletim(student_id, subject, year)

        return {
            "student_id": student.id,
            "student_name": student.name,
            "subject": subject,
            "academic_year": year,
            "disabilities": load_student_disabilities_map(self.ctx.db, [student_id]).get(student_id, []),
            "annual_average": boletim.media_anual,
            "formula": "Σ(nota × peso) / Σ(peso)",
            "bimesters": bimesters_data
        }

    def get_attendance_calendar(self, student_id: int, subject: str = "Matemática", month: int = 3, year: int = 2026) -> Dict[str, Any]:
        student = self.ctx.student_repo.find_by_id(student_id)
        if not student:
            return not_found_response("Estudante não encontrado.")

        _, num_days = calendar.monthrange(year, month)
        start_d = date(year, month, 1)
        end_d = date(year, month, num_days)

        extrato = self.ctx.student_service.consultar_extrato(student_id, subject, start_d, end_d)
        attendances = self.ctx.attendance_repo.find_by_student_and_period(student_id, subject, start_d, end_d)
        att_map = {a.attendance_date.isoformat(): a for a in attendances if a.attendance_date}

        calendar_days = []
        justifications = []

        for d in range(1, num_days + 1):
            cur_date = date(year, month, d)
            iso_d = cur_date.isoformat()
            is_weekend = cur_date.weekday() >= 5

            if iso_d in att_map:
                att = att_map[iso_d]
                if att.is_present and att.absent_lessons == 0:
                    st = "PRESENT"
                elif att.justified:
                    st = "JUSTIFIED_ABSENCE"
                    justifications.append({
                        "date": iso_d,
                        "reason": att.justification or "Atestado médico",
                        "status": "APROVADA"
                    })
                elif att.present_lessons > 0 and att.absent_lessons > 0:
                    st = "PARTIAL_ABSENCE"
                else:
                    st = "ABSENT"
            else:
                st = "NO_CLASS" if is_weekend else "NO_RECORD"

            calendar_days.append({
                "day": d,
                "date": iso_d,
                "weekday": cur_date.strftime("%a"),
                "status": st,
                "is_weekend": is_weekend,
                "lessons_count": att_map[iso_d].lessons_count if iso_d in att_map else 0,
                "present_lessons": att_map[iso_d].present_lessons if iso_d in att_map else 0,
                "absent_lessons": att_map[iso_d].absent_lessons if iso_d in att_map else 0,
            })

        total_lessons = sum(a.lessons_count for a in attendances)
        present_lessons = sum(a.present_lessons for a in attendances)
        unjust_absences = sum(a.absent_lessons for a in attendances if not a.justified)
        just_absences = sum(a.absent_lessons for a in attendances if a.justified)
        att_rate = round(((present_lessons + just_absences) / total_lessons) * 100.0, 1) if total_lessons > 0 else None

        return {
            "student_id": student.id,
            "student_name": student.name,
            "subject": subject,
            "month": month,
            "year": year,
            "disabilities": load_student_disabilities_map(self.ctx.db, [student_id]).get(student_id, []),
            "summary": {
                "total_classes": total_lessons,
                "presences": present_lessons,
                "absences": unjust_absences,
                "justified_absences": just_absences,
                "attendance_rate": att_rate,
                "minimum_rate": 75.0
            },
            "calendar": calendar_days,
            "justifications": justifications
        }

    def get_announcements(self, student_id: Optional[int] = None, parent_id: Optional[int] = None) -> Any:
        # BE-19: Validar existência de student_id e parent_id quando informados
        if student_id is not None and not self.ctx.student_repo.find_by_id(student_id):
            return not_found_response("Estudante não encontrado.")
        if parent_id is not None and not self.ctx.parent_repo.find_by_id(parent_id):
            return not_found_response("Responsável não encontrado.")

        if student_id is not None:
            classroom_id = None
            conn = self.ctx.db.get_connection()
            try:
                row = conn.execute(
                    "SELECT classroom_id FROM classroom_enrollments WHERE student_id = ? AND status = 'ACTIVE' LIMIT 1",
                    (student_id,),
                ).fetchone()
                if row:
                    classroom_id = row["classroom_id"]
            finally:
                conn.close()
            return self.ctx.announcement_repo.list_all(classroom_id=classroom_id, student_id=student_id)

        if parent_id is not None:
            dep_ids = set(self.ctx.parent_repo.get_students(parent_id))
            dep_classrooms = set()
            if dep_ids:
                placeholders = ",".join("?" for _ in dep_ids)
                conn = self.ctx.db.get_connection()
                try:
                    crows = conn.execute(
                        f"SELECT DISTINCT classroom_id FROM classroom_enrollments WHERE student_id IN ({placeholders}) AND status = 'ACTIVE'",
                        list(dep_ids),
                    ).fetchall()
                    dep_classrooms = {r["classroom_id"] for r in crows}
                finally:
                    conn.close()
            all_anns = self.ctx.announcement_repo.list_all()
            return [
                a for a in all_anns
                if a["target_type"] == "ALL"
                or (a["target_type"] == "CLASSROOM" and a["classroom_id"] in dep_classrooms)
                or (a["target_type"] == "STUDENT" and a["student_id"] in dep_ids)
            ]

        return self.ctx.announcement_repo.list_all()

    def mark_announcement_as_read(self, announcement_id: int) -> Dict[str, Any]:
        success = self.ctx.announcement_repo.mark_as_read(announcement_id)
        if not success:
            return not_found_response("Aviso não encontrado.")
        return {
            "status": "success",
            "announcement_id": announcement_id,
            "is_read": True,
            "message": "Aviso marcado como lido com sucesso."
        }

    @staticmethod
    def _serialize_parent(parent: Parent, dependents: Optional[List[int]] = None) -> Dict[str, Any]:
        return {
            "id": parent.id,
            "parent_id": parent.id,
            "name": parent.name,
            "email": parent.email,
            "cpf": parent.cpf,
            "phone": parent.phone,
            "dependents": dependents if dependents is not None else [],
        }

    def list_parents(self) -> List[Dict[str, Any]]:
        parents = self.ctx.parent_repo.list_all()
        return [
            self._serialize_parent(p, self.ctx.parent_repo.get_students(p.id))
            for p in parents
        ]

    def get_parent(self, parent_id: int) -> Dict[str, Any]:
        parent = self.ctx.parent_repo.find_by_id(parent_id)
        if not parent:
            return not_found_response("Responsável não encontrado.")
        return self._serialize_parent(parent, self.ctx.parent_repo.get_students(parent_id))

    def create_parent(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "name": FieldRule("str", required=True, min_length=3),
                "email": FieldRule("str", required=True, custom_validator=check_email),
                "cpf": FieldRule("str", required=True, custom_validator=check_cpf),
                "phone": FieldRule("str", required=True, custom_validator=check_phone_br),
            },
        )
        if err:
            return err

        parent = Parent(
            name=cleaned["name"],
            email=cleaned["email"],
            cpf=cleaned["cpf"],
            phone=cleaned.get("phone"),
        )
        try:
            saved = self.ctx.parent_repo.save(parent)
        except sqlite3.IntegrityError as exc:
            msg = str(exc).lower()
            if "email" in msg:
                return conflict_error_response("Já existe um responsável com este e-mail.")
            if "cpf" in msg:
                return conflict_error_response("Já existe um responsável com este CPF.")
            return conflict_error_response("Conflito de unicidade ao cadastrar responsável.")

        return self._serialize_parent(saved, [])

    def update_parent(self, parent_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        existing = self.ctx.parent_repo.find_by_id(parent_id)
        if not existing:
            return not_found_response("Responsável não encontrado.")

        cleaned, err = validate_payload(
            data,
            {
                "name": FieldRule("str", required=True, min_length=3),
                "email": FieldRule("str", required=True, custom_validator=check_email),
                "cpf": FieldRule("str", required=True, custom_validator=check_cpf),
                "phone": FieldRule("str", required=True, custom_validator=check_phone_br),
            },
        )
        if err:
            return err

        updated = Parent(
            parent_id=parent_id,
            name=cleaned["name"],
            email=cleaned["email"],
            cpf=cleaned["cpf"],
            phone=cleaned.get("phone", existing.phone),
        )
        try:
            saved = self.ctx.parent_repo.save(updated)
        except sqlite3.IntegrityError as exc:
            msg = str(exc).lower()
            if "email" in msg:
                return conflict_error_response("Já existe outro responsável com este e-mail.")
            if "cpf" in msg:
                return conflict_error_response("Já existe outro responsável com este CPF.")
            return conflict_error_response("Conflito de unicidade ao atualizar responsável.")

        return self._serialize_parent(saved, self.ctx.parent_repo.get_students(parent_id))

    def delete_parent(self, parent_id: int) -> Optional[Dict[str, Any]]:
        deleted = self.ctx.parent_repo.delete(parent_id)
        if not deleted:
            return not_found_response("Responsável não encontrado.")
        return None

    def link_student(self, parent_id: int, student_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        if not self.ctx.parent_repo.find_by_id(parent_id):
            return not_found_response("Responsável não encontrado.")
        if not self.ctx.student_repo.find_by_id(student_id):
            return not_found_response("Estudante não encontrado.")

        valid_types = [
            "Pai", "Mãe", "Responsável", "Tutor", "Tutora",
            "Avô", "Avó", "Tio", "Tia", "Padrasto", "Madrasta",
        ]
        cleaned, err = validate_payload(
            data,
            {
                "relationship_type": FieldRule(
                    "str", required=False, choices=valid_types
                ),
            },
        )
        if err:
            return err

        rel_type = cleaned.get("relationship_type", "Responsável")
        linked = self.ctx.sec_service.vincular_responsavel(parent_id, student_id, rel_type)
        if not linked:
            return {
                "error": "Vínculo entre responsável e estudante já existe.",
                "mensagem": "Vínculo entre responsável e estudante já existe.",
                "code": 409,
            }
        return {
            "status": "success",
            "parent_id": parent_id,
            "student_id": student_id,
            "relationship_type": rel_type,
            "message": "Vínculo cadastrado com sucesso.",
        }

    def unlink_student(self, parent_id: int, student_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.parent_repo.find_by_id(parent_id):
            return not_found_response("Responsável não encontrado.")
        if not self.ctx.student_repo.find_by_id(student_id):
            return not_found_response("Estudante não encontrado.")
        removed = self.ctx.sec_service.desvincular_responsavel(parent_id, student_id)
        if not removed:
            return not_found_response("Vínculo entre responsável e estudante não encontrado.")
        return None


class ClassroomController:
    """Controlador CRUD de Turmas."""

    def __init__(self, ctx: AppContext):
        self.ctx = ctx

    @staticmethod
    def _serialize(classroom: Classroom) -> Dict[str, Any]:
        return {
            "id": classroom.id,
            "classroom_id": classroom.id,
            "year": classroom.year,
            "identifier": classroom.identifier,
            "shift": classroom.shift.value,
            "education_level": classroom.level.value,
            "teacher_id": classroom.teacher_id,
            "full_name": classroom.get_full_name(),
        }

    def list_classrooms(self) -> List[Dict[str, Any]]:
        return [self._serialize(c) for c in self.ctx.classroom_repo.list_all()]

    def get_classroom(self, classroom_id: int) -> Dict[str, Any]:
        classroom = self.ctx.classroom_repo.find_by_id(classroom_id)
        if not classroom:
            return not_found_response("Turma não encontrada.")
        return self._serialize(classroom)

    def create_classroom(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "year": FieldRule("str", required=True, min_length=2, custom_validator=check_classroom_year),
                "identifier": FieldRule("str", required=True, min_length=1, max_length=1, custom_validator=check_single_alpha),
                "shift": FieldRule("str", required=True, choices=[s.value for s in Shift], case_insensitive_choices=True),
                "education_level": FieldRule("str", required=True, choices=[e.value for e in EducationLevel], case_insensitive_choices=True),
                "teacher_id": FieldRule("int", required=False, nullable=True, min_value=1),
            },
        )
        if err:
            return err

        teacher_id = cleaned.get("teacher_id")
        if teacher_id is not None and not self.ctx.teacher_repo.find_by_id(teacher_id):
            return not_found_response("Professor informado não encontrado.")

        classroom = Classroom(
            year=cleaned["year"],
            identifier=cleaned["identifier"].upper(),
            shift=Shift(cleaned["shift"]),
            level=EducationLevel(cleaned["education_level"]),
            teacher_id=teacher_id,
        )
        try:
            saved = self.ctx.classroom_repo.save(classroom)
        except sqlite3.IntegrityError:
            return conflict_error_response(
                "Já existe uma turma cadastrada com este ano, identificador e turno."
            )
        return self._serialize(saved)

    def update_classroom(self, classroom_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        existing = self.ctx.classroom_repo.find_by_id(classroom_id)
        if not existing:
            return not_found_response("Turma não encontrada.")

        cleaned, err = validate_payload(
            data,
            {
                "year": FieldRule("str", required=True, min_length=2, custom_validator=check_classroom_year),
                "identifier": FieldRule("str", required=True, min_length=1, max_length=1, custom_validator=check_single_alpha),
                "shift": FieldRule("str", required=True, choices=[s.value for s in Shift], case_insensitive_choices=True),
                "education_level": FieldRule("str", required=True, choices=[e.value for e in EducationLevel], case_insensitive_choices=True),
                "teacher_id": FieldRule("int", required=False, nullable=True, min_value=1),
            },
        )
        if err:
            return err

        teacher_id = cleaned.get("teacher_id", existing.teacher_id)
        if teacher_id is not None and not self.ctx.teacher_repo.find_by_id(teacher_id):
            return not_found_response("Professor informado não encontrado.")

        updated = Classroom(
            classroom_id=classroom_id,
            year=cleaned["year"],
            identifier=cleaned["identifier"].upper(),
            shift=Shift(cleaned["shift"]),
            level=EducationLevel(cleaned["education_level"]),
            teacher_id=teacher_id,
        )
        try:
            saved = self.ctx.classroom_repo.save(updated)
        except sqlite3.IntegrityError:
            return conflict_error_response(
                "Já existe outra turma cadastrada com este ano, identificador e turno."
            )
        return self._serialize(saved)

    def delete_classroom(self, classroom_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.classroom_repo.find_by_id(classroom_id):
            return not_found_response("Turma não encontrada.")
        try:
            deleted = self.ctx.classroom_repo.delete(classroom_id)
        except sqlite3.IntegrityError:
            return {
                "error": "Não é possível excluir turma que possui estudantes matriculados.",
                "mensagem": "Não é possível excluir turma que possui estudantes matriculados.",
                "code": 409,
            }
        if not deleted:
            return not_found_response("Turma não encontrada.")
        return None


class TeacherController:
    """Controlador de Operações do Docente."""

    def __init__(self, ctx: AppContext):
        self.ctx = ctx

    def get_classes(self, teacher_id: Optional[int] = None) -> Any:
        # BE-17: Validar existência de teacher_id e filtrar apenas alunos com matrícula ACTIVE
        teacher = None
        if teacher_id is not None:
            teacher = self.ctx.teacher_repo.find_by_id(teacher_id)
            if not teacher:
                return not_found_response("Professor não encontrado.")
            if not teacher.active:
                return not_found_response("Professor inativo ou não vinculado à docência.")
            subjects = teacher.subjects
        else:
            active_teachers = self.ctx.teacher_repo.list_all(only_active=True)
            subjects = active_teachers[0].subjects if active_teachers else []

        classrooms = self.ctx.classroom_repo.list_all()
        result = []
        for c in classrooms:
            conn = self.ctx.db.get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT s.student_id, s.name, s.registration
                    FROM classroom_enrollments ce
                    JOIN students s ON ce.student_id = s.student_id
                    WHERE ce.classroom_id = ? AND ce.status = 'ACTIVE' AND s.active = 1
                    ORDER BY s.name
                """, (c.id,))
                rows = cursor.fetchall()
            finally:
                conn.close()
            dis_map = load_student_disabilities_map(self.ctx.db, [r["student_id"] for r in rows])
            students = [
                {
                    "student_id": r["student_id"],
                    "name": r["name"],
                    "registration": r["registration"],
                    "disabilities": dis_map.get(r["student_id"], []),
                }
                for r in rows
            ]

            result.append({
                "classroom_id": c.id,
                "name": classroom_label(c.year, c.identifier, c.shift),
                "year": c.year,
                "identifier": c.identifier,
                "shift": c.shift.value,
                "level": c.level.value,
                "subjects": subjects,
                "students": students
            })
        return result

    def get_classroom_grades(self, classroom_id: int, subject: str = "Matemática", year: int = 2026) -> Any:
        """Retorna todas as avaliações e notas da turma em uma única consulta (elimina N+1 no frontend)."""
        classroom = self.ctx.classroom_repo.find_by_id(classroom_id)
        if not classroom:
            return not_found_response("Turma não encontrada.")

        conn = self.ctx.db.get_connection()
        try:
            students_rows = conn.execute(
                """
                SELECT s.student_id, s.name, s.registration
                FROM classroom_enrollments ce
                JOIN students s ON s.student_id = ce.student_id
                WHERE ce.classroom_id = ? AND ce.status = 'ACTIVE' AND s.active = 1
                ORDER BY s.name COLLATE NOCASE ASC
                """,
                (classroom_id,),
            ).fetchall()
            assessments_rows = conn.execute(
                """
                SELECT assessment_id, title, subject, description, max_score, weight,
                       assessment_type, bimester, academic_year, assessment_date
                FROM assessments
                WHERE subject = ? AND academic_year = ?
                ORDER BY bimester, assessment_id ASC
                """,
                (subject, year),
            ).fetchall()
            student_ids = [int(r["student_id"]) for r in students_rows]
            assessment_ids = [int(r["assessment_id"]) for r in assessments_rows]

            grades_by_pair: Dict[Tuple[int, int], Dict[str, Any]] = {}
            if student_ids and assessment_ids:
                s_ph = ",".join("?" for _ in student_ids)
                a_ph = ",".join("?" for _ in assessment_ids)
                for gr in conn.execute(
                    f"""
                    SELECT grade_id, student_id, assessment_id, score
                    FROM grades
                    WHERE student_id IN ({s_ph}) AND assessment_id IN ({a_ph})
                    """,
                    [*student_ids, *assessment_ids],
                ).fetchall():
                    grades_by_pair[(int(gr["student_id"]), int(gr["assessment_id"]))] = {
                        "grade_id": gr["grade_id"],
                        "score": float(gr["score"]),
                    }
        finally:
            conn.close()

        dis_map = load_student_disabilities_map(self.ctx.db, student_ids)
        assessments_list = [
            {
                "assessment_id": a["assessment_id"],
                "title": a["title"],
                "subject": a["subject"],
                "description": a["description"] or "",
                "max_score": float(a["max_score"]),
                "weight": float(a["weight"]),
                "assessment_type": a["assessment_type"],
                "bimester": a["bimester"],
                "academic_year": a["academic_year"],
                "assessment_date": a["assessment_date"],
            }
            for a in assessments_rows
        ]
        students_list = []
        for sr in students_rows:
            sid = int(sr["student_id"])
            s_grades = {
                str(aid): grades_by_pair[(sid, aid)]["score"]
                for aid in assessment_ids
                if (sid, aid) in grades_by_pair
            }
            students_list.append(
                {
                    "student_id": sid,
                    "name": sr["name"],
                    "registration": sr["registration"],
                    "disabilities": dis_map.get(sid, []),
                    "grades": s_grades,
                }
            )
        return {
            "classroom_id": classroom_id,
            "subject": subject,
            "academic_year": year,
            "assessments": assessments_list,
            "students": students_list,
        }

    def bulk_save_grades(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "assessment_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "subject": FieldRule("str", required=False, nullable=True),
                "bimester": FieldRule("str", required=False, nullable=True),
                "academic_year": FieldRule("int", required=False, custom_validator=check_academic_year),
                "graded_by": FieldRule("str", required=False),
                "grades": FieldRule("list", required=True),
            },
        )
        if err:
            return err

        assessment_id = cleaned.get("assessment_id")
        subject = cleaned.get("subject")
        bimester_str = cleaned.get("bimester")
        year = int(cleaned.get("academic_year", 2026))
        graded_by = cleaned.get("graded_by", "Docente")
        grades_list = cleaned.get("grades", [])

        if not grades_list:
            return validation_error_response(
                "A lista de notas não pode estar vazia.",
                {"grades": "Informe pelo menos um registro de nota."},
            )

        if assessment_id is not None:
            if not self.ctx.assessment_repo.find_by_id(assessment_id):
                return not_found_response("Avaliação não encontrada.")

        # Se assessment_id não for informado, busca ou cria automaticamente pelo subject e bimester
        if not assessment_id and (subject or bimester_str):
            subj_val = subject or "Matemática"
            bimester_map = {
                "1": Bimester.PRIMEIRO, "PRIMEIRO": Bimester.PRIMEIRO, "1º BIMESTRE": Bimester.PRIMEIRO, "1º BIM": Bimester.PRIMEIRO,
                "2": Bimester.SEGUNDO, "SEGUNDO": Bimester.SEGUNDO, "2º BIMESTRE": Bimester.SEGUNDO, "2º BIM": Bimester.SEGUNDO,
                "3": Bimester.TERCEIRO, "TERCEIRO": Bimester.TERCEIRO, "3º BIMESTRE": Bimester.TERCEIRO, "3º BIM": Bimester.TERCEIRO,
                "4": Bimester.QUARTO, "QUARTO": Bimester.QUARTO, "4º BIMESTRE": Bimester.QUARTO, "4º BIM": Bimester.QUARTO,
            }
            bim_enum = bimester_map.get(str(bimester_str or "1").strip().upper(), Bimester.PRIMEIRO)

            conn = self.ctx.db.get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT assessment_id FROM assessments
                WHERE subject = ? AND bimester = ? AND academic_year = ?
                ORDER BY assessment_id ASC LIMIT 1
            """, (subj_val, bim_enum.value, year))
            row = cursor.fetchone()
            conn.close()

            if row:
                assessment_id = row['assessment_id']
            else:
                bim_names = {
                    Bimester.PRIMEIRO: "1º Bimestre",
                    Bimester.SEGUNDO: "2º Bimestre",
                    Bimester.TERCEIRO: "3º Bimestre",
                    Bimester.QUARTO: "4º Bimestre"
                }
                new_av = Assessment(
                    title=f"Prova Bimestral ({bim_names.get(bim_enum, 'Bimestral')}) - {subj_val}",
                    subject=subj_val,
                    description=f"Avaliação regular de {subj_val} do {bim_names.get(bim_enum, '')}",
                    assessment_type=AssessmentType.PROVA,
                    max_score=10.0,
                    weight=2.0,
                    bimester=bim_enum,
                    academic_year=year,
                    assessment_date=datetime.now().date()
                )
                saved_av = self.ctx.assessment_repo.save(new_av)
                assessment_id = saved_av.id

        if not assessment_id:
            return validation_error_response(
                "assessment_id ou (subject e bimester) são obrigatórios.",
                {"assessment_id": "Informe assessment_id ou (subject e bimester)."},
            )

        # BE-20: Validação atômica de todo o lote antes de persistir qualquer nota
        validated_items: List[Tuple[Any, float]] = []
        errors: List[str] = []
        field_errors: Dict[str, str] = {}

        for idx, item in enumerate(grades_list):
            item_cleaned, item_err = validate_payload(
                item,
                {
                    "student_id": FieldRule("int", required=True, min_value=1),
                    "score": FieldRule("number", required=True, min_value=0.0, max_value=10.0),
                },
            )
            if item_err:
                detail = "; ".join(item_err["errors"].values())
                errors.append(detail)
                field_errors[f"grades[{idx}]"] = detail
                continue

            student_id = item_cleaned["student_id"]
            student = self.ctx.student_repo.find_by_id(student_id)
            if not student:
                msg = f"Estudante {student_id} não encontrado."
                errors.append(msg)
                field_errors[f"grades[{idx}].student_id"] = msg
                continue

            validated_items.append((student, float(item_cleaned["score"])))

        if errors:
            return {
                "error": "Falha ao validar lote de notas. Nenhuma nota foi gravada.",
                "mensagem": "Falha ao validar lote de notas. Corrija os itens inválidos e tente novamente.",
                "errors": field_errors,
                "details": errors,
                "code": 400,
            }

        assessment = self.ctx.assessment_repo.find_by_id(assessment_id)
        saved_count = 0
        for student, score_val in validated_items:
            existing = self.ctx.grade_repo.find_by_student_and_assessment(student.id, assessment_id)
            new_grade = Grade(
                grade_id=existing.id if existing else None,
                student=student,
                assessment=assessment,
                score=score_val,
                graded_at=datetime.now(),
                graded_by=graded_by,
            )
            self.ctx.grade_repo.save(new_grade)
            saved_count += 1

        return {
            "status": "success",
            "message": (
                "1 nota registrada e publicada com sucesso!"
                if saved_count == 1
                else f"{saved_count} notas registradas e publicadas com sucesso!"
            ),
            "records_created": saved_count,
            "warnings": [],
        }

    def delete_grade(self, grade_id: int) -> Optional[Dict[str, Any]]:
        """Exclui uma nota lançada por ID."""
        if not self.ctx.grade_repo.delete(grade_id):
            return not_found_response("Nota não encontrada.")
        return None

    def bulk_save_attendance(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "date": FieldRule("str", required=True, custom_validator=check_iso_date),
                "subject": FieldRule("str", required=True),
                "classroom_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "records": FieldRule("list", required=True),
            },
        )
        if err:
            return err

        date_str = cleaned["date"]
        subject = cleaned["subject"]
        classroom_id = cleaned.get("classroom_id")
        records = cleaned["records"]

        # BE-18: Validar classroom_id antes de gravar
        if classroom_id is not None and not self.ctx.classroom_repo.find_by_id(classroom_id):
            return not_found_response("Turma informada não encontrada.")

        if not records:
            return validation_error_response(
                "A lista de registros de chamada não pode estar vazia.",
                {"records": "Informe pelo menos um registro de presença."},
            )

        att_date = datetime.fromisoformat(date_str).date()
        to_persist: List[Attendance] = []
        missing_errors: Dict[str, str] = {}
        enrollment_errors: Dict[str, str] = {}
        enrolled_ids = (
            self.ctx.classroom_repo.active_student_ids(classroom_id) if classroom_id is not None else None
        )

        for idx, r in enumerate(records):
            rec_cleaned, rec_err = validate_payload(
                r,
                {
                    "student_id": FieldRule("int", required=True, min_value=1),
                    "is_present": FieldRule("bool", required=True),
                    "justification": FieldRule("str", required=False, nullable=True, allow_empty=True),
                    "lessons_count": FieldRule("int", required=False, min_value=1, max_value=10),
                    "present_lessons": FieldRule("int", required=False, min_value=0, max_value=10),
                    "absent_lessons": FieldRule("int", required=False, min_value=0, max_value=10),
                },
            )
            if rec_err:
                return validation_error_response(
                    f"Registro de frequência inválido na posição {idx}.",
                    {f"records[{idx}].{k}": v for k, v in rec_err["errors"].items()},
                )

            student_id = rec_cleaned["student_id"]
            student = self.ctx.student_repo.find_by_id(student_id)
            if not student:
                missing_errors[f"records[{idx}].student_id"] = f"Estudante {student_id} não encontrado."
                continue
            # BE-11: só grava frequência de quem tem matrícula ativa na turma informada
            if enrolled_ids is not None and student_id not in enrolled_ids:
                enrollment_errors[f"records[{idx}].student_id"] = (
                    f"{student.name} não tem matrícula ativa nesta turma."
                )
                continue

            is_present = rec_cleaned["is_present"]
            justification = rec_cleaned.get("justification")
            if justification is not None and not justification.strip():
                justification = None

            lessons_count = rec_cleaned.get("lessons_count", 1)
            present_lessons = rec_cleaned.get("present_lessons")
            absent_lessons = rec_cleaned.get("absent_lessons")
            has_any_absence = (absent_lessons > 0) if absent_lessons is not None else (not is_present)
            is_justified = bool(justification) and has_any_absence

            to_persist.append(
                Attendance(
                    student=student,
                    subject=subject,
                    attendance_date=att_date,
                    is_present=is_present if absent_lessons is None else (absent_lessons == 0),
                    justified=is_justified,
                    justification=justification if has_any_absence else None,
                    lessons_count=lessons_count,
                    present_lessons=present_lessons,
                    absent_lessons=absent_lessons,
                )
            )

        if missing_errors:
            return {
                "error": "Existem estudantes inexistentes no lote de chamada.",
                "mensagem": "Existem estudantes inexistentes no lote de chamada. Nenhum registro foi salvo.",
                "errors": missing_errors,
                "code": 404,
            }

        if enrollment_errors:
            return validation_error_response(
                "Há estudantes sem matrícula ativa nesta turma. Nenhum registro da chamada foi salvo.",
                enrollment_errors,
            )

        for att in to_persist:
            self.ctx.attendance_repo.save(att)

        # BE-16: data no padrão brasileiro e concordância de número
        total = len(to_persist)
        return {
            "status": "success",
            "message": f"Chamada de {att_date.strftime('%d/%m/%Y')} registrada ({total} {'aluno' if total == 1 else 'alunos'}).",
            "records_count": total,
        }

    def get_attendance_by_date(self, classroom_id: int, subject: str, date_str: str) -> Any:
        """Retorna a chamada persistida em SQLite para uma turma/disciplina/data."""
        if not self.ctx.classroom_repo.find_by_id(classroom_id):
            return not_found_response("Turma não encontrada.")
        date_err = check_iso_date(date_str)
        if date_err:
            return validation_error_response("Data inválida.", {"date": date_err})
        records = self.ctx.attendance_repo.list_by_classroom_and_date(classroom_id, subject, date_str)
        return {
            "classroom_id": classroom_id,
            "subject": subject,
            "date": date_str,
            "records": records,
        }

    def get_monthly_attendance(self, classroom_id: int, subject: str, month: int, year: int) -> Any:
        """FE-15: chamada do mês inteiro numa requisição (a grade do docente usa a mesma fonte da família)."""
        if not self.ctx.classroom_repo.find_by_id(classroom_id):
            return not_found_response("Turma não encontrada.")
        if not (1 <= month <= 12):
            return validation_error_response("Mês inválido.", {"month": "Informe um mês entre 1 e 12."})
        _, num_days = calendar.monthrange(year, month)
        records = self.ctx.attendance_repo.list_by_classroom_and_period(
            classroom_id, subject, date(year, month, 1).isoformat(), date(year, month, num_days).isoformat()
        )
        return {"classroom_id": classroom_id, "subject": subject, "month": month, "year": year, "records": records}

    def get_consolidated_attendance(self, classroom_id: int, subject: str, month: int, year: int) -> Any:
        """Retorna consolidado mensal real do SQLite (sem dupla contagem de FJ em P)."""
        if not self.ctx.classroom_repo.find_by_id(classroom_id):
            return not_found_response("Turma não encontrada.")
        if not (1 <= month <= 12):
            return validation_error_response("Mês inválido.", {"month": "Informe um mês entre 1 e 12."})
        _, num_days = calendar.monthrange(year, month)
        start_iso = date(year, month, 1).isoformat()
        end_iso = date(year, month, num_days).isoformat()
        rows = self.ctx.attendance_repo.get_consolidated_by_classroom(classroom_id, subject, start_iso, end_iso)
        return {
            "classroom_id": classroom_id,
            "subject": subject,
            "month": month,
            "year": year,
            "students": rows,
        }

    def get_schedule(self, classroom_id: int, subject: str) -> Any:
        if not self.ctx.classroom_repo.find_by_id(classroom_id):
            return not_found_response("Turma não encontrada.")
        return self.ctx.schedule_repo.get_schedule(classroom_id, subject)

    def save_schedule(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "classroom_id": FieldRule("int", required=True, min_value=1),
                "subject": FieldRule("str", required=True, min_length=2),
                "valid_from": FieldRule("str", required=False, nullable=True, custom_validator=check_iso_date),
                "valid_until": FieldRule("str", required=False, nullable=True, custom_validator=check_iso_date),
                "weekdays": FieldRule("list", required=True),
            },
        )
        if err:
            return err
        if not self.ctx.classroom_repo.find_by_id(cleaned["classroom_id"]):
            return not_found_response("Turma não encontrada.")
        validated_days = []
        for idx, item in enumerate(cleaned["weekdays"]):
            d_clean, d_err = validate_payload(
                item,
                {
                    "weekday": FieldRule("int", required=True, min_value=0, max_value=6),
                    "lessons_count": FieldRule("int", required=True, min_value=0, max_value=10),
                },
            )
            if d_err:
                return validation_error_response(
                    f"Dia da semana inválido na posição {idx}.",
                    {f"weekdays[{idx}].{k}": v for k, v in d_err["errors"].items()},
                )
            validated_days.append(d_clean)
        return self.ctx.schedule_repo.save_schedule(
            cleaned["classroom_id"],
            cleaned["subject"],
            validated_days,
            cleaned.get("valid_from"),
            cleaned.get("valid_until"),
        )

    def create_schedule_exception(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "classroom_id": FieldRule("int", required=True, min_value=1),
                "subject": FieldRule("str", required=True, min_length=2),
                "exception_date": FieldRule("str", required=True, custom_validator=check_iso_date),
                "lessons_count": FieldRule("int", required=True, min_value=0, max_value=10),
                "reason": FieldRule("str", required=False, nullable=True, allow_empty=True),
            },
        )
        if err:
            return err
        if not self.ctx.classroom_repo.find_by_id(cleaned["classroom_id"]):
            return not_found_response("Turma não encontrada.")
        return self.ctx.schedule_repo.upsert_exception(
            cleaned["classroom_id"],
            cleaned["subject"],
            cleaned["exception_date"],
            cleaned["lessons_count"],
            cleaned.get("reason"),
        )

    def delete_schedule_exception(self, exception_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.schedule_repo.delete_exception(exception_id):
            return not_found_response("Exceção de grade horária não encontrada.")
        return None

    def delete_attendance(self, attendance_id: int) -> Optional[Dict[str, Any]]:
        """Exclui um registro de frequência por ID."""
        if not self.ctx.attendance_repo.delete(attendance_id):
            return not_found_response("Registro de frequência não encontrado.")
        return None

    def add_assessment(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Cria uma nova avaliação sequencial (Avaliação N) para a disciplina/bimestre."""
        cleaned, err = validate_payload(
            data,
            {
                "subject": FieldRule("str", required=True),
                "bimester": FieldRule("str", required=True),
                "academic_year": FieldRule("int", required=False, custom_validator=check_academic_year),
                "student_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "score": FieldRule("number", required=False, nullable=True, min_value=0.0, max_value=10.0),
                "weight": FieldRule("number", required=False, min_value=0.1, max_value=10.0),
                "max_score": FieldRule("number", required=False, min_value=0.1, max_value=10.0),
                "graded_by": FieldRule("str", required=False),
                "assessment_type": FieldRule(
                    "str",
                    required=False,
                    choices=["PROVA", "TRABALHO", "SEMINARIO", "PARTICIPACAO", "ATIVIDADE_PRATICA", "PROJETO"],
                    case_insensitive_choices=True,
                ),
                "title": FieldRule("str", required=False, min_length=3),
                "description": FieldRule("str", required=False, nullable=True, allow_empty=True),
            },
        )
        if err:
            return err

        subject = cleaned["subject"]
        bimester_str = cleaned["bimester"]
        year = int(cleaned.get("academic_year", 2026))
        student_id = cleaned.get("student_id")
        score = cleaned.get("score")
        weight = float(cleaned.get("weight", 1.0))
        max_score = float(cleaned.get("max_score", 10.0))
        graded_by = cleaned.get("graded_by", "Docente")
        type_str = cleaned.get("assessment_type", "TRABALHO").upper()
        custom_title = cleaned.get("title")

        bimester_map = {
            "1": Bimester.PRIMEIRO, "PRIMEIRO": Bimester.PRIMEIRO, "1º BIMESTRE": Bimester.PRIMEIRO, "1º BIM": Bimester.PRIMEIRO,
            "2": Bimester.SEGUNDO, "SEGUNDO": Bimester.SEGUNDO, "2º BIMESTRE": Bimester.SEGUNDO, "2º BIM": Bimester.SEGUNDO,
            "3": Bimester.TERCEIRO, "TERCEIRO": Bimester.TERCEIRO, "3º BIMESTRE": Bimester.TERCEIRO, "3º BIM": Bimester.TERCEIRO,
            "4": Bimester.QUARTO, "QUARTO": Bimester.QUARTO, "4º BIMESTRE": Bimester.QUARTO, "4º BIM": Bimester.QUARTO,
        }
        bim_enum = bimester_map.get(str(bimester_str).strip().upper())
        if bim_enum is None:
            return validation_error_response(
                "Bimestre inválido.",
                {"bimester": "Informe PRIMEIRO, SEGUNDO, TERCEIRO ou QUARTO."},
            )

        ass_type = AssessmentType(type_str)

        if student_id is not None and not self.ctx.student_repo.find_by_id(student_id):
            return not_found_response("Estudante não encontrado.")

        # Contar avaliações existentes para esse bimestre, disciplina e ano
        conn = self.ctx.db.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) as total FROM assessments
            WHERE subject = ? AND bimester = ? AND academic_year = ?
        """, (subject, bim_enum.value, year))
        count_row = cursor.fetchone()
        next_seq = (count_row['total'] if count_row else 0) + 1
        conn.close()

        seq_title = f"Avaliação {next_seq}"
        final_title = custom_title if custom_title else seq_title

        new_av = Assessment(
            title=final_title,
            subject=subject,
            description=cleaned.get("description") or f"{final_title} de {subject}",
            assessment_type=ass_type,
            max_score=max_score,
            weight=weight,
            bimester=bim_enum,
            academic_year=year,
            assessment_date=datetime.now().date()
        )
        saved_av = self.ctx.assessment_repo.save(new_av)

        # Se nota inicial foi informada
        if student_id is not None and score is not None:
            student = self.ctx.student_repo.find_by_id(student_id)
            if student:
                new_grade = Grade(
                    student=student,
                    assessment=saved_av,
                    score=float(score),
                    graded_at=datetime.now(),
                    graded_by=graded_by
                )
                self.ctx.grade_repo.save(new_grade)

        bim_human_labels = {
            Bimester.PRIMEIRO: "1º Bimestre",
            Bimester.SEGUNDO: "2º Bimestre",
            Bimester.TERCEIRO: "3º Bimestre",
            Bimester.QUARTO: "4º Bimestre",
        }
        return {
            "status": "success",
            "assessment_id": saved_av.id,
            "title": final_title,
            "seq_title": seq_title,
            "subject": saved_av.subject,
            "bimester": bim_enum.value,
            "weight": weight,
            "max_score": max_score,
            "type": ass_type.value,
            "message": f"{final_title} criada com sucesso para o {bim_human_labels.get(bim_enum, bim_enum.value)}!"
        }

    def get_assessment(self, assessment_id: int) -> Dict[str, Any]:
        """Consulta uma avaliação específica pelo ID."""
        av = self.ctx.assessment_repo.find_by_id(assessment_id)
        if not av:
            return not_found_response("Avaliação não encontrada.")
        return {
            "id": av.id,
            "assessment_id": av.id,
            "title": av.title,
            "subject": av.subject,
            "description": av.description,
            "type": av.assessment_type.value,
            "max_score": av.max_score,
            "weight": av.weight,
            "bimester": av.bimester.value,
            "academic_year": av.academic_year,
            "assessment_date": av.assessment_date.isoformat() if av.assessment_date else None,
        }

    def get_assessments_by_scope(self, subject: str = "Matemática", bimester: Optional[str] = None, year: int = 2026) -> List[Dict[str, Any]]:
        """Retorna lista de avaliações por disciplina e bimestre com numeração sequencial."""
        conn = self.ctx.db.get_connection()
        cursor = conn.cursor()

        query = """
            SELECT assessment_id, title, subject, description, assessment_type, max_score, weight, bimester, academic_year, assessment_date
            FROM assessments
            WHERE subject = ? AND academic_year = ?
        """
        params = [subject, year]
        if bimester and bimester.upper() != "CONSOLIDADO" and bimester.upper() != "TODAS":
            bimester_map = {
                "1": "PRIMEIRO", "1º BM": "PRIMEIRO", "1º BIMESTRE": "PRIMEIRO", "PRIMEIRO": "PRIMEIRO",
                "2": "SEGUNDO", "2º BM": "SEGUNDO", "2º BIMESTRE": "SEGUNDO", "SEGUNDO": "SEGUNDO",
                "3": "TERCEIRO", "3º BM": "TERCEIRO", "3º BIMESTRE": "TERCEIRO", "TERCEIRO": "TERCEIRO",
                "4": "QUARTO", "4º BM": "QUARTO", "4º BIMESTRE": "QUARTO", "QUARTO": "QUARTO",
            }
            bim_val = bimester_map.get(str(bimester).strip().upper(), bimester)
            query += " AND bimester = ?"
            params.append(bim_val)

        query += " ORDER BY assessment_id ASC"
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()

        bimester_counts: Dict[str, int] = {}
        result = []
        for r in rows:
            bim = r['bimester']
            bimester_counts[bim] = bimester_counts.get(bim, 0) + 1
            seq_num = bimester_counts[bim]
            result.append({
                "assessment_id": r['assessment_id'],
                "seq_title": f"Avaliação {seq_num}",
                "title": f"Avaliação {seq_num}",
                "original_title": r['title'],
                "subject": r['subject'],
                "description": r['description'] or "",
                "type": r['assessment_type'],
                "max_score": r['max_score'],
                "weight": r['weight'],
                "bimester": bim,
                "academic_year": r['academic_year'],
                "assessment_date": r['assessment_date']
            })
        return result

    def update_assessment(self, assessment_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        """Atualiza os dados de uma avaliação existente (título, tipo, peso, descrição)."""
        av = self.ctx.assessment_repo.find_by_id(assessment_id)
        if not av:
            return not_found_response("Avaliação não encontrada.")

        cleaned, err = validate_payload(
            data,
            {
                "title": FieldRule("str", required=False, min_length=3),
                "description": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "weight": FieldRule("number", required=False, min_value=0.1, max_value=10.0),
                "max_score": FieldRule("number", required=False, min_value=0.1, max_value=10.0),
                "assessment_type": FieldRule(
                    "str",
                    required=False,
                    choices=["PROVA", "TRABALHO", "ATIVIDADE_PRATICA", "SEMINARIO", "PARTICIPACAO", "PROJETO"],
                    case_insensitive_choices=True,
                ),
            },
            require_any=True,
        )
        if err:
            return err

        if "title" in cleaned:
            av.title = cleaned["title"]
        if "description" in cleaned:
            av.description = cleaned["description"] or ""
        if "weight" in cleaned:
            av.weight = float(cleaned["weight"])
        if "max_score" in cleaned:
            av.max_score = float(cleaned["max_score"])
        if "assessment_type" in cleaned:
            av.assessment_type = AssessmentType(cleaned["assessment_type"])

        updated_av = self.ctx.assessment_repo.save(av)
        return {
            "status": "success",
            "assessment_id": updated_av.id,
            "title": updated_av.title,
            "description": updated_av.description,
            "weight": updated_av.weight,
            "max_score": updated_av.max_score,
            "type": updated_av.assessment_type.value,
            "message": f"Avaliação '{updated_av.title}' atualizada com sucesso!"
        }

    def delete_assessment(self, assessment_id: int) -> Optional[Dict[str, Any]]:
        """Exclui uma avaliação por ID."""
        if not self.ctx.assessment_repo.find_by_id(assessment_id):
            return not_found_response("Avaliação não encontrada.")
        try:
            deleted = self.ctx.assessment_repo.delete(assessment_id)
        except sqlite3.IntegrityError:
            return {
                "error": "Não é possível excluir avaliação que já possui notas lançadas.",
                "mensagem": "Não é possível excluir avaliação que já possui notas lançadas.",
                "code": 409,
            }
        if not deleted:
            return not_found_response("Avaliação não encontrada.")
        return None

    def _format_announcement_sender(
        self,
        sender_role: str,
        sender_name: str,
        subject: Optional[str],
        classroom_id: Optional[int],
        target_type: str,
    ) -> str:
        if sender_role == "COORDENACAO":
            return "Coordenação Pedagógica"
        if sender_role == "DIRECAO":
            return "Direção Geral"
        if sender_role == "SECRETARIA":
            return "Secretaria Escolar"
        turma_label = ""
        if classroom_id:
            cl = self.ctx.classroom_repo.find_by_id(classroom_id)
            if cl:
                turma_label = f" ({cl.year} {cl.identifier})"
        elif target_type == "ALL":
            turma_label = " (Geral)"
        return f"{sender_name} — {subject or 'Geral'}{turma_label}"

    def get_announcements(self, classroom_id: Optional[int] = None, teacher_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Retorna todos os avisos criados ou filtrados por turma."""
        return self.ctx.announcement_repo.list_all(classroom_id=classroom_id)

    def get_announcement(self, announcement_id: int) -> Dict[str, Any]:
        """Consulta um aviso específico pelo ID."""
        ann = self.ctx.announcement_repo.find_by_id(announcement_id)
        if not ann:
            return not_found_response("Aviso não encontrado.")
        return ann

    def create_announcement(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Cria um novo aviso com formatação estruturada de emissor, cargo e tags."""
        cleaned, err = validate_payload(
            data,
            {
                "title": FieldRule("str", required=True, min_length=3),
                "content": FieldRule("str", required=True, min_length=1),
                "category": FieldRule("str", required=False, choices=["GENERAL", "IMPORTANT", "URGENT", "EVENT"], case_insensitive_choices=True),
                "sender_role": FieldRule("str", required=False, choices=["COORDENACAO", "DIRECAO", "SECRETARIA", "PROFESSOR"], case_insensitive_choices=True),
                "sender_name": FieldRule("str", required=False),
                "target_type": FieldRule("str", required=False, choices=["ALL", "CLASSROOM", "STUDENT"], case_insensitive_choices=True),
                "classroom_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "student_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "subject": FieldRule("str", required=False, nullable=True),
                "tags": FieldRule("list", required=False),
                "date_published": FieldRule("str", required=False, custom_validator=check_iso_date),
            },
        )
        if err:
            return err

        classroom_id = cleaned.get("classroom_id")
        student_id = cleaned.get("student_id")
        target_type = cleaned.get("target_type", "CLASSROOM")
        # BE-19: Exigir destinatário consistente com target_type
        if target_type == "CLASSROOM" and classroom_id is None:
            return validation_error_response(
                "Informe 'classroom_id' para avisos direcionados à turma.",
                {"classroom_id": "Obrigatório quando target_type = 'CLASSROOM'."},
            )
        if target_type == "STUDENT" and student_id is None:
            return validation_error_response(
                "Informe 'student_id' para avisos individuais ao estudante.",
                {"student_id": "Obrigatório quando target_type = 'STUDENT'."},
            )
        if classroom_id is not None and not self.ctx.classroom_repo.find_by_id(classroom_id):
            return not_found_response("Turma informada não encontrada.")
        if student_id is not None and not self.ctx.student_repo.find_by_id(student_id):
            return not_found_response("Estudante informado não encontrado.")

        category = cleaned.get("category", "GENERAL")
        sender_role = cleaned.get("sender_role", "PROFESSOR")
        sender_name = cleaned.get("sender_name", "Prof. Carlos Mendes")
        subject = cleaned.get("subject", "Matemática")
        sender = self._format_announcement_sender(
            sender_role, sender_name, subject, classroom_id, target_type
        )

        announcement_payload = {
            "title": cleaned["title"],
            "content": cleaned["content"],
            "category": category,
            "sender_role": sender_role,
            "sender_name": sender_name,
            "sender": sender,
            "target_type": target_type,
            "classroom_id": classroom_id,
            "student_id": student_id,
            "subject": subject,
            "tags": cleaned.get("tags", []),
            "date_published": cleaned.get("date_published", datetime.now().strftime("%Y-%m-%d")),
            "is_read": False,
            "read_at": None
        }

        created = self.ctx.announcement_repo.save(announcement_payload)
        return {
            "status": "success",
            "message": "Aviso criado e publicado com sucesso no mural!",
            "announcement": created
        }

    def update_announcement(self, announcement_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        """Atualiza um aviso existente."""
        existing = self.ctx.announcement_repo.find_by_id(announcement_id)
        if not existing:
            return not_found_response("Aviso não encontrado.")

        cleaned, err = validate_payload(
            data,
            {
                "title": FieldRule("str", required=False, min_length=3),
                "content": FieldRule("str", required=False, min_length=1),
                "category": FieldRule("str", required=False, choices=["GENERAL", "IMPORTANT", "URGENT", "EVENT"], case_insensitive_choices=True),
                "sender_role": FieldRule("str", required=False, choices=["COORDENACAO", "DIRECAO", "SECRETARIA", "PROFESSOR"], case_insensitive_choices=True),
                "sender_name": FieldRule("str", required=False),
                "target_type": FieldRule("str", required=False, choices=["ALL", "CLASSROOM", "STUDENT"], case_insensitive_choices=True),
                "classroom_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "student_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "subject": FieldRule("str", required=False, nullable=True),
                "tags": FieldRule("list", required=False),
                "date_published": FieldRule("str", required=False, custom_validator=check_iso_date),
            },
            require_any=True,
        )
        if err:
            return err

        classroom_id = cleaned.get("classroom_id", existing["classroom_id"])
        student_id = cleaned.get("student_id", existing["student_id"])
        if classroom_id is not None and not self.ctx.classroom_repo.find_by_id(classroom_id):
            return not_found_response("Turma informada não encontrada.")
        if student_id is not None and not self.ctx.student_repo.find_by_id(student_id):
            return not_found_response("Estudante informado não encontrado.")

        sender_role = cleaned.get("sender_role", existing["sender_role"])
        sender_name = cleaned.get("sender_name", existing["sender_name"])
        target_type = cleaned.get("target_type", existing["target_type"])
        subject = cleaned.get("subject", existing["subject"])
        sender = self._format_announcement_sender(
            sender_role, sender_name, subject, classroom_id, target_type
        )

        update_payload = {
            "id": announcement_id,
            "title": cleaned.get("title", existing["title"]),
            "content": cleaned.get("content", existing["content"]),
            "category": cleaned.get("category", existing["category"]),
            "sender_role": sender_role,
            "sender_name": sender_name,
            "sender": sender,
            "target_type": target_type,
            "classroom_id": classroom_id,
            "student_id": student_id,
            "subject": subject,
            "tags": cleaned.get("tags", existing["tags"]),
            "date_published": cleaned.get("date_published", existing["date_published"]),
            "is_read": existing["is_read"],
            "read_at": existing["read_at"]
        }

        updated = self.ctx.announcement_repo.save(update_payload)
        return {
            "status": "success",
            "message": "Aviso atualizado com sucesso!",
            "announcement": updated
        }

    def delete_announcement(self, announcement_id: int) -> Optional[Dict[str, Any]]:
        """Exclui um aviso por ID."""
        if not self.ctx.announcement_repo.delete(announcement_id):
            return not_found_response("Aviso não encontrado.")
        return None


# =============================================================================
# HELPERS COMPARTILHADOS DE LAUDO MÉDICO E CONTROLADORES DE SECRETARIA / RH
# =============================================================================

def _delete_owner_with_report_cleanup(
    ctx: AppContext,
    owner_kind: RegistrationKind,
    owner_id: int,
    delete_fn: Callable[[int], bool],
    conflict_message: str,
) -> Optional[Dict[str, Any]]:
    """Exclui estudante/funcionário junto com arquivos físicos de laudos em disco."""
    report_rows = ctx.medical_doc_repo.list_by_owner(owner_kind, owner_id)
    stored_paths: List[str] = []
    for item in report_rows:
        full = ctx.medical_doc_repo.find_by_id(item["report_id"])
        if full:
            stored_paths.append(full["storage_path"])

    try:
        deleted = delete_fn(owner_id)
    except sqlite3.IntegrityError:
        return conflict_error_response(conflict_message)
    if not deleted:
        not_found_msg = "Estudante não encontrado." if owner_kind == RegistrationKind.ALUNO else "Funcionário não encontrado."
        return not_found_response(not_found_msg)

    for spath in stored_paths:
        ctx.medical_storage.delete_report(spath)
    return None


def _upload_medical_report_for_owner(
    ctx: AppContext,
    owner_kind: RegistrationKind,
    owner_id: int,
    data: Dict[str, Any],
) -> Dict[str, Any]:
    """Valida, grava em disco e registra metadados do laudo médico."""
    cleaned, err = validate_medical_report_payload(data)
    if err:
        return err

    try:
        clean_name, mime, rel_path, size, sha256 = ctx.medical_storage.save_report(
            owner_kind=owner_kind.value,
            owner_id=owner_id,
            file_name=cleaned["file_name"],
            mime_type=cleaned["mime_type"],
            content_base64=cleaned["content_base64"],
        )
    except ValueError as exc:
        return validation_error_response("Arquivo de laudo médico inválido.", {"_file": str(exc)})

    meta = MedicalReportMetadata(
        owner_kind=owner_kind,
        owner_id=owner_id,
        file_name=clean_name,
        mime_type=mime,
        file_size=size,
        storage_path=rel_path,
        sha256=sha256,
    )
    saved = ctx.medical_doc_repo.save(meta)
    # BE-27: Omitir storage_path interno e expor download_url pública
    public = {k: v for k, v in saved.items() if k != "storage_path"}
    rid = public["report_id"]
    if owner_kind == RegistrationKind.ALUNO:
        public["download_url"] = f"/api/secretaria/students/{owner_id}/medical-report/{rid}/download"
    else:
        public["download_url"] = f"/api/rh/employees/{owner_id}/medical-report/{rid}/download"
    return public


def _download_medical_report_for_owner(
    ctx: AppContext,
    owner_kind: RegistrationKind,
    owner_id: int,
    report_id: Optional[int] = None,
) -> Tuple[Optional[bytes], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """Retorna (bytes, metadata, erro_dict) para download binário de laudo."""
    if report_id is None:
        reports = ctx.medical_doc_repo.list_by_owner(owner_kind, owner_id)
        if not reports:
            return None, None, not_found_response("Nenhum laudo médico encontrado para este registro.")
        report_id = reports[0]["report_id"]

    meta = ctx.medical_doc_repo.find_by_id(report_id)
    if not meta or meta["owner_kind"] != owner_kind.value or int(meta["owner_id"]) != int(owner_id):
        return None, None, not_found_response("Laudo médico não encontrado.")

    try:
        content = ctx.medical_storage.read_report(meta["storage_path"])
    except FileNotFoundError:
        return None, None, not_found_response("Arquivo físico do laudo não encontrado.")
    return content, meta, None


def _delete_medical_report_for_owner(
    ctx: AppContext,
    owner_kind: RegistrationKind,
    owner_id: int,
    report_id: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """BE-27: Exclui laudo médico exigindo report_id explícito."""
    if report_id is None:
        return validation_error_response(
            "Informe explicitamente o identificador 'report_id' do laudo a excluir.",
            {"report_id": "O parâmetro report_id é obrigatório para exclusão de laudos médicos."},
        )

    meta = ctx.medical_doc_repo.find_by_id(report_id)
    if not meta or meta["owner_kind"] != owner_kind.value or int(meta["owner_id"]) != int(owner_id):
        return not_found_response("Laudo médico não encontrado.")

    ctx.medical_doc_repo.delete(report_id)
    ctx.medical_storage.delete_report(meta["storage_path"])
    return None


def _paginate_list(items: List[Dict[str, Any]], filters: Optional[Dict[str, Any]]) -> Any:
    """BE-28: Aplica paginação opcional quando page ou limit forem informados."""
    if not filters or (filters.get("page") is None and filters.get("limit") is None):
        return items
    page = max(1, int(filters.get("page") or 1))
    limit = max(1, min(100, int(filters.get("limit") or 20)))
    total = len(items)
    total_pages = max(1, (total + limit - 1) // limit)
    start = (page - 1) * limit
    end = start + limit
    return {
        "items": items[start:end],
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": total_pages,
        },
    }


class SecretaryController:
    """Controlador REST do módulo Secretaria (alunos, inclusão, laudos e responsáveis)."""

    def __init__(self, ctx: AppContext):
        self.ctx = ctx

    def get_catalog(self) -> Dict[str, Any]:
        """Retorna catálogos oficiais para formulários da Secretaria."""
        catalog = get_shared_inclusive_catalog()
        classrooms = self.ctx.classroom_repo.list_all()
        catalog["learning_needs"] = ["DISLEXIA", "TDAH", "DISCALCULIA", "DISGRAFIA", "TPA", "OUTRAS"]
        catalog["guardian_roles"] = [r.value for r in GuardianRole]
        catalog["emergency_contact_relationships"] = [r.value for r in EmergencyContactRelationship]
        catalog["states"] = sorted(UF_BRASILEIRAS)
        catalog["classrooms"] = [
            {
                "id": c.id,
                "classroom_id": c.id,
                "name": classroom_label(c.year, c.identifier, c.shift),
                "year": c.year,
                "identifier": c.identifier,
                "shift": c.shift.value,
                "education_level": c.level.value,
            }
            for c in classrooms
        ]
        return label_catalog(catalog)

    @staticmethod
    def _merge_legal_guardian(guardians: List[GuardianEntry]) -> List[GuardianEntry]:
        """BE-22: responsável legal com o mesmo CPF da mãe ou do pai vira marcação nesse registro."""
        legal = next((g for g in guardians if g.role == GuardianRole.RESPONSAVEL_LEGAL), None)
        if not legal or not legal.cpf:
            return guardians
        same = next(
            (g for g in guardians if g.role in (GuardianRole.MAE, GuardianRole.PAI) and g.cpf == legal.cpf),
            None,
        )
        if not same:
            return guardians
        same.is_legal_guardian = True
        same.parent_id = same.parent_id or legal.parent_id
        return [g for g in guardians if g is not legal]

    def _validate_guardians(self, raw_guardians: Any) -> Tuple[List[GuardianEntry], Dict[str, str]]:
        errors: Dict[str, str] = {}
        guardians: List[GuardianEntry] = []
        if not isinstance(raw_guardians, list) or len(raw_guardians) == 0:
            return [], {"guardians": "Informe ao menos os dados de filiação/responsáveis (mãe/pai/legal/financeiro)."}

        seen_roles = set()
        for idx, item in enumerate(raw_guardians):
            cleaned, err = validate_payload(
                item,
                {
                    "role": FieldRule(
                        "str",
                        required=True,
                        choices=[r.value for r in GuardianRole],
                        case_insensitive_choices=True,
                    ),
                    "name": FieldRule("str", required=True, min_length=3),
                    "cpf": FieldRule("str", required=False, nullable=True, allow_empty=True),
                    "phone": FieldRule("str", required=True, custom_validator=check_phone_br),
                    "email": FieldRule("str", required=True, custom_validator=check_email),
                    "has_disability": FieldRule("bool", required=False),
                    "disability_details": FieldRule("str", required=False, nullable=True, allow_empty=True),
                    "parent_id": FieldRule("int", required=False, nullable=True, min_value=1),
                    "is_legal_guardian": FieldRule("bool", required=False),
                },
            )
            if err:
                for k, v in err["errors"].items():
                    errors[f"guardians[{idx}].{k}"] = v
                continue

            role_val = cleaned["role"]
            if role_val in seen_roles:
                errors[f"guardians[{idx}].role"] = f"Vínculo '{role_val}' duplicado."
                continue
            seen_roles.add(role_val)

            try:
                guardians.append(
                    GuardianEntry(
                        role=GuardianRole(role_val),
                        name=cleaned["name"],
                        cpf=cleaned.get("cpf") or None,
                        phone=cleaned["phone"],
                        email=cleaned["email"],
                        has_disability=cleaned.get("has_disability", False),
                        disability_details=cleaned.get("disability_details"),
                        parent_id=cleaned.get("parent_id"),
                        is_legal_guardian=cleaned.get("is_legal_guardian", False),
                    )
                )
            except ValueError as exc:
                errors[f"guardians[{idx}]"] = str(exc)

        guardians = self._merge_legal_guardian(guardians)

        return guardians, errors

    def _build_dossier(
        self,
        data: Dict[str, Any],
        *,
        registration: str,
        allow_legacy_registration: bool = False,
    ) -> Tuple[Optional[StudentDossier], Optional[Dict[str, Any]]]:
        cleaned, err = validate_payload(
            data,
            {
                "name": FieldRule("str", required=True, min_length=3),
                "social_name": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "cpf": FieldRule("str", required=True, custom_validator=check_cpf),
                "email": FieldRule("str", required=True, custom_validator=check_email),
                "phone": FieldRule("str", required=True, custom_validator=check_phone_br),
                "emergency_contact": FieldRule("dict", required=True),
                "active": FieldRule("bool", required=False),
                "birth_date": FieldRule("str", required=True, custom_validator=check_student_birth_date),
                "nationality": FieldRule("str", required=True, min_length=2),
                "birthplace": FieldRule("str", required=True, min_length=2),
                "blood_type": FieldRule(
                    "str",
                    required=True,
                    choices=[b.value for b in BloodType],
                    case_insensitive_choices=True,
                ),
                "has_food_allergy": FieldRule("bool", required=False),
                "food_allergy_details": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "has_learning_need": FieldRule("bool", required=False),
                "learning_needs": FieldRule("list", required=False),
                "learning_need_other": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "address": FieldRule("dict", required=True),
                "disabilities": FieldRule("list", required=False),
                "mobility_aids": FieldRule("list", required=False),
                "accessibility_resources": FieldRule("list", required=False),
                "guardians": FieldRule("list", required=True),
                "classroom_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "academic_year": FieldRule("int", required=False, nullable=True, custom_validator=check_academic_year),
            },
        )
        if err:
            return None, err

        errors: Dict[str, str] = {}
        email_val = cleaned["email"].strip().lower()
        phone_val = cleaned["phone"].strip()

        ec_obj: Optional[EmergencyContact] = None
        ec_cleaned, ec_err = validate_payload(
            cleaned.get("emergency_contact"),
            {
                "name": FieldRule("str", required=True, min_length=3),
                "phone": FieldRule("str", required=True, custom_validator=check_phone_br),
                "relationship": FieldRule("str", required=True, min_length=2),
            },
        )
        if ec_err:
            for k, v in ec_err["errors"].items():
                errors[f"emergency_contact.{k}"] = v
        else:
            try:
                ec_obj = EmergencyContact(
                    name=ec_cleaned["name"],
                    phone=ec_cleaned["phone"],
                    relationship=ec_cleaned["relationship"],
                )
            except ValueError as exc:
                errors["emergency_contact"] = str(exc)

        has_allergy = cleaned.get("has_food_allergy", False)
        allergy_details = (cleaned.get("food_allergy_details") or "").strip() or None
        if has_allergy and not allergy_details:
            errors["food_allergy_details"] = "Especifique qual alergia ou intolerância alimentar o estudante possui."

        has_learning = cleaned.get("has_learning_need", False)
        raw_learning = cleaned.get("learning_needs", [])
        learning_needs: List[str] = []
        if not isinstance(raw_learning, list):
            errors["learning_needs"] = "O campo 'learning_needs' deve ser uma lista."
        else:
            for item in raw_learning:
                if not isinstance(item, str) or not item.strip():
                    errors["learning_needs"] = "Cada item de 'learning_needs' deve ser texto não vazio."
                    break
                learning_needs.append(item.strip().upper())

        learning_other = (cleaned.get("learning_need_other") or "").strip() or None
        if has_learning and not learning_needs and not learning_other:
            errors["learning_needs"] = "Informe ao menos uma necessidade específica de aprendizagem ou especifique em 'learning_need_other'."

        address, addr_errors = validate_address_block(cleaned.get("address"))
        errors.update(addr_errors)

        disabilities, mobility_aids, acc_resources, inc_errors = validate_inclusive_blocks(data)
        errors.update(inc_errors)

        guardians, guard_errors = self._validate_guardians(data.get("guardians"))
        errors.update(guard_errors)

        classroom_id = cleaned.get("classroom_id")
        if classroom_id is not None and not self.ctx.classroom_repo.find_by_id(classroom_id):
            return None, not_found_response("Turma informada não encontrada.")

        if errors or address is None:
            return None, validation_error_response(
                "Existem campos inválidos ou ausentes na requisição.",
                errors,
            )

        try:
            dossier = StudentDossier(
                name=cleaned["name"],
                social_name=cleaned.get("social_name"),
                cpf=cleaned["cpf"],
                registration=registration,
                email=email_val,
                phone=phone_val,
                emergency_contact=ec_obj,
                active=cleaned.get("active", True),
                birth_date=cleaned["birth_date"],
                nationality=cleaned["nationality"],
                birthplace=cleaned["birthplace"],
                blood_type=BloodType(cleaned["blood_type"]),
                has_food_allergy=has_allergy,
                food_allergy_details=allergy_details if has_allergy else None,
                has_learning_need=has_learning,
                learning_needs=learning_needs if has_learning else [],
                learning_need_other=learning_other if has_learning else None,
                address=address,
                disabilities=disabilities,
                mobility_aids=mobility_aids,
                accessibility_resources=acc_resources,
                guardians=guardians,
                classroom_id=classroom_id,
                academic_year=cleaned.get("academic_year") or date.today().year,
                allow_legacy_registration=allow_legacy_registration,
            )
            return dossier, None
        except ValueError as exc:
            return None, validation_error_response(str(exc), {"_domain": str(exc)})

    def list_students(self, filters: Optional[Dict[str, Any]] = None) -> Any:
        items = self.ctx.sec_student_repo.list_all(filters)
        return _paginate_list(items, filters)

    def get_student(self, student_id: int) -> Dict[str, Any]:
        student = self.ctx.sec_student_repo.find_by_id(student_id)
        if not student:
            return not_found_response("Estudante não encontrado.")
        return student

    def create_student(self, data: Dict[str, Any]) -> Dict[str, Any]:
        # Valida tudo antes de alocar a matrícula dentro da transação SQLite (400/409 não consomem sequência)
        provisional_reg = f"ALU-{date.today().year:04d}-000001"
        dossier, err = self._build_dossier(data, registration=provisional_reg)
        if err:
            return err

        try:
            return self.ctx.sec_student_repo.create(dossier, reg_service=self.ctx.reg_service)
        except sqlite3.IntegrityError as exc:
            msg = str(exc).lower()
            if "cpf" in msg:
                return conflict_error_response("Já existe estudante cadastrado com este CPF.")
            if "email" in msg:
                return conflict_error_response("Já existe estudante cadastrado com este e-mail.")
            return conflict_error_response("Conflito de dados únicos ao cadastrar estudante.")

    def update_student(self, student_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        existing = self.ctx.sec_student_repo.find_by_id(student_id)
        if not existing:
            return not_found_response("Estudante não encontrado.")

        dossier, err = self._build_dossier(
            data,
            registration=existing["registration"],
            allow_legacy_registration=True,
        )
        if err:
            return err

        try:
            updated = self.ctx.sec_student_repo.update(student_id, dossier)
        except sqlite3.IntegrityError as exc:
            msg = str(exc).lower()
            if "cpf" in msg:
                return conflict_error_response("Já existe outro estudante cadastrado com este CPF.")
            if "email" in msg:
                return conflict_error_response("Já existe outro estudante cadastrado com este e-mail.")
            return conflict_error_response("Conflito de integridade ao atualizar estudante.")

        if not updated:
            return not_found_response("Estudante não encontrado.")
        return updated

    def delete_student(self, student_id: int) -> Optional[Dict[str, Any]]:
        existing = self.ctx.sec_student_repo.find_by_id(student_id)
        if not existing:
            return not_found_response("Estudante não encontrado.")
        return _delete_owner_with_report_cleanup(
            self.ctx,
            RegistrationKind.ALUNO,
            student_id,
            self.ctx.sec_student_repo.delete,
            "Não é possível excluir estudante com histórico de avaliações/matrículas protegidas.",
        )

    def enroll_student(self, student_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "classroom_id": FieldRule("int", required=True, min_value=1),
                "academic_year": FieldRule("int", required=False, custom_validator=check_academic_year),
            },
        )
        if err:
            return err

        year = cleaned.get("academic_year") or date.today().year
        current = self.ctx.sec_student_repo.find_by_id(student_id)
        if not current:
            return not_found_response("Estudante não encontrado.")
        enrollment = current.get("current_enrollment") or {}
        # BE-20: repetir a mesma enturmação não cria nada — 409 com explicação
        if enrollment.get("classroom_id") == cleaned["classroom_id"] and enrollment.get("academic_year") == year:
            return conflict_error_response(
                f"{current['name']} já está matriculado(a) nesta turma ({enrollment.get('label')}) em {year}."
            )
        try:
            updated = self.ctx.sec_student_repo.enroll(student_id, cleaned["classroom_id"], year)
        except LookupError as exc:
            return not_found_response(str(exc))
        if not updated:
            return not_found_response("Estudante não encontrado.")
        return updated

    def list_medical_reports(self, student_id: int) -> Any:
        if not self.ctx.sec_student_repo.find_by_id(student_id):
            return not_found_response("Estudante não encontrado.")
        return self.ctx.medical_doc_repo.list_by_owner(RegistrationKind.ALUNO, student_id)

    def upload_medical_report(self, student_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        if not self.ctx.sec_student_repo.find_by_id(student_id):
            return not_found_response("Estudante não encontrado.")
        return _upload_medical_report_for_owner(self.ctx, RegistrationKind.ALUNO, student_id, data)

    def download_medical_report(
        self,
        student_id: int,
        report_id: Optional[int] = None,
    ) -> Tuple[Optional[bytes], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        if not self.ctx.sec_student_repo.find_by_id(student_id):
            return None, None, not_found_response("Estudante não encontrado.")
        return _download_medical_report_for_owner(self.ctx, RegistrationKind.ALUNO, student_id, report_id)

    def delete_medical_report(self, student_id: int, report_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        if not self.ctx.sec_student_repo.find_by_id(student_id):
            return not_found_response("Estudante não encontrado.")
        return _delete_medical_report_for_owner(self.ctx, RegistrationKind.ALUNO, student_id, report_id)


class HRController:
    """Controlador REST do módulo Recursos Humanos (professores e funcionários)."""

    def __init__(self, ctx: AppContext):
        self.ctx = ctx

    def get_catalog(self) -> Dict[str, Any]:
        """Retorna catálogos oficiais de cargos, vínculos, contratos e inclusão para o RH."""
        catalog = get_shared_inclusive_catalog()
        catalog["roles"] = [
            {
                "code": r.value,
                "requires_sector": r in (EmployeeRole.COORDENADOR, EmployeeRole.DIRETOR),
                "requires_details": r == EmployeeRole.OUTROS,
                "supports_teaching_options": r == EmployeeRole.PROFESSOR,
            }
            for r in EmployeeRole
        ]
        catalog["sectors"] = [s.value for s in SchoolSector]
        catalog["employment_links"] = [l.value for l in EmploymentLinkType]
        catalog["contract_types"] = [
            {
                "code": c.value,
                "requires_company": c in (ContractType.TERCEIRIZADO_HORA, ContractType.TERCEIRIZADO_POSTO),
            }
            for c in ContractType
        ]
        catalog["states"] = sorted(UF_BRASILEIRAS)
        return label_catalog(catalog)

    def _build_employee(self, data: Dict[str, Any], *, registration: str) -> Tuple[Optional[Employee], Optional[Dict[str, Any]]]:
        cleaned, err = validate_payload(
            data,
            {
                "name": FieldRule("str", required=True, min_length=3),
                "social_name": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "cpf": FieldRule("str", required=True, custom_validator=check_cpf),
                "email": FieldRule("str", required=True, custom_validator=check_email),
                "phone": FieldRule("str", required=True, custom_validator=check_phone_br),
                "role": FieldRule(
                    "str",
                    required=True,
                    choices=[r.value for r in EmployeeRole],
                    case_insensitive_choices=True,
                ),
                "role_other": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "sector": FieldRule(
                    "str",
                    required=False,
                    nullable=True,
                    choices=[s.value for s in SchoolSector],
                    case_insensitive_choices=True,
                ),
                "employment_link": FieldRule(
                    "str",
                    required=True,
                    choices=[l.value for l in EmploymentLinkType],
                    case_insensitive_choices=True,
                ),
                "contract_type": FieldRule(
                    "str",
                    required=True,
                    choices=[c.value for c in ContractType],
                    case_insensitive_choices=True,
                ),
                "contract_company": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "birth_date": FieldRule("str", required=True, custom_validator=check_employee_birth_date),
                "nationality": FieldRule("str", required=True, min_length=2),
                "birthplace": FieldRule("str", required=True, min_length=2),
                "blood_type": FieldRule(
                    "str",
                    required=True,
                    choices=[b.value for b in BloodType],
                    case_insensitive_choices=True,
                ),
                "has_food_allergy": FieldRule("bool", required=False),
                "food_allergy_details": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "address": FieldRule("dict", required=True),
                "mother_name": FieldRule("str", required=True, min_length=3),
                "subjects": FieldRule("list", required=False),
                "is_multifunctional_room_teacher": FieldRule("bool", required=False),
                "is_aee_teacher": FieldRule("bool", required=False),
                "disabilities": FieldRule("list", required=False),
                "mobility_aids": FieldRule("list", required=False),
                "accessibility_resources": FieldRule("list", required=False),
                "active": FieldRule("bool", required=False),
            },
        )
        if err:
            return None, err

        errors: Dict[str, str] = {}
        email_val = cleaned["email"].strip().lower()
        phone_val = cleaned["phone"].strip()

        role_enum = EmployeeRole(cleaned["role"])
        role_other = (cleaned.get("role_other") or "").strip() or None
        if role_enum == EmployeeRole.OUTROS and not role_other:
            errors["role_other"] = "Especifique qual cargo o funcionário exerce quando selecionar 'OUTROS'."

        sector_raw = cleaned.get("sector")
        sector_enum = SchoolSector(sector_raw) if sector_raw else None
        if role_enum in (EmployeeRole.COORDENADOR, EmployeeRole.DIRETOR) and sector_enum is None:
            errors["sector"] = f"Selecione o setor de atuação para o cargo '{role_enum.value}'."

        contract_enum = ContractType(cleaned["contract_type"])
        contract_company = (cleaned.get("contract_company") or "").strip() or None
        if contract_enum in (ContractType.TERCEIRIZADO_HORA, ContractType.TERCEIRIZADO_POSTO) and not contract_company:
            errors["contract_company"] = "Informe a empresa responsável pelo contrato terceirizado."

        has_allergy = cleaned.get("has_food_allergy", False)
        allergy_details = (cleaned.get("food_allergy_details") or "").strip() or None
        if has_allergy and not allergy_details:
            errors["food_allergy_details"] = "Especifique qual alergia ou intolerância alimentar o funcionário possui."

        raw_subjects = cleaned.get("subjects", [])
        subjects: List[str] = []
        if not isinstance(raw_subjects, list):
            errors["subjects"] = "O campo 'subjects' deve ser uma lista de disciplinas."
        else:
            for item in raw_subjects:
                if not isinstance(item, str) or not item.strip():
                    errors["subjects"] = "Cada disciplina em 'subjects' deve ser texto não vazio."
                    break
                if item.strip() not in subjects:
                    subjects.append(item.strip())

        # BE-26: Rejeitar campos exclusivos de PROFESSOR quando cargo != PROFESSOR
        is_srm = bool(cleaned.get("is_multifunctional_room_teacher", False))
        is_aee = bool(cleaned.get("is_aee_teacher", False))
        if role_enum != EmployeeRole.PROFESSOR:
            if subjects:
                errors["subjects"] = "O campo 'subjects' (disciplinas) é permitido apenas para o cargo 'PROFESSOR'."
            if is_aee:
                errors["is_aee_teacher"] = "A opção de docente AEE é permitida apenas para o cargo 'PROFESSOR'."
            if is_srm:
                errors["is_multifunctional_room_teacher"] = (
                    "A opção de Sala de Recursos Multifuncionais é permitida apenas para o cargo 'PROFESSOR'."
                )

        address, addr_errors = validate_address_block(cleaned.get("address"))
        errors.update(addr_errors)

        disabilities, mobility_aids, acc_resources, inc_errors = validate_inclusive_blocks(data)
        errors.update(inc_errors)

        if errors or address is None:
            return None, validation_error_response(
                "Existem campos inválidos ou ausentes na requisição.",
                errors,
            )

        try:
            emp = Employee(
                name=cleaned["name"],
                social_name=cleaned.get("social_name"),
                cpf=cleaned["cpf"],
                registration=registration,
                email=email_val,
                phone=phone_val,
                role=role_enum,
                role_other=role_other if role_enum == EmployeeRole.OUTROS else None,
                sector=sector_enum,
                employment_link=EmploymentLinkType(cleaned["employment_link"]),
                contract_type=contract_enum,
                contract_company=contract_company,
                birth_date=cleaned["birth_date"],
                nationality=cleaned["nationality"],
                birthplace=cleaned["birthplace"],
                blood_type=BloodType(cleaned["blood_type"]),
                has_food_allergy=has_allergy,
                food_allergy_details=allergy_details if has_allergy else None,
                address=address,
                mother_name=cleaned["mother_name"],
                subjects=subjects,
                is_multifunctional_room_teacher=cleaned.get("is_multifunctional_room_teacher", False),
                is_aee_teacher=cleaned.get("is_aee_teacher", False),
                disabilities=disabilities,
                mobility_aids=mobility_aids,
                accessibility_resources=acc_resources,
                active=cleaned.get("active", True),
            )
            return emp, None
        except ValueError as exc:
            return None, validation_error_response(str(exc), {"_domain": str(exc)})

    def list_employees(self, filters: Optional[Dict[str, Any]] = None) -> Any:
        items = self.ctx.employee_repo.list_all(filters)
        return _paginate_list(items, filters)

    def get_employee(self, employee_id: int) -> Dict[str, Any]:
        emp = self.ctx.employee_repo.find_by_id(employee_id)
        if not emp:
            return not_found_response("Funcionário não encontrado.")
        return emp

    def create_employee(self, data: Dict[str, Any]) -> Dict[str, Any]:
        # Valida tudo antes de alocar a matrícula dentro da transação SQLite (400/409 não consomem sequência)
        provisional_reg = f"FUN-{date.today().year:04d}-000001"
        emp, err = self._build_employee(data, registration=provisional_reg)
        if err:
            return err

        try:
            return self.ctx.employee_repo.create(emp, reg_service=self.ctx.reg_service)
        except sqlite3.IntegrityError as exc:
            msg = str(exc).lower()
            if "cpf" in msg:
                return conflict_error_response("Já existe funcionário cadastrado com este CPF.")
            if "email" in msg:
                return conflict_error_response("Já existe funcionário/docente cadastrado com este e-mail.")
            return conflict_error_response("Conflito de dados únicos ao cadastrar funcionário.")

    def update_employee(self, employee_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        existing = self.ctx.employee_repo.find_by_id(employee_id)
        if not existing:
            return not_found_response("Funcionário não encontrado.")

        emp, err = self._build_employee(data, registration=existing["registration"])
        if err:
            return err

        try:
            updated = self.ctx.employee_repo.update(employee_id, emp)
        except sqlite3.IntegrityError as exc:
            msg = str(exc).lower()
            if "cpf" in msg:
                return conflict_error_response("Já existe outro funcionário cadastrado com este CPF.")
            if "email" in msg:
                return conflict_error_response("Já existe outro funcionário/docente cadastrado com este e-mail.")
            return conflict_error_response("Conflito de integridade ao atualizar funcionário.")

        if not updated:
            return not_found_response("Funcionário não encontrado.")
        return updated

    def delete_employee(self, employee_id: int) -> Optional[Dict[str, Any]]:
        existing = self.ctx.employee_repo.find_by_id(employee_id)
        if not existing:
            return not_found_response("Funcionário não encontrado.")
        return _delete_owner_with_report_cleanup(
            self.ctx,
            RegistrationKind.FUNCIONARIO,
            employee_id,
            self.ctx.employee_repo.delete,
            "Não é possível excluir docente vinculado a turma ativa.",
        )

    def list_medical_reports(self, employee_id: int) -> Any:
        if not self.ctx.employee_repo.find_by_id(employee_id):
            return not_found_response("Funcionário não encontrado.")
        return self.ctx.medical_doc_repo.list_by_owner(RegistrationKind.FUNCIONARIO, employee_id)

    def upload_medical_report(self, employee_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        if not self.ctx.employee_repo.find_by_id(employee_id):
            return not_found_response("Funcionário não encontrado.")
        return _upload_medical_report_for_owner(self.ctx, RegistrationKind.FUNCIONARIO, employee_id, data)

    def download_medical_report(
        self,
        employee_id: int,
        report_id: Optional[int] = None,
    ) -> Tuple[Optional[bytes], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        if not self.ctx.employee_repo.find_by_id(employee_id):
            return None, None, not_found_response("Funcionário não encontrado.")
        return _download_medical_report_for_owner(self.ctx, RegistrationKind.FUNCIONARIO, employee_id, report_id)

    def delete_medical_report(self, employee_id: int, report_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        if not self.ctx.employee_repo.find_by_id(employee_id):
            return not_found_response("Funcionário não encontrado.")
        return _delete_medical_report_for_owner(self.ctx, RegistrationKind.FUNCIONARIO, employee_id, report_id)
