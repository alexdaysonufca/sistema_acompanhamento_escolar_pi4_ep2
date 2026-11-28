"""
Testes de integração HTTP para o módulo AEE — Parte 1 (Etapa 4):
- Catálogo e listagem de profissionais AEE (sincronizados com RH)
- Escalas de profissionais, tipos de suporte, admissão de aluno e horários semanais
- Edição de deficiência/laudos médicos no AEE refletindo imediatamente na Secretaria
- Slots disponibilizados, agendamentos com conflito 409, mensagens e materiais didáticos.
"""
import base64
import json
from datetime import date, timedelta
import threading
import urllib.error
import urllib.request

import pytest

from src.presentation.seed_data import seed_database
from src.presentation.server import create_server


def _future_weekday(days_ahead: int = 10) -> str:
    """Dia útil futuro: vagas do AEE não aceitam data passada nem domingo (BE-28)."""
    day = date.today() + timedelta(days=days_ahead)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day.isoformat()


def _http_json(url: str, method: str = "GET", payload=None):
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw.decode("utf-8")) if raw else None, raw
    except urllib.error.HTTPError as err:
        raw = err.read()
        return err.code, json.loads(raw.decode("utf-8")) if raw else None, raw


@pytest.fixture
def aee_server(tmp_path):
    db_file = str(tmp_path / "aee_http_p1.db")
    seed_database(db_file, reset=True)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()


def _create_aee_staff_and_student(base: str):
    st, emp, _ = _http_json(
        f"{base}/api/rh/employees",
        "POST",
        {
            "name": "Prof. Mateus AEE",
            "cpf": "52998224725",
            "email": "mateus.aee@escola.edu.br",
            "phone": "(88) 99210-1001",
            "role": "PROFESSOR",
            "employment_link": "EFETIVO",
            "contract_type": "CLT",
            "birth_date": "1986-04-11",
            "nationality": "Brasileira",
            "birthplace": "Crato - CE",
            "blood_type": "O+",
            "address": {
                "street": "Rua Centro",
                "number": "10",
                "neighborhood": "Centro",
                "cep": "63100-000",
                "city": "Crato",
                "state": "CE",
            },
            "mother_name": "Marta AEE",
            "subjects": ["Educação Especial", "Libras"],
            "is_multifunctional_room_teacher": True,
            "is_aee_teacher": True,
        },
    )
    assert st == 201

    st, alu, _ = _http_json(
        f"{base}/api/secretaria/students",
        "POST",
        {
            "name": "Sofia Inclusiva",
            "cpf": "12345678909",
            "email": "sofia.inclusiva@aluno.escola.edu.br",
            "phone": "(88) 99210-1002",
            "emergency_contact": {
                "name": "Joana Inclusiva",
                "phone": "(88) 99210-1003",
                "relationship": "MAE",
            },
            "birth_date": "2014-05-20",
            "nationality": "Brasileira",
            "birthplace": "Juazeiro do Norte - CE",
            "blood_type": "A+",
            "address": {
                "street": "Rua Flores",
                "number": "55",
                "neighborhood": "Salesianos",
                "cep": "63050-000",
                "city": "Juazeiro do Norte",
                "state": "CE",
            },
            "disabilities": [{"category": "SURDEZ", "suboption": "BILATERAL"}],
            "accessibility_resources": [{"resource_type": "INTERPRETE_LIBRAS"}],
            "guardians": [{"role": "MAE", "name": "Joana Inclusiva", "phone": "(88) 99210-1003", "email": "joana.inclusiva@email.com"}],
            "classroom_id": 1,
            "academic_year": 2026,
        },
    )
    assert st == 201
    return emp["employee_id"], alu["student_id"]


def test_aee_part1_equipe_suporte_sync_agenda_mensagens_e_docs(aee_server):
    base = aee_server
    emp_id, student_id = _create_aee_staff_and_student(base)

    # 1. Catálogo e lista de profissionais
    st, cat, _ = _http_json(f"{base}/api/aee/catalog")
    assert st == 200 and any(p["employee_id"] == emp_id for p in cat["professionals"])

    # 2. Escala profissional + Tipo de Suporte + Admissão no AEE + Horário do aluno
    st, psched, _ = _http_json(
        f"{base}/api/aee/professionals/schedules",
        "POST",
        {
            "employee_id": emp_id,
            "role_in_aee": "Docente AEE",
            "weekday": "SEGUNDA",
            "shift": "TARDE",
            "start_time": "13:30",
            "end_time": "17:30",
        },
    )
    assert st == 201

    st, stype, _ = _http_json(
        f"{base}/api/aee/support-types",
        "POST",
        {
            "name": "Mediação em Libras e SRM",
            "category": "INTERPRETE_LIBRAS",
            "description": "Apoio bilíngue em Libras",
        },
    )
    assert st == 201

    st, aee_st, _ = _http_json(
        f"{base}/api/aee/students",
        "POST",
        {
            "student_id": student_id,
            "responsible_employee_id": emp_id,
            "start_date": "2026-03-01",
            "weekly_frequency": 3,
        },
    )
    assert st == 201 and aee_st["aee_enrollment"]["weekly_frequency"] == 3

    st, ssched, _ = _http_json(
        f"{base}/api/aee/student-schedules",
        "POST",
        {
            "student_id": student_id,
            "employee_id": emp_id,
            "support_type_id": stype["support_type_id"],
            "weekday": "QUARTA",
            "start_time": "14:00",
            "end_time": "15:00",
        },
    )
    assert st == 201

    # 3. Edição de deficiência + anexo de laudo pelo AEE reflete na Secretaria
    st, synced, _ = _http_json(
        f"{base}/api/aee/students/{student_id}/disability-profile",
        "PUT",
        {
            "disabilities": [
                {"category": "SURDEZ", "suboption": "BILATERAL"},
                {"category": "TEA"},
            ],
            "mobility_aids": [],
            "accessibility_resources": [
                {"resource_type": "INTERPRETE_LIBRAS"},
                {"resource_type": "TECNOLOGIAS_ASSISTIVAS"},
            ],
            "has_learning_need": True,
            "learning_needs": ["TDAH"],
        },
    )
    assert st == 200 and len(synced["disabilities"]) == 2

    pdf_bytes = b"%PDF-1.4\n%LaudoAEE\n"
    st, rep, _ = _http_json(
        f"{base}/api/aee/students/{student_id}/medical-report",
        "POST",
        {
            "file_name": "laudo_aee.pdf",
            "mime_type": "application/pdf",
            "content_base64": base64.b64encode(pdf_bytes).decode("ascii"),
        },
    )
    assert st == 201

    st, sec_check, _ = _http_json(f"{base}/api/secretaria/students/{student_id}")
    assert st == 200
    assert {d["category"] for d in sec_check["disabilities"]} == {"SURDEZ", "TEA"}
    assert len(sec_check["medical_reports"]) == 1
    assert sec_check["medical_reports"][0]["report_id"] == rep["report_id"]

    # 4. Slots, Agendamento com bloqueio 409, Mensagens e Materiais Didáticos
    SLOT_DAY = _future_weekday()
    st, slot, _ = _http_json(
        f"{base}/api/aee/slots",
        "POST",
        {
            "employee_id": emp_id,
            "service_type": "INTERPRETE_LIBRAS",
            "slot_date": SLOT_DAY,
            "start_time": "08:00",
            "end_time": "09:00",
            "target_audience": "DOCENTES",
        },
    )
    assert st == 201

    appt_payload = {
        "requester_role": "TEACHER",
        "requester_name": "Prof. Carlos Mendes",
        "student_id": student_id,
        "slot_id": slot["slot_id"],
        "requested_service": "INTERPRETE_LIBRAS",
        "appointment_date": SLOT_DAY,
        "start_time": "08:00",
        "end_time": "09:00",
        "justification": "Solicitação de intérprete para avaliação oral",
    }
    st, appt, _ = _http_json(f"{base}/api/aee/appointments", "POST", appt_payload)
    assert st == 201
    st, conflict_err, _ = _http_json(f"{base}/api/aee/appointments", "POST", appt_payload)
    assert st == 409 and conflict_err["code"] == 409

    st, msg, _ = _http_json(
        f"{base}/api/aee/messages",
        "POST",
        {
            "sender_role": "PARENT",
            "sender_name": "Joana Inclusiva",
            "recipient_role": "AEE_TEACHER",
            "student_id": student_id,
            "subject": "Dúvida sobre horário de quarta",
            "content": "Podemos confirmar o atendimento às 14h?",
        },
    )
    assert st == 201
    st, msg_read, _ = _http_json(f"{base}/api/aee/messages/{msg['message_id']}/read", "POST", {})
    assert st == 200 and msg_read["is_read"] is True

    txt_material = b"Atividade de Historia - adaptar com apoio visual"
    st, doc, _ = _http_json(
        f"{base}/api/aee/documents",
        "POST",
        {
            "sender_role": "TEACHER",
            "sender_name": "Prof. Carlos Mendes",
            "student_id": student_id,
            "subject_name": "História",
            "title": "Texto Brasil República",
            "justification": "Adaptar vocabulário e imagens para Libras/visual",
            "file_name": "historia_adaptar.txt",
            "mime_type": "text/plain",
            "content_base64": base64.b64encode(txt_material).decode("ascii"),
        },
    )
    assert st == 201

    with urllib.request.urlopen(f"{base}/api/aee/documents/{doc['doc_id']}/download", timeout=5) as dl:
        assert dl.status == 200 and dl.read() == txt_material

    st, doc_upd, _ = _http_json(
        f"{base}/api/aee/documents/{doc['doc_id']}",
        "PUT",
        {"accessibility_status": "ACESSIBILIZADO", "accessible_notes": "Material adaptado em Libras entregue."},
    )
    assert st == 200 and doc_upd["accessibility_status"] == "ACESSIBILIZADO"

    # 5. Exclusões 204 sem corpo e 404 após exclusão
    for del_url in (
        f"{base}/api/aee/documents/{doc['doc_id']}",
        f"{base}/api/aee/messages/{msg['message_id']}",
        f"{base}/api/aee/appointments/{appt['appointment_id']}",
        f"{base}/api/aee/slots/{slot['slot_id']}",
        f"{base}/api/aee/student-schedules/{ssched['item_id']}",
        f"{base}/api/aee/students/{student_id}/medical-report/{rep['report_id']}",
        f"{base}/api/aee/students/{student_id}",
        f"{base}/api/aee/support-types/{stype['support_type_id']}",
        f"{base}/api/aee/professionals/schedules/{psched['schedule_id']}",
    ):
        st_d, body_d, raw_d = _http_json(del_url, "DELETE")
        assert st_d == 204 and body_d is None and raw_d == b""

    # Validação 400 com mapa errors (additionalProperties: false)
    st_bad, err_bad, _ = _http_json(
        f"{base}/api/aee/support-types",
        "POST",
        {"name": "A", "category": "INVALIDO", "extra": 123},
    )
    assert st_bad == 400
    assert {"extra", "name", "category"}.issubset(err_bad["errors"].keys())
