import React, { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Check, ChevronDown, Code, Copy, FileText } from "lucide-react";

let mermaidInitialized = false;

function MermaidDiagram({ chart, id }: { chart: string; id: string }) {
  const [svg, setSvg] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    const renderChart = async () => {
      try {
        const cleanChart = chart.trim();
        if (!cleanChart) return;
        const { default: mermaid } = await import("mermaid");
        if (!mermaidInitialized) {
          mermaid.initialize({
            startOnLoad: false,
            theme: "default",
            securityLevel: "strict",
            fontFamily: "Inter, system-ui, sans-serif",
            themeVariables: {
              primaryColor: "#EBF3FC",
              primaryTextColor: "#1A2332",
              primaryBorderColor: "#1B4F8A",
              lineColor: "#1B4F8A",
              secondaryColor: "#F8FAFC",
              tertiaryColor: "#FFFFFF",
            },
          });
          mermaidInitialized = true;
        }
        const uniqueId = `mermaid-${id.replace(/[^a-zA-Z0-9_-]/g, "_")}-${Math.random()
          .toString(36)
          .substring(2, 7)}`;
        const { svg: renderedSvg } = await mermaid.render(uniqueId, cleanChart);
        if (isMounted) {
          setSvg(renderedSvg);
          setError(null);
        }
      } catch (err: unknown) {
        if (isMounted) {
          setError(err instanceof Error ? err.message : "Falha ao renderizar diagrama");
        }
      }
    };

    renderChart();
    return () => {
      isMounted = false;
    };
  }, [chart, id]);

  if (error) {
    return (
      <div className="my-4 p-4 bg-[#FAFBFD] border border-amber-300 rounded-xl">
        <p className="text-xs font-semibold text-amber-800 mb-2">Diagrama Mermaid (Código-Fonte):</p>
        <pre className="bg-[#1A2332] text-[#F8FAFC] p-3 rounded-lg font-mono text-xs overflow-x-auto">
          <code>{chart}</code>
        </pre>
      </div>
    );
  }

  if (!svg) {
    return (
      <div className="my-6 p-6 bg-[#FAFBFD] border border-[#CBD5E1] rounded-xl flex items-center justify-center text-xs text-[#4A5568] animate-pulse">
        Renderizando diagrama Mermaid...
      </div>
    );
  }

  return (
    <div className="my-6 p-4 sm:p-6 bg-white border border-[#CBD5E1] rounded-xl shadow-xs overflow-x-auto flex flex-col items-center">
      <div className="w-full flex items-center justify-between text-xs text-[#4A5568] font-semibold mb-3 border-b border-[#EEF2F7] pb-2">
        <span className="flex items-center gap-1.5 text-[#1B4F8A]">
          <Code size={14} aria-hidden="true" /> Diagrama Mermaid Renderizado
        </span>
        <span className="text-[11px] bg-[#EEF2F7] text-[#1A2332] px-2 py-0.5 rounded font-mono">
          interativo
        </span>
      </div>
      <div
        className="w-full flex justify-center [&>svg]:max-w-full [&>svg]:h-auto [&>svg]:mx-auto"
        dangerouslySetInnerHTML={{ __html: svg }}
      />
    </div>
  );
}

function highlightJson(jsonStr: string): React.ReactNode {
  const tokenRegex =
    /("(?:\\u[\da-fA-F]{4}|\\[^u]|[^\\"])*"(?:\s*:)?|\b(?:true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?|[{}[\],:])/g;
  const parts: React.ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = tokenRegex.exec(jsonStr)) !== null) {
    if (match.index > lastIndex) {
      parts.push(jsonStr.substring(lastIndex, match.index));
    }
    const token = match[0];
    const key = `tok-${match.index}`;

    if (token.startsWith('"')) {
      if (token.endsWith(":")) {
        parts.push(
          <span key={key} className="text-[#38BDF8] font-semibold">
            {token.slice(0, -1)}
          </span>
        );
        parts.push(
          <span key={`${key}-colon`} className="text-[#94A3B8]">
            :
          </span>
        );
      } else {
        parts.push(
          <span key={key} className="text-[#4ADE80]">
            {token}
          </span>
        );
      }
    } else if (token === "true" || token === "false") {
      parts.push(
        <span key={key} className="text-[#F472B6] font-semibold">
          {token}
        </span>
      );
    } else if (token === "null") {
      parts.push(
        <span key={key} className="text-[#A78BFA] italic">
          {token}
        </span>
      );
    } else if (/^-?\d/.test(token)) {
      parts.push(
        <span key={key} className="text-[#FBBF24]">
          {token}
        </span>
      );
    } else {
      parts.push(
        <span key={key} className="text-[#CBD5E1]">
          {token}
        </span>
      );
    }
    lastIndex = tokenRegex.lastIndex;
  }

  if (lastIndex < jsonStr.length) {
    parts.push(jsonStr.substring(lastIndex));
  }
  return parts;
}

function CodeBlockBox({ code, language }: { code: string; language: string }) {
  const [copied, setCopied] = useState(false);
  const lang = (language || "code").toLowerCase();

  const handleCopy = () => {
    navigator.clipboard?.writeText(code).catch(() => undefined);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const isJson =
    lang === "json" || (lang === "" && code.trim().startsWith("{") && code.trim().endsWith("}"));

  return (
    <div className="my-4 rounded-xl border border-[#334155] bg-[#1A2332] overflow-hidden shadow-sm">
      <div className="flex items-center justify-between px-4 py-2 bg-[#0F172A] border-b border-[#334155] text-xs text-[#94A3B8]">
        <div className="flex items-center gap-2">
          <Code size={14} className="text-[#38BDF8]" aria-hidden="true" />
          <span className="font-mono uppercase font-bold text-[11px] tracking-wider text-[#38BDF8]">
            {isJson ? "JSON" : lang.toUpperCase()}
          </span>
        </div>
        <button
          type="button"
          onClick={handleCopy}
          className="flex items-center gap-1.5 px-3 py-1 rounded-md bg-[#1E293B] hover:bg-[#334155] text-white text-[11px] font-semibold transition-all cursor-pointer focus:outline-none focus:ring-2 focus:ring-yellow-400"
        >
          {copied ? (
            <Check size={12} className="text-green-400" aria-hidden="true" />
          ) : (
            <Copy size={12} aria-hidden="true" />
          )}
          {copied ? "Copiado!" : isJson ? "Copiar Payload" : "Copiar Código"}
        </button>
      </div>
      <pre className="p-4 text-xs font-mono text-[#F8FAFC] overflow-x-auto whitespace-pre leading-relaxed font-normal selection:bg-blue-600 selection:text-white">
        <code>{isJson ? highlightJson(code) : code}</code>
      </pre>
    </div>
  );
}

function resolveMarkdownImageSrc(src: string | undefined, targetFolder: string): string | undefined {
  if (!src) return undefined;
  const trimmed = src.trim();
  if (/^(https?:|data:|\/)/i.test(trimmed)) return trimmed;
  if (trimmed.startsWith("docs/")) return `/${trimmed}`;
  if (trimmed.startsWith("../")) {
    const cleaned = trimmed.replace(/^(\.\.\/)+/, "");
    return `/docs/${cleaned}`;
  }
  return `/docs/${targetFolder}/${trimmed.replace(/^\.\//, "")}`;
}

function SafeMarkdownImage({
  src,
  alt,
  targetFolder,
}: {
  src?: string;
  alt?: string;
  targetFolder: string;
}) {
  const [failed, setFailed] = useState(false);
  const resolvedSrc = resolveMarkdownImageSrc(src, targetFolder);
  const isBadge = Boolean(resolvedSrc && /shields\.io|badge/i.test(resolvedSrc));

  useEffect(() => {
    setFailed(false);
  }, [resolvedSrc]);

  if (!resolvedSrc || failed) {
    return (
      <span className="inline-flex items-center rounded border border-[#CBD5E1] bg-[#EEF2F7] px-2 py-0.5 text-[11px] font-semibold text-[#1A2332]">
        {alt || "Imagem ilustrativa"}
      </span>
    );
  }

  return (
    <img
      src={resolvedSrc}
      alt={alt || "Ilustração da documentação"}
      loading="lazy"
      decoding="async"
      onError={() => setFailed(true)}
      className={
        isBadge
          ? "inline-block h-5 w-auto max-w-full mr-1.5 my-0.5 align-middle"
          : "my-3 max-w-full h-auto rounded-lg border border-[#CBD5E1]"
      }
    />
  );
}

const DELIVERIES = [
  { id: "pi4-ep2", label: "pi4-ep2 (Atual — API RESTful e Documentação)" },
  { id: "pi4-ep1", label: "pi4-ep1 (CI/CD com GitHub Actions)" },
  { id: "pi3-ep3", label: "pi3-ep3 (MVP Web Funcional)" },
  { id: "pi3-ep2", label: "pi3-ep2 (Modelo Arquitetural)" },
  { id: "pi3-ep1", label: "pi3-ep1 (Requisitos e Prototipagem)" },
  { id: "pi2-ep3", label: "pi2-ep3 (Protótipo Funcional e Regras de Negócio)" },
  { id: "pi2-ep2", label: "pi2-ep2 (Modelagem Relacional e CLI)" },
];

const DEFAULT_DOC_BY_DELIVERY: Record<string, string> = {
  "pi4-ep2": "EP2_README.md",
  "pi4-ep1": "EP1_README.md",
  "pi3-ep3": "EP3_README.md",
  "pi3-ep2": "README-v-ep2.md",
  "pi3-ep1": "README-PI3-EP1.md",
  "pi2-ep3": "README.md",
  "pi2-ep2": "README.md",
};

const DELIVERY_FOLDER_MAP: Record<string, string> = {
  "pi4-ep2": "pi4-ep2",
  "pi4-ep1": "pi4-ep1",
  "pi3-ep3": "pi3-ep3",
  "pi3-ep2": "pi3-ep2",
  "pi3-ep1": "pi3-ep1",
  "pi2-ep3": "pi2-ep3",
  "pi2-ep2": "pi2-ep2",
};

const DOCS_BY_DELIVERY: Record<string, { key: string; title: string }[]> = {
  "pi4-ep2": [
    { key: "EP2_README.md", title: "EP2_README.md — Guia Mestre do PI4-EP2 e Execução" },
    { key: "README.md", title: "README.md — Guia Completo da API RESTful e Componente Extensionista" },
    { key: "RELATORIO_FINAL_PI4_EP2.md", title: "RELATORIO_FINAL_PI4_EP2.md — Relatório Final Oficial do PI4-EP2" },
    { key: "TESTES.md", title: "TESTES.md — Roteiro na Swagger UI e Testes Automatizados (270)" },
    { key: "EP2_ARQUITETURA.md", title: "EP2_ARQUITETURA.md — Arquitetura de Software, API RESTful e CI/CD" },
    { key: "EP2_INDICE.md", title: "EP2_INDICE.md — Catálogo e Índice Executivo do PI4-EP2" },
    { key: "DESCRICAO_DO_PROJETO_pi4-ep2.md", title: "DESCRICAO_DO_PROJETO_pi4-ep2.md — Inventário Físico e Volumetria" },
    { key: "RELATORIO_ATENDIMENTO_REQUISITOS-pi4-ep2.md", title: "RELATORIO_ATENDIMENTO_REQUISITOS-pi4-ep2.md — Atendimento de Requisitos" },
    { key: "RELATORIO_MVP_WEB_FUNCIONAL.md", title: "RELATORIO_MVP_WEB_FUNCIONAL.md — Relatório do Sistema Web + API Funcional" },
    { key: "relatorio_tecnologias_frontend_projeto.md", title: "relatorio_tecnologias_frontend_projeto.md — Tecnologias Frontend, Acessibilidade e Vitest" },
    { key: "relatorio-arquitetura-ep2-v1.md", title: "relatorio-arquitetura-ep2-v1.md — Síntese da Arquitetura, API e CI" },
  ],
  "pi4-ep1": [
    { key: "EP1_README.md", title: "EP1_README.md — Guia Mestre de CI/CD e Execução" },
    { key: "EP1_ARQUITETURA.md", title: "EP1_ARQUITETURA.md — Arquitetura de Software e Esteira de CI" },
    { key: "EP1_INDICE.md", title: "EP1_INDICE.md — Catálogo e Índice Executivo" },
    { key: "DESCRICAO_DO_PROJETO_pi4-ep1.md", title: "DESCRICAO_DO_PROJETO_pi4-ep1.md — Inventário Físico e Volumetria" },
    { key: "RELATORIO_ATENDIMENTO_REQUISITOS-pi4-ep1.md", title: "RELATORIO_ATENDIMENTO_REQUISITOS-pi4-ep1.md — Atendimento de Requisitos" },
    { key: "RELATORIO_MVP_WEB_FUNCIONAL.md", title: "RELATORIO_MVP_WEB_FUNCIONAL.md — Relatório de Homologação no CI" },
    { key: "relatorio_tecnologias_frontend_projeto.md", title: "relatorio_tecnologias_frontend_projeto.md — Tecnologias Frontend e CI" },
    { key: "relatorio-arquitetura-ep1-v1.txt", title: "relatorio-arquitetura-ep1-v1.txt — Síntese da Arquitetura e CI (ASCII)" },
  ],
  "pi3-ep3": [
    { key: "EP3_README.md", title: "EP3_README.md — Guia Mestre do MVP Web" },
    { key: "EP3_ARQUITETURA.md", title: "EP3_ARQUITETURA.md — Especificação Técnica da Arquitetura" },
    { key: "EP3_INDICE.md", title: "EP3_INDICE.md — Catálogo e Índice Executivo" },
    { key: "DESCRICAO_DO_PROJETO_pi3-ep3.md", title: "DESCRICAO_DO_PROJETO_pi3-ep3.md — Inventário Físico e Volumetria" },
    { key: "RELATORIO_ATENDIMENTO_REQUISITOS-pi3-ep3.md", title: "RELATORIO_ATENDIMENTO_REQUISITOS-pi3-ep3.md — Atendimento de Requisitos" },
    { key: "RELATORIO_MVP_WEB_FUNCIONAL.md", title: "RELATORIO_MVP_WEB_FUNCIONAL.md — Relatório Executivo de Entrega" },
    { key: "relatorio_tecnologias_frontend_projeto.md", title: "relatorio_tecnologias_frontend_projeto.md — Especificação do Frontend" },
    { key: "relatorio-arquitetura-ep3-v1.txt", title: "relatorio-arquitetura-ep3-v1.txt — Síntese da Arquitetura em Texto" },
  ],
  "pi3-ep2": [
    { key: "README-v-ep2.md", title: "README-v-ep2.md — Guia do Modelo Arquitetural" },
    { key: "EP2_ARQUITETURA.md", title: "EP2_ARQUITETURA.md — Especificação Arquitetural" },
    { key: "EP2_INDICE.md", title: "EP2_INDICE.md — Catálogo e Índice do EP2" },
    { key: "texto-do-relatorio-ep2-v1.txt", title: "texto-do-relatorio-ep2-v1.txt — Relatório Arquitetural em Texto" },
  ],
  "pi3-ep1": [
    { key: "README-PI3-EP1.md", title: "README-PI3-EP1.md — Guia de Engenharia de Requisitos" },
    { key: "PROTOTIPAGEM_WIREFRAME.md", title: "PROTOTIPAGEM_WIREFRAME.md — Wireframes e Fluxos" },
    { key: "SITEMAP.md", title: "SITEMAP.md — Mapa do Site e Navegação" },
    { key: "breve_descricao_das_telas.txt", title: "breve_descricao_das_telas.txt — Descrição das Telas" },
    { key: "relatorio_prototipagem_web_alta_fidelidade.txt", title: "relatorio_prototipagem_web_alta_fidelidade.txt — Relatório de Alta Fidelidade" },
  ],
  "pi2-ep3": [
    { key: "README.md", title: "README.md — Guia do Protótipo Funcional" },
    { key: "EP3_INDICE.md", title: "EP3_INDICE.md — Catálogo e Índice Executivo" },
    { key: "EP3_RELATORIO.md", title: "EP3_RELATORIO.md — Relatório do Protótipo Funcional" },
    { key: "DESCRICAO_DO_PROJETO.md", title: "DESCRICAO_DO_PROJETO.md — Descrição do Projeto" },
    { key: "PROTOTIPAGEM_WIREFRAME.md", title: "PROTOTIPAGEM_WIREFRAME.md — Wireframes e Telas" },
    { key: "RELATORIO_ATENDIMENTO_REQUISITOS.md", title: "RELATORIO_ATENDIMENTO_REQUISITOS.md — Conformidade de Requisitos" },
    { key: "SITEMAP.md", title: "SITEMAP.md — Mapa do Site" },
  ],
  "pi2-ep2": [
    { key: "README.md", title: "README.md — Guia de Modelagem Relacional e CLI" },
    { key: "DESCRICAO_DO_PROJETO_pi2-ep2.md", title: "DESCRICAO_DO_PROJETO_pi2-ep2.md — Descrição e DDL" },
    { key: "RELATORIO_ATENDIMENTO_REQUISITOS-pi2-ep2.md", title: "RELATORIO_ATENDIMENTO_REQUISITOS-pi2-ep2.md — Requisitos de Banco de Dados" },
  ],
};

export function MarkdownDocsViewer() {
  const [selectedDelivery, setSelectedDelivery] = useState<string>("pi4-ep2");
  const [selectedDocKey, setSelectedDocKey] = useState<string>("EP2_README.md");
  const [docContent, setDocContent] = useState<string>("Carregando documento...");
  const [copied, setCopied] = useState(false);

  const currentDocs = DOCS_BY_DELIVERY[selectedDelivery] || DOCS_BY_DELIVERY["pi4-ep2"];
  const targetFolder = DELIVERY_FOLDER_MAP[selectedDelivery] || selectedDelivery;

  const handleDeliveryChange = (newDelivery: string) => {
    setSelectedDelivery(newDelivery);
    const defaultDoc =
      DEFAULT_DOC_BY_DELIVERY[newDelivery] ||
      DOCS_BY_DELIVERY[newDelivery]?.[0]?.key ||
      "README.md";
    setSelectedDocKey(defaultDoc);
  };

  useEffect(() => {
    let active = true;
    setDocContent("Carregando documento...");
    fetch(`/docs/${targetFolder}/${selectedDocKey}`)
      .then((res) => {
        if (res.ok) return res.text();
        const altFolder = targetFolder.endsWith("-atual")
          ? targetFolder.replace(/-atual$/, "")
          : `${targetFolder}-atual`;
        return fetch(`/docs/${altFolder}/${selectedDocKey}`).then((r) => {
          if (r.ok) return r.text();
          throw new Error("Não encontrado");
        });
      })
      .then((text) => {
        if (!active) return;
        const clean = text.replace(/<!--[\s\S]*?-->\s*/g, "");
        setDocContent(clean);
      })
      .catch(() => {
        if (!active) return;
        setDocContent(
          `## ${selectedDocKey}\n\nEste documento está localizado em \`docs/${targetFolder}/${selectedDocKey}\`.\n\nPara visualizá-lo na íntegra, certifique-se de que o servidor backend esteja em execução.`
        );
      });
    return () => {
      active = false;
    };
  }, [selectedDelivery, selectedDocKey, targetFolder]);

  const handleCopy = () => {
    navigator.clipboard?.writeText(docContent).catch(() => undefined);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      {/* IA-04: sem "Voltar ao Swagger UI" — o menu do cabeçalho já leva à API */}
      <div className="bg-white p-5 sm:p-8 rounded-xl shadow-sm border border-[#C8D5E8] space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#EEF2F7] pb-5">
          <div>
            <h1 className="text-2xl font-bold text-[#1A2332] font-['Source_Serif_4'] flex items-center gap-2">
              <FileText className="text-[#1B4F8A] shrink-0" size={26} aria-hidden="true" />
              Documentação Técnica na Íntegra
            </h1>
            <p className="text-sm text-[#4A5568] mt-1">
              Visualização estruturada dos artefatos Markdown do repositório (GFM + Mermaid).
            </p>
          </div>

          <button
            type="button"
            onClick={handleCopy}
            className="min-h-[44px] px-4 py-2 bg-[#FAFBFD] hover:bg-[#EEF2F7] text-[#1A2332] border border-[#CBD5E1] font-semibold text-xs rounded-lg flex items-center gap-2 transition-all"
          >
            {copied ? (
              <Check size={14} className="text-green-600" aria-hidden="true" />
            ) : (
              <Copy size={14} aria-hidden="true" />
            )}
            {copied ? "Copiado!" : "Copiar Texto Bruto"}
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label
              htmlFor="delivery-select"
              className="block text-xs font-bold text-[#1A2332] uppercase tracking-wide"
            >
              1. Selecione a Entrega
            </label>
            <div className="relative">
              <select
                id="delivery-select"
                name="delivery_select"
                value={selectedDelivery}
                onChange={(e) => handleDeliveryChange(e.target.value)}
                className="w-full min-h-[44px] bg-[#FAFBFD] border border-[#CBD5E1] text-[#1A2332] text-sm font-semibold rounded-lg px-4 py-2.5 pr-10 appearance-none focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] cursor-pointer"
              >
                {DELIVERIES.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.label}
                  </option>
                ))}
              </select>
              <ChevronDown
                className="absolute right-3.5 top-3 text-[#4A5568] pointer-events-none"
                size={18}
                aria-hidden="true"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="doc-select"
              className="block text-xs font-bold text-[#1A2332] uppercase tracking-wide"
            >
              2. Selecione o Documento
            </label>
            <div className="relative">
              <select
                id="doc-select"
                name="doc_select"
                value={selectedDocKey}
                onChange={(e) => setSelectedDocKey(e.target.value)}
                className="w-full min-h-[44px] bg-[#FAFBFD] border border-[#CBD5E1] text-[#1A2332] text-sm font-semibold rounded-lg px-4 py-2.5 pr-10 appearance-none focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] cursor-pointer"
              >
                {currentDocs.map((doc) => (
                  <option key={doc.key} value={doc.key}>
                    {doc.title}
                  </option>
                ))}
              </select>
              <ChevronDown
                className="absolute right-3.5 top-3 text-[#4A5568] pointer-events-none"
                size={18}
                aria-hidden="true"
              />
            </div>
          </div>
        </div>

        <div className="p-4 sm:p-6 rounded-xl border border-[#CBD5E1] bg-white">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EEF2F7] pb-3 mb-4 text-xs text-[#4A5568]">
            <span className="font-mono font-bold text-[#1B4F8A] break-all">
              docs/{targetFolder}/{selectedDocKey}
            </span>
            <span className="bg-[#EEF2F7] text-[#1A2332] px-2.5 py-0.5 rounded font-semibold">
              {docContent.split("\n").length} linhas
            </span>
          </div>

          {selectedDocKey.endsWith(".txt") ? (
            <CodeBlockBox code={docContent} language="text" />
          ) : (
            <div className="space-y-2 text-sm text-[#374151] leading-relaxed">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  // Rebaixa # interno para h2 para manter único <h1> por página (FE-06)
                  h1: ({ children }) => (
                    <h2 className="text-xl font-bold text-[#1A2332] font-['Source_Serif_4'] mt-6 mb-3 border-b border-[#CBD5E1] pb-2">
                      {children}
                    </h2>
                  ),
                  h2: ({ children }) => (
                    <h3 className="text-lg font-bold text-[#1A2332] font-['Source_Serif_4'] mt-5 mb-2 border-b border-[#EEF2F7] pb-1.5">
                      {children}
                    </h3>
                  ),
                  h3: ({ children }) => (
                    <h4 className="text-base font-bold text-[#1B4F8A] mt-4 mb-2">{children}</h4>
                  ),
                  h4: ({ children }) => (
                    <h5 className="text-sm font-bold text-[#1A2332] mt-3 mb-1">{children}</h5>
                  ),
                  p: ({ children }) => <p className="my-2 leading-relaxed">{children}</p>,
                  ul: ({ children }) => <ul className="list-disc pl-5 my-2 space-y-1">{children}</ul>,
                  ol: ({ children }) => <ol className="list-decimal pl-5 my-2 space-y-1">{children}</ol>,
                  blockquote: ({ children }) => (
                    <blockquote className="border-l-4 border-[#1B4F8A] bg-[#FAFBFD] px-4 py-2.5 my-3 rounded-r-lg text-xs sm:text-sm">
                      {children}
                    </blockquote>
                  ),
                  a: ({ href, children }) => {
                    const cleanTarget = (href || "").split("#")[0].replace(/^\.\//, "");
                    const matchedDoc = currentDocs.find((d) => d.key === cleanTarget);
                    if (matchedDoc) {
                      return (
                        <button
                          type="button"
                          onClick={() => setSelectedDocKey(matchedDoc.key)}
                          className="text-[#1B4F8A] font-semibold underline underline-offset-2 hover:text-[#15407A] cursor-pointer"
                        >
                          {children}
                        </button>
                      );
                    }
                    return (
                      <a
                        href={href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-[#1B4F8A] font-semibold underline underline-offset-2 hover:text-[#15407A]"
                      >
                        {children}
                      </a>
                    );
                  },
                  img: ({ src, alt }) => (
                    <SafeMarkdownImage src={src} alt={alt} targetFolder={targetFolder} />
                  ),
                  table: ({ children }) => (
                    <div className="table-responsive-wrapper my-4">
                      <table className="w-full text-xs text-left border-collapse border border-[#CBD5E1]">
                        {children}
                      </table>
                    </div>
                  ),
                  thead: ({ children }) => (
                    <thead className="bg-[#FAFBFD] text-[#1A2332] border-b border-[#CBD5E1]">
                      {children}
                    </thead>
                  ),
                  th: ({ children }) => (
                    <th className="px-3 py-2 border-r border-[#CBD5E1] font-bold">{children}</th>
                  ),
                  td: ({ children }) => (
                    <td className="px-3 py-2 border-r border-b border-[#EEF2F7]">
                      {children}
                    </td>
                  ),
                  code: ({ className, children, ...props }) => {
                    const match = /language-(\w+)/.exec(className || "");
                    const raw = String(children || "").replace(/\n$/, "");
                    const isBlock = Boolean(match) || raw.includes("\n");
                    if (!isBlock) {
                      return (
                        <code
                          className="bg-[#EEF2F7] text-[#1B4F8A] px-1.5 py-0.5 rounded text-xs font-mono font-semibold"
                          {...props}
                        >
                          {children}
                        </code>
                      );
                    }
                    const lang = (match?.[1] || "").toLowerCase();
                    if (lang === "mermaid") {
                      return <MermaidDiagram chart={raw} id={`md-${raw.length}`} />;
                    }
                    return <CodeBlockBox code={raw} language={lang || "code"} />;
                  },
                }}
              >
                {docContent}
              </ReactMarkdown>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
