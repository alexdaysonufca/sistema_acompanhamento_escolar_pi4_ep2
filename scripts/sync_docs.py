#!/usr/bin/env python3
"""Gera as cópias da documentação a partir de um único original (DOC-07).

Duas cópias são mantidas por este script, e só por ele:

1. ``README.md``, ``TESTES.md`` e ``RELATORIO_FINAL_PI4_EP2.md`` da raiz → ``docs/pi4-ep2/``.
   Os links relativos são reescritos para continuar válidos na nova pasta
   (``docs/pi4-ep2/evidencias/x.png`` vira ``evidencias/x.png``; ``backend/main.py`` vira
   ``../../backend/main.py``). Links para outro documento copiado apontam para a cópia irmã.
2. ``docs/`` inteiro → ``frontend/public/docs/`` (servido pelo leitor de documentos do modo Dev).
   Links que saem de ``docs/`` apontam para o arquivo no GitHub, porque o servidor do frontend só
   publica ``public/``.

Edite sempre o original. Uso::

    python scripts/sync_docs.py              # atualiza as cópias
    python scripts/sync_docs.py --verificar  # só confere (código 1 se alguma cópia estiver velha)

Arquivos ignorados pelo git (``.gitignore`` / ``.git/info/exclude``) não são copiados. Um original
ausente (ex.: o relatório da raiz, mantido localmente) é pulado com aviso, e a cópia existente fica
como está. Usa apenas a biblioteca padrão do Python.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verificar_links_md import (  # noqa: E402
    CERCA, DEFINICAO_REF, ESQUEMAS_EXTERNOS, HTML_ATRIBUTO, LINK_INLINE, CODIGO_EM_LINHA,
)

RAIZ = Path(__file__).resolve().parents[1]
DOCS = RAIZ / "docs"
PUBLIC_DOCS = RAIZ / "frontend" / "public" / "docs"
DESTINO_RAIZ = DOCS / "pi4-ep2"
ORIGINAIS_DA_RAIZ = ["README.md", "TESTES.md", "RELATORIO_FINAL_PI4_EP2.md"]
REPOSITORIO = "https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2"
# Comentário em sintaxe Markdown (definição de referência "//"): não aparece no GitHub nem no leitor
# do modo Dev, que mostraria um comentário HTML como texto (react-markdown sem rehype-raw).
AVISO = '[//]: # "Cópia gerada por scripts/sync_docs.py a partir de {origem}. Edite o original."'
# original mantido só localmente (ignorado pelo git): a cópia não cita o nome do arquivo
AVISO_SEM_ORIGEM = '[//]: # "Cópia gerada por scripts/sync_docs.py. Edite o original."'


def ignorado_no_git(caminho: Path) -> bool:
    return subprocess.run(["git", "check-ignore", "-q", str(caminho)], cwd=RAIZ).returncode == 0


def visiveis_no_git(pasta: Path) -> list[Path]:
    """Arquivos da pasta que o git versionaria (respeita .gitignore e .git/info/exclude)."""
    rel = pasta.relative_to(RAIZ).as_posix()
    try:
        saida = subprocess.run(
            ["git", "ls-files", "-z", "-co", "--exclude-standard", "--", rel],
            cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", check=True,
        ).stdout
        return sorted((RAIZ / item).resolve() for item in saida.split("\0") if item.strip())
    except (OSError, subprocess.CalledProcessError):
        return sorted(p for p in pasta.rglob("*") if p.is_file())


def ignorado_no_git(arquivo: Path) -> bool:
    try:
        r = subprocess.run(["git", "check-ignore", "-q", "--", arquivo.relative_to(RAIZ).as_posix()],
                           cwd=RAIZ, capture_output=True)
        return r.returncode == 0
    except OSError:
        return False


def reescrever_destino(bruto: str, origem: Path, destino: Path, mapear) -> str:
    """Novo destino de um link de ``origem`` para que funcione a partir de ``destino``."""
    alvo_texto = bruto.strip()
    cercado = alvo_texto.startswith("<") and alvo_texto.endswith(">")
    if cercado:
        alvo_texto = alvo_texto[1:-1]
    if not alvo_texto or alvo_texto.startswith("#") or ESQUEMAS_EXTERNOS.match(alvo_texto):
        return bruto
    caminho, sep_ancora, ancora = alvo_texto.partition("#")
    caminho, sep_q, consulta = caminho.partition("?")
    codificado = "%" in caminho
    absoluto = ((RAIZ / unquote(caminho).lstrip("/")) if caminho.startswith("/")
                else (origem.parent / unquote(caminho))).resolve()
    novo = mapear(absoluto, destino)
    if novo is None:
        return bruto
    if not novo.startswith("http") and codificado:
        novo = quote(novo, safe="/.-_~()")
    novo += (sep_q + consulta) + (sep_ancora + ancora)
    return f"<{novo}>" if cercado else novo


def reescrever_markdown(texto: str, origem: Path, destino: Path, mapear) -> str:
    saida, cerca = [], None
    for linha in texto.splitlines(keepends=True):
        m = CERCA.match(linha)
        if m:
            marca = m.group(1)
            if cerca is None:
                cerca = marca[0] * len(marca)
            elif marca[0] == cerca[0] and len(marca) >= len(cerca):
                cerca = None
            saida.append(linha)
            continue
        if cerca is not None:
            saida.append(linha)
            continue
        # protege o código em linha antes de reescrever os links
        protegidos: list[str] = []

        def guardar(mc):
            protegidos.append(mc.group(0))
            return f"\x00{len(protegidos) - 1}\x00"

        trabalho = CODIGO_EM_LINHA.sub(guardar, linha)

        def troca_inline(mi):
            inteiro, alvo = mi.group(0), mi.group(1)
            inicio = mi.start(1) - mi.start(0)
            return inteiro[:inicio] + reescrever_destino(alvo, origem, destino, mapear) + inteiro[inicio + len(alvo):]

        trabalho = LINK_INLINE.sub(troca_inline, trabalho)
        md = DEFINICAO_REF.match(trabalho)
        if md:
            trabalho = trabalho[:md.start(1)] + reescrever_destino(md.group(1), origem, destino, mapear) + trabalho[md.end(1):]

        def troca_html(mh):
            valor = mh.group(1)
            novo = reescrever_destino(valor[1:-1], origem, destino, mapear)
            return mh.group(0)[: mh.start(1) - mh.start(0)] + valor[0] + novo + valor[0]

        trabalho = HTML_ATRIBUTO.sub(troca_html, trabalho)
        for i, original in enumerate(protegidos):
            trabalho = trabalho.replace(f"\x00{i}\x00", original)
        saida.append(trabalho)
    return "".join(saida)


def com_aviso(texto: str, origem: Path) -> str:
    quebra = "\r\n" if "\r\n" in texto else "\n"
    if ignorado_no_git(origem):
        aviso = AVISO_SEM_ORIGEM
    else:
        aviso = AVISO.format(origem=origem.relative_to(RAIZ).as_posix())
    # logo depois do título (MD041: a primeira linha do arquivo deve ser o título)
    if texto.startswith("#"):
        titulo, _, resto = texto.partition(quebra)
        return titulo + quebra + quebra + aviso + quebra + resto
    return aviso + quebra + quebra + texto


def mapa_raiz_para_docs(absoluto: Path, destino: Path) -> str | None:
    copias = {(RAIZ / n).resolve(): (DESTINO_RAIZ / n) for n in ORIGINAIS_DA_RAIZ}
    alvo = copias.get(absoluto, absoluto)
    return Path(os.path.relpath(alvo, destino.parent)).as_posix()


def mapa_docs_para_public(absoluto: Path, destino: Path) -> str | None:
    try:
        dentro = absoluto.relative_to(DOCS)
    except ValueError:
        try:
            rel = absoluto.relative_to(RAIZ).as_posix()
        except ValueError:
            return None
        tipo = "tree" if absoluto.is_dir() else "blob"
        return f"{REPOSITORIO}/{tipo}/main/{quote(rel, safe='/.-_~()')}"
    return Path(os.path.relpath(PUBLIC_DOCS / dentro, destino.parent)).as_posix()


def planejar() -> tuple[dict[Path, bytes], list[str]]:
    """Calcula o conteúdo esperado de cada cópia. Devolve (cópias, avisos)."""
    copias: dict[Path, bytes] = {}
    avisos: list[str] = []
    for nome in ORIGINAIS_DA_RAIZ:
        origem, destino = RAIZ / nome, DESTINO_RAIZ / nome
        if not origem.is_file():
            avisos.append(f"original ausente, cópia mantida: {nome}")
            continue
        texto = origem.read_bytes().decode("utf-8")
        texto = com_aviso(reescrever_markdown(texto, origem, destino, mapa_raiz_para_docs), origem)
        copias[destino] = texto.encode("utf-8")
    # docs/ → frontend/public/docs/ (já com as cópias novas da etapa anterior)
    arquivos = set(visiveis_no_git(DOCS)) | set(copias)
    for origem in sorted(arquivos):
        if origem.is_relative_to(PUBLIC_DOCS) or not origem.is_relative_to(DOCS):
            continue
        destino = PUBLIC_DOCS / origem.relative_to(DOCS)
        conteudo = copias.get(origem) or origem.read_bytes()
        if origem.suffix.lower() == ".md":
            texto = conteudo.decode("utf-8")
            conteudo = reescrever_markdown(texto, origem, destino, mapa_docs_para_public).encode("utf-8")
        copias[destino] = conteudo
    return copias, avisos


def main(argv: list[str]) -> int:
    verificar = "--verificar" in argv
    copias, avisos = planejar()
    for a in avisos:
        print(f"aviso: {a}")
    velhas = [d for d, c in copias.items() if not d.is_file() or d.read_bytes() != c]
    # arquivos que sobram nas cópias públicas (não existem mais em docs/)
    esperados = {d for d in copias if d.is_relative_to(PUBLIC_DOCS)}
    sobrando = [p for p in visiveis_no_git(PUBLIC_DOCS) if p not in esperados and not ignorado_no_git(p)]
    for p in sobrando:
        print(f"sobrando em frontend/public/docs (sem original em docs/): {p.relative_to(PUBLIC_DOCS).as_posix()}")
    if verificar:
        for d in velhas:
            print(f"desatualizada: {d.relative_to(RAIZ).as_posix()}")
        print(f"{len(copias)} cópia(s) conferida(s); {len(velhas)} desatualizada(s).")
        return 1 if velhas or sobrando else 0
    for d in velhas:
        d.parent.mkdir(parents=True, exist_ok=True)
        d.write_bytes(copias[d])
        print(f"atualizada: {d.relative_to(RAIZ).as_posix()}")
    print(f"{len(copias)} cópia(s); {len(velhas)} atualizada(s).")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
