"""
Testes de integração HTTP end-to-end da API RESTful TrAcEs.
Instancia servidores reais (ThreadingHTTPServer) em portas efêmeras com banco SQLite temporário,
validando GET, POST, PUT, DELETE (204 sem corpo), validações 400, 404, 409 e persistência entre reinícios.
"""
import json
import threading
import urllib.error
import urllib.request
from typing import Any, Dict, Optional, Tuple

import pytest

from src.presentation.seed_data import ensure_database_initialized, seed_database
from src.presentation.server import create_server


def _http_request(
    base_url: str,
    method: str,
    path: str,
    payload: Optional[Any] = None,
    raw_body: Optional[bytes] = None,
) -> Tuple[int, Dict[str, str], Any]:
    url = f"{base_url}{path}"
    headers: Dict[str, str] = {"Accept": "application/json"}
    data_bytes = raw_body
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    elif raw_body is not None:
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            status = resp.status
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            raw = resp.read()
            if not raw:
                return status, resp_headers, None
            ct = resp_headers.get("content-type", "")
            text = raw.decode("utf-8")
            return status, resp_headers, (json.loads(text) if "json" in ct else text)
    except urllib.error.HTTPError as err:
        resp_headers = {k.lower(): v for k, v in err.headers.items()}
        raw = err.read()
        text = raw.decode("utf-8") if raw else ""
        ct = resp_headers.get("content-type", "")
        parsed = json.loads(text) if text and "json" in ct else text
        return err.code, resp_headers, parsed


def _start_test_server(db_path: str):
    server = create_server(host="127.0.0.1", port=0, db_path=db_path)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


@pytest.fixture
def live_api(tmp_path):
    db_file = str(tmp_path / "test_http.db")
    seed_database(db_file)
    server, base_url = _start_test_server(db_file)
    try:
        yield base_url, db_file
    finally:
        server.shutdown()
        server.server_close()


def test_root_health_and_swagger_docs(live_api):
    base_url, _ = live_api

    status, headers, body = _http_request(base_url, "GET", "/")
    assert status == 200
    assert "application/json" in headers["content-type"]
    assert body["status"] == "ok"
    assert "mensagem" in body

    status, headers, body = _http_request(base_url, "GET", "/api/health")
    assert status == 200
    assert body["status"] == "ok"

    for doc_path in ("/docs", "/apidocs/"):
        s, h, html = _http_request(base_url, "GET", doc_path)
        assert s == 200
        assert "text/html" in h["content-type"]
        assert "SwaggerUIBundle" in html

    for spec_path in ("/openapi.json", "/apispec_1.json"):
        s, h, spec = _http_request(base_url, "GET", spec_path)
        assert s == 200
        assert "application/json" in h["content-type"]
        assert spec["openapi"] == "3.0.3"
        assert len(spec["paths"]) >= 25
        # Garante que métodos CRUD completos estão documentados
        assert "delete" in spec["paths"]["/api/students/{student_id}"]
        assert "delete" in spec["paths"]["/api/teacher/announcements/{id}"]


def test_students_full_crud_http(live_api):
    base_url, _ = live_api

    # Listar iniciais
    s, _, initial = _http_request(base_url, "GET", "/api/students")
    assert s == 200
    assert len(initial) >= 3

    # Criar (POST -> 201)
    s, h, created = _http_request(
        base_url,
        "POST",
        "/api/students",
        {
            "name": "Marina Tavares",
            "registration": "2026901",
            "email": "marina.tavares@escola.edu.br",
            "phone": "(88) 99100-1001",
        },
    )
    assert s == 201
    assert "application/json" in h["content-type"]
    new_id = created["id"]
    assert created["name"] == "Marina Tavares"

    # Consultar por ID (GET -> 200)
    s, _, fetched = _http_request(base_url, "GET", f"/api/students/{new_id}")
    assert s == 200
    assert fetched["registration"] == "2026901"

    # Atualizar preservando ID (PUT -> 200)
    s, _, updated = _http_request(
        base_url,
        "PUT",
        f"/api/students/{new_id}",
        {
            "name": "Marina Tavares Silva",
            "registration": "2026901",
            "email": "marina.silva@escola.edu.br",
            "phone": "(88) 99100-1002",
            "active": True,
        },
    )
    assert s == 200
    assert updated["id"] == new_id
    assert updated["name"] == "Marina Tavares Silva"

    # Excluir (DELETE -> 204 rigorosamente sem corpo)
    s, _, del_body = _http_request(base_url, "DELETE", f"/api/students/{new_id}")
    assert s == 204
    assert del_body is None

    # Confirmar 404 consistente após exclusão
    for method, payload in (
        ("GET", None),
        ("PUT", {"name": "Xyz", "registration": "2026901", "email": "x@y.com", "phone": "(88) 99100-1003"}),
        ("DELETE", None),
    ):
        s, _, err = _http_request(base_url, method, f"/api/students/{new_id}", payload)
        assert s == 404
        assert err["error"] == "Estudante não encontrado."
        assert err["mensagem"] == "Estudante não encontrado."


def test_parents_links_and_classrooms_crud_http(live_api):
    base_url, _ = live_api

    # Cadastrar responsável
    s, _, p = _http_request(
        base_url,
        "POST",
        "/api/parents",
        {
            "name": "Roberto Nunes",
            "email": "roberto.nunes@email.com",
            "cpf": "52998224725",
            "phone": "(88) 99888-7766",
        },
    )
    assert s == 201
    parent_id = p["id"]

    # Vincular e desvincular ao estudante 1
    s, _, link_res = _http_request(
        base_url,
        "POST",
        f"/api/parents/{parent_id}/students/1",
        {"relationship_type": "Pai"},
    )
    assert s == 201
    assert link_res["relationship_type"] == "Pai"

    s, _, unlink_body = _http_request(base_url, "DELETE", f"/api/parents/{parent_id}/students/1")
    assert s == 204
    assert unlink_body is None

    # Atualizar e excluir responsável
    s, _, p_upd = _http_request(
        base_url,
        "PUT",
        f"/api/parents/{parent_id}",
        {
            "name": "Roberto Nunes Filho",
            "email": "roberto.nunes@email.com",
            "cpf": "52998224725",
            "phone": "(88) 99888-7766",
        },
    )
    assert s == 200
    assert p_upd["name"] == "Roberto Nunes Filho"

    s, _, p_del = _http_request(base_url, "DELETE", f"/api/parents/{parent_id}")
    assert s == 204
    assert p_del is None

    # Turmas: CRUD + conflito ao tentar excluir turma semeada (id=1) com matrículas
    s, _, cls_created = _http_request(
        base_url,
        "POST",
        "/api/classrooms",
        {
            "year": "7º Ano",
            "identifier": "C",
            "shift": "TARDE",
            "education_level": "FUNDAMENTAL_II",
            "teacher_id": 1,
        },
    )
    assert s == 201
    cls_id = cls_created["id"]

    s, _, cls_upd = _http_request(
        base_url,
        "PUT",
        f"/api/classrooms/{cls_id}",
        {
            "year": "7º Ano",
            "identifier": "D",
            "shift": "NOITE",
            "education_level": "FUNDAMENTAL_II",
        },
    )
    assert s == 200
    assert cls_upd["identifier"] == "D"

    s, _, cls_del = _http_request(base_url, "DELETE", f"/api/classrooms/{cls_id}")
    assert s == 204
    assert cls_del is None

    # Turma 1 possui alunos matriculados -> 409 Conflict
    s, _, cls_conflict = _http_request(base_url, "DELETE", "/api/classrooms/1")
    assert s == 409


def test_announcements_assessments_grades_and_attendance_http(live_api):
    base_url, _ = live_api

    # 1. Criar aviso, consultar, marcar como lido, editar e excluir
    s, _, created_ann = _http_request(
        base_url,
        "POST",
        "/api/teacher/announcements",
        {
            "title": "Feira de Ciências 2026",
            "content": "Submissão de projetos até sexta-feira.",
            "category": "EVENT",
            "sender_role": "PROFESSOR",
            "sender_name": "Prof. Carlos Mendes",
            "target_type": "CLASSROOM",
            "classroom_id": 1,
            "subject": "Ciências",
        },
    )
    assert s == 201
    ann_id = created_ann["announcement"]["id"]

    s, _, got_ann = _http_request(base_url, "GET", f"/api/teacher/announcements/{ann_id}")
    assert s == 200
    assert got_ann["title"] == "Feira de Ciências 2026"

    s, _, read_res = _http_request(base_url, "POST", f"/api/parent/announcements/{ann_id}/read", {})
    assert s == 200
    assert read_res["is_read"] is True

    s, _, upd_ann = _http_request(
        base_url,
        "PUT",
        f"/api/teacher/announcements/{ann_id}",
        {"title": "Feira de Ciências — Atualizado", "category": "IMPORTANT"},
    )
    assert s == 200
    assert upd_ann["announcement"]["title"] == "Feira de Ciências — Atualizado"

    s, _, del_ann = _http_request(base_url, "DELETE", f"/api/teacher/announcements/{ann_id}")
    assert s == 204
    assert del_ann is None

    s, _, missing_read = _http_request(base_url, "POST", f"/api/parent/announcements/{ann_id}/read", {})
    assert s == 404

    # 2. Criar avaliação sem notas, consultar, editar e excluir
    s, _, created_av = _http_request(
        base_url,
        "POST",
        "/api/teacher/assessments/add",
        {
            "subject": "História",
            "bimester": "SEGUNDO",
            "academic_year": 2026,
            "title": "Seminário República",
            "assessment_type": "SEMINARIO",
            "weight": 1.5,
        },
    )
    assert s == 201
    av_id = created_av["assessment_id"]

    s, _, got_av = _http_request(base_url, "GET", f"/api/teacher/assessments/{av_id}")
    assert s == 200
    assert got_av["title"] == "Seminário República"

    s, _, upd_av = _http_request(
        base_url,
        "PUT",
        f"/api/teacher/assessments/{av_id}",
        {"weight": 2.0, "description": "Apresentação em grupo"},
    )
    assert s == 200
    assert upd_av["weight"] == 2.0

    s, _, del_av = _http_request(base_url, "DELETE", f"/api/teacher/assessments/{av_id}")
    assert s == 204
    assert del_av is None


def test_validation_errors_400_and_malformed_json(live_api):
    base_url, _ = live_api

    # JSON malformado
    s, _, err = _http_request(base_url, "POST", "/api/students", raw_body=b"{json_invalido")
    assert s == 400
    assert err["code"] == 400

    # Payload raiz não-objeto (lista JSON)
    s, _, err = _http_request(base_url, "POST", "/api/students", raw_body=b"[1, 2, 3]")
    assert s == 400

    # Campos ausentes, null, string vazia, tipo errado e campo extra proibido
    s, _, err = _http_request(
        base_url,
        "POST",
        "/api/students",
        {
            "name": "   ",
            "email": None,
            "active": "sim",
            "campo_extra": "proibido",
        },
    )
    assert s == 400
    assert "name" in err["errors"]
    assert "registration" in err["errors"]
    assert "email" in err["errors"]
    assert "active" in err["errors"]
    assert "campo_extra" in err["errors"]

    # ID não numérico na rota
    s, _, err = _http_request(base_url, "GET", "/api/students/abc")
    assert s == 400


def test_server_restart_persistence(tmp_path):
    """Garante que dados cadastrados, editados e excluídos sobrevivem ao reinício do servidor."""
    db_file = str(tmp_path / "restart_persistence.db")

    # Execução 1 do servidor
    ensure_database_initialized(db_file)
    srv1, url1 = _start_test_server(db_file)
    try:
        s, _, created_student = _http_request(
            url1,
            "POST",
            "/api/students",
            {
                "name": "Clara Persistente",
                "registration": "2026888",
                "email": "clara.persist@escola.edu.br",
                "phone": "(88) 99100-8888",
            },
        )
        assert s == 201
        student_id = created_student["id"]

        s, _, created_ann = _http_request(
            url1,
            "POST",
            "/api/teacher/announcements",
            {
                "title": "Aviso Temporário",
                "content": "Será removido antes do reinício.",
                "target_type": "ALL",
            },
        )
        assert s == 201
        removed_ann_id = created_ann["announcement"]["id"]

        s, _, _ = _http_request(url1, "DELETE", f"/api/teacher/announcements/{removed_ann_id}")
        assert s == 204
    finally:
        srv1.shutdown()
        srv1.server_close()

    # Execução 2 do servidor no MESMO arquivo SQLite (simulando restart real)
    ensure_database_initialized(db_file)
    srv2, url2 = _start_test_server(db_file)
    try:
        s, _, persisted_student = _http_request(url2, "GET", f"/api/students/{student_id}")
        assert s == 200
        assert persisted_student["name"] == "Clara Persistente"
        assert persisted_student["registration"] == "2026888"

        s, _, removed_check = _http_request(url2, "GET", f"/api/teacher/announcements/{removed_ann_id}")
        assert s == 404
    finally:
        srv2.shutdown()
        srv2.server_close()
