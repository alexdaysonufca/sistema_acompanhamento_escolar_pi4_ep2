"""
Testes de integração HTTP para o módulo AEE — Parte 2 (Etapa 5):
- Registro de atendimentos + relatório gerencial multi-filtro (aluno, turma, série, ano, mês, bimestre, semestre, deficiência)
- Formulário PEI completo + exportação em arquivo (HTML/DOC/MD) + bloqueio 409 duplicado no mesmo ano
- Relatório Anual do PEI + exportação em arquivo
- Área do Professor Regente no AEE: alunos com deficiência nas turmas, práticas educacionais acessíveis e Relatório Final de Estratégias Acessíveis + exportação.
"""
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
def aee_part2_server(tmp_path):
    db_file = str(tmp_path / "aee_http_p2.db")
    seed_database(db_file, reset=True)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()


def _setup_student_and_aee_teacher(base: str):
    st, emp, _ = _http_json(
        f"{base}/api/rh/employees",
        "POST",
        {
            "name": "Profa. Larissa AEE",
            "cpf": "52998224725",
            "email": "larissa.aee@escola.edu.br",
            "phone": "(88) 99210-2001",
            "role": "PROFESSOR",
            "employment_link": "EFETIVO",
            "contract_type": "CLT",
            "birth_date": "1989-07-02",
            "nationality": "Brasileira",
            "birthplace": "Crato - CE",
            "blood_type": "B+",
            "address": {
                "street": "Rua Sol",
                "number": "30",
                "neighborhood": "Centro",
                "cep": "63100-000",
                "city": "Crato",
                "state": "CE",
            },
            "mother_name": "Rosa AEE",
            "subjects": ["Educação Especial"],
            "is_multifunctional_room_teacher": True,
            "is_aee_teacher": True,
        },
    )
    assert st == 201

    st, alu, _ = _http_json(
        f"{base}/api/secretaria/students",
        "POST",
        {
            "name": "Davi Autismo",
            "cpf": "12345678909",
            "email": "davi.autismo@aluno.escola.edu.br",
            "phone": "(88) 99210-2002",
            "emergency_contact": {
                "name": "Marta Autismo",
                "phone": "(88) 99210-2003",
                "relationship": "MAE",
            },
            "birth_date": "2012-11-05",
            "nationality": "Brasileira",
            "birthplace": "Juazeiro do Norte - CE",
            "blood_type": "O+",
            "address": {
                "street": "Rua Lua",
                "number": "45",
                "neighborhood": "Triângulo",
                "cep": "63041-000",
                "city": "Juazeiro do Norte",
                "state": "CE",
            },
            "disabilities": [{"category": "TEA"}],
            "accessibility_resources": [{"resource_type": "CUIDADOR"}],
            "guardians": [{"role": "MAE", "name": "Marta Autismo", "phone": "(88) 99210-2003", "email": "marta.autismo@email.com"}],
            "classroom_id": 1,
            "academic_year": 2026,
        },
    )
    assert st == 201
    # BE-29 / BE-35: sessões, PEI e relatório anual exigem inclusão no AEE
    st, _ = _http_json(
        f"{base}/api/aee/students",
        "POST",
        {"student_id": alu["student_id"], "responsible_employee_id": emp["employee_id"], "start_date": "2026-03-01"},
    )[:2]
    assert st == 201
    return emp["employee_id"], alu["student_id"]


def test_aee_part2_pei_relatorio_anual_praticas_regente_e_relatorio_atendimentos(aee_part2_server):
    base = aee_part2_server
    emp_id, sid = _setup_student_and_aee_teacher(base)

    # 1. Tipo de suporte + 2 sessões de atendimento
    st, stype, _ = _http_json(
        f"{base}/api/aee/support-types",
        "POST",
        {"name": "Comunicação Alternativa (PECS)", "category": "SALA_RECURSOS"},
    )
    assert st == 201

    st, sess1, _ = _http_json(
        f"{base}/api/aee/sessions",
        "POST",
        {
            "student_id": sid,
            "professional_id": emp_id,
            "support_type_id": stype["support_type_id"],
            "session_date": "2026-08-10",
            "bimester": 3,
            "semester": 2,
            "academic_year": 2026,
            "present": True,
            "summary": "Atendimento com agenda visual estruturada.",
        },
    )
    assert st == 201 and sess1["month"] == 8

    # 2. Relatório multi-filtro por bimestre, semestre, série e condição TEA
    st, rep, _ = _http_json(
        f"{base}/api/aee/reports/attendances?academic_year=2026&month=8&bimester=3&semester=2&disability_category=TEA&series_year=9%C2%BA"
    )
    assert st == 200
    assert rep["summary"]["total_sessions"] == 1
    assert rep["items"][0]["disabilities"][0]["category"] == "TEA"

    # 3. PEI CRUD + conflito 409 + exportação em HTML/DOC/MD
    pei_payload = {
        "student_id": sid,
        "academic_year": 2026,
        "responsible_aee_employee_id": emp_id,
        "regular_teacher_name": "Prof. Carlos Mendes",
        "case_study_anamnesis": "Boa memória visual, necessita antecipação de rotina.",
        "student_strengths": "Matemática lógica e organização por rotinas visuais.",
        "barriers_identified": "Ruídos intensos e instruções longas sem apoio visual.",
        "aee_plan_strategies": "Quadros visuais de rotina e mediação gradual em duplas.",
        "short_term_goals": "Realizar transições de aula com apoio de cartão visual.",
        "curricular_adaptations": [
            {
                "subject": "Matemática",
                "adjusted_objectives": "Resolver problemas por etapas guiadas",
                "methodological_strategies": "Divisão de enunciados em passos visuais",
                "adapted_evaluation": "Sala silenciosa e enunciados curtos",
            }
        ],
    }
    st, pei, _ = _http_json(f"{base}/api/aee/pei", "POST", pei_payload)
    assert st == 201
    st, pei_dup, _ = _http_json(f"{base}/api/aee/pei", "POST", pei_payload)
    assert st == 409 and pei_dup["code"] == 409

    for fmt, expected_token in (("html", "Plano Educacional Individualizado"), ("doc", "Davi Autismo"), ("md", "# Plano Educacional Individualizado")):
        with urllib.request.urlopen(f"{base}/api/aee/pei/{pei['pei_id']}/export?format={fmt}", timeout=5) as ex:
            assert ex.status == 200
            assert "attachment;" in (ex.headers.get("Content-Disposition") or "")
            assert expected_token in ex.read().decode("utf-8")

    # 4. Relatório Anual do PEI + exportação
    st, annual, _ = _http_json(
        f"{base}/api/aee/pei-annual-reports",
        "POST",
        {
            "student_id": sid,
            "academic_year": 2026,
            "pei_id": pei["pei_id"],
            "responsible_aee_employee_id": emp_id,
            "regular_teacher_name": "Prof. Carlos Mendes",
            "attendance_period": "03/2026 a 12/2026",
            "initial_cognitive_synthesis": "Raciocínio visual sólido.",
            "pei_objectives_summary": "Autonomia nas rotinas escolares.",
            "aee_actions_and_resources": "Pranchas visuais estruturadas.",
            "academic_progress": "Avanço expressivo na realização de tarefas em sala regular.",
            "conclusive_opinion": "PERMANENCIA_AEE",
        },
    )
    assert st == 201

    with urllib.request.urlopen(f"{base}/api/aee/pei-annual-reports/{annual['report_id']}/export?format=html", timeout=5) as ex_a:
        assert ex_a.status == 200 and "Relatório Anual" in ex_a.read().decode("utf-8")

    # 5. Fluxo Professor Regente no AEE (consulta alunos com deficiência, prática inclusiva e relatório final)
    st, reg_students, _ = _http_json(f"{base}/api/aee/teacher/students-with-disabilities?teacher_id=1")
    assert st == 200 and any(item["student_id"] == sid for item in reg_students)

    st, prac, _ = _http_json(
        f"{base}/api/aee/inclusive-practices",
        "POST",
        {
            "student_id": sid,
            "teacher_id": 1,
            "teacher_name": "Prof. Carlos Mendes",
            "classroom_id": 1,
            "subject": "Matemática",
            "practice_date": "2026-08-25",
            "practice_title": "Enunciados em blocos visuais",
            "adapted_methodology": "Instruções curtas numeradas com apoio de imagem",
        },
    )
    assert st == 201

    st, final_rep, _ = _http_json(
        f"{base}/api/aee/final-strategy-reports",
        "POST",
        {
            "student_id": sid,
            "teacher_id": 1,
            "teacher_name": "Prof. Carlos Mendes",
            "classroom_id": 1,
            "subject": "Matemática",
            "academic_year": 2026,
            "strategies_summary": "Roteiro visual por passos e ambiente silencioso.",
            "curricular_flexibilizations_applied": "Desdobramento de enunciados.",
            "evaluation_adaptations_applied": "Avaliação segmentada.",
            "results_achieved": "Acompanhamento pleno da turma.",
        },
    )
    assert st == 201

    with urllib.request.urlopen(f"{base}/api/aee/final-strategy-reports/{final_rep['report_id']}/export?format=md", timeout=5) as ex_f:
        assert ex_f.status == 200 and "Estratégias" in ex_f.read().decode("utf-8")

    # 6. Exclusão 204 sem corpo e 404 após remoção
    for url in (
        f"{base}/api/aee/final-strategy-reports/{final_rep['report_id']}",
        f"{base}/api/aee/inclusive-practices/{prac['practice_id']}",
        f"{base}/api/aee/pei-annual-reports/{annual['report_id']}",
        f"{base}/api/aee/pei/{pei['pei_id']}",
        f"{base}/api/aee/sessions/{sess1['session_id']}",
    ):
        st_d, body_d, raw_d = _http_json(url, "DELETE")
        assert st_d == 204 and body_d is None and raw_d == b""

    st_nf, err_nf, _ = _http_json(f"{base}/api/aee/pei/{pei['pei_id']}")
    assert st_nf == 404 and err_nf["code"] == 404
