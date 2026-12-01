/**
 * FE-27: validação dos formulários do AEE no mesmo padrão da Secretaria e do RH — sem o balão
 * nativo do navegador: resumo de pendências (com link para cada campo), campos marcados com
 * `aria-invalid` e foco no primeiro erro. O envio só acontece com tudo preenchido corretamente.
 */
import React, { useId, useRef, useState } from "react";
import { AlertTriangle } from "lucide-react";

type Pendencia = { id: string; mensagem: string };

type FieldElement = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;

function rotuloDoCampo(el: FieldElement): string {
  const label = el.labels?.[0]?.textContent || el.getAttribute("aria-label") || el.getAttribute("name") || "Campo";
  return label.replace(/\*/g, "").replace(/\s+/g, " ").trim();
}

function mensagemDoCampo(el: FieldElement): string {
  const rotulo = rotuloDoCampo(el);
  if (el.validity.valueMissing) return `${rotulo}: preencha este campo.`;
  if (el.validity.typeMismatch) return `${rotulo}: formato inválido.`;
  if (el.validity.tooShort) return `${rotulo}: texto curto demais (mínimo ${(el as HTMLInputElement).minLength} caracteres).`;
  if (el.validity.rangeUnderflow || el.validity.rangeOverflow) return `${rotulo}: valor fora do intervalo permitido.`;
  if (el.validity.patternMismatch) return `${rotulo}: formato inválido.`;
  return `${rotulo}: ${el.validationMessage || "valor inválido."}`;
}

export function ValidatedForm({
  onValidSubmit,
  children,
  ...rest
}: Omit<React.FormHTMLAttributes<HTMLFormElement>, "onSubmit" | "noValidate"> & {
  onValidSubmit: (event: React.FormEvent<HTMLFormElement>) => void;
}) {
  const resumoId = useId();
  const resumoRef = useRef<HTMLDivElement>(null);
  const [pendencias, setPendencias] = useState<Pendencia[]>([]);

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    const form = event.currentTarget;
    const campos = Array.from(form.elements).filter(
      (el): el is FieldElement =>
        el instanceof HTMLInputElement || el instanceof HTMLSelectElement || el instanceof HTMLTextAreaElement
    );
    const encontradas: Pendencia[] = [];
    for (const campo of campos) {
      // um campo com o próprio erro (aria-invalid do componente) é respeitado; os demais são reavaliados
      if (campo.dataset.fe27 === "1") {
        campo.removeAttribute("aria-invalid");
        delete campo.dataset.fe27;
      }
      // texto só com espaços conta como vazio
      const vazioComEspacos =
        campo.required && (campo instanceof HTMLInputElement || campo instanceof HTMLTextAreaElement) && campo.type !== "file" && !campo.value.trim();
      if (vazioComEspacos || !campo.checkValidity()) {
        if (!campo.id) campo.id = `${resumoId}-campo-${encontradas.length}`;
        campo.setAttribute("aria-invalid", "true");
        campo.dataset.fe27 = "1";
        encontradas.push({
          id: campo.id,
          mensagem: vazioComEspacos ? `${rotuloDoCampo(campo)}: preencha este campo.` : mensagemDoCampo(campo),
        });
      }
    }
    setPendencias(encontradas);
    if (encontradas.length > 0) {
      event.preventDefault();
      document.getElementById(encontradas[0].id)?.focus();
      return;
    }
    onValidSubmit(event);
  };

  return (
    <form {...rest} noValidate onSubmit={handleSubmit}>
      {pendencias.length > 0 && (
        <div
          ref={resumoRef}
          id={resumoId}
          role="alert"
          className="mb-3 rounded-lg border border-[#F3B5B5] bg-[#FDECEC] px-3 py-2 text-sm text-[#8A1C1C]"
        >
          <p className="flex items-center gap-2 font-semibold">
            <AlertTriangle size={16} aria-hidden />
            {pendencias.length === 1 ? "Há 1 campo pendente:" : `Há ${pendencias.length} campos pendentes:`}
          </p>
          <ul className="mt-1 list-disc pl-6 text-xs space-y-0.5">
            {pendencias.map((p) => (
              <li key={p.id}>
                <a
                  href={`#${p.id}`}
                  onClick={(e) => {
                    e.preventDefault();
                    document.getElementById(p.id)?.focus();
                  }}
                  className="underline"
                >
                  {p.mensagem}
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}
      {children}
    </form>
  );
}
