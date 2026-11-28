"""
Testes de regressão da Etapa 3 (PLANO_DE_ACAO_CORRECOES_UX_QA.md).
Cobre BE-16, BE-22, BE-30, BE-31, BE-32, BE-33, BE-34, BE-35, BE-36, BE-37
e novas categorias SURDOCEGUEIRA e DEFICIENCIA_MULTIPLA.
"""
import base64
import http.client
import json
from datetime import date, timedelta
import threading
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import quote

import pytest

from src.presentation.seed_data import ensure_database_initialized
from src.presentation.server import create_server


def _future_weekday(days_ahead: int = 10) -> str:
    """Dia útil futuro: vagas do AEE não aceitam data passada nem domingo (BE-28)."""
    day = date.today() + timedelta(days=days_ahead)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day.isoformat()


@pytest.fixture(scope="module")
def etapa3_server(tmp_path_factory):
    tmp_dir = tmp_path_factory.mktemp("etapa3_http")
    db_file = tmp_dir / "school_etapa3.db"
    ensure_database_initialized(str(db_file))
    server = create_server(host="127.0.0.1", port=0, db_path=str(db_file))
    host, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield host, port, tmp_dir
    server.shutdown()
    server.server_close()
    thread.join(timeout=3)


def _req(
    host: str,
    port: int,
    method: str,
    path: str,
    payload: Optional[Dict[str, Any]] = None,
) -> Tuple[int, Any]:
    hdrs = {"Accept": "application/json"}
    body = None
    if payload is not None:
        hdrs["Content-Type"] = "application/json"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    conn = http.client.HTTPConnection(host, port, timeout=10)
    try:
        conn.request(method, quote(path, safe="/?&=:+"), body=body, headers=hdrs)
        resp = conn.getresponse()
        raw = resp.read()
        if not raw:
            return resp.status, None
        ct = (resp.getheader("Content-Type") or "").lower()
        if "json" in ct:
            return resp.status, json.loads(raw.decode("utf-8"))
        return resp.status, raw.decode("utf-8", errors="replace")
    finally:
        conn.close()


def test_be16_be22_mandatory_phone_email_emergency_contact_and_new_disabilities(etapa3_server):
    host, port, _ = etapa3_server

    # BE-16: POST /api/students e /api/parents exigem phone obrigatório
    st_no_phone, err_s = _req(
        host,
        port,
        "POST",
        "/api/students",
        {"name": "Sem Telefone", "registration": "2026551", "email": "sem.tel@escola.edu.br"},
    )
    assert st_no_phone == 400
    assert "phone" in err_s["errors"]

    st_p_no_phone, err_p = _req(
        host,
        port,
        "POST",
        "/api/parents",
        {"name": "Pai Sem Telefone", "email": "pai.semtel@email.com", "cpf": "52998224725"},
    )
    assert st_p_no_phone == 400
    assert "phone" in err_p["errors"]

    # BE-22: Secretaria exige phone, email, emergency_contact e phone/email dos responsáveis
    base_sec = {
        "name": "Estudante Completo Etapa3",
        "cpf": "52998224725",
        "email": "estudante.etapa3@escola.edu.br",
        "phone": "(88) 99111-2233",
        "emergency_contact": {
            "name": "Tia Socorro Silva",
            "phone": "(88) 99888-7766",
            "relationship": "TIO_TIA",
        },
        "birth_date": "2013-04-10",
        "nationality": "Brasileira",
        "birthplace": "Crato",
        "blood_type": "O+",
        "address": {
            "street": "Rua das Flores",
            "number": "50",
            "neighborhood": "Centro",
            "cep": "63010010",
            "city": "Juazeiro do Norte",
            "state": "CE",
        },
        "disabilities": [
            {"category": "SURDOCEGUEIRA"},
            {"category": "DEFICIENCIA_MULTIPLA"},
        ],
        "guardians": [
            {
                "role": "MAE",
                "name": "Luciana Etapa3",
                "phone": "(88) 99444-5566",
                "email": "luciana.etapa3@email.com",
                "has_disability": False,
            },
            {
                "role": "RESPONSAVEL_LEGAL",
                "name": "Luciana Etapa3",
                "cpf": "52998224725",
                "phone": "(88) 99444-5566",
                "email": "luciana.etapa3@email.com",
                "has_disability": False,
            },
        ],
    }

    # Sem emergency_contact -> 400
    no_ec = {k: v for k, v in base_sec.items() if k != "emergency_contact"}
    st_no_ec, err_ec = _req(host, port, "POST", "/api/secretaria/students", no_ec)
    assert st_no_ec == 400
    assert "emergency_contact" in err_ec["errors"]

    # Completo com SURDOCEGUEIRA e DEFICIENCIA_MULTIPLA -> 201
    st_ok, created_st = _req(host, port, "POST", "/api/secretaria/students", base_sec)
    assert st_ok == 201, f"Falha ao criar aluno completo: {created_st}"
    assert created_st["phone"] == "(88) 99111-2233"
    assert created_st["emergency_contact"]["relationship"] == "TIO_TIA"
    cats = {d["category"] for d in created_st["disabilities"]}
    assert {"SURDOCEGUEIRA", "DEFICIENCIA_MULTIPLA"}.issubset(cats)

    # BE-22: RH exige phone e email obrigatórios
    emp_no_contact = {
        "name": "Servidor Sem Contato",
        "cpf": "52998224725",
        "role": "PEDAGOGO",
        "employment_link": "EFETIVO",
        "contract_type": "CLT",
        "birth_date": "1989-02-15",
        "nationality": "Brasileira",
        "birthplace": "Crato",
        "blood_type": "A+",
        "address": base_sec["address"],
        "mother_name": "Maria das Dores",
    }
    st_emp_bad, emp_err = _req(host, port, "POST", "/api/rh/employees", emp_no_contact)
    assert st_emp_bad == 400
    assert "phone" in emp_err["errors"]
    assert "email" in emp_err["errors"]

    # Limpeza
    _req(host, port, "DELETE", f"/api/secretaria/students/{created_st['student_id']}")


def test_be30_be31_be32_be33_be34_be35_be36_be37_aee_hardening(etapa3_server):
    SLOT_DAY = _future_weekday()
    host, port, tmp_dir = etapa3_server

    # Criar estudante legado (via /api/students, sem student_profiles) para testar BE-30
    st_leg, leg_st = _req(
        host,
        port,
        "POST",
        "/api/students",
        {
            "name": "Aluno Legado AEE",
            "registration": "2026777",
            "email": "legado.aee@escola.edu.br",
            "phone": "(88) 99333-4455",
        },
    )
    assert st_leg == 201
    leg_id = leg_st["student_id"]

    # BE-30: sync disability-profile em aluno legado NÃO pode descartar learning_needs
    st_sync, synced = _req(
        host,
        port,
        "PUT",
        f"/api/aee/students/{leg_id}/disability-profile",
        {
            "disabilities": [{"category": "TEA"}],
            "mobility_aids": [],
            "accessibility_resources": [{"resource_type": "LEDOR"}],
            "has_learning_need": True,
            "learning_needs": ["DISLEXIA", "TDAH"],
            "learning_need_other": "Apoio ortográfico",
        },
    )
    assert st_sync == 200
    assert synced["has_learning_need"] is True
    assert "DISLEXIA" in synced["learning_needs"]
    assert synced["learning_need_other"] == "Apoio ortográfico"

    # BE-31: Upload de documento AEE com student_id=999999 retorna 404 e NÃO grava arquivo órfão em disco
    uploads_999 = tmp_dir / "uploads_medical_reports" / "aee_shared_documents" / "999999"
    txt_b64 = base64.b64encode(b"Material teste orfao").decode("ascii")
    st_doc404, _ = _req(
        host,
        port,
        "POST",
        "/api/aee/documents",
        {
            "sender_role": "TEACHER",
            "sender_name": "Prof. Carlos",
            "student_id": 999999,
            "title": "Material Orfao",
            "file_name": "orfao.txt",
            "mime_type": "text/plain",
            "content_base64": txt_b64,
        },
    )
    assert st_doc404 == 404
    assert not uploads_999.exists() or len(list(uploads_999.iterdir())) == 0

    # Criar docente AEE no RH (com phone/email obrigatórios) para testar BE-32, BE-33, BE-35, BE-36, BE-37
    st_aee_emp, aee_emp = _req(
        host,
        port,
        "POST",
        "/api/rh/employees",
        {
            "name": "Profa. Helena AEE Etapa3",
            "cpf": "52998224725",
            "email": "helena.etapa3@escola.edu.br",
            "phone": "(88) 99555-6677",
            "role": "PROFESSOR",
            "employment_link": "EFETIVO",
            "contract_type": "CLT",
            "birth_date": "1986-07-12",
            "nationality": "Brasileira",
            "birthplace": "Crato",
            "blood_type": "O+",
            "address": {
                "street": "Rua C",
                "number": "99",
                "neighborhood": "Centro",
                "cep": "63010010",
                "city": "Juazeiro do Norte",
                "state": "CE",
            },
            "mother_name": "Rosa Martins",
            "subjects": ["Atendimento Educacional Especializado"],
            "is_aee_teacher": True,
            "is_multifunctional_room_teacher": True,
        },
    )
    assert st_aee_emp == 201
    emp_id = aee_emp["employee_id"]

    # BE-35: Catálogo AEE expõe phone/email de profissionais e estudantes + emergency_contact
    st_cat, cat = _req(host, port, "GET", "/api/aee/catalog")
    assert st_cat == 200
    prof_cat = next(p for p in cat["professionals"] if p["employee_id"] == emp_id)
    assert prof_cat["phone"] == "(88) 99555-6677"
    stu_cat = next(s for s in cat["students"] if s["student_id"] == 1)
    assert stu_cat["email"] != ""
    assert stu_cat["phone"] != ""
    assert stu_cat["emergency_contact"] is not None

    # BE-36: Vincular aluno 1 ao AEE e buscar por CPF formatado (390.533.447-05)
    # João já vem incluído no AEE pela carga inicial (BE-34): reincluir dá 409 (BE-30); atualiza com PUT
    st_dup, dup = _req(host, port, "POST", "/api/aee/students", {"student_id": 1})
    assert st_dup == 409 and "já está em atendimento" in dup["mensagem"]
    st_enr, _ = _req(
        host,
        port,
        "PUT",
        "/api/aee/students/1",
        {
            "responsible_employee_id": emp_id,
            "start_date": "2026-03-01",
            "weekly_frequency": 2,
            "status": "ATIVO",
        },
    )
    assert st_enr == 200
    st_cpf, aee_by_cpf = _req(host, port, "GET", "/api/aee/students?q=390.533.447-05")
    assert st_cpf == 200
    assert any(s["student_id"] == 1 for s in aee_by_cpf)

    # BE-32: Slot exclusivo para DOCENTES rejeita PARENT (403) e data divergente (400)
    st_slot, slot = _req(
        host,
        port,
        "POST",
        "/api/aee/slots",
        {
            "employee_id": emp_id,
            "service_type": "REUNIAO",
            "slot_date": SLOT_DAY,
            "start_time": "10:00",
            "end_time": "11:00",
            "target_audience": "DOCENTES",
        },
    )
    assert st_slot == 201
    slot_id = slot["slot_id"]

    st_forb, _ = _req(
        host,
        port,
        "POST",
        "/api/aee/appointments",
        {
            "requester_role": "PARENT",
            "requester_name": "Maria Silva",
            "student_id": 1,
            "slot_id": slot_id,
            "requested_service": "REUNIAO",
            "appointment_date": SLOT_DAY,
            "start_time": "10:00",
            "end_time": "11:00",
            "justification": "Tentativa fora do público",
        },
    )
    assert st_forb == 403

    st_mismatch, _ = _req(
        host,
        port,
        "POST",
        "/api/aee/appointments",
        {
            "requester_role": "TEACHER",
            "requester_name": "Prof. Carlos",
            "student_id": 1,
            "slot_id": slot_id,
            "requested_service": "REUNIAO",
            "appointment_date": "2026-06-20",
            "start_time": "14:00",
            "end_time": "15:00",
            "justification": "Data diferente do slot",
        },
    )
    assert st_mismatch == 400

    # BE-33: Bloqueio de choque de horários (409 Conflict) em student-schedules e professionals/schedules
    sched_payload = {
        "student_id": 1,
        "employee_id": emp_id,
        "weekday": "SEGUNDA",
        "start_time": "09:00",
        "end_time": "10:00",
        "room": "Sala Recursos 1",
    }
    st_s1, sc1 = _req(host, port, "POST", "/api/aee/student-schedules", sched_payload)
    assert st_s1 == 201
    st_s2, _ = _req(host, port, "POST", "/api/aee/student-schedules", sched_payload)
    assert st_s2 == 409

    ps_payload = {
        "employee_id": emp_id,
        "role_in_aee": "Docente AEE",
        "weekday": "TERCA",
        "shift": "MANHA",
        "start_time": "08:00",
        "end_time": "11:00",
    }
    st_ps1, ps1 = _req(host, port, "POST", "/api/aee/professionals/schedules", ps_payload)
    assert st_ps1 == 201
    st_ps2, _ = _req(host, port, "POST", "/api/aee/professionals/schedules", {**ps_payload, "start_time": "10:00", "end_time": "12:00"})
    assert st_ps2 == 409

    # BE-34: teacher_id inexistente -> 404; filtros temporais fora da faixa -> 400
    st_td404, _ = _req(host, port, "GET", "/api/aee/teacher/students-with-disabilities?teacher_id=999999")
    assert st_td404 == 404
    for bad_q in ("month=13", "bimester=9", "semester=5"):
        st_rep400, _ = _req(host, port, "GET", f"/api/aee/reports/attendances?{bad_q}")
        assert st_rep400 == 400

    # BE-37: Exportação Markdown do PEI sanitiza <script> e DOC inclui metadado Word-HTML
    st_pei, pei = _req(
        host,
        port,
        "POST",
        "/api/aee/pei",
        {
            "student_id": 1,
            "academic_year": 2027,  # 2026 já tem PEI na carga inicial (BE-34)
            "responsible_aee_employee_id": emp_id,
            "regular_teacher_name": "Prof. Carlos",
            "case_study_anamnesis": "Texto seguro <script>alert('xss')</script> fim",
            "student_strengths": "Boa participação oral e resolução visual",
            "barriers_identified": "Ruído em sala de aula",
            "aee_plan_strategies": "Atendimento na Sala de Recursos com recursos visuais",
            "short_term_goals": "Consolidar leitura autônoma no 1º bimestre",
            "long_term_goals": "Autonomia leitora completa",
        },
    )
    assert st_pei == 201
    st_md, md_text = _req(host, port, "GET", f"/api/aee/pei/{pei['pei_id']}/export?format=md")
    assert st_md == 200
    assert "<script" not in md_text.lower()
    assert "Texto seguro" in md_text
    st_doc, doc_text = _req(host, port, "GET", f"/api/aee/pei/{pei['pei_id']}/export?format=doc")
    assert st_doc == 200
    assert "Word.Document" in doc_text

    # Limpeza
    _req(host, port, "DELETE", f"/api/aee/pei/{pei['pei_id']}")
    _req(host, port, "DELETE", f"/api/aee/student-schedules/{sc1['item_id']}")
    _req(host, port, "DELETE", f"/api/aee/professionals/schedules/{ps1['schedule_id']}")
    _req(host, port, "DELETE", f"/api/aee/slots/{slot_id}")
    _req(host, port, "DELETE", f"/api/aee/students/1")
    _req(host, port, "DELETE", f"/api/rh/employees/{emp_id}")
    _req(host, port, "DELETE", f"/api/students/{leg_id}")
