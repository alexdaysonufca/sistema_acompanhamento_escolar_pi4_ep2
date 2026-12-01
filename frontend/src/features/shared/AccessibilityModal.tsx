import React, { useEffect, useId, useRef } from "react";
import { Accessibility, Check, Contrast, Keyboard, RotateCcw, Type, X } from "lucide-react";
import { useFocusTrap } from "./useFocusTrap";

export interface AccessibilityModalProps {
  open: boolean;
  highContrast: boolean;
  fontPercent: number;
  onToggleContrast: () => void;
  onChangeFont: (delta: number) => void;
  onResetFont: () => void;
  onClose: () => void;
}

export function AccessibilityModal({
  open,
  highContrast,
  fontPercent,
  onToggleContrast,
  onChangeFont,
  onResetFont,
  onClose,
}: AccessibilityModalProps) {
  const titleId = useId();
  const closeBtnRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  useFocusTrap(dialogRef, open); // A11Y-01

  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    closeBtnRef.current?.focus();

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      prev?.focus?.();
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 p-4"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="w-full max-w-xl max-h-[90vh] overflow-y-auto rounded-xl border-2 border-[#C8D5E8] bg-white p-6 shadow-2xl space-y-5"
      >
        <div className="flex items-start justify-between gap-3 border-b border-[#EEF2F7] pb-4">
          <div className="flex items-center gap-2.5">
            <span
              aria-hidden="true"
              className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#E6F0FA] text-[#1B4F8A]"
            >
              <Accessibility size={20} />
            </span>
            <div>
              <h2 id={titleId} className="text-lg font-bold text-[#1A2332] font-['Source_Serif_4']">
                Central de Acessibilidade
              </h2>
              <p className="text-xs text-[#4A5568]">
                Personalize contraste, escala tipográfica e consulte atalhos de teclado do TrAcEs.
              </p>
            </div>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            aria-label="Fechar central de acessibilidade"
            className="min-w-[44px] min-h-[44px] inline-flex items-center justify-center rounded-lg text-[#4A5568] hover:bg-[#EEF2F7] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A]"
          >
            <X size={20} aria-hidden="true" />
          </button>
        </div>

        {/* Controles Visuais */}
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#C8D5E8] bg-[#FAFBFD] p-4">
            <div className="flex items-start gap-2.5">
              <Contrast size={18} className="text-[#1B4F8A] mt-0.5 shrink-0" aria-hidden="true" />
              <div>
                <p className="text-sm font-bold text-[#1A2332]">Modo Alto Contraste (≥ 7:1)</p>
                <p className="text-xs text-[#4A5568]">
                  Inverte superfícies para fundo preto com texto branco/amarelo de alta legibilidade.
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={onToggleContrast}
              aria-pressed={highContrast}
              className={`min-h-[44px] px-4 py-2 rounded-lg border-2 text-xs font-bold transition-colors ${
                highContrast
                  ? "bg-black text-yellow-300 border-yellow-300"
                  : "bg-[#1B4F8A] text-white border-[#1B4F8A] hover:bg-[#15407A]"
              }`}
            >
              {highContrast ? "Desativar Alto Contraste" : "Ativar Alto Contraste"}
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#C8D5E8] bg-[#FAFBFD] p-4">
            <div className="flex items-start gap-2.5">
              <Type size={18} className="text-[#1B4F8A] mt-0.5 shrink-0" aria-hidden="true" />
              <div>
                <p className="text-sm font-bold text-[#1A2332]">
                  Tamanho da Fonte:{" "}
                  <span className="font-mono text-[#1B4F8A]">{fontPercent}%</span>
                </p>
                <p className="text-xs text-[#4A5568]">
                  Ajuste entre 80% e 140% mantendo responsividade sem sobreposição.
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onChangeFont(-10)}
                disabled={fontPercent <= 80}
                aria-label="Diminuir tamanho da fonte"
                className="min-w-[44px] min-h-[44px] px-3 rounded-lg border-2 border-[#C8D5E8] bg-white text-sm font-bold text-[#1A2332] hover:bg-[#EEF2F7] disabled:opacity-50"
              >
                A−
              </button>
              <button
                type="button"
                onClick={onResetFont}
                aria-label="Restaurar tamanho padrão da fonte"
                className="min-h-[44px] px-3 rounded-lg border-2 border-[#C8D5E8] bg-white text-xs font-bold text-[#1A2332] hover:bg-[#EEF2F7] inline-flex items-center gap-1"
              >
                <RotateCcw size={13} aria-hidden="true" /> 100%
              </button>
              <button
                type="button"
                onClick={() => onChangeFont(10)}
                disabled={fontPercent >= 140}
                aria-label="Aumentar tamanho da fonte"
                className="min-w-[44px] min-h-[44px] px-3 rounded-lg border-2 border-[#C8D5E8] bg-white text-sm font-bold text-[#1A2332] hover:bg-[#EEF2F7] disabled:opacity-50"
              >
                A+
              </button>
            </div>
          </div>
        </section>

        {/* Navegação por Teclado e Recursos */}
        <section className="rounded-xl border border-[#C8D5E8] bg-[#FAFBFD] p-4 space-y-2.5">
          <h3 className="text-xs font-bold uppercase tracking-wider text-[#1A2332] flex items-center gap-1.5">
            <Keyboard size={15} className="text-[#1B4F8A]" aria-hidden="true" />
            Atalhos e Recursos Inclusivos Ativos
          </h3>
          <ul className="space-y-1.5 text-xs text-[#374151]">
            <li className="flex items-start gap-2">
              <Check size={14} className="text-[#1B6B3A] mt-0.5 shrink-0" aria-hidden="true" />
              <span>
                <strong>Tab / Shift+Tab:</strong> Navega pelos links de salto (Ir para conteúdo, menu e rodapé), pictogramas PCD e todos os controles.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <Check size={14} className="text-[#1B6B3A] mt-0.5 shrink-0" aria-hidden="true" />
              <span>
                <strong>Esc:</strong> Fecha modais, gaveta mobile e tooltips focados de pictogramas PCD.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <Check size={14} className="text-[#1B6B3A] mt-0.5 shrink-0" aria-hidden="true" />
              <span>
                <strong>Pictogramas Oficiais PCD:</strong> 10 símbolos padronizados com placa contrastada e rótulo único para leitores de tela.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <Check size={14} className="text-[#1B6B3A] mt-0.5 shrink-0" aria-hidden="true" />
              <span>
                <strong>Respeito a Preferências do SO:</strong> Detecção automática de <code>prefers-contrast: more</code> e <code>prefers-reduced-motion</code>.
              </span>
            </li>
          </ul>
        </section>

        <div className="flex justify-end pt-1">
          <button
            type="button"
            onClick={onClose}
            className="min-h-[44px] px-5 py-2 rounded-lg bg-[#1B4F8A] text-white text-sm font-bold hover:bg-[#15407A] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] focus:ring-offset-1"
          >
            Concluir
          </button>
        </div>
      </div>
    </div>
  );
}
