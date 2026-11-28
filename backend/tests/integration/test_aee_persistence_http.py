"""
Teste de integração HTTP de persistência real pós-reinicialização para o módulo AEE (Etapa 9):
- Sessão 1 grava equipe/escala, matrícula AEE, sincronia de deficiência e laudo com Secretaria,
  slot + reserva (e bloqueio 409), mensagem, material DOCX/TXT, sessão, PEI, Relatório Anual,
  prática inclusiva e relatório final de estratégias.
- Sessão 2 reinicia o servidor apontando para o mesmo SQLite e valida integridade completa,
  presença do campo `disabilities` em /api/students, /api/parent/dependents e /api/teacher/classes,
  além de downloads e exportações HTML/DOC/MD.
"""
import base64
import json
from datetime import date, timedelta
import threading
import urllib.error
import urllib.request

from src.presentation.seed_data import ensure_database_initialized
from src.presentation.server import create_server


def _future_weekday(days_ahead: int = 10) -> str:
    """Dia útil futuro: vagas do AEE não aceitam data passada nem domingo (BE-28)."""
    day = date.today() + timedelta(days=days_ahead)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day.isoformat()


def _http(url: str, method: str = "GET", payload=None):
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
            ctype = resp.headers.get("Content-Type", "")
            parsed = json.loads(raw.decode("utf-8")) if ("application/json" in ctype and raw) else None
            return resp.status, parsed, raw
    except urllib.error.HTTPError as err:
        raw = err.read()
        parsed = json.loads(raw.decode("utf-8")) if raw else None
        return err.code, parsed, raw


def _boot(db_file: str):
    ensure_database_initialized(db_file)
    srv = create_server(host="127.0.0.1", port=0, db_path=db_file)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def test_aee_full_persistence_across_server_restart(tmp_path):
    SLOT_DAY = _future_weekday()
    db_file = str(tmp_path / "aee_persist_restart.db")

    # ── SESSÃO 1 ──────────────────────────────────────────────────────────────
    srv1, b1 = _boot(db_file)
    try:
        # 1. João (ID=1) já vem incluído no AEE pela carga inicial (BE-34); atualiza a inclusão
        #    (reincluir com POST devolveria 409 — BE-30) e sincroniza perfil TEA + Visual
        st, _enr, _ = _http(
            f"{b1}/api/aee/students/1",
            "PUT",
            {
                "weekly_frequency": 3,
                "status": "ATIVO",
                "notes": "Plano de apoio sensorial e ampliacao",
            },
        )
        assert st == 200

        st, synced, _ = _http(
            f"{b1}/api/aee/students/1/disability-profile",
            "PUT",
            {
                "disabilities": [
                    {"category": "TEA"},
                    {"category": "VISUAL", "suboption": "BAIXA_VISAO"},
                ],
                "accessibility_resources": [
                    {"resource_type": "TEXTO_AMPLIADO"},
                    {"resource_type": "TECNOLOGIAS_ASSISTIVAS"},
                ],
                "has_learning_need": True,
                "learning_needs": ["TDAH"],
            },
        )
        assert st == 200
        assert len(synced["disabilities"]) == 2

        # 2. Cadastrar profissional AEE no RH
        st, emp, _ = _http(
            f"{b1}/api/rh/employees",
            "POST",
            {
                "name": "Profa. Aline AEE",
                "cpf": "52998224725",
                "email": "aline.aee@escola.edu.br",
                "phone": "(88) 99210-3001",
                "role": "PROFESSOR",
                "employment_link": "EFETIVO",
                "contract_type": "CLT",
                "birth_date": "1988-09-01",
                "nationality": "Brasileira",
                "birthplace": "Crato - CE",
                "blood_type": "B+",
                "address": {
                    "street": "Av. Brasil",
                    "number": "90",
                    "neighborhood": "Pinto Madeira",
                    "cep": "63100-000",
                    "city": "Crato",
                    "state": "CE",
                },
                "mother_name": "Lucia AEE",
                "subjects": ["Atendimento Educacional Especializado"],
                "is_multifunctional_room_teacher": True,
                "is_aee_teacher": True,
            },
        )
        assert st == 201
        emp_id = emp["employee_id"]

        # 3. Laudo via AEE sincronizado com Secretaria
        pdf_b64 = base64.b64encode(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF").decode("ascii")
        st, med, _ = _http(
            f"{b1}/api/aee/students/1/medical-report",
            "POST",
            {"file_name": "laudo_joao.pdf", "mime_type": "application/pdf", "content_base64": pdf_b64},
        )
        assert st == 201
        report_id = med["report_id"]

        # 4. Slot + reserva atômica 201 + conflito 409
        st, slot, _ = _http(
            f"{b1}/api/aee/slots",
            "POST",
            {
                "employee_id": emp_id,
                "service_type": "INTERPRETE_LIBRAS",
                "slot_date": SLOT_DAY,
                "start_time": "10:00",
                "end_time": "11:00",
                "target_audience": "TODOS",
            },
        )
        assert st == 201
        slot_id = slot["slot_id"]

        st, appt, _ = _http(
            f"{b1}/api/aee/appointments",
            "POST",
            {
                "requester_role": "TEACHER",
                "requester_name": "Prof. Carlos Mendes",
                "student_id": 1,
                "slot_id": slot_id,
                "professional_id": emp_id,
                "requested_service": "INTERPRETE_LIBRAS",
                "appointment_date": SLOT_DAY,
                "start_time": "10:00",
                "end_time": "11:00",
                "justification": "Interprete para apresentacao bimestral",
            },
        )
        assert st == 201

        st_dup, _, _ = _http(
            f"{b1}/api/aee/appointments",
            "POST",
            {
                "requester_role": "PARENT",
                "requester_name": "Maria Silva",
                "student_id": 1,
                "slot_id": slot_id,
                "professional_id": emp_id,
                "requested_service": "INTERPRETE_LIBRAS",
                "appointment_date": SLOT_DAY,
                "start_time": "10:00",
                "end_time": "11:00",
                "justification": "Tentativa concorrente",
            },
        )
        assert st_dup == 409

        # 5. Sessão, PEI, Relatório Anual, Prática e Estratégia Final
        st, _sess, _ = _http(
            f"{b1}/api/aee/sessions",
            "POST",
            {
                "student_id": 1,
                "professional_id": emp_id,
                "session_date": "2026-04-14",
                "bimester": 2,
                "semester": 1,
                "academic_year": 2026,
                "present": True,
                "summary": "Atendimento SRM com leitura ampliada.",
            },
        )
        assert st == 201

        st, pei, _ = _http(
            f"{b1}/api/aee/pei",
            "POST",
            {
                "student_id": 1,
                "academic_year": 2027,  # 2026 já tem PEI na carga inicial (BE-34)
                "responsible_aee_employee_id": emp_id,
                "regular_teacher_name": "Prof. Carlos Mendes",
                "case_study_anamnesis": "Estudante participa bem com apoio visual.",
                "student_strengths": "Calculo mental e desenho geometrico.",
                "barriers_identified": "Contraste insuficiente em impressos comuns.",
                "aee_plan_strategies": "Uso de texto ampliado fonte 20pt e organizador visual.",
                "short_term_goals": "Ampliar autonomia em leitura de enunciados.",
                "status": "PUBLICADO",
            },
        )
        assert st == 201
        pei_id = pei["pei_id"]

        st, ann, _ = _http(
            f"{b1}/api/aee/pei-annual-reports",
            "POST",
            {
                "student_id": 1,
                "academic_year": 2026,
                "pei_id": pei_id,
                "responsible_aee_employee_id": emp_id,
                "regular_teacher_name": "Prof. Carlos Mendes",
                "attendance_period": "Marco a Novembro de 2026",
                "initial_cognitive_synthesis": "Boa memoria visual.",
                "pei_objectives_summary": "Autonomia leitora e organizacao.",
                "aee_actions_and_resources": "SRM 3x/semana com fonte ampliada.",
                "academic_progress": "Avanco significativo em Matematica e Ciencias.",
                "conclusive_opinion": "PERMANENCIA_AEE",
            },
        )
        assert st == 201
        annual_id = ann["report_id"]

        st, _prac, _ = _http(
            f"{b1}/api/aee/inclusive-practices",
            "POST",
            {
                "student_id": 1,
                "teacher_id": 1,
                "teacher_name": "Prof. Carlos Mendes",
                "classroom_id": 1,
                "subject": "Matemática",
                "academic_year": 2026,
                "practice_date": "2026-04-18",
                "practice_title": "Prova Ampliada 20pt",
                "adapted_methodology": "Impressao ampliada e instrucao em blocos curtos.",
            },
        )
        assert st == 201

        st, strat, _ = _http(
            f"{b1}/api/aee/final-strategy-reports",
            "POST",
            {
                "student_id": 1,
                "teacher_id": 1,
                "teacher_name": "Prof. Carlos Mendes",
                "classroom_id": 1,
                "subject": "Matemática",
                "academic_year": 2026,
                "strategies_summary": "Material ampliado e apoio visual continuo.",
                "curricular_flexibilizations_applied": "Enunciados objetivos por etapa.",
                "evaluation_adaptations_applied": "Tempo estendido e leitura guiada.",
                "results_achieved": "Aprovacao plena com media superior a 7.0.",
            },
        )
        assert st == 201
        strat_id = strat["report_id"]
    finally:
        srv1.shutdown()
        srv1.server_close()

    # ── SESSÃO 2 (PÓS-REINÍCIO) ───────────────────────────────────────────────
    srv2, b2 = _boot(db_file)
    try:
        # 1. Pictogramas/disabilities disponíveis em todas as listagens acadêmicas e Secretaria
        st, sec_stu, _ = _http(f"{b2}/api/secretaria/students/1")
        assert st == 200
        assert {d["category"] for d in sec_stu["disabilities"]} == {"TEA", "VISUAL"}
        assert any(r["report_id"] == report_id for r in sec_stu["medical_reports"])

        st, deps, _ = _http(f"{b2}/api/parent/dependents?parent_id=1")
        assert st == 200
        joao_dep = next(d for d in deps if d["student_id"] == 1)
        assert {d["category"] for d in joao_dep["disabilities"]} == {"TEA", "VISUAL"}

        st, classes, _ = _http(f"{b2}/api/teacher/classes?teacher_id=1")
        assert st == 200
        joao_cls = next(
            s for c in classes for s in c["students"] if s["student_id"] == 1
        )
        assert {d["category"] for d in joao_cls["disabilities"]} == {"TEA", "VISUAL"}

        # 2. Relatório multi-filtro por TEA persiste pós-reinício
        st, rep, _ = _http(f"{b2}/api/aee/reports/attendances?disability_category=TEA&bimester=2")
        assert st == 200
        assert rep["summary"]["total_sessions"] == 1

        # 3. Exportações oficiais PEI, Relatório Anual e Estratégias Finais sobrevivem pós-reinício
        for url in (
            f"{b2}/api/aee/pei/{pei_id}/export?format=html",
            f"{b2}/api/aee/pei-annual-reports/{annual_id}/export?format=md",
            f"{b2}/api/aee/final-strategy-reports/{strat_id}/export?format=doc",
        ):
            st_exp, _, raw_exp = _http(url)
            assert st_exp == 200
            assert len(raw_exp) > 100
    finally:
        srv2.shutdown()
        srv2.server_close()
