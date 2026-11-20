"""Banco de dados e repositórios."""
import os
import sqlite3
import sys
import threading
from contextlib import contextmanager
import json
import re
import unicodedata
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime, date

from src.domain.labels import classroom_label
from src.domain.models import (
    Student, Teacher, Parent,
    Classroom, Assessment, Grade, Attendance,
    EducationLevel, Shift, AssessmentType, Bimester,
    StudentDossier, Employee, EmployeeRole, MedicalReportMetadata, RegistrationKind,
)


# =============================================
# CONEXÃO COM O BANCO DE DADOS
# =============================================

class _ReusableConnection(sqlite3.Connection):
    """Conexão que ignora `close()` enquanto estiver compartilhada (ver `shared_connection`)."""

    keep_open = False

    def close(self) -> None:  # noqa: D401
        if not self.keep_open:
            super().close()


_SHARED = threading.local()


class DatabaseManager:
    """Gerencia conexões e inicialização do banco SQLite."""

    _wal_enabled: set = set()

    @contextmanager
    def shared_connection(self):
        """
        BE-17: reaproveita uma única conexão em leituras que fazem muitas consultas curtas (boletim,
        painel da família). A primeira consulta de cada conexão nova custa ~3 ms (leitura do esquema
        de 41 tabelas); o boletim abria dezenas delas. Vale só para a thread atual.
        """
        shared = getattr(_SHARED, "connections", None)
        if shared is None:
            shared = _SHARED.connections = {}
        key = str(self.db_path)
        if key in shared:  # já dentro de um bloco compartilhado
            yield shared[key]
            return
        conn = self._open_connection(factory=_ReusableConnection)
        conn.keep_open = True
        shared[key] = conn
        try:
            yield conn
        finally:
            shared.pop(key, None)
            conn.keep_open = False
            conn.close()

    def __init__(self, db_path: Optional[str] = None):
        if db_path:
            self.db_path = Path(db_path)
        else:
            base_dir = Path(__file__).parent
            self.db_path = base_dir / "school.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def get_connection(self) -> sqlite3.Connection:
        """Retorna uma conexão configurada (a compartilhada da thread, se houver uma ativa)."""
        shared = getattr(_SHARED, "connections", None)
        if shared and str(self.db_path) in shared:
            return shared[str(self.db_path)]
        return self._open_connection()

    def _open_connection(self, factory=sqlite3.Connection) -> sqlite3.Connection:
        """Abre uma nova conexão configurada com FK, WAL e busy_timeout."""
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, factory=factory)
        # BE-33: busca sem diferença de acento e de maiúsculas ("joao", "JOÃO" e "João")
        conn.create_function("traces_norm", 1, normalize_search_text, deterministic=True)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        # BE-17: o modo WAL fica gravado no arquivo; ativá-lo a cada conexão custava ~2 ms e o
        # boletim abre dezenas de conexões. Basta uma vez por banco neste processo.
        db_key = str(self.db_path)
        if db_key != ":memory:" and db_key not in DatabaseManager._wal_enabled:
            try:
                conn.execute("PRAGMA journal_mode = WAL")
                DatabaseManager._wal_enabled.add(db_key)
            except sqlite3.OperationalError:
                pass
        conn.row_factory = sqlite3.Row
        return conn

    def initialize_database(self) -> bool:
        """
        Inicializa o banco executando schema.sql (idempotente).
        BE-07: com banco existente, imprime uma única linha; a lista de tabelas só aparece com
        `--verbose` (ou `TRACES_VERBOSE=1`).
        """
        verbose = "--verbose" in sys.argv or os.environ.get("TRACES_VERBOSE") == "1"
        already_existed = False
        if str(self.db_path) != ":memory:" and Path(self.db_path).exists():
            probe = sqlite3.connect(str(self.db_path))
            try:
                already_existed = probe.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='students'"
                ).fetchone() is not None
            finally:
                probe.close()
        if verbose or not already_existed:
            print("\n=== INICIALIZANDO BANCO DE DADOS ===\n")

        schema_file = Path(__file__).parent / "schema.sql"

        if not schema_file.exists():
            print(f"❌ Erro: schema.sql não encontrado em {schema_file}")
            return False

        try:
            with open(schema_file, 'r', encoding='utf-8') as f:
                schema_sql = f.read()

            conn = self.get_connection()
            conn.executescript(schema_sql)
            self._apply_incremental_migrations(conn)
            conn.commit()
            _allow_unknown_blood_type(conn)
            conn.close()

            if already_existed:
                print(f"💾 Banco existente verificado ({self._count_tables()} tabelas, registros preservados): {self.db_path}")
            else:
                print("✅ Schema criado com sucesso!")
                print(f"   Arquivo: {self.db_path}")
            if verbose or not already_existed:
                self._show_tables()
            return True

        except Exception as e:
            print(f"❌ Erro ao inicializar banco: {e}")
            return False

    def _apply_incremental_migrations(self, conn: sqlite3.Connection) -> None:
        """Aplica migrações aditivas idempotentes em bancos já existentes."""
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(students)")
        student_cols = {row["name"] for row in cursor.fetchall()}
        if "phone" not in student_cols:
            cursor.execute("ALTER TABLE students ADD COLUMN phone TEXT")

        cursor.execute("PRAGMA table_info(teachers)")
        teacher_cols = {row["name"] for row in cursor.fetchall()}
        if "registration" not in teacher_cols:
            cursor.execute("ALTER TABLE teachers ADD COLUMN registration TEXT")
        if "employee_id" not in teacher_cols:
            cursor.execute("ALTER TABLE teachers ADD COLUMN employee_id INTEGER")
        if "active" not in teacher_cols:
            cursor.execute("ALTER TABLE teachers ADD COLUMN active INTEGER NOT NULL DEFAULT 1")
        if "phone" not in teacher_cols:
            cursor.execute("ALTER TABLE teachers ADD COLUMN phone TEXT")
        cursor.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_teachers_registration_unique "
            "ON teachers(registration) WHERE registration IS NOT NULL AND registration <> ''"
        )
        cursor.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_teachers_employee_id_unique "
            "ON teachers(employee_id) WHERE employee_id IS NOT NULL"
        )

        cursor.execute("PRAGMA table_info(student_profiles)")
        sp_cols = {row["name"] for row in cursor.fetchall()}
        if "phone" not in sp_cols:
            cursor.execute("ALTER TABLE student_profiles ADD COLUMN phone TEXT")
        if "emergency_contact_name" not in sp_cols:
            cursor.execute("ALTER TABLE student_profiles ADD COLUMN emergency_contact_name TEXT")
        if "emergency_contact_phone" not in sp_cols:
            cursor.execute("ALTER TABLE student_profiles ADD COLUMN emergency_contact_phone TEXT")
        if "emergency_contact_relationship" not in sp_cols:
            cursor.execute("ALTER TABLE student_profiles ADD COLUMN emergency_contact_relationship TEXT")

        cursor.execute("PRAGMA table_info(student_guardians)")
        sg_cols = {row["name"] for row in cursor.fetchall()}
        if "phone" not in sg_cols:
            cursor.execute("ALTER TABLE student_guardians ADD COLUMN phone TEXT")
        if "email" not in sg_cols:
            cursor.execute("ALTER TABLE student_guardians ADD COLUMN email TEXT")
        if "is_legal_guardian" not in sg_cols:
            cursor.execute(
                "ALTER TABLE student_guardians ADD COLUMN is_legal_guardian INTEGER NOT NULL DEFAULT 0"
            )
        _merge_duplicate_legal_guardians(cursor)

        cursor.execute("PRAGMA table_info(employees)")
        emp_cols = {row["name"] for row in cursor.fetchall()}
        if "phone" not in emp_cols:
            cursor.execute("ALTER TABLE employees ADD COLUMN phone TEXT")

        # Atualiza CHECK de student_disabilities e employee_disabilities em bancos antigos para aceitar SURDOCEGUEIRA e DEFICIENCIA_MULTIPLA
        for tbl, owner_col, ref_tbl in (
            ("student_disabilities", "student_id", "students"),
            ("employee_disabilities", "employee_id", "employees"),
        ):
            sql_row = cursor.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name = ?",
                (tbl,),
            ).fetchone()
            if sql_row and "SURDOCEGUEIRA" not in (sql_row["sql"] or ""):
                cursor.execute(f"ALTER TABLE {tbl} RENAME TO {tbl}_old")
                cursor.execute(
                    f"""
                    CREATE TABLE {tbl} (
                        disability_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        {owner_col} INTEGER NOT NULL,
                        category TEXT NOT NULL CHECK (category IN (
                            'FISICA', 'VISUAL', 'SURDEZ', 'INTELECTUAL', 'TEA',
                            'SUPERDOTACAO', 'SURDOCEGUEIRA', 'DEFICIENCIA_MULTIPLA', 'OUTRAS'
                        )),
                        suboption TEXT,
                        details TEXT,
                        FOREIGN KEY ({owner_col}) REFERENCES {ref_tbl}({owner_col}) ON DELETE CASCADE
                    )
                    """
                )
                cursor.execute(
                    f"INSERT INTO {tbl} (disability_id, {owner_col}, category, suboption, details) "
                    f"SELECT disability_id, {owner_col}, category, suboption, details FROM {tbl}_old"
                )
                cursor.execute(f"DROP TABLE {tbl}_old")

        cursor.execute("PRAGMA table_info(attendance)")
        att_cols = {row["name"] for row in cursor.fetchall()}
        if "lessons_count" not in att_cols:
            cursor.execute("ALTER TABLE attendance ADD COLUMN lessons_count INTEGER NOT NULL DEFAULT 1")
        if "present_lessons" not in att_cols:
            cursor.execute("ALTER TABLE attendance ADD COLUMN present_lessons INTEGER NOT NULL DEFAULT 1")
            cursor.execute("UPDATE attendance SET present_lessons = CASE WHEN is_present = 1 THEN 1 ELSE 0 END")
        if "absent_lessons" not in att_cols:
            cursor.execute("ALTER TABLE attendance ADD COLUMN absent_lessons INTEGER NOT NULL DEFAULT 0")
            cursor.execute("UPDATE attendance SET absent_lessons = CASE WHEN is_present = 1 THEN 0 ELSE 1 END")

    def _count_tables(self) -> int:
        conn = self.get_connection()
        try:
            return conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchone()[0]
        finally:
            conn.close()

    def _show_tables(self):
        """Mostra lista de tabelas criadas."""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)
        tables = [row['name'] for row in cursor.fetchall()]
        conn.close()
        print(f"\n📊 Tabelas criadas ({len(tables)}):")
        for table in tables:
            print(f"   • {table}")

    def reset_database(self):
        """Remove o arquivo do banco de dados."""
        if self.db_path.exists():
            self.db_path.unlink()
            print(f"🗑️  Banco removido: {self.db_path}")
        else:
            print("⚠️  Banco não existe")

_db_instances: Dict[str, DatabaseManager] = {}


def _database_key(db_path: Optional[str]) -> str:
    """Gera uma chave estável por caminho de banco."""
    if db_path is None:
        return "__default__"
    return str(Path(db_path).resolve())


def get_database(db_path: Optional[str] = None) -> DatabaseManager:
    """Retorna uma instância por caminho de banco (isolamento entre contextos)."""
    key = _database_key(db_path)
    if key not in _db_instances:
        _db_instances[key] = DatabaseManager(db_path)
    return _db_instances[key]


# =============================================
# REPOSITÓRIOS
# =============================================

class StudentRepository:
    """Repositório de Alunos."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def save(self, student: Student) -> Student:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            if student.id:
                cursor.execute("""
                    UPDATE students SET name = ?, registration = ?, email = ?, phone = ?, active = ?
                    WHERE student_id = ?
                """, (student.name, student.registration,
                      student.email, student.phone, 1 if student.active else 0, student.id))
                if cursor.rowcount == 0:
                    cursor.execute("""
                        INSERT INTO students (student_id, name, registration, email, phone, active)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (student.id, student.name, student.registration,
                          student.email, student.phone, 1 if student.active else 0))
            else:
                cursor.execute("""
                    INSERT INTO students (name, registration, email, phone, active)
                    VALUES (?, ?, ?, ?, ?)
                """, (student.name, student.registration,
                      student.email, student.phone, 1 if student.active else 0))
                student.id = cursor.lastrowid
            conn.commit()
            return student
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def find_by_id(self, student_id: int) -> Optional[Student]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT student_id, name, registration, email, phone, active FROM students WHERE student_id = ?",
                (student_id,)
            )
            row = cursor.fetchone()
            if row:
                return Student(
                    student_id=row['student_id'],
                    name=row['name'],
                    registration=row['registration'],
                    email=row['email'],
                    phone=row['phone'],
                    active=bool(row['active'])
                )
            return None
        finally:
            conn.close()

    def list_all(self) -> List[Student]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT student_id, name, registration, email, phone, active FROM students WHERE active = 1 ORDER BY name")
            rows = cursor.fetchall()
            return [
                Student(student_id=r['student_id'], name=r['name'],
                        registration=r['registration'], email=r['email'],
                        phone=r['phone'], active=bool(r['active']))
                for r in rows
            ]
        finally:
            conn.close()

    def delete(self, student_id: int) -> bool:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM students WHERE student_id = ?", (student_id,))
            deleted = cursor.rowcount > 0
            if deleted:
                cursor.execute(
                    "DELETE FROM medical_reports WHERE owner_kind = ? AND owner_id = ?",
                    (RegistrationKind.ALUNO.value, student_id),
                )
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class TeacherRepository:
    """Repositório de Professores."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def save(self, teacher: Teacher) -> Teacher:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            reg_val = teacher.registration.strip() if teacher.registration else None
            if teacher.id:
                cursor.execute("""
                    UPDATE teachers
                    SET name = ?, email = ?, phone = ?, registration = COALESCE(?, registration), active = ?
                    WHERE teacher_id = ?
                """, (teacher.name, teacher.email, teacher.phone, reg_val, 1 if teacher.active else 0, teacher.id))
                if cursor.rowcount == 0:
                    cursor.execute("""
                        INSERT INTO teachers (teacher_id, name, email, phone, registration, active)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (teacher.id, teacher.name, teacher.email, teacher.phone, reg_val, 1 if teacher.active else 0))
            else:
                cursor.execute("""
                    INSERT INTO teachers (name, email, phone, registration, active)
                    VALUES (?, ?, ?, ?, ?)
                """, (teacher.name, teacher.email, teacher.phone, reg_val, 1 if teacher.active else 0))
                teacher.id = cursor.lastrowid

            cursor.execute("DELETE FROM teacher_subjects WHERE teacher_id = ?", (teacher.id,))
            for subject in teacher.subjects:
                cursor.execute(
                    "INSERT INTO teacher_subjects (teacher_id, subject) VALUES (?, ?)",
                    (teacher.id, subject)
                )
            conn.commit()
            return teacher
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def find_by_id(self, teacher_id: int) -> Optional[Teacher]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT teacher_id, name, email, phone, registration, active FROM teachers WHERE teacher_id = ?", (teacher_id,))
            row = cursor.fetchone()
            if not row:
                return None
            cursor.execute("SELECT subject FROM teacher_subjects WHERE teacher_id = ?", (teacher_id,))
            subjects = [r['subject'] for r in cursor.fetchall()]
            return Teacher(
                teacher_id=row['teacher_id'],
                name=row['name'], email=row['email'],
                phone=row['phone'],
                registration=row['registration'],
                subjects=subjects,
                active=bool(row['active']),
            )
        finally:
            conn.close()

    def list_all(self, only_active: bool = False) -> List[Teacher]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            if only_active:
                cursor.execute(
                    "SELECT teacher_id, name, email, phone, registration, active FROM teachers WHERE active = 1 ORDER BY teacher_id ASC"
                )
            else:
                cursor.execute(
                    "SELECT teacher_id, name, email, phone, registration, active FROM teachers ORDER BY teacher_id ASC"
                )
            rows = cursor.fetchall()
            teachers = []
            for row in rows:
                cursor.execute("SELECT subject FROM teacher_subjects WHERE teacher_id = ?", (row['teacher_id'],))
                subjects = [r['subject'] for r in cursor.fetchall()]
                teachers.append(Teacher(
                    teacher_id=row['teacher_id'],
                    name=row['name'], email=row['email'],
                    phone=row['phone'],
                    registration=row['registration'],
                    subjects=subjects,
                    active=bool(row['active']),
                ))
            return teachers
        finally:
            conn.close()


class ParentRepository:
    """Repositório de Responsáveis."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def save(self, parent: Parent) -> Parent:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            if parent.id:
                cursor.execute("""
                    UPDATE parents
                    SET name = ?, email = ?, cpf = ?, phone = ?
                    WHERE parent_id = ?
                """, (parent.name, parent.email, parent.cpf, parent.phone, parent.id))
                if cursor.rowcount == 0:
                    cursor.execute("""
                        INSERT INTO parents (parent_id, name, email, cpf, phone)
                        VALUES (?, ?, ?, ?, ?)
                    """, (parent.id, parent.name, parent.email, parent.cpf, parent.phone))
            else:
                cursor.execute("""
                    INSERT INTO parents (name, email, cpf, phone)
                    VALUES (?, ?, ?, ?)
                """, (parent.name, parent.email, parent.cpf, parent.phone))
                parent.id = cursor.lastrowid
            conn.commit()
            return parent
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def find_by_id(self, parent_id: int) -> Optional[Parent]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT parent_id, name, email, cpf, phone FROM parents WHERE parent_id = ?", (parent_id,))
            row = cursor.fetchone()
            if row:
                return Parent(
                    parent_id=row['parent_id'],
                    name=row['name'], email=row['email'],
                    cpf=row['cpf'], phone=row['phone']
                )
            return None
        finally:
            conn.close()

    def list_all(self) -> List[Parent]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT parent_id, name, email, cpf, phone FROM parents ORDER BY name")
            rows = cursor.fetchall()
            return [
                Parent(parent_id=r['parent_id'], name=r['name'],
                       email=r['email'], cpf=r['cpf'], phone=r['phone'])
                for r in rows
            ]
        finally:
            conn.close()

    def link_to_student(self, parent_id: int, student_id: int, relationship: str = "Responsável") -> bool:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO student_parent (student_id, parent_id, relationship_type)
                VALUES (?, ?, ?)
            """, (student_id, parent_id, relationship))
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            conn.rollback()
            return False
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def unlink_from_student(self, parent_id: int, student_id: int) -> bool:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM student_parent WHERE parent_id = ? AND student_id = ?",
                (parent_id, student_id)
            )
            deleted = cursor.rowcount > 0
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def get_students(self, parent_id: int) -> List[int]:
        """Retorna IDs dos alunos vinculados ao responsável."""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT student_id FROM student_parent WHERE parent_id = ?",
                (parent_id,)
            )
            rows = cursor.fetchall()
            return [r['student_id'] for r in rows]
        finally:
            conn.close()

    def get_parents_by_student(self, student_id: int) -> List[int]:
        """Retorna IDs dos responsáveis vinculados ao aluno."""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT parent_id FROM student_parent WHERE student_id = ?",
                (student_id,)
            )
            rows = cursor.fetchall()
            return [r['parent_id'] for r in rows]
        finally:
            conn.close()

    def delete(self, parent_id: int) -> bool:
        """Exclui um responsável por ID."""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM parents WHERE parent_id = ?", (parent_id,))
            deleted = cursor.rowcount > 0
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class ClassroomRepository:
    """Repositório de Turmas."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def save(self, classroom: Classroom) -> Classroom:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            if classroom.id:
                cursor.execute("""
                    UPDATE classrooms
                    SET year = ?, identifier = ?, shift = ?, education_level = ?, teacher_id = ?
                    WHERE classroom_id = ?
                """, (classroom.year, classroom.identifier,
                      classroom.shift.value, classroom.level.value,
                      classroom.teacher_id, classroom.id))
                if cursor.rowcount == 0:
                    cursor.execute("""
                        INSERT INTO classrooms (classroom_id, year, identifier, shift, education_level, teacher_id)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (classroom.id, classroom.year, classroom.identifier,
                          classroom.shift.value, classroom.level.value,
                          classroom.teacher_id))
            else:
                cursor.execute("""
                    INSERT INTO classrooms (year, identifier, shift, education_level, teacher_id)
                    VALUES (?, ?, ?, ?, ?)
                """, (classroom.year, classroom.identifier,
                      classroom.shift.value, classroom.level.value,
                      classroom.teacher_id))
                classroom.id = cursor.lastrowid
            conn.commit()
            return classroom
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def find_by_id(self, classroom_id: int) -> Optional[Classroom]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT classroom_id, year, identifier, shift, education_level, teacher_id FROM classrooms WHERE classroom_id = ?",
                (classroom_id,)
            )
            row = cursor.fetchone()
            if row:
                return Classroom(
                    classroom_id=row['classroom_id'],
                    year=row['year'],
                    identifier=row['identifier'],
                    shift=Shift(row['shift']),
                    level=EducationLevel(row['education_level']),
                    teacher_id=row['teacher_id']
                )
            return None
        finally:
            conn.close()

    def active_student_ids(self, classroom_id: int) -> set:
        """BE-11: estudantes com matrícula ativa na turma (mesmo critério da chamada do dia)."""
        conn = self.db_manager.get_connection()
        try:
            rows = conn.execute(
                """
                SELECT ce.student_id FROM classroom_enrollments ce
                JOIN students s ON s.student_id = ce.student_id
                WHERE ce.classroom_id = ? AND ce.status = 'ACTIVE' AND s.active = 1
                """,
                (classroom_id,),
            ).fetchall()
            return {r["student_id"] for r in rows}
        finally:
            conn.close()

    def add_student_to_classroom(self, classroom_id: int, student_id: int, academic_year: int):
        """Matricula estudante na turma (insere em classroom_enrollments)."""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO classroom_enrollments (student_id, classroom_id, academic_year)
                VALUES (?, ?, ?)
            """, (student_id, classroom_id, academic_year))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def list_all(self) -> List[Classroom]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT classroom_id, year, identifier, shift, education_level, teacher_id FROM classrooms ORDER BY year, identifier")
            rows = cursor.fetchall()
            return [
                Classroom(
                    classroom_id=r['classroom_id'],
                    year=r['year'], identifier=r['identifier'],
                    shift=Shift(r['shift']),
                    level=EducationLevel(r['education_level']),
                    teacher_id=r['teacher_id']
                )
                for r in rows
            ]
        finally:
            conn.close()

    def delete(self, classroom_id: int) -> bool:
        """Exclui uma turma por ID."""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM classrooms WHERE classroom_id = ?", (classroom_id,))
            deleted = cursor.rowcount > 0
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class AssessmentRepository:
    """Repositório de Avaliações."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def save(self, assessment: Assessment) -> Assessment:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            if assessment.id:
                cursor.execute("""
                    UPDATE assessments SET
                        title = ?, subject = ?, description = ?, max_score = ?, weight = ?,
                        assessment_type = ?, bimester = ?, academic_year = ?, assessment_date = ?
                    WHERE assessment_id = ?
                """, (assessment.title, assessment.subject,
                      assessment.description, float(assessment.max_score),
                      float(assessment.weight), assessment.assessment_type.value,
                      assessment.bimester.value, assessment.academic_year,
                      assessment.assessment_date.isoformat() if assessment.assessment_date else None,
                      assessment.id))
            else:
                cursor.execute("""
                    INSERT INTO assessments (
                        title, subject, description, max_score, weight,
                        assessment_type, bimester, academic_year, assessment_date
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (assessment.title, assessment.subject,
                      assessment.description, float(assessment.max_score),
                      float(assessment.weight), assessment.assessment_type.value,
                      assessment.bimester.value, assessment.academic_year,
                      assessment.assessment_date.isoformat() if assessment.assessment_date else None))
                assessment.id = cursor.lastrowid
            conn.commit()
            return assessment
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def find_by_id(self, assessment_id: int) -> Optional[Assessment]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT assessment_id, title, subject, description,
                       max_score, weight, assessment_type, bimester,
                       academic_year, assessment_date
                FROM assessments WHERE assessment_id = ?
            """, (assessment_id,))
            row = cursor.fetchone()
            if row:
                return Assessment(
                    assessment_id=row['assessment_id'],
                    title=row['title'],
                    subject=row['subject'],
                    description=row['description'] or "",
                    max_score=float(row['max_score']),
                    weight=float(row['weight']),
                    assessment_type=AssessmentType(row['assessment_type']),
                    bimester=Bimester(row['bimester']),
                    academic_year=row['academic_year'],
                    assessment_date=datetime.fromisoformat(row['assessment_date']).date() if row['assessment_date'] else None
                )
            return None
        finally:
            conn.close()

    def list_all(self) -> List[Assessment]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT assessment_id, title, subject, description,
                       max_score, weight, assessment_type, bimester,
                       academic_year, assessment_date
                FROM assessments ORDER BY assessment_date DESC
            """)
            rows = cursor.fetchall()
            return [
                Assessment(
                    assessment_id=r['assessment_id'],
                    title=r['title'],
                    subject=r['subject'],
                    description=r['description'] or "",
                    max_score=float(r['max_score']),
                    weight=float(r['weight']),
                    assessment_type=AssessmentType(r['assessment_type']),
                    bimester=Bimester(r['bimester']),
                    academic_year=r['academic_year'],
                    assessment_date=datetime.fromisoformat(r['assessment_date']).date() if r['assessment_date'] else None
                )
                for r in rows
            ]
        finally:
            conn.close()

    def delete(self, assessment_id: int) -> bool:
        """Exclui uma avaliação por ID."""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM assessments WHERE assessment_id = ?", (assessment_id,))
            deleted = cursor.rowcount > 0
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class GradeRepository:
    """Repositório de Notas."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def save(self, grade: Grade) -> Grade:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            student_id = grade.student.id if grade.student else None
            assessment_id = grade.assessment.id if grade.assessment else None
            if grade.id:
                cursor.execute("""
                    INSERT INTO grades (grade_id, student_id, assessment_id, score)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(student_id, assessment_id) DO UPDATE SET score = excluded.score
                """, (grade.id, student_id, assessment_id, float(grade.score)))
            else:
                cursor.execute("""
                    INSERT INTO grades (student_id, assessment_id, score)
                    VALUES (?, ?, ?)
                    ON CONFLICT(student_id, assessment_id) DO UPDATE SET score = excluded.score
                """, (student_id, assessment_id, float(grade.score)))
                grade.id = cursor.lastrowid
            conn.commit()
            return grade
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def find_by_student_and_assessment(self, student_id: int, assessment_id: int) -> Optional[Grade]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT grade_id, student_id, assessment_id, score FROM grades WHERE student_id = ? AND assessment_id = ?",
                (student_id, assessment_id)
            )
            row = cursor.fetchone()
            if row:
                return Grade(grade_id=row['grade_id'], score=float(row['score']))
            return None
        finally:
            conn.close()

    def find_by_student_and_bimester(self, student_id: int, subject: str, bimester, year: int) -> List[Grade]:
        """Busca notas do aluno na disciplina/bimestre, com assessment populado (para peso)."""
        bim_value = bimester.value if hasattr(bimester, 'value') else str(bimester)

        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT g.grade_id, g.student_id, g.assessment_id, g.score,
                       a.title, a.subject, a.description, a.max_score, a.weight,
                       a.assessment_type, a.bimester, a.academic_year, a.assessment_date
                FROM grades g
                JOIN assessments a ON g.assessment_id = a.assessment_id
                WHERE g.student_id = ? AND a.subject = ? AND a.bimester = ? AND a.academic_year = ?
            """, (student_id, subject, bim_value, year))

            grades = []
            for row in cursor.fetchall():
                assessment = Assessment(
                    assessment_id=row['assessment_id'],
                    title=row['title'], subject=row['subject'],
                    description=row['description'] or "",
                    max_score=float(row['max_score']),
                    weight=float(row['weight']),
                    assessment_type=AssessmentType(row['assessment_type']),
                    bimester=Bimester(row['bimester']),
                    academic_year=row['academic_year'],
                    assessment_date=datetime.fromisoformat(row['assessment_date']).date() if row['assessment_date'] else None
                )
                grade = Grade(
                    grade_id=row['grade_id'],
                    assessment=assessment,
                    score=float(row['score'])
                )
                grades.append(grade)
            return grades
        finally:
            conn.close()

    def list_all(self) -> List[Grade]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT grade_id, student_id, assessment_id, score FROM grades ORDER BY graded_at DESC")
            rows = cursor.fetchall()
            return [Grade(grade_id=r['grade_id'], score=float(r['score'])) for r in rows]
        finally:
            conn.close()

    def delete(self, grade_id: int) -> bool:
        """Exclui uma nota lançada por ID."""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM grades WHERE grade_id = ?", (grade_id,))
            deleted = cursor.rowcount > 0
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class AttendanceRepository:
    """Repositório de Frequência."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def save(self, attendance: Attendance) -> Attendance:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            student_id = attendance.student.id if attendance.student else None
            if attendance.id:
                cursor.execute("""
                    INSERT INTO attendance (
                        attendance_id, student_id, subject, attendance_date,
                        is_present, is_justified, justification,
                        lessons_count, present_lessons, absent_lessons
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(student_id, subject, attendance_date) DO UPDATE SET
                        is_present = excluded.is_present,
                        is_justified = excluded.is_justified,
                        justification = excluded.justification,
                        lessons_count = excluded.lessons_count,
                        present_lessons = excluded.present_lessons,
                        absent_lessons = excluded.absent_lessons
                """, (attendance.id, student_id, attendance.subject,
                      attendance.attendance_date.isoformat() if attendance.attendance_date else None,
                      1 if attendance.is_present else 0,
                      1 if attendance.justified else 0,
                      attendance.justification,
                      attendance.lessons_count,
                      attendance.present_lessons,
                      attendance.absent_lessons))
            else:
                cursor.execute("""
                    INSERT INTO attendance (
                        student_id, subject, attendance_date,
                        is_present, is_justified, justification,
                        lessons_count, present_lessons, absent_lessons
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(student_id, subject, attendance_date) DO UPDATE SET
                        is_present = excluded.is_present,
                        is_justified = excluded.is_justified,
                        justification = excluded.justification,
                        lessons_count = excluded.lessons_count,
                        present_lessons = excluded.present_lessons,
                        absent_lessons = excluded.absent_lessons
                """, (student_id, attendance.subject,
                      attendance.attendance_date.isoformat() if attendance.attendance_date else None,
                      1 if attendance.is_present else 0,
                      1 if attendance.justified else 0,
                      attendance.justification,
                      attendance.lessons_count,
                      attendance.present_lessons,
                      attendance.absent_lessons))
                attendance.id = cursor.lastrowid
            conn.commit()
            return attendance
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def find_by_student_and_period(self, student_id: int, subject: str, start_date: date, end_date: date) -> List[Attendance]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT attendance_id, student_id, subject, attendance_date,
                       is_present, is_justified, justification,
                       lessons_count, present_lessons, absent_lessons
                FROM attendance
                WHERE student_id = ? AND subject = ? AND attendance_date BETWEEN ? AND ?
                ORDER BY attendance_date
            """, (student_id, subject, start_date.isoformat(), end_date.isoformat()))
            rows = cursor.fetchall()
            return [
                Attendance(
                    attendance_id=r['attendance_id'],
                    subject=r['subject'],
                    attendance_date=datetime.fromisoformat(r['attendance_date']).date() if r['attendance_date'] else None,
                    is_present=bool(r['is_present']),
                    justified=bool(r['is_justified']),
                    justification=r['justification'],
                    lessons_count=r['lessons_count'] or 1,
                    present_lessons=r['present_lessons'],
                    absent_lessons=r['absent_lessons'],
                )
                for r in rows
            ]
        finally:
            conn.close()

    def list_by_classroom_and_date(
        self, classroom_id: int, subject: str, attendance_date: str
    ) -> List[Dict[str, Any]]:
        """Retorna registros de chamada reais de uma turma/disciplina em uma data específica."""
        conn = self.db_manager.get_connection()
        try:
            rows = conn.execute(
                """
                SELECT s.student_id, s.name, s.registration,
                       a.attendance_id, a.is_present, a.is_justified, a.justification,
                       a.lessons_count, a.present_lessons, a.absent_lessons
                FROM classroom_enrollments ce
                JOIN students s ON s.student_id = ce.student_id
                LEFT JOIN attendance a
                    ON a.student_id = s.student_id
                   AND a.subject = ?
                   AND a.attendance_date = ?
                WHERE ce.classroom_id = ? AND ce.status = 'ACTIVE' AND s.active = 1
                ORDER BY s.name COLLATE NOCASE ASC
                """,
                (subject, attendance_date, classroom_id),
            ).fetchall()
            return [
                {
                    "student_id": r["student_id"],
                    "student_name": r["name"],
                    "registration": r["registration"],
                    "attendance_id": r["attendance_id"],
                    "recorded": r["attendance_id"] is not None,
                    "is_present": bool(r["is_present"]) if r["attendance_id"] is not None else None,
                    "is_justified": bool(r["is_justified"]) if r["attendance_id"] is not None else False,
                    "justification": r["justification"],
                    "lessons_count": r["lessons_count"] if r["attendance_id"] is not None else None,
                    "present_lessons": r["present_lessons"] if r["attendance_id"] is not None else None,
                    "absent_lessons": r["absent_lessons"] if r["attendance_id"] is not None else None,
                }
                for r in rows
            ]
        finally:
            conn.close()

    def list_by_classroom_and_period(
        self, classroom_id: int, subject: str, start_date: str, end_date: str
    ) -> List[Dict[str, Any]]:
        """FE-15: todos os lançamentos do período (inclusive em dias fora da grade) da turma/disciplina."""
        conn = self.db_manager.get_connection()
        try:
            rows = conn.execute(
                """
                SELECT a.attendance_id, a.attendance_date, s.student_id, s.name,
                       a.is_present, a.is_justified, a.justification,
                       a.lessons_count, a.present_lessons, a.absent_lessons
                FROM classroom_enrollments ce
                JOIN students s ON s.student_id = ce.student_id
                JOIN attendance a ON a.student_id = s.student_id
                WHERE ce.classroom_id = ? AND ce.status = 'ACTIVE' AND s.active = 1
                  AND a.subject = ? AND a.attendance_date BETWEEN ? AND ?
                ORDER BY a.attendance_date, s.name COLLATE NOCASE
                """,
                (classroom_id, subject, start_date, end_date),
            ).fetchall()
            return [
                {
                    "attendance_id": r["attendance_id"],
                    "date": r["attendance_date"],
                    "student_id": r["student_id"],
                    "student_name": r["name"],
                    "is_present": bool(r["is_present"]),
                    "is_justified": bool(r["is_justified"]),
                    "justification": r["justification"],
                    "lessons_count": r["lessons_count"],
                    "present_lessons": r["present_lessons"],
                    "absent_lessons": r["absent_lessons"],
                }
                for r in rows
            ]
        finally:
            conn.close()

    def get_consolidated_by_classroom(
        self, classroom_id: int, subject: str, start_date: str, end_date: str
    ) -> List[Dict[str, Any]]:
        """Agrega presenças, faltas não justificadas e faltas justificadas (sem dupla contagem) por aluno."""
        conn = self.db_manager.get_connection()
        try:
            rows = conn.execute(
                """
                SELECT s.student_id, s.name, s.registration,
                       COALESCE(SUM(a.lessons_count), 0) AS total_lessons,
                       COALESCE(SUM(a.present_lessons), 0) AS present_lessons,
                       COALESCE(SUM(CASE WHEN a.is_justified = 0 THEN a.absent_lessons ELSE 0 END), 0) AS unjustified_absences,
                       COALESCE(SUM(CASE WHEN a.is_justified = 1 THEN a.absent_lessons ELSE 0 END), 0) AS justified_absences
                FROM classroom_enrollments ce
                JOIN students s ON s.student_id = ce.student_id
                LEFT JOIN attendance a
                    ON a.student_id = s.student_id
                   AND a.subject = ?
                   AND a.attendance_date BETWEEN ? AND ?
                WHERE ce.classroom_id = ? AND ce.status = 'ACTIVE' AND s.active = 1
                GROUP BY s.student_id, s.name, s.registration
                ORDER BY s.name COLLATE NOCASE ASC
                """,
                (subject, start_date, end_date, classroom_id),
            ).fetchall()
            result = []
            for r in rows:
                total = int(r["total_lessons"] or 0)
                present = int(r["present_lessons"] or 0)
                unjust = int(r["unjustified_absences"] or 0)
                just = int(r["justified_absences"] or 0)
                rate = round(((present + just) / total) * 100.0, 1) if total > 0 else None
                result.append(
                    {
                        "student_id": r["student_id"],
                        "name": r["name"],
                        "registration": r["registration"],
                        "total_lessons": total,
                        "present_lessons": present,
                        "unjustified_absences": unjust,
                        "justified_absences": just,
                        "attendance_rate": rate,
                    }
                )
            return result
        finally:
            conn.close()

    def list_all(self) -> List[Attendance]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT attendance_id, student_id, subject, attendance_date,
                       is_present, is_justified, justification,
                       lessons_count, present_lessons, absent_lessons
                FROM attendance ORDER BY attendance_date DESC
            """)
            rows = cursor.fetchall()
            return [
                Attendance(
                    attendance_id=r['attendance_id'],
                    subject=r['subject'],
                    attendance_date=datetime.fromisoformat(r['attendance_date']).date() if r['attendance_date'] else None,
                    is_present=bool(r['is_present']),
                    justified=bool(r['is_justified']),
                    justification=r['justification'],
                    lessons_count=r['lessons_count'] or 1,
                    present_lessons=r['present_lessons'],
                    absent_lessons=r['absent_lessons'],
                )
                for r in rows
            ]
        finally:
            conn.close()

    # BE-01: o método estava, por engano, em AuthCredentialRepository (500 em qualquer DELETE).
    def delete(self, attendance_id: int) -> bool:
        """Exclui um registro de frequência por ID."""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM attendance WHERE attendance_id = ?", (attendance_id,))
            deleted = cursor.rowcount > 0
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class ScheduleRepository:
    """Repositório de Grade Horária Semanal e Exceções (Persistência Real do Diário Docente)."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def get_schedule(self, classroom_id: int, subject: str) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            rows = conn.execute(
                """
                SELECT schedule_id, classroom_id, subject, weekday, lessons_count, valid_from, valid_until
                FROM classroom_schedules
                WHERE classroom_id = ? AND subject = ?
                ORDER BY weekday ASC
                """,
                (classroom_id, subject),
            ).fetchall()
            exc_rows = conn.execute(
                """
                SELECT exception_id, classroom_id, subject, exception_date, lessons_count, reason
                FROM classroom_schedule_exceptions
                WHERE classroom_id = ? AND subject = ?
                ORDER BY exception_date ASC
                """,
                (classroom_id, subject),
            ).fetchall()
            valid_from = rows[0]["valid_from"] if rows else None
            valid_until = rows[0]["valid_until"] if rows else None
            return {
                "classroom_id": classroom_id,
                "subject": subject,
                "valid_from": valid_from,
                "valid_until": valid_until,
                "weekdays": [
                    {
                        "schedule_id": r["schedule_id"],
                        "weekday": r["weekday"],
                        "lessons_count": r["lessons_count"],
                    }
                    for r in rows
                ],
                "exceptions": [
                    {
                        "exception_id": e["exception_id"],
                        "exception_date": e["exception_date"],
                        "lessons_count": e["lessons_count"],
                        "reason": e["reason"] or "",
                    }
                    for e in exc_rows
                ],
            }
        finally:
            conn.close()

    def save_schedule(
        self,
        classroom_id: int,
        subject: str,
        weekdays: List[Dict[str, Any]],
        valid_from: Optional[str] = None,
        valid_until: Optional[str] = None,
    ) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            for item in weekdays:
                cursor.execute(
                    """
                    INSERT INTO classroom_schedules (classroom_id, subject, weekday, lessons_count, valid_from, valid_until, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(classroom_id, subject, weekday) DO UPDATE SET
                        lessons_count = excluded.lessons_count,
                        valid_from = excluded.valid_from,
                        valid_until = excluded.valid_until,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (classroom_id, subject, int(item["weekday"]), int(item["lessons_count"]), valid_from, valid_until),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_schedule(classroom_id, subject)

    def upsert_exception(
        self,
        classroom_id: int,
        subject: str,
        exception_date: str,
        lessons_count: int,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO classroom_schedule_exceptions (classroom_id, subject, exception_date, lessons_count, reason)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(classroom_id, subject, exception_date) DO UPDATE SET
                    lessons_count = excluded.lessons_count,
                    reason = excluded.reason
                """,
                (classroom_id, subject, exception_date, int(lessons_count), reason or ""),
            )
            conn.commit()
            row = cursor.execute(
                """
                SELECT exception_id, classroom_id, subject, exception_date, lessons_count, reason
                FROM classroom_schedule_exceptions
                WHERE classroom_id = ? AND subject = ? AND exception_date = ?
                """,
                (classroom_id, subject, exception_date),
            ).fetchone()
            return {
                "exception_id": row["exception_id"],
                "classroom_id": row["classroom_id"],
                "subject": row["subject"],
                "exception_date": row["exception_date"],
                "lessons_count": row["lessons_count"],
                "reason": row["reason"] or "",
            }
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def delete_exception(self, exception_id: int) -> bool:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM classroom_schedule_exceptions WHERE exception_id = ?", (exception_id,))
            deleted = cursor.rowcount > 0
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class AuthCredentialRepository:
    """Repositório de credenciais com hash PBKDF2-HMAC-SHA256."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def upsert(
        self,
        *,
        email: str,
        role: str,
        password_hash: str,
        display_name: str,
        entity_id: Optional[int] = None,
        active: bool = True,
    ) -> None:
        conn = self.db_manager.get_connection()
        try:
            conn.execute(
                """
                INSERT INTO auth_credentials (email, role, password_hash, display_name, entity_id, active)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(email) DO UPDATE SET
                    role = excluded.role,
                    password_hash = excluded.password_hash,
                    display_name = excluded.display_name,
                    entity_id = excluded.entity_id,
                    active = excluded.active
                """,
                (email.strip().lower(), role.upper(), password_hash, display_name, entity_id, 1 if active else 0),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def find_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            row = conn.execute(
                """
                SELECT credential_id, email, role, password_hash, display_name, entity_id, active
                FROM auth_credentials
                WHERE LOWER(email) = LOWER(?)
                """,
                (email.strip(),),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def find_first_by_role(self, role: str) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            row = conn.execute(
                """
                SELECT credential_id, email, role, password_hash, display_name, entity_id, active
                FROM auth_credentials
                WHERE role = ? AND active = 1
                ORDER BY credential_id ASC
                LIMIT 1
                """,
                (role.upper(),),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


class AnnouncementRepository:
    """Repositório de Avisos e Comunicados."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def save(self, announcement_data: Dict[str, Any]) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()

            announcement_id = announcement_data.get("id") or announcement_data.get("announcement_id")
            title = announcement_data.get("title", "")
            content = announcement_data.get("content", "")
            category = announcement_data.get("category", "GENERAL")
            sender_role = announcement_data.get("sender_role", "PROFESSOR")
            sender_name = announcement_data.get("sender_name", "")
            sender = announcement_data.get("sender", "")
            target_type = announcement_data.get("target_type", "CLASSROOM")
            classroom_id = announcement_data.get("classroom_id")
            student_id = announcement_data.get("student_id")
            subject = announcement_data.get("subject")
            tags = announcement_data.get("tags")
            if isinstance(tags, (list, dict)):
                tags_str = json.dumps(tags, ensure_ascii=False)
            else:
                tags_str = tags or "[]"
            date_published = announcement_data.get("date_published", datetime.now().strftime("%Y-%m-%d"))
            is_read = 1 if announcement_data.get("is_read") else 0
            read_at = announcement_data.get("read_at")

            if announcement_id:
                cursor.execute("""
                    UPDATE announcements
                    SET title = ?, content = ?, category = ?, sender_role = ?, sender_name = ?, sender = ?,
                        target_type = ?, classroom_id = ?, student_id = ?, subject = ?, tags = ?,
                        date_published = ?, is_read = ?, read_at = ?
                    WHERE announcement_id = ?
                """, (title, content, category, sender_role, sender_name, sender, target_type,
                      classroom_id, student_id, subject, tags_str, date_published, is_read, read_at, announcement_id))
            else:
                cursor.execute("""
                    INSERT INTO announcements (
                        title, content, category, sender_role, sender_name, sender,
                        target_type, classroom_id, student_id, subject, tags,
                        date_published, is_read, read_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (title, content, category, sender_role, sender_name, sender, target_type,
                      classroom_id, student_id, subject, tags_str, date_published, is_read, read_at))
                announcement_id = cursor.lastrowid

            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.find_by_id(announcement_id)

    def find_by_id(self, announcement_id: int) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT a.announcement_id, a.title, a.content, a.category, a.sender_role, a.sender_name, a.sender,
                       a.target_type, a.classroom_id, a.student_id, a.subject, a.tags, a.date_published,
                       a.is_read, a.read_at, a.created_at,
                       s.name as student_name, s.registration as student_registration,
                       c.year || ' ' || c.identifier as classroom_name
                FROM announcements a
                LEFT JOIN students s ON a.student_id = s.student_id
                LEFT JOIN classrooms c ON a.classroom_id = c.classroom_id
                WHERE a.announcement_id = ?
            """, (announcement_id,))
            row = cursor.fetchone()
            if not row:
                return None
            return self._row_to_dict(row)
        finally:
            conn.close()

    def list_all(self, classroom_id: Optional[int] = None, student_id: Optional[int] = None) -> List[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()

            query = """
                SELECT a.announcement_id, a.title, a.content, a.category, a.sender_role, a.sender_name, a.sender,
                       a.target_type, a.classroom_id, a.student_id, a.subject, a.tags, a.date_published,
                       a.is_read, a.read_at, a.created_at,
                       s.name as student_name, s.registration as student_registration,
                       c.year || ' ' || c.identifier as classroom_name
                FROM announcements a
                LEFT JOIN students s ON a.student_id = s.student_id
                LEFT JOIN classrooms c ON a.classroom_id = c.classroom_id
            """
            params = []
            conditions = []
            if classroom_id is not None and student_id is not None:
                conditions.append("(a.target_type = 'ALL' OR (a.target_type = 'CLASSROOM' AND a.classroom_id = ?) OR (a.target_type = 'STUDENT' AND a.student_id = ?))")
                params.extend([classroom_id, student_id])
            elif classroom_id is not None:
                conditions.append("(a.target_type = 'ALL' OR a.classroom_id = ?)")
                params.append(classroom_id)
            elif student_id is not None:
                conditions.append("(a.target_type = 'ALL' OR a.student_id = ?)")
                params.append(student_id)

            if conditions:
                query += " WHERE " + " AND ".join(conditions)

            query += " ORDER BY a.date_published DESC, a.title COLLATE NOCASE ASC, a.announcement_id DESC"
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [self._row_to_dict(r) for r in rows]
        finally:
            conn.close()

    def mark_as_read(self, announcement_id: int) -> bool:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute("""
                UPDATE announcements
                SET is_read = 1, read_at = ?
                WHERE announcement_id = ?
            """, (now_str, announcement_id))
            affected = cursor.rowcount > 0
            conn.commit()
            return affected
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def delete(self, announcement_id: int) -> bool:
        """Exclui um aviso por ID."""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM announcements WHERE announcement_id = ?", (announcement_id,))
            deleted = cursor.rowcount > 0
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _row_to_dict(self, row) -> Dict[str, Any]:
        tags_raw = row['tags']
        tags_parsed = []
        if tags_raw:
            try:
                tags_parsed = json.loads(tags_raw)
            except Exception:
                tags_parsed = []
        return {
            "id": row['announcement_id'],
            "announcement_id": row['announcement_id'],
            "title": row['title'],
            "content": row['content'],
            "category": row['category'],
            "sender_role": row['sender_role'],
            "sender_name": row['sender_name'],
            "sender": row['sender'],
            "target_type": row['target_type'],
            "classroom_id": row['classroom_id'],
            "student_id": row['student_id'],
            "student_name": row['student_name'],
            "student_registration": row['student_registration'],
            "classroom_name": row['classroom_name'],
            "subject": row['subject'],
            "tags": tags_parsed,
            "date_published": row['date_published'],
            "is_read": bool(row['is_read']),
            "read_at": row['read_at'],
            "created_at": row['created_at']
        }


# =============================================
# REPOSITÓRIOS: SECRETARIA, RECURSOS HUMANOS E LAUDOS
# =============================================

_INCLUSIVE_TABLES = {
    RegistrationKind.ALUNO.value: (
        "student_id",
        "student_disabilities",
        "student_mobility_aids",
        "student_accessibility_resources",
    ),
    RegistrationKind.FUNCIONARIO.value: (
        "employee_id",
        "employee_disabilities",
        "employee_mobility_aids",
        "employee_accessibility_resources",
    ),
}


def _sync_inclusive_subrecords(
    cursor: sqlite3.Cursor,
    owner_kind: str,
    owner_id: int,
    disabilities: List[Any],
    mobility_aids: List[Any],
    accessibility_resources: List[Any],
) -> None:
    """Substitui atomicamente listas de deficiência, locomoção e acessibilidade."""
    owner_col, dis_tbl, mob_tbl, acc_tbl = _INCLUSIVE_TABLES[owner_kind]

    cursor.execute(f"DELETE FROM {dis_tbl} WHERE {owner_col} = ?", (owner_id,))
    for item in disabilities:
        cursor.execute(
            f"INSERT INTO {dis_tbl} ({owner_col}, category, suboption, details) VALUES (?, ?, ?, ?)",
            (owner_id, item.category.value, item.suboption, item.details),
        )

    cursor.execute(f"DELETE FROM {mob_tbl} WHERE {owner_col} = ?", (owner_id,))
    for aid in mobility_aids:
        cursor.execute(
            f"INSERT INTO {mob_tbl} ({owner_col}, aid_type, limb_location) VALUES (?, ?, ?)",
            (owner_id, aid.aid_type.value, aid.limb_location),
        )

    cursor.execute(f"DELETE FROM {acc_tbl} WHERE {owner_col} = ?", (owner_id,))
    for res in accessibility_resources:
        cursor.execute(
            f"INSERT INTO {acc_tbl} ({owner_col}, resource_type, details) VALUES (?, ?, ?)",
            (owner_id, res.resource_type.value, res.details),
        )


_BLOOD_TYPES_OLD = "'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'"
_BLOOD_TYPES_NEW = _BLOOD_TYPES_OLD + ", 'NAO_INFORMADO'"


def _allow_unknown_blood_type(conn: sqlite3.Connection) -> None:
    """
    FE-21 (migração idempotente): o tipo sanguíneo ganha a opção "Não sabe informar"
    (`NAO_INFORMADO`). Mudar um CHECK no SQLite exige recriar a tabela; segue o procedimento
    oficial (chaves estrangeiras desligadas, tabela nova, cópia, troca de nome, índices recriados
    e `foreign_key_check`), tudo numa transação.
    """
    targets = []
    for table in ("student_profiles", "employees"):
        row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        if row and _BLOOD_TYPES_OLD in row[0] and "NAO_INFORMADO" not in row[0]:
            targets.append((table, row[0]))
    if not targets:
        return
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.execute("BEGIN")
        for table, create_sql in targets:
            indexes = [
                r[0]
                for r in conn.execute(
                    "SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name=? AND sql IS NOT NULL", (table,)
                )
            ]
            new_table = f"{table}__fe21"
            new_sql = create_sql.replace(_BLOOD_TYPES_OLD, _BLOOD_TYPES_NEW, 1)
            new_sql = re.sub(rf"^CREATE TABLE\s+(IF NOT EXISTS\s+)?\"?{table}\"?", f"CREATE TABLE {new_table}", new_sql, count=1)
            columns = ", ".join(f'"{r[1]}"' for r in conn.execute(f"PRAGMA table_info({table})"))
            conn.execute(new_sql)
            conn.execute(f"INSERT INTO {new_table} ({columns}) SELECT {columns} FROM {table}")
            conn.execute(f"DROP TABLE {table}")
            conn.execute(f"ALTER TABLE {new_table} RENAME TO {table}")
            for index_sql in indexes:
                conn.execute(index_sql)
        problems = conn.execute("PRAGMA foreign_key_check").fetchall()
        if problems:
            raise sqlite3.IntegrityError(f"Migração FE-21 encontrou chaves estrangeiras inválidas: {problems[:3]}")
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def _merge_duplicate_legal_guardians(cursor: sqlite3.Cursor) -> int:
    """
    BE-22 (migração idempotente): quando o "responsável legal" é a mesma pessoa (mesmo CPF) que a
    mãe ou o pai, mantém um só registro (o da mãe/pai) marcado com `is_legal_guardian = 1`.
    Devolve quantas duplicatas foram removidas.
    """
    cursor.execute(
        "UPDATE student_guardians SET is_legal_guardian = 1 "
        "WHERE guardian_role = 'RESPONSAVEL_LEGAL' AND is_legal_guardian = 0"
    )
    duplicates = cursor.execute(
        """
        SELECT legal.guardian_id AS legal_id, legal.parent_id AS legal_parent_id, fam.guardian_id AS fam_id
        FROM student_guardians legal
        JOIN student_guardians fam
          ON fam.student_id = legal.student_id
         AND fam.guardian_role IN ('MAE', 'PAI')
         AND fam.cpf IS NOT NULL AND fam.cpf = legal.cpf
        WHERE legal.guardian_role = 'RESPONSAVEL_LEGAL'
        """
    ).fetchall()
    for dup in duplicates:
        cursor.execute(
            "UPDATE student_guardians SET is_legal_guardian = 1, parent_id = COALESCE(parent_id, ?) "
            "WHERE guardian_id = ?",
            (dup["legal_parent_id"], dup["fam_id"]),
        )
        cursor.execute("DELETE FROM student_guardians WHERE guardian_id = ?", (dup["legal_id"],))
    return len(duplicates)


def _load_inclusive_subrecords(
    cursor: sqlite3.Cursor,
    owner_kind: str,
    owner_id: int,
) -> Dict[str, List[Dict[str, Any]]]:
    """Carrega listas de deficiência, locomoção e acessibilidade de um aluno ou funcionário."""
    owner_col, dis_tbl, mob_tbl, acc_tbl = _INCLUSIVE_TABLES[owner_kind]

    dis_rows = cursor.execute(
        f"SELECT category, suboption, details FROM {dis_tbl} WHERE {owner_col} = ? ORDER BY disability_id",
        (owner_id,),
    ).fetchall()
    mob_rows = cursor.execute(
        f"SELECT aid_type, limb_location FROM {mob_tbl} WHERE {owner_col} = ? ORDER BY mobility_id",
        (owner_id,),
    ).fetchall()
    acc_rows = cursor.execute(
        f"SELECT resource_type, details FROM {acc_tbl} WHERE {owner_col} = ? ORDER BY resource_id",
        (owner_id,),
    ).fetchall()

    return {
        "disabilities": [
            {"category": r["category"], "suboption": r["suboption"], "details": r["details"]}
            for r in dis_rows
        ],
        "mobility_aids": [
            {"aid_type": r["aid_type"], "limb_location": r["limb_location"]}
            for r in mob_rows
        ],
        "accessibility_resources": [
            {"resource_type": r["resource_type"], "details": r["details"]}
            for r in acc_rows
        ],
    }


def load_student_disabilities_map(
    db_manager: DatabaseManager,
    student_ids: List[int],
) -> Dict[int, List[Dict[str, Any]]]:
    """Carrega em lote as condições de deficiência de uma lista de estudantes."""
    clean_ids = sorted({int(sid) for sid in student_ids if sid is not None})
    if not clean_ids:
        return {}
    placeholders = ",".join("?" for _ in clean_ids)
    conn = db_manager.get_connection()
    try:
        rows = conn.execute(
            f"""
            SELECT student_id, category, suboption, details
            FROM student_disabilities
            WHERE student_id IN ({placeholders})
            ORDER BY disability_id
            """,
            clean_ids,
        ).fetchall()
    finally:
        conn.close()

    mapping: Dict[int, List[Dict[str, Any]]] = {sid: [] for sid in clean_ids}
    for row in rows:
        mapping[int(row["student_id"])].append(
            {
                "category": row["category"],
                "suboption": row["suboption"],
                "details": row["details"],
            }
        )
    return mapping


def normalize_search_text(value: Any) -> str:
    """Texto para busca: sem acentos, minúsculo e com espaços simples (BE-33)."""
    if value is None:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(value))
    without_marks = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(without_marks.casefold().split())


def _escape_like(term: str) -> str:
    """Escapa os curingas do LIKE (% e _) usando "!" como caractere de escape."""
    return term.replace("!", "!!").replace("%", "!%").replace("_", "!_")


def build_text_search_clause(q: str, text_columns: tuple, cpf_column: Optional[str] = None) -> tuple:
    """Cláusula de busca por trecho, tolerante a acento e maiúsculas, e por CPF sem máscara."""
    like = f"%{_escape_like(normalize_search_text(q))}%"
    parts = [f"traces_norm({col}) LIKE ? ESCAPE '!'" for col in text_columns]
    params: List[Any] = [like] * len(text_columns)
    digits = re.sub(r"\D", "", q)
    if digits and cpf_column:
        parts.append(f"{cpf_column} LIKE ?")
        params.append(f"%{digits}%")
    return "(" + " OR ".join(parts) + ")", params


def _build_text_or_cpf_clause(
    q: str,
    text_columns: tuple,
    cpf_column: str,
) -> tuple:
    """Monta cláusula LIKE buscando por texto normal e também por CPF sem máscara."""
    return build_text_search_clause(q, text_columns, cpf_column)


def _load_medical_reports_for_owner(
    cursor: sqlite3.Cursor,
    owner_kind: str,
    owner_id: int,
) -> List[Dict[str, Any]]:
    """Carrega metadados de laudos/atestados médicos vinculados ao proprietário."""
    rows = cursor.execute(
        """
        SELECT report_id, owner_kind, owner_id, file_name, mime_type, file_size, sha256, uploaded_at
        FROM medical_reports
        WHERE owner_kind = ? AND owner_id = ?
        ORDER BY report_id DESC
        """,
        (owner_kind, owner_id),
    ).fetchall()
    return [
        {
            "id": r["report_id"],
            "report_id": r["report_id"],
            "owner_kind": r["owner_kind"],
            "owner_id": r["owner_id"],
            "file_name": r["file_name"],
            "mime_type": r["mime_type"],
            "file_size": r["file_size"],
            "sha256": r["sha256"],
            "uploaded_at": r["uploaded_at"],
        }
        for r in rows
    ]


class SecretaryStudentRepository:
    """Repositório completo da Secretaria para estudantes, inclusão e responsáveis."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def _sync_guardians(self, cursor: sqlite3.Cursor, student_id: int, guardians: List[Any]) -> None:
        cursor.execute("DELETE FROM student_guardians WHERE student_id = ?", (student_id,))
        for g in guardians:
            linked_parent_id = g.parent_id
            if linked_parent_id is None and g.cpf:
                row = cursor.execute(
                    "SELECT parent_id FROM parents WHERE cpf = ?",
                    (g.cpf,),
                ).fetchone()
                if row:
                    linked_parent_id = row["parent_id"]
                    if g.phone or g.email:
                        cursor.execute(
                            "UPDATE parents SET phone = COALESCE(?, phone), email = COALESCE(?, email) WHERE parent_id = ?",
                            (g.phone, g.email, linked_parent_id),
                        )
                elif g.is_legal_guardian:
                    # BE-24: Sincroniza automaticamente o responsável legal com o Portal dos Pais
                    parent_email = g.email or f"responsavel.{g.cpf}@familia.traces.local"
                    existing_by_email = cursor.execute(
                        "SELECT parent_id FROM parents WHERE email = ?",
                        (parent_email,),
                    ).fetchone()
                    if existing_by_email:
                        linked_parent_id = existing_by_email["parent_id"]
                    else:
                        cursor.execute(
                            "INSERT INTO parents (name, email, cpf, phone) VALUES (?, ?, ?, ?)",
                            (g.name, parent_email, g.cpf, g.phone),
                        )
                        linked_parent_id = cursor.lastrowid
            cursor.execute(
                """
                INSERT INTO student_guardians (
                    student_id, guardian_role, name, cpf, phone, email, has_disability, disability_details,
                    parent_id, is_legal_guardian
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    student_id,
                    g.role.value,
                    g.name,
                    g.cpf,
                    g.phone,
                    g.email,
                    1 if g.has_disability else 0,
                    g.disability_details,
                    linked_parent_id,
                    1 if g.is_legal_guardian else 0,
                ),
            )
            if linked_parent_id is not None and g.is_legal_guardian:
                cursor.execute(
                    """
                    INSERT OR IGNORE INTO student_parent (student_id, parent_id, relationship_type)
                    VALUES (?, ?, 'Responsável Legal')
                    """,
                    (student_id, linked_parent_id),
                )

    def _upsert_enrollment(
        self,
        cursor: sqlite3.Cursor,
        student_id: int,
        classroom_id: int,
        academic_year: int,
    ) -> None:
        # BE-25: Transferência de turma no mesmo ano letivo grava status 'TRANSFERRED'
        cursor.execute(
            """
            UPDATE classroom_enrollments
            SET status = 'TRANSFERRED'
            WHERE student_id = ? AND academic_year = ? AND classroom_id <> ? AND status = 'ACTIVE'
            """,
            (student_id, academic_year, classroom_id),
        )
        cursor.execute(
            """
            INSERT INTO classroom_enrollments (student_id, classroom_id, academic_year, status)
            VALUES (?, ?, ?, 'ACTIVE')
            ON CONFLICT(student_id, classroom_id, academic_year)
            DO UPDATE SET status = 'ACTIVE'
            """,
            (student_id, classroom_id, academic_year),
        )

    def create(self, dossier: StudentDossier, reg_service: Optional[Any] = None) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            conn.isolation_level = None
            conn.execute("BEGIN IMMEDIATE")
            cursor = conn.cursor()
            if reg_service is not None:
                dossier.registration = reg_service.allocate_registration_in_cursor(
                    cursor, RegistrationKind.ALUNO
                )
            email_val = dossier.email if dossier.email else None
            phone_val = dossier.phone if dossier.phone else None
            ec = dossier.emergency_contact
            cursor.execute(
                "INSERT INTO students (name, registration, email, phone, active) VALUES (?, ?, ?, ?, ?)",
                (dossier.name, dossier.registration, email_val, phone_val, 1 if dossier.active else 0),
            )
            student_id = cursor.lastrowid

            cursor.execute(
                """
                INSERT INTO student_profiles (
                    student_id, social_name, cpf, phone, birth_date, nationality, birthplace, blood_type,
                    has_food_allergy, food_allergy_details, has_learning_need,
                    learning_needs_json, learning_need_other,
                    street, number, neighborhood, cep, city, state, complement,
                    emergency_contact_name, emergency_contact_phone, emergency_contact_relationship
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    student_id,
                    dossier.social_name,
                    dossier.cpf,
                    phone_val,
                    dossier.birth_date,
                    dossier.nationality,
                    dossier.birthplace,
                    dossier.blood_type.value,
                    1 if dossier.has_food_allergy else 0,
                    dossier.food_allergy_details,
                    1 if dossier.has_learning_need else 0,
                    json.dumps(dossier.learning_needs, ensure_ascii=False),
                    dossier.learning_need_other,
                    dossier.address.street,
                    dossier.address.number,
                    dossier.address.neighborhood,
                    dossier.address.cep,
                    dossier.address.city,
                    dossier.address.state,
                    dossier.address.complement,
                    ec.name if ec else None,
                    ec.phone if ec else None,
                    ec.relationship if ec else None,
                ),
            )
            cursor.execute(
                """
                INSERT INTO student_learning_needs (
                    student_id, has_learning_need, learning_needs_json, learning_need_other, updated_at
                ) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(student_id) DO UPDATE SET
                    has_learning_need = excluded.has_learning_need,
                    learning_needs_json = excluded.learning_needs_json,
                    learning_need_other = excluded.learning_need_other,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    student_id,
                    1 if dossier.has_learning_need else 0,
                    json.dumps(dossier.learning_needs, ensure_ascii=False),
                    dossier.learning_need_other,
                ),
            )

            _sync_inclusive_subrecords(
                cursor,
                RegistrationKind.ALUNO.value,
                student_id,
                dossier.disabilities,
                dossier.mobility_aids,
                dossier.accessibility_resources,
            )
            self._sync_guardians(cursor, student_id, dossier.guardians)

            if dossier.classroom_id is not None:
                year = dossier.academic_year or date.today().year
                self._upsert_enrollment(cursor, student_id, dossier.classroom_id, year)

            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            raise
        finally:
            conn.close()

        result = self.find_by_id(student_id)
        assert result is not None
        return result

    def update(self, student_id: int, dossier: StudentDossier) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            exists = cursor.execute(
                "SELECT student_id FROM students WHERE student_id = ?",
                (student_id,),
            ).fetchone()
            if not exists:
                return None

            email_val = dossier.email if dossier.email else None
            phone_val = dossier.phone if dossier.phone else None
            ec = dossier.emergency_contact
            # Matrícula (registration) permanece imutável para acompanhar toda a vida escolar
            cursor.execute(
                "UPDATE students SET name = ?, email = ?, phone = ?, active = ? WHERE student_id = ?",
                (dossier.name, email_val, phone_val, 1 if dossier.active else 0, student_id),
            )
            cursor.execute(
                """
                INSERT INTO student_profiles (
                    student_id, social_name, cpf, phone, birth_date, nationality, birthplace, blood_type,
                    has_food_allergy, food_allergy_details, has_learning_need,
                    learning_needs_json, learning_need_other,
                    street, number, neighborhood, cep, city, state, complement,
                    emergency_contact_name, emergency_contact_phone, emergency_contact_relationship, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(student_id) DO UPDATE SET
                    social_name = excluded.social_name,
                    cpf = excluded.cpf,
                    phone = excluded.phone,
                    birth_date = excluded.birth_date,
                    nationality = excluded.nationality,
                    birthplace = excluded.birthplace,
                    blood_type = excluded.blood_type,
                    has_food_allergy = excluded.has_food_allergy,
                    food_allergy_details = excluded.food_allergy_details,
                    has_learning_need = excluded.has_learning_need,
                    learning_needs_json = excluded.learning_needs_json,
                    learning_need_other = excluded.learning_need_other,
                    street = excluded.street,
                    number = excluded.number,
                    neighborhood = excluded.neighborhood,
                    cep = excluded.cep,
                    city = excluded.city,
                    state = excluded.state,
                    complement = excluded.complement,
                    emergency_contact_name = excluded.emergency_contact_name,
                    emergency_contact_phone = excluded.emergency_contact_phone,
                    emergency_contact_relationship = excluded.emergency_contact_relationship,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    student_id,
                    dossier.social_name,
                    dossier.cpf,
                    phone_val,
                    dossier.birth_date,
                    dossier.nationality,
                    dossier.birthplace,
                    dossier.blood_type.value,
                    1 if dossier.has_food_allergy else 0,
                    dossier.food_allergy_details,
                    1 if dossier.has_learning_need else 0,
                    json.dumps(dossier.learning_needs, ensure_ascii=False),
                    dossier.learning_need_other,
                    dossier.address.street,
                    dossier.address.number,
                    dossier.address.neighborhood,
                    dossier.address.cep,
                    dossier.address.city,
                    dossier.address.state,
                    dossier.address.complement,
                    ec.name if ec else None,
                    ec.phone if ec else None,
                    ec.relationship if ec else None,
                ),
            )
            cursor.execute(
                """
                INSERT INTO student_learning_needs (
                    student_id, has_learning_need, learning_needs_json, learning_need_other, updated_at
                ) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(student_id) DO UPDATE SET
                    has_learning_need = excluded.has_learning_need,
                    learning_needs_json = excluded.learning_needs_json,
                    learning_need_other = excluded.learning_need_other,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    student_id,
                    1 if dossier.has_learning_need else 0,
                    json.dumps(dossier.learning_needs, ensure_ascii=False),
                    dossier.learning_need_other,
                ),
            )

            _sync_inclusive_subrecords(
                cursor,
                RegistrationKind.ALUNO.value,
                student_id,
                dossier.disabilities,
                dossier.mobility_aids,
                dossier.accessibility_resources,
            )
            self._sync_guardians(cursor, student_id, dossier.guardians)

            if dossier.classroom_id is not None:
                year = dossier.academic_year or date.today().year
                self._upsert_enrollment(cursor, student_id, dossier.classroom_id, year)

            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        return self.find_by_id(student_id)

    def enroll(self, student_id: int, classroom_id: int, academic_year: int) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            if not cursor.execute("SELECT 1 FROM students WHERE student_id = ?", (student_id,)).fetchone():
                return None
            if not cursor.execute("SELECT 1 FROM classrooms WHERE classroom_id = ?", (classroom_id,)).fetchone():
                raise LookupError("Turma não encontrada.")
            self._upsert_enrollment(cursor, student_id, classroom_id, academic_year)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.find_by_id(student_id)

    def _hydrate_student(self, cursor: sqlite3.Cursor, row: sqlite3.Row) -> Dict[str, Any]:
        sid = row["student_id"]
        sub = _load_inclusive_subrecords(cursor, RegistrationKind.ALUNO.value, sid)
        guardians_rows = cursor.execute(
            """
            SELECT guardian_role, name, cpf, phone, email, has_disability, disability_details, parent_id,
                   is_legal_guardian
            FROM student_guardians
            WHERE student_id = ?
            ORDER BY guardian_id
            """,
            (sid,),
        ).fetchall()
        enrollment_row = cursor.execute(
            """
            SELECT ce.classroom_id, ce.academic_year, ce.status,
                   c.year AS classroom_year, c.identifier, c.shift, c.education_level
            FROM classroom_enrollments ce
            JOIN classrooms c ON c.classroom_id = ce.classroom_id
            WHERE ce.student_id = ? AND ce.status = 'ACTIVE'
            ORDER BY ce.academic_year DESC, ce.enrollment_id DESC
            LIMIT 1
            """,
            (sid,),
        ).fetchone()
        reports = _load_medical_reports_for_owner(cursor, RegistrationKind.ALUNO.value, sid)

        learning_needs: List[str] = []
        if row["learning_needs_json"]:
            try:
                learning_needs = json.loads(row["learning_needs_json"])
            except Exception:
                learning_needs = []

        address = None
        if row["street"] is not None:
            address = {
                "street": row["street"],
                "number": row["number"],
                "neighborhood": row["neighborhood"],
                "cep": row["cep"],
                "city": row["city"],
                "state": row["state"],
                "complement": row["complement"],
            }

        enrollment = None
        if enrollment_row:
            enrollment = {
                "classroom_id": enrollment_row["classroom_id"],
                "academic_year": enrollment_row["academic_year"],
                "status": enrollment_row["status"],
                "year": enrollment_row["classroom_year"],
                "identifier": enrollment_row["identifier"],
                "shift": enrollment_row["shift"],
                "education_level": enrollment_row["education_level"],
                "label": classroom_label(enrollment_row["classroom_year"], enrollment_row["identifier"], enrollment_row["shift"]),
            }

        emergency_contact = None
        if row["emergency_contact_name"] or row["emergency_contact_phone"]:
            emergency_contact = {
                "name": row["emergency_contact_name"] or "",
                "phone": row["emergency_contact_phone"] or "",
                "relationship": row["emergency_contact_relationship"] or "",
            }

        return {
            "id": sid,
            "student_id": sid,
            "name": row["name"],
            "social_name": row["social_name"],
            "cpf": row["cpf"],
            "registration": row["registration"],
            "email": row["email"] or "",
            "phone": row["student_phone"] or "",
            "emergency_contact": emergency_contact,
            "active": bool(row["active"]),
            "birth_date": row["birth_date"],
            "nationality": row["nationality"],
            "birthplace": row["birthplace"],
            "blood_type": row["blood_type"],
            "has_food_allergy": bool(row["has_food_allergy"]) if row["has_food_allergy"] is not None else False,
            "food_allergy_details": row["food_allergy_details"],
            "has_learning_need": bool(row["has_learning_need"]) if row["has_learning_need"] is not None else False,
            "learning_needs": learning_needs,
            "learning_need_other": row["learning_need_other"],
            "address": address,
            "disabilities": sub["disabilities"],
            "mobility_aids": sub["mobility_aids"],
            "accessibility_resources": sub["accessibility_resources"],
            "guardians": [
                {
                    "role": g["guardian_role"],
                    "name": g["name"],
                    "cpf": g["cpf"],
                    "phone": g["phone"] or "",
                    "email": g["email"] or "",
                    "has_disability": bool(g["has_disability"]),
                    "disability_details": g["disability_details"],
                    "parent_id": g["parent_id"],
                    "is_legal_guardian": bool(g["is_legal_guardian"]),
                }
                for g in guardians_rows
            ],
            "current_enrollment": enrollment,
            "medical_reports": reports,
            "created_at": row["created_at"],
        }

    def find_by_id(self, student_id: int) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            row = cursor.execute(
                """
                SELECT s.student_id, s.name, s.registration, s.email,
                       COALESCE(NULLIF(sp.phone, ''), s.phone) AS student_phone,
                       s.active, s.created_at,
                       sp.social_name, sp.cpf, sp.birth_date, sp.nationality, sp.birthplace, sp.blood_type,
                       sp.has_food_allergy, sp.food_allergy_details,
                       COALESCE(sln.has_learning_need, sp.has_learning_need, 0) AS has_learning_need,
                       COALESCE(sln.learning_needs_json, sp.learning_needs_json, '[]') AS learning_needs_json,
                       COALESCE(sln.learning_need_other, sp.learning_need_other) AS learning_need_other,
                       sp.street, sp.number, sp.neighborhood, sp.cep, sp.city, sp.state, sp.complement,
                       sp.emergency_contact_name, sp.emergency_contact_phone, sp.emergency_contact_relationship
                FROM students s
                LEFT JOIN student_profiles sp ON sp.student_id = s.student_id
                LEFT JOIN student_learning_needs sln ON sln.student_id = s.student_id
                WHERE s.student_id = ?
                """,
                (student_id,),
            ).fetchone()
            if not row:
                return None
            return self._hydrate_student(cursor, row)
        finally:
            conn.close()

    def list_all(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        filters = filters or {}
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            query = """
                SELECT DISTINCT s.student_id, s.name, s.registration, s.email,
                       COALESCE(NULLIF(sp.phone, ''), s.phone) AS student_phone,
                       s.active, s.created_at,
                       sp.social_name, sp.cpf, sp.birth_date, sp.nationality, sp.birthplace, sp.blood_type,
                       sp.has_food_allergy, sp.food_allergy_details,
                       COALESCE(sln.has_learning_need, sp.has_learning_need, 0) AS has_learning_need,
                       COALESCE(sln.learning_needs_json, sp.learning_needs_json, '[]') AS learning_needs_json,
                       COALESCE(sln.learning_need_other, sp.learning_need_other) AS learning_need_other,
                       sp.street, sp.number, sp.neighborhood, sp.cep, sp.city, sp.state, sp.complement,
                       sp.emergency_contact_name, sp.emergency_contact_phone, sp.emergency_contact_relationship
                FROM students s
                LEFT JOIN student_profiles sp ON sp.student_id = s.student_id
                LEFT JOIN student_learning_needs sln ON sln.student_id = s.student_id
                LEFT JOIN classroom_enrollments ce ON ce.student_id = s.student_id AND ce.status = 'ACTIVE'
                LEFT JOIN student_disabilities sd ON sd.student_id = s.student_id
                LEFT JOIN student_accessibility_resources sa ON sa.student_id = s.student_id
            """
            clauses: List[str] = []
            params: List[Any] = []

            q = (filters.get("q") or "").strip()
            if q:
                clause, q_params = _build_text_or_cpf_clause(
                    q,
                    ("s.name", "COALESCE(sp.social_name, '')", "s.registration"),
                    "COALESCE(sp.cpf, '')",
                )
                clauses.append(clause)
                params.extend(q_params)
            if filters.get("classroom_id") is not None:
                clauses.append("ce.classroom_id = ?")
                params.append(int(filters["classroom_id"]))
            if filters.get("disability_category"):
                clauses.append("sd.category = ?")
                params.append(str(filters["disability_category"]).strip().upper())
            if filters.get("accessibility_resource"):
                clauses.append("sa.resource_type = ?")
                params.append(str(filters["accessibility_resource"]).strip().upper())
            if filters.get("active") is not None:
                clauses.append("s.active = ?")
                params.append(1 if filters["active"] else 0)

            if clauses:
                query += " WHERE " + " AND ".join(clauses)
            query += " ORDER BY s.name COLLATE NOCASE ASC, s.student_id DESC"

            rows = cursor.execute(query, params).fetchall()
            return self._hydrate_students_batch(cursor, rows)
        finally:
            conn.close()

    def _hydrate_students_batch(
        self, cursor: sqlite3.Cursor, rows: List[sqlite3.Row]
    ) -> List[Dict[str, Any]]:
        """BE-28: Hidrata lista de estudantes em lote (WHERE IN) eliminando consultas N+1."""
        if not rows:
            return []
        ids = [int(r["student_id"]) for r in rows]
        placeholders = ",".join("?" for _ in ids)

        dis_map: Dict[int, List[Dict[str, Any]]] = {sid: [] for sid in ids}
        for r in cursor.execute(
            f"SELECT student_id, category, suboption, details FROM student_disabilities WHERE student_id IN ({placeholders}) ORDER BY disability_id",
            ids,
        ).fetchall():
            dis_map[int(r["student_id"])].append(
                {"category": r["category"], "suboption": r["suboption"], "details": r["details"]}
            )

        mob_map: Dict[int, List[Dict[str, Any]]] = {sid: [] for sid in ids}
        for r in cursor.execute(
            f"SELECT student_id, aid_type, limb_location FROM student_mobility_aids WHERE student_id IN ({placeholders}) ORDER BY mobility_id",
            ids,
        ).fetchall():
            mob_map[int(r["student_id"])].append(
                {"aid_type": r["aid_type"], "limb_location": r["limb_location"]}
            )

        acc_map: Dict[int, List[Dict[str, Any]]] = {sid: [] for sid in ids}
        for r in cursor.execute(
            f"SELECT student_id, resource_type, details FROM student_accessibility_resources WHERE student_id IN ({placeholders}) ORDER BY resource_id",
            ids,
        ).fetchall():
            acc_map[int(r["student_id"])].append(
                {"resource_type": r["resource_type"], "details": r["details"]}
            )

        guard_map: Dict[int, List[Dict[str, Any]]] = {sid: [] for sid in ids}
        for g in cursor.execute(
            f"""
            SELECT student_id, guardian_role, name, cpf, phone, email, has_disability, disability_details, parent_id,
                   is_legal_guardian
            FROM student_guardians
            WHERE student_id IN ({placeholders})
            ORDER BY guardian_id
            """,
            ids,
        ).fetchall():
            guard_map[int(g["student_id"])].append(
                {
                    "role": g["guardian_role"],
                    "name": g["name"],
                    "cpf": g["cpf"],
                    "phone": g["phone"] or "",
                    "email": g["email"] or "",
                    "has_disability": bool(g["has_disability"]),
                    "disability_details": g["disability_details"],
                    "parent_id": g["parent_id"],
                    "is_legal_guardian": bool(g["is_legal_guardian"]),
                }
            )

        enroll_map: Dict[int, Optional[Dict[str, Any]]] = {sid: None for sid in ids}
        for er in cursor.execute(
            f"""
            SELECT ce.student_id, ce.classroom_id, ce.academic_year, ce.status,
                   c.year AS classroom_year, c.identifier, c.shift, c.education_level
            FROM classroom_enrollments ce
            JOIN classrooms c ON c.classroom_id = ce.classroom_id
            WHERE ce.student_id IN ({placeholders}) AND ce.status = 'ACTIVE'
            ORDER BY ce.academic_year DESC, ce.enrollment_id DESC
            """,
            ids,
        ).fetchall():
            sid = int(er["student_id"])
            if enroll_map[sid] is None:
                enroll_map[sid] = {
                    "classroom_id": er["classroom_id"],
                    "academic_year": er["academic_year"],
                    "year": er["classroom_year"],
                    "identifier": er["identifier"],
                    "shift": er["shift"],
                    "education_level": er["education_level"],
                    "status": er["status"],
                    "label": classroom_label(er["classroom_year"], er["identifier"], er["shift"]),
                }

        rep_map: Dict[int, List[Dict[str, Any]]] = {sid: [] for sid in ids}
        for mr in cursor.execute(
            f"""
            SELECT report_id, owner_kind, owner_id, file_name, mime_type, file_size, sha256, uploaded_at
            FROM medical_reports
            WHERE owner_kind = ? AND owner_id IN ({placeholders})
            ORDER BY report_id DESC
            """,
            [RegistrationKind.ALUNO.value, *ids],
        ).fetchall():
            rep_map[int(mr["owner_id"])].append(
                {
                    "id": mr["report_id"],
                    "report_id": mr["report_id"],
                    "owner_kind": mr["owner_kind"],
                    "owner_id": mr["owner_id"],
                    "file_name": mr["file_name"],
                    "mime_type": mr["mime_type"],
                    "file_size": mr["file_size"],
                    "sha256": mr["sha256"],
                    "uploaded_at": mr["uploaded_at"],
                }
            )

        results: List[Dict[str, Any]] = []
        for row in rows:
            sid = int(row["student_id"])
            try:
                learning_needs = json.loads(row["learning_needs_json"]) if row["learning_needs_json"] else []
            except Exception:
                learning_needs = []
            enrollment = enroll_map[sid]
            address = None
            if row["street"]:
                address = {
                    "street": row["street"],
                    "number": row["number"],
                    "neighborhood": row["neighborhood"],
                    "cep": row["cep"],
                    "city": row["city"],
                    "state": row["state"],
                    "complement": row["complement"],
                }
            emergency_contact = None
            if row["emergency_contact_name"] or row["emergency_contact_phone"]:
                emergency_contact = {
                    "name": row["emergency_contact_name"] or "",
                    "phone": row["emergency_contact_phone"] or "",
                    "relationship": row["emergency_contact_relationship"] or "",
                }
            results.append(
                {
                    "id": sid,
                    "student_id": sid,
                    "name": row["name"],
                    "social_name": row["social_name"],
                    "cpf": row["cpf"],
                    "registration": row["registration"],
                    "email": row["email"] or "",
                    "phone": row["student_phone"] or "",
                    "emergency_contact": emergency_contact,
                    "active": bool(row["active"]),
                    "birth_date": row["birth_date"],
                    "nationality": row["nationality"],
                    "birthplace": row["birthplace"],
                    "blood_type": row["blood_type"],
                    "has_food_allergy": bool(row["has_food_allergy"]),
                    "food_allergy_details": row["food_allergy_details"],
                    "has_learning_need": bool(row["has_learning_need"]),
                    "learning_needs": learning_needs,
                    "learning_need_other": row["learning_need_other"],
                    "address": address,
                    "classroom_id": enrollment["classroom_id"] if enrollment else None,
                    "academic_year": enrollment["academic_year"] if enrollment else None,
                    "enrollment": enrollment,
                    "current_enrollment": enrollment,
                    "disabilities": dis_map[sid],
                    "mobility_aids": mob_map[sid],
                    "accessibility_resources": acc_map[sid],
                    "guardians": guard_map[sid],
                    "medical_reports": rep_map[sid],
                    "created_at": row["created_at"],
                }
            )
        return results

    def delete(self, student_id: int) -> bool:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM students WHERE student_id = ?", (student_id,))
            deleted = cursor.rowcount > 0
            if deleted:
                cursor.execute(
                    "DELETE FROM medical_reports WHERE owner_kind = ? AND owner_id = ?",
                    (RegistrationKind.ALUNO.value, student_id),
                )
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class EmployeeRepository:
    """Repositório de Recursos Humanos para professores e demais funcionários."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def _sync_subjects(self, cursor: sqlite3.Cursor, employee_id: int, subjects: List[str]) -> None:
        cursor.execute("DELETE FROM employee_subjects WHERE employee_id = ?", (employee_id,))
        for subject in subjects:
            cursor.execute(
                "INSERT INTO employee_subjects (employee_id, subject) VALUES (?, ?)",
                (employee_id, subject),
            )

    def _sync_teacher_table(self, cursor: sqlite3.Cursor, employee_id: int, employee: Employee) -> None:
        """Mantém tabela teachers sincronizada para docentes ativos atuarem no Modo Docente."""
        existing = cursor.execute(
            "SELECT teacher_id FROM teachers WHERE employee_id = ?",
            (employee_id,),
        ).fetchone()
        if not existing and employee.email:
            existing = cursor.execute(
                "SELECT teacher_id FROM teachers WHERE email = ? AND employee_id IS NULL",
                (employee.email,),
            ).fetchone()

        email_val = employee.email if employee.email else None
        phone_val = employee.phone if employee.phone else None
        if employee.role == EmployeeRole.PROFESSOR and employee.active:
            if existing:
                teacher_id = existing["teacher_id"]
                cursor.execute(
                    """
                    UPDATE teachers
                    SET name = ?, email = ?, phone = ?, registration = ?, employee_id = ?, active = 1
                    WHERE teacher_id = ?
                    """,
                    (employee.name, email_val, phone_val, employee.registration, employee_id, teacher_id),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO teachers (name, email, phone, registration, employee_id, active)
                    VALUES (?, ?, ?, ?, ?, 1)
                    """,
                    (employee.name, email_val, phone_val, employee.registration, employee_id),
                )
                teacher_id = cursor.lastrowid

            cursor.execute("DELETE FROM teacher_subjects WHERE teacher_id = ?", (teacher_id,))
            for subject in employee.subjects:
                cursor.execute(
                    "INSERT INTO teacher_subjects (teacher_id, subject) VALUES (?, ?)",
                    (teacher_id, subject),
                )
        elif existing:
            # BE-23: Inativa docente em teachers ao trocar de cargo ou inativar funcionário
            teacher_id = existing["teacher_id"]
            cursor.execute("UPDATE teachers SET active = 0 WHERE teacher_id = ?", (teacher_id,))
            cursor.execute("DELETE FROM teacher_subjects WHERE teacher_id = ?", (teacher_id,))

    def create(self, employee: Employee, reg_service: Optional[Any] = None) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            conn.isolation_level = None
            conn.execute("BEGIN IMMEDIATE")
            cursor = conn.cursor()
            if reg_service is not None:
                employee.registration = reg_service.allocate_registration_in_cursor(
                    cursor, RegistrationKind.FUNCIONARIO
                )
            email_val = employee.email if employee.email else None
            phone_val = employee.phone if employee.phone else None
            cursor.execute(
                """
                INSERT INTO employees (
                    name, social_name, cpf, registration, email, phone, role, role_other, sector,
                    employment_link, contract_type, contract_company,
                    birth_date, nationality, birthplace, blood_type,
                    has_food_allergy, food_allergy_details,
                    street, number, neighborhood, cep, city, state, complement,
                    mother_name, is_multifunctional_room_teacher, is_aee_teacher, active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    employee.name,
                    employee.social_name,
                    employee.cpf,
                    employee.registration,
                    email_val,
                    phone_val,
                    employee.role.value,
                    employee.role_other,
                    employee.sector.value if employee.sector else None,
                    employee.employment_link.value,
                    employee.contract_type.value,
                    employee.contract_company,
                    employee.birth_date,
                    employee.nationality,
                    employee.birthplace,
                    employee.blood_type.value,
                    1 if employee.has_food_allergy else 0,
                    employee.food_allergy_details,
                    employee.address.street,
                    employee.address.number,
                    employee.address.neighborhood,
                    employee.address.cep,
                    employee.address.city,
                    employee.address.state,
                    employee.address.complement,
                    employee.mother_name,
                    1 if employee.is_multifunctional_room_teacher else 0,
                    1 if employee.is_aee_teacher else 0,
                    1 if employee.active else 0,
                ),
            )
            employee_id = cursor.lastrowid
            _sync_inclusive_subrecords(
                cursor,
                RegistrationKind.FUNCIONARIO.value,
                employee_id,
                employee.disabilities,
                employee.mobility_aids,
                employee.accessibility_resources,
            )
            self._sync_subjects(cursor, employee_id, employee.subjects)
            self._sync_teacher_table(cursor, employee_id, employee)
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            raise
        finally:
            conn.close()

        result = self.find_by_id(employee_id)
        assert result is not None
        return result

    def update(self, employee_id: int, employee: Employee) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            exists = cursor.execute(
                "SELECT employee_id FROM employees WHERE employee_id = ?",
                (employee_id,),
            ).fetchone()
            if not exists:
                return None

            email_val = employee.email if employee.email else None
            phone_val = employee.phone if employee.phone else None
            # Matrícula de funcionário (FUN-AAAA-NNNNNN) permanece imutável após geração
            cursor.execute(
                """
                UPDATE employees SET
                    name = ?, social_name = ?, cpf = ?, email = ?, phone = ?,
                    role = ?, role_other = ?, sector = ?,
                    employment_link = ?, contract_type = ?, contract_company = ?,
                    birth_date = ?, nationality = ?, birthplace = ?, blood_type = ?,
                    has_food_allergy = ?, food_allergy_details = ?,
                    street = ?, number = ?, neighborhood = ?, cep = ?, city = ?, state = ?, complement = ?,
                    mother_name = ?, is_multifunctional_room_teacher = ?, is_aee_teacher = ?,
                    active = ?, updated_at = CURRENT_TIMESTAMP
                WHERE employee_id = ?
                """,
                (
                    employee.name,
                    employee.social_name,
                    employee.cpf,
                    email_val,
                    phone_val,
                    employee.role.value,
                    employee.role_other,
                    employee.sector.value if employee.sector else None,
                    employee.employment_link.value,
                    employee.contract_type.value,
                    employee.contract_company,
                    employee.birth_date,
                    employee.nationality,
                    employee.birthplace,
                    employee.blood_type.value,
                    1 if employee.has_food_allergy else 0,
                    employee.food_allergy_details,
                    employee.address.street,
                    employee.address.number,
                    employee.address.neighborhood,
                    employee.address.cep,
                    employee.address.city,
                    employee.address.state,
                    employee.address.complement,
                    employee.mother_name,
                    1 if employee.is_multifunctional_room_teacher else 0,
                    1 if employee.is_aee_teacher else 0,
                    1 if employee.active else 0,
                    employee_id,
                ),
            )
            _sync_inclusive_subrecords(
                cursor,
                RegistrationKind.FUNCIONARIO.value,
                employee_id,
                employee.disabilities,
                employee.mobility_aids,
                employee.accessibility_resources,
            )
            self._sync_subjects(cursor, employee_id, employee.subjects)
            self._sync_teacher_table(cursor, employee_id, employee)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        return self.find_by_id(employee_id)

    def _hydrate_employee(self, cursor: sqlite3.Cursor, row: sqlite3.Row) -> Dict[str, Any]:
        eid = row["employee_id"]
        sub = _load_inclusive_subrecords(cursor, RegistrationKind.FUNCIONARIO.value, eid)
        subj_rows = cursor.execute(
            "SELECT subject FROM employee_subjects WHERE employee_id = ? ORDER BY subject",
            (eid,),
        ).fetchall()
        teacher_row = cursor.execute(
            "SELECT teacher_id FROM teachers WHERE employee_id = ?",
            (eid,),
        ).fetchone()
        reports = _load_medical_reports_for_owner(cursor, RegistrationKind.FUNCIONARIO.value, eid)

        return {
            "id": eid,
            "employee_id": eid,
            "teacher_id": teacher_row["teacher_id"] if teacher_row else None,
            "name": row["name"],
            "social_name": row["social_name"],
            "cpf": row["cpf"],
            "registration": row["registration"],
            "email": row["email"] or "",
            "phone": row["phone"] or "",
            "role": row["role"],
            "role_other": row["role_other"],
            "sector": row["sector"],
            "employment_link": row["employment_link"],
            "contract_type": row["contract_type"],
            "contract_company": row["contract_company"],
            "birth_date": row["birth_date"],
            "nationality": row["nationality"],
            "birthplace": row["birthplace"],
            "blood_type": row["blood_type"],
            "has_food_allergy": bool(row["has_food_allergy"]),
            "food_allergy_details": row["food_allergy_details"],
            "address": {
                "street": row["street"],
                "number": row["number"],
                "neighborhood": row["neighborhood"],
                "cep": row["cep"],
                "city": row["city"],
                "state": row["state"],
                "complement": row["complement"],
            },
            "mother_name": row["mother_name"],
            "subjects": [r["subject"] for r in subj_rows],
            "is_multifunctional_room_teacher": bool(row["is_multifunctional_room_teacher"]),
            "is_aee_teacher": bool(row["is_aee_teacher"]),
            "disabilities": sub["disabilities"],
            "mobility_aids": sub["mobility_aids"],
            "accessibility_resources": sub["accessibility_resources"],
            "medical_reports": reports,
            "active": bool(row["active"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def find_by_id(self, employee_id: int) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        row = cursor.execute("SELECT * FROM employees WHERE employee_id = ?", (employee_id,)).fetchone()
        if not row:
            conn.close()
            return None
        result = self._hydrate_employee(cursor, row)
        conn.close()
        return result

    def list_all(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        filters = filters or {}
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        query = """
            SELECT DISTINCT e.*
            FROM employees e
            LEFT JOIN employee_disabilities ed ON ed.employee_id = e.employee_id
        """
        clauses: List[str] = []
        params: List[Any] = []

        q = (filters.get("q") or "").strip()
        if q:
            clause, q_params = _build_text_or_cpf_clause(
                q,
                ("e.name", "COALESCE(e.social_name, '')", "e.registration"),
                "e.cpf",
            )
            clauses.append(clause)
            params.extend(q_params)
        if filters.get("role"):
            clauses.append("e.role = ?")
            params.append(str(filters["role"]).strip().upper())
        if filters.get("employment_link"):
            clauses.append("e.employment_link = ?")
            params.append(str(filters["employment_link"]).strip().upper())
        if filters.get("contract_type"):
            clauses.append("e.contract_type = ?")
            params.append(str(filters["contract_type"]).strip().upper())
        if filters.get("is_aee_teacher") is not None:
            clauses.append("e.is_aee_teacher = ?")
            params.append(1 if filters["is_aee_teacher"] else 0)
        if filters.get("is_multifunctional_room_teacher") is not None:
            clauses.append("e.is_multifunctional_room_teacher = ?")
            params.append(1 if filters["is_multifunctional_room_teacher"] else 0)
        if filters.get("disability_category"):
            clauses.append("ed.category = ?")
            params.append(str(filters["disability_category"]).strip().upper())
        if filters.get("active") is not None:
            clauses.append("e.active = ?")
            params.append(1 if filters["active"] else 0)

        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY e.name COLLATE NOCASE ASC, e.employee_id DESC"

        rows = cursor.execute(query, params).fetchall()
        results = self._hydrate_employees_batch(cursor, rows)
        conn.close()
        return results

    def _hydrate_employees_batch(
        self, cursor: sqlite3.Cursor, rows: List[sqlite3.Row]
    ) -> List[Dict[str, Any]]:
        """BE-28: Hidrata lista de funcionários em lote (WHERE IN) eliminando consultas N+1."""
        if not rows:
            return []
        ids = [int(r["employee_id"]) for r in rows]
        placeholders = ",".join("?" for _ in ids)

        dis_map: Dict[int, List[Dict[str, Any]]] = {eid: [] for eid in ids}
        for r in cursor.execute(
            f"SELECT employee_id, category, suboption, details FROM employee_disabilities WHERE employee_id IN ({placeholders}) ORDER BY disability_id",
            ids,
        ).fetchall():
            dis_map[int(r["employee_id"])].append(
                {"category": r["category"], "suboption": r["suboption"], "details": r["details"]}
            )

        mob_map: Dict[int, List[Dict[str, Any]]] = {eid: [] for eid in ids}
        for r in cursor.execute(
            f"SELECT employee_id, aid_type, limb_location FROM employee_mobility_aids WHERE employee_id IN ({placeholders}) ORDER BY mobility_id",
            ids,
        ).fetchall():
            mob_map[int(r["employee_id"])].append(
                {"aid_type": r["aid_type"], "limb_location": r["limb_location"]}
            )

        acc_map: Dict[int, List[Dict[str, Any]]] = {eid: [] for eid in ids}
        for r in cursor.execute(
            f"SELECT employee_id, resource_type, details FROM employee_accessibility_resources WHERE employee_id IN ({placeholders}) ORDER BY resource_id",
            ids,
        ).fetchall():
            acc_map[int(r["employee_id"])].append(
                {"resource_type": r["resource_type"], "details": r["details"]}
            )

        subj_map: Dict[int, List[str]] = {eid: [] for eid in ids}
        for r in cursor.execute(
            f"SELECT employee_id, subject FROM employee_subjects WHERE employee_id IN ({placeholders}) ORDER BY subject",
            ids,
        ).fetchall():
            subj_map[int(r["employee_id"])].append(r["subject"])

        teacher_map: Dict[int, Optional[int]] = {eid: None for eid in ids}
        for r in cursor.execute(
            f"SELECT employee_id, teacher_id FROM teachers WHERE employee_id IN ({placeholders})",
            ids,
        ).fetchall():
            teacher_map[int(r["employee_id"])] = r["teacher_id"]

        rep_map: Dict[int, List[Dict[str, Any]]] = {eid: [] for eid in ids}
        for mr in cursor.execute(
            f"""
            SELECT report_id, owner_kind, owner_id, file_name, mime_type, file_size, sha256, uploaded_at
            FROM medical_reports
            WHERE owner_kind = ? AND owner_id IN ({placeholders})
            ORDER BY report_id DESC
            """,
            [RegistrationKind.FUNCIONARIO.value, *ids],
        ).fetchall():
            rep_map[int(mr["owner_id"])].append(
                {
                    "id": mr["report_id"],
                    "report_id": mr["report_id"],
                    "owner_kind": mr["owner_kind"],
                    "owner_id": mr["owner_id"],
                    "file_name": mr["file_name"],
                    "mime_type": mr["mime_type"],
                    "file_size": mr["file_size"],
                    "sha256": mr["sha256"],
                    "uploaded_at": mr["uploaded_at"],
                }
            )

        results: List[Dict[str, Any]] = []
        for row in rows:
            eid = int(row["employee_id"])
            results.append(
                {
                    "id": eid,
                    "employee_id": eid,
                    "teacher_id": teacher_map[eid],
                    "name": row["name"],
                    "social_name": row["social_name"],
                    "cpf": row["cpf"],
                    "registration": row["registration"],
                    "email": row["email"] or "",
                    "phone": row["phone"] or "",
                    "role": row["role"],
                    "role_other": row["role_other"],
                    "sector": row["sector"],
                    "employment_link": row["employment_link"],
                    "contract_type": row["contract_type"],
                    "contract_company": row["contract_company"],
                    "birth_date": row["birth_date"],
                    "nationality": row["nationality"],
                    "birthplace": row["birthplace"],
                    "blood_type": row["blood_type"],
                    "has_food_allergy": bool(row["has_food_allergy"]),
                    "food_allergy_details": row["food_allergy_details"],
                    "address": {
                        "street": row["street"],
                        "number": row["number"],
                        "neighborhood": row["neighborhood"],
                        "cep": row["cep"],
                        "city": row["city"],
                        "state": row["state"],
                        "complement": row["complement"],
                    },
                    "mother_name": row["mother_name"],
                    "subjects": subj_map[eid],
                    "is_multifunctional_room_teacher": bool(row["is_multifunctional_room_teacher"]),
                    "is_aee_teacher": bool(row["is_aee_teacher"]),
                    "disabilities": dis_map[eid],
                    "mobility_aids": mob_map[eid],
                    "accessibility_resources": acc_map[eid],
                    "medical_reports": rep_map[eid],
                    "active": bool(row["active"]),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            )
        return results

    def delete(self, employee_id: int) -> bool:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            teacher_row = cursor.execute(
                "SELECT teacher_id FROM teachers WHERE employee_id = ?",
                (employee_id,),
            ).fetchone()
            if teacher_row:
                cls_count = cursor.execute(
                    "SELECT COUNT(*) FROM classrooms WHERE teacher_id = ?",
                    (teacher_row["teacher_id"],),
                ).fetchone()[0]
                if cls_count > 0:
                    raise sqlite3.IntegrityError(
                        "Não é possível excluir docente vinculado a turma ativa."
                    )
                cursor.execute("DELETE FROM teachers WHERE teacher_id = ?", (teacher_row["teacher_id"],))

            cursor.execute("DELETE FROM employees WHERE employee_id = ?", (employee_id,))
            deleted = cursor.rowcount > 0
            if deleted:
                cursor.execute(
                    "DELETE FROM medical_reports WHERE owner_kind = ? AND owner_id = ?",
                    (RegistrationKind.FUNCIONARIO.value, employee_id),
                )
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class MedicalDocumentRepository:
    """Repositório para metadados de laudos e atestados médicos."""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def save(self, meta: MedicalReportMetadata) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO medical_reports (
                    owner_kind, owner_id, file_name, mime_type, file_size, storage_path, sha256
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    meta.owner_kind.value,
                    meta.owner_id,
                    meta.file_name,
                    meta.mime_type,
                    meta.file_size,
                    meta.storage_path,
                    meta.sha256,
                ),
            )
            report_id = cursor.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        saved = self.find_by_id(report_id)
        assert saved is not None
        return saved

    def list_by_owner(self, owner_kind: RegistrationKind, owner_id: int) -> List[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        items = _load_medical_reports_for_owner(cursor, owner_kind.value, owner_id)
        conn.close()
        return items

    def find_by_id(self, report_id: int) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        row = cursor.execute(
            "SELECT * FROM medical_reports WHERE report_id = ?",
            (report_id,),
        ).fetchone()
        conn.close()
        if not row:
            return None
        return {
            "id": row["report_id"],
            "report_id": row["report_id"],
            "owner_kind": row["owner_kind"],
            "owner_id": row["owner_id"],
            "file_name": row["file_name"],
            "mime_type": row["mime_type"],
            "file_size": row["file_size"],
            "storage_path": row["storage_path"],
            "sha256": row["sha256"],
            "uploaded_at": row["uploaded_at"],
        }

    def delete(self, report_id: int) -> Optional[Dict[str, Any]]:
        existing = self.find_by_id(report_id)
        if not existing:
            return None
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM medical_reports WHERE report_id = ?", (report_id,))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return existing


