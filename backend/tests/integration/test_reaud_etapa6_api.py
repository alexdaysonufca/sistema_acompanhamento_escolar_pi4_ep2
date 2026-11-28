"""
Reauditoria UX/QA — Etapa 6 do plano de correções: partes de backend.

FE-15 (chamada do mês numa requisição, inclusive fora da grade), FE-09 (situação parcial do boletim
antes do 4º bimestre) e FE-21 (tipo sanguíneo "Não sabe informar", com migração do CHECK).
"""

import contextlib
import io
import sqlite3

import pytest

from src.presentation.controllers import AppContext, ParentController, SecretaryController, TeacherController
from src.presentation.seed_data import ensure_database_initialized, seed_database


@pytest.fixture()
def ctx(tmp_path):
    db_file = str(tmp_path / "etapa6.db")
    with contextlib.redirect_stdout(io.StringIO()):
        seed_database(db_file)
    return AppContext(db_file), db_file


def test_fe15_chamada_do_mes_inclui_dia_fora_da_grade(ctx):
    context, _ = ctx
    teacher = TeacherController(context)
    teacher.bulk_save_attendance({"date": "2026-03-03", "subject": "Matemática", "classroom_id": 1,
                                  "records": [{"student_id": 1, "is_present": True}]})  # terça: fora da grade do 9º A
    resp = teacher.get_monthly_attendance(1, "Matemática", 3, 2026)
    datas = {r["date"] for r in resp["records"] if r["student_id"] == 1}
    assert "2026-03-03" in datas and "2026-03-02" in datas
    justificada = next(r for r in resp["records"] if r["date"] == "2026-03-11" and r["student_id"] == 1)
    assert justificada["is_justified"] is True
    assert teacher.get_monthly_attendance(1, "Matemática", 13, 2026)["code"] == 400
    assert teacher.get_monthly_attendance(999, "Matemática", 3, 2026)["code"] == 404


def test_fe09_situacao_parcial_ate_o_quarto_bimestre(ctx):
    context, _ = ctx
    boletim = ParentController(context).get_report_card(2, 2026)
    situacoes = {linha["subject"]: linha["status"] for linha in boletim["report"]}
    assert situacoes["Matemática"].startswith("Parcial:")
    assert not {"Aprovado", "Recuperação", "Reprovado"} & set(situacoes.values())


def test_fe21_tipo_sanguineo_nao_sabe_informar_no_catalogo_e_na_ficha(ctx):
    context, _ = ctx
    sec = SecretaryController(context)
    catalogo = sec.get_catalog()
    assert "NAO_INFORMADO" in catalogo["blood_types"]
    assert catalogo["labels"]["blood_types"]["NAO_INFORMADO"] == "Não sabe informar"
    atual = sec.get_student(1)
    payload = {k: atual[k] for k in ("name", "cpf", "email", "phone", "emergency_contact", "birth_date",
                                     "nationality", "birthplace", "address", "guardians")}
    payload["blood_type"] = "NAO_INFORMADO"
    atualizado = sec.update_student(1, payload)
    assert atualizado.get("blood_type") == "NAO_INFORMADO", atualizado


def test_fe21_migracao_do_check_em_banco_antigo(tmp_path):
    db_file = str(tmp_path / "antigo.db")
    with contextlib.redirect_stdout(io.StringIO()):
        seed_database(db_file)
    # Simula o CHECK antigo (sem NAO_INFORMADO) recriando a tabela de funcionários como era
    conn = sqlite3.connect(db_file)
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE name='employees'").fetchone()[0]
    antigo = sql.replace(", 'NAO_INFORMADO'", "")
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute(antigo.replace("CREATE TABLE employees", "CREATE TABLE employees_tmp", 1))
    conn.execute("INSERT INTO employees_tmp SELECT * FROM employees")
    conn.execute("DROP TABLE employees")
    conn.execute("ALTER TABLE employees_tmp RENAME TO employees")
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    conn.close()

    for _ in range(2):  # idempotente
        with contextlib.redirect_stdout(io.StringIO()):
            ensure_database_initialized(db_file)
    conn = sqlite3.connect(db_file)
    assert "NAO_INFORMADO" in conn.execute("SELECT sql FROM sqlite_master WHERE name='employees'").fetchone()[0]
    assert conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == total
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    conn.close()
