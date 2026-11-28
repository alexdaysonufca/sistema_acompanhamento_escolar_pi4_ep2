"""
Reauditoria UX/QA — Etapa 9 do plano de correções: reauditoria final.

Resíduo do BE-04 encontrado ao reexecutar ``etapa1_nucleo_api.py``: sem token, um corpo grande
recebia 401 sem que o servidor lesse o corpo, e o cliente via "conexão anulada" em vez do JSON.
"""

import contextlib
import http.client
import io
import json
import threading

import pytest

from src.presentation.seed_data import seed_database
from src.presentation.server import create_server

pytestmark = pytest.mark.auth_enforced


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    db_file = str(tmp_path_factory.mktemp("etapa9") / "nova.db")
    with contextlib.redirect_stdout(io.StringIO()):
        seed_database(db_file)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield "127.0.0.1", server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()


def test_status_devolvidos_pela_api_estao_documentados_na_openapi():
    """A Swagger UI mostrava como "Undocumented" o 409 do PEI repetido, entre outros."""
    from src.presentation.openapi_spec import OPENAPI_SPEC

    for item in OPENAPI_SPEC["paths"].values():
        for metodo in ("post", "put"):
            op = item.get(metodo)
            if op and "requestBody" in op:
                assert {"413", "415"} <= set(op["responses"]), op.get("operationId")
    esperados = [
        ("/api/students", "post", "409"), ("/api/parents", "post", "409"), ("/api/classrooms", "post", "409"),
        ("/api/aee/pei", "post", "409"), ("/api/aee/support-types", "post", "409"),
        ("/api/teacher/classes", "get", "404"), ("/api/aee/sessions", "get", "400"),
    ]
    for caminho, metodo, status in esperados:
        assert status in OPENAPI_SPEC["paths"][caminho][metodo]["responses"], (caminho, metodo, status)
    # parâmetro de consulta desconhecido responde 400 em qualquer rota
    for caminho, item in OPENAPI_SPEC["paths"].items():
        for metodo in ("get", "post", "put", "delete"):
            if metodo in item:
                assert "400" in item[metodo]["responses"], (metodo.upper(), caminho)
    assert "503" in OPENAPI_SPEC["paths"]["/api/health"]["get"]["responses"]
    assert "404" in OPENAPI_SPEC["paths"]["/api/aee/messages"]["post"]["responses"]


def _post(host, port, path, corpo, conn=None):
    conn = conn or http.client.HTTPConnection(host, port, timeout=30)
    conn.request("POST", path, body=corpo, headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    return conn, resp, json.loads(resp.read())


def test_corpo_grande_sem_token_recebe_json_401(api):
    host, port = api
    corpo = b'{"x":"' + b"a" * (12 * 1024 * 1024) + b'"}'
    conn, resp, body = _post(host, port, "/api/students", corpo)
    conn.close()
    assert resp.status == 401 and body["code"] == 401
    assert resp.getheader("Connection") == "close"


def test_corpo_pequeno_nao_lido_nao_contamina_a_proxima_requisicao(api):
    """Após um 401 com corpo não lido, a conexão é fechada; uma nova conexão funciona normalmente."""
    host, port = api
    conn, resp, body = _post(host, port, "/api/students", b'{"name": "Teste"}')
    conn.close()
    assert resp.status == 401
    conn = http.client.HTTPConnection(host, port, timeout=10)
    conn.request("GET", "/api/health")
    resp = conn.getresponse()
    assert resp.status == 200 and json.loads(resp.read())["status"] == "ok"
    # requisição sem corpo mantém a conexão aberta (keep-alive)
    conn.request("GET", "/api/health")
    assert conn.getresponse().status == 200
    conn.close()
