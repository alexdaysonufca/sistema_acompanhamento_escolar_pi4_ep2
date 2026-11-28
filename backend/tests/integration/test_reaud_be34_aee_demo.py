"""
Reauditoria UX/QA — BE-34: numa instalação nova o módulo AEE vinha vazio.

Verifica, a partir de um banco criado do zero (o que quem clona o repositório recebe), que a
carga inicial traz uma professora do AEE, a inclusão do João, horários, PEI publicado e vagas
futuras — e que tudo aparece para a equipe AEE e para a família, com token obrigatório.
"""

import contextlib
import io
import json
import threading
import urllib.error
import urllib.request
from datetime import date

import pytest

from src.presentation.seed_data import DEFAULT_DEMO_PASSWORD, ensure_seed_aee_demo, seed_database
from src.presentation.server import create_server

pytestmark = pytest.mark.auth_enforced


def _get(base, path, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    request = urllib.request.Request(base + path, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=15) as resp:
            raw, ctype = resp.read(), resp.headers.get("Content-Type", "")
            return resp.status, (json.loads(raw) if "json" in ctype else resp.headers.get("Content-Disposition"))
    except urllib.error.HTTPError as err:
        return err.code, None


def _token(base, email):
    body = json.dumps({"email": email, "password": DEFAULT_DEMO_PASSWORD}).encode("utf-8")
    request = urllib.request.Request(base + "/api/auth/login", data=body, method="POST", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=15) as resp:
        return json.loads(resp.read())["token"]


@pytest.fixture(scope="module")
def instalacao_nova(tmp_path_factory):
    db_file = str(tmp_path_factory.mktemp("be34") / "nova.db")
    with contextlib.redirect_stdout(io.StringIO()):
        seed_database(db_file)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", db_file
    finally:
        server.shutdown()
        server.server_close()


def test_be34_equipe_aee_ve_dados_completos(instalacao_nova):
    base, _ = instalacao_nova
    token = _token(base, "aee@escola.edu.br")
    status, professionals = _get(base, "/api/aee/professionals", token)
    assert status == 200 and any("Helena" in p["name"] for p in professionals)
    status, students = _get(base, "/api/aee/students", token)
    assert status == 200 and [s["name"] for s in students] == ["João Silva Oliveira"]
    assert {d["category"] for d in students[0]["disabilities"]} == {"VISUAL", "TEA"}
    status, schedules = _get(base, "/api/aee/student-schedules", token)
    assert status == 200 and {s["weekday"] for s in schedules} == {"SEGUNDA", "QUARTA"}
    status, peis = _get(base, "/api/aee/pei", token)
    assert status == 200 and len(peis) == 1 and peis[0]["status"] == "PUBLICADO"
    status, slots = _get(base, "/api/aee/slots", token)
    assert status == 200 and len(slots) == 2
    for slot in slots:
        slot_day = date.fromisoformat(slot["slot_date"])
        assert slot_day > date.today() and slot_day.weekday() < 5


def test_be34_familia_ve_pei_e_horarios_e_exporta_documento(instalacao_nova):
    base, _ = instalacao_nova
    token = _token(base, "maria.silva@email.com")
    status, aee_student = _get(base, "/api/aee/students/1", token)
    assert status == 200
    status, peis = _get(base, "/api/aee/pei?student_id=1", token)
    assert status == 200 and len(peis) == 1
    status, schedules = _get(base, "/api/aee/student-schedules?student_id=1", token)
    assert status == 200 and len(schedules) == 2
    status, disposition = _get(base, f"/api/aee/pei/{peis[0]['pei_id']}/export?format=html", token)
    assert status == 200 and "PEI_2026_alu_2026_000001.html" in disposition


def test_be34_regente_ve_aluno_com_deficiencia_na_turma(instalacao_nova):
    base, _ = instalacao_nova
    token = _token(base, "carlos.mendes@escola.edu.br")
    status, students = _get(base, "/api/aee/teacher/students-with-disabilities", token)
    assert status == 200 and any(s["name"] == "João Silva Oliveira" for s in students)


def test_be34_carga_do_aee_e_idempotente(instalacao_nova):
    _, db_file = instalacao_nova
    assert ensure_seed_aee_demo(db_file) is False
