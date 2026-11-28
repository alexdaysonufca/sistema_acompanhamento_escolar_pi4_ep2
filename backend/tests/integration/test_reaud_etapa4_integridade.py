"""
Reauditoria UX/QA — Etapa 4 do plano de correções: integridade de dados.

Cenários da auditoria reexecutados contra uma instalação nova, com token obrigatório:
BE-01 (DELETE de frequência), BE-11/BE-16 (chamada em lote), BE-12 (tamanho de texto), BE-13 (ano
da turma), BE-19 (faixa de idade), BE-21/BE-27 (rótulos), BE-22 (responsável legal sem duplicata),
BE-26 (documentos sem texto presumido), BE-28 (vagas e turnos), BE-29/BE-35 (inclusão ativa no AEE),
BE-30 (reinclusão), BE-32 (subopção) e a carga inicial (FE-04, frequência só em dias letivos).
"""

import contextlib
import io
import json
import sqlite3
import threading
import urllib.error
import urllib.request
from datetime import date, timedelta

import pytest

from src.presentation.seed_data import (
    DEFAULT_DEMO_PASSWORD,
    ensure_database_initialized,
    seed_database,
)
from src.presentation.server import create_server

pytestmark = pytest.mark.auth_enforced

ADDRESS = {
    "street": "Rua da Auditoria", "number": "10", "neighborhood": "Centro",
    "cep": "63010-000", "city": "Juazeiro do Norte", "state": "CE",
}
STUDENT_FORM = {
    "name": "Estudante Etapa Quatro", "cpf": "529.982.247-25", "email": "etapa4@aluno.escola.edu.br",
    "phone": "(88) 99111-0001",
    "emergency_contact": {"name": "Tia Auditoria", "phone": "(88) 98888-2222", "relationship": "TIA"},
    "birth_date": "2013-05-20", "nationality": "Brasileira", "birthplace": "Crato - CE", "blood_type": "A+",
    "address": ADDRESS,
    "guardians": [{"role": "MAE", "name": "Mãe Auditoria", "cpf": "111.444.777-35",
                   "phone": "(88) 98888-1111", "email": "mae.auditoria@email.com"}],
    "academic_year": 2026,
}
EMPLOYEE_FORM = {
    "name": "Funcionária Etapa Quatro", "cpf": "153.509.460-56", "email": "func.etapa4@escola.edu.br",
    "phone": "(88) 99222-0001", "role": "PROFESSOR", "employment_link": "EFETIVO", "contract_type": "CLT",
    "birth_date": "1990-02-02", "nationality": "Brasileira", "birthplace": "Crato - CE", "blood_type": "B+",
    "address": ADDRESS, "mother_name": "Mãe da Funcionária", "subjects": ["Matemática"],
}


def _call(base, method, path, token=None, payload=None, raw=False):
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as resp:
            body = resp.read()
            if raw:
                return resp.status, body.decode("utf-8")
            return resp.status, (json.loads(body) if body else None)
    except urllib.error.HTTPError as err:
        body = err.read()
        try:
            return err.code, json.loads(body)
        except ValueError:
            return err.code, body.decode("utf-8", "replace")


def _token(base, email):
    status, body = _call(base, "POST", "/api/auth/login", payload={"email": email, "password": DEFAULT_DEMO_PASSWORD})
    assert status == 200, body
    return body["token"]


def _future_day(weekday: int, days_ahead: int = 10) -> str:
    day = date.today() + timedelta(days=days_ahead)
    while day.weekday() != weekday:
        day += timedelta(days=1)
    return day.isoformat()


@pytest.fixture(scope="module")
def api(tmp_path_factory, monkeypatch_module):
    monkeypatch_module.setenv("TRACES_SCHOOL_NAME", "EMEF Padre Cícero")
    db_file = str(tmp_path_factory.mktemp("etapa4") / "nova.db")
    with contextlib.redirect_stdout(io.StringIO()):
        seed_database(db_file)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    tokens = {
        "dev": _token(base, "dev@traces.edu.br"),
        "teacher": _token(base, "carlos.mendes@escola.edu.br"),
        "aee": _token(base, "aee@escola.edu.br"),
        "sec": _token(base, "secretaria@escola.edu.br"),
        "hr": _token(base, "rh@escola.edu.br"),
    }
    try:
        yield base, tokens, db_file
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


def _helena_id(base, tokens):
    status, professionals = _call(base, "GET", "/api/aee/professionals", tokens["aee"])
    assert status == 200
    return next(p["employee_id"] for p in professionals if "Helena" in p["name"])


# ─── Chamada ───────────────────────────────────────────────────────────────────

def test_be11_be16_chamada_recusa_aluno_de_outra_turma_e_mensagem_em_pt_br(api):
    base, tokens, db_file = api
    outra_turma = {"date": "2026-12-02", "subject": "Matemática", "classroom_id": 2,
                   "records": [{"student_id": 1, "is_present": True}]}
    status, body = _call(base, "POST", "/api/teacher/attendance/bulk", tokens["teacher"], outra_turma)
    assert status == 400
    assert "records[0].student_id" in body["errors"] and "Nenhum registro" in body["mensagem"]
    with sqlite3.connect(db_file) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM attendance WHERE student_id = 1 AND attendance_date = '2026-12-02'"
        ).fetchone()[0] == 0

    correta = {**outra_turma, "classroom_id": 1}
    status, body = _call(base, "POST", "/api/teacher/attendance/bulk", tokens["teacher"], correta)
    assert status == 201
    assert body["message"] == "Chamada de 02/12/2026 registrada (1 aluno)."


def test_be01_exclui_registro_de_chamada_real_e_inexistente(api):
    base, tokens, _ = api
    _call(base, "POST", "/api/teacher/attendance/bulk", tokens["teacher"],
          {"date": "2026-12-03", "subject": "Matemática", "classroom_id": 1,
           "records": [{"student_id": 3, "is_present": False}]})
    status, rows = _call(base, "GET", "/api/teacher/attendance?classroom_id=1&subject=Matem%C3%A1tica&date=2026-12-03",
                         tokens["teacher"])
    assert status == 200
    att_id = next(r["attendance_id"] for r in rows["records"] if r["student_id"] == 3)
    assert _call(base, "DELETE", f"/api/teacher/attendance/{att_id}", tokens["teacher"])[0] == 204
    assert _call(base, "DELETE", f"/api/teacher/attendance/{att_id}", tokens["teacher"])[0] == 404


# ─── Validação de entrada ──────────────────────────────────────────────────────

def test_be12_textos_longos_recusados_e_limites_publicados_na_openapi(api):
    base, tokens, _ = api
    status, body = _call(base, "POST", "/api/students", tokens["dev"],
                         {"name": "A" * 5000, "registration": "AUD-LONG", "email": "longo@escola.edu.br",
                          "phone": "(88) 99999-0002"})
    assert status == 400 and "no máximo 120" in body["errors"]["name"]
    status, spec = _call(base, "GET", "/openapi.json")
    assert status == 200
    assert spec["components"]["schemas"]["SecretariaStudentInput"]["properties"]["name"]["maxLength"] == 120


def test_be13_ano_da_turma_validado_e_nome_com_rotulos(api):
    base, tokens, _ = api
    turma = {"year": "dois mil", "identifier": "X", "shift": "MANHA", "education_level": "FUNDAMENTAL_II"}
    status, body = _call(base, "POST", "/api/classrooms", tokens["dev"], turma)
    assert status == 400 and "9º Ano" in body["errors"]["year"]
    status, body = _call(base, "POST", "/api/classrooms", tokens["dev"], {**turma, "year": "7º Ano"})
    assert status == 201 and body["full_name"] == "7º Ano X - Manhã - Fundamental II"


def test_be19_faixa_de_idade_de_estudante_e_funcionario(api):
    base, tokens, _ = api
    status, body = _call(base, "POST", "/api/secretaria/students", tokens["sec"], {**STUDENT_FORM, "birth_date": "1900-01-01"})
    assert status == 400 and "entre 3 e 25 anos" in body["errors"]["birth_date"]
    status, body = _call(base, "POST", "/api/rh/employees", tokens["hr"], {**EMPLOYEE_FORM, "birth_date": "2015-01-01"})
    assert status == 400 and "16 anos ou mais" in body["errors"]["birth_date"]


def test_be32_subopcao_precisa_combinar_com_a_categoria(api):
    base, tokens, _ = api
    ficha = {**STUDENT_FORM, "cpf": "714.602.380-01", "email": "subopcao@aluno.escola.edu.br",
             "disabilities": [{"category": "FISICA", "suboption": "BAIXA_VISAO", "details": "Paralisia leve"}]}
    status, body = _call(base, "POST", "/api/secretaria/students", tokens["sec"], ficha)
    assert status == 400 and "não tem subopção" in json.dumps(body["errors"], ensure_ascii=False)


# ─── Rótulos e responsáveis ────────────────────────────────────────────────────

def test_be21_be22_rotulos_de_turma_e_responsavel_legal_sem_duplicata(api):
    base, tokens, _ = api
    status, classes = _call(base, "GET", "/api/teacher/classes", tokens["teacher"])
    assert status == 200 and {c["name"] for c in classes} >= {"9º Ano A - Manhã", "6º Ano B - Manhã"}
    status, joao = _call(base, "GET", "/api/secretaria/students/1", tokens["sec"])
    assert status == 200
    assert joao["registration"] == "ALU-2026-000001"
    assert joao["current_enrollment"]["label"] == "9º Ano A - Manhã"
    assert [(g["role"], g["is_legal_guardian"]) for g in joao["guardians"]] == [("MAE", True)]

    # Formulário antigo (mãe + responsável legal com o mesmo CPF) é unificado num único registro
    ficha = {**STUDENT_FORM, "cpf": "862.684.720-39",
             "email": "legal@aluno.escola.edu.br",
             "guardians": [
                 {"role": "MAE", "name": "Joana Legal", "cpf": "321.654.987-91", "phone": "(88) 98888-3333",
                  "email": "joana.legal@email.com"},
                 {"role": "RESPONSAVEL_LEGAL", "name": "Joana Legal", "cpf": "321.654.987-91",
                  "phone": "(88) 98888-3333", "email": "joana.legal@email.com"},
             ]}
    status, created = _call(base, "POST", "/api/secretaria/students", tokens["sec"], ficha)
    assert status == 201, created
    assert [(g["role"], g["is_legal_guardian"]) for g in created["guardians"]] == [("MAE", True)]
    assert created["registration"].startswith("ALU-2026-") and created["registration"] != "ALU-2026-000003"


# ─── AEE ───────────────────────────────────────────────────────────────────────

def test_be28_vagas_e_escalas_coerentes(api):
    base, tokens, _ = api
    emp = _helena_id(base, tokens)
    vaga = {"employee_id": emp, "service_type": "REUNIAO", "start_time": "09:00", "end_time": "10:00"}
    status, body = _call(base, "POST", "/api/aee/slots", tokens["aee"], {**vaga, "slot_date": "2020-01-01"})
    assert status == 400 and "já passou" in body["errors"]["slot_date"]
    status, body = _call(base, "POST", "/api/aee/slots", tokens["aee"], {**vaga, "slot_date": _future_day(6)})
    assert status == 400 and "domingos" in body["errors"]["slot_date"]
    status, _ = _call(base, "POST", "/api/aee/slots", tokens["aee"], {**vaga, "slot_date": _future_day(1)})
    assert status == 201

    escala = {"employee_id": emp, "role_in_aee": "Professora AEE", "weekday": "SEXTA", "shift": "MANHA",
              "start_time": "19:00", "end_time": "20:00"}
    status, body = _call(base, "POST", "/api/aee/professionals/schedules", tokens["aee"], escala)
    assert status == 400 and "fora do turno Manhã" in body["mensagem"]


def test_be29_be30_be35_inclusao_ativa_exigida_e_reinclusao_recusada(api):
    base, tokens, _ = api
    emp = _helena_id(base, tokens)
    status, body = _call(base, "POST", "/api/aee/students", tokens["aee"], {"student_id": 1})
    assert status == 409 and "já está em atendimento no AEE" in body["mensagem"]

    sessao = {"professional_id": emp, "summary": "Atendimento de rotina"}
    status, body = _call(base, "POST", "/api/aee/sessions", tokens["aee"],
                         {**sessao, "student_id": 2, "session_date": "2026-12-15"})
    assert status == 400 and "não está incluído no AEE" in body["mensagem"]
    status, body = _call(base, "POST", "/api/aee/sessions", tokens["aee"],
                         {**sessao, "student_id": 1, "session_date": (date.today() + timedelta(days=30)).isoformat()})
    assert status == 400 and "futuro" in body["errors"]["session_date"]
    status, _ = _call(base, "POST", "/api/aee/sessions", tokens["aee"],
                      {**sessao, "student_id": 1, "session_date": date.today().isoformat()})
    assert status == 201

    pei = {"student_id": 2, "academic_year": 2027, "responsible_aee_employee_id": emp,
           "regular_teacher_name": "Carlos", "case_study_anamnesis": "Estudo", "student_strengths": "Memória",
           "barriers_identified": "Leitura", "aee_plan_strategies": "Texto ampliado", "short_term_goals": "Ler"}
    status, body = _call(base, "POST", "/api/aee/pei", tokens["aee"], pei)
    assert status == 400 and "criar o PEI" in body["mensagem"]
    relatorio = {"student_id": 2, "academic_year": 2027, "responsible_aee_employee_id": emp,
                 "regular_teacher_name": "Carlos", "attendance_period": "Fev–Dez",
                 "initial_cognitive_synthesis": "Síntese", "pei_objectives_summary": "Objetivos",
                 "aee_actions_and_resources": "Ações", "academic_progress": "Progresso"}
    status, body = _call(base, "POST", "/api/aee/pei-annual-reports", tokens["aee"], relatorio)
    assert status == 400 and "relatório anual" in body["mensagem"]


def test_be26_be27_pei_exportado_sem_codigos_internos_nem_texto_presumido(api):
    base, tokens, _ = api
    status, peis = _call(base, "GET", "/api/aee/pei?student_id=1", tokens["aee"])
    assert status == 200 and peis
    status, markdown = _call(base, "GET", f"/api/aee/pei/{peis[0]['pei_id']}/export?format=md", tokens["aee"], raw=True)
    assert status == 200
    for codigo in ("MANHA", "BAIXA_VISAO", "PUBLICADO", "VISUAL ("):
        assert codigo not in markdown
    for inventado in ("2x por semana", "Em acompanhamento", "A alinhar em reunião bimestral"):
        assert inventado not in markdown
    assert "9º Ano A - Manhã" in markdown
    assert "Deficiência visual — baixa visão" in markdown
    assert "2026 · Publicado" in markdown
    assert "EMEF Padre Cícero" in markdown
    assert "Frequência Semanal no AEE:** 2 vezes por semana" in markdown


# ─── Carga inicial ─────────────────────────────────────────────────────────────

def test_carga_inicial_frequencia_so_em_dias_letivos_da_grade(api):
    _, _, db_file = api
    with sqlite3.connect(db_file) as conn:
        dias = conn.execute(
            "SELECT DISTINCT strftime('%w', attendance_date) FROM attendance "
            "WHERE attendance_date BETWEEN '2026-03-01' AND '2026-03-31'"
        ).fetchall()
    assert {d[0] for d in dias} <= {"1", "2", "3", "4", "5"}


def test_migracao_de_banco_antigo_e_idempotente(tmp_path):
    db_file = str(tmp_path / "antigo.db")
    with contextlib.redirect_stdout(io.StringIO()):
        seed_database(db_file)
    # Simula um banco de demonstração antigo: matrículas 2024001…, responsável legal duplicado,
    # frequência em fim de semana e texto do PEI sem acento
    with sqlite3.connect(db_file) as conn:
        for i in (1, 2, 3):
            conn.execute("UPDATE students SET registration = ? WHERE student_id = ?", (f"202400{i}", i))
        conn.execute("UPDATE student_guardians SET is_legal_guardian = 0")
        conn.execute(
            "INSERT INTO student_guardians (student_id, guardian_role, name, cpf, phone, email, parent_id) "
            "SELECT student_id, 'RESPONSAVEL_LEGAL', name, cpf, phone, email, parent_id FROM student_guardians "
            "WHERE guardian_role = 'MAE'"
        )
        conn.execute(
            "INSERT INTO attendance (student_id, subject, attendance_date, is_present) "
            "VALUES (1, 'Matemática', '2026-03-07', 1)"
        )
        conn.execute(
            "UPDATE aee_pei_plans SET short_term_goals = 'Consolidar autonomia na leitura de problemas "
            "matematicos ampliados e ampliar interacao em dupla.'"
        )
    for _ in range(2):
        with contextlib.redirect_stdout(io.StringIO()):
            ensure_database_initialized(db_file)
    with sqlite3.connect(db_file) as conn:
        regs = [r[0] for r in conn.execute("SELECT registration FROM students WHERE student_id <= 3 ORDER BY student_id")]
        guardians = conn.execute(
            "SELECT guardian_role, is_legal_guardian FROM student_guardians WHERE student_id = 1"
        ).fetchall()
        fim_de_semana = conn.execute(
            "SELECT COUNT(*) FROM attendance WHERE attendance_date = '2026-03-07'"
        ).fetchone()[0]
        meta = conn.execute("SELECT short_term_goals FROM aee_pei_plans").fetchone()[0]
    assert regs == ["ALU-2026-000001", "ALU-2026-000002", "ALU-2026-000003"]
    assert guardians == [("MAE", 1)]
    assert fim_de_semana == 0
    assert "matemáticos" in meta and "interação" in meta
