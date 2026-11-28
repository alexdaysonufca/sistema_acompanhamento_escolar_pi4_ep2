"""
Testes unitários do módulo centralizado de validação (validators.py)
e da inicialização idempotente do SQLite (ensure_database_initialized).
"""
from src.domain.models import Student
from src.infrastructure.database import StudentRepository, get_database
from src.presentation.seed_data import ensure_database_initialized
from src.presentation.validators import (
    FieldRule,
    check_academic_year,
    check_cpf,
    check_email,
    check_iso_date,
    not_found_response,
    validate_payload,
)


def test_validate_payload_sucesso_e_strip():
    rules = {
        "name": FieldRule("str", required=True, min_length=3),
        "age": FieldRule("int", required=True, min_value=5, max_value=120),
        "role": FieldRule("str", required=True, choices=["PARENT", "TEACHER"], case_insensitive_choices=True),
    }
    cleaned, err = validate_payload(
        {"name": "  Maria Silva  ", "age": 35, "role": "parent"},
        rules,
    )
    assert err is None
    assert cleaned == {"name": "Maria Silva", "age": 35, "role": "PARENT"}


def test_validate_payload_rejeita_nulos_vazios_tipos_e_campos_extras():
    rules = {
        "title": FieldRule("str", required=True, min_length=3),
        "weight": FieldRule("number", required=True, min_value=0.1, max_value=10.0),
    }
    cleaned, err = validate_payload(
        {
            "title": "   ",
            "weight": True,  # bool não deve passar como número
            "extra_field": "nao permitido",
        },
        rules,
    )
    assert cleaned is None
    assert err["code"] == 400
    assert "title" in err["errors"]
    assert "weight" in err["errors"]
    assert "extra_field" in err["errors"]


def test_validate_payload_rejeita_campo_obrigatorio_ausente_e_null():
    rules = {
        "name": FieldRule("str", required=True),
        "email": FieldRule("str", required=True, custom_validator=check_email),
    }
    cleaned, err = validate_payload({"email": None}, rules)
    assert cleaned is None
    assert "name" in err["errors"]
    assert "email" in err["errors"]


def test_validadores_customizados_e_404():
    assert check_email("valido@ufca.edu.br") is None
    assert check_email("invalido") is not None
    assert check_cpf("123.456.789-09") is None
    assert check_cpf("11111111111") is not None
    assert check_academic_year(2026) is None
    assert check_academic_year(1990) is not None
    assert check_iso_date("2026-03-25") is None
    assert check_iso_date("25/03/2026") is not None

    resp_404 = not_found_response("Estudante não encontrado.")
    assert resp_404["code"] == 404
    assert resp_404["error"] == "Estudante não encontrado."
    assert resp_404["mensagem"] == "Estudante não encontrado."


def test_ensure_database_initialized_preserva_dados_existentes(tmp_path):
    db_file = str(tmp_path / "persistent.db")

    # Primeira inicialização: cria tabelas e popula dados iniciais
    assert ensure_database_initialized(db_file) is True
    db = get_database(db_file)
    repo = StudentRepository(db)
    novo = repo.save(Student(name="Aluno Persistente", registration="2026999", email="persist@escola.edu.br"))
    assert novo.id is not None

    # Segunda inicialização (simulando reinício do servidor): não deve apagar o novo aluno
    assert ensure_database_initialized(db_file) is True
    encontrado = repo.find_by_id(novo.id)
    assert encontrado is not None
    assert encontrado.name == "Aluno Persistente"
