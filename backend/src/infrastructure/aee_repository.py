"""
Repositório SQLite parametrizado do módulo Atendimento Educacional Especializado (AEE).
Opera sobre as 13 tabelas AEE mantendo sincronia bidirecional com Secretaria e RH.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from src.domain.labels import classroom_label
from src.domain.models import (
    AEEAppointment,
    AEEAvailabilitySlot,
    AEEProfessionalSchedule,
    AEESessionLog,
    AEEStudentEnrollment,
    AEEStudentSchedule,
    AEESupportType,
    FinalStrategyReport,
    InclusivePractice,
    PEIAnnualReport,
    PEIPlan,
    RegistrationKind,
)
from src.infrastructure.database import (
    build_text_search_clause,
    DatabaseManager,
    SecretaryStudentRepository,
    _sync_inclusive_subrecords,
    load_student_disabilities_map,
)


class AEERepository:
    """Repositório unificado para o módulo AEE com queries parametrizadas e transações atômicas."""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
        self.sec_student_repo = SecretaryStudentRepository(db_manager)

    def _fetch_all(self, query: str, params: Tuple[Any, ...] = ()) -> List[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def _fetch_one(self, query: str, params: Tuple[Any, ...] = ()) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            row = conn.execute(query, params).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def _delete_by_id(self, table: str, id_col: str, row_id: int) -> bool:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(f"DELETE FROM {table} WHERE {id_col} = ?", (row_id,))
            deleted = cur.rowcount > 0
            conn.commit()
            return deleted
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _ensure_exists(cur: sqlite3.Cursor, table: str, col: str, val: int, msg: str) -> None:
        if not cur.execute(f"SELECT 1 FROM {table} WHERE {col} = ?", (val,)).fetchone():
            raise LookupError(msg)

    # ─── 1. Profissionais e Escalas AEE ─────────────────────────────────────────

    def list_aee_professionals(self) -> List[Dict[str, Any]]:
        rows = self._fetch_all(
            """
            SELECT employee_id, name, social_name, registration, email, phone, role, role_other, sector,
                   is_aee_teacher, is_multifunctional_room_teacher, active
            FROM employees
            WHERE active = 1
              AND (
                is_aee_teacher = 1
                OR is_multifunctional_room_teacher = 1
                OR role IN (
                    'INTERPRETE_LIBRAS', 'TRANSCRITOR', 'AUDIODESCRITOR',
                    'LEDOR', 'CUIDADOR', 'PSICOLOGO', 'PEDAGOGO', 'ASSISTENTE_SOCIAL'
                )
              )
            ORDER BY is_aee_teacher DESC, name COLLATE NOCASE ASC
            """
        )
        for item in rows:
            item["id"] = item["employee_id"]
            item["phone"] = item.get("phone") or ""
            item["is_aee_teacher"] = bool(item["is_aee_teacher"])
            item["is_multifunctional_room_teacher"] = bool(item["is_multifunctional_room_teacher"])
            item["active"] = bool(item["active"])
        return rows

    def list_professional_schedules(self, employee_id: Optional[int] = None) -> List[Dict[str, Any]]:
        query = """
            SELECT ps.*, e.name AS employee_name, e.registration AS employee_registration, e.role AS employee_role
            FROM aee_professionals_schedule ps
            JOIN employees e ON e.employee_id = ps.employee_id
        """
        params: Tuple[Any, ...] = ()
        if employee_id is not None:
            query += " WHERE ps.employee_id = ?"
            params = (int(employee_id),)
        query += " ORDER BY ps.weekday, ps.start_time"
        items = self._fetch_all(query, params)
        for i in items:
            i["id"] = i["schedule_id"]
            i["active"] = bool(i["active"])
        return items

    def get_professional_schedule(self, schedule_id: int) -> Optional[Dict[str, Any]]:
        item = self._fetch_one(
            """
            SELECT ps.*, e.name AS employee_name, e.registration AS employee_registration, e.role AS employee_role
            FROM aee_professionals_schedule ps
            JOIN employees e ON e.employee_id = ps.employee_id
            WHERE ps.schedule_id = ?
            """,
            (schedule_id,),
        )
        if item:
            item["id"] = item["schedule_id"]
            item["active"] = bool(item["active"])
        return item

    @staticmethod
    def _check_prof_schedule_overlap(
        cur: sqlite3.Cursor,
        sched: AEEProfessionalSchedule,
        *,
        exclude_id: Optional[int] = None,
    ) -> None:
        if not sched.active:
            return
        params: List[Any] = [sched.employee_id, sched.weekday.value, sched.end_time, sched.start_time]
        query = """
            SELECT schedule_id, start_time, end_time
            FROM aee_professionals_schedule
            WHERE active = 1
              AND employee_id = ?
              AND weekday = ?
              AND start_time < ?
              AND end_time > ?
        """
        if exclude_id is not None:
            query += " AND schedule_id <> ?"
            params.append(exclude_id)
        conflict = cur.execute(query, params).fetchone()
        if conflict:
            raise RuntimeError(
                f"Choque de escala para o profissional em {sched.weekday.value} "
                f"({conflict['start_time']}–{conflict['end_time']})."
            )

    def create_professional_schedule(self, sched: AEEProfessionalSchedule) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            self._ensure_exists(cur, "employees", "employee_id", sched.employee_id, "Profissional não encontrado no RH.")
            self._check_prof_schedule_overlap(cur, sched)
            cur.execute(
                """
                INSERT INTO aee_professionals_schedule (
                    employee_id, role_in_aee, weekday, shift, start_time, end_time, location, notes, active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sched.employee_id,
                    sched.role_in_aee,
                    sched.weekday.value,
                    sched.shift.value,
                    sched.start_time,
                    sched.end_time,
                    sched.location,
                    sched.notes,
                    1 if sched.active else 0,
                ),
            )
            sid = cur.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self.get_professional_schedule(int(sid))
        assert res is not None
        return res

    def update_professional_schedule(self, schedule_id: int, sched: AEEProfessionalSchedule) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM aee_professionals_schedule WHERE schedule_id = ?", (schedule_id,)).fetchone():
                return None
            self._ensure_exists(cur, "employees", "employee_id", sched.employee_id, "Profissional não encontrado no RH.")
            self._check_prof_schedule_overlap(cur, sched, exclude_id=schedule_id)
            cur.execute(
                """
                UPDATE aee_professionals_schedule
                SET employee_id = ?, role_in_aee = ?, weekday = ?, shift = ?,
                    start_time = ?, end_time = ?, location = ?, notes = ?, active = ?
                WHERE schedule_id = ?
                """,
                (
                    sched.employee_id,
                    sched.role_in_aee,
                    sched.weekday.value,
                    sched.shift.value,
                    sched.start_time,
                    sched.end_time,
                    sched.location,
                    sched.notes,
                    1 if sched.active else 0,
                    schedule_id,
                ),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_professional_schedule(schedule_id)

    def delete_professional_schedule(self, schedule_id: int) -> bool:
        return self._delete_by_id("aee_professionals_schedule", "schedule_id", schedule_id)

    # ─── 2. Tipos de Atividade / Suporte ────────────────────────────────────────

    def list_support_types(self, active_only: bool = False) -> List[Dict[str, Any]]:
        q = "SELECT * FROM aee_support_types"
        if active_only:
            q += " WHERE active = 1"
        q += " ORDER BY name COLLATE NOCASE ASC"
        items = self._fetch_all(q)
        for i in items:
            i["id"] = i["support_type_id"]
            i["active"] = bool(i["active"])
        return items

    def get_support_type(self, support_type_id: int) -> Optional[Dict[str, Any]]:
        item = self._fetch_one("SELECT * FROM aee_support_types WHERE support_type_id = ?", (support_type_id,))
        if item:
            item["id"] = item["support_type_id"]
            item["active"] = bool(item["active"])
        return item

    def create_support_type(self, stype: AEESupportType) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO aee_support_types (name, category, description, active) VALUES (?, ?, ?, ?)",
                (stype.name, stype.category.value, stype.description, 1 if stype.active else 0),
            )
            tid = cur.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self.get_support_type(int(tid))
        assert res is not None
        return res

    def update_support_type(self, support_type_id: int, stype: AEESupportType) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM aee_support_types WHERE support_type_id = ?", (support_type_id,)).fetchone():
                return None
            cur.execute(
                "UPDATE aee_support_types SET name = ?, category = ?, description = ?, active = ? WHERE support_type_id = ?",
                (stype.name, stype.category.value, stype.description, 1 if stype.active else 0, support_type_id),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_support_type(support_type_id)

    def delete_support_type(self, support_type_id: int) -> bool:
        return self._delete_by_id("aee_support_types", "support_type_id", support_type_id)

    # ─── 3. Estudantes no AEE & Sincronia Bidirecional com Secretaria ───────────

    def list_aee_students(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """BE-36: Busca SQL com suporte a CPF formatado/dígitos e hidratação em lote (sem N+1)."""
        filters = filters or {}
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            query = """
                SELECT DISTINCT
                       ae.aee_enrollment_id, ae.student_id AS ae_student_id, ae.responsible_employee_id,
                       ae.start_date, ae.weekly_frequency, ae.status AS ae_status, ae.notes AS ae_notes,
                       e.name AS responsible_aee_name,
                       s.student_id, s.name, s.registration, s.email,
                       COALESCE(NULLIF(sp.phone, ''), s.phone) AS student_phone,
                       s.active, s.created_at,
                       sp.social_name, sp.cpf, sp.birth_date, sp.nationality, sp.birthplace, sp.blood_type,
                       sp.has_food_allergy, sp.food_allergy_details,
                       COALESCE(sln.has_learning_need, sp.has_learning_need, 0) AS has_learning_need,
                       COALESCE(sln.learning_needs_json, sp.learning_needs_json, '[]') AS learning_needs_json,
                       COALESCE(sln.learning_need_other, sp.learning_need_other) AS learning_need_other,
                       sp.street, sp.number, sp.neighborhood, sp.cep, sp.city, sp.state, sp.complement,
                       sp.emergency_contact_name, sp.emergency_contact_phone, sp.emergency_contact_relationship
                FROM aee_student_enrollments ae
                JOIN students s ON s.student_id = ae.student_id
                LEFT JOIN employees e ON e.employee_id = ae.responsible_employee_id
                LEFT JOIN student_profiles sp ON sp.student_id = s.student_id
                LEFT JOIN student_learning_needs sln ON sln.student_id = s.student_id
                LEFT JOIN student_disabilities sd ON sd.student_id = s.student_id
            """
            clauses: List[str] = []
            params: List[Any] = []

            status_filter = (filters.get("status") or "").strip().upper()
            if status_filter:
                clauses.append("ae.status = ?")
                params.append(status_filter)

            dis_filter = (filters.get("disability_category") or "").strip().upper()
            if dis_filter:
                clauses.append("sd.category = ?")
                params.append(dis_filter)

            q_filter = (filters.get("q") or "").strip()
            if q_filter:
                # BE-33: mesma busca da Secretaria, sem diferença de acento e de maiúsculas
                q_clause, q_params = build_text_search_clause(
                    q_filter,
                    ("s.name", "COALESCE(sp.social_name, '')", "s.registration"),
                    "COALESCE(sp.cpf, '')",
                )
                clauses.append(q_clause)
                params.extend(q_params)

            if clauses:
                query += " WHERE " + " AND ".join(clauses)
            query += " ORDER BY ae.aee_enrollment_id DESC"

            rows = cur.execute(query, params).fetchall()
            if not rows:
                return []

            dossiers = self.sec_student_repo._hydrate_students_batch(cur, rows)
            results: List[Dict[str, Any]] = []
            for row, dossier in zip(rows, dossiers):
                results.append(
                    {
                        **dossier,
                        "aee_enrollment": {
                            "aee_enrollment_id": row["aee_enrollment_id"],
                            "student_id": row["ae_student_id"],
                            "responsible_employee_id": row["responsible_employee_id"],
                            "responsible_aee_name": row["responsible_aee_name"],
                            "start_date": row["start_date"],
                            "weekly_frequency": row["weekly_frequency"],
                            "status": row["ae_status"],
                            "notes": row["ae_notes"],
                        },
                    }
                )
            return results
        finally:
            conn.close()

    def get_aee_student(self, student_id: int) -> Optional[Dict[str, Any]]:
        dossier = self.sec_student_repo.find_by_id(student_id)
        if not dossier:
            return None
        enr = self._fetch_one(
            """
            SELECT ae.*, e.name AS responsible_aee_name
            FROM aee_student_enrollments ae
            LEFT JOIN employees e ON e.employee_id = ae.responsible_employee_id
            WHERE ae.student_id = ?
            """,
            (student_id,),
        )
        dossier["aee_enrollment"] = enr
        return dossier

    def upsert_aee_enrollment(self, enr: AEEStudentEnrollment) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            self._ensure_exists(cur, "students", "student_id", enr.student_id, "Estudante não encontrado.")
            if enr.responsible_employee_id is not None:
                self._ensure_exists(
                    cur, "employees", "employee_id", enr.responsible_employee_id, "Docente AEE não encontrado."
                )
            cur.execute(
                """
                INSERT INTO aee_student_enrollments (
                    student_id, responsible_employee_id, start_date, weekly_frequency, status, notes
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id) DO UPDATE SET
                    responsible_employee_id = excluded.responsible_employee_id,
                    start_date = excluded.start_date,
                    weekly_frequency = excluded.weekly_frequency,
                    status = excluded.status,
                    notes = excluded.notes,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    enr.student_id,
                    enr.responsible_employee_id,
                    enr.start_date,
                    enr.weekly_frequency,
                    enr.status.value,
                    enr.notes,
                ),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self.get_aee_student(enr.student_id)
        assert res is not None
        return res

    def get_aee_enrollment_status(self, student_id: int) -> Optional[str]:
        """Status da inclusão do estudante no AEE (ATIVO, CONCLUIDO, SUSPENSO) ou None se nunca incluído."""
        conn = self.db_manager.get_connection()
        try:
            row = conn.execute(
                "SELECT status FROM aee_student_enrollments WHERE student_id = ?", (student_id,)
            ).fetchone()
            return row["status"] if row else None
        finally:
            conn.close()

    def get_slot_date(self, slot_id: int) -> Optional[str]:
        conn = self.db_manager.get_connection()
        try:
            row = conn.execute(
                "SELECT slot_date FROM aee_availability_slots WHERE slot_id = ?", (slot_id,)
            ).fetchone()
            return row["slot_date"] if row else None
        finally:
            conn.close()

    def delete_aee_enrollment(self, student_id: int) -> bool:
        return self._delete_by_id("aee_student_enrollments", "student_id", student_id)

    def sync_student_disability_profile(
        self,
        student_id: int,
        *,
        disabilities: List[Any],
        mobility_aids: List[Any],
        accessibility_resources: List[Any],
        has_learning_need: Optional[bool] = None,
        learning_needs: Optional[List[str]] = None,
        learning_need_other: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Atualiza perfil de deficiência em sincronia direta com as tabelas da Secretaria."""
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM students WHERE student_id = ?", (student_id,)).fetchone():
                return None

            _sync_inclusive_subrecords(
                cur,
                RegistrationKind.ALUNO.value,
                student_id,
                disabilities,
                mobility_aids,
                accessibility_resources,
            )

            if has_learning_need is not None:
                # BE-30: Persiste em tabela dedicada (independente de student_profiles) para nunca descartar dados de alunos legados
                needs_json = json.dumps(learning_needs or [], ensure_ascii=False)
                cur.execute(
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
                        1 if has_learning_need else 0,
                        needs_json,
                        learning_need_other,
                    ),
                )
                profile_exists = cur.execute(
                    "SELECT 1 FROM student_profiles WHERE student_id = ?",
                    (student_id,),
                ).fetchone()
                if profile_exists:
                    cur.execute(
                        """
                        UPDATE student_profiles
                        SET has_learning_need = ?,
                            learning_needs_json = ?,
                            learning_need_other = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE student_id = ?
                        """,
                        (
                            1 if has_learning_need else 0,
                            needs_json,
                            learning_need_other,
                            student_id,
                        ),
                    )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_aee_student(student_id)

    # ─── 4. Horários de Atendimento de Alunos no AEE ────────────────────────────

    def list_student_schedules(
        self,
        student_id: Optional[int] = None,
        employee_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT ss.*, s.name AS student_name, s.registration AS student_registration,
                   e.name AS employee_name, st.name AS support_type_name
            FROM aee_student_schedules ss
            JOIN students s ON s.student_id = ss.student_id
            JOIN employees e ON e.employee_id = ss.employee_id
            LEFT JOIN aee_support_types st ON st.support_type_id = ss.support_type_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if student_id is not None:
            clauses.append("ss.student_id = ?")
            params.append(int(student_id))
        if employee_id is not None:
            clauses.append("ss.employee_id = ?")
            params.append(int(employee_id))
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY ss.weekday, ss.start_time"
        items = self._fetch_all(query, tuple(params))
        dis_map = load_student_disabilities_map(self.db_manager, [int(i["student_id"]) for i in items])
        for item in items:
            item["id"] = item["item_id"]
            item["active"] = bool(item["active"])
            item["disabilities"] = dis_map.get(int(item["student_id"]), [])
        return items

    def get_student_schedule(self, item_id: int) -> Optional[Dict[str, Any]]:
        item = self._fetch_one(
            """
            SELECT ss.*, s.name AS student_name, s.registration AS student_registration,
                   e.name AS employee_name, st.name AS support_type_name
            FROM aee_student_schedules ss
            JOIN students s ON s.student_id = ss.student_id
            JOIN employees e ON e.employee_id = ss.employee_id
            LEFT JOIN aee_support_types st ON st.support_type_id = ss.support_type_id
            WHERE ss.item_id = ?
            """,
            (item_id,),
        )
        if item:
            item["id"] = item["item_id"]
            item["active"] = bool(item["active"])
            item["disabilities"] = load_student_disabilities_map(self.db_manager, [int(item["student_id"])]).get(
                int(item["student_id"]), []
            )
        return item

    @staticmethod
    def _check_student_schedule_overlap(
        cur: sqlite3.Cursor,
        sched: AEEStudentSchedule,
        *,
        exclude_id: Optional[int] = None,
    ) -> None:
        if not sched.active:
            return
        # BE-33: Bloqueia sobreposição de horário para mesmo estudante, profissional ou sala
        checks = [
            ("student_id = ?", sched.student_id, "o estudante"),
            ("employee_id = ?", sched.employee_id, "o profissional AEE"),
        ]
        if sched.room and sched.room.strip():
            checks.append(("LOWER(TRIM(room)) = LOWER(TRIM(?))", sched.room.strip(), f"a sala '{sched.room.strip()}'"))
        for cond, val, label in checks:
            params: List[Any] = [val, sched.weekday.value, sched.end_time, sched.start_time]
            query = f"""
                SELECT item_id, start_time, end_time
                FROM aee_student_schedules
                WHERE active = 1
                  AND {cond}
                  AND weekday = ?
                  AND start_time < ?
                  AND end_time > ?
            """
            if exclude_id is not None:
                query += " AND item_id <> ?"
                params.append(exclude_id)
            conflict = cur.execute(query, params).fetchone()
            if conflict:
                raise RuntimeError(
                    f"Choque de horário no AEE para {label} em {sched.weekday.value} "
                    f"({conflict['start_time']}–{conflict['end_time']})."
                )

    def create_student_schedule(self, sched: AEEStudentSchedule) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            self._ensure_exists(cur, "students", "student_id", sched.student_id, "Estudante não encontrado.")
            self._ensure_exists(cur, "employees", "employee_id", sched.employee_id, "Profissional AEE não encontrado.")
            if sched.support_type_id is not None:
                self._ensure_exists(
                    cur, "aee_support_types", "support_type_id", sched.support_type_id, "Tipo de suporte não encontrado."
                )
            self._check_student_schedule_overlap(cur, sched)
            cur.execute(
                """
                INSERT INTO aee_student_schedules (
                    student_id, employee_id, support_type_id, weekday, start_time, end_time, room, active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sched.student_id,
                    sched.employee_id,
                    sched.support_type_id,
                    sched.weekday.value,
                    sched.start_time,
                    sched.end_time,
                    sched.room,
                    1 if sched.active else 0,
                ),
            )
            iid = cur.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self.get_student_schedule(int(iid))
        assert res is not None
        return res

    def update_student_schedule(self, item_id: int, sched: AEEStudentSchedule) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM aee_student_schedules WHERE item_id = ?", (item_id,)).fetchone():
                return None
            self._ensure_exists(cur, "students", "student_id", sched.student_id, "Estudante não encontrado.")
            self._ensure_exists(cur, "employees", "employee_id", sched.employee_id, "Profissional AEE não encontrado.")
            if sched.support_type_id is not None:
                self._ensure_exists(
                    cur, "aee_support_types", "support_type_id", sched.support_type_id, "Tipo de suporte não encontrado."
                )
            self._check_student_schedule_overlap(cur, sched, exclude_id=item_id)
            cur.execute(
                """
                UPDATE aee_student_schedules
                SET student_id = ?, employee_id = ?, support_type_id = ?, weekday = ?,
                    start_time = ?, end_time = ?, room = ?, active = ?
                WHERE item_id = ?
                """,
                (
                    sched.student_id,
                    sched.employee_id,
                    sched.support_type_id,
                    sched.weekday.value,
                    sched.start_time,
                    sched.end_time,
                    sched.room,
                    1 if sched.active else 0,
                    item_id,
                ),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_student_schedule(item_id)

    def delete_student_schedule(self, item_id: int) -> bool:
        return self._delete_by_id("aee_student_schedules", "item_id", item_id)

    # ─── 5. Slots Disponíveis e Agendamentos / Chamados ─────────────────────────

    def list_slots(self, available_only: bool = False, service_type: Optional[str] = None) -> List[Dict[str, Any]]:
        query = """
            SELECT sl.*, e.name AS employee_name, e.role AS employee_role
            FROM aee_availability_slots sl
            JOIN employees e ON e.employee_id = sl.employee_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if available_only:
            clauses.append("sl.is_available = 1")
        if service_type:
            clauses.append("sl.service_type = ?")
            params.append(service_type.strip().upper())
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY sl.slot_date, sl.start_time"
        items = self._fetch_all(query, tuple(params))
        for item in items:
            item["id"] = item["slot_id"]
            item["is_available"] = bool(item["is_available"])
        return items

    def get_slot(self, slot_id: int) -> Optional[Dict[str, Any]]:
        item = self._fetch_one(
            """
            SELECT sl.*, e.name AS employee_name, e.role AS employee_role
            FROM aee_availability_slots sl
            JOIN employees e ON e.employee_id = sl.employee_id
            WHERE sl.slot_id = ?
            """,
            (slot_id,),
        )
        if item:
            item["id"] = item["slot_id"]
            item["is_available"] = bool(item["is_available"])
        return item

    def create_slot(self, slot: AEEAvailabilitySlot) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            self._ensure_exists(cur, "employees", "employee_id", slot.employee_id, "Profissional AEE não encontrado.")
            cur.execute(
                """
                INSERT INTO aee_availability_slots (
                    employee_id, service_type, slot_date, start_time, end_time, target_audience, notes, is_available
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    slot.employee_id,
                    slot.service_type.value,
                    slot.slot_date,
                    slot.start_time,
                    slot.end_time,
                    slot.target_audience,
                    slot.notes,
                    1 if slot.is_available else 0,
                ),
            )
            sid = cur.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self.get_slot(int(sid))
        assert res is not None
        return res

    def update_slot(self, slot_id: int, slot: AEEAvailabilitySlot) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM aee_availability_slots WHERE slot_id = ?", (slot_id,)).fetchone():
                return None
            self._ensure_exists(cur, "employees", "employee_id", slot.employee_id, "Profissional AEE não encontrado.")
            cur.execute(
                """
                UPDATE aee_availability_slots
                SET employee_id = ?, service_type = ?, slot_date = ?, start_time = ?,
                    end_time = ?, target_audience = ?, notes = ?, is_available = ?
                WHERE slot_id = ?
                """,
                (
                    slot.employee_id,
                    slot.service_type.value,
                    slot.slot_date,
                    slot.start_time,
                    slot.end_time,
                    slot.target_audience,
                    slot.notes,
                    1 if slot.is_available else 0,
                    slot_id,
                ),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_slot(slot_id)

    def delete_slot(self, slot_id: int) -> bool:
        return self._delete_by_id("aee_availability_slots", "slot_id", slot_id)

    def list_appointments(
        self,
        *,
        student_id: Optional[int] = None,
        requester_role: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT ap.*, s.name AS student_name, s.registration AS student_registration,
                   e.name AS professional_name
            FROM aee_appointments ap
            LEFT JOIN students s ON s.student_id = ap.student_id
            LEFT JOIN employees e ON e.employee_id = ap.professional_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if student_id is not None:
            clauses.append("ap.student_id = ?")
            params.append(int(student_id))
        if requester_role:
            clauses.append("ap.requester_role = ?")
            params.append(requester_role.strip().upper())
        if status:
            clauses.append("ap.status = ?")
            params.append(status.strip().upper())
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY ap.appointment_date DESC, ap.appointment_id DESC"
        items = self._fetch_all(query, tuple(params))
        dis_map = load_student_disabilities_map(
            self.db_manager,
            [int(i["student_id"]) for i in items if i["student_id"] is not None],
        )
        for item in items:
            item["id"] = item["appointment_id"]
            if item["student_id"] is not None:
                item["disabilities"] = dis_map.get(int(item["student_id"]), [])
            else:
                item["disabilities"] = []
        return items

    def get_appointment(self, appointment_id: int) -> Optional[Dict[str, Any]]:
        item = self._fetch_one(
            """
            SELECT ap.*, s.name AS student_name, s.registration AS student_registration,
                   e.name AS professional_name
            FROM aee_appointments ap
            LEFT JOIN students s ON s.student_id = ap.student_id
            LEFT JOIN employees e ON e.employee_id = ap.professional_id
            WHERE ap.appointment_id = ?
            """,
            (appointment_id,),
        )
        if item:
            item["id"] = item["appointment_id"]
            item["disabilities"] = (
                load_student_disabilities_map(self.db_manager, [int(item["student_id"])]).get(int(item["student_id"]), [])
                if item["student_id"] is not None
                else []
            )
        return item

    def create_appointment(self, appt: AEEAppointment) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            conn.isolation_level = None
            conn.execute("BEGIN IMMEDIATE")
            cur = conn.cursor()
            if appt.student_id is not None:
                self._ensure_exists(cur, "students", "student_id", appt.student_id, "Estudante não encontrado.")
            if appt.professional_id is not None:
                self._ensure_exists(cur, "employees", "employee_id", appt.professional_id, "Profissional não encontrado.")

            prof_id = appt.professional_id
            appt_date = appt.appointment_date
            appt_start = appt.start_time
            appt_end = appt.end_time
            if appt.slot_id is not None:
                slot = cur.execute(
                    "SELECT * FROM aee_availability_slots WHERE slot_id = ?",
                    (appt.slot_id,),
                ).fetchone()
                if not slot:
                    raise LookupError("Horário disponibilizado (slot) não encontrado.")
                if int(slot["is_available"]) != 1:
                    raise RuntimeError("Este horário disponibilizado pelo AEE já está reservado.")

                # BE-32: Validar compatibilidade entre requester_role e target_audience do slot
                audience = (slot["target_audience"] or "TODOS").strip().upper()
                # BE-36: os códigos de perfil do agendamento são os de AEERequesterRole (AEE_TEACHER,
                # TEACHER, PARENT, STUDENT); antes a tabela usava "AEE"/"AEE_TEAM" e não tinha
                # PAIS_ESTUDANTES, um dos três públicos aceitos na criação da vaga
                allowed_by_audience = {
                    "TODOS": {"TEACHER", "PARENT", "STUDENT", "AEE_TEACHER"},
                    "DOCENTES": {"TEACHER", "AEE_TEACHER"},
                    "PAIS_ESTUDANTES": {"PARENT", "STUDENT", "AEE_TEACHER"},
                }
                audience_labels = {"TODOS": "todos", "DOCENTES": "docentes", "PAIS_ESTUDANTES": "famílias e estudantes"}
                if audience in allowed_by_audience and appt.requester_role.value not in allowed_by_audience[audience]:
                    raise PermissionError(
                        f"Este horário é reservado para {audience_labels[audience]} e não pode ser agendado pelo seu perfil."
                    )

                # BE-32: Validar consistência de data e horário com o slot selecionado
                if (
                    appt_date != slot["slot_date"]
                    or appt_start != slot["start_time"]
                    or appt_end != slot["end_time"]
                ):
                    raise ValueError(
                        f"Data e horário do agendamento ({appt_date} {appt_start}–{appt_end}) "
                        f"devem coincidir com o slot reservado ({slot['slot_date']} {slot['start_time']}–{slot['end_time']})."
                    )

                prof_id = prof_id or slot["employee_id"]
                cur.execute(
                    "UPDATE aee_availability_slots SET is_available = 0 WHERE slot_id = ?",
                    (appt.slot_id,),
                )

            cur.execute(
                """
                INSERT INTO aee_appointments (
                    requester_role, requester_id, requester_name, student_id, slot_id, professional_id,
                    requested_service, appointment_date, start_time, end_time, justification, status, team_response
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    appt.requester_role.value,
                    appt.requester_id,
                    appt.requester_name,
                    appt.student_id,
                    appt.slot_id,
                    prof_id,
                    appt.requested_service.value,
                    appt.appointment_date,
                    appt.start_time,
                    appt.end_time,
                    appt.justification,
                    appt.status.value,
                    appt.team_response,
                ),
            )
            aid = cur.lastrowid
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except Exception:
                pass
            raise
        finally:
            conn.close()
        res = self.get_appointment(int(aid))
        assert res is not None
        return res

    def update_appointment(
        self,
        appointment_id: int,
        *,
        status: Optional[str] = None,
        team_response: Optional[str] = None,
        professional_id: Optional[int] = None,
        appointment_date: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        justification: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            existing = cur.execute(
                "SELECT * FROM aee_appointments WHERE appointment_id = ?",
                (appointment_id,),
            ).fetchone()
            if not existing:
                return None

            if professional_id is not None:
                self._ensure_exists(cur, "employees", "employee_id", professional_id, "Profissional não encontrado.")

            new_status = status or existing["status"]
            cur.execute(
                """
                UPDATE aee_appointments
                SET status = ?, team_response = ?, professional_id = ?,
                    appointment_date = ?, start_time = ?, end_time = ?,
                    justification = ?, updated_at = CURRENT_TIMESTAMP
                WHERE appointment_id = ?
                """,
                (
                    new_status,
                    team_response if team_response is not None else existing["team_response"],
                    professional_id if professional_id is not None else existing["professional_id"],
                    appointment_date or existing["appointment_date"],
                    start_time or existing["start_time"],
                    end_time or existing["end_time"],
                    justification or existing["justification"],
                    appointment_id,
                ),
            )
            if existing["slot_id"] is not None and new_status == "CANCELADO":
                cur.execute(
                    "UPDATE aee_availability_slots SET is_available = 1 WHERE slot_id = ?",
                    (existing["slot_id"],),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_appointment(appointment_id)

    def delete_appointment(self, appointment_id: int) -> bool:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            existing = cur.execute(
                "SELECT slot_id FROM aee_appointments WHERE appointment_id = ?",
                (appointment_id,),
            ).fetchone()
            if not existing:
                return False
            cur.execute("DELETE FROM aee_appointments WHERE appointment_id = ?", (appointment_id,))
            if existing["slot_id"] is not None:
                cur.execute(
                    "UPDATE aee_availability_slots SET is_available = 1 WHERE slot_id = ?",
                    (existing["slot_id"],),
                )
            conn.commit()
            return True
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ─── 6. Atendimentos Realizados e Relatório Multi-Filtro ────────────────────

    def _build_sessions_query(self, filters: Dict[str, Any]) -> Tuple[str, List[Any]]:
        query = """
            SELECT DISTINCT sl.*, s.name AS student_name, s.registration AS student_registration,
                   e.name AS professional_name, st.name AS support_type_name,
                   c.classroom_id, c.year AS series_year, c.identifier AS classroom_identifier, c.shift AS classroom_shift
            FROM aee_session_logs sl
            JOIN students s ON s.student_id = sl.student_id
            JOIN employees e ON e.employee_id = sl.professional_id
            LEFT JOIN aee_support_types st ON st.support_type_id = sl.support_type_id
            LEFT JOIN classroom_enrollments ce ON ce.student_id = sl.student_id AND ce.status = 'ACTIVE'
            LEFT JOIN classrooms c ON c.classroom_id = ce.classroom_id
            LEFT JOIN student_disabilities sd ON sd.student_id = sl.student_id
        """
        clauses: List[str] = []
        params: List[Any] = []

        mapping = (
            ("student_id", "sl.student_id = ?", int),
            ("classroom_id", "c.classroom_id = ?", int),
            ("academic_year", "sl.academic_year = ?", int),
            ("month", "sl.month = ?", int),
            ("bimester", "sl.bimester = ?", int),
            ("semester", "sl.semester = ?", int),
            ("support_type_id", "sl.support_type_id = ?", int),
            ("professional_id", "sl.professional_id = ?", int),
        )
        for key, expr, caster in mapping:
            if filters.get(key) is not None:
                clauses.append(expr)
                params.append(caster(filters[key]))
        if filters.get("series_year"):
            clauses.append("LOWER(COALESCE(c.year, '')) LIKE ?")
            params.append(f"%{str(filters['series_year']).strip().lower()}%")
        if filters.get("disability_category"):
            clauses.append("sd.category = ?")
            params.append(str(filters["disability_category"]).strip().upper())
        if filters.get("present") is not None:
            clauses.append("sl.present = ?")
            params.append(1 if filters["present"] else 0)

        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY sl.session_date DESC, sl.session_id DESC"
        return query, params

    def list_sessions(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        query, params = self._build_sessions_query(filters or {})
        items = self._fetch_all(query, tuple(params))
        dis_map = load_student_disabilities_map(self.db_manager, [int(i["student_id"]) for i in items])
        for item in items:
            item["id"] = item["session_id"]
            item["present"] = bool(item["present"])
            item["classroom_label"] = (
                classroom_label(item["series_year"], item["classroom_identifier"], item["classroom_shift"])
                if item.get("series_year")
                else "Sem enturmação"
            )
            item["disabilities"] = dis_map.get(int(item["student_id"]), [])
        return items

    def get_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        items = self._fetch_all(
            """
            SELECT sl.*, s.name AS student_name, s.registration AS student_registration,
                   e.name AS professional_name, st.name AS support_type_name
            FROM aee_session_logs sl
            JOIN students s ON s.student_id = sl.student_id
            JOIN employees e ON e.employee_id = sl.professional_id
            LEFT JOIN aee_support_types st ON st.support_type_id = sl.support_type_id
            WHERE sl.session_id = ?
            """,
            (session_id,),
        )
        if not items:
            return None
        item = items[0]
        item["id"] = item["session_id"]
        item["present"] = bool(item["present"])
        item["disabilities"] = load_student_disabilities_map(self.db_manager, [int(item["student_id"])]).get(
            int(item["student_id"]), []
        )
        return item

    def create_session(self, sess: AEESessionLog) -> Dict[str, Any]:
        month = int(sess.session_date.split("-")[1])
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            self._ensure_exists(cur, "students", "student_id", sess.student_id, "Estudante não encontrado.")
            self._ensure_exists(cur, "employees", "employee_id", sess.professional_id, "Profissional AEE não encontrado.")
            if sess.support_type_id is not None:
                self._ensure_exists(
                    cur, "aee_support_types", "support_type_id", sess.support_type_id, "Tipo de suporte não encontrado."
                )
            cur.execute(
                """
                INSERT INTO aee_session_logs (
                    student_id, professional_id, support_type_id, session_date, academic_year,
                    month, bimester, semester, present, summary, evolution_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sess.student_id,
                    sess.professional_id,
                    sess.support_type_id,
                    sess.session_date,
                    sess.academic_year,
                    month,
                    sess.bimester,
                    sess.semester,
                    1 if sess.present else 0,
                    sess.summary,
                    sess.evolution_notes,
                ),
            )
            sid = cur.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self.get_session(int(sid))
        assert res is not None
        return res

    def update_session(self, session_id: int, sess: AEESessionLog) -> Optional[Dict[str, Any]]:
        month = int(sess.session_date.split("-")[1])
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM aee_session_logs WHERE session_id = ?", (session_id,)).fetchone():
                return None
            self._ensure_exists(cur, "students", "student_id", sess.student_id, "Estudante não encontrado.")
            self._ensure_exists(cur, "employees", "employee_id", sess.professional_id, "Profissional AEE não encontrado.")
            if sess.support_type_id is not None:
                self._ensure_exists(
                    cur, "aee_support_types", "support_type_id", sess.support_type_id, "Tipo de suporte não encontrado."
                )
            cur.execute(
                """
                UPDATE aee_session_logs
                SET student_id = ?, professional_id = ?, support_type_id = ?, session_date = ?,
                    academic_year = ?, month = ?, bimester = ?, semester = ?, present = ?,
                    summary = ?, evolution_notes = ?
                WHERE session_id = ?
                """,
                (
                    sess.student_id,
                    sess.professional_id,
                    sess.support_type_id,
                    sess.session_date,
                    sess.academic_year,
                    month,
                    sess.bimester,
                    sess.semester,
                    1 if sess.present else 0,
                    sess.summary,
                    sess.evolution_notes,
                    session_id,
                ),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_session(session_id)

    def delete_session(self, session_id: int) -> bool:
        return self._delete_by_id("aee_session_logs", "session_id", session_id)

    def query_attendance_report(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        sessions = self.list_sessions(filters)
        total = len(sessions)
        present_count = sum(1 for s in sessions if s["present"])
        absent_count = total - present_count
        distinct_students = len({s["student_id"] for s in sessions})
        by_bimester: Dict[str, int] = {}
        for s in sessions:
            key = str(s["bimester"])
            by_bimester[key] = by_bimester.get(key, 0) + 1
        return {
            "filters": filters or {},
            "summary": {
                "total_sessions": total,
                "present_sessions": present_count,
                "absent_sessions": absent_count,
                "attendance_rate": round((present_count / total) * 100.0, 2) if total else 0.0,
                "distinct_students": distinct_students,
                "sessions_by_bimester": by_bimester,
            },
            "items": sessions,
        }

    # ─── 7. Mensagens e Documentos Compartilhados ───────────────────────────────

    def list_messages(self, student_id: Optional[int] = None, role: Optional[str] = None) -> List[Dict[str, Any]]:
        query = """
            SELECT m.*, s.name AS student_name
            FROM aee_messages m
            LEFT JOIN students s ON s.student_id = m.student_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if student_id is not None:
            clauses.append("m.student_id = ?")
            params.append(int(student_id))
        if role:
            norm = role.strip().upper()
            clauses.append("(m.sender_role = ? OR m.recipient_role = ?)")
            params.extend([norm, norm])
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY m.message_id DESC"
        items = self._fetch_all(query, tuple(params))
        for item in items:
            item["id"] = item["message_id"]
            item["is_read"] = bool(item["is_read"])
        return items

    def create_message(self, data: Dict[str, Any]) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if data.get("student_id") is not None:
                self._ensure_exists(cur, "students", "student_id", int(data["student_id"]), "Estudante não encontrado.")
            if data.get("appointment_id") is not None:
                self._ensure_exists(
                    cur, "aee_appointments", "appointment_id", int(data["appointment_id"]), "Agendamento não encontrado."
                )
            cur.execute(
                """
                INSERT INTO aee_messages (
                    sender_role, sender_id, sender_name, recipient_role,
                    student_id, appointment_id, subject, content
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["sender_role"],
                    data.get("sender_id"),
                    data["sender_name"],
                    data["recipient_role"],
                    data.get("student_id"),
                    data.get("appointment_id"),
                    data["subject"],
                    data["content"],
                ),
            )
            mid = cur.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self._fetch_one(
            "SELECT m.*, s.name AS student_name FROM aee_messages m LEFT JOIN students s ON s.student_id = m.student_id WHERE m.message_id = ?",
            (int(mid),),
        )
        assert res is not None
        res["id"] = res["message_id"]
        res["is_read"] = bool(res["is_read"])
        return res

    def mark_message_read(self, message_id: int) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM aee_messages WHERE message_id = ?", (message_id,)).fetchone():
                return None
            cur.execute("UPDATE aee_messages SET is_read = 1 WHERE message_id = ?", (message_id,))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self._fetch_one("SELECT * FROM aee_messages WHERE message_id = ?", (message_id,))
        assert res is not None
        res["id"] = res["message_id"]
        res["is_read"] = bool(res["is_read"])
        return res

    def delete_message(self, message_id: int) -> bool:
        return self._delete_by_id("aee_messages", "message_id", message_id)

    def list_shared_documents(
        self,
        student_id: Optional[int] = None,
        sender_role: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT d.*, s.name AS student_name
            FROM aee_shared_documents d
            LEFT JOIN students s ON s.student_id = d.student_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if student_id is not None:
            clauses.append("d.student_id = ?")
            params.append(int(student_id))
        if sender_role:
            clauses.append("d.sender_role = ?")
            params.append(sender_role.strip().upper())
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY d.doc_id DESC"
        items = self._fetch_all(query, tuple(params))
        for item in items:
            item["id"] = item["doc_id"]
            item.pop("storage_path", None)
        return items

    def find_shared_document(self, doc_id: int) -> Optional[Dict[str, Any]]:
        item = self._fetch_one("SELECT * FROM aee_shared_documents WHERE doc_id = ?", (doc_id,))
        if item:
            item["id"] = item["doc_id"]
        return item

    def create_shared_document(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if doc.get("student_id") is not None:
                self._ensure_exists(cur, "students", "student_id", int(doc["student_id"]), "Estudante não encontrado.")
            cur.execute(
                """
                INSERT INTO aee_shared_documents (
                    sender_role, sender_id, sender_name, student_id, subject_name,
                    title, description, justification, file_name, mime_type,
                    file_size, storage_path, sha256, accessibility_status, accessible_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc["sender_role"],
                    doc.get("sender_id"),
                    doc["sender_name"],
                    doc.get("student_id"),
                    doc.get("subject_name"),
                    doc["title"],
                    doc.get("description"),
                    doc.get("justification"),
                    doc["file_name"],
                    doc["mime_type"],
                    int(doc["file_size"]),
                    doc["storage_path"],
                    doc["sha256"],
                    doc.get("accessibility_status", "PENDENTE"),
                    doc.get("accessible_notes"),
                ),
            )
            did = cur.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        saved = self.find_shared_document(int(did))
        assert saved is not None
        saved.pop("storage_path", None)
        return saved

    def update_shared_document(
        self,
        doc_id: int,
        *,
        accessibility_status: str,
        accessible_notes: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM aee_shared_documents WHERE doc_id = ?", (doc_id,)).fetchone():
                return None
            cur.execute(
                """
                UPDATE aee_shared_documents
                SET accessibility_status = ?, accessible_notes = ?, updated_at = CURRENT_TIMESTAMP
                WHERE doc_id = ?
                """,
                (accessibility_status, accessible_notes, doc_id),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self.find_shared_document(doc_id)
        if res:
            res.pop("storage_path", None)
        return res

    def delete_shared_document(self, doc_id: int) -> bool:
        return self._delete_by_id("aee_shared_documents", "doc_id", doc_id)

    # ─── 8. PEI e Relatório Anual do PEI ────────────────────────────────────────

    @staticmethod
    def _hydrate_pei(row: Dict[str, Any]) -> Dict[str, Any]:
        row["id"] = row["pei_id"]
        try:
            row["curricular_adaptations"] = json.loads(row.get("curricular_adaptations_json") or "[]")
        except Exception:
            row["curricular_adaptations"] = []
        row.pop("curricular_adaptations_json", None)
        return row

    def list_pei_plans(
        self,
        student_id: Optional[int] = None,
        academic_year: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT p.*, s.name AS student_name, s.registration AS student_registration,
                   e.name AS responsible_aee_name
            FROM aee_pei_plans p
            JOIN students s ON s.student_id = p.student_id
            JOIN employees e ON e.employee_id = p.responsible_aee_employee_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if student_id is not None:
            clauses.append("p.student_id = ?")
            params.append(int(student_id))
        if academic_year is not None:
            clauses.append("p.academic_year = ?")
            params.append(int(academic_year))
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY p.academic_year DESC, p.pei_id DESC"
        rows = self._fetch_all(query, tuple(params))
        dis_map = load_student_disabilities_map(self.db_manager, [int(r["student_id"]) for r in rows])
        return [
            {**self._hydrate_pei(r), "disabilities": dis_map.get(int(r["student_id"]), [])}
            for r in rows
        ]

    def get_pei_plan(self, pei_id: int) -> Optional[Dict[str, Any]]:
        row = self._fetch_one(
            """
            SELECT p.*, s.name AS student_name, s.registration AS student_registration,
                   e.name AS responsible_aee_name
            FROM aee_pei_plans p
            JOIN students s ON s.student_id = p.student_id
            JOIN employees e ON e.employee_id = p.responsible_aee_employee_id
            WHERE p.pei_id = ?
            """,
            (pei_id,),
        )
        if not row:
            return None
        hydrated = self._hydrate_pei(row)
        hydrated["disabilities"] = load_student_disabilities_map(self.db_manager, [int(row["student_id"])]).get(
            int(row["student_id"]), []
        )
        return hydrated

    def create_pei_plan(self, pei: PEIPlan) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            self._ensure_exists(cur, "students", "student_id", pei.student_id, "Estudante não encontrado.")
            self._ensure_exists(
                cur, "employees", "employee_id", pei.responsible_aee_employee_id, "Docente AEE não encontrado."
            )
            cur.execute(
                """
                INSERT INTO aee_pei_plans (
                    student_id, academic_year, responsible_aee_employee_id, school_name,
                    regular_teacher_name, support_professionals, case_study_anamnesis,
                    cid_or_diagnosis, external_therapies, communication_profile,
                    student_strengths, barriers_identified, aee_plan_strategies,
                    assistive_technologies, srm_activities, weekly_frequency,
                    curricular_adaptations_json, short_term_goals, medium_term_goals,
                    long_term_goals, family_agreements, evaluation_criteria,
                    monitoring_notes, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pei.student_id,
                    pei.academic_year,
                    pei.responsible_aee_employee_id,
                    pei.school_name,
                    pei.regular_teacher_name,
                    pei.support_professionals,
                    pei.case_study_anamnesis,
                    pei.cid_or_diagnosis,
                    pei.external_therapies,
                    pei.communication_profile,
                    pei.student_strengths,
                    pei.barriers_identified,
                    pei.aee_plan_strategies,
                    pei.assistive_technologies,
                    pei.srm_activities,
                    pei.weekly_frequency,
                    json.dumps(pei.curricular_adaptations, ensure_ascii=False),
                    pei.short_term_goals,
                    pei.medium_term_goals,
                    pei.long_term_goals,
                    pei.family_agreements,
                    pei.evaluation_criteria,
                    pei.monitoring_notes,
                    pei.status.value,
                ),
            )
            pid = cur.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self.get_pei_plan(int(pid))
        assert res is not None
        return res

    def update_pei_plan(self, pei_id: int, pei: PEIPlan) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM aee_pei_plans WHERE pei_id = ?", (pei_id,)).fetchone():
                return None
            self._ensure_exists(cur, "students", "student_id", pei.student_id, "Estudante não encontrado.")
            self._ensure_exists(
                cur, "employees", "employee_id", pei.responsible_aee_employee_id, "Docente AEE não encontrado."
            )
            cur.execute(
                """
                UPDATE aee_pei_plans
                SET student_id = ?, academic_year = ?, responsible_aee_employee_id = ?, school_name = ?,
                    regular_teacher_name = ?, support_professionals = ?, case_study_anamnesis = ?,
                    cid_or_diagnosis = ?, external_therapies = ?, communication_profile = ?,
                    student_strengths = ?, barriers_identified = ?, aee_plan_strategies = ?,
                    assistive_technologies = ?, srm_activities = ?, weekly_frequency = ?,
                    curricular_adaptations_json = ?, short_term_goals = ?, medium_term_goals = ?,
                    long_term_goals = ?, family_agreements = ?, evaluation_criteria = ?,
                    monitoring_notes = ?, status = ?, updated_at = CURRENT_TIMESTAMP
                WHERE pei_id = ?
                """,
                (
                    pei.student_id,
                    pei.academic_year,
                    pei.responsible_aee_employee_id,
                    pei.school_name,
                    pei.regular_teacher_name,
                    pei.support_professionals,
                    pei.case_study_anamnesis,
                    pei.cid_or_diagnosis,
                    pei.external_therapies,
                    pei.communication_profile,
                    pei.student_strengths,
                    pei.barriers_identified,
                    pei.aee_plan_strategies,
                    pei.assistive_technologies,
                    pei.srm_activities,
                    pei.weekly_frequency,
                    json.dumps(pei.curricular_adaptations, ensure_ascii=False),
                    pei.short_term_goals,
                    pei.medium_term_goals,
                    pei.long_term_goals,
                    pei.family_agreements,
                    pei.evaluation_criteria,
                    pei.monitoring_notes,
                    pei.status.value,
                    pei_id,
                ),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_pei_plan(pei_id)

    def delete_pei_plan(self, pei_id: int) -> bool:
        return self._delete_by_id("aee_pei_plans", "pei_id", pei_id)

    def list_annual_reports(
        self,
        student_id: Optional[int] = None,
        academic_year: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT r.*, s.name AS student_name, s.registration AS student_registration,
                   e.name AS responsible_aee_name
            FROM aee_pei_annual_reports r
            JOIN students s ON s.student_id = r.student_id
            JOIN employees e ON e.employee_id = r.responsible_aee_employee_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if student_id is not None:
            clauses.append("r.student_id = ?")
            params.append(int(student_id))
        if academic_year is not None:
            clauses.append("r.academic_year = ?")
            params.append(int(academic_year))
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY r.academic_year DESC, r.report_id DESC"
        rows = self._fetch_all(query, tuple(params))
        dis_map = load_student_disabilities_map(self.db_manager, [int(r["student_id"]) for r in rows])
        for r in rows:
            r["id"] = r["report_id"]
            r["disabilities"] = dis_map.get(int(r["student_id"]), [])
        return rows

    def get_annual_report(self, report_id: int) -> Optional[Dict[str, Any]]:
        row = self._fetch_one(
            """
            SELECT r.*, s.name AS student_name, s.registration AS student_registration,
                   e.name AS responsible_aee_name
            FROM aee_pei_annual_reports r
            JOIN students s ON s.student_id = r.student_id
            JOIN employees e ON e.employee_id = r.responsible_aee_employee_id
            WHERE r.report_id = ?
            """,
            (report_id,),
        )
        if not row:
            return None
        row["id"] = row["report_id"]
        row["disabilities"] = load_student_disabilities_map(self.db_manager, [int(row["student_id"])]).get(
            int(row["student_id"]), []
        )
        return row

    def create_annual_report(self, rep: PEIAnnualReport) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            self._ensure_exists(cur, "students", "student_id", rep.student_id, "Estudante não encontrado.")
            self._ensure_exists(
                cur, "employees", "employee_id", rep.responsible_aee_employee_id, "Docente AEE não encontrado."
            )
            if rep.pei_id is not None:
                self._ensure_exists(cur, "aee_pei_plans", "pei_id", rep.pei_id, "PEI vinculado não encontrado.")
            cur.execute(
                """
                INSERT INTO aee_pei_annual_reports (
                    student_id, academic_year, pei_id, responsible_aee_employee_id,
                    regular_teacher_name, attendance_period, weekly_frequency,
                    initial_cognitive_synthesis, initial_communication_synthesis,
                    initial_motor_synthesis, initial_socioaffective_synthesis,
                    pei_objectives_summary, aee_actions_and_resources,
                    regular_class_and_family_articulation, academic_progress,
                    autonomy_and_socialization_progress, persistent_challenges,
                    conclusive_opinion, referrals_and_recommendations
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rep.student_id,
                    rep.academic_year,
                    rep.pei_id,
                    rep.responsible_aee_employee_id,
                    rep.regular_teacher_name,
                    rep.attendance_period,
                    rep.weekly_frequency,
                    rep.initial_cognitive_synthesis,
                    rep.initial_communication_synthesis,
                    rep.initial_motor_synthesis,
                    rep.initial_socioaffective_synthesis,
                    rep.pei_objectives_summary,
                    rep.aee_actions_and_resources,
                    rep.regular_class_and_family_articulation,
                    rep.academic_progress,
                    rep.autonomy_and_socialization_progress,
                    rep.persistent_challenges,
                    rep.conclusive_opinion.value,
                    rep.referrals_and_recommendations,
                ),
            )
            rid = cur.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self.get_annual_report(int(rid))
        assert res is not None
        return res

    def update_annual_report(self, report_id: int, rep: PEIAnnualReport) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM aee_pei_annual_reports WHERE report_id = ?", (report_id,)).fetchone():
                return None
            self._ensure_exists(cur, "students", "student_id", rep.student_id, "Estudante não encontrado.")
            self._ensure_exists(
                cur, "employees", "employee_id", rep.responsible_aee_employee_id, "Docente AEE não encontrado."
            )
            if rep.pei_id is not None:
                self._ensure_exists(cur, "aee_pei_plans", "pei_id", rep.pei_id, "PEI vinculado não encontrado.")
            cur.execute(
                """
                UPDATE aee_pei_annual_reports
                SET student_id = ?, academic_year = ?, pei_id = ?, responsible_aee_employee_id = ?,
                    regular_teacher_name = ?, attendance_period = ?, weekly_frequency = ?,
                    initial_cognitive_synthesis = ?, initial_communication_synthesis = ?,
                    initial_motor_synthesis = ?, initial_socioaffective_synthesis = ?,
                    pei_objectives_summary = ?, aee_actions_and_resources = ?,
                    regular_class_and_family_articulation = ?, academic_progress = ?,
                    autonomy_and_socialization_progress = ?, persistent_challenges = ?,
                    conclusive_opinion = ?, referrals_and_recommendations = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE report_id = ?
                """,
                (
                    rep.student_id,
                    rep.academic_year,
                    rep.pei_id,
                    rep.responsible_aee_employee_id,
                    rep.regular_teacher_name,
                    rep.attendance_period,
                    rep.weekly_frequency,
                    rep.initial_cognitive_synthesis,
                    rep.initial_communication_synthesis,
                    rep.initial_motor_synthesis,
                    rep.initial_socioaffective_synthesis,
                    rep.pei_objectives_summary,
                    rep.aee_actions_and_resources,
                    rep.regular_class_and_family_articulation,
                    rep.academic_progress,
                    rep.autonomy_and_socialization_progress,
                    rep.persistent_challenges,
                    rep.conclusive_opinion.value,
                    rep.referrals_and_recommendations,
                    report_id,
                ),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_annual_report(report_id)

    def delete_annual_report(self, report_id: int) -> bool:
        return self._delete_by_id("aee_pei_annual_reports", "report_id", report_id)

    # ─── 9. Professor Regente: Alunos com Deficiência, Práticas e Estratégias ───

    def list_students_with_disabilities_for_teacher(
        self,
        teacher_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT DISTINCT s.student_id
            FROM students s
            JOIN student_disabilities sd ON sd.student_id = s.student_id
            LEFT JOIN classroom_enrollments ce ON ce.student_id = s.student_id AND ce.status = 'ACTIVE'
            LEFT JOIN classrooms c ON c.classroom_id = ce.classroom_id
            WHERE s.active = 1
        """
        params: Tuple[Any, ...] = ()
        if teacher_id is not None:
            query += " AND (c.teacher_id = ? OR c.classroom_id IS NOT NULL)"
            params = (int(teacher_id),)
        rows = self._fetch_all(query, params)
        items: List[Dict[str, Any]] = []
        for row in rows:
            dossier = self.get_aee_student(int(row["student_id"]))
            if dossier:
                items.append(dossier)
        items.sort(key=lambda item: item["name"].lower())
        return items

    def list_inclusive_practices(
        self,
        student_id: Optional[int] = None,
        teacher_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT p.*, s.name AS student_name, s.registration AS student_registration
            FROM aee_inclusive_practices p
            JOIN students s ON s.student_id = p.student_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if student_id is not None:
            clauses.append("p.student_id = ?")
            params.append(int(student_id))
        if teacher_id is not None:
            clauses.append("p.teacher_id = ?")
            params.append(int(teacher_id))
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY p.practice_date DESC, p.practice_id DESC"
        items = self._fetch_all(query, tuple(params))
        dis_map = load_student_disabilities_map(self.db_manager, [int(i["student_id"]) for i in items])
        for item in items:
            item["id"] = item["practice_id"]
            item["disabilities"] = dis_map.get(int(item["student_id"]), [])
        return items

    def get_inclusive_practice(self, practice_id: int) -> Optional[Dict[str, Any]]:
        item = self._fetch_one(
            """
            SELECT p.*, s.name AS student_name, s.registration AS student_registration
            FROM aee_inclusive_practices p
            JOIN students s ON s.student_id = p.student_id
            WHERE p.practice_id = ?
            """,
            (practice_id,),
        )
        if item:
            item["id"] = item["practice_id"]
        return item

    def create_inclusive_practice(self, prac: InclusivePractice) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            self._ensure_exists(cur, "students", "student_id", prac.student_id, "Estudante não encontrado.")
            if prac.teacher_id is not None:
                self._ensure_exists(cur, "teachers", "teacher_id", prac.teacher_id, "Docente não encontrado.")
            if prac.classroom_id is not None:
                self._ensure_exists(cur, "classrooms", "classroom_id", prac.classroom_id, "Turma não encontrada.")
            cur.execute(
                """
                INSERT INTO aee_inclusive_practices (
                    student_id, teacher_id, teacher_name, classroom_id, subject,
                    academic_year, practice_date, practice_title, adapted_methodology,
                    accessibility_resources_used, student_engagement, observations
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    prac.student_id,
                    prac.teacher_id,
                    prac.teacher_name,
                    prac.classroom_id,
                    prac.subject,
                    prac.academic_year,
                    prac.practice_date,
                    prac.practice_title,
                    prac.adapted_methodology,
                    prac.accessibility_resources_used,
                    prac.student_engagement,
                    prac.observations,
                ),
            )
            pid = cur.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self.get_inclusive_practice(int(pid))
        assert res is not None
        return res

    def update_inclusive_practice(self, practice_id: int, prac: InclusivePractice) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM aee_inclusive_practices WHERE practice_id = ?", (practice_id,)).fetchone():
                return None
            self._ensure_exists(cur, "students", "student_id", prac.student_id, "Estudante não encontrado.")
            cur.execute(
                """
                UPDATE aee_inclusive_practices
                SET student_id = ?, teacher_id = ?, teacher_name = ?, classroom_id = ?,
                    subject = ?, academic_year = ?, practice_date = ?, practice_title = ?,
                    adapted_methodology = ?, accessibility_resources_used = ?,
                    student_engagement = ?, observations = ?
                WHERE practice_id = ?
                """,
                (
                    prac.student_id,
                    prac.teacher_id,
                    prac.teacher_name,
                    prac.classroom_id,
                    prac.subject,
                    prac.academic_year,
                    prac.practice_date,
                    prac.practice_title,
                    prac.adapted_methodology,
                    prac.accessibility_resources_used,
                    prac.student_engagement,
                    prac.observations,
                    practice_id,
                ),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_inclusive_practice(practice_id)

    def delete_inclusive_practice(self, practice_id: int) -> bool:
        return self._delete_by_id("aee_inclusive_practices", "practice_id", practice_id)

    def list_final_strategy_reports(
        self,
        student_id: Optional[int] = None,
        teacher_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT r.*, s.name AS student_name, s.registration AS student_registration
            FROM aee_final_strategy_reports r
            JOIN students s ON s.student_id = r.student_id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if student_id is not None:
            clauses.append("r.student_id = ?")
            params.append(int(student_id))
        if teacher_id is not None:
            clauses.append("r.teacher_id = ?")
            params.append(int(teacher_id))
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY r.academic_year DESC, r.report_id DESC"
        items = self._fetch_all(query, tuple(params))
        dis_map = load_student_disabilities_map(self.db_manager, [int(i["student_id"]) for i in items])
        for item in items:
            item["id"] = item["report_id"]
            item["disabilities"] = dis_map.get(int(item["student_id"]), [])
        return items

    def get_final_strategy_report(self, report_id: int) -> Optional[Dict[str, Any]]:
        item = self._fetch_one(
            """
            SELECT r.*, s.name AS student_name, s.registration AS student_registration
            FROM aee_final_strategy_reports r
            JOIN students s ON s.student_id = r.student_id
            WHERE r.report_id = ?
            """,
            (report_id,),
        )
        if item:
            item["id"] = item["report_id"]
            item["disabilities"] = load_student_disabilities_map(self.db_manager, [int(item["student_id"])]).get(
                int(item["student_id"]), []
            )
        return item

    def create_final_strategy_report(self, rep: FinalStrategyReport) -> Dict[str, Any]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            self._ensure_exists(cur, "students", "student_id", rep.student_id, "Estudante não encontrado.")
            if rep.teacher_id is not None:
                self._ensure_exists(cur, "teachers", "teacher_id", rep.teacher_id, "Docente não encontrado.")
            if rep.classroom_id is not None:
                self._ensure_exists(cur, "classrooms", "classroom_id", rep.classroom_id, "Turma não encontrada.")
            cur.execute(
                """
                INSERT INTO aee_final_strategy_reports (
                    student_id, teacher_id, teacher_name, classroom_id, subject, academic_year,
                    strategies_summary, curricular_flexibilizations_applied,
                    evaluation_adaptations_applied, results_achieved, recommendations_next_year
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rep.student_id,
                    rep.teacher_id,
                    rep.teacher_name,
                    rep.classroom_id,
                    rep.subject,
                    rep.academic_year,
                    rep.strategies_summary,
                    rep.curricular_flexibilizations_applied,
                    rep.evaluation_adaptations_applied,
                    rep.results_achieved,
                    rep.recommendations_next_year,
                ),
            )
            rid = cur.lastrowid
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        res = self.get_final_strategy_report(int(rid))
        assert res is not None
        return res

    def update_final_strategy_report(
        self,
        report_id: int,
        rep: FinalStrategyReport,
    ) -> Optional[Dict[str, Any]]:
        conn = self.db_manager.get_connection()
        try:
            cur = conn.cursor()
            if not cur.execute(
                "SELECT 1 FROM aee_final_strategy_reports WHERE report_id = ?", (report_id,)
            ).fetchone():
                return None
            self._ensure_exists(cur, "students", "student_id", rep.student_id, "Estudante não encontrado.")
            cur.execute(
                """
                UPDATE aee_final_strategy_reports
                SET student_id = ?, teacher_id = ?, teacher_name = ?, classroom_id = ?,
                    subject = ?, academic_year = ?, strategies_summary = ?,
                    curricular_flexibilizations_applied = ?, evaluation_adaptations_applied = ?,
                    results_achieved = ?, recommendations_next_year = ?, updated_at = CURRENT_TIMESTAMP
                WHERE report_id = ?
                """,
                (
                    rep.student_id,
                    rep.teacher_id,
                    rep.teacher_name,
                    rep.classroom_id,
                    rep.subject,
                    rep.academic_year,
                    rep.strategies_summary,
                    rep.curricular_flexibilizations_applied,
                    rep.evaluation_adaptations_applied,
                    rep.results_achieved,
                    rep.recommendations_next_year,
                    report_id,
                ),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self.get_final_strategy_report(report_id)

    def delete_final_strategy_report(self, report_id: int) -> bool:
        return self._delete_by_id("aee_final_strategy_reports", "report_id", report_id)
