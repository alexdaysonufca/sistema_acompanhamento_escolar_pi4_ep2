"""
Reauditoria UX/QA — Etapa 2 do plano de correções: autenticação e autorização.

Reproduz os cenários exatos que falharam na auditoria (BE-02, BE-03, BE-09, BE-10, BE-18,
BE-24, BE-25) contra um servidor HTTP real, no modo padrão da aplicação (`enforced`).
"""

import base64
import io
import json
import os
import contextlib
import threading
import urllib.error
import urllib.request
from typing import Any, Dict, Optional, Tuple

import pytest

from src.application.auth_service import demo_accounts_enabled, get_auth_mode
from src.presentation.seed_data import DEFAULT_DEMO_PASSWORD, ensure_seed_credentials_and_profiles, seed_database
from src.presentation.server import create_server

pytestmark = pytest.mark.auth_enforced

ACCOUNTS = {
    "PARENT": "maria.silva@email.com",
    "STUDENT": "joao.silva@aluno.escola.edu.br",
    "TEACHER": "carlos.mendes@escola.edu.br",
    "SECRETARY": "secretaria@escola.edu.br",
    "HR": "rh@escola.edu.br",
    "AEE": "aee@escola.edu.br",
    "DEV": "dev@traces.edu.br",
}
PDF_B64 = base64.b64encode(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n").decode("ascii")


def _req(base: str, method: str, path: str, body: Any = None, token: Optional[str] = None) -> Tuple[int, Any]:
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=15) as resp:
            status, raw, ctype = resp.status, resp.read(), resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as err:
        status, raw, ctype = err.code, err.read(), err.headers.get("Content-Type", "")
    if "json" in ctype and raw:
        return status, json.loads(raw.decode("utf-8"))
    return status, raw


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    db_file = str(tmp_path_factory.mktemp("authz") / "authz.db")
    with contextlib.redirect_stdout(io.StringIO()):
        seed_database(db_file)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        yield base, db_file
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture(scope="module")
def tokens(api):
    base, _ = api
    result: Dict[str, str] = {}
    for role, email in ACCOUNTS.items():
        status, data = _req(base, "POST", "/api/auth/login", {"email": email, "password": DEFAULT_DEMO_PASSWORD})
        assert status == 200, f"login {role}: {data}"
        assert data["user"]["role"] == role
        result[role] = data["token"]
    return result


def _new_student(base: str, token: str, suffix: str) -> int:
    status, data = _req(
        base,
        "POST",
        "/api/students",
        {
            "name": f"Estudante Sem Vinculo {suffix}",
            "registration": f"AUTHZ-{suffix}",
            "email": f"authz.{suffix.lower()}@aluno.escola.edu.br",
            "phone": "(88) 99111-2233",
        },
        token,
    )
    assert status == 201, data
    return data["id"]


# ─── BE-03: modo padrão, rotas públicas e login ────────────────────────────────

def test_be03_modo_padrao_e_enforced_sem_variavel(monkeypatch):
    monkeypatch.delenv("TRACES_AUTH_MODE", raising=False)
    assert get_auth_mode() == "enforced"
    monkeypatch.setenv("TRACES_AUTH_MODE", "qualquer-coisa")
    assert get_auth_mode() == "enforced"
    monkeypatch.setenv("TRACES_AUTH_MODE", "demo")
    assert get_auth_mode() == "demo"


def test_be03_rotas_publicas_e_anonimo_bloqueado(api):
    base, _ = api
    for path in ("/", "/api/health", "/openapi.json", "/apispec_1.json", "/docs", "/apidocs/"):
        status, _ = _req(base, "GET", path)
        assert status == 200, path
    status, health = _req(base, "GET", "/api/health")
    assert health["auth_mode"] == "enforced"
    assert health["demo_accounts"] is True
    for path in ("/api/students", "/api/rh/employees", "/api/parent/dependents", "/api/aee/students", "/api/auth/me"):
        status, body = _req(base, "GET", path)
        assert status == 401, f"{path} deveria exigir token: {status} {body}"


def test_be03_login_exige_senha_e_nao_revela_contas(api):
    base, _ = api
    status, body = _req(base, "POST", "/api/auth/login", {"role": "DEV"})
    assert status == 400 and set(body["errors"]) == {"email", "password"}
    status, _ = _req(base, "POST", "/api/auth/login", {"email": ACCOUNTS["DEV"], "role": "DEV"})
    assert status == 400
    status, _ = _req(base, "POST", "/api/auth/login", {"email": ACCOUNTS["DEV"], "password": "errada"})
    assert status == 401
    status, wrong_role = _req(base, "POST", "/api/auth/login", {"email": ACCOUNTS["PARENT"], "password": DEFAULT_DEMO_PASSWORD, "role": "DEV"})
    status_unknown, unknown = _req(base, "POST", "/api/auth/login", {"email": "ninguem@escola.edu.br", "password": DEFAULT_DEMO_PASSWORD})
    assert status == status_unknown == 401
    assert wrong_role["mensagem"] == unknown["mensagem"]


def test_auth_me_devolve_usuario_do_token(api, tokens):
    base, _ = api
    status, me = _req(base, "GET", "/api/auth/me", token=tokens["PARENT"])
    assert status == 200
    assert me["user"]["role"] == "PARENT" and me["user"]["email"] == ACCOUNTS["PARENT"]
    assert me["auth_mode"] == "enforced"


# ─── BE-02 / BE-09: permissões por perfil ──────────────────────────────────────

@pytest.mark.parametrize(
    "role, method, path, body, expected",
    [
        ("PARENT", "POST", "/api/students", {}, 403),
        ("PARENT", "PUT", "/api/students/1", {}, 403),
        ("PARENT", "POST", "/api/parents", {}, 403),
        ("STUDENT", "DELETE", "/api/parents/1", None, 403),
        ("PARENT", "GET", "/api/rh/employees", None, 403),
        ("PARENT", "GET", "/api/secretaria/students", None, 403),
        ("SECRETARY", "POST", "/api/teacher/assessments/add", {}, 403),
        ("SECRETARY", "POST", "/api/teacher/grades/bulk", {}, 403),
        ("SECRETARY", "GET", "/api/rh/employees", None, 403),
        ("TEACHER", "POST", "/api/rh/employees", {}, 403),
        ("TEACHER", "GET", "/api/secretaria/students", None, 403),
        ("HR", "GET", "/api/aee/students", None, 403),
        ("HR", "GET", "/api/secretaria/students", None, 403),
        ("STUDENT", "GET", "/api/aee/sessions", None, 403),
        ("PARENT", "DELETE", "/api/aee/appointments/1", None, 403),
        ("SECRETARY", "GET", "/api/secretaria/students", None, 200),
        ("HR", "GET", "/api/rh/employees", None, 200),
        ("TEACHER", "GET", "/api/teacher/classes", None, 200),
        ("AEE", "GET", "/api/aee/students", None, 200),
        ("AEE", "GET", "/api/secretaria/students", None, 200),
        ("DEV", "GET", "/api/rh/employees", None, 200),
    ],
)
def test_be02_matriz_de_permissoes_por_perfil(api, tokens, role, method, path, body, expected):
    base, _ = api
    status, data = _req(base, method, path, body, tokens[role])
    assert status == expected, f"{role} {method} {path}: {status} {data}"


def test_be09_responsavel_nao_exclui_estudante(api, tokens):
    base, _ = api
    student_id = _new_student(base, tokens["DEV"], "BE09")
    status, _ = _req(base, "DELETE", f"/api/students/{student_id}", token=tokens["PARENT"])
    assert status == 403
    status, still_there = _req(base, "GET", f"/api/students/{student_id}", token=tokens["DEV"])
    assert status == 200 and still_there["id"] == student_id
    status, _ = _req(base, "DELETE", f"/api/students/{student_id}", token=tokens["SECRETARY"])
    assert status == 204


# ─── BE-10: acesso por vínculo ─────────────────────────────────────────────────

def test_be10_estudante_so_ve_os_proprios_dados(api, tokens):
    base, _ = api
    token = tokens["STUDENT"]  # João (id 1)
    assert _req(base, "GET", "/api/students/1/report-card", token=token)[0] == 200
    assert _req(base, "GET", "/api/students/3/report-card", token=token)[0] == 403
    assert _req(base, "GET", "/api/students/2/attendance", token=token)[0] == 403
    status, students = _req(base, "GET", "/api/students", token=token)
    assert status == 200 and [s["id"] for s in students] == [1]
    status, dependents = _req(base, "GET", "/api/parent/dependents?parent_id=1", token=token)
    assert status == 200 and [d["student_id"] for d in dependents] == [1]


def test_be10_responsavel_so_ve_os_dependentes(api, tokens):
    base, _ = api
    token = tokens["PARENT"]  # Maria: dependentes 1, 2 e 3
    outsider = _new_student(base, tokens["DEV"], "BE10")
    assert _req(base, "GET", "/api/students/2/report-card", token=token)[0] == 200
    assert _req(base, "GET", f"/api/students/{outsider}", token=token)[0] == 403
    assert _req(base, "GET", f"/api/students/{outsider}/report-card", token=token)[0] == 403
    status, students = _req(base, "GET", "/api/students", token=token)
    assert outsider not in [s["id"] for s in students]
    status, parents = _req(base, "GET", "/api/parents", token=token)
    assert [p["id"] for p in parents] == [1]
    assert _req(base, "GET", "/api/parent/dependents?parent_id=999", token=token)[0] == 403
    status, own = _req(base, "GET", "/api/parent/dependents", token=token)
    assert status == 200 and {d["student_id"] for d in own} == {1, 2, 3}


def test_be10_equipe_precisa_informar_o_responsavel(api, tokens):
    base, _ = api
    assert _req(base, "GET", "/api/parent/dependents", token=tokens["SECRETARY"])[0] == 400
    assert _req(base, "GET", "/api/parent/dependents?parent_id=1", token=tokens["SECRETARY"])[0] == 200


# ─── BE-18: laudo médico ───────────────────────────────────────────────────────

def test_be18_download_de_laudo_restrito(api, tokens):
    base, _ = api
    status, report = _req(
        base,
        "POST",
        "/api/secretaria/students/1/medical-report",
        {"file_name": "laudo.pdf", "mime_type": "application/pdf", "content_base64": PDF_B64},
        tokens["SECRETARY"],
    )
    assert status == 201, report
    url = report["download_url"]
    assert _req(base, "GET", url)[0] == 401
    for role, expected in (("TEACHER", 403), ("HR", 403), ("STUDENT", 403), ("PARENT", 200), ("AEE", 200), ("SECRETARY", 200)):
        assert _req(base, "GET", url, token=tokens[role])[0] == expected, role


# ─── BE-24 / BE-25: agendamentos e mensagens do AEE ────────────────────────────

def _appointment(student_id: int = 1, requester_role: str = "PARENT") -> Dict[str, Any]:
    return {
        "requester_role": requester_role,
        "requester_name": "Maria Silva",
        "student_id": student_id,
        "requested_service": "REUNIAO",
        "appointment_date": "2027-03-15",
        "start_time": "09:00",
        "end_time": "10:00",
        "justification": "Conversar sobre adaptações.",
    }


def test_be24_responsavel_so_cancela_o_proprio_agendamento(api, tokens):
    base, _ = api
    # O papel do solicitante vem do token, mesmo que o corpo diga outra coisa
    status, appt = _req(base, "POST", "/api/aee/appointments", _appointment(requester_role="AEE_TEACHER"), tokens["PARENT"])
    assert status == 201, appt
    assert appt["requester_role"] == "PARENT" and appt["requester_id"] == 1
    appt_id = appt["appointment_id"]
    assert _req(base, "PUT", f"/api/aee/appointments/{appt_id}", {"status": "CONFIRMADO"}, tokens["PARENT"])[0] == 403
    assert _req(base, "PUT", f"/api/aee/appointments/{appt_id}", {"status": "CANCELADO", "team_response": "ok"}, tokens["PARENT"])[0] == 403
    status, cancelled = _req(base, "PUT", f"/api/aee/appointments/{appt_id}", {"status": "CANCELADO"}, tokens["PARENT"])
    assert status == 200 and cancelled["status"] == "CANCELADO"

    status, other = _req(base, "POST", "/api/aee/appointments", _appointment(), tokens["PARENT"])
    assert status == 201
    status, confirmed = _req(base, "PUT", f"/api/aee/appointments/{other['appointment_id']}", {"status": "CONFIRMADO"}, tokens["AEE"])
    assert status == 200 and confirmed["status"] == "CONFIRMADO"


def test_be24_familia_nao_agenda_para_estudante_sem_vinculo(api, tokens):
    base, _ = api
    outsider = _new_student(base, tokens["DEV"], "BE24")
    assert _req(base, "POST", "/api/aee/appointments", _appointment(student_id=outsider), tokens["PARENT"])[0] == 403


def test_be25_mensagem_so_e_excluida_por_quem_enviou(api, tokens):
    base, _ = api
    message = {
        "sender_role": "PARENT",
        "sender_name": "Maria Silva",
        "recipient_role": "AEE_TEACHER",
        "subject": "Dúvida",
        "content": "Mensagem da mãe para a equipe AEE.",
        "student_id": 1,
    }
    status, created = _req(base, "POST", "/api/aee/messages", message, tokens["PARENT"])
    assert status == 201, created
    msg_id = created["message_id"]
    assert created["sender_id"] == 1
    assert _req(base, "DELETE", f"/api/aee/messages/{msg_id}", token=tokens["STUDENT"])[0] == 403
    assert _req(base, "DELETE", f"/api/aee/messages/{msg_id}", token=tokens["TEACHER"])[0] == 403
    assert _req(base, "DELETE", f"/api/aee/messages/{msg_id}", token=tokens["PARENT"])[0] == 204


def test_be10_familia_nao_ve_mensagens_de_outros_estudantes(api, tokens):
    base, _ = api
    outsider = _new_student(base, tokens["DEV"], "MSG")
    status, _ = _req(
        base,
        "POST",
        "/api/aee/messages",
        {
            "sender_role": "AEE_TEACHER",
            "sender_name": "Equipe AEE",
            "recipient_role": "PARENT",
            "subject": "Aviso individual",
            "content": "Mensagem sobre outro estudante.",
            "student_id": outsider,
        },
        tokens["AEE"],
    )
    assert status == 201
    status, visible = _req(base, "GET", "/api/aee/messages", token=tokens["PARENT"])
    assert status == 200 and all(m.get("student_id") != outsider for m in visible)
    assert _req(base, "GET", f"/api/aee/messages?student_id={outsider}", token=tokens["PARENT"])[0] == 403


# ─── D1 / D2: contas de demonstração e servidor no modo demo ───────────────────

def test_d2_modo_demo_escuta_apenas_localmente(monkeypatch, tmp_path):
    monkeypatch.setenv("TRACES_AUTH_MODE", "demo")
    db_file = str(tmp_path / "demo.db")
    with contextlib.redirect_stdout(io.StringIO()):
        seed_database(db_file)
    server = create_server(host="0.0.0.0", port=0, db_path=db_file)
    try:
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()


def test_d1_contas_de_demonstracao_desativadas_em_producao(monkeypatch, tmp_path):
    db_file = str(tmp_path / "prod.db")
    with contextlib.redirect_stdout(io.StringIO()):
        seed_database(db_file)
    monkeypatch.setenv("ENV", "production")
    assert demo_accounts_enabled() is False
    ensure_seed_credentials_and_profiles(db_file)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        status, _ = _req(base, "POST", "/api/auth/login", {"email": ACCOUNTS["DEV"], "password": DEFAULT_DEMO_PASSWORD})
        assert status == 403
        assert _req(base, "GET", "/api/health")[1]["demo_accounts"] is False
    finally:
        server.shutdown()
        server.server_close()
