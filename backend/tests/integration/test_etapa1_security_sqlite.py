"""
Testes de regressão da Etapa 1 (PLANO_DE_ACAO_CORRECOES_UX_QA.md).
Cobre BE-01, BE-02, BE-04, BE-05, BE-06, BE-07, BE-08, BE-09, BE-10,
BE-11, BE-12, BE-13, BE-14 e A11Y-01.
"""
import gzip
import http.client
import json
import logging
import threading
import time
from typing import Any, Dict, Optional, Tuple

import pytest

from src.presentation.seed_data import ensure_database_initialized
from src.presentation.server import API_LOGGER, create_server


@pytest.fixture(scope="module")
def etapa1_server(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("etapa1_http") / "school_etapa1.db"
    ensure_database_initialized(str(db_file))
    server = create_server(host="127.0.0.1", port=0, db_path=str(db_file))
    host, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield host, port, str(db_file)
    server.shutdown()
    server.server_close()
    thread.join(timeout=3)


def _raw_request(
    host: str,
    port: int,
    method: str,
    path: str,
    body: Optional[bytes] = None,
    headers: Optional[Dict[str, str]] = None,
) -> Tuple[int, Dict[str, str], bytes]:
    conn = http.client.HTTPConnection(host, port, timeout=10)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        raw = resp.read()
        resp_headers = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, resp_headers, raw
    finally:
        conn.close()


def _json_request(
    host: str,
    port: int,
    method: str,
    path: str,
    payload: Optional[Dict[str, Any]] = None,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Tuple[int, Dict[str, str], Any]:
    headers = {"Accept": "application/json"}
    body_bytes = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if extra_headers:
        headers.update(extra_headers)
    status, resp_headers, raw = _raw_request(host, port, method, path, body_bytes, headers)
    if not raw:
        return status, resp_headers, None
    ct = resp_headers.get("content-type", "")
    if "json" in ct:
        return status, resp_headers, json.loads(raw.decode("utf-8"))
    return status, resp_headers, raw.decode("utf-8", errors="replace")


def test_be01_be02_docs_traversal_blocked_and_legitimate_files_served(etapa1_server):
    host, port, _ = etapa1_server

    # Path traversal deve ser bloqueado (403)
    for evil_path in ("/docs/../README.md", "/docs/%2e%2e/README.md", "/docs/..%2fREADME.md"):
        status, headers, data = _json_request(host, port, "GET", evil_path)
        assert status == 403, f"Esperado 403 para {evil_path}, recebido {status}"
        assert data["code"] == 403

    # Markdown legítimo continua funcionando para o visualizador Docs Markdown do Modo Dev
    status, headers, raw = _raw_request(host, port, "GET", "/docs/pi4-ep2/TESTES.md")
    assert status == 200
    assert "text/markdown" in headers.get("content-type", "")
    assert len(raw) > 100

    # Binário PNG dentro de docs/assets/ retorna 200 image/png (sem erro 500 de UTF-8)
    status, headers, raw = _raw_request(host, port, "GET", "/docs/assets/ci/01-actions-workflow-aprovado.png")
    assert status == 200
    assert headers.get("content-type") == "image/png"
    assert raw.startswith(b"\x89PNG\r\n\x1a\n")


def test_be05_be06_be07_http_hardening_headers_and_methods(etapa1_server):
    host, port, _ = etapa1_server

    # BE-05: HEAD em / e /api/health retorna 200 sem corpo
    for probe in ("/", "/api/health", "/openapi.json", "/docs"):
        status, headers, raw = _raw_request(host, port, "HEAD", probe)
        assert status == 200
        assert raw == b""
        assert int(headers.get("content-length", "0")) > 0

    # BE-05: PATCH retorna 405 JSON padronizado com header Allow
    status, headers, data = _json_request(host, port, "PATCH", "/api/health")
    assert status == 405
    assert "application/json" in headers.get("content-type", "")
    assert "GET" in headers.get("allow", "")
    assert data["code"] == 405

    # BE-06: Security headers, Server sem Python/BaseHTTP e CORS allowlist
    status, headers, _ = _json_request(
        host, port, "GET", "/api/health", extra_headers={"Origin": "http://localhost:5173"}
    )
    assert status == 200
    assert headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert headers.get("x-content-type-options") == "nosniff"
    assert headers.get("x-frame-options") == "SAMEORIGIN"
    assert headers.get("referrer-policy") == "no-referrer"
    assert "python" not in headers.get("server", "").lower()
    assert "basehttp" not in headers.get("server", "").lower()

    status, evil_headers, _ = _json_request(
        host, port, "GET", "/api/health", extra_headers={"Origin": "http://evil.example.com"}
    )
    assert status == 200
    assert "access-control-allow-origin" not in evil_headers

    # BE-07: OPTIONS retorna 204 sem Content-Type
    status, opt_headers, raw = _raw_request(
        host, port, "OPTIONS", "/api/health", headers={"Origin": "http://localhost:5173"}
    )
    assert status == 204
    assert raw == b""
    assert "content-type" not in opt_headers

    # BE-07: Content-Type inválido com corpo retorna 415
    status, headers, raw = _raw_request(
        host,
        port,
        "POST",
        "/api/auth/login",
        body=b"texto simples",
        headers={"Content-Type": "text/plain"},
    )
    assert status == 415
    assert json.loads(raw.decode("utf-8"))["code"] == 415

    # BE-07: Content-Length negativo retorna 400 (enviado via socket cru)
    conn = http.client.HTTPConnection(host, port, timeout=5)
    try:
        conn.putrequest("POST", "/api/auth/login")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", "-5")
        conn.endheaders()
        resp = conn.getresponse()
        body = json.loads(resp.read().decode("utf-8"))
        assert resp.status == 400
        assert body["code"] == 400
    finally:
        conn.close()


def test_be08_be09_be10_a11y01_health_openapi_gzip_and_swagger(etapa1_server):
    host, port, _ = etapa1_server

    # BE-08: /api/health valida SQLite e armazenamento
    status, _, data = _json_request(host, port, "GET", "/api/health")
    assert status == 200
    assert data["status"] == "ok"
    assert data["checks"]["database"] == "ok"
    assert data["checks"]["storage"] == "ok"

    # BE-09: /openapi.json suporta gzip, expõe BearerAuth e status 413 nos uploads
    status, headers, raw = _raw_request(
        host, port, "GET", "/openapi.json", headers={"Accept-Encoding": "gzip"}
    )
    assert status == 200
    assert headers.get("content-encoding") == "gzip"
    spec = json.loads(gzip.decompress(raw).decode("utf-8"))
    assert "BearerAuth" in spec["components"]["securitySchemes"]
    assert "PayloadTooLargeError413" in spec["components"]["schemas"]
    assert "413" in spec["paths"]["/api/secretaria/students/{student_id}/medical-report"]["post"]["responses"]
    assert "413" in spec["paths"]["/api/rh/employees/{employee_id}/medical-report"]["post"]["responses"]
    assert "413" in spec["paths"]["/api/aee/documents"]["post"]["responses"]

    # BE-10 & A11Y-01: Swagger UI pinado, sem standalone-preset, docExpansion none e fallback offline
    status, _, html_bytes = _raw_request(host, port, "GET", "/docs")
    html = html_bytes.decode("utf-8")
    assert status == 200
    assert "swagger-ui-dist@5.36.0" in html
    assert "standalone-preset" not in html
    assert 'docExpansion: "none"' in html
    assert "Swagger UI indisponível offline" in html
    assert html.count("<h1") == 1


def test_be04_structured_logging_records_requests(etapa1_server):
    host, port, _ = etapa1_server
    captured = []

    class _ListHandler(logging.Handler):
        def emit(self, record):
            captured.append(self.format(record))

    handler = _ListHandler()
    API_LOGGER.addHandler(handler)
    try:
        status, _, _ = _json_request(host, port, "GET", "/api/health")
        assert status == 200
        assert any("/api/health" in msg and "ms)" in msg for msg in captured)
    finally:
        API_LOGGER.removeHandler(handler)


def test_be11_be12_be13_be14_sqlite_no_lock_parents_classrooms_and_max_score(etapa1_server):
    host, port, _ = etapa1_server

    # BE-11 / BE-20: Erro de duplicidade em POST /api/students (409 Conflict) não pode travar escrita subsequente
    dup_status, _, _ = _json_request(
        host,
        port,
        "POST",
        "/api/students",
        {
            "name": "Aluno Dup",
            "registration": "ALU-2026-000001",
            "email": "dup.etapa1@escola.edu.br",
            "phone": "(88) 99123-4567",
        },
    )
    assert dup_status == 409

    # BE-12: Validação de telefone inválido retorna 400
    bad_phone_status, _, bad_phone_data = _json_request(
        host,
        port,
        "POST",
        "/api/parents",
        {
            "name": "Responsável Telefone Ruim",
            "email": "resp.badphone@email.com",
            "cpf": "52998224725",
            "phone": "telefone-invalido-xyz",
        },
    )
    assert bad_phone_status == 400
    assert "phone" in bad_phone_data["errors"]

    # BE-11 & BE-12: Criação imediata de responsável com phone válido (sem lock de 30s)
    t0 = time.perf_counter()
    st, _, created_parent = _json_request(
        host,
        port,
        "POST",
        "/api/parents",
        {
            "name": "Fernanda Etapa1",
            "email": "fernanda.etapa1@email.com",
            "cpf": "52998224725",
            "phone": "(88) 99999-8888",
        },
    )
    elapsed = time.perf_counter() - t0
    assert st == 201
    assert elapsed < 3.0
    pid = created_parent["parent_id"]

    # GET deve retornar phone persistido
    st_get, _, fetched_parent = _json_request(host, port, "GET", f"/api/parents/{pid}")
    assert st_get == 200
    assert fetched_parent["phone"] == "(88) 99999-8888"

    # Vincular filho e atualizar responsável (PUT não pode apagar vínculo via INSERT OR REPLACE)
    st_link, _, _ = _json_request(
        host, port, "POST", f"/api/parents/{pid}/students/1", {"relationship_type": "Mãe"}
    )
    assert st_link == 201

    st_put, _, updated_parent = _json_request(
        host,
        port,
        "PUT",
        f"/api/parents/{pid}",
        {
            "name": "Fernanda Etapa1 Atualizada",
            "email": "fernanda.etapa1@email.com",
            "cpf": "52998224725",
            "phone": "(88) 98888-7777",
        },
    )
    assert st_put == 200
    assert updated_parent["phone"] == "(88) 98888-7777"
    assert 1 in updated_parent["dependents"]

    # BE-13: PUT /api/classrooms/1 em turma com alunos matriculados funciona sem erro referencial
    st_cls_get, _, cls1 = _json_request(host, port, "GET", "/api/classrooms/1")
    assert st_cls_get == 200
    st_cls_put, _, cls1_upd = _json_request(
        host,
        port,
        "PUT",
        "/api/classrooms/1",
        {
            "year": cls1["year"],
            "identifier": cls1["identifier"],
            "shift": cls1["shift"],
            "education_level": cls1["education_level"],
            "teacher_id": cls1["teacher_id"],
        },
    )
    assert st_cls_put == 200
    assert cls1_upd["classroom_id"] == 1

    # BE-14: POST /api/assessments com max_score > 10.0 retorna 400 (nunca 500) e não trava SQLite
    st_av, _, av_err = _json_request(
        host,
        port,
        "POST",
        "/api/assessments",
        {
            "subject": "Matemática",
            "bimester": "PRIMEIRO",
            "academic_year": 2026,
            "max_score": 20.0,
            "title": "Avaliação Fora do Limite",
        },
    )
    assert st_av == 400
    assert "max_score" in av_err["errors"]

    # Confirma que escrita subsequente segue instantânea
    st_del, _, _ = _json_request(host, port, "DELETE", f"/api/parents/{pid}")
    assert st_del == 204
