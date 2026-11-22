"""
Gerador de documentos oficiais exportáveis do módulo AEE (Python puro, sem dependências externas).
Suporta geração estruturada para PEI, Relatório Anual do PEI, Relatório Final de Estratégias
Acessíveis e Relatório Consolidado de Atendimentos em formatos HTML (pronto para PDF/impressão),
DOC (compatível com Word/LibreOffice) e Markdown (.md).
"""
from __future__ import annotations

import html
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from src.domain.labels import classroom_label as _classroom_label
from src.domain.labels import disability_label, pei_status_label

# Nome usado quando a escola não foi configurada (instalação de demonstração)
DEFAULT_SCHOOL_NAME = "Escola Municipal TrAcEs"
NOT_INFORMED = "Não informado"


def get_school_name() -> str:
    """BE-26: nome da instituição vem da configuração (`TRACES_SCHOOL_NAME`)."""
    return (os.environ.get("TRACES_SCHOOL_NAME") or "").strip() or DEFAULT_SCHOOL_NAME


def _school_name(stored: Any) -> str:
    text = str(stored or "").strip()
    if not text or text == DEFAULT_SCHOOL_NAME:
        return get_school_name()
    return text


def _student_classroom(student: Dict[str, Any], fallback: str) -> str:
    enr = student.get("current_enrollment") or {}
    if enr.get("year") and enr.get("identifier"):
        return _classroom_label(enr["year"], enr["identifier"], enr.get("shift"))
    return enr.get("label") or fallback


def _weekly_frequency(student: Dict[str, Any], stored: Any = None) -> str:
    """BE-26: frequência semanal registrada na inclusão do aluno no AEE (nunca um valor presumido)."""
    value = (student.get("aee_enrollment") or {}).get("weekly_frequency") or stored
    try:
        number = int(value)
    except (TypeError, ValueError):
        return NOT_INFORMED
    return "1 vez por semana" if number == 1 else f"{number} vezes por semana"


_OPINION_LABELS: Dict[str, str] = {
    "PERMANENCIA_AEE": "Permanência no AEE para consolidação de aquisições e novas metas do PEI",
    "ADAPTACOES_CONTINUAS": "Indicação de adaptações curriculares contínuas em sala regular",
    "ALTA_COM_ACOMPANHAMENTO": "Alta do AEE com acompanhamento pedagógico periódico",
    "REAVALIACAO": "Reavaliação multidisciplinar e replanejamento do estudo de caso",
}


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", (value or "documento").strip().lower()).strip("_")
    return cleaned or "documento"


def _esc(val: Any, fallback: str = "Não informado") -> str:
    text = str(val).strip() if val is not None and str(val).strip() else fallback
    return html.escape(text)


def _sanitize_md(val: Any, fallback: str = "Não informado") -> str:
    """BE-37: Remove blocos/tags HTML perigosos (script/iframe/style) do export Markdown."""
    if val is None or not str(val).strip():
        return fallback
    text = str(val).strip()
    text = re.sub(r"(?is)<\s*(script|style|iframe|object|embed)[^>]*>.*?<\s*/\s*\1\s*>", "", text)
    text = re.sub(r"(?is)<\s*/?\s*(script|style|iframe|object|embed)[^>]*>", "", text)
    text = text.replace("<", "&lt;").replace(">", "&gt;")
    return text or fallback


def _format_disabilities(student: Dict[str, Any]) -> str:
    dis = student.get("disabilities") or []
    if not dis:
        return "Sem condição de deficiência registrada na ficha."
    parts: List[str] = []
    for item in dis:
        text = disability_label(item.get("category"), item.get("suboption"))
        det = str(item.get("details") or "").strip()
        parts.append(f"{text} ({det})" if det else text)
    return "; ".join(parts)


def _render_document_package(
    *,
    title: str,
    subtitle: str,
    file_stem: str,
    format_type: str,
    sections: List[Tuple[str, List[Tuple[str, str]]]],
    extra_html: str = "",
    extra_md: str = "",
    signatures: Optional[List[str]] = None,
) -> Tuple[bytes, str, str]:
    """Renderiza pacote uniforme em HTML imprimível, DOC (HTML-Word) ou Markdown."""
    fmt = (format_type or "html").strip().lower()
    if fmt not in {"html", "doc", "md"}:
        fmt = "html"

    sigs = signatures or [
        "Professor(a) do AEE",
        "Professor(a) da Sala Regular / Regente",
        "Coordenação Pedagógica / Direção",
        "Responsável Legal / Família",
    ]

    if fmt == "md":
        lines = [f"# {_sanitize_md(title)}", "", f"**{_sanitize_md(subtitle)}**", ""]
        for sec_title, rows in sections:
            lines.append(f"## {_sanitize_md(sec_title)}")
            lines.append("")
            for label, value in rows:
                lines.append(f"- **{_sanitize_md(label)}:** {_sanitize_md(value)}")
            lines.append("")
        if extra_md:
            lines.append(_sanitize_md(extra_md, ""))
            lines.append("")
        lines.append("## Assinaturas")
        lines.append("")
        for sig in sigs:
            lines.append(f"- _________________________________________ — **{_sanitize_md(sig)}**")
        return "\n".join(lines).encode("utf-8"), "text/markdown; charset=utf-8", f"{file_stem}.md"

    sec_blocks = []
    for sec_title, rows in sections:
        row_html = "".join(
            f"<tr><th>{_esc(lbl)}</th><td>{_esc(val)}</td></tr>" for lbl, val in rows
        )
        sec_blocks.append(f"<section><h2>{_esc(sec_title)}</h2><table>{row_html}</table></section>")

    sig_html = "".join(
        f"<div class='sig-box'><div class='sig-line'></div><p>{_esc(s)}</p></div>" for s in sigs
    )

    html_attrs = (
        'lang="pt-BR" xmlns:o="urn:schemas-microsoft-com:office:office" '
        'xmlns:w="urn:schemas-microsoft-com:office:word"'
        if fmt == "doc"
        else 'lang="pt-BR"'
    )
    word_meta = (
        '\n  <meta name="ProgId" content="Word.Document">'
        '\n  <meta name="Generator" content="TrAcEs AEE (Documento Word-HTML compatível)">'
        if fmt == "doc"
        else ""
    )

    doc_html = f"""<!DOCTYPE html>
<html {html_attrs}>
<head>
  <meta charset="UTF-8">{word_meta}
  <title>{_esc(title)}</title>
  <style>
    body {{ font-family: 'Segoe UI', Arial, sans-serif; color: #1A2332; margin: 28px; line-height: 1.45; }}
    header {{ border-bottom: 3px solid #1B4F8A; padding-bottom: 12px; margin-bottom: 20px; }}
    header h1 {{ margin: 0 0 4px 0; color: #1B4F8A; font-size: 20px; }}
    header p {{ margin: 0; font-size: 13px; color: #475569; }}
    section {{ margin-bottom: 18px; page-break-inside: avoid; }}
    h2 {{ background: #EBF3FC; color: #1B4F8A; font-size: 14px; padding: 6px 10px; border-left: 4px solid #1B4F8A; margin: 0 0 8px 0; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
    th, td {{ border: 1px solid #CBD5E1; padding: 7px 9px; text-align: left; vertical-align: top; }}
    th {{ width: 28%; background: #F8FAFC; font-weight: 600; }}
    .signatures {{ display: grid; grid-template-columns: 1fr 1fr; gap: 28px; margin-top: 32px; page-break-inside: avoid; }}
    .sig-box {{ text-align: center; font-size: 12px; }}
    .sig-line {{ border-top: 1px solid #1A2332; margin-top: 34px; margin-bottom: 6px; }}
    @media print {{ body {{ margin: 12mm; }} }}
  </style>
</head>
<body>
  <header>
    <h1>{_esc(title)}</h1>
    <p>{_esc(subtitle)}</p>
  </header>
  {''.join(sec_blocks)}
  {extra_html}
  <section>
    <h2>Validação e Assinaturas</h2>
    <div class="signatures">{sig_html}</div>
  </section>
</body>
</html>"""

    if fmt == "doc":
        return doc_html.encode("utf-8"), "application/msword; charset=utf-8", f"{file_stem}.doc"
    return doc_html.encode("utf-8"), "text/html; charset=utf-8", f"{file_stem}.html"


def build_pei_export_file(
    pei: Dict[str, Any],
    student: Dict[str, Any],
    format_type: str = "html",
) -> Tuple[bytes, str, str]:
    """Gera o arquivo oficial do Plano Educacional Individualizado (PEI)."""
    classroom_label = _student_classroom(student, "Sem enturmação")
    sections = [
        (
            "1. Identificação da Escola, do Estudante e Equipe",
            [
                ("Instituição de Ensino", _school_name(pei.get("school_name"))),
                ("Ano Letivo / Status", f"{pei.get('academic_year')} · {pei_status_label(pei.get('status'))}"),
                ("Estudante", f"{student.get('name')} ({student.get('registration')})"),
                ("Série / Turma / Turno", classroom_label),
                ("Público-Alvo / Deficiência(s)", _format_disabilities(student)),
                ("Docente do AEE Responsável", pei.get("responsible_aee_name") or f"Servidor #{pei.get('responsible_aee_employee_id')}"),
                ("Professor(a) Regente", pei.get("regular_teacher_name", "")),
                ("Profissionais de Apoio", pei.get("support_professionals") or "Não informado"),
            ],
        ),
        (
            "2. Anamnese e Estudo de Caso",
            [
                ("Histórico / Estudo de Caso", pei.get("case_study_anamnesis", "")),
                ("Condição / Laudo / CID", pei.get("cid_or_diagnosis") or "Não informado"),
                ("Acompanhamento Externo", pei.get("external_therapies") or "Não informado"),
                ("Comunicação e Linguagem", pei.get("communication_profile") or "Não informado"),
            ],
        ),
        (
            "3. Mapeamento de Potencialidades e Barreiras",
            [
                ("Potencialidades e Interesses", pei.get("student_strengths", "")),
                ("Barreiras Identificadas", pei.get("barriers_identified", "")),
            ],
        ),
        (
            "4. Plano de Atendimento no AEE (PAEE) e Tecnologias Assistivas",
            [
                ("Estratégias do AEE", pei.get("aee_plan_strategies", "")),
                ("Recursos e Tecnologias Assistivas", pei.get("assistive_technologies") or "Não informado"),
                ("Atividades na Sala de Recursos (SRM)", pei.get("srm_activities") or "Não informado"),
                ("Frequência Semanal no AEE", _weekly_frequency(student)),
            ],
        ),
        (
            "5. Metas, Articulação Familiar e Monitoramento",
            [
                ("Metas de Curto Prazo", pei.get("short_term_goals", "")),
                # BE-26: campo não preenchido aparece como "Não informado", nunca com texto presumido
                ("Metas de Médio Prazo", pei.get("medium_term_goals") or NOT_INFORMED),
                ("Metas de Longo Prazo", pei.get("long_term_goals") or NOT_INFORMED),
                ("Acordos com a Família", pei.get("family_agreements") or NOT_INFORMED),
                ("Critérios de Avaliação Adaptada", pei.get("evaluation_criteria") or NOT_INFORMED),
                ("Registros de Monitoramento", pei.get("monitoring_notes") or NOT_INFORMED),
            ],
        ),
    ]

    adaptations = pei.get("curricular_adaptations") or []
    extra_html = ""
    extra_md = ""
    if adaptations:
        rows_html = "".join(
            "<tr>"
            f"<td>{_esc(a.get('subject'))}</td>"
            f"<td>{_esc(a.get('adjusted_objectives'))}</td>"
            f"<td>{_esc(a.get('methodological_strategies'))}</td>"
            f"<td>{_esc(a.get('adapted_evaluation'))}</td>"
            "</tr>"
            for a in adaptations
        )
        extra_html = (
            "<section><h2>6. Adequações Curriculares por Componente</h2>"
            "<table><tr><th>Componente</th><th>Objetivos Flexibilizados</th>"
            "<th>Estratégias Metodológicas</th><th>Avaliação Adaptada</th></tr>"
            f"{rows_html}</table></section>"
        )
        md_lines = ["## 6. Adequações Curriculares por Componente", ""]
        for a in adaptations:
            md_lines.append(
                f"- **{a.get('subject')}:** Objetivos: {a.get('adjusted_objectives')} | "
                f"Estratégias: {a.get('methodological_strategies')} | "
                f"Avaliação: {a.get('adapted_evaluation')}"
            )
        extra_md = "\n".join(md_lines)

    stem = f"PEI_{pei.get('academic_year')}_{_slugify(student.get('registration') or student.get('name', 'aluno'))}"
    return _render_document_package(
        title="Plano Educacional Individualizado (PEI) — AEE",
        subtitle=f"TrAcEs — Trilha de Acompanhamento Estudantil · Ano Letivo {pei.get('academic_year')}",
        file_stem=stem,
        format_type=format_type,
        sections=sections,
        extra_html=extra_html,
        extra_md=extra_md,
    )


def build_pei_annual_report_file(
    report: Dict[str, Any],
    student: Dict[str, Any],
    format_type: str = "html",
) -> Tuple[bytes, str, str]:
    """Gera o arquivo oficial do Relatório Anual de Acompanhamento do PEI."""
    classroom_label = _student_classroom(student, "Sem enturmação")
    opinion_code = str(report.get("conclusive_opinion") or "").strip()
    sections = [
        (
            "1. Identificação do Estudante e Equipe",
            [
                ("Estudante", f"{student.get('name')} ({student.get('registration')})"),
                ("Turma / Turno", classroom_label),
                ("Público-Alvo / Deficiência(s)", _format_disabilities(student)),
                ("Ano Letivo / Período AEE", f"{report.get('academic_year')} · {report.get('attendance_period') or NOT_INFORMED}"),
                ("Frequência Semanal no AEE", _weekly_frequency(student, report.get("weekly_frequency"))),
                ("Professor(a) do AEE", report.get("responsible_aee_name") or f"Servidor #{report.get('responsible_aee_employee_id')}"),
                ("Professor(a) Regente", report.get("regular_teacher_name", "")),
            ],
        ),
        (
            "2. Síntese da Avaliação Inicial",
            [
                ("Aspecto Cognitivo e Aprendizagem", report.get("initial_cognitive_synthesis", "")),
                ("Comunicação e Linguagem", report.get("initial_communication_synthesis") or "Não informado"),
                ("Desenvolvimento Motor e Autonomia", report.get("initial_motor_synthesis") or "Não informado"),
                ("Aspecto Socioafetivo", report.get("initial_socioaffective_synthesis") or "Não informado"),
            ],
        ),
        (
            "3. Objetivos, Ações e Articulação no Ano Letivo",
            [
                ("Objetivos Traçados no PEI", report.get("pei_objectives_summary", "")),
                ("Ações, Recursos e Tecnologias Assistivas", report.get("aee_actions_and_resources", "")),
                ("Articulação Sala Regular e Família", report.get("regular_class_and_family_articulation") or "Não informado"),
            ],
        ),
        (
            "4. Evolução Anual e Parecer Conclusivo",
            [
                ("Evolução Acadêmica", report.get("academic_progress", "")),
                ("Autonomia e Socialização", report.get("autonomy_and_socialization_progress") or "Não informado"),
                ("Dificuldades Persistentes", report.get("persistent_challenges") or NOT_INFORMED),
                ("Parecer Conclusivo", _OPINION_LABELS.get(opinion_code, opinion_code) or NOT_INFORMED),
                ("Encaminhamentos para o Próximo Ano", report.get("referrals_and_recommendations") or NOT_INFORMED),
            ],
        ),
    ]
    stem = f"Relatorio_Anual_PEI_{report.get('academic_year')}_{_slugify(student.get('registration') or 'aluno')}"
    return _render_document_package(
        title="Relatório Anual do Plano Educacional Individualizado (PEI — AEE)",
        subtitle=f"Consolidação Anual · Ano Letivo {report.get('academic_year')}",
        file_stem=stem,
        format_type=format_type,
        sections=sections,
        signatures=[
            "Professor(a) do AEE",
            "Coordenação Pedagógica / Direção",
            "Responsável Legal / Família",
        ],
    )


def build_final_strategy_report_file(
    report: Dict[str, Any],
    student: Dict[str, Any],
    format_type: str = "html",
) -> Tuple[bytes, str, str]:
    """Gera arquivo do Relatório Final de Estratégias Educacionais Acessíveis (Regente)."""
    classroom_label = _student_classroom(student, "Turma regular")
    sections = [
        (
            "1. Identificação do Estudante e Componente Curricular",
            [
                ("Estudante", f"{student.get('name')} ({student.get('registration')})"),
                ("Turma / Turno", classroom_label),
                ("Condição de Deficiência", _format_disabilities(student)),
                ("Disciplina / Ano Letivo", f"{report.get('subject')} · {report.get('academic_year')}"),
                ("Professor(a) Regente", report.get("teacher_name", "")),
            ],
        ),
        (
            "2. Estratégias Acessíveis e Resultados",
            [
                ("Resumo das Estratégias Implementadas", report.get("strategies_summary", "")),
                ("Flexibilizações Curriculares Aplicadas", report.get("curricular_flexibilizations_applied", "")),
                ("Adaptações Avaliativas Aplicadas", report.get("evaluation_adaptations_applied", "")),
                ("Resultados Alcançados", report.get("results_achieved", "")),
                ("Recomendações para Continuidade", report.get("recommendations_next_year") or NOT_INFORMED),
            ],
        ),
    ]
    stem = f"Relatorio_Estrategias_{report.get('academic_year')}_{_slugify(report.get('subject', 'disciplina'))}_{_slugify(student.get('registration') or 'aluno')}"
    return _render_document_package(
        title="Relatório Final de Estratégias Educacionais Acessíveis",
        subtitle=f"Sala de Aula Comum · Articulação com o AEE ({report.get('academic_year')})",
        file_stem=stem,
        format_type=format_type,
        sections=sections,
        signatures=[
            f"Professor(a) Regente ({report.get('teacher_name', '')})",
            "Equipe do Atendimento Educacional Especializado (AEE)",
            "Coordenação Pedagógica",
        ],
    )
