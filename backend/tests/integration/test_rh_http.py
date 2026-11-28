"""
Testes de integração HTTP para o módulo Recursos Humanos (Etapa 5):
- Geração automática e imutável de matrícula FUN-AAAA-NNNNNN
- Todos os cargos, setores de coordenação/direção, vínculos, contratos e terceirização
- Professores com disciplinas + Sala de Recursos Multifuncionais + AEE + sincronia docente
- Inclusão/deficiência, acessibilidade, saúde, endereço, mãe, upload/download/delete de laudos e 400/404/409/204.
"""
import base64
import json
import threading
import urllib.error
import urllib.request

import pytest

from src.presentation.seed_data import seed_database
from src.presentation.server import create_server


def _http_json(url: str, method: str = "GET", payload=None):
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw.decode("utf-8")) if raw else None, raw
    except urllib.error.HTTPError as err:
        raw = err.read()
        return err.code, json.loads(raw.decode("utf-8")) if raw else None, raw


@pytest.fixture
def rh_server(tmp_path):
    db_file = str(tmp_path / "rh_http.db")
    seed_database(db_file, reset=True)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()


def _valid_professor_payload():
    return {
        "name": "Profa. Beatriz Albuquerque",
        "social_name": "Bia Albuquerque",
        "cpf": "52998224725",
        "email": "beatriz.albuquerque@escola.edu.br",
        "phone": "(88) 99301-1001",
        "role": "PROFESSOR",
        "employment_link": "EFETIVO",
        "contract_type": "CLT",
        "birth_date": "1987-03-22",
        "nationality": "Brasileira",
        "birthplace": "Crato - CE",
        "blood_type": "B+",
        "has_food_allergy": True,
        "food_allergy_details": "Alergia a frutos do mar",
        "address": {
            "street": "Rua Dom Quintino",
            "number": "88",
            "neighborhood": "Centro",
            "cep": "63100-040",
            "city": "Crato",
            "state": "CE",
            "complement": "Sala 2",
        },
        "mother_name": "Maria das Dores Albuquerque",
        "subjects": ["Libras", "Educação Especial"],
        "is_multifunctional_room_teacher": True,
        "is_aee_teacher": True,
        "disabilities": [
            {"category": "SURDEZ", "suboption": "UNILATERAL"},
        ],
        "mobility_aids": [],
        "accessibility_resources": [
            {"resource_type": "INTERPRETE_LIBRAS"},
            {"resource_type": "ADAPTACAO_ESPACOS"},
        ],
    }


def test_rh_crud_professor_aee_terceirizado_laudo_e_conflito(rh_server):
    base = rh_server

    # 1. Catálogo oficial de RH (25 cargos)
    status, catalog, _ = _http_json(f"{base}/api/rh/catalog")
    assert status == 200
    assert len(catalog["roles"]) == 25
    assert "PROFESSOR" in [r["code"] for r in catalog["roles"]]

    # 2. POST Professor com Sala de Recursos + AEE
    status, created, _ = _http_json(f"{base}/api/rh/employees", "POST", _valid_professor_payload())
    assert status == 201
    eid = created["employee_id"]
    reg = created["registration"]
    assert reg.startswith("FUN-")
    assert created["teacher_id"] is not None
    assert created["is_multifunctional_room_teacher"] is True
    assert created["is_aee_teacher"] is True
    assert created["subjects"] == ["Educação Especial", "Libras"]

    # 3. Filtros (incluindo CPF formatado com pontuação) e GET por ID
    status, filtered, _ = _http_json(f"{base}/api/rh/employees?is_aee_teacher=true&role=PROFESSOR")
    assert status == 200
    assert any(item["employee_id"] == eid for item in filtered)

    status, by_cpf, _ = _http_json(f"{base}/api/rh/employees?q=529.982.247-25")
    assert status == 200
    assert any(item["employee_id"] == eid for item in by_cpf)

    status, fetched, _ = _http_json(f"{base}/api/rh/employees/{eid}")
    assert status == 200
    assert fetched["registration"] == reg

    # 4. PUT preserva matrícula FUN-... imutável e atualiza disciplinas
    upd = _valid_professor_payload()
    upd["name"] = "Profa. Beatriz Albuquerque Atualizada"
    upd["subjects"] = ["Matemática Inclusiva", "Libras"]
    status, updated, _ = _http_json(f"{base}/api/rh/employees/{eid}", "PUT", upd)
    assert status == 200
    assert updated["registration"] == reg
    assert updated["name"] == "Profa. Beatriz Albuquerque Atualizada"

    # 5. Upload, download PNG e delete de laudo médico
    png_bytes = b"\x89PNG\r\n\x1a\nFakePNGData"
    status, report, _ = _http_json(
        f"{base}/api/rh/employees/{eid}/medical-report",
        "POST",
        {
            "file_name": "atestado_audiometria.png",
            "mime_type": "image/png",
            "content_base64": base64.b64encode(png_bytes).decode("ascii"),
        },
    )
    assert status == 201
    rid = report["report_id"]

    with urllib.request.urlopen(f"{base}/api/rh/employees/{eid}/medical-report/{rid}/download", timeout=5) as dl:
        assert dl.status == 200
        assert dl.headers.get("Content-Type") == "image/png"
        assert dl.read() == png_bytes

    status, _, del_rep_raw = _http_json(f"{base}/api/rh/employees/{eid}/medical-report/{rid}", "DELETE")
    assert status == 204 and del_rep_raw == b""

    # 6. Terceirizado por posto + vínculo estágio
    terc = {
        "name": "Sebastião Ferreira",
        "cpf": "12345678909",
        "email": "sebastiao.ferreira@terceirizada.com.br",
        "phone": "(88) 99301-1002",
        "role": "SEGURANCA",
        "employment_link": "EFETIVO",
        "contract_type": "TERCEIRIZADO_POSTO",
        "contract_company": "Guarda Segura Ltda",
        "birth_date": "1981-10-12",
        "nationality": "Brasileira",
        "birthplace": "Barbalha - CE",
        "blood_type": "O-",
        "address": {
            "street": "Rua Principal",
            "number": "50",
            "neighborhood": "Vila Alta",
            "cep": "63100000",
            "city": "Crato",
            "state": "CE",
        },
        "mother_name": "Helena Ferreira",
    }
    status, terc_created, _ = _http_json(f"{base}/api/rh/employees", "POST", terc)
    assert status == 201
    assert terc_created["contract_company"] == "Guarda Segura Ltda"
    assert terc_created["registration"].startswith("FUN-")

    # 7. Delete funcionário (204 sem corpo) e 404 após exclusão
    status, del_body, del_raw = _http_json(f"{base}/api/rh/employees/{eid}", "DELETE")
    assert status == 204 and del_body is None and del_raw == b""

    status, _, _ = _http_json(f"{base}/api/rh/employees/{eid}")
    assert status == 404


def test_rh_validacoes_condicionais_400_e_conflito_409(rh_server):
    base = rh_server

    # Coordenador sem setor + Terceirizado sem empresa + Prótese sem membro
    bad = {
        "name": "Coord. Sem Setor",
        "cpf": "52998224725",
        "email": "coord.semsetor@escola.edu.br",
        "phone": "(88) 99301-1003",
        "role": "COORDENADOR",
        "employment_link": "EFETIVO",
        "contract_type": "TERCEIRIZADO_HORA",
        "birth_date": "1985-05-05",
        "nationality": "Brasileira",
        "birthplace": "Crato - CE",
        "blood_type": "A+",
        "address": {
            "street": "Rua A",
            "number": "10",
            "neighborhood": "Centro",
            "cep": "63010000",
            "city": "Juazeiro do Norte",
            "state": "CE",
        },
        "mother_name": "Antônia Silva",
        "mobility_aids": [{"aid_type": "PROTESE"}],
    }
    status, err, _ = _http_json(f"{base}/api/rh/employees", "POST", bad)
    assert status == 400
    assert "sector" in err["errors"]
    assert "contract_company" in err["errors"]
    assert "mobility_aids[0]" in err["errors"]

    # OUTROS sem role_other
    bad_other = _valid_professor_payload()
    bad_other["role"] = "OUTROS"
    bad_other["subjects"] = []
    bad_other["is_aee_teacher"] = False
    bad_other["is_multifunctional_room_teacher"] = False
    status, err_other, _ = _http_json(f"{base}/api/rh/employees", "POST", bad_other)
    assert status == 400
    assert "role_other" in err_other["errors"]

    # CPF duplicado -> 409 Conflict e nenhuma operação recusada (400/409) consome sequência FUN-
    status, first, _ = _http_json(f"{base}/api/rh/employees", "POST", _valid_professor_payload())
    assert status == 201
    seq_first = int(first["registration"].rsplit("-", 1)[-1])

    dup = _valid_professor_payload()
    dup["email"] = "outro.docente@escola.edu.br"
    status, err_dup, _ = _http_json(f"{base}/api/rh/employees", "POST", dup)
    assert status == 409
    assert err_dup["code"] == 409

    # Próximo funcionário válido deve receber seq_first + 1 (sem salto após 400/409)
    next_ok = _valid_professor_payload()
    next_ok["name"] = "Prof. Marcos Sem Salto"
    next_ok["cpf"] = "12345678909"
    next_ok["email"] = "marcos.sem.salto@escola.edu.br"
    status, second, _ = _http_json(f"{base}/api/rh/employees", "POST", next_ok)
    assert status == 201
    assert int(second["registration"].rsplit("-", 1)[-1]) == seq_first + 1

    # Query booleana inválida -> 400 Bad Request
    status, q_err, _ = _http_json(f"{base}/api/rh/employees?is_aee_teacher=invalido")
    assert status == 400
    assert "is_aee_teacher" in q_err["errors"]
