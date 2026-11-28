"""
DOC-03 / DOC-09 (reauditoria final): o roteiro manual do TESTES.md deve ser reproduzível.

O teste lê a Seção 2 do TESTES.md ("Roteiro manual pela Swagger UI") e executa cada passo
(``#### Passo N — …``), na ordem, contra um servidor HTTP real com banco SQLite novo — a mesma
situação de quem segue o roteiro logo após instalar o projeto. Para cada passo confere que:

- o status devolvido é o registrado em **Esperado**;
- o status registrado em **Observado** é o mesmo do **Esperado** (o documento não diverge de si);
- os passos são numerados de 1 a N, sem saltos.

O token de cada perfil vem dos passos de login do próprio roteiro (``POST /api/auth/login``).
"""

import json
import re
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from src.presentation.seed_data import seed_database
from src.presentation.server import create_server

pytestmark = pytest.mark.auth_enforced  # o roteiro é o de uma instalação real (token obrigatório)

TESTES_PATH = Path(__file__).resolve().parents[3] / "TESTES.md"
PASSO = re.compile(r"^#### Passo (\d+) — (.+)$", re.M)
REQUISICAO = re.compile(r"\*\*Requisição:\*\* `(GET|POST|PUT|DELETE) ([^`]+)`")
TOKEN = re.compile(r"\*\*Token \(Authorize\):\*\* (?:`(\w+)`|nenhum)")
ESPERADO = re.compile(r"\*\*Esperado:\*\* `(\d{3})")
OBSERVADO = re.compile(r"\*\*Observado[^:*]*:\*\* `(\d{3})")
CORPO = re.compile(r"\*\*Corpo enviado:\*\*\s*```(json|text)\n(.*?)```", re.S)


def _passos():
    texto = TESTES_PATH.read_text(encoding="utf-8").replace("\r\n", "\n")
    secao = texto.split("## 2. Roteiro manual pela Swagger UI", 1)[1].split("\n## 3.", 1)[0]
    marcas = list(PASSO.finditer(secao))
    passos = []
    for i, m in enumerate(marcas):
        bloco = secao[m.end(): marcas[i + 1].start() if i + 1 < len(marcas) else len(secao)]
        req = REQUISICAO.search(bloco)
        corpo = CORPO.search(bloco)
        assert req and ESPERADO.search(bloco) and OBSERVADO.search(bloco) and TOKEN.search(bloco), \
            f"Passo {m.group(1)} sem Requisição/Token/Esperado/Observado no formato do roteiro"
        bruto = None
        if corpo:
            conteudo = "\n".join(linha[2:] if linha.startswith("  ") else linha for linha in corpo.group(2).splitlines())
            bruto = conteudo.strip().encode("utf-8")
        passos.append({
            "numero": int(m.group(1)), "titulo": m.group(2), "metodo": req.group(1), "caminho": req.group(2),
            "perfil": TOKEN.search(bloco).group(1), "corpo": bruto,
            "esperado": int(ESPERADO.search(bloco).group(1)), "observado": int(OBSERVADO.search(bloco).group(1)),
        })
    return passos


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    db = str(tmp_path_factory.mktemp("testes_md") / "nova.db")
    seed_database(db)
    server = create_server(host="127.0.0.1", port=0, db_path=db)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def test_roteiro_numerado_sem_saltos_e_coerente():
    passos = _passos()
    assert len(passos) >= 40
    assert [p["numero"] for p in passos] == list(range(1, len(passos) + 1))
    divergentes = [p["numero"] for p in passos if p["esperado"] != p["observado"]]
    assert divergentes == [], f"Passos com Observado diferente do Esperado: {divergentes}"


def test_cada_passo_do_testes_md_devolve_o_status_registrado(base):
    tokens, falhas = {}, []
    for p in _passos():
        headers = {"Accept": "application/json"}
        if p["corpo"] is not None:
            headers["Content-Type"] = "application/json"
        if p["perfil"]:
            assert p["perfil"] in tokens, f"Passo {p['numero']}: o roteiro usa o token {p['perfil']} antes do login"
            headers["Authorization"] = f"Bearer {tokens[p['perfil']]}"
        req = urllib.request.Request(base + p["caminho"], data=p["corpo"], method=p["metodo"], headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                status, corpo = r.status, r.read()
        except urllib.error.HTTPError as e:
            status, corpo = e.code, e.read()
        if p["caminho"] == "/api/auth/login" and status == 200:
            dados = json.loads(corpo)
            tokens[dados["user"]["role"]] = dados["token"]
        if status != p["esperado"]:
            falhas.append(f"Passo {p['numero']} ({p['titulo']}) {p['metodo']} {p['caminho']}: "
                          f"esperado {p['esperado']}, recebido {status} — {corpo[:200]!r}")
    assert falhas == [], "\n".join(falhas)
