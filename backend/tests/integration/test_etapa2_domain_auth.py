"""
Testes de regressão da Etapa 2 (PLANO_DE_ACAO_CORRECOES_UX_QA.md).
Cobre BE-03, BE-15, BE-17, BE-18, BE-19, BE-20, BE-21, BE-23, BE-24, BE-25,
BE-26, BE-27, BE-28, BE-29 e novas rotas de horários/chamada/notas consolidadas (FE-16/FE-20).
"""
import base64
import http.client
import json
import sqlite3
import threading
from typing import Any, Dict, Optional, Tuple
from urllib.parse import quote

import pytest

from src.application.auth_service import verify_jwt_token
from src.presentation.seed_data import DEFAULT_DEMO_PASSWORD, ensure_database_initialized
from src.presentation.server import create_server


@pytest.fixture(scope="module")
def etapa2_server(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("etapa2_http") / "school_etapa2.db"
    ensure_database_initialized(str(db_file))
    server = create_server(host="127.0.0.1", port=0, db_path=str(db_file))
    host, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield host, port, str(db_file)
    server.shutdown()
    server.server_close()
    thread.join(timeout=3)


def _req(
    host: str,
    port: int,
    method: str,
    path: str,
    payload: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
) -> Tuple[int, Any]:
    hdrs = {"Accept": "application/json"}
    body = None
    if payload is not None:
        hdrs["Content-Type"] = "application/json"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if headers:
        hdrs.update(headers)
    conn = http.client.HTTPConnection(host, port, timeout=10)
    try:
        safe_path = quote(path, safe="/?&=:")
        conn.request(method, safe_path, body=body, headers=hdrs)
        resp = conn.getresponse()
        raw = resp.read()
        if not raw:
            return resp.status, None
        return resp.status, json.loads(raw.decode("utf-8"))
    finally:
        conn.close()


def test_be03_jwt_login_all_roles_and_rbac_enforced(etapa2_server, monkeypatch):
    host, port, _ = etapa2_server

    # Login em todos os 7 perfis retorna JWT HS256 válido
    roles_and_emails = [
        ("PARENT", "maria.silva@email.com"),
        ("STUDENT", "joao.silva@aluno.escola.edu.br"),
        ("TEACHER", "carlos.mendes@escola.edu.br"),
        ("SECRETARY", "secretaria@escola.edu.br"),
        ("HR", "rh@escola.edu.br"),
        ("AEE", "aee@escola.edu.br"),
        ("DEV", "dev@traces.edu.br"),
    ]
    tokens: Dict[str, str] = {}
    for role, email in roles_and_emails:
        st, data = _req(
            host,
            port,
            "POST",
            "/api/auth/login",
            {"email": email, "password": DEFAULT_DEMO_PASSWORD, "role": role},
        )
        assert st == 200, f"Falha no login de {role}: {data}"
        assert data["token_type"] == "Bearer"
        claims, err = verify_jwt_token(data["token"])
        assert err is None and claims["role"] == role
        tokens[role] = data["token"]

    # Senha incorreta sempre rejeitada com 401
    st_bad, _ = _req(
        host,
        port,
        "POST",
        "/api/auth/login",
        {"email": "maria.silva@email.com", "password": "senha-errada", "role": "PARENT"},
    )
    assert st_bad == 401

    # Modo estrito (TRACES_AUTH_MODE=enforced) exige Bearer e aplica RBAC
    monkeypatch.setenv("TRACES_AUTH_MODE", "enforced")
    st_unauth, _ = _req(host, port, "GET", "/api/secretaria/students")
    assert st_unauth == 401

    # Token adulterado -> 401
    st_tampered, _ = _req(
        host,
        port,
        "GET",
        "/api/secretaria/students",
        headers={"Authorization": f"Bearer {tokens['SECRETARY']}x"},
    )
    assert st_tampered == 401

    # PARENT não pode escrever na Secretaria -> 403
    st_forbid, _ = _req(
        host,
        port,
        "POST",
        "/api/secretaria/students",
        {},
        headers={"Authorization": f"Bearer {tokens['PARENT']}"},
    )
    assert st_forbid == 403

    # SECRETARY pode ler Secretaria -> 200
    st_ok, _ = _req(
        host,
        port,
        "GET",
        "/api/secretaria/students",
        headers={"Authorization": f"Bearer {tokens['SECRETARY']}"},
    )
    assert st_ok == 200
    monkeypatch.delenv("TRACES_AUTH_MODE", raising=False)


def test_be15_be17_be18_be19_be20_be21_academic_fidelity_and_validations(etapa2_server):
    host, port, _ = etapa2_server

    # BE-20: Duplicidade de matrícula retorna 409 Conflict
    st_dup, _ = _req(
        host,
        port,
        "POST",
        "/api/students",
        {"name": "Duplicado", "registration": "ALU-2026-000001", "email": "dup20@escola.edu.br", "phone": "(88) 99123-4567"},
    )
    assert st_dup == 409

    # BE-15: Estudante novo sem turma/notas/chamada não recebe métricas fabricadas
    st_new, new_st = _req(
        host,
        port,
        "POST",
        "/api/students",
        {"name": "Estudante Sem Historico", "registration": "2026991", "email": "sem.hist@escola.edu.br", "phone": "(88) 99123-4568"},
    )
    assert st_new == 201
    sid = new_st["student_id"]

    st_link, _ = _req(host, port, "POST", f"/api/parents/1/students/{sid}", {"relationship_type": "Responsável"})
    assert st_link == 201

    st_deps, deps = _req(host, port, "GET", "/api/parent/dependents?parent_id=1")
    assert st_deps == 200
    dep = next(d for d in deps if d["student_id"] == sid)
    assert dep["classroom"] == "Não enturmado"
    assert dep["average_grade"] is None
    assert dep["attendance_rate"] is None

    st_att, att_cal = _req(host, port, "GET", f"/api/students/{sid}/attendance?subject=Matemática&month=12&year=2026")
    assert st_att == 200
    assert att_cal["summary"]["total_classes"] == 0
    assert att_cal["summary"]["attendance_rate"] is None
    assert any(day["status"] == "NO_RECORD" for day in att_cal["calendar"])

    # BE-17: teacher_id inexistente retorna 404
    st_t404, _ = _req(host, port, "GET", "/api/teacher/classes?teacher_id=999999")
    assert st_t404 == 404

    # BE-18: attendance/bulk rejeita classroom_id ou student_id inexistentes
    st_att404, _ = _req(
        host,
        port,
        "POST",
        "/api/teacher/attendance/bulk",
        {
            "date": "2026-04-10",
            "subject": "Matemática",
            "classroom_id": 999999,
            "records": [{"student_id": 1, "is_present": True}],
        },
    )
    assert st_att404 == 404

    st_att_stu404, _ = _req(
        host,
        port,
        "POST",
        "/api/teacher/attendance/bulk",
        {
            "date": "2026-04-10",
            "subject": "Matemática",
            "records": [{"student_id": 999999, "is_present": True}],
        },
    )
    assert st_att_stu404 == 404

    # BE-20: grades/bulk é atômico (1 válido + 1 inexistente -> 400 e nada gravado)
    st_gb, gb_data = _req(
        host,
        port,
        "POST",
        "/api/teacher/grades/bulk",
        {
            "subject": "Matemática",
            "bimester": "PRIMEIRO",
            "academic_year": 2026,
            "grades": [
                {"student_id": sid, "score": 9.0},
                {"student_id": 999999, "score": 8.0},
            ],
        },
    )
    assert st_gb == 400
    assert "errors" in gb_data

    # BE-19: Aviso CLASSROOM sem classroom_id -> 400; parent_id inexistente -> 404
    st_ann_bad, _ = _req(
        host,
        port,
        "POST",
        "/api/teacher/announcements",
        {"title": "Aviso Sem Turma", "content": "Conteúdo", "target_type": "CLASSROOM"},
    )
    assert st_ann_bad == 400

    st_ann_p404, _ = _req(host, port, "GET", "/api/parent/announcements?parent_id=999999")
    assert st_ann_p404 == 404

    # BE-21: Mensagem de criação de avaliação traz "1º Bimestre"
    st_av, av_data = _req(
        host,
        port,
        "POST",
        "/api/assessments",
        {"subject": "Matemática", "bimester": "PRIMEIRO", "academic_year": 2026, "title": "Prova Label Limpo"},
    )
    assert st_av == 201
    assert "1º Bimestre" in av_data["message"]
    assert "PRIMEIROº" not in av_data["message"]

    # Limpeza
    _req(host, port, "DELETE", f"/api/assessments/{av_data['assessment_id']}")
    _req(host, port, "DELETE", f"/api/students/{sid}")


def test_teacher_schedules_partial_attendance_and_classroom_grades(etapa2_server):
    host, port, _ = etapa2_server

    # Grade horária semanal persistida no SQLite
    st_put, sched = _req(
        host,
        port,
        "PUT",
        "/api/teacher/schedules",
        {
            "classroom_id": 1,
            "subject": "Matemática",
            "valid_from": "2026-02-01",
            "valid_until": "2026-12-18",
            "weekdays": [
                {"weekday": 1, "lessons_count": 2},
                {"weekday": 3, "lessons_count": 2},
            ],
        },
    )
    assert st_put == 200
    assert len(sched["weekdays"]) >= 2

    # Exceção de grade horária
    st_exc, exc = _req(
        host,
        port,
        "POST",
        "/api/teacher/schedules/exceptions",
        {
            "classroom_id": 1,
            "subject": "Matemática",
            "exception_date": "2026-05-01",
            "lessons_count": 0,
            "reason": "Feriado Dia do Trabalho",
        },
    )
    assert st_exc == 201
    assert exc["lessons_count"] == 0

    st_get_sched, fetched_sched = _req(host, port, "GET", "/api/teacher/schedules?classroom_id=1&subject=Matemática")
    assert st_get_sched == 200
    assert any(e["exception_date"] == "2026-05-01" for e in fetched_sched["exceptions"])

    # Chamada com falta parcial (1P 1F) e justificativa
    st_bulk, _ = _req(
        host,
        port,
        "POST",
        "/api/teacher/attendance/bulk",
        {
            "date": "2026-04-15",
            "subject": "Matemática",
            "classroom_id": 1,
            "records": [
                {
                    "student_id": 1,
                    "is_present": False,
                    "lessons_count": 2,
                    "present_lessons": 1,
                    "absent_lessons": 1,
                    "justification": "Saída médica autorizada",
                }
            ],
        },
    )
    assert st_bulk == 201

    st_day, day_data = _req(host, port, "GET", "/api/teacher/attendance?classroom_id=1&subject=Matemática&date=2026-04-15")
    assert st_day == 200
    rec1 = next(r for r in day_data["records"] if r["student_id"] == 1)
    assert rec1["present_lessons"] == 1
    assert rec1["absent_lessons"] == 1
    assert rec1["is_justified"] is True
    assert rec1["justification"] == "Saída médica autorizada"

    # Consolidado mensal sem dupla contagem de FJ em P
    st_cons, cons_data = _req(
        host, port, "GET", "/api/teacher/attendance/consolidated?classroom_id=1&subject=Matemática&month=4&year=2026"
    )
    assert st_cons == 200
    st1_cons = next(s for s in cons_data["students"] if s["student_id"] == 1)
    assert st1_cons["total_lessons"] == st1_cons["present_lessons"] + st1_cons["unjustified_absences"] + st1_cons["justified_absences"]

    # Notas consolidadas por turma (sem N+1)
    st_cg, cg = _req(host, port, "GET", "/api/teacher/classrooms/1/grades?subject=Matemática&year=2026")
    assert st_cg == 200
    assert len(cg["students"]) >= 1
    assert len(cg["assessments"]) >= 1

    # Limpar exceção
    st_del_exc, _ = _req(host, port, "DELETE", f"/api/teacher/schedules/exceptions/{exc['exception_id']}")
    assert st_del_exc == 204


def test_be23_be24_be25_be26_be27_be28_be29_secretaria_rh_sync_and_pagination(etapa2_server):
    host, port, db_file = etapa2_server

    # BE-29: Seed enriquecido possui ficha Secretaria para aluno 1 e cadastro RH para docentes iniciais
    st_s1, s1 = _req(host, port, "GET", "/api/secretaria/students/1")
    assert st_s1 == 200
    assert s1["cpf"] is not None
    assert s1["address"] is not None
    assert len(s1["guardians"]) >= 1

    st_emps, emps = _req(host, port, "GET", "/api/rh/employees")
    assert st_emps == 200
    assert len(emps) >= 2

    # BE-28: Paginação opcional em Secretaria e RH
    st_page, paged = _req(host, port, "GET", "/api/secretaria/students?page=1&limit=2")
    assert st_page == 200
    assert len(paged["items"]) == 2
    assert paged["pagination"]["total"] >= 3

    # BE-26: RH rejeita campos exclusivos de PROFESSOR para FAXINEIRO
    base_emp = {
        "name": "Carlos Limpeza",
        "cpf": "52998224725",
        "email": "carlos.limpeza@escola.edu.br",
        "phone": "(88) 99222-3344",
        "role": "FAXINEIRO",
        "employment_link": "EFETIVO",
        "contract_type": "CLT",
        "birth_date": "1990-01-10",
        "nationality": "Brasileira",
        "birthplace": "Crato",
        "blood_type": "O+",
        "address": {
            "street": "Rua A",
            "number": "10",
            "neighborhood": "Centro",
            "cep": "63010000",
            "city": "Juazeiro do Norte",
            "state": "CE",
        },
        "mother_name": "Maria Limpeza",
        "subjects": ["Matemática"],
        "is_aee_teacher": True,
    }
    st_fax, fax_err = _req(host, port, "POST", "/api/rh/employees", base_emp)
    assert st_fax == 400
    assert "subjects" in fax_err["errors"]
    assert "is_aee_teacher" in fax_err["errors"]

    # BE-23: Trocar PROFESSOR para PEDAGOGO inativa teachers.active = 0 e bloqueia login docente
    prof_payload = {
        **base_emp,
        "name": "Docente Transitorio",
        "email": "docente.transitorio@escola.edu.br",
        "role": "PROFESSOR",
        "subjects": ["Física"],
        "is_aee_teacher": False,
    }
    st_p, created_emp = _req(host, port, "POST", "/api/rh/employees", prof_payload)
    assert st_p == 201
    eid = created_emp["employee_id"]

    upd_payload = {**prof_payload, "role": "PEDAGOGO", "subjects": []}
    st_upd, _ = _req(host, port, "PUT", f"/api/rh/employees/{eid}", upd_payload)
    assert st_upd == 200

    st_login_inact, _ = _req(
        host,
        port,
        "POST",
        "/api/auth/login",
        {"email": "docente.transitorio@escola.edu.br", "password": DEFAULT_DEMO_PASSWORD, "role": "TEACHER"},
    )
    # Docente que deixou o cargo não consegue entrar (sem credencial ativa → 401; inativo → 403)
    assert st_login_inact in (401, 403)

    # BE-27: Upload de laudo não expõe storage_path e DELETE exige report_id
    pdf_b64 = base64.b64encode(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n").decode("ascii")
    st_up, rep = _req(
        host,
        port,
        "POST",
        f"/api/rh/employees/{eid}/medical-report",
        {"file_name": "laudo_etapa2.pdf", "mime_type": "application/pdf", "content_base64": pdf_b64},
    )
    assert st_up == 201
    assert "storage_path" not in rep
    assert rep["download_url"].endswith("/download")

    st_del_no_id, _ = _req(host, port, "DELETE", f"/api/rh/employees/{eid}/medical-report")
    assert st_del_no_id == 400

    st_del_ok, _ = _req(host, port, "DELETE", f"/api/rh/employees/{eid}/medical-report/{rep['report_id']}")
    assert st_del_ok == 204
    _req(host, port, "DELETE", f"/api/rh/employees/{eid}")

    # BE-24 & BE-25: Novo aluno na Secretaria sincroniza RESPONSAVEL_LEGAL em parents e transferência grava TRANSFERRED
    st_sec, sec_stu = _req(
        host,
        port,
        "POST",
        "/api/secretaria/students",
        {
            "name": "Aluno Sync Portal",
            "cpf": "52998224725",
            "email": "aluno.sync@escola.edu.br",
            "phone": "(88) 99333-2211",
            "emergency_contact": {
                "name": "Resp Legal Sync",
                "phone": "(88) 99444-3322",
                "relationship": "RESPONSAVEL_LEGAL",
            },
            "birth_date": "2013-06-15",
            "nationality": "Brasileira",
            "birthplace": "Crato",
            "blood_type": "A+",
            "classroom_id": 1,
            "academic_year": 2026,
            "address": {
                "street": "Rua B",
                "number": "22",
                "neighborhood": "Centro",
                "cep": "63010000",
                "city": "Juazeiro do Norte",
                "state": "CE",
            },
            "guardians": [
                {"role": "MAE", "name": "Mae Sync", "phone": "(88) 99444-3322", "email": "mae.sync@email.com", "has_disability": False},
                {"role": "RESPONSAVEL_LEGAL", "name": "Resp Legal Sync", "cpf": "52998224725", "phone": "(88) 99444-3322", "email": "resp.sync@email.com", "has_disability": False},
            ],
        },
    )
    assert st_sec == 201
    new_sid = sec_stu["student_id"]
    legal = next(g for g in sec_stu["guardians"] if g["role"] == "RESPONSAVEL_LEGAL")
    assert legal["parent_id"] is not None

    # Transferir para Turma 2 no mesmo ano letivo -> status anterior deve virar TRANSFERRED
    st_enr, _ = _req(
        host,
        port,
        "POST",
        f"/api/secretaria/students/{new_sid}/enrollments",
        {"classroom_id": 2, "academic_year": 2026},
    )
    assert st_enr == 201  # BE-20
    conn = sqlite3.connect(db_file)
    try:
        row = conn.execute(
            "SELECT status FROM classroom_enrollments WHERE student_id = ? AND classroom_id = 1 AND academic_year = 2026",
            (new_sid,),
        ).fetchone()
        assert row and row[0] == "TRANSFERRED"
    finally:
        conn.close()

    # Limpeza
    _req(host, port, "DELETE", f"/api/secretaria/students/{new_sid}")
    _req(host, port, "DELETE", f"/api/parents/{legal['parent_id']}")
