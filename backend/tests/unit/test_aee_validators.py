"""
Testes unitários de validação (Etapa 9) para o módulo AEE e contratos HTTP 400/409/413.
Garante que requisições inválidas não alteram o estado persistido no SQLite.
"""
import json
import sqlite3
import threading
import urllib.error
import urllib.request

from src.presentation.seed_data import seed_database
from src.presentation.server import create_server
from src.presentation.validators import check_date_iso, check_time_hhmm


def test_check_date_iso_e_check_time_hhmm():
    assert check_date_iso("2026-04-15") is None
    err_date = check_date_iso("2026-02-30")
    assert err_date is not None and "YYYY-MM-DD" in err_date

    assert check_time_hhmm("08:30") is None
    err_time = check_time_hhmm("25:99")
    assert err_time is not None and "HH:MM" in err_time


def _http_raw(url: str, method: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def test_aee_rejects_extra_fields_invalid_dates_and_preserves_sqlite(tmp_path):
    db_file = str(tmp_path / "aee_val_http.db")
    seed_database(db_file, reset=True)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    base = f"http://127.0.0.1:{server.server_address[1]}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        # 1. Campo extra proibido (additionalProperties: false)
        st, body = _http_raw(
            f"{base}/api/aee/support-types",
            "POST",
            {
                "name": "Suporte Extra",
                "category": "SALA_RECURSOS",
                "campo_desconhecido": 123,
            },
        )
        assert st == 400
        assert "errors" in body

        # 2. End time antes do start time em agendamento
        st2, body2 = _http_raw(
            f"{base}/api/aee/appointments",
            "POST",
            {
                "requester_role": "TEACHER",
                "requester_name": "Prof. Teste",
                "requested_service": "REUNIAO",
                "appointment_date": "2026-05-10",
                "start_time": "11:00",
                "end_time": "10:00",
                "justification": "Teste de intervalo inválido",
            },
        )
        assert st2 == 400
        assert "end_time" in body2.get("errors", {})

        # 3. MIME type inválido em documento AEE
        st3, body3 = _http_raw(
            f"{base}/api/aee/documents",
            "POST",
            {
                "sender_role": "PARENT",
                "sender_name": "Maria",
                "title": "Executivo proibido",
                "file_name": "script.exe",
                "mime_type": "application/x-msdownload",
                "content_base64": "TVqQAAMAAAA=",
            },
        )
        assert st3 == 400

        # Garante que nenhuma das 3 falhas gravou linhas no banco
        conn = sqlite3.connect(db_file)
        assert conn.execute("SELECT COUNT(*) FROM aee_support_types WHERE name = 'Suporte Extra'").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM aee_appointments").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM aee_shared_documents").fetchone()[0] == 0
        conn.close()
    finally:
        server.shutdown()
        server.server_close()
