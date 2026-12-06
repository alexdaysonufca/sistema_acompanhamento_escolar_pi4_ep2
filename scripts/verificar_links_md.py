#!/usr/bin/env python3
"""Verifica links relativos e âncoras nos arquivos Markdown do repositório.

Confere, em cada ``.md`` versionável (``git ls-files`` respeitando o ``.gitignore``):

- links e imagens Markdown ``[texto](destino)`` / ``![alt](destino)``, definições de referência
  ``[id]: destino`` e ``<a href>`` / ``<img src>`` em HTML;
- se o arquivo ou a pasta de destino existe (relativo ao próprio ``.md``);
- se a âncora (``#secao``) existe no documento de destino, usando o mesmo algoritmo de *slug* do
  GitHub (minúsculas, sem pontuação, espaços viram hífens, duplicatas ganham ``-1``, ``-2``…).

Links externos (``http``, ``https``, ``mailto``…) não são acessados. Trechos de código (blocos
cercados e ``código em linha``) são ignorados.

Uso::

    python scripts/verificar_links_md.py              # todos os .md do repositório
    python scripts/verificar_links_md.py docs/pi4-ep2 # só uma pasta (ou arquivos)

Código de saída 0 quando não há link quebrado; 1 caso contrário.
Usa apenas a biblioteca padrão do Python.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote

RAIZ = Path(__file__).resolve().parents[1]
PASTAS_IGNORADAS = {".git", "node_modules", ".venv", "venv", "dist", "__pycache__", ".pytest_cache"}
ESQUEMAS_EXTERNOS = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.IGNORECASE)

CERCA = re.compile(r"^ {0,3}(`{3,}|~{3,})")
CODIGO_EM_LINHA = re.compile(r"(`+)(?:(?!\1).)+?\1")
LINK_INLINE = re.compile(r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*(<[^>]*>|[^\s()]*(?:\([^\s()]*\)[^\s()]*)*)(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)")
DEFINICAO_REF = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(<[^>]*>|\S+)")
HTML_ATRIBUTO = re.compile(r"<(?:a|img|source)\b[^>]*?\b(?:href|src)\s*=\s*(\"[^\"]*\"|'[^']*')", re.IGNORECASE)
HTML_ANCORA = re.compile(r"<a\b[^>]*?\b(?:id|name)\s*=\s*(\"[^\"]*\"|'[^']*')", re.IGNORECASE)
TITULO_ATX = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")


def arquivos_markdown(alvos: list[str]) -> list[Path]:
    try:
        saida = subprocess.run(
            ["git", "ls-files", "-z", "-co", "--exclude-standard", "--", "*.md"],
            cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", check=True,
        ).stdout
        todos = [RAIZ / item for item in saida.split("\0") if item.strip()]
    except (OSError, subprocess.CalledProcessError):
        todos = []
        for pasta, subpastas, nomes in os.walk(RAIZ):
            subpastas[:] = [s for s in subpastas if s not in PASTAS_IGNORADAS]
            todos += [Path(pasta) / n for n in nomes if n.lower().endswith(".md")]
    todos = sorted({p.resolve() for p in todos if p.is_file()})
    if not alvos:
        return todos
    escolhidos = [(RAIZ / a).resolve() if not Path(a).is_absolute() else Path(a).resolve() for a in alvos]
    return [p for p in todos if any(p == e or e in p.parents for e in escolhidos)]


def linhas_sem_codigo(texto: str, manter_codigo_em_linha: bool = False):
    """Devolve (número, linha) fora de blocos cercados; por padrão sem o código em linha."""
    cerca = None
    for numero, linha in enumerate(texto.splitlines(), 1):
        m = CERCA.match(linha)
        if m:
            marca = m.group(1)
            if cerca is None:
                cerca = marca[0] * len(marca)
                continue
            if marca[0] == cerca[0] and len(marca) >= len(cerca):
                cerca = None
                continue
        if cerca is not None:
            continue
        yield numero, (linha if manter_codigo_em_linha else CODIGO_EM_LINHA.sub("", linha))


def texto_do_titulo(bruto: str) -> str:
    """Aproxima o texto renderizado de um título (o GitHub gera o slug a partir dele)."""
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", bruto)                # imagens somem
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)                # [texto](url) → texto
    t = re.sub(r"<[^>]+>", "", t)                                 # tags HTML
    t = t.replace("`", "")
    t = re.sub(r"(\*\*|__)(.+?)\1", r"\2", t)                     # negrito
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", t)
    t = re.sub(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)", r"\1", t)    # itálico
    return t


def slug_github(texto: str) -> str:
    texto = unicodedata.normalize("NFC", texto_do_titulo(texto)).strip().lower()
    texto = re.sub(r"[^\w\- ]", "", texto)
    return texto.replace(" ", "-")


@lru_cache(maxsize=None)
def ancoras_de(arquivo: Path) -> frozenset:
    texto = arquivo.read_text(encoding="utf-8", errors="replace")
    vistos: dict[str, int] = {}
    ancoras = set()
    linhas = list(linhas_sem_codigo(texto, manter_codigo_em_linha=True))
    for indice, (_, linha) in enumerate(linhas):
        m = TITULO_ATX.match(linha)
        titulo = m.group(2) if m else None
        # Título Setext (texto sublinhado por === ou ---)
        if titulo is None and indice + 1 < len(linhas) and linha.strip() and not linha.lstrip().startswith(("|", "-", "*", ">")):
            proxima = linhas[indice + 1][1]
            if re.match(r"^ {0,3}(=+|-+)\s*$", proxima) and linhas[indice + 1][0] == linhas[indice][0] + 1:
                titulo = linha.strip()
        if titulo is not None:
            base = slug_github(titulo)
            n = vistos.get(base, 0)
            ancoras.add(base if n == 0 else f"{base}-{n}")
            vistos[base] = n + 1
        for valor in HTML_ANCORA.findall(linha):
            ancoras.add(valor[1:-1])
    return frozenset(ancoras)


def destinos(linha: str):
    for m in LINK_INLINE.finditer(linha):
        yield m.group(1)
    m = DEFINICAO_REF.match(linha)
    if m:
        yield m.group(1)
    for valor in HTML_ATRIBUTO.findall(linha):
        yield valor[1:-1]


def verificar(arquivo: Path) -> list[str]:
    problemas = []
    texto = arquivo.read_text(encoding="utf-8", errors="replace")
    for numero, linha in linhas_sem_codigo(texto):
        for bruto in destinos(linha):
            destino = bruto.strip()
            if destino.startswith("<") and destino.endswith(">"):
                destino = destino[1:-1]
            if not destino or ESQUEMAS_EXTERNOS.match(destino):
                continue
            caminho, _, ancora = destino.partition("#")
            caminho = unquote(caminho.split("?", 1)[0])
            alvo = arquivo if not caminho else (
                (RAIZ / caminho.lstrip("/")) if caminho.startswith("/") else (arquivo.parent / caminho)
            ).resolve()
            local = f"{arquivo.relative_to(RAIZ).as_posix()}:{numero}"
            if not alvo.exists():
                problemas.append(f"{local}: arquivo inexistente → {bruto}")
                continue
            if ancora and alvo.is_file() and alvo.suffix.lower() == ".md":
                if unquote(ancora).lower() not in {a.lower() for a in ancoras_de(alvo)}:
                    problemas.append(f"{local}: âncora inexistente → {bruto}")
    return problemas


def main(argv: list[str]) -> int:
    arquivos = arquivos_markdown(argv)
    problemas = [p for arq in arquivos for p in verificar(arq)]
    for p in problemas:
        print(p)
    print(f"\n{len(arquivos)} arquivo(s) Markdown verificado(s); {len(problemas)} link(s) quebrado(s).")
    return 1 if problemas else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
