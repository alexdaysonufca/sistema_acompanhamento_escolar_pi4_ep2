"""
Testes de integração HTTP para o módulo Secretaria (Etapa 4):
- Geração automática e imutável de matrícula ALU-AAAA-NNNNNN
- Cadastro completo (deficiências múltiplas, locomoção/órtese, aprendizagem, acessibilidade, saúde, endereço, responsáveis)
- Enturmação preservando histórico, upload/download/delete de laudos médicos e erros 400/404/409/204.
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
def secretaria_server(tmp_path):
    db_file = str(tmp_path / "secretaria_http.db")
    seed_database(db_file, reset=True)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()


def _valid_student_payload():
    return {
        "name": "Clara Nogueira Lima",
        "social_name": "Clara Lima",
        "cpf": "52998224725",
        "email": "clara.nogueira@aluno.escola.edu.br",
        "phone": "(88) 99401-1001",
        "emergency_contact": {
            "name": "Luciana Nogueira",
            "phone": "(88) 99401-1002",
            "relationship": "MAE",
        },
        "birth_date": "2012-09-18",
        "nationality": "Brasileira",
        "birthplace": "Juazeiro do Norte - CE",
        "blood_type": "O+",
        "has_food_allergy": True,
        "food_allergy_details": "Intolerância à lactose e amendoim",
        "has_learning_need": True,
        "learning_needs": ["DISLEXIA", "TDAH"],
        "address": {
            "street": "Rua São Pedro",
            "number": "102",
            "neighborhood": "Centro",
            "cep": "63010-010",
            "city": "Juazeiro do Norte",
            "state": "CE",
            "complement": "Apto 202",
        },
        "disabilities": [
            {"category": "FISICA", "details": "Monoparesia em membro inferior direito"},
            {"category": "VISUAL", "suboption": "BAIXA_VISAO"},
            {"category": "TEA"},
        ],
        "mobility_aids": [
            {"aid_type": "CADEIRA_RODAS"},
            {"aid_type": "ORTESE", "limb_location": "Membro inferior direito"},
        ],
        "accessibility_resources": [
            {"resource_type": "TEXTO_AMPLIADO"},
            {"resource_type": "CUIDADOR"},
        ],
        "guardians": [
            {"role": "MAE", "name": "Luciana Nogueira", "phone": "(88) 99401-1002", "email": "luciana.nogueira@email.com", "has_disability": False},
            {"role": "PAI", "name": "André Lima", "phone": "(88) 99401-1003", "email": "andre.lima@email.com", "has_disability": True, "disability_details": "Perda auditiva unilateral"},
            {"role": "RESPONSAVEL_LEGAL", "name": "Luciana Nogueira", "cpf": "12345678909", "phone": "(88) 99401-1002", "email": "luciana.nogueira@email.com", "has_disability": False},
            {"role": "RESPONSAVEL_FINANCEIRO", "name": "André Lima", "cpf": "52998224725", "phone": "(88) 99401-1003", "email": "andre.lima@email.com", "has_disability": True, "disability_details": "Perda auditiva unilateral"},
        ],
        "classroom_id": 1,
        "academic_year": 2026,
    }


def test_secretaria_crud_matricula_laudo_e_enturmacao(secretaria_server):
    base = secretaria_server

    status, catalog, _ = _http_json(f"{base}/api/secretaria/catalog")
    assert status == 200
    assert "TEA" in [c["code"] for c in catalog["disability_categories"]]
    assert len(catalog["classrooms"]) >= 2

    # 1. Create (POST)
    status, created, _ = _http_json(f"{base}/api/secretaria/students", "POST", _valid_student_payload())
    assert status == 201
    sid = created["student_id"]
    reg = created["registration"]
    assert reg.startswith("ALU-")
    assert created["blood_type"] == "O+"
    assert len(created["disabilities"]) == 3
    assert len(created["mobility_aids"]) == 2
    assert len(created["guardians"]) == 4
    assert created["current_enrollment"]["classroom_id"] == 1

    # 2. List with filter (including formatted CPF 529.982.247-25) & GET by ID
    status, filtered, _ = _http_json(f"{base}/api/secretaria/students?disability_category=VISUAL")
    assert status == 200
    assert any(item["student_id"] == sid for item in filtered)

    status, by_cpf, _ = _http_json(f"{base}/api/secretaria/students?q=529.982.247-25")
    assert status == 200
    assert any(item["student_id"] == sid for item in by_cpf)

    status, fetched, _ = _http_json(f"{base}/api/secretaria/students/{sid}")
    assert status == 200
    assert fetched["registration"] == reg

    # 2b. Rota legada PUT /api/students/{id} bloqueia alteração de matrícula vitalícia ALU-...
    status, mut_err, _ = _http_json(
        f"{base}/api/students/{sid}",
        "PUT",
        {
            "name": "Clara Nogueira Lima",
            "registration": "2026999",
            "email": "clara.nogueira@aluno.escola.edu.br",
            "phone": "(88) 99401-1001",
        },
    )
    assert status == 400
    assert "registration" in mut_err["errors"]

    # 3. PUT preserves registration and updates dossier
    upd_payload = _valid_student_payload()
    upd_payload["name"] = "Clara Nogueira Lima Atualizada"
    upd_payload["has_food_allergy"] = False
    upd_payload["food_allergy_details"] = None
    status, updated, _ = _http_json(f"{base}/api/secretaria/students/{sid}", "PUT", upd_payload)
    assert status == 200
    assert updated["name"] == "Clara Nogueira Lima Atualizada"
    assert updated["registration"] == reg
    assert updated["has_food_allergy"] is False

    # 4. Enrollment change preserves vitalícia registration
    status, enrolled, _ = _http_json(
        f"{base}/api/secretaria/students/{sid}/enrollments",
        "POST",
        {"classroom_id": 2, "academic_year": 2026},
    )
    assert status == 201  # BE-20: enturmação nova cria vínculo
    assert enrolled["current_enrollment"]["classroom_id"] == 2
    assert enrolled["registration"] == reg

    # 5. Upload, list, binary download and delete of medical report
    pdf_bytes = b"%PDF-1.4\n%Laudo Medico HTTP Test\n"
    status, report, _ = _http_json(
        f"{base}/api/secretaria/students/{sid}/medical-report",
        "POST",
        {
            "file_name": "laudo_oftalmo.pdf",
            "mime_type": "application/pdf",
            "content_base64": base64.b64encode(pdf_bytes).decode("ascii"),
        },
    )
    assert status == 201
    rid = report["report_id"]

    status, report_list, _ = _http_json(f"{base}/api/secretaria/students/{sid}/medical-report")
    assert status == 200
    assert len(report_list) == 1

    with urllib.request.urlopen(
        f"{base}/api/secretaria/students/{sid}/medical-report/{rid}/download",
        timeout=5,
    ) as dl_resp:
        assert dl_resp.status == 200
        assert dl_resp.headers.get("Content-Type") == "application/pdf"
        assert dl_resp.read() == pdf_bytes

    status, del_rep_body, del_rep_raw = _http_json(
        f"{base}/api/secretaria/students/{sid}/medical-report/{rid}",
        "DELETE",
    )
    assert status == 204
    assert del_rep_body is None and del_rep_raw == b""

    # 6. Delete student (204 empty body + 404 after)
    status, del_body, del_raw = _http_json(f"{base}/api/secretaria/students/{sid}", "DELETE")
    assert status == 204
    assert del_body is None and del_raw == b""

    status, _, _ = _http_json(f"{base}/api/secretaria/students/{sid}")
    assert status == 404


def test_secretaria_validacoes_condicionais_400_e_conflito_409(secretaria_server):
    base = secretaria_server

    with_extra = _valid_student_payload()
    with_extra["extra_field"] = "nao_permitido"
    status, err_extra, _ = _http_json(f"{base}/api/secretaria/students", "POST", with_extra)
    assert status == 400
    assert "extra_field" in err_extra["errors"]

    bad = _valid_student_payload()
    bad["food_allergy_details"] = ""  # has_food_allergy=True sem detalhe
    bad["mobility_aids"] = [{"aid_type": "ORTESE"}]  # órtese sem membro
    bad["address"]["cep"] = "123"
    status, err, _ = _http_json(f"{base}/api/secretaria/students", "POST", bad)
    assert status == 400
    assert "food_allergy_details" in err["errors"]
    assert "mobility_aids[0]" in err["errors"]
    assert "address.cep" in err["errors"]

    # Duplicidade de CPF gera 409 Conflict e nenhuma operação recusada (400/409) consome sequência
    status, first, _ = _http_json(f"{base}/api/secretaria/students", "POST", _valid_student_payload())
    assert status == 201
    seq_first = int(first["registration"].rsplit("-", 1)[-1])

    dup = _valid_student_payload()
    dup["email"] = "outro.email@aluno.escola.edu.br"
    status, dup_err, _ = _http_json(f"{base}/api/secretaria/students", "POST", dup)
    assert status == 409
    assert dup_err["code"] == 409

    # Próximo cadastro válido deve receber exatamente seq_first + 1 (sem salto após 400 e 409)
    next_ok = _valid_student_payload()
    next_ok["name"] = "Mateus Sem Salto"
    next_ok["cpf"] = "12345678909"
    next_ok["email"] = "mateus.sem.salto@aluno.escola.edu.br"
    status, second, _ = _http_json(f"{base}/api/secretaria/students", "POST", next_ok)
    assert status == 201
    assert int(second["registration"].rsplit("-", 1)[-1]) == seq_first + 1

    # Query booleana inválida -> 400 Bad Request
    status, q_err, _ = _http_json(f"{base}/api/secretaria/students?active=invalido")
    assert status == 400
    assert "active" in q_err["errors"]

    # Exclusão pela rota legada DELETE /api/students/{id} também limpa laudo e arquivo físico
    pdf_bytes = b"%PDF-1.4\n%LegacyCleanupTest\n"
    st_up, rep_up, _ = _http_json(
        f"{base}/api/secretaria/students/{second['student_id']}/medical-report",
        "POST",
        {
            "file_name": "laudo_legado.pdf",
            "mime_type": "application/pdf",
            "content_base64": base64.b64encode(pdf_bytes).decode("ascii"),
        },
    )
    assert st_up == 201
    rid_leg = rep_up["report_id"]

    st_del, _, raw_del = _http_json(f"{base}/api/students/{second['student_id']}", "DELETE")
    assert st_del == 204 and raw_del == b""
    st_dl, _, _ = _http_json(
        f"{base}/api/secretaria/students/{second['student_id']}/medical-report/{rid_leg}/download"
    )
    assert st_dl == 404

    # Proteção contra payload > 8 MB (HTTP 413)
    import http.client
    host, port = base.replace("http://", "").split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=5)
    conn.putrequest("POST", "/api/secretaria/students")
    conn.putheader("Content-Type", "application/json")
    conn.putheader("Content-Length", str(9 * 1024 * 1024))
    conn.endheaders()
    resp_413 = conn.getresponse()
    body_413 = json.loads(resp_413.read().decode("utf-8"))
    conn.close()
    assert resp_413.status == 413
    assert body_413["code"] == 413
