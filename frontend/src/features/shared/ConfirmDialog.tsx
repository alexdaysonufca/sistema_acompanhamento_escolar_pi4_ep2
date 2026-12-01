import React, { useEffect, useId, useRef } from "react";
import { AlertTriangle, X } from "lucide-react";
import { useFocusTrap } from "./useFocusTrap";

export interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  destructive?: boolean;
  loading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Confirmar",
  cancelLabel = "Cancelar",
  destructive = false,
  loading = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const titleId = useId();
  const descId = useId();
  const cancelBtnRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  useFocusTrap(dialogRef, open); // A11Y-01

  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    cancelBtnRef.current?.focus();

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !loading) {
        e.preventDefault();
        onCancel();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      prev?.focus?.();
    };
  }, [open, loading, onCancel]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 p-4"
      onClick={(e) => {
        if (e.target === e.currentTarget && !loading) onCancel();
      }}
    >
      <div
        ref={dialogRef}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className="w-full max-w-md rounded-xl border-2 border-[#C8D5E8] bg-white p-6 shadow-2xl space-y-4"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span
              aria-hidden="true"
              className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${
                destructive ? "bg-[#FEE2E2] text-[#C0392B]" : "bg-[#E6F0FA] text-[#1B4F8A]"
              }`}
            >
              <AlertTriangle size={18} />
            </span>
            <h2 id={titleId} className="text-base font-bold text-[#1A2332]">
              {title}
            </h2>
          </div>
          <button
            type="button"
            onClick={onCancel}
            disabled={loading}
            aria-label="Fechar caixa de confirmação"
            className="min-w-[36px] min-h-[36px] inline-flex items-center justify-center rounded-lg text-[#4A5568] hover:bg-[#EEF2F7] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A]"
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <p id={descId} className="text-sm text-[#374151] leading-relaxed">
          {description}
        </p>

        <div className="flex flex-wrap justify-end gap-2 pt-2">
          <button
            ref={cancelBtnRef}
            type="button"
            disabled={loading}
            onClick={onCancel}
            className="min-h-[44px] px-4 py-2 rounded-lg border-2 border-[#C8D5E8] bg-white text-sm font-semibold text-[#1A2332] hover:bg-[#EEF2F7] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A]"
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={onConfirm}
            className={`min-h-[44px] px-4 py-2 rounded-lg border-2 text-sm font-bold text-white focus:outline-none focus:ring-2 focus:ring-offset-1 ${
              destructive
                ? "bg-[#C0392B] border-[#C0392B] hover:bg-[#991B1B] focus:ring-[#C0392B]"
                : "bg-[#1B4F8A] border-[#1B4F8A] hover:bg-[#15407A] focus:ring-[#1B4F8A]"
            }`}
          >
            {loading ? "Processando..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
