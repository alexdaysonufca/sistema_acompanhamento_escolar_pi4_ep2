import React, { useId, useState } from "react";
import { DisabilityCategory, DisabilityEntry } from "../../types/api";
import { DISABILITY_LABELS, HEARING_LABELS, VISUAL_LABELS } from "./formatLabels";
import { resolvePcdPictogramAsset } from "./pcdPictogramAssets";

export function formatDisabilityDescription(entry: DisabilityEntry): string {
  const baseLabel = DISABILITY_LABELS[entry.category] || entry.category;
  const subLabel = entry.suboption
    ? VISUAL_LABELS[entry.suboption] || HEARING_LABELS[entry.suboption] || entry.suboption
    : "";
  const extra = entry.details?.trim() || "";

  if (subLabel && extra) {
    return `${baseLabel} (${subLabel} — ${extra})`;
  }
  if (subLabel) {
    return `${baseLabel}: ${subLabel}`;
  }
  if (extra) {
    return `${baseLabel} (${extra})`;
  }
  return baseLabel;
}

// FE-13: sem siglas desconhecidas ("DV", "DA"): palavra curta no selo e rótulo completo na dica
interface BadgeStyle {
  bgClass: string;
  borderClass: string;
  textClass: string;
  shortTag: string;
}

const CATEGORY_STYLES: Record<DisabilityCategory, BadgeStyle> = {
  FISICA: {
    bgClass: "bg-[#E6F0FA]",
    borderClass: "border-[#1B4F8A]",
    textClass: "text-[#0F3B6C]",
    shortTag: "Física",
  },
  VISUAL: {
    bgClass: "bg-[#FEF3C7]",
    borderClass: "border-[#92400E]",
    textClass: "text-[#78350F]",
    shortTag: "Visual",
  },
  SURDEZ: {
    bgClass: "bg-[#E0F2FE]",
    borderClass: "border-[#0369A1]",
    textClass: "text-[#0C4A6E]",
    shortTag: "Auditiva",
  },
  INTELECTUAL: {
    bgClass: "bg-[#F3E8FF]",
    borderClass: "border-[#6B21A8]",
    textClass: "text-[#581C87]",
    shortTag: "Intelectual",
  },
  TEA: {
    bgClass: "bg-[#DCFCE7]",
    borderClass: "border-[#166534]",
    textClass: "text-[#14532D]",
    shortTag: "TEA",
  },
  SUPERDOTACAO: {
    bgClass: "bg-[#FFF7ED]",
    borderClass: "border-[#9A3412]",
    textClass: "text-[#7C2D12]",
    shortTag: "Altas habilidades",
  },
  SURDOCEGUEIRA: {
    bgClass: "bg-[#FCE7F3]",
    borderClass: "border-[#9D174D]",
    textClass: "text-[#831843]",
    shortTag: "Surdocegueira",
  },
  DEFICIENCIA_MULTIPLA: {
    bgClass: "bg-[#EEF2FF]",
    borderClass: "border-[#3730A3]",
    textClass: "text-[#312E81]",
    shortTag: "Múltipla",
  },
  OUTRAS: {
    bgClass: "bg-[#F1F5F9]",
    borderClass: "border-[#334155]",
    textClass: "text-[#0F172A]",
    shortTag: "Outra",
  },
};

export interface DisabilityPictogramIconProps {
  entry: DisabilityEntry;
  size?: "sm" | "md";
  highContrast?: boolean;
  showLabel?: boolean;
}

export function DisabilityPictogramIcon({
  entry,
  size = "sm",
  highContrast = false,
  showLabel = false,
}: DisabilityPictogramIconProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const tooltipId = useId();

  const description = formatDisabilityDescription(entry);
  const styleMeta = CATEGORY_STYLES[entry.category] || CATEGORY_STYLES.OUTRAS;
  const asset = resolvePcdPictogramAsset(entry);
  const fullTitle = `${description} — ${asset.standardLabel}`;
  const iconPx = size === "md" ? 22 : 18;
  const tooltipVisible = isOpen && !dismissed;

  const handleOpen = () => {
    setDismissed(false);
    setIsOpen(true);
  };

  const handleClose = () => {
    setIsOpen(false);
    setDismissed(false);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLSpanElement>) => {
    if (e.key === "Escape") {
      e.stopPropagation();
      setDismissed(true);
      setIsOpen(false);
    }
  };

  return (
    <span
      role="img"
      tabIndex={0}
      aria-label={description}
      aria-describedby={tooltipVisible ? tooltipId : undefined}
      title={fullTitle}
      data-testid={`disability-pictogram-${entry.category}`}
      data-disability-category={entry.category}
      data-pictogram-asset={asset.assetKey}
      data-tooltip-open={tooltipVisible ? "true" : "false"}
      onMouseEnter={handleOpen}
      onMouseLeave={handleClose}
      onFocus={handleOpen}
      onBlur={handleClose}
      onKeyDown={handleKeyDown}
      className={`group relative inline-flex items-center gap-1.5 rounded-md border px-1.5 py-0.5 align-middle cursor-help focus:outline-none focus:ring-2 focus:ring-offset-1 ${
        highContrast
          ? "bg-black border-yellow-300 text-yellow-200 focus:ring-yellow-300"
          : `${styleMeta.bgClass} ${styleMeta.borderClass} ${styleMeta.textClass} focus:ring-[#1B4F8A]`
      }`}
    >
      <span
        aria-hidden="true"
        className={`pcd-contrast-plate inline-flex items-center justify-center rounded bg-white p-[1px] shrink-0 border ${
          highContrast ? "border-yellow-300" : "border-[#CBD5E1]"
        }`}
      >
        <img
          src={asset.src}
          alt=""
          aria-hidden="true"
          width={iconPx}
          height={iconPx}
          loading="lazy"
          decoding="async"
          className="block rounded-[2px] object-contain"
          style={{ width: iconPx, height: iconPx }}
        />
      </span>
      {showLabel ? (
        <span aria-hidden="true" className="text-[11px] font-bold leading-tight">
          {description}
        </span>
      ) : (
        <span aria-hidden="true" className="text-xs font-extrabold leading-none tracking-tight">
          {styleMeta.shortTag}
        </span>
      )}
      <span
        id={tooltipId}
        role="tooltip"
        aria-hidden={!tooltipVisible}
        className={`pointer-events-none transition-opacity absolute left-1/2 -translate-x-1/2 bottom-full mb-1.5 z-50 w-max max-w-[260px] rounded-lg px-2.5 py-1.5 text-[11px] font-semibold shadow-lg text-center ${
          highContrast
            ? "bg-black text-yellow-200 border-2 border-yellow-300"
            : "bg-[#1A2332] text-white"
        } ${
          tooltipVisible
            ? "visible opacity-100"
            : dismissed
              ? "invisible opacity-0"
              : "invisible opacity-0 group-hover:visible group-hover:opacity-100 group-focus-within:visible group-focus-within:opacity-100"
        }`}
      >
        {description}
      </span>
    </span>
  );
}

export interface DisabilityPictogramsProps {
  disabilities?: DisabilityEntry[] | null;
  studentName?: string;
  size?: "sm" | "md";
  highContrast?: boolean;
  showInlineLegend?: boolean;
  className?: string;
}

function expandCombinedDisabilities(disabilities: DisabilityEntry[]): DisabilityEntry[] {
  const hasVisual = disabilities.some((d) => d.category === "VISUAL");
  const hasSurdez = disabilities.some((d) => d.category === "SURDEZ");
  const hasSurdocegueira = disabilities.some((d) => d.category === "SURDOCEGUEIRA");

  if (hasVisual && hasSurdez && !hasSurdocegueira && disabilities.length === 2) {
    return [
      ...disabilities,
      {
        category: "SURDOCEGUEIRA",
        details: "Combinação Visual e Auditiva",
      },
    ];
  }
  return disabilities;
}

export function DisabilityPictograms({
  disabilities,
  studentName,
  size = "sm",
  highContrast = false,
  showInlineLegend = false,
  className = "",
}: DisabilityPictogramsProps) {
  if (!disabilities || disabilities.length === 0) {
    return null;
  }

  const displayList = expandCombinedDisabilities(disabilities);

  return (
    <span
      className={`inline-flex flex-wrap items-center gap-1 align-middle ${className}`}
      aria-label={
        studentName
          ? `Indicadores internacionais de acessibilidade de ${studentName}`
          : "Indicadores internacionais de condição de deficiência"
      }
    >
      {displayList.map((entry, idx) => (
        <DisabilityPictogramIcon
          key={`${entry.category}-${entry.suboption || idx}-${idx}`}
          entry={entry}
          size={size}
          highContrast={highContrast}
          showLabel={showInlineLegend}
        />
      ))}
    </span>
  );
}
