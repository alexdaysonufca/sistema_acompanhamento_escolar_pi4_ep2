/**
 * Utilitários centralizados de formatação pt-BR e máscaras visuais do TrAcEs (FE-14 / FE-23 / FE-33).
 */

export function formatGradePtBr(value: number | null | undefined, decimals: number = 1): string {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "—";
  }
  return Number(value).toFixed(decimals).replace(".", ",");
}

export function formatPercentPtBr(value: number | null | undefined, decimals?: number): string {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "—";
  }
  const num = Number(value);
  const resolvedDecimals = decimals !== undefined ? decimals : Number.isInteger(num) ? 0 : 1;
  return `${num.toFixed(resolvedDecimals).replace(".", ",")}%`;
}

export function formatDatePtBr(iso: string | null | undefined): string {
  if (!iso) return "—";
  const clean = String(iso).trim();
  const dateMatch = clean.match(/^(\d{4})-(\d{2})-(\d{2})(?:[T\s](\d{2}:\d{2}))?/);
  if (!dateMatch) return clean;
  const [, yyyy, mm, dd, time] = dateMatch;
  return time ? `${dd}/${mm}/${yyyy} ${time}` : `${dd}/${mm}/${yyyy}`;
}

const SHIFT_LABELS: Record<string, string> = {
  MANHA: "Manhã",
  TARDE: "Tarde",
  NOITE: "Noite",
  INTEGRAL: "Integral",
  VESPERTINO: "Vespertino",
  MATUTINO: "Matutino",
  NOTURNO: "Noturno",
};

export function formatShiftPtBr(shift: string | null | undefined): string {
  if (!shift) return "Não informado";
  const key = String(shift).trim().toUpperCase();
  return SHIFT_LABELS[key] || shift;
}

const ASSESSMENT_TYPE_LABELS: Record<string, string> = {
  PROVA: "Prova",
  TRABALHO: "Trabalho",
  ATIVIDADE: "Atividade",
  SEMINARIO: "Seminário",
  PARTICIPACAO: "Participação",
  SIMULADO: "Simulado",
  EXERCICIO: "Exercício",
  PROJETO: "Projeto",
  PESQUISA: "Pesquisa",
  RECUPERACAO: "Recuperação",
};

export function formatAssessmentTypePtBr(type: string | null | undefined): string {
  if (!type) return "Avaliação";
  const key = String(type).trim().toUpperCase();
  return ASSESSMENT_TYPE_LABELS[key] || type;
}

export function formatCpfMask(value: string): string {
  const digits = String(value || "").replace(/\D/g, "").slice(0, 11);
  if (digits.length <= 3) return digits;
  if (digits.length <= 6) return `${digits.slice(0, 3)}.${digits.slice(3)}`;
  if (digits.length <= 9) return `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6)}`;
  return `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6, 9)}-${digits.slice(9)}`;
}

export function formatPhoneBrMask(value: string): string {
  const digits = String(value || "").replace(/\D/g, "").slice(0, 11);
  if (digits.length === 0) return "";
  if (digits.length <= 2) return `(${digits}`;
  if (digits.length <= 6) return `(${digits.slice(0, 2)}) ${digits.slice(2)}`;
  if (digits.length <= 10) {
    return `(${digits.slice(0, 2)}) ${digits.slice(2, 6)}-${digits.slice(6)}`;
  }
  return `(${digits.slice(0, 2)}) ${digits.slice(2, 7)}-${digits.slice(7)}`;
}

export function formatCepMask(value: string): string {
  const digits = String(value || "").replace(/\D/g, "").slice(0, 8);
  if (digits.length <= 5) return digits;
  return `${digits.slice(0, 5)}-${digits.slice(5)}`;
}

export function isValidCpfDigits(cpf: string): boolean {
  const digits = String(cpf || "").replace(/\D/g, "");
  if (digits.length !== 11) return false;
  if (/^(\d)\1{10}$/.test(digits)) return false;

  let sum = 0;
  for (let i = 0; i < 9; i++) {
    sum += Number(digits[i]) * (10 - i);
  }
  let check1 = (sum * 10) % 11;
  if (check1 === 10) check1 = 0;
  if (check1 !== Number(digits[9])) return false;

  sum = 0;
  for (let i = 0; i < 10; i++) {
    sum += Number(digits[i]) * (11 - i);
  }
  let check2 = (sum * 10) % 11;
  if (check2 === 10) check2 = 0;
  return check2 === Number(digits[10]);
}

export function isValidPhoneBr(phone: string): boolean {
  const digits = String(phone || "").replace(/\D/g, "");
  if (digits.length !== 10 && digits.length !== 11) return false;
  if (/^(\d)\1+$/.test(digits)) return false;
  const ddd = Number(digits.slice(0, 2));
  if (ddd < 11 || ddd > 99) return false;
  if (digits.length === 11 && digits[2] !== "9") return false;
  return true;
}

export function isValidEmailFormat(email: string): boolean {
  const clean = String(email || "").trim();
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(clean);
}

const EDUCATION_LEVEL_LABELS: Record<string, string> = {
  INFANTIL: "Educação Infantil",
  FUNDAMENTAL_I: "Fundamental I",
  FUNDAMENTAL_II: "Fundamental II",
  MEDIO: "Ensino Médio",
  EJA: "EJA",
};

export function formatEducationLevelPtBr(level: string | null | undefined): string {
  if (!level) return "";
  const key = String(level).trim().toUpperCase();
  return EDUCATION_LEVEL_LABELS[key] || level;
}

export function formatClassroomLabelPtBr(rawLabel: string | null | undefined): string {
  if (!rawLabel) return "Sem enturmação ativa";
  return String(rawLabel)
    .replace(/\bMANHA\b/g, "Manhã")
    .replace(/\bManha\b/g, "Manhã")
    .replace(/\bTARDE\b/g, "Tarde")
    .replace(/\bNOITE\b/g, "Noite")
    .replace(/\bINTEGRAL\b/g, "Integral")
    .replace(/\bFUNDAMENTAL_I\b/g, "Fundamental I")
    .replace(/\bFUNDAMENTAL_II\b/g, "Fundamental II")
    .replace(/\bINFANTIL\b/g, "Educação Infantil")
    .replace(/\bMEDIO\b/g, "Ensino Médio");
}

export function formatClassroomOptionPtBr(c: {
  name?: string;
  year?: string;
  identifier?: string;
  shift?: string;
  education_level?: string;
}): string {
  const baseName =
    c.year && c.identifier
      ? `${c.year} ${c.identifier}`
      : formatClassroomLabelPtBr(c.name || "");
  const shiftLabel = c.shift ? formatShiftPtBr(c.shift) : "";
  const levelLabel = c.education_level ? formatEducationLevelPtBr(c.education_level) : "";
  if (c.year && c.identifier) {
    const details = [shiftLabel, levelLabel].filter(Boolean).join(" · ");
    return details ? `${baseName} — ${details}` : baseName;
  }
  return levelLabel ? `${baseName} · ${levelLabel}` : baseName;
}

const EMERGENCY_REL_LABELS: Record<string, string> = {
  PAI: "Pai",
  MAE: "Mãe",
  AVO: "Avô / Avó",
  IRMAO_IRMA: "Irmão / Irmã",
  TIO_TIA: "Tio / Tia",
  RESPONSAVEL_LEGAL: "Responsável Legal",
  OUTRO: "Outro",
};

export function formatEmergencyRelationshipPtBr(rel: string | null | undefined): string {
  if (!rel) return "Não informado";
  const key = String(rel).trim().toUpperCase();
  return EMERGENCY_REL_LABELS[key] || rel;
}

export const MONTHS_PT_BR: { num: number; name: string }[] = [
  { num: 1, name: "Janeiro" },
  { num: 2, name: "Fevereiro" },
  { num: 3, name: "Março" },
  { num: 4, name: "Abril" },
  { num: 5, name: "Maio" },
  { num: 6, name: "Junho" },
  { num: 7, name: "Julho" },
  { num: 8, name: "Agosto" },
  { num: 9, name: "Setembro" },
  { num: 10, name: "Outubro" },
  { num: 11, name: "Novembro" },
  { num: 12, name: "Dezembro" },
];
