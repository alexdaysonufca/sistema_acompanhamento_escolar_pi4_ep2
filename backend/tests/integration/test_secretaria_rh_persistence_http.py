"""
Testes de integração HTTP da Etapa 8:
- Persistência real após reinicialização completa do servidor HTTP (Secretaria + RH + Laudos + Sequência de Matrículas)
- Integração ponta a ponta: Professor cadastrado no RH -> criação de turma -> GET /api/teacher/classes -> bloqueio 409 ao excluir
- Integração Secretaria -> Aluno com matrícula ALU-AAAA-NNNNNN -> visibilidade em /api/students e /api/teacher/classes.
"""
import base64
import json
import threading
import urllib.error
import urllib.request

from src.presentation.seed_data import ensure_database_initialized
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
            return resp.status, json.loads(raw.decode("utf-8")) if raw else None
    except urllib.error.HTTPError as err:
        raw = err.read()
        return err.code, json.loads(raw.decode("utf-8")) if raw else None


def _start_server(db_file: str):
    ensure_database_initialized(db_file)
    srv = create_server(host="127.0.0.1", port=0, db_path=db_file)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def test_persistencia_apos_reinicio_e_sincronia_secretaria_rh_docente(tmp_path):
    db_file = str(tmp_path / "persistencia_sec_rh.db")

    # ── SESSÃO 1 DO SERVIDOR ────────────────────────────────────────────────
    srv1, base1 = _start_server(db_file)
    try:
        # 1. Cadastrar Professor no RH (Disciplinas + Sala de Recursos + AEE)
        emp_payload = {
            "name": "Prof. Henrique Tavares",
            "social_name": "Henrique Tavares",
            "cpf": "52998224725",
            "email": "henrique.tavares@escola.edu.br",
            "phone": "(88) 99501-1001",
            "role": "PROFESSOR",
            "employment_link": "EFETIVO",
            "contract_type": "CLT",
            "birth_date": "1984-06-15",
            "nationality": "Brasileira",
            "birthplace": "Juazeiro do Norte - CE",
            "blood_type": "A+",
            "has_food_allergy": False,
            "address": {
                "street": "Rua Conceição",
                "number": "210",
                "neighborhood": "Centro",
                "cep": "63010-000",
                "city": "Juazeiro do Norte",
                "state": "CE",
            },
            "mother_name": "Socorro Tavares",
            "subjects": ["Biologia", "Química"],
            "is_multifunctional_room_teacher": True,
            "is_aee_teacher": True,
        }
        st, emp, = _http_json(f"{base1}/api/rh/employees", "POST", emp_payload)
        assert st == 201
        emp_id = emp["employee_id"]
        teacher_id = emp["teacher_id"]
        emp_reg = emp["registration"]
        assert emp_reg.startswith("FUN-")
        assert teacher_id is not None

        # Anexar laudo no funcionário
        pdf_emp = b"%PDF-1.4\n%RH-Laudo\n"
        st, emp_rep = _http_json(
            f"{base1}/api/rh/employees/{emp_id}/medical-report",
            "POST",
            {
                "file_name": "laudo_rh.pdf",
                "mime_type": "application/pdf",
                "content_base64": base64.b64encode(pdf_emp).decode("ascii"),
            },
        )
        assert st == 201

        # 2. Criar turma vinculada ao docente sincronizado
        st, turma = _http_json(
            f"{base1}/api/classrooms",
            "POST",
            {
                "year": "1º Ano",
                "identifier": "D",
                "shift": "TARDE",
                "education_level": "MEDIO",
                "teacher_id": teacher_id,
            },
        )
        assert st == 201
        classroom_id = turma["classroom_id"]

        # 3. Cadastrar aluno na Secretaria já enturmado nessa turma
        alu_payload = {
            "name": "Sofia Martins Rocha",
            "cpf": "12345678909",
            "email": "sofia.rocha@aluno.escola.edu.br",
            "phone": "(88) 99501-1002",
            "emergency_contact": {
                "name": "Célia Martins",
                "phone": "(88) 99501-1003",
                "relationship": "MAE",
            },
            "birth_date": "2010-03-10",
            "nationality": "Brasileira",
            "birthplace": "Crato - CE",
            "blood_type": "O-",
            "has_food_allergy": True,
            "food_allergy_details": "Glúten",
            "has_learning_need": True,
            "learning_needs": ["DISCALCULIA"],
            "address": {
                "street": "Av. Leão Sampaio",
                "number": "500",
                "neighborhood": "Lagoa Seca",
                "cep": "63040-000",
                "city": "Juazeiro do Norte",
                "state": "CE",
            },
            "disabilities": [{"category": "INTELECTUAL"}],
            "mobility_aids": [],
            "accessibility_resources": [{"resource_type": "LEDOR"}],
            "guardians": [
                {"role": "MAE", "name": "Célia Martins", "phone": "(88) 99501-1003", "email": "celia.martins@email.com", "has_disability": False},
                {"role": "RESPONSAVEL_LEGAL", "name": "Célia Martins", "cpf": "12345678909", "phone": "(88) 99501-1003", "email": "celia.martins@email.com"},
            ],
            "classroom_id": classroom_id,
            "academic_year": 2026,
        }
        st, alu = _http_json(f"{base1}/api/secretaria/students", "POST", alu_payload)
        assert st == 201
        alu_id = alu["student_id"]
        alu_reg = alu["registration"]
        assert alu_reg.startswith("ALU-")
    finally:
        srv1.shutdown()
        srv1.server_close()

    # ── SESSÃO 2 DO SERVIDOR (MESMO BANCO) ──────────────────────────────────
    srv2, base2 = _start_server(db_file)
    try:
        # Aluno, matrícula ALU-... e enturmação persistiram e aparecem nas APIs gerais e docentes
        st, alu_persisted = _http_json(f"{base2}/api/secretaria/students/{alu_id}")
        assert st == 200
        assert alu_persisted["registration"] == alu_reg
        assert alu_persisted["current_enrollment"]["classroom_id"] == classroom_id

        st, general_students = _http_json(f"{base2}/api/students")
        assert st == 200
        assert any(s["registration"] == alu_reg for s in general_students)

        st, teacher_classes = _http_json(f"{base2}/api/teacher/classes?teacher_id={teacher_id}")
        assert st == 200
        target_cls = next((c for c in teacher_classes if c["classroom_id"] == classroom_id), None)
        assert target_cls is not None
        assert target_cls["subjects"] == ["Biologia", "Química"]
        assert any(s["registration"] == alu_reg for s in target_cls["students"])

        # Funcionário, matrícula FUN-..., AEE, Sala de Recursos e laudo persistiram
        st, emp_persisted = _http_json(f"{base2}/api/rh/employees/{emp_id}")
        assert st == 200
        assert emp_persisted["registration"] == emp_reg
        assert emp_persisted["is_aee_teacher"] is True
        assert emp_persisted["is_multifunctional_room_teacher"] is True
        assert len(emp_persisted["medical_reports"]) == 1

        with urllib.request.urlopen(
            f"{base2}/api/rh/employees/{emp_id}/medical-report/{emp_rep['report_id']}/download",
            timeout=5,
        ) as dl:
            assert dl.status == 200
            assert dl.read() == pdf_emp

        # Exclusão do docente vinculado à turma ativa retorna 409 Conflict
        st, err_del = _http_json(f"{base2}/api/rh/employees/{emp_id}", "DELETE")
        assert st == 409
        assert err_del["code"] == 409

        # Novo aluno após reinício incrementa sequência de ALU-... sem colidir
        second_alu = dict(alu_payload)
        second_alu["name"] = "Mateus Martins Rocha"
        second_alu["cpf"] = "52998224725"
        second_alu["email"] = "mateus.rocha@aluno.escola.edu.br"
        second_alu["classroom_id"] = None
        st, alu2 = _http_json(f"{base2}/api/secretaria/students", "POST", second_alu)
        assert st == 201
        assert alu2["registration"] != alu_reg
        assert alu2["registration"].startswith("ALU-")
    finally:
        srv2.shutdown()
        srv2.server_close()
