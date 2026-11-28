"""
Testes unitários da Etapa 8: validadores de CEP/UF/nascimento, regras condicionais
de Secretaria/RH e segurança no armazenamento de laudos médicos.
"""
import base64
import pytest

from src.infrastructure.file_storage import MedicalReportStorage, sanitize_filename
from src.presentation.validators import (
    validate_address_block,
    validate_inclusive_blocks,
    validate_medical_report_payload,
)
from src.utils import (
    validar_cep,
    validar_data_nascimento_iso,
    validar_matricula_aluno,
    validar_matricula_funcionario,
    validar_uf,
)


def test_utils_cep_uf_data_e_matriculas_diferenciadas():
    assert validar_cep("63010-010") is True
    assert validar_cep("63010010") is True
    assert validar_cep("12345") is False

    assert validar_uf("ce") is True
    assert validar_uf("XX") is False

    assert validar_data_nascimento_iso("2010-05-12") is True
    assert validar_data_nascimento_iso("2099-01-01") is False
    assert validar_data_nascimento_iso("1800-01-01") is False

    assert validar_matricula_aluno("ALU-2026-000001") is True
    assert validar_matricula_aluno("FUN-2026-000001") is False
    assert validar_matricula_funcionario("FUN-2026-000001") is True
    assert validar_matricula_funcionario("ALU-2026-000001") is False


def test_validate_address_e_inclusive_blocks_erros_detalhados():
    addr, errs = validate_address_block(
        {
            "street": "A",
            "number": "",
            "neighborhood": "C",
            "cep": "000",
            "city": "J",
            "state": "ZZ",
            "extra": 1,
        }
    )
    assert addr is None
    assert "address.extra" in errs

    dis, mob, acc, inc_errs = validate_inclusive_blocks(
        {
            "disabilities": [
                {"category": "FISICA"},
                {"category": "OUTRAS"},
            ],
            "mobility_aids": [{"aid_type": "PROTESE"}],
            "accessibility_resources": [{"resource_type": "OUTROS"}],
        }
    )
    assert len(dis) == 0
    assert len(mob) == 0
    assert len(acc) == 0
    assert "disabilities[0]" in inc_errs
    assert "disabilities[1]" in inc_errs
    assert "mobility_aids[0]" in inc_errs
    assert "accessibility_resources[0]" in inc_errs


def test_file_storage_sanitizacao_e_validacao_segura(tmp_path):
    assert sanitize_filename("../../etc/passwd") == "passwd"

    storage = MedicalReportStorage(tmp_path / "reports")
    jpg_b64 = base64.b64encode(b"\xff\xd8\xff\xe0FakeJPEG").decode("ascii")
    clean_name, mime, rel_path, size, sha = storage.save_report(
        owner_kind="FUNCIONARIO",
        owner_id=7,
        file_name="../atestado.jpg",
        mime_type="image/jpg",
        content_base64=f"data:image/jpeg;base64,{jpg_b64}",
    )
    assert clean_name == "atestado.jpg"
    assert mime == "image/jpeg"
    assert size > 0 and len(sha) == 64
    assert storage.read_report(rel_path).startswith(b"\xff\xd8\xff")

    # Tentativa de path traversal na leitura falha com FileNotFoundError
    with pytest.raises(FileNotFoundError):
        storage.read_report("../../secret.txt")

    # Payload de upload inválido falha no validador
    cleaned, err = validate_medical_report_payload(
        {"file_name": "doc.exe", "mime_type": "application/x-msdownload", "content_base64": "YWJj"}
    )
    assert cleaned is None
    assert "mime_type" in err["errors"]
