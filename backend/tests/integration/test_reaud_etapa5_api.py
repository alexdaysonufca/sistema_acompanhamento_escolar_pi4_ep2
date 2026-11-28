"""
Reauditoria UX/QA — Etapa 5 do plano de correções: consistência da API.

BE-33 (busca sem acento; parâmetro desconhecido → 400), BE-14/BE-31 (PUT parcial, decisão D3),
BE-05 (404 antes da validação), BE-04 (413 legível), BE-20 (enturmação 201/409), BE-23 (rótulos
nos catálogos), BE-15 (< e > em nomes), BE-17 (desempenho), BE-07 (log de inicialização),
BE-06/DOC-01 (operationId e exemplos da OpenAPI que funcionam sem edição) e BE-36 (público da vaga).
"""

import contextlib
import http.client
import io
import json
import re
import threading
from datetime import date
import time
import urllib.error
import urllib.parse
import urllib.request

import pytest

from src.presentation.controllers import AppContext, ParentController
from src.presentation.openapi_spec import OPENAPI_SPEC
from src.presentation.seed_data import DEFAULT_DEMO_PASSWORD, ensure_database_initialized, seed_database
from src.presentation.server import create_server

pytestmark = pytest.mark.auth_enforced


def _start(db_file):
    with contextlib.redirect_stdout(io.StringIO()):
        seed_database(db_file)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _call(base, method, path, token=None, payload=None):
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as resp:
            body = resp.read()
            return resp.status, (json.loads(body) if body else None), resp.headers
    except urllib.error.HTTPError as err:
        body = err.read()
        try:
            return err.code, json.loads(body), err.headers
        except ValueError:
            return err.code, body.decode("utf-8", "replace"), err.headers


def _token(base, email):
    status, body, _ = _call(base, "POST", "/api/auth/login", payload={"email": email, "password": DEFAULT_DEMO_PASSWORD})
    assert status == 200, body
    return body["token"]


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    server, base = _start(str(tmp_path_factory.mktemp("etapa5") / "nova.db"))
    tokens = {k: _token(base, e) for k, e in {
        "dev": "dev@traces.edu.br", "sec": "secretaria@escola.edu.br", "aee": "aee@escola.edu.br",
        "parent": "maria.silva@email.com", "hr": "rh@escola.edu.br",
    }.items()}
    try:
        yield base, tokens
    finally:
        server.shutdown()
        server.server_close()


# ─── BE-33 ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("termo", ["joao", "JOÃO", "João", "jOaO sIlVa"])
def test_be33_busca_sem_acento_e_sem_maiusculas(api, termo):
    base, tokens = api
    q = urllib.parse.quote(termo)
    status, alunos, _ = _call(base, "GET", f"/api/secretaria/students?q={q}", tokens["sec"])
    assert status == 200 and [a["name"] for a in alunos] == ["João Silva Oliveira"]
    status, aee, _ = _call(base, "GET", f"/api/aee/students?q={q}", tokens["aee"])
    assert status == 200 and [a["name"] for a in aee] == ["João Silva Oliveira"]


def test_be33_parametro_desconhecido_responde_400_com_os_aceitos(api):
    base, tokens = api
    status, body, _ = _call(base, "GET", "/api/secretaria/students?search=joao", tokens["sec"])
    assert status == 400
    assert "search" in body["errors"] and "Parâmetros aceitos nesta rota" in body["mensagem"] and " q" in body["mensagem"]
    # paginação documentada continua aceita
    status, page, _ = _call(base, "GET", "/api/secretaria/students?page=1&limit=2", tokens["sec"])
    assert status == 200 and len(page["items"]) == 2


# ─── BE-14 / BE-31 / BE-05 ─────────────────────────────────────────────────────

def test_be14_put_parcial_preserva_os_demais_campos_nos_tres_modulos(api):
    base, tokens = api
    _, antes, _ = _call(base, "GET", "/api/parents/1", tokens["dev"])
    status, depois, _ = _call(base, "PUT", "/api/parents/1", tokens["dev"], {"phone": "(88) 97777-0002"})
    assert status == 200 and depois["phone"] == "(88) 97777-0002"
    assert (depois["name"], depois["email"], depois["cpf"]) == (antes["name"], antes["email"], antes["cpf"])

    _, ficha_antes, _ = _call(base, "GET", "/api/secretaria/students/1", tokens["sec"])
    status, ficha, _ = _call(base, "PUT", "/api/secretaria/students/1", tokens["sec"], {"phone": "(88) 97777-0003"})
    assert status == 200 and ficha["phone"] == "(88) 97777-0003"
    for campo in ("name", "cpf", "registration", "guardians", "disabilities", "address"):
        assert ficha[campo] == ficha_antes[campo], campo
    assert ficha["current_enrollment"]["classroom_id"] == ficha_antes["current_enrollment"]["classroom_id"]

    status, tipo, _ = _call(base, "PUT", "/api/aee/support-types/1", tokens["aee"], {"name": "Apoio revisado"})
    assert status == 200 and tipo["name"] == "Apoio revisado" and tipo["category"] == "SALA_RECURSOS"


def test_be14_campo_obrigatorio_continua_sem_aceitar_nulo_ou_vazio(api):
    base, tokens = api
    status, body, _ = _call(base, "PUT", "/api/parents/1", tokens["dev"], {"name": None})
    assert status == 400 and "name" in body["errors"]
    status, body, _ = _call(base, "PUT", "/api/rh/employees/1", tokens["hr"], {"email": "  "})
    assert status == 400 and "email" in body["errors"]


@pytest.mark.parametrize("path", [
    "/api/aee/slots/9999", "/api/aee/pei/9999", "/api/aee/sessions/9999", "/api/aee/support-types/9999",
    "/api/aee/appointments/9999", "/api/aee/documents/9999", "/api/students/9999", "/api/rh/employees/9999",
])
def test_be05_put_em_registro_inexistente_responde_404_antes_de_validar(api, path):
    base, tokens = api
    assert _call(base, "PUT", path, tokens["dev"], {})[0] == 404


# ─── BE-04 / cabeçalho Server ──────────────────────────────────────────────────

def test_be04_corpo_de_12_mb_recebe_json_413_e_server_sem_espaco(api):
    base, _ = api
    host, port = base.replace("http://", "").split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=30)
    corpo = b'{"x":"' + b"a" * (12 * 1024 * 1024) + b'"}'
    conn.request("POST", "/api/auth/login", body=corpo, headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    body = json.loads(resp.read())
    conn.close()
    assert resp.status == 413 and body["code"] == 413 and "8 MB" in body["mensagem"]
    assert resp.getheader("Server") == "TrAcEs-API/1.0"


# ─── BE-20 / BE-23 / BE-15 ─────────────────────────────────────────────────────

def test_be20_enturmacao_201_e_repeticao_409(api):
    base, tokens = api
    status, novo, _ = _call(base, "POST", "/api/students", tokens["dev"],
                            {"name": "Lia Enturmação", "registration": "ALU-2026-000090",
                             "email": "lia.enturmacao@aluno.escola.edu.br", "phone": "(88) 99100-1090"})
    assert status == 201
    corpo = {"classroom_id": 2, "academic_year": 2026}
    assert _call(base, "POST", f"/api/secretaria/students/{novo['id']}/enrollments", tokens["sec"], corpo)[0] == 201
    status, body, _ = _call(base, "POST", f"/api/secretaria/students/{novo['id']}/enrollments", tokens["sec"], corpo)
    assert status == 409 and "já está matriculado" in body["mensagem"]


def test_be23_catalogos_com_rotulos_em_portugues(api):
    base, tokens = api
    _, sec, _ = _call(base, "GET", "/api/secretaria/catalog", tokens["sec"])
    assert sec["mobility_aids"][0]["label"] == "Cadeira de rodas"
    assert sec["labels"]["accessibility_resources"]["TEXTO_BRAILE"] == "Texto em braile"
    assert sec["labels"]["guardian_roles"]["MAE"] == "Mãe" and "MAE" in sec["guardian_roles"]
    _, aee, _ = _call(base, "GET", "/api/aee/catalog", tokens["aee"])
    assert aee["labels"]["shifts"]["MANHA"] == "Manhã" and aee["labels"]["pei_statuses"]["PUBLICADO"] == "Publicado"


def test_be15_nome_com_sinais_de_html_e_recusado(api):
    base, tokens = api
    status, body, _ = _call(base, "POST", "/api/students", tokens["dev"],
                            {"name": "<img src=x onerror=alert(1)>", "registration": "ALU-2026-000091",
                             "email": "html@aluno.escola.edu.br", "phone": "(88) 99100-1091"})
    assert status == 400 and "< ou >" in body["errors"]["name"]


# ─── BE-36 ─────────────────────────────────────────────────────────────────────

def test_be36_publico_da_vaga_usa_os_codigos_reais_de_perfil(api):
    base, tokens = api
    status, slots, _ = _call(base, "GET", "/api/aee/slots", tokens["aee"])
    emp = slots[0]["employee_id"]
    status, vaga, _ = _call(base, "POST", "/api/aee/slots", tokens["aee"],
                            {"employee_id": emp, "service_type": "REUNIAO", "slot_date": slots[0]["slot_date"],
                             "start_time": "10:00", "end_time": "11:00", "target_audience": "DOCENTES"})
    assert status == 201
    pedido = {"requester_role": "PARENT", "requester_name": "Maria Silva Oliveira", "student_id": 1,
              "slot_id": vaga["slot_id"], "requested_service": "REUNIAO", "justification": "Conversar sobre provas."}
    status, body, _ = _call(base, "POST", "/api/aee/appointments", tokens["parent"], pedido)
    assert status == 403 and "reservado para docentes" in body["mensagem"]
    # a equipe do AEE reserva vagas abertas a todos, com data e horário vindos da própria vaga
    status, appt, _ = _call(base, "POST", "/api/aee/appointments", tokens["aee"], {**pedido, "slot_id": slots[0]["slot_id"]})
    assert status == 201 and appt["appointment_date"] == slots[0]["slot_date"]


# ─── BE-17 / BE-07 ─────────────────────────────────────────────────────────────

def test_be17_painel_da_familia_abaixo_de_50_ms(tmp_path):
    db_file = str(tmp_path / "desempenho.db")
    with contextlib.redirect_stdout(io.StringIO()):
        seed_database(db_file)
    ctrl = ParentController(AppContext(db_file))
    ctrl.get_dependents(1)
    inicio = time.perf_counter()
    for _ in range(5):
        ctrl.get_dependents(1)
        ctrl.get_report_card(1, 2026)
    media_ms = (time.perf_counter() - inicio) / 5 * 1000
    assert media_ms < 50, f"dependentes + boletim levaram {media_ms:.1f} ms"


def test_be07_banco_existente_imprime_uma_linha(tmp_path):
    db_file = str(tmp_path / "log.db")
    with contextlib.redirect_stdout(io.StringIO()):
        ensure_database_initialized(db_file)
    saida = io.StringIO()
    with contextlib.redirect_stdout(saida):
        ensure_database_initialized(db_file)
    linhas = [linha for linha in saida.getvalue().splitlines() if linha.strip()]
    assert len(linhas) == 1 and "Banco existente verificado (41 tabelas" in linhas[0]


# ─── BE-06 / DOC-01 ────────────────────────────────────────────────────────────

def _resolve(schema):
    while isinstance(schema, dict) and "$ref" in schema:
        schema = OPENAPI_SPEC["components"]["schemas"][schema["$ref"].rsplit("/", 1)[-1]]
    return schema or {}


def _sample(schema):
    """Mesmo preenchimento do Swagger UI: example, default, primeiro valor do enum ou tipo."""
    schema = _resolve(schema)
    if "example" in schema:
        return schema["example"]
    if "default" in schema:
        return schema["default"]
    if "enum" in schema:
        return schema["enum"][0]
    if schema.get("type") == "object" or "properties" in schema:
        return {k: _sample(v) for k, v in schema.get("properties", {}).items()}
    if schema.get("type") == "array":
        return [_sample(schema.get("items", {}))]
    if schema.get("format") == "date":
        return date.today().isoformat()  # o Swagger UI preenche datas com o dia atual
    return {"integer": 0, "number": 0, "boolean": True}.get(schema.get("type"), "string")


def test_doc01_todas_as_operacoes_tem_operation_id_unico():
    ids = [op.get("operationId") for item in OPENAPI_SPEC["paths"].values()
           for method, op in item.items() if method in ("get", "post", "put", "delete")]
    assert all(ids) and len(ids) == len(set(ids))


def test_doc01_exemplos_de_corpo_funcionam_sem_edicao_numa_instalacao_nova(tmp_path):
    server, base = _start(str(tmp_path / "exemplos.db"))
    try:
        token = _token(base, "dev@traces.edu.br")
        falhas = []
        total = 0
        for path, item in OPENAPI_SPEC["paths"].items():
            for method in ("post", "put"):
                op = item.get(method)
                if not op or "requestBody" not in op:
                    continue
                content = op["requestBody"]["content"].get("application/json", {})
                corpo = content["example"] if "example" in content else _sample(content.get("schema", {}))
                concreto = path
                for prm in op.get("parameters", []):
                    if isinstance(prm, dict) and prm.get("in") == "path":
                        valor = prm.get("example", prm.get("schema", {}).get("example", 1))
                        concreto = concreto.replace("{" + prm["name"] + "}", str(valor))
                concreto = re.sub(r"\{[^}]+\}", "1", concreto)
                status, body, _ = _call(base, method.upper(), concreto, token, corpo)
                total += 1
                if status >= 300:
                    falhas.append(f"{status} {method.upper()} {path}: {str(body)[:160]}")
        assert total >= 50 and not falhas, "\n".join(falhas)
    finally:
        server.shutdown()
        server.server_close()
