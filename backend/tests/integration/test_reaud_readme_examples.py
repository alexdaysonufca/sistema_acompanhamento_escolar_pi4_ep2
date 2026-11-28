"""
DOC-02 (reauditoria UX/QA): os exemplos da Seção 2 do README.md devem funcionar
exatamente como documentados.

O teste lê os blocos ```bash do README, executa cada comando `curl` na ordem em que aparece,
contra um servidor HTTP real com banco SQLite temporário, e compara o status recebido com o
comentário `# Esperado: NNN` que precede o comando. As variáveis `$TOKEN` (passo 2.0),
`$STUDENT_ID` (2.2), `$EMPLOYEE_ID` (2.8) e `$PEI_ID` (2.9) são preenchidas com os valores
devolvidos pela própria API, como orienta o README.
"""

import json
import re
import shlex
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pytest

from src.presentation.seed_data import seed_database
from src.presentation.server import create_server

README_PATH = Path(__file__).resolve().parents[3] / "README.md"
DOC_BASE_URL = "http://127.0.0.1:8000"
# Cadastros cujo "id" devolvido alimenta as variáveis usadas nos passos seguintes do README.
CAPTURED_IDS = {
    "/api/students": "STUDENT_ID",
    "/api/rh/employees": "EMPLOYEE_ID",
    "/api/aee/pei": "PEI_ID",
}


def _extract_commands(readme_text: str) -> List[Tuple[Optional[int], str]]:
    """Devolve (status_esperado, comando_curl) na ordem do README."""
    section = readme_text.split("## 2. Exemplos de Requisição e Resposta da API", 1)[1]
    section = section.split("## 3. Como Executar Localmente e Testar a API", 1)[0]
    commands: List[Tuple[Optional[int], str]] = []
    for block in re.findall(r"```bash\n(.*?)```", section, flags=re.S):
        expected: Optional[int] = None
        buffer: List[str] = []
        for line in block.splitlines():
            stripped = line.strip()
            if not buffer:
                match = re.match(r"#\s*Esperado:\s*(\d{3})", stripped)
                if match:
                    expected = int(match.group(1))
                    continue
                if "curl " not in stripped:
                    continue
            buffer.append(stripped)
            text = " ".join(buffer)
            # O comando continua enquanto a linha termina com "\" ou há aspas simples abertas.
            if text.endswith("\\") or text.count("'") % 2 == 1:
                continue
            command = re.sub(r"\s*\\\s+", " ", text).rstrip("\\ ")
            commands.append((expected, command))
            expected = None
            buffer = []
    return commands


def _parse_curl(command: str, variables: Dict[str, str]) -> Dict[str, object]:
    capture_token = command.startswith("TOKEN=$(")
    if capture_token:
        command = command[len("TOKEN=$("):].split("| python", 1)[0]
    for name, value in variables.items():
        command = command.replace(f"${name}", value)
    args = shlex.split(command)
    assert args[0] == "curl", f"Comando inesperado no README: {command[:80]}"
    method, url, body = "GET", None, None
    headers: Dict[str, str] = {}
    i = 1
    while i < len(args):
        arg = args[i]
        if arg == "-X":
            method = args[i + 1]
            i += 2
        elif arg == "-H":
            key, value = args[i + 1].split(":", 1)
            headers[key.strip()] = value.strip()
            i += 2
        elif arg in ("-d", "--data"):
            body = args[i + 1]
            i += 2
        elif arg == "-o":
            i += 2
        elif arg.startswith("http"):
            url = arg
            i += 1
        else:
            i += 1
    assert url, f"URL não encontrada no comando: {command[:80]}"
    return {"method": method, "url": url, "body": body, "headers": headers, "capture_token": capture_token}


def _execute(spec: Dict[str, object], base_url: str) -> Tuple[int, object]:
    url = str(spec["url"]).replace(DOC_BASE_URL, base_url)
    data = str(spec["body"]).encode("utf-8") if spec["body"] is not None else None
    request = urllib.request.Request(url, data=data, method=str(spec["method"]), headers=dict(spec["headers"]))
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            status, content, ctype = response.status, response.read(), response.headers.get("Content-Type", "")
    except urllib.error.HTTPError as err:
        status, content, ctype = err.code, err.read(), err.headers.get("Content-Type", "")
    parsed: object = content
    if "json" in ctype and content:
        parsed = json.loads(content.decode("utf-8"))
    return status, parsed


@pytest.fixture
def readme_api(tmp_path):
    db_file = str(tmp_path / "readme_examples.db")
    seed_database(db_file)
    server = create_server(host="127.0.0.1", port=0, db_path=db_file)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def test_doc02_readme_tem_exemplos_com_status_esperado():
    commands = _extract_commands(README_PATH.read_text(encoding="utf-8"))
    assert len(commands) >= 10, "A Seção 2 do README deveria ter ao menos 10 comandos curl."
    sem_status = [cmd[:70] for expected, cmd in commands if expected is None]
    assert not sem_status, f"Comandos sem '# Esperado: NNN' no README: {sem_status}"


@pytest.mark.auth_enforced
def test_doc02_exemplos_do_readme_funcionam_como_documentado(readme_api):
    variables: Dict[str, str] = {}
    falhas: List[str] = []
    for expected, command in _extract_commands(README_PATH.read_text(encoding="utf-8")):
        spec = _parse_curl(command, variables)
        status, payload = _execute(spec, readme_api)
        if status != expected:
            falhas.append(f"{spec['method']} {spec['url']} -> {status} (esperado {expected}): {str(payload)[:200]}")
            continue
        if spec["capture_token"] and isinstance(payload, dict):
            variables["TOKEN"] = payload["token"]
        if spec["method"] == "POST" and status == 201 and isinstance(payload, dict):
            for endpoint, variable in CAPTURED_IDS.items():
                if str(spec["url"]).endswith(endpoint):
                    variables[variable] = str(payload.get("id") or payload.get("pei_id"))
    assert not falhas, "Exemplos do README divergentes:\n" + "\n".join(falhas)
