"""
Controlador REST do módulo Atendimento Educacional Especializado (AEE).
Cobre equipe/escalas, tipos de suporte, matrículas/horários AEE, sincronia inclusiva
e de laudos com a Secretaria, agendamentos, mensagens e documentos compartilhados.
"""
from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.application.aee_documents import (
    build_final_strategy_report_file,
    build_pei_annual_report_file,
    build_pei_export_file,
    get_school_name,
)
from src.domain.labels import classroom_label, label_catalog, shift_label
from src.domain.models import (
    AEEAppointment,
    AEEAppointmentStatus,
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
    RegistrationKind,
    Shift,
    Weekday,
)
from src.presentation.controllers import (
    AppContext,
    _delete_medical_report_for_owner,
    _download_medical_report_for_owner,
    _upload_medical_report_for_owner,
)
from src.presentation.validators import (
    FieldRule,
    check_academic_year,
    check_date_iso,
    check_time_hhmm,
    conflict_error_response,
    get_shared_inclusive_catalog,
    not_found_response,
    validate_inclusive_blocks,
    validate_payload,
    validation_error_response,
)


class AEEController:
    """Controlador REST completo do módulo AEE."""

    # BE-28: faixa de horário de cada turno (início mínimo e término máximo, HH:MM)
    SHIFT_TIME_RANGES = {
        "MANHA": ("06:00", "12:00"),
        "TARDE": ("12:00", "18:00"),
        "NOITE": ("18:00", "23:00"),
        "INTEGRAL": ("06:00", "23:00"),
    }

    @classmethod
    def _shift_time_error(cls, shift: str, start_time: str, end_time: str) -> Optional[str]:
        start_min, end_max = cls.SHIFT_TIME_RANGES.get(shift, ("00:00", "23:59"))
        if start_time < start_min or end_time > end_max:
            return (
                f"Horário {start_time}–{end_time} fora do turno {shift_label(shift)} "
                f"({start_min}–{end_max}). Ajuste o horário ou o turno."
            )
        return None

    def _require_active_aee(self, student_id: int, action: str) -> Optional[Dict[str, Any]]:
        """BE-29 / BE-35: PEI e registros de atendimento exigem inclusão ativa no AEE."""
        if not self.ctx.student_repo.find_by_id(student_id):
            return not_found_response("Estudante não encontrado.")
        status = self.ctx.aee_repo.get_aee_enrollment_status(student_id)
        if status != AEEStatus.ATIVO.value:
            situacao = "não está incluído no AEE" if status is None else "não está com inclusão ativa no AEE"
            message = f"Não é possível {action}: o estudante {situacao}. Inclua-o no AEE antes."
            return validation_error_response(message, {"student_id": message})
        return None

    def __init__(self, ctx: AppContext):
        self.ctx = ctx

    # ─── Catálogo & Equipe AEE ──────────────────────────────────────────────────

    def get_catalog(self) -> Dict[str, Any]:
        catalog = get_shared_inclusive_catalog()
        catalog["learning_needs"] = ["DISLEXIA", "TDAH", "DISCALCULIA", "DISGRAFIA", "TPA", "OUTRAS"]
        catalog["support_categories"] = [c.value for c in AEESupportCategory]
        catalog["weekdays"] = [w.value for w in Weekday]
        catalog["shifts"] = [s.value for s in Shift]
        catalog["service_request_types"] = [r.value for r in AEEServiceRequestType]
        catalog["appointment_statuses"] = [s.value for s in AEEAppointmentStatus]
        catalog["aee_statuses"] = [s.value for s in AEEStatus]
        catalog["requester_roles"] = [r.value for r in AEERequesterRole]
        catalog["pei_statuses"] = [s.value for s in PEIDocumentStatus]
        catalog["pei_opinions"] = [o.value for o in PEIConclusiveOpinion]
        catalog["professionals"] = self.ctx.aee_repo.list_aee_professionals()
        catalog["support_types"] = self.ctx.aee_repo.list_support_types(active_only=True)
        catalog["students"] = [
            {
                "student_id": s["student_id"],
                "name": s["name"],
                "registration": s["registration"],
                "email": s.get("email") or "",
                "phone": s.get("phone") or "",
                "emergency_contact": s.get("emergency_contact"),
                "disabilities": s.get("disabilities", []),
                "classroom": (s.get("current_enrollment") or {}).get("label") or "Sem enturmação",
            }
            for s in self.ctx.sec_student_repo.list_all({"active": True})
        ]
        catalog["classrooms"] = [
            {
                "classroom_id": c.id,
                "name": classroom_label(c.year, c.identifier, c.shift),
                "year": c.year,
                "identifier": c.identifier,
                "shift": c.shift.value,
            }
            for c in self.ctx.classroom_repo.list_all()
        ]
        return label_catalog(catalog)

    def list_professionals(self) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_aee_professionals()

    # ─── Escalas dos Profissionais do AEE ───────────────────────────────────────

    def list_professional_schedules(self, employee_id: Optional[int] = None) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_professional_schedules(employee_id)

    def get_professional_schedule(self, schedule_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.get_professional_schedule(schedule_id)
        return item or not_found_response("Escala de profissional não encontrada.")

    def _validate_prof_schedule(self, data: Dict[str, Any]) -> Tuple[Optional[AEEProfessionalSchedule], Optional[Dict[str, Any]]]:
        cleaned, err = validate_payload(
            data,
            {
                "employee_id": FieldRule("int", required=True, min_value=1),
                "role_in_aee": FieldRule("str", required=True, min_length=2),
                "weekday": FieldRule("str", required=True, choices=[w.value for w in Weekday], case_insensitive_choices=True),
                "shift": FieldRule("str", required=True, choices=[s.value for s in Shift], case_insensitive_choices=True),
                "start_time": FieldRule("str", required=True, custom_validator=check_time_hhmm),
                "end_time": FieldRule("str", required=True, custom_validator=check_time_hhmm),
                "location": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "notes": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "active": FieldRule("bool", required=False),
            },
        )
        if err:
            return None, err
        shift_error = self._shift_time_error(cleaned["shift"], cleaned["start_time"], cleaned["end_time"])
        if shift_error:
            return None, validation_error_response(shift_error, {"start_time": shift_error})
        try:
            obj = AEEProfessionalSchedule(
                employee_id=int(cleaned["employee_id"]),
                role_in_aee=cleaned["role_in_aee"],
                weekday=Weekday(cleaned["weekday"]),
                shift=Shift(cleaned["shift"]),
                start_time=cleaned["start_time"],
                end_time=cleaned["end_time"],
                location=cleaned.get("location") or "Sala de Recursos Multifuncionais",
                notes=cleaned.get("notes"),
                active=cleaned.get("active", True),
            )
            return obj, None
        except ValueError as exc:
            return None, validation_error_response(str(exc), {"end_time": str(exc)})

    def create_professional_schedule(self, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_prof_schedule(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            return self.ctx.aee_repo.create_professional_schedule(obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        except RuntimeError as exc:
            return conflict_error_response(str(exc))

    def update_professional_schedule(self, schedule_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_prof_schedule(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            updated = self.ctx.aee_repo.update_professional_schedule(schedule_id, obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        except RuntimeError as exc:
            return conflict_error_response(str(exc))
        return updated or not_found_response("Escala de profissional não encontrada.")

    def delete_professional_schedule(self, schedule_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_professional_schedule(schedule_id):
            return not_found_response("Escala de profissional não encontrada.")
        return None

    # ─── Tipos de Atividade / Suporte ───────────────────────────────────────────

    def list_support_types(self, active_only: bool = False) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_support_types(active_only)

    def get_support_type(self, type_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.get_support_type(type_id)
        return item or not_found_response("Tipo de suporte/atividade não encontrado.")

    def _validate_support_type(self, data: Dict[str, Any]) -> Tuple[Optional[AEESupportType], Optional[Dict[str, Any]]]:
        cleaned, err = validate_payload(
            data,
            {
                "name": FieldRule("str", required=True, min_length=3),
                "category": FieldRule(
                    "str",
                    required=True,
                    choices=[c.value for c in AEESupportCategory],
                    case_insensitive_choices=True,
                ),
                "description": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "active": FieldRule("bool", required=False),
            },
        )
        if err:
            return None, err
        return (
            AEESupportType(
                name=cleaned["name"],
                category=AEESupportCategory(cleaned["category"]),
                description=cleaned.get("description") or "",
                active=cleaned.get("active", True),
            ),
            None,
        )

    def create_support_type(self, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_support_type(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            return self.ctx.aee_repo.create_support_type(obj)
        except sqlite3.IntegrityError:
            return conflict_error_response("Já existe um tipo de suporte/atividade com este nome.")

    def update_support_type(self, type_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_support_type(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            updated = self.ctx.aee_repo.update_support_type(type_id, obj)
        except sqlite3.IntegrityError:
            return conflict_error_response("Já existe outro tipo de suporte/atividade com este nome.")
        return updated or not_found_response("Tipo de suporte/atividade não encontrado.")

    def delete_support_type(self, type_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_support_type(type_id):
            return not_found_response("Tipo de suporte/atividade não encontrado.")
        return None

    # ─── Estudantes no AEE, Deficiência Sincronizada e Laudos ──────────────────

    def list_students(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_aee_students(filters)

    def get_student(self, student_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.get_aee_student(student_id)
        return item or not_found_response("Estudante não encontrado.")

    def _validate_enrollment(self, data: Dict[str, Any], *, require_student: bool) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        return validate_payload(
            data,
            {
                "student_id": FieldRule("int", required=require_student, min_value=1),
                "responsible_employee_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "start_date": FieldRule("str", required=False, custom_validator=check_date_iso),
                "weekly_frequency": FieldRule("int", required=False, min_value=1, max_value=5),
                "status": FieldRule("str", required=False, choices=[s.value for s in AEEStatus], case_insensitive_choices=True),
                "notes": FieldRule("str", required=False, nullable=True, allow_empty=True),
            },
        )

    def enroll_student(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = self._validate_enrollment(data, require_student=True)
        if err or cleaned is None:
            return err  # type: ignore[return-value]
        # BE-30: reincluir quem já está em atendimento não cria nada novo
        if self.ctx.aee_repo.get_aee_enrollment_status(int(cleaned["student_id"])) == AEEStatus.ATIVO.value:
            return conflict_error_response(
                "Estudante já está em atendimento no AEE. Para alterar dados da inclusão, use a edição (PUT)."
            )
        try:
            enr = AEEStudentEnrollment(
                student_id=int(cleaned["student_id"]),
                responsible_employee_id=cleaned.get("responsible_employee_id"),
                start_date=cleaned.get("start_date") or date.today().isoformat(),
                weekly_frequency=int(cleaned.get("weekly_frequency", 2)),
                status=AEEStatus(cleaned.get("status", AEEStatus.ATIVO.value)),
                notes=cleaned.get("notes"),
            )
            return self.ctx.aee_repo.upsert_aee_enrollment(enr)
        except LookupError as exc:
            return not_found_response(str(exc))
        except ValueError as exc:
            return validation_error_response(str(exc), {"_domain": str(exc)})

    def update_student_enrollment(self, student_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        existing = self.ctx.aee_repo.get_aee_student(student_id)
        if not existing:
            return not_found_response("Estudante não encontrado.")
        cleaned, err = self._validate_enrollment(data, require_student=False)
        if err or cleaned is None:
            return err  # type: ignore[return-value]
        prev = existing.get("aee_enrollment") or {}
        try:
            enr = AEEStudentEnrollment(
                student_id=student_id,
                responsible_employee_id=cleaned.get("responsible_employee_id", prev.get("responsible_employee_id")),
                start_date=cleaned.get("start_date") or prev.get("start_date") or date.today().isoformat(),
                weekly_frequency=int(cleaned.get("weekly_frequency", prev.get("weekly_frequency") or 2)),
                status=AEEStatus(cleaned.get("status") or prev.get("status") or AEEStatus.ATIVO.value),
                notes=cleaned.get("notes") if "notes" in cleaned else prev.get("notes"),
            )
            return self.ctx.aee_repo.upsert_aee_enrollment(enr)
        except LookupError as exc:
            return not_found_response(str(exc))

    def remove_student_enrollment(self, student_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_aee_enrollment(student_id):
            return not_found_response("Matrícula de acompanhamento no AEE não encontrada.")
        return None

    def update_student_disability_profile(self, student_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "disabilities": FieldRule("list", required=False),
                "mobility_aids": FieldRule("list", required=False),
                "accessibility_resources": FieldRule("list", required=False),
                "has_learning_need": FieldRule("bool", required=False),
                "learning_needs": FieldRule("list", required=False),
                "learning_need_other": FieldRule("str", required=False, nullable=True, allow_empty=True),
            },
        )
        if err or cleaned is None:
            return err  # type: ignore[return-value]

        disabilities, mobility_aids, acc_resources, inc_errors = validate_inclusive_blocks(data)
        learning_needs: Optional[List[str]] = None
        if "learning_needs" in data:
            learning_needs = []
            for item in cleaned.get("learning_needs", []):
                if not isinstance(item, str) or not item.strip():
                    inc_errors["learning_needs"] = "Cada necessidade de aprendizagem deve ser texto não vazio."
                    break
                learning_needs.append(item.strip().upper())

        has_learning = cleaned.get("has_learning_need")
        learning_other = (cleaned.get("learning_need_other") or "").strip() or None
        if has_learning is True and not (learning_needs or []) and not learning_other:
            inc_errors["learning_needs"] = "Informe ao menos uma necessidade de aprendizagem ou especifique em 'learning_need_other'."

        if inc_errors:
            return validation_error_response("Dados de deficiência/acessibilidade inválidos.", inc_errors)

        updated = self.ctx.aee_repo.sync_student_disability_profile(
            student_id,
            disabilities=disabilities,
            mobility_aids=mobility_aids,
            accessibility_resources=acc_resources,
            has_learning_need=has_learning,
            learning_needs=learning_needs,
            learning_need_other=learning_other,
        )
        return updated or not_found_response("Estudante não encontrado.")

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

    # ─── Horários Semanais de Atendimento de Alunos ─────────────────────────────

    def list_student_schedules(self, student_id: Optional[int] = None, employee_id: Optional[int] = None) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_student_schedules(student_id, employee_id)

    def get_student_schedule(self, item_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.get_student_schedule(item_id)
        return item or not_found_response("Horário de atendimento do estudante não encontrado.")

    def _validate_student_schedule(self, data: Dict[str, Any]) -> Tuple[Optional[AEEStudentSchedule], Optional[Dict[str, Any]]]:
        cleaned, err = validate_payload(
            data,
            {
                "student_id": FieldRule("int", required=True, min_value=1),
                "employee_id": FieldRule("int", required=True, min_value=1),
                "support_type_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "weekday": FieldRule("str", required=True, choices=[w.value for w in Weekday], case_insensitive_choices=True),
                "start_time": FieldRule("str", required=True, custom_validator=check_time_hhmm),
                "end_time": FieldRule("str", required=True, custom_validator=check_time_hhmm),
                "room": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "active": FieldRule("bool", required=False),
            },
        )
        if err:
            return None, err
        try:
            return (
                AEEStudentSchedule(
                    student_id=int(cleaned["student_id"]),
                    employee_id=int(cleaned["employee_id"]),
                    support_type_id=cleaned.get("support_type_id"),
                    weekday=Weekday(cleaned["weekday"]),
                    start_time=cleaned["start_time"],
                    end_time=cleaned["end_time"],
                    room=cleaned.get("room") or "Sala de Recursos Multifuncionais",
                    active=cleaned.get("active", True),
                ),
                None,
            )
        except ValueError as exc:
            return None, validation_error_response(str(exc), {"end_time": str(exc)})

    def create_student_schedule(self, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_student_schedule(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            return self.ctx.aee_repo.create_student_schedule(obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        except RuntimeError as exc:
            return conflict_error_response(str(exc))

    def update_student_schedule(self, item_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_student_schedule(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            updated = self.ctx.aee_repo.update_student_schedule(item_id, obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        except RuntimeError as exc:
            return conflict_error_response(str(exc))
        return updated or not_found_response("Horário de atendimento do estudante não encontrado.")

    def delete_student_schedule(self, item_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_student_schedule(item_id):
            return not_found_response("Horário de atendimento do estudante não encontrado.")
        return None

    # ─── Slots de Disponibilidade e Agendamentos / Chamados ─────────────────────

    def list_slots(self, available_only: bool = False, service_type: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_slots(available_only=available_only, service_type=service_type)

    def get_slot(self, slot_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.get_slot(slot_id)
        return item or not_found_response("Horário disponibilizado (slot) não encontrado.")

    def _validate_slot(
        self, data: Dict[str, Any], *, stored_date: Optional[str] = None
    ) -> Tuple[Optional[AEEAvailabilitySlot], Optional[Dict[str, Any]]]:
        cleaned, err = validate_payload(
            data,
            {
                "employee_id": FieldRule("int", required=True, min_value=1),
                "service_type": FieldRule(
                    "str",
                    required=True,
                    choices=[r.value for r in AEEServiceRequestType],
                    case_insensitive_choices=True,
                ),
                "slot_date": FieldRule("str", required=True, custom_validator=check_date_iso),
                "start_time": FieldRule("str", required=True, custom_validator=check_time_hhmm),
                "end_time": FieldRule("str", required=True, custom_validator=check_time_hhmm),
                "target_audience": FieldRule(
                    "str",
                    required=False,
                    choices=["TODOS", "DOCENTES", "PAIS_ESTUDANTES"],
                    case_insensitive_choices=True,
                ),
                "notes": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "is_available": FieldRule("bool", required=False),
            },
        )
        if err:
            return None, err
        slot_day = date.fromisoformat(cleaned["slot_date"])
        # BE-28: editar uma vaga antiga sem mudar a data (ex.: marcá-la como indisponível) continua permitido
        if cleaned["slot_date"] != stored_date:
            if slot_day < date.today():
                message = "A data da vaga já passou. Informe hoje ou uma data futura."
                return None, validation_error_response(message, {"slot_date": message})
            if slot_day.weekday() == 6:
                message = "Não há atendimento aos domingos. Escolha um dia de segunda a sábado."
                return None, validation_error_response(message, {"slot_date": message})
        try:
            return (
                AEEAvailabilitySlot(
                    employee_id=int(cleaned["employee_id"]),
                    service_type=AEEServiceRequestType(cleaned["service_type"]),
                    slot_date=cleaned["slot_date"],
                    start_time=cleaned["start_time"],
                    end_time=cleaned["end_time"],
                    target_audience=cleaned.get("target_audience") or "TODOS",
                    notes=cleaned.get("notes"),
                    is_available=cleaned.get("is_available", True),
                ),
                None,
            )
        except ValueError as exc:
            return None, validation_error_response(str(exc), {"end_time": str(exc)})

    def create_slot(self, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_slot(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            return self.ctx.aee_repo.create_slot(obj)
        except LookupError as exc:
            return not_found_response(str(exc))

    def update_slot(self, slot_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_slot(data, stored_date=self.ctx.aee_repo.get_slot_date(slot_id))
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            updated = self.ctx.aee_repo.update_slot(slot_id, obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        return updated or not_found_response("Horário disponibilizado (slot) não encontrado.")

    def delete_slot(self, slot_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_slot(slot_id):
            return not_found_response("Horário disponibilizado (slot) não encontrado.")
        return None

    def list_appointments(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        filters = filters or {}
        return self.ctx.aee_repo.list_appointments(
            student_id=filters.get("student_id"),
            requester_role=filters.get("requester_role"),
            status=filters.get("status"),
        )

    def get_appointment(self, appointment_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.get_appointment(appointment_id)
        return item or not_found_response("Agendamento no AEE não encontrado.")

    def create_appointment(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "requester_role": FieldRule(
                    "str",
                    required=True,
                    choices=[r.value for r in AEERequesterRole],
                    case_insensitive_choices=True,
                ),
                "requester_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "requester_name": FieldRule("str", required=True, min_length=2),
                "student_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "slot_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "professional_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "requested_service": FieldRule(
                    "str",
                    required=True,
                    choices=[r.value for r in AEEServiceRequestType],
                    case_insensitive_choices=True,
                ),
                "appointment_date": FieldRule("str", required=False, custom_validator=check_date_iso),
                "start_time": FieldRule("str", required=False, custom_validator=check_time_hhmm),
                "end_time": FieldRule("str", required=False, custom_validator=check_time_hhmm),
                "justification": FieldRule("str", required=True, min_length=3),
            },
        )
        if err:
            return err

        # DOC-01: ao reservar uma vaga (slot_id), data e horário vêm da própria vaga quando omitidos
        time_fields = ("appointment_date", "start_time", "end_time")
        if cleaned.get("slot_id"):
            slot = self.ctx.aee_repo.get_slot(int(cleaned["slot_id"]))
            if not slot:
                return not_found_response("Horário disponibilizado (slot) não encontrado.")
            slot_values = {"appointment_date": slot["slot_date"], "start_time": slot["start_time"], "end_time": slot["end_time"]}
            for key in time_fields:
                cleaned.setdefault(key, slot_values[key])
        else:
            missing = {k: f"O campo '{k}' é obrigatório quando não há vaga (slot_id)." for k in time_fields if not cleaned.get(k)}
            if missing:
                return validation_error_response("Informe a data e o horário do agendamento.", missing)

        try:
            appt = AEEAppointment(
                requester_role=AEERequesterRole(cleaned["requester_role"]),
                requester_id=cleaned.get("requester_id"),
                requester_name=cleaned["requester_name"],
                student_id=cleaned.get("student_id"),
                slot_id=cleaned.get("slot_id"),
                professional_id=cleaned.get("professional_id"),
                requested_service=AEEServiceRequestType(cleaned["requested_service"]),
                appointment_date=cleaned["appointment_date"],
                start_time=cleaned["start_time"],
                end_time=cleaned["end_time"],
                justification=cleaned["justification"],
            )
            return self.ctx.aee_repo.create_appointment(appt)
        except LookupError as exc:
            return not_found_response(str(exc))
        except PermissionError as exc:
            return {
                "error": str(exc),
                "mensagem": str(exc),
                "code": 403,
            }
        except RuntimeError as exc:
            return conflict_error_response(str(exc))
        except ValueError as exc:
            err_key = "slot_id" if "slot" in str(exc).lower() else "end_time"
            return validation_error_response(str(exc), {err_key: str(exc)})

    def update_appointment(self, appointment_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "status": FieldRule(
                    "str",
                    required=False,
                    choices=[s.value for s in AEEAppointmentStatus],
                    case_insensitive_choices=True,
                ),
                "team_response": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "professional_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "appointment_date": FieldRule("str", required=False, custom_validator=check_date_iso),
                "start_time": FieldRule("str", required=False, custom_validator=check_time_hhmm),
                "end_time": FieldRule("str", required=False, custom_validator=check_time_hhmm),
                "justification": FieldRule("str", required=False, min_length=3),
            },
            require_any=True,
        )
        if err:
            return err

        if cleaned.get("start_time") and cleaned.get("end_time") and cleaned["start_time"] >= cleaned["end_time"]:
            return validation_error_response(
                "Horário final deve ser posterior ao inicial.",
                {"end_time": "Horário final deve ser posterior ao inicial."},
            )
        try:
            updated = self.ctx.aee_repo.update_appointment(
                appointment_id,
                status=cleaned.get("status"),
                team_response=cleaned.get("team_response"),
                professional_id=cleaned.get("professional_id"),
                appointment_date=cleaned.get("appointment_date"),
                start_time=cleaned.get("start_time"),
                end_time=cleaned.get("end_time"),
                justification=cleaned.get("justification"),
            )
        except LookupError as exc:
            return not_found_response(str(exc))
        return updated or not_found_response("Agendamento no AEE não encontrado.")

    def delete_appointment(self, appointment_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_appointment(appointment_id):
            return not_found_response("Agendamento no AEE não encontrado.")
        return None

    # ─── Mensagens e Documentos / Materiais Didáticos ───────────────────────────

    def list_messages(self, student_id: Optional[int] = None, role: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_messages(student_id=student_id, role=role)

    def create_message(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "sender_role": FieldRule(
                    "str",
                    required=True,
                    choices=[r.value for r in AEERequesterRole],
                    case_insensitive_choices=True,
                ),
                "sender_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "sender_name": FieldRule("str", required=True, min_length=2),
                "recipient_role": FieldRule(
                    "str",
                    required=True,
                    choices=[r.value for r in AEERequesterRole],
                    case_insensitive_choices=True,
                ),
                "student_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "appointment_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "subject": FieldRule("str", required=True, min_length=2),
                "content": FieldRule("str", required=True, min_length=2),
            },
        )
        if err:
            return err
        try:
            return self.ctx.aee_repo.create_message(cleaned)
        except LookupError as exc:
            return not_found_response(str(exc))

    def mark_message_read(self, message_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.mark_message_read(message_id)
        return item or not_found_response("Mensagem não encontrada.")

    def delete_message(self, message_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_message(message_id):
            return not_found_response("Mensagem não encontrada.")
        return None

    def list_documents(self, student_id: Optional[int] = None, sender_role: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_shared_documents(student_id=student_id, sender_role=sender_role)

    def upload_document(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "sender_role": FieldRule(
                    "str",
                    required=True,
                    choices=[r.value for r in AEERequesterRole],
                    case_insensitive_choices=True,
                ),
                "sender_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "sender_name": FieldRule("str", required=True, min_length=2),
                "student_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "subject_name": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "title": FieldRule("str", required=True, min_length=2),
                "description": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "justification": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "file_name": FieldRule("str", required=True, min_length=1, max_length=255),
                "mime_type": FieldRule(
                    "str",
                    required=True,
                    choices=[
                        "application/pdf",
                        "image/png",
                        "image/jpeg",
                        "image/jpg",
                        "text/plain",
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    ],
                    case_insensitive_choices=True,
                ),
                "content_base64": FieldRule("str", required=True, min_length=4),
            },
        )
        if err:
            return err

        # BE-31: Validar existência do estudante ANTES de gravar arquivo físico em disco
        target_student_id = cleaned.get("student_id")
        if target_student_id is not None and not self.ctx.student_repo.find_by_id(int(target_student_id)):
            return not_found_response("Estudante não encontrado.")

        owner_key = int(target_student_id or 0)
        rel_path: Optional[str] = None
        try:
            clean_name, mime, rel_path, size, sha256 = self.ctx.medical_storage.save_shared_document(
                owner_id=owner_key,
                file_name=cleaned["file_name"],
                mime_type=cleaned["mime_type"],
                content_base64=cleaned["content_base64"],
            )
            return self.ctx.aee_repo.create_shared_document(
                {
                    **cleaned,
                    "file_name": clean_name,
                    "mime_type": mime,
                    "file_size": size,
                    "storage_path": rel_path,
                    "sha256": sha256,
                }
            )
        except LookupError as exc:
            if rel_path:
                self.ctx.medical_storage.delete_report(rel_path)
            return not_found_response(str(exc))
        except ValueError as exc:
            if rel_path:
                self.ctx.medical_storage.delete_report(rel_path)
            return validation_error_response("Arquivo enviado para o AEE inválido.", {"_file": str(exc)})
        except Exception:
            if rel_path:
                self.ctx.medical_storage.delete_report(rel_path)
            raise
        except LookupError as exc:
            return not_found_response(str(exc))

    def download_document(
        self,
        doc_id: int,
    ) -> Tuple[Optional[bytes], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        meta = self.ctx.aee_repo.find_shared_document(doc_id)
        if not meta:
            return None, None, not_found_response("Documento não encontrado.")
        try:
            content = self.ctx.medical_storage.read_report(meta["storage_path"])
        except FileNotFoundError:
            return None, None, not_found_response("Arquivo físico do documento não encontrado.")
        return content, meta, None

    def update_document(self, doc_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned, err = validate_payload(
            data,
            {
                "accessibility_status": FieldRule(
                    "str",
                    required=True,
                    choices=["PENDENTE", "EM_ADAPTACAO", "ACESSIBILIZADO"],
                    case_insensitive_choices=True,
                ),
                "accessible_notes": FieldRule("str", required=False, nullable=True, allow_empty=True),
            },
        )
        if err:
            return err
        updated = self.ctx.aee_repo.update_shared_document(
            doc_id,
            accessibility_status=cleaned["accessibility_status"],
            accessible_notes=cleaned.get("accessible_notes"),
        )
        return updated or not_found_response("Documento não encontrado.")

    def delete_document(self, doc_id: int) -> Optional[Dict[str, Any]]:
        meta = self.ctx.aee_repo.find_shared_document(doc_id)
        if not meta:
            return not_found_response("Documento não encontrado.")
        self.ctx.aee_repo.delete_shared_document(doc_id)
        self.ctx.medical_storage.delete_report(meta["storage_path"])
        return None

    # ─── Atendimentos Realizados & Relatório Multi-Filtro ───────────────────────

    def list_sessions(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_sessions(filters)

    def get_session(self, session_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.get_session(session_id)
        return item or not_found_response("Atendimento no AEE não encontrado.")

    def _validate_session(self, data: Dict[str, Any]) -> Tuple[Optional[AEESessionLog], Optional[Dict[str, Any]]]:
        cleaned, err = validate_payload(
            data,
            {
                "student_id": FieldRule("int", required=True, min_value=1),
                "professional_id": FieldRule("int", required=True, min_value=1),
                "support_type_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "session_date": FieldRule("str", required=True, custom_validator=check_date_iso),
                "bimester": FieldRule("int", required=False, min_value=1, max_value=4),
                "semester": FieldRule("int", required=False, min_value=1, max_value=2),
                "academic_year": FieldRule("int", required=False, custom_validator=check_academic_year),
                "present": FieldRule("bool", required=False),
                "summary": FieldRule("str", required=True, min_length=3),
                "evolution_notes": FieldRule("str", required=False, nullable=True, allow_empty=True),
            },
        )
        if err or cleaned is None:
            return None, err

        dt = date.fromisoformat(cleaned["session_date"])
        if dt > date.today():
            message = "A data do atendimento não pode estar no futuro: registre o atendimento depois que ele ocorrer."
            return None, validation_error_response(message, {"session_date": message})
        inactive = self._require_active_aee(int(cleaned["student_id"]), "registrar o atendimento")
        if inactive:
            return None, inactive
        month = dt.month
        bimester = int(cleaned.get("bimester") or ((month - 1) // 3) + 1)
        semester = int(cleaned.get("semester") or (1 if month <= 6 else 2))
        academic_year = int(cleaned.get("academic_year") or dt.year)
        try:
            return (
                AEESessionLog(
                    student_id=int(cleaned["student_id"]),
                    professional_id=int(cleaned["professional_id"]),
                    support_type_id=cleaned.get("support_type_id"),
                    session_date=cleaned["session_date"],
                    academic_year=academic_year,
                    bimester=bimester,
                    semester=semester,
                    present=cleaned.get("present", True),
                    summary=cleaned["summary"],
                    evolution_notes=cleaned.get("evolution_notes"),
                ),
                None,
            )
        except ValueError as exc:
            return None, validation_error_response(str(exc), {"_domain": str(exc)})

    def create_session(self, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_session(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            return self.ctx.aee_repo.create_session(obj)
        except LookupError as exc:
            return not_found_response(str(exc))

    def update_session(self, session_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_session(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            updated = self.ctx.aee_repo.update_session(session_id, obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        return updated or not_found_response("Atendimento no AEE não encontrado.")

    def delete_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_session(session_id):
            return not_found_response("Atendimento no AEE não encontrado.")
        return None

    def get_attendance_report(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return self.ctx.aee_repo.query_attendance_report(filters)

    # ─── Helper Compartilhado de Exportação de Arquivos ─────────────────────────

    def _export_document(
        self,
        get_item_fn: Callable[[int], Optional[Dict[str, Any]]],
        builder_fn: Callable[[Dict[str, Any], Dict[str, Any], str], Tuple[bytes, str, str]],
        item_id: int,
        format_type: str,
        not_found_msg: str,
    ) -> Tuple[Optional[bytes], Optional[str], Optional[str], Optional[Dict[str, Any]]]:
        item = get_item_fn(item_id)
        if not item:
            return None, None, None, not_found_response(not_found_msg)
        fmt = (format_type or "html").strip().lower()
        if fmt not in {"html", "doc", "md"}:
            return (
                None,
                None,
                None,
                validation_error_response(
                    "Formato de exportação inválido.",
                    {"format": "Valores permitidos: html, doc ou md."},
                ),
            )
        student = self.ctx.sec_student_repo.find_by_id(int(item["student_id"])) or {
            "name": item.get("student_name", "Estudante"),
            "registration": item.get("student_registration", ""),
            "disabilities": item.get("disabilities", []),
        }
        # BE-26: a frequência semanal do documento vem da inclusão do aluno no AEE
        aee_student = self.ctx.aee_repo.get_aee_student(int(item["student_id"])) or {}
        if aee_student.get("aee_enrollment"):
            student = {**student, "aee_enrollment": aee_student["aee_enrollment"]}
        content, mime, fname = builder_fn(item, student, fmt)
        return content, mime, fname, None

    # ─── PEI (Plano Educacional Individualizado) ────────────────────────────────

    def list_pei_plans(self, student_id: Optional[int] = None, academic_year: Optional[int] = None) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_pei_plans(student_id=student_id, academic_year=academic_year)

    def get_pei_plan(self, pei_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.get_pei_plan(pei_id)
        return item or not_found_response("PEI não encontrado.")

    def _validate_pei(self, data: Dict[str, Any]) -> Tuple[Optional[PEIPlan], Optional[Dict[str, Any]]]:
        cleaned, err = validate_payload(
            data,
            {
                "student_id": FieldRule("int", required=True, min_value=1),
                "academic_year": FieldRule("int", required=True, custom_validator=check_academic_year),
                "responsible_aee_employee_id": FieldRule("int", required=True, min_value=1),
                "school_name": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "regular_teacher_name": FieldRule("str", required=True, min_length=3),
                "support_professionals": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "case_study_anamnesis": FieldRule("str", required=True, min_length=3),
                "cid_or_diagnosis": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "external_therapies": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "communication_profile": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "student_strengths": FieldRule("str", required=True, min_length=3),
                "barriers_identified": FieldRule("str", required=True, min_length=3),
                "aee_plan_strategies": FieldRule("str", required=True, min_length=3),
                "assistive_technologies": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "srm_activities": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "weekly_frequency": FieldRule("int", required=False, min_value=1, max_value=5),
                "curricular_adaptations": FieldRule("list", required=False),
                "short_term_goals": FieldRule("str", required=True, min_length=3),
                "medium_term_goals": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "long_term_goals": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "family_agreements": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "evaluation_criteria": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "monitoring_notes": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "status": FieldRule(
                    "str",
                    required=False,
                    choices=[s.value for s in PEIDocumentStatus],
                    case_insensitive_choices=True,
                ),
            },
        )
        if err or cleaned is None:
            return None, err

        adaptations: List[Dict[str, str]] = []
        adapt_errors: Dict[str, str] = {}
        for idx, item in enumerate(cleaned.get("curricular_adaptations", [])):
            c_item, item_err = validate_payload(
                item,
                {
                    "subject": FieldRule("str", required=True, min_length=2),
                    "adjusted_objectives": FieldRule("str", required=True, min_length=2),
                    "methodological_strategies": FieldRule("str", required=True, min_length=2),
                    "adapted_evaluation": FieldRule("str", required=True, min_length=2),
                },
            )
            if item_err:
                for k, v in item_err["errors"].items():
                    adapt_errors[f"curricular_adaptations[{idx}].{k}"] = v
            elif c_item:
                adaptations.append(c_item)

        if adapt_errors:
            return None, validation_error_response("Adaptações curriculares do PEI inválidas.", adapt_errors)

        try:
            return (
                PEIPlan(
                    student_id=int(cleaned["student_id"]),
                    academic_year=int(cleaned["academic_year"]),
                    responsible_aee_employee_id=int(cleaned["responsible_aee_employee_id"]),
                    school_name=cleaned.get("school_name") or get_school_name(),
                    regular_teacher_name=cleaned["regular_teacher_name"],
                    support_professionals=cleaned.get("support_professionals"),
                    case_study_anamnesis=cleaned["case_study_anamnesis"],
                    cid_or_diagnosis=cleaned.get("cid_or_diagnosis"),
                    external_therapies=cleaned.get("external_therapies"),
                    communication_profile=cleaned.get("communication_profile"),
                    student_strengths=cleaned["student_strengths"],
                    barriers_identified=cleaned["barriers_identified"],
                    aee_plan_strategies=cleaned["aee_plan_strategies"],
                    assistive_technologies=cleaned.get("assistive_technologies"),
                    srm_activities=cleaned.get("srm_activities"),
                    weekly_frequency=int(cleaned.get("weekly_frequency") or 2),
                    curricular_adaptations=adaptations,
                    short_term_goals=cleaned["short_term_goals"],
                    medium_term_goals=cleaned.get("medium_term_goals"),
                    long_term_goals=cleaned.get("long_term_goals"),
                    family_agreements=cleaned.get("family_agreements"),
                    evaluation_criteria=cleaned.get("evaluation_criteria"),
                    monitoring_notes=cleaned.get("monitoring_notes"),
                    status=PEIDocumentStatus(cleaned.get("status") or PEIDocumentStatus.PUBLICADO.value),
                ),
                None,
            )
        except ValueError as exc:
            return None, validation_error_response(str(exc), {"_domain": str(exc)})

    def create_pei_plan(self, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_pei(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        inactive = self._require_active_aee(obj.student_id, "criar o PEI")
        if inactive:
            return inactive
        try:
            return self.ctx.aee_repo.create_pei_plan(obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        except sqlite3.IntegrityError:
            return conflict_error_response("Já existe PEI cadastrado para este estudante neste ano letivo.")

    def update_pei_plan(self, pei_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_pei(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            updated = self.ctx.aee_repo.update_pei_plan(pei_id, obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        except sqlite3.IntegrityError:
            return conflict_error_response("Já existe outro PEI cadastrado para este estudante neste ano letivo.")
        return updated or not_found_response("PEI não encontrado.")

    def delete_pei_plan(self, pei_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_pei_plan(pei_id):
            return not_found_response("PEI não encontrado.")
        return None

    def export_pei_plan(self, pei_id: int, format_type: str = "html"):
        return self._export_document(
            self.ctx.aee_repo.get_pei_plan,
            build_pei_export_file,
            pei_id,
            format_type,
            "PEI não encontrado.",
        )

    # ─── Relatório Anual do PEI ─────────────────────────────────────────────────

    def list_annual_reports(self, student_id: Optional[int] = None, academic_year: Optional[int] = None) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_annual_reports(student_id=student_id, academic_year=academic_year)

    def get_annual_report(self, report_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.get_annual_report(report_id)
        return item or not_found_response("Relatório anual do PEI não encontrado.")

    def _validate_annual_report(self, data: Dict[str, Any]) -> Tuple[Optional[PEIAnnualReport], Optional[Dict[str, Any]]]:
        cleaned, err = validate_payload(
            data,
            {
                "student_id": FieldRule("int", required=True, min_value=1),
                "academic_year": FieldRule("int", required=True, custom_validator=check_academic_year),
                "pei_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "responsible_aee_employee_id": FieldRule("int", required=True, min_value=1),
                "regular_teacher_name": FieldRule("str", required=True, min_length=3),
                "attendance_period": FieldRule("str", required=True, min_length=3),
                "weekly_frequency": FieldRule("int", required=False, min_value=1, max_value=5),
                "initial_cognitive_synthesis": FieldRule("str", required=True, min_length=3),
                "initial_communication_synthesis": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "initial_motor_synthesis": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "initial_socioaffective_synthesis": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "pei_objectives_summary": FieldRule("str", required=True, min_length=3),
                "aee_actions_and_resources": FieldRule("str", required=True, min_length=3),
                "regular_class_and_family_articulation": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "academic_progress": FieldRule("str", required=True, min_length=3),
                "autonomy_and_socialization_progress": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "persistent_challenges": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "conclusive_opinion": FieldRule(
                    "str",
                    required=False,
                    choices=[o.value for o in PEIConclusiveOpinion],
                    case_insensitive_choices=True,
                ),
                "referrals_and_recommendations": FieldRule("str", required=False, nullable=True, allow_empty=True),
            },
        )
        if err or cleaned is None:
            return None, err
        try:
            return (
                PEIAnnualReport(
                    student_id=int(cleaned["student_id"]),
                    academic_year=int(cleaned["academic_year"]),
                    pei_id=cleaned.get("pei_id"),
                    responsible_aee_employee_id=int(cleaned["responsible_aee_employee_id"]),
                    regular_teacher_name=cleaned["regular_teacher_name"],
                    attendance_period=cleaned["attendance_period"],
                    weekly_frequency=int(cleaned.get("weekly_frequency") or 2),
                    initial_cognitive_synthesis=cleaned["initial_cognitive_synthesis"],
                    initial_communication_synthesis=cleaned.get("initial_communication_synthesis"),
                    initial_motor_synthesis=cleaned.get("initial_motor_synthesis"),
                    initial_socioaffective_synthesis=cleaned.get("initial_socioaffective_synthesis"),
                    pei_objectives_summary=cleaned["pei_objectives_summary"],
                    aee_actions_and_resources=cleaned["aee_actions_and_resources"],
                    regular_class_and_family_articulation=cleaned.get("regular_class_and_family_articulation"),
                    academic_progress=cleaned["academic_progress"],
                    autonomy_and_socialization_progress=cleaned.get("autonomy_and_socialization_progress"),
                    persistent_challenges=cleaned.get("persistent_challenges"),
                    conclusive_opinion=PEIConclusiveOpinion(
                        cleaned.get("conclusive_opinion") or PEIConclusiveOpinion.PERMANENCIA_AEE.value
                    ),
                    referrals_and_recommendations=cleaned.get("referrals_and_recommendations"),
                ),
                None,
            )
        except ValueError as exc:
            return None, validation_error_response(str(exc), {"_domain": str(exc)})

    def create_annual_report(self, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_annual_report(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        # O relatório anual fecha o ano: vale para inclusão ativa ou já concluída, nunca sem inclusão
        if self.ctx.aee_repo.get_aee_enrollment_status(obj.student_id) is None:
            inactive = self._require_active_aee(obj.student_id, "criar o relatório anual")
            if inactive:
                return inactive
        try:
            return self.ctx.aee_repo.create_annual_report(obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        except sqlite3.IntegrityError:
            return conflict_error_response("Já existe Relatório Anual do PEI para este aluno neste ano letivo.")

    def update_annual_report(self, report_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_annual_report(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            updated = self.ctx.aee_repo.update_annual_report(report_id, obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        except sqlite3.IntegrityError:
            return conflict_error_response("Já existe outro Relatório Anual do PEI para este aluno neste ano letivo.")
        return updated or not_found_response("Relatório anual do PEI não encontrado.")

    def delete_annual_report(self, report_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_annual_report(report_id):
            return not_found_response("Relatório anual do PEI não encontrado.")
        return None

    def export_annual_report(self, report_id: int, format_type: str = "html"):
        return self._export_document(
            self.ctx.aee_repo.get_annual_report,
            build_pei_annual_report_file,
            report_id,
            format_type,
            "Relatório anual do PEI não encontrado.",
        )

    # ─── Professor Regente: Alunos com Deficiência, Práticas e Estratégias ─────

    def list_teacher_students_with_disabilities(self, teacher_id: Optional[int] = None) -> Any:
        # BE-34: Validar existência de teacher_id quando informado
        if teacher_id is not None and not self.ctx.teacher_repo.find_by_id(int(teacher_id)):
            return not_found_response("Professor não encontrado.")
        return self.ctx.aee_repo.list_students_with_disabilities_for_teacher(teacher_id)

    def list_inclusive_practices(self, student_id: Optional[int] = None, teacher_id: Optional[int] = None) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_inclusive_practices(student_id=student_id, teacher_id=teacher_id)

    def get_inclusive_practice(self, practice_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.get_inclusive_practice(practice_id)
        return item or not_found_response("Prática educacional acessível não encontrada.")

    def _validate_practice(self, data: Dict[str, Any]) -> Tuple[Optional[InclusivePractice], Optional[Dict[str, Any]]]:
        cleaned, err = validate_payload(
            data,
            {
                "student_id": FieldRule("int", required=True, min_value=1),
                "teacher_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "teacher_name": FieldRule("str", required=True, min_length=2),
                "classroom_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "subject": FieldRule("str", required=True, min_length=2),
                "academic_year": FieldRule("int", required=False, custom_validator=check_academic_year),
                "practice_date": FieldRule("str", required=True, custom_validator=check_date_iso),
                "practice_title": FieldRule("str", required=True, min_length=3),
                "adapted_methodology": FieldRule("str", required=True, min_length=3),
                "accessibility_resources_used": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "student_engagement": FieldRule("str", required=False, nullable=True, allow_empty=True),
                "observations": FieldRule("str", required=False, nullable=True, allow_empty=True),
            },
        )
        if err or cleaned is None:
            return None, err
        dt_year = int(cleaned.get("academic_year") or date.fromisoformat(cleaned["practice_date"]).year)
        try:
            return (
                InclusivePractice(
                    student_id=int(cleaned["student_id"]),
                    teacher_id=cleaned.get("teacher_id"),
                    teacher_name=cleaned["teacher_name"],
                    classroom_id=cleaned.get("classroom_id"),
                    subject=cleaned["subject"],
                    academic_year=dt_year,
                    practice_date=cleaned["practice_date"],
                    practice_title=cleaned["practice_title"],
                    adapted_methodology=cleaned["adapted_methodology"],
                    accessibility_resources_used=cleaned.get("accessibility_resources_used"),
                    student_engagement=cleaned.get("student_engagement"),
                    observations=cleaned.get("observations"),
                ),
                None,
            )
        except ValueError as exc:
            return None, validation_error_response(str(exc), {"_domain": str(exc)})

    def create_inclusive_practice(self, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_practice(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            return self.ctx.aee_repo.create_inclusive_practice(obj)
        except LookupError as exc:
            return not_found_response(str(exc))

    def update_inclusive_practice(self, practice_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_practice(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            updated = self.ctx.aee_repo.update_inclusive_practice(practice_id, obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        return updated or not_found_response("Prática educacional acessível não encontrada.")

    def delete_inclusive_practice(self, practice_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_inclusive_practice(practice_id):
            return not_found_response("Prática educacional acessível não encontrada.")
        return None

    def list_final_strategy_reports(self, student_id: Optional[int] = None, teacher_id: Optional[int] = None) -> List[Dict[str, Any]]:
        return self.ctx.aee_repo.list_final_strategy_reports(student_id=student_id, teacher_id=teacher_id)

    def get_final_strategy_report(self, report_id: int) -> Dict[str, Any]:
        item = self.ctx.aee_repo.get_final_strategy_report(report_id)
        return item or not_found_response("Relatório final de estratégias não encontrado.")

    def _validate_final_strategy(self, data: Dict[str, Any]) -> Tuple[Optional[FinalStrategyReport], Optional[Dict[str, Any]]]:
        cleaned, err = validate_payload(
            data,
            {
                "student_id": FieldRule("int", required=True, min_value=1),
                "teacher_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "teacher_name": FieldRule("str", required=True, min_length=2),
                "classroom_id": FieldRule("int", required=False, nullable=True, min_value=1),
                "subject": FieldRule("str", required=True, min_length=2),
                "academic_year": FieldRule("int", required=True, custom_validator=check_academic_year),
                "strategies_summary": FieldRule("str", required=True, min_length=3),
                "curricular_flexibilizations_applied": FieldRule("str", required=True, min_length=3),
                "evaluation_adaptations_applied": FieldRule("str", required=True, min_length=3),
                "results_achieved": FieldRule("str", required=True, min_length=3),
                "recommendations_next_year": FieldRule("str", required=False, nullable=True, allow_empty=True),
            },
        )
        if err or cleaned is None:
            return None, err
        try:
            return (
                FinalStrategyReport(
                    student_id=int(cleaned["student_id"]),
                    teacher_id=cleaned.get("teacher_id"),
                    teacher_name=cleaned["teacher_name"],
                    classroom_id=cleaned.get("classroom_id"),
                    subject=cleaned["subject"],
                    academic_year=int(cleaned["academic_year"]),
                    strategies_summary=cleaned["strategies_summary"],
                    curricular_flexibilizations_applied=cleaned["curricular_flexibilizations_applied"],
                    evaluation_adaptations_applied=cleaned["evaluation_adaptations_applied"],
                    results_achieved=cleaned["results_achieved"],
                    recommendations_next_year=cleaned.get("recommendations_next_year"),
                ),
                None,
            )
        except ValueError as exc:
            return None, validation_error_response(str(exc), {"_domain": str(exc)})

    def create_final_strategy_report(self, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_final_strategy(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            return self.ctx.aee_repo.create_final_strategy_report(obj)
        except LookupError as exc:
            return not_found_response(str(exc))

    def update_final_strategy_report(self, report_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        obj, err = self._validate_final_strategy(data)
        if err or obj is None:
            return err  # type: ignore[return-value]
        try:
            updated = self.ctx.aee_repo.update_final_strategy_report(report_id, obj)
        except LookupError as exc:
            return not_found_response(str(exc))
        return updated or not_found_response("Relatório final de estratégias não encontrado.")

    def delete_final_strategy_report(self, report_id: int) -> Optional[Dict[str, Any]]:
        if not self.ctx.aee_repo.delete_final_strategy_report(report_id):
            return not_found_response("Relatório final de estratégias não encontrado.")
        return None

    def export_final_strategy_report(self, report_id: int, format_type: str = "html"):
        return self._export_document(
            self.ctx.aee_repo.get_final_strategy_report,
            build_final_strategy_report_file,
            report_id,
            format_type,
            "Relatório final de estratégias não encontrado.",
        )
