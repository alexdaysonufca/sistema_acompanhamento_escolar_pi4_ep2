import React, { Suspense, lazy, useState, useEffect, useRef } from "react";
import {
  Bell, User, ChevronDown, X, AlertTriangle, CheckCircle,
  FileText, BookOpen, Calendar, MessageSquare, Settings, HelpCircle,
  Printer, Download, Mail, ArrowLeft, Info, Eye, Check, Plus, Edit,
  ChevronLeft, ChevronRight, ChevronUp, Accessibility, Lock, Menu, RefreshCw, GraduationCap,
  Tag, Clock, Send, Megaphone, Trash2, CheckSquare, Sliders, CalendarDays,
  Code, ExternalLink, Users, Briefcase, Building2, Copy, Search, LogOut
} from "lucide-react";
import { getAuthToken, getAuthUser, onSessionExpired, tracesApi } from "../services/api";
import { LoginScreen } from "../features/auth/LoginScreen";
import { DisabilityPictograms } from "../features/shared/DisabilityPictograms";
import { AccessibilityModal } from "../features/shared/AccessibilityModal";
import { ConfirmDialog } from "../features/shared/ConfirmDialog";
import { scrollBelowStickyHeader } from "../features/shared/scrollBelowStickyHeader";
import {
  UnsavedChangesProvider,
  useUnsavedChanges,
  useUnsavedChangesRegistry,
} from "../features/shared/UnsavedChanges";
import {
  formatAssessmentTypePtBr,
  formatDatePtBr,
  formatGradePtBr,
  formatPercentPtBr,
  formatShiftPtBr,
  MONTHS_PT_BR,
} from "../features/shared/formatters";

const MarkdownDocsViewer = lazy(() =>
  import("../features/shared/MarkdownDocsViewer").then((m) => ({
    default: m.MarkdownDocsViewer,
  }))
);

const SecretariaScreen = lazy(() =>
  import("../features/secretaria/SecretariaScreen").then((m) => ({
    default: m.SecretariaScreen,
  }))
);

const RecursosHumanosScreen = lazy(() =>
  import("../features/rh/RecursosHumanosScreen").then((m) => ({
    default: m.RecursosHumanosScreen,
  }))
);

const AEEScreen = lazy(() =>
  import("../features/aee/AEEScreen").then((m) => ({
    default: m.AEEScreen,
  }))
);

const RegenteAEEPortal = lazy(() =>
  import("../features/aee/RegenteAEEPortal").then((m) => ({
    default: m.RegenteAEEPortal,
  }))
);

const ParentAEEPortal = lazy(() =>
  import("../features/aee/ParentAEEPortal").then((m) => ({
    default: m.ParentAEEPortal,
  }))
);
import {
  ParentDependentSummary,
  ReportCardResponse,
  DetailedAssessmentsResponse,
  AttendanceCalendarResponse,
  CalendarDayItem,
  AnnouncementItem,
  UserSession,
  AnnouncementTag,
  CreateAnnouncementPayload,
  UpdateAnnouncementPayload,
  ClassroomScope,
  AssessmentDetailItem,
  ClassScheduleConfig,
  ScheduleException,
} from "../types/api";

// ─── Types ───────────────────────────────────────────────────────────────────

export type Screen =
  | "dashboard"
  | "boletim"
  | "notas"
  | "frequencia"
  | "avisos"
  | "parent_aee"
  | "professor"
  | "professor_notas"
  | "professor_frequencia"
  | "professor_avisos"
  | "professor_aee"
  | "aee"
  | "aee_equipe"
  | "aee_atendimentos"
  | "aee_pei"
  | "aee_chamados"
  | "secretaria"
  | "secretaria_novo"
  | "rh"
  | "rh_novo"
  | "swagger_api"
  | "integrantes"
  | "sobre"
  | "docs_md";

export type Role = "PARENT" | "STUDENT" | "TEACHER" | "AEE" | "SECRETARIA" | "RH" | "DEVELOPER";

const screenTitles: Record<Screen, string> = {
  dashboard: "Painel Principal — TrAcEs",
  boletim: "Boletim Escolar — TrAcEs",
  notas: "Notas Detalhadas — TrAcEs",
  frequencia: "Frequência e Calendário — TrAcEs",
  avisos: "Avisos e Comunicados — TrAcEs",
  parent_aee: "Atendimento Especializado (AEE) — TrAcEs",
  professor: "Área do Docente — Notas — TrAcEs",
  professor_notas: "Área do Docente — Notas — TrAcEs",
  professor_frequencia: "Área do Docente — Frequência — TrAcEs",
  professor_avisos: "Área do Docente — Avisos — TrAcEs",
  professor_aee: "Área do Docente — AEE — TrAcEs",
  aee: "AEE — Estudantes — TrAcEs",
  aee_equipe: "AEE — Equipe e Agenda — TrAcEs",
  aee_atendimentos: "AEE — Atendimentos e Relatórios — TrAcEs",
  aee_pei: "AEE — PEI e Relatório Anual — TrAcEs",
  aee_chamados: "AEE — Chamados e Materiais — TrAcEs",
  secretaria: "Secretaria Escolar — Listagem — TrAcEs",
  secretaria_novo: "Secretaria Escolar — Novo Cadastro — TrAcEs",
  rh: "Recursos Humanos — Listagem — TrAcEs",
  rh_novo: "Recursos Humanos — Novo Cadastro — TrAcEs",
  swagger_api: "Documentação da API RESTful (Swagger UI) — TrAcEs",
  integrantes: "Integrantes da Equipe — TrAcEs",
  sobre: "Sobre o Projeto — TrAcEs",
  docs_md: "Documentação Técnica — TrAcEs",
};

const ROLE_TO_SLUG: Record<Role, string> = {
  PARENT: "pais",
  STUDENT: "estudante",
  TEACHER: "docente",
  AEE: "aee",
  SECRETARIA: "secretaria",
  RH: "rh",
  DEVELOPER: "dev",
};

const SLUG_TO_ROLE: Record<string, Role> = {
  pais: "PARENT",
  estudante: "STUDENT",
  docente: "TEACHER",
  aee: "AEE",
  secretaria: "SECRETARIA",
  rh: "RH",
  dev: "DEVELOPER",
};

/** Perfil do token (API) → perfil da interface. */
const ROLE_FROM_BACKEND: Record<string, Role> = {
  PARENT: "PARENT",
  STUDENT: "STUDENT",
  TEACHER: "TEACHER",
  AEE: "AEE",
  SECRETARY: "SECRETARIA",
  HR: "RH",
  DEV: "DEVELOPER",
};

/** Sessão salva no navegador (token + usuário), se houver. */
function readStoredSession(): UserSession | null {
  const token = getAuthToken();
  const user = getAuthUser();
  return token && user && ROLE_FROM_BACKEND[user.role] ? (user as UserSession) : null;
}

const LOGIN_HASH = "#/entrar";

function getHomeScreenForRole(role: Role): Screen {
  switch (role) {
    case "TEACHER":
      return "professor_notas";
    case "AEE":
      return "aee";
    case "SECRETARIA":
      return "secretaria";
    case "RH":
      return "rh";
    case "DEVELOPER":
      return "swagger_api";
    case "STUDENT":
    case "PARENT":
    default:
      return "dashboard";
  }
}

function isScreenAllowedForRole(role: Role, screen: Screen): boolean {
  if (screen === "sobre" || screen === "integrantes") return true;
  if (role === "PARENT" || role === "STUDENT") {
    return ["dashboard", "boletim", "notas", "frequencia", "avisos", "parent_aee"].includes(screen);
  }
  if (role === "TEACHER") {
    return [
      "professor",
      "professor_notas",
      "professor_frequencia",
      "professor_avisos",
      "professor_aee",
    ].includes(screen);
  }
  if (role === "AEE") {
    return ["aee", "aee_equipe", "aee_atendimentos", "aee_pei", "aee_chamados"].includes(screen);
  }
  if (role === "SECRETARIA") return screen === "secretaria" || screen === "secretaria_novo";
  if (role === "RH") return screen === "rh" || screen === "rh_novo";
  if (role === "DEVELOPER") {
    return ["swagger_api", "docs_md", "integrantes", "sobre"].includes(screen);
  }
  return false;
}

function parseRouteFromHash(): { role: Role; screen: Screen } {
  if (typeof window === "undefined") {
    return { role: "PARENT", screen: "dashboard" };
  }
  const raw = window.location.hash.replace(/^#\/?/, "").trim();
  if (!raw) {
    return { role: "PARENT", screen: "dashboard" };
  }
  const [roleSlug, screenSlug] = raw.split("/");
  const role = SLUG_TO_ROLE[(roleSlug || "").toLowerCase()] || "PARENT";
  const candidate = (screenSlug || "") as Screen;
  const screen =
    candidate && candidate in screenTitles && isScreenAllowedForRole(role, candidate)
      ? candidate
      : getHomeScreenForRole(role);
  return { role, screen };
}

function buildHashForRoute(role: Role, screen: Screen): string {
  return `#/${ROLE_TO_SLUG[role]}/${screen}`;
}

// ─── Shared Layout: AccessibilityBar ─────────────────────────────────────────

const FONT_MIN = 80;
const FONT_MAX = 140;

/**
 * A11Y-06: as etiquetas de aviso usam a cor cadastrada; no texto, a mesma cor escurecida
 * (mistura com preto) garante contraste ≥ 4,5:1 sobre o fundo claro da etiqueta.
 */
/** FE-20: "João Silva Oliveira" → "João S. Oliveira" (etiquetas compactas). */
function shortPersonName(name?: string | null): string {
  const parts = (name || "").trim().split(/\s+/).filter(Boolean);
  if (parts.length <= 2) return parts.join(" ");
  return [parts[0], ...parts.slice(1, -1).map((p) => `${p[0]}.`), parts[parts.length - 1]].join(" ");
}

function readableTagColor(hex: string, amount = 0.45): string {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex || "");
  if (!m) return "#1A2332";
  const n = parseInt(m[1], 16);
  const ch = (shift: number) => Math.round(((n >> shift) & 255) * (1 - amount));
  return `#${[ch(16), ch(8), ch(0)].map((v) => v.toString(16).padStart(2, "0")).join("")}`;
}

function readA11yPref(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeA11yPref(key: string, value: string) {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    /* navegação privada ou armazenamento bloqueado: a preferência vale só nesta visita */
  }
}

function AccessibilityBar({
  highContrast,
  fontPercent,
  onToggleContrast,
  onChangeFont,
  onResetFont,
  onOpenAccessibilityModal,
}: {
  highContrast: boolean;
  fontPercent: number;
  onToggleContrast: () => void;
  onChangeFont: (delta: number) => void;
  onResetFont: () => void;
  onOpenAccessibilityModal: () => void;
}) {
  // A11Y-04: alvo mínimo de 24 px (44 px no celular)
  const baseClasses =
    "inline-flex items-center min-h-[44px] sm:min-h-[24px] px-2 py-0.5 rounded text-xs font-medium focus:outline-none focus:bg-yellow-400 focus:text-black focus:font-bold focus:ring-2 focus:ring-black focus:shadow-md hover:underline transition-all whitespace-nowrap";

  const handleSkipTo = (e: React.MouseEvent<HTMLAnchorElement>, targetId: string) => {
    e.preventDefault();
    const target = document.getElementById(targetId);
    if (target) {
      target.focus({ preventScroll: true });
      scrollBelowStickyHeader(target, "smooth");
    }
  };

  return (
    <div
      role="navigation"
      aria-label="Barra de acessibilidade"
      className={`w-full ${
        highContrast
          ? "bg-black text-yellow-300 border-b border-yellow-500/40"
          : "bg-[#1A2332] text-white"
      }`}
    >
      <div className="max-w-6xl mx-auto flex items-center justify-between px-3 sm:px-6 py-1 text-xs font-medium flex-wrap gap-y-1">
        <div className="flex items-center gap-0.5 sm:gap-1 flex-wrap">
          <a
            href="#main-content"
            onClick={(e) => handleSkipTo(e, "main-content")}
            className={baseClasses}
          >
            Ir para conteúdo
          </a>
          <Sep />
          <a
            href="#main-nav"
            onClick={(e) => handleSkipTo(e, "main-nav")}
            className={baseClasses}
          >
            Ir para menu
          </a>
          <Sep />
          <a
            href="#footer"
            onClick={(e) => handleSkipTo(e, "footer")}
            className={baseClasses}
          >
            Ir para rodapé
          </a>
        </div>

        <div className="flex items-center gap-0.5 sm:gap-1 flex-wrap">
          <button
            type="button"
            onClick={onToggleContrast}
            aria-pressed={highContrast}
            className={baseClasses}
          >
            Alto contraste
          </button>
          <Sep />
          <button
            type="button"
            onClick={() => onChangeFont(10)}
            aria-disabled={fontPercent >= FONT_MAX}
            aria-label={
              fontPercent >= FONT_MAX
                ? `Aumentar tamanho da fonte — máximo atingido (${FONT_MAX}%)`
                : `Aumentar tamanho da fonte (atual ${fontPercent}%)`
            }
            title={fontPercent >= FONT_MAX ? "Tamanho máximo" : undefined}
            className={`${baseClasses} ${fontPercent >= FONT_MAX ? "opacity-60 cursor-not-allowed" : ""}`}
          >
            A+{fontPercent >= FONT_MAX && <span className="ml-1">(máximo)</span>}
          </button>
          <button
            type="button"
            onClick={() => onChangeFont(-10)}
            aria-disabled={fontPercent <= FONT_MIN}
            aria-label={
              fontPercent <= FONT_MIN
                ? `Diminuir tamanho da fonte — mínimo atingido (${FONT_MIN}%)`
                : `Diminuir tamanho da fonte (atual ${fontPercent}%)`
            }
            title={fontPercent <= FONT_MIN ? "Tamanho mínimo" : undefined}
            className={`${baseClasses} ${fontPercent <= FONT_MIN ? "opacity-60 cursor-not-allowed" : ""}`}
          >
            A−{fontPercent <= FONT_MIN && <span className="ml-1">(mínimo)</span>}
          </button>
          <button
            type="button"
            onClick={onResetFont}
            aria-label="Restaurar tamanho padrão da fonte (100%)"
            className={baseClasses}
          >
            A ({fontPercent}%)
          </button>
          <span aria-hidden className="opacity-30 px-0.5 hidden sm:inline">
            |
          </span>
          <button
            type="button"
            onClick={onOpenAccessibilityModal}
            aria-label="Abrir central de acessibilidade"
            className={`${baseClasses} items-center gap-1 hidden sm:inline-flex`}
          >
            <Accessibility size={13} aria-hidden />
            Acessibilidade
          </button>
        </div>
      </div>
    </div>
  );
}

function Sep() {
  return <span aria-hidden className="opacity-30 px-0.5">|</span>;
}

// ─── Shared Layout: Header ───────────────────────────────────────────────────

function Header({
  onNavigate,
  currentScreen,
  highContrast,
  activeRole,
  userName,
  onLogout,
  unreadCount,
}: {
  onNavigate: (s: Screen) => void;
  currentScreen: Screen;
  highContrast: boolean;
  activeRole: Role;
  userName: string;
  onLogout: () => void;
  unreadCount: number;
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && mobileMenuOpen) {
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [mobileMenuOpen]);

  const navItems: { key: Screen; label: string }[] =
    activeRole === "TEACHER"
      ? [
          { key: "professor_notas", label: "Notas" },
          { key: "professor_frequencia", label: "Frequência" },
          { key: "professor_avisos", label: "Avisos" },
          { key: "professor_aee", label: "AEE" },
        ]
      : activeRole === "AEE"
      ? [
          { key: "aee", label: "Estudantes" },
          { key: "aee_equipe", label: "Equipe e Agenda" },
          { key: "aee_atendimentos", label: "Atendimentos" },
          { key: "aee_pei", label: "PEI" },
          { key: "aee_chamados", label: "Chamados" },
        ]
      : activeRole === "SECRETARIA" || activeRole === "RH"
      ? // IA-04: uma única tela (listagem com o botão "Novo cadastro"); o cabeçalho não repete estados de tela
        []
      : activeRole === "DEVELOPER"
      ? [
          // IA-04: "Sobre" e "Integrantes" ficam só no rodapé
          { key: "swagger_api", label: "API Swagger" },
          { key: "docs_md", label: "Docs Markdown" },
        ]
      : [
          { key: "dashboard", label: "Início" },
          { key: "boletim", label: "Boletim" },
          { key: "notas", label: "Notas" },
          { key: "frequencia", label: "Frequência" },
          { key: "avisos", label: "Avisos" },
          { key: "parent_aee", label: "AEE" },
        ];

  const isFamilyOrStudent = activeRole === "PARENT" || activeRole === "STUDENT";
  const activeUserLabel = userName;

  return (
    <header
      id="main-nav"
      tabIndex={-1}
      role="banner"
      className={`w-full max-w-full overflow-x-clip outline-none ${
        highContrast
          ? "bg-black border-b-2 border-yellow-400"
          : activeRole === "TEACHER"
          ? "bg-[#0F3B6C]"
          : activeRole === "AEE"
          ? "bg-[#0F4C5C]"
          : activeRole === "SECRETARIA"
          ? "bg-[#1E3A5F]"
          : activeRole === "RH"
          ? "bg-[#2D3561]"
          : activeRole === "DEVELOPER"
          ? "bg-[#064E3B]"
          : activeRole === "STUDENT"
          ? "bg-[#1D4ED8]"
          : "bg-[#1B4F8A]"
      } text-white transition-colors duration-300`}
    >
      <div className="max-w-6xl mx-auto px-3 sm:px-6 py-2.5 flex flex-wrap md:flex-nowrap items-center justify-between gap-2 sm:gap-3">
        {/* Logo */}
        <button
          type="button"
          onClick={() => {
            onNavigate(getHomeScreenForRole(activeRole));
            setMobileMenuOpen(false);
          }}
          className="flex items-center gap-2 sm:gap-2.5 min-w-0 flex-shrink focus:outline-none focus:ring-2 focus:ring-yellow-400 rounded p-1 text-left"
          aria-label="TrAcEs — Trilha de Acompanhamento Estudantil — Ir para o painel inicial"
        >
          <div className="w-9 h-9 rounded-full bg-white flex items-center justify-center flex-shrink-0 shadow-sm overflow-hidden p-0.5">
            <span className="text-[#1B4F8A] font-black text-base font-['Source_Serif_4']">
              Tr
            </span>
          </div>
          <div className="flex flex-col leading-tight min-w-0">
            <span className="font-bold text-base sm:text-lg tracking-tight font-['Source_Serif_4'] flex items-center gap-1.5 whitespace-nowrap">
              TrAcEs
              {activeRole === "STUDENT" && (
                <span className="text-xs bg-[#67E8F9] text-black font-extrabold px-1.5 py-0.5 rounded uppercase">
                  Estudante
                </span>
              )}
              {activeRole === "TEACHER" && (
                <span className="text-xs bg-[#FACC15] text-black font-extrabold px-1.5 py-0.5 rounded uppercase">
                  Docente
                </span>
              )}
              {activeRole === "AEE" && (
                <span className="text-xs bg-[#5EEAD4] text-black font-extrabold px-1.5 py-0.5 rounded uppercase">
                  AEE
                </span>
              )}
              {activeRole === "SECRETARIA" && (
                <span className="text-xs bg-[#7DD3FC] text-black font-extrabold px-1.5 py-0.5 rounded uppercase">
                  Secretaria
                </span>
              )}
              {activeRole === "RH" && (
                <span className="text-xs bg-[#C4B5FD] text-black font-extrabold px-1.5 py-0.5 rounded uppercase">
                  RH
                </span>
              )}
              {activeRole === "DEVELOPER" && (
                <span className="text-xs bg-[#34D399] text-black font-extrabold px-1.5 py-0.5 rounded uppercase">
                  Dev
                </span>
              )}
            </span>
            <span className="text-xs sm:text-xs text-white/90 hidden sm:inline truncate">
              Trilha de Acompanhamento Estudantil
            </span>
          </div>
        </button>

        {/* Navegação Desktop */}
        {navItems.length > 0 && (
        <nav
          aria-label="Navegação principal"
          className="hidden lg:flex items-center gap-1 ml-2 shrink-0"
        >
          {navItems.map(({ key, label }) => (
            <button
              key={key}
              type="button"
              onClick={() => onNavigate(key)}
              aria-current={currentScreen === key ? "page" : undefined}
              className={`px-2.5 py-1.5 rounded text-sm font-medium whitespace-nowrap transition-colors focus:outline-none focus:ring-2 focus:ring-yellow-400 ${
                currentScreen === key
                  ? "bg-white/25 text-white font-bold underline underline-offset-2"
                  : "text-white font-normal hover:bg-white/15 hover:underline"
              }`}
            >
              {label}
            </button>
          ))}
        </nav>
        )}

        {/* Ações Direitas (Sino + Avatar + Hambúrguer) */}
        <div className="flex items-center gap-1.5 sm:gap-2 shrink-0 md:order-3">
          {isFamilyOrStudent && (
            <button
              type="button"
              aria-label={
                unreadCount > 0
                  ? `Notificações — ${unreadCount} ${unreadCount === 1 ? "aviso não lido" : "avisos não lidos"}`
                  : "Notificações — nenhum aviso não lido"
              }
              onClick={() => {
                onNavigate("avisos");
                setMobileMenuOpen(false);
              }}
              className="relative min-w-[44px] min-h-[44px] inline-flex items-center justify-center rounded-full hover:bg-white/10 focus:outline-none focus:ring-2 focus:ring-yellow-400 transition-colors"
            >
              <Bell size={20} aria-hidden />
              {unreadCount > 0 && (
                <span
                  aria-hidden
                  className="absolute top-0.5 right-0.5 min-w-[20px] h-[20px] px-1 bg-[#B42318] rounded-full text-xs font-bold flex items-center justify-center text-white"
                >
                  {unreadCount > 99 ? "99+" : unreadCount}
                </span>
              )}
            </button>
          )}

          {/* Identificação do Usuário Ativo (estática, sem hover enganoso — A11Y-05) */}
          <div className="hidden sm:flex items-center gap-1.5 px-1.5 py-1">
            <div className="w-8 h-8 rounded-full bg-blue-200 flex items-center justify-center overflow-hidden flex-shrink-0">
              <User size={16} className="text-[#1B4F8A]" aria-hidden />
            </div>
            <span className="hidden md:inline text-xs font-medium whitespace-nowrap max-w-[14rem] truncate">
              {activeUserLabel}
            </span>
          </div>

          {/* Encerrar sessão (IA-01) */}
          <button
            type="button"
            onClick={() => {
              setMobileMenuOpen(false);
              onLogout();
            }}
            aria-label={`Sair da conta de ${activeUserLabel}`}
            className="min-w-[44px] min-h-[44px] inline-flex items-center justify-center gap-1.5 px-2.5 rounded-lg bg-white/10 hover:bg-white/20 text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-yellow-400 transition-colors"
          >
            <LogOut size={18} aria-hidden />
            <span className="hidden sm:inline">Sair</span>
          </button>

          {/* Hambúrguer Mobile (área de toque >= 44x44px — FE-01) */}
          {navItems.length > 0 && (
          <button
            type="button"
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            aria-expanded={mobileMenuOpen}
            aria-controls="mobile-menu-drawer"
            aria-label={mobileMenuOpen ? "Fechar menu de navegação" : "Abrir menu de navegação"}
            className="lg:hidden min-w-[44px] min-h-[44px] inline-flex items-center justify-center rounded-lg bg-white/10 hover:bg-white/20 active:bg-white/30 focus:outline-none focus:ring-2 focus:ring-yellow-400 transition-colors"
          >
            {mobileMenuOpen ? <X size={22} aria-hidden /> : <Menu size={22} aria-hidden />}
          </button>
          )}
        </div>

      </div>

      {/* Menu Gaveta Mobile */}
      {mobileMenuOpen && navItems.length > 0 && (
        <div
          id="mobile-menu-drawer"
          role="navigation"
          aria-label="Menu móvel de navegação"
          className={`lg:hidden w-full border-t transition-all duration-300 shadow-inner ${
            highContrast
              ? "bg-black border-yellow-400 text-yellow-300"
              : "bg-[#143B66] border-white/15 text-white"
          }`}
        >
          <div className="max-w-6xl mx-auto px-4 py-3 flex flex-col gap-1.5">
            {navItems.map(({ key, label }) => (
              <button
                key={key}
                type="button"
                onClick={() => {
                  onNavigate(key);
                  setMobileMenuOpen(false);
                }}
                aria-current={currentScreen === key ? "page" : undefined}
                className={`w-full min-h-[44px] text-left px-4 py-2.5 rounded-lg text-sm font-medium transition-all flex items-center justify-between focus:outline-none focus:ring-2 focus:ring-yellow-400 ${
                  currentScreen === key
                    ? "bg-white/25 text-white font-bold border-l-4 border-yellow-400 pl-3"
                    : "hover:bg-white/10 text-white/90"
                }`}
              >
                <span>{label}</span>
                {currentScreen === key && (
                  <Check size={18} className="text-yellow-400" aria-hidden />
                )}
              </button>
            ))}
          </div>
        </div>
      )}
    </header>
  );
}

/** Cabeçalho da tela de entrada: só a marca, sem navegação nem perfil. */
function LoginHeader({ highContrast }: { highContrast: boolean }) {
  return (
    <header
      id="main-nav"
      tabIndex={-1}
      role="banner"
      className={`w-full outline-none ${highContrast ? "bg-black border-b-2 border-yellow-400" : "bg-[#1B4F8A]"} text-white`}
    >
      <div className="max-w-6xl mx-auto px-3 sm:px-6 py-2.5 flex items-center gap-2.5">
        <div className="w-9 h-9 rounded-full bg-white flex items-center justify-center shadow-sm">
          <span className="text-[#1B4F8A] font-black text-base font-['Source_Serif_4']">Tr</span>
        </div>
        <div className="flex flex-col leading-tight">
          <span className="font-bold text-base sm:text-lg tracking-tight font-['Source_Serif_4']">TrAcEs</span>
          <span className="text-xs sm:text-xs text-white/90">Trilha de Acompanhamento Estudantil</span>
        </div>
      </div>
    </header>
  );
}

// ─── Shared UI Primitives ─────────────────────────────────────────────────────

function StatusBadge({
  value,
  compact = false,
  iconOnly = false,
}: {
  value: number | null;
  compact?: boolean;
  iconOnly?: boolean;
}) {
  if (value === null || Number.isNaN(value))
    return (
      <span
        className="text-[#4A5568] text-sm tabular-nums"
        aria-label="Sem nota lançada"
      >
        —
      </span>
    );

  const formatted = formatGradePtBr(value, 1);

  if (value >= 6.0)
    return (
      <span
        className={`inline-flex items-center gap-1 font-semibold ${
          compact ? "text-xs" : "text-sm"
        } text-[#1B6B3A]`}
        aria-label={`Nota ${formatted} — acima da média`}
      >
        <Check size={compact ? 12 : 14} aria-hidden />
        {!iconOnly ? (
          <span className="tabular-nums">{formatted}</span>
        ) : (
          <span className="sr-only">Acima da média</span>
        )}
      </span>
    );

  if (value >= 4.0)
    return (
      <span
        className={`inline-flex items-center gap-1 font-black ${
          compact ? "text-xs" : "text-sm"
        } text-[#8F4300]`}
        aria-label={`Nota ${formatted} — abaixo da média`}
      >
        <AlertTriangle size={compact ? 12 : 14} aria-hidden />
        {!iconOnly ? (
          <span className="tabular-nums">{formatted}</span>
        ) : (
          <span className="sr-only">Abaixo da média</span>
        )}
      </span>
    );

  return (
    <span
      className={`inline-flex items-center gap-1 font-semibold ${
        compact ? "text-xs" : "text-sm"
      } text-[#C0392B]`}
      aria-label={`Nota ${formatted} — muito abaixo da média`}
    >
      <X size={compact ? 12 : 14} aria-hidden />
      {!iconOnly ? (
        <span className="tabular-nums">{formatted}</span>
      ) : (
        <span className="sr-only">Muito abaixo da média</span>
      )}
    </span>
  );
}

function GradeLegend() {
  return (
    <div
      className="flex flex-wrap gap-x-5 gap-y-2 text-xs bg-[#EEF2F7] border border-[#C8D5E8] rounded px-3 py-2"
      role="note"
      aria-label="Legenda das notas: ícone, cor e texto indicam a faixa (a situação final só sai após o 4º bimestre)"
    >
      <span className="flex items-center gap-1.5 text-[#1B6B3A] font-semibold">
        <Check size={13} aria-hidden />
        <span>Acima da média</span>
        <span className="font-normal text-[#374151]">(≥ 6,0)</span>
      </span>
      <span aria-hidden className="text-[#5A6878] self-center">|</span>
      <span className="flex items-center gap-1.5 text-[#7D4E00] font-semibold">
        <AlertTriangle size={13} aria-hidden />
        <span>Abaixo da média</span>
        <span className="font-normal text-[#374151]">(4,0 – 5,9)</span>
      </span>
      <span aria-hidden className="text-[#5A6878] self-center">|</span>
      <span className="flex items-center gap-1.5 text-[#C0392B] font-semibold">
        <X size={13} aria-hidden />
        <span>Muito abaixo da média</span>
        <span className="font-normal text-[#374151]">(&lt; 4,0)</span>
      </span>
    </div>
  );
}

// FE-18: bimestre por extenso na tela ("1º BM" segue como valor interno)
const BIMESTER_LABELS: Record<string, string> = {
  "1º BM": "1º bimestre",
  "2º BM": "2º bimestre",
  "3º BM": "3º bimestre",
  "4º BM": "4º bimestre",
  Consolidado: "Consolidado do ano",
};

function SelectField({
  id,
  label,
  value,
  onChange,
  options,
  optionLabels,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: string[];
  /** Texto exibido para cada valor (o valor interno continua o mesmo). */
  optionLabels?: Record<string, string>;
}) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-xs font-bold text-[#1A2332] uppercase tracking-wide">
        {label}
      </label>
      <div className="relative">
        <select
          id={id}
          name={id}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="w-full appearance-none bg-[#EEF2F7] border-2 border-[#5A6878] rounded-lg px-3 py-2.5 min-h-[44px] pr-8 text-sm text-[#1A2332] font-medium focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] focus:ring-offset-1 cursor-pointer"
        >
          {options.map((o) => (
            <option key={o} value={o}>
              {optionLabels?.[o] ?? o}
            </option>
          ))}
        </select>
        <ChevronDown
          size={14}
          className="absolute right-2.5 top-3 text-[#374151] pointer-events-none"
          aria-hidden
        />
      </div>
    </div>
  );
}

function BackLink({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <nav aria-label="Localização atual" className="mb-4">
      <ol className="flex items-center gap-1 text-sm" role="list">
        <li>
          <button
            onClick={onClick}
            className="inline-flex items-center gap-1.5 text-[#1B4F8A] font-semibold hover:underline focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] rounded"
          >
            <ArrowLeft size={15} aria-hidden /> {label}
          </button>
        </li>
      </ol>
    </nav>
  );
}

function ActionBar({
  onPrimary,
  primaryLabel,
  primaryIcon: PrimaryIcon,
  summaryText,
}: {
  onPrimary: () => void;
  primaryLabel: string;
  primaryIcon: React.ComponentType<{ size?: number | string; "aria-hidden"?: boolean | "true" | "false" }>;
  summaryText?: string;
}) {
  const [feedback, setFeedback] = useState<string | null>(null);

  const handleCopySummary = () => {
    const textToCopy =
      summaryText || `TrAcEs — Relatório Escolar (${document.title}) — ${window.location.href}`;
    navigator.clipboard?.writeText(textToCopy).catch(() => undefined);
    setFeedback("Resumo copiado para a área de transferência.");
    window.setTimeout(() => setFeedback(null), 4000);
  };

  return (
    <section
      aria-label="Ações"
      className="bg-white rounded-xl border border-[#C8D5E8] p-5 shadow-sm print:hidden space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xs font-bold text-[#1A2332] uppercase tracking-widest">Ações</h2>
        <span className="text-[11px] text-[#4A5568]">
          Para salvar em PDF, escolha &ldquo;Salvar como PDF&rdquo; na janela de impressão.
        </span>
      </div>

      {feedback && (
        <div
          role="status"
          aria-live="polite"
          className="rounded-lg border border-[#A8D5B5] bg-[#F0FFF4] px-3 py-2 text-xs font-semibold text-[#1B6B3A] flex items-center gap-2"
        >
          <CheckCircle size={14} aria-hidden="true" />
          <span>{feedback}</span>
        </div>
      )}

      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          onClick={() => window.print()}
          className="inline-flex items-center gap-2 min-h-[44px] px-4 py-2.5 rounded-lg text-sm font-semibold bg-[#EEF2F7] text-[#1A2332] border border-[#C8D5E8] hover:bg-[#D8E2EF] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] focus:ring-offset-2 transition-colors"
        >
          <Printer size={15} aria-hidden />
          Imprimir / Salvar em PDF
        </button>
        <button
          type="button"
          onClick={handleCopySummary}
          className="inline-flex items-center gap-2 min-h-[44px] px-4 py-2.5 rounded-lg text-sm font-semibold bg-[#EEF2F7] text-[#1A2332] border border-[#C8D5E8] hover:bg-[#D8E2EF] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] focus:ring-offset-2 transition-colors"
        >
          <Copy size={15} aria-hidden />
          Copiar Resumo
        </button>
        <button
          type="button"
          onClick={onPrimary}
          className="inline-flex items-center gap-2 min-h-[44px] px-4 py-2.5 rounded-lg text-sm font-semibold bg-[#1B4F8A] text-white hover:bg-[#15407A] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] focus:ring-offset-2 transition-colors"
        >
          <PrimaryIcon size={15} aria-hidden />
          {primaryLabel}
        </button>
      </div>
    </section>
  );
}

// ─── Focus Trap Hook para Modais e Diálogos Acessíveis (WCAG 2.1.2 / 2.4.3) ───

function useModalFocusTrap(
  isOpen: boolean,
  onClose: () => void,
  triggerRef?: React.RefObject<HTMLElement | null>
) {
  const modalRef = useRef<HTMLDivElement>(null);
  const triggerElementRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (isOpen) {
      triggerElementRef.current = (triggerRef?.current || document.activeElement) as HTMLElement | null;

      const timer = setTimeout(() => {
        if (modalRef.current) {
          const focusables = modalRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
          );
          if (focusables.length > 0) {
            focusables[0].focus();
          } else {
            modalRef.current.focus();
          }
        }
      }, 50);

      const handleKeyDown = (e: KeyboardEvent) => {
        if (!modalRef.current) return;

        if (e.key === "Escape") {
          e.preventDefault();
          onClose();
          return;
        }

        if (e.key === "Tab") {
          const focusables = Array.from(
            modalRef.current.querySelectorAll<HTMLElement>(
              'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
            )
          );
          if (focusables.length === 0) {
            e.preventDefault();
            return;
          }
          const first = focusables[0];
          const last = focusables[focusables.length - 1];

          if (e.shiftKey) {
            if (document.activeElement === first) {
              e.preventDefault();
              last.focus();
            }
          } else {
            if (document.activeElement === last) {
              e.preventDefault();
              first.focus();
            }
          }
        }
      };

      window.addEventListener("keydown", handleKeyDown);
      return () => {
        clearTimeout(timer);
        window.removeEventListener("keydown", handleKeyDown);
        if (triggerElementRef.current && typeof triggerElementRef.current.focus === "function") {
          setTimeout(() => {
            triggerElementRef.current?.focus();
          }, 50);
        }
      };
    }
  }, [isOpen, onClose, triggerRef]);

  return modalRef;
}

function DependentSelectField({
  id,
  label = "Selecionar Aluno(a)",
  studentId,
  dependents,
  onSelectStudent,
  disabled = false,
}: {
  id: string;
  label?: string;
  studentId: number;
  dependents: ParentDependentSummary[];
  onSelectStudent: (id: number) => void;
  disabled?: boolean;
}) {
  if (disabled) {
    // FE-06: no perfil Estudante não há seleção — mostra apenas o próprio estudante
    const own = dependents.find((dep) => dep.student_id === studentId);
    return (
      <div className="flex flex-col gap-1">
        <span className="text-xs font-bold text-[#1A2332] uppercase tracking-wide">Estudante</span>
        <p className="min-h-[44px] flex items-center text-sm font-semibold text-[#1A2332]">
          {own ? `${own.name} (${own.classroom})` : "Carregando seus dados..."}
        </p>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-xs font-bold text-[#1A2332] uppercase tracking-wide">
        {label}
      </label>
      <div className="relative">
        <select
          id={id}
          name={id}
          value={studentId}
          disabled={disabled || dependents.length === 0}
          onChange={(e) => onSelectStudent(Number(e.target.value))}
          className="w-full appearance-none bg-[#EEF2F7] border-2 border-[#5A6878] rounded-lg px-3 py-2.5 min-h-[44px] pr-8 text-sm text-[#1A2332] font-medium focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] focus:ring-offset-1 cursor-pointer disabled:opacity-70"
        >
          {dependents.length === 0 ? (
            <option value={studentId}>Carregando estudantes...</option>
          ) : (
            dependents.map((dep) => (
              <option key={dep.student_id} value={dep.student_id}>
                {dep.name} ({dep.classroom})
              </option>
            ))
          )}
        </select>
        <ChevronDown
          size={14}
          className="absolute right-2.5 top-3.5 text-[#374151] pointer-events-none"
          aria-hidden
        />
      </div>
    </div>
  );
}

// ─── Screen 1: Dashboard ──────────────────────────────────────────────────────

function DashboardScreen({
  onNavigate,
  onSelectStudent,
  dependents,
  loading,
  isStudentRole = false,
}: {
  onNavigate: (s: Screen) => void;
  onSelectStudent: (id: number) => void;
  dependents: ParentDependentSummary[];
  loading: boolean;
  isStudentRole?: boolean;
}) {
  const [alertVisible, setAlertVisible] = useState(true);

  const visibleDependents = isStudentRole
    ? dependents.filter((d) => d.student_id === 1).length > 0
      ? dependents.filter((d) => d.student_id === 1)
      : dependents.slice(0, 1)
    : dependents;

  // Alertas 100% dinâmicos a partir dos dados reais retornados pela API (FE-10)
  const dynamicAlerts = React.useMemo(() => {
    const items: {
      key: string;
      kind: "attendance" | "grade";
      studentId: number;
      tag: string;
      message: string;
      cta: string;
      targetScreen: Screen;
    }[] = [];

    for (const dep of visibleDependents) {
      if (dep.alerts?.critical_attendance || (typeof dep.attendance_rate === "number" && dep.attendance_rate < 75)) {
        items.push({
          key: `att-${dep.student_id}`,
          kind: "attendance",
          studentId: dep.student_id,
          tag: "Frequência Crítica",
          message: `${dep.name}: Frequência em ${formatPercentPtBr(dep.attendance_rate)} (abaixo do limite legal de 75%).`,
          cta: "Ver frequência",
          targetScreen: "frequencia",
        });
      }
      if (dep.alerts?.low_grades || (typeof dep.average_grade === "number" && dep.average_grade > 0 && dep.average_grade < 6.0)) {
        items.push({
          key: `grade-${dep.student_id}`,
          kind: "grade",
          studentId: dep.student_id,
          tag: "Média Pedagógica",
          message: `${dep.name}: Média geral em ${formatGradePtBr(dep.average_grade, 1)} (abaixo da média mínima 6,0).`,
          cta: "Ver boletim",
          targetScreen: "boletim",
        });
      }
    }
    return items;
  }, [visibleDependents]);

  return (
    <div
      className="max-w-6xl mx-auto w-full px-4 sm:px-6 py-6 sm:py-8 outline-none"
      aria-label="Painel principal"
    >
      <h1 className="text-2xl sm:text-3xl font-bold text-[#1A2332] mb-6 font-['Source_Serif_4']">
        {isStudentRole ? "Olá, João!" : "Olá, Maria!"} <span aria-hidden>👋</span>
      </h1>

      {/* Alertas Importantes (somente quando houver alertas reais da API — FE-10) */}
      {alertVisible && dynamicAlerts.length > 0 && (
        <section
          role="alert"
          aria-label="Alertas importantes"
          className="mb-6 bg-white rounded-xl shadow-sm border border-[#C8D5E8] overflow-hidden"
        >
          <div className="flex items-center justify-between px-5 py-3 bg-[#FFF0F0] border-b-2 border-[#C0392B]">
            <span className="font-bold text-sm text-[#7B1C1C] uppercase tracking-wide flex items-center gap-2">
              <AlertTriangle size={16} aria-hidden />
              Alertas Importantes de Acompanhamento ({dynamicAlerts.length})
            </span>
            <button
              type="button"
              onClick={() => setAlertVisible(false)}
              aria-label="Fechar alertas importantes"
              className="min-w-[44px] min-h-[44px] inline-flex items-center justify-center rounded text-[#7B1C1C] hover:bg-[#FECACA] focus:outline-none focus:ring-2 focus:ring-[#C0392B] transition-colors"
            >
              <X size={16} aria-hidden />
            </button>
          </div>
          <ul className="divide-y divide-[#EEF2F7]" role="list">
            {dynamicAlerts.map((item) => (
              <li
                key={item.key}
                className="flex flex-col sm:flex-row sm:items-center gap-3 px-5 py-3 bg-white"
              >
                <div className="flex items-start gap-3 flex-1 min-w-0">
                  {item.kind === "attendance" ? (
                    <Calendar size={16} className="text-[#C0392B] mt-0.5 flex-shrink-0" aria-hidden />
                  ) : (
                    <BookOpen size={16} className="text-[#B45309] mt-0.5 flex-shrink-0" aria-hidden />
                  )}
                  <div className="flex-1 min-w-0">
                    <span
                      className={`inline-block text-xs font-bold uppercase tracking-wide px-1.5 py-0.5 rounded mb-1 ${
                        item.kind === "attendance"
                          ? "bg-[#FEE2E2] text-[#7B1C1C]"
                          : "bg-[#FEF3C7] text-[#78350F]"
                      }`}
                    >
                      {item.tag}
                    </span>
                    <p className="text-sm font-medium text-[#1A2332] leading-snug">{item.message}</p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    onSelectStudent(item.studentId);
                    onNavigate(item.targetScreen);
                  }}
                  className="min-h-[44px] sm:min-h-[24px] inline-flex items-center text-xs text-[#1B4F8A] font-bold underline underline-offset-2 flex-shrink-0 hover:text-[#15407A] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] rounded transition-colors self-start sm:self-center"
                >
                  {item.cta}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Meus Filhos / Meu Desempenho */}
      <section aria-labelledby="filhos-heading" className="mb-8" aria-busy={loading}>
        <h2
          id="filhos-heading"
          className="text-xs font-bold text-[#1A2332] uppercase tracking-widest mb-3 flex items-center justify-between"
        >
          <span>
            {isStudentRole
              ? "Meu Acompanhamento Escolar"
              : "Meus Filhos (Acompanhamento Escolar)"}
          </span>
          {loading && (
            <span role="status" className="text-xs text-blue-600 font-normal">
              Atualizando dados... <span className="sr-only">Carregando informações dos dependentes.</span>
            </span>
          )}
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 items-stretch">
          {visibleDependents.map((dep) => {
            const hasLowGrade =
              dep.alerts?.low_grades || (dep.average_grade > 0 && dep.average_grade < 6.0);
            const hasLowAttendance =
              dep.alerts?.critical_attendance || dep.attendance_rate < 75.0;
            const hasAlert = hasLowGrade || hasLowAttendance;
            const hasGradeValue = typeof dep.average_grade === "number" && dep.average_grade > 0;
            return (
              <article
                key={dep.student_id}
                className={`bg-white rounded-xl shadow-sm border-2 ${
                  hasAlert ? "border-[#F0C0C0]" : "border-[#C8D5E8]"
                } p-4 sm:p-5 flex flex-col h-full gap-3 transition-shadow hover:shadow-md`}
                aria-label={`${dep.name}, ${dep.classroom}`}
              >
                <div className="flex items-center gap-3">
                  <div
                    className={`avatar w-11 h-11 rounded-full ${
                      hasAlert ? "bg-[#8F4300]" : "bg-[#1B4F8A]"
                    } flex items-center justify-center flex-shrink-0 text-white font-bold text-lg font-['Source_Serif_4']`}
                    aria-hidden
                  >
                    {dep.name.charAt(0)}
                  </div>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-bold text-[#1A2332] text-base">{dep.name}</p>
                      <DisabilityPictograms disabilities={dep.disabilities} studentName={dep.name} showInlineLegend />
                    </div>
                    <p className="text-xs text-[#4A5568] font-medium mt-0.5">
                      Turma: {dep.classroom} ({formatShiftPtBr(dep.shift)}) · Matrícula: {dep.registration}
                    </p>
                  </div>
                  {hasAlert ? (
                    <span className="ml-auto text-xs font-bold text-[#B42318] bg-[#FEE2E2] border border-[#F0C0C0] px-2 py-0.5 rounded-full shrink-0">
                      Atenção
                    </span>
                  ) : (
                    <span className="ml-auto text-xs font-bold text-[#1B6B3A] bg-[#F0FFF4] border border-[#A8D5B5] px-2 py-0.5 rounded-full shrink-0">
                      Regular
                    </span>
                  )}
                </div>

                {/* Métricas do Aluno */}
                <div className="grid grid-cols-2 gap-2">
                  <div
                    className={`rounded-lg px-2.5 py-2 flex flex-col justify-center border ${
                      !hasGradeValue
                        ? "bg-[#F8FAFD] border-[#C8D5E8]"
                        : !hasLowGrade
                        ? "bg-[#F0FFF4] border-[#A8D5B5]"
                        : "bg-[#FFF8E1] border-[#F0D080]"
                    }`}
                  >
                    <p className="text-xs sm:text-xs text-[#1A2332] font-bold uppercase tracking-wide">
                      Média Geral
                    </p>
                    <p
                      className={`text-lg sm:text-xl font-black flex items-center gap-1 mt-0.5 ${
                        !hasGradeValue
                          ? "text-[#4A5568]"
                          : !hasLowGrade
                          ? "text-[#14532D]"
                          : "text-[#78350F]"
                      }`}
                    >
                      {hasGradeValue &&
                        (!hasLowGrade ? (
                          <Check size={15} aria-hidden />
                        ) : (
                          <AlertTriangle size={15} aria-hidden />
                        ))}
                      {hasGradeValue ? formatGradePtBr(dep.average_grade, 1) : "—"}
                    </p>
                  </div>

                  <div
                    className={`rounded-lg px-2.5 py-2 flex flex-col justify-center border ${
                      !hasLowAttendance
                        ? "bg-[#F0FFF4] border-[#A8D5B5]"
                        : "bg-[#FFF0F0] border-[#F0C0C0]"
                    }`}
                  >
                    <p className="text-xs sm:text-xs text-[#1A2332] font-bold uppercase tracking-wide">
                      Assiduidade
                    </p>
                    <p
                      className={`text-lg sm:text-xl font-black flex items-center gap-1 mt-0.5 ${
                        !hasLowAttendance ? "text-[#14532D]" : "text-[#7B1C1C]"
                      }`}
                    >
                      {!hasLowAttendance ? (
                        <Check size={15} aria-hidden />
                      ) : (
                        <AlertTriangle size={15} aria-hidden />
                      )}
                      {formatPercentPtBr(dep.attendance_rate)}
                    </p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    onSelectStudent(dep.student_id);
                    onNavigate("boletim");
                  }}
                  className="mt-auto w-full min-h-[44px] py-2.5 bg-[#1B4F8A] text-white rounded-lg text-sm font-semibold hover:bg-[#15407A] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] focus:ring-offset-2 transition-colors"
                  aria-label={`Ver boletim completo de ${dep.name}`}
                >
                  Ver Boletim Completo
                </button>
              </article>
            );
          })}
        </div>
      </section>

      {/* Banner Único de Acesso Direto ao AEE para Famílias e Estudantes (FE-03) */}
      <section
        aria-label="Atendimento Educacional Especializado (AEE)"
        className="bg-gradient-to-r from-[#0F4C5C] to-[#1B4F8A] text-white rounded-xl p-5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4"
      >
        <div>
          <h2 className="text-base font-bold flex items-center gap-2">
            <Accessibility size={18} aria-hidden />
            Atendimento Educacional Especializado (AEE)
          </h2>
          <p className="text-xs text-white/90 mt-1">
            Envie mensagens à equipe AEE, agende atendimentos/reuniões, envie documentos ou laudos e consulte horários e o PEI.
          </p>
        </div>
        <button
          type="button"
          onClick={() => onNavigate("parent_aee")}
          className="px-4 py-2.5 min-h-[44px] rounded-lg bg-white text-[#0F4C5C] font-bold text-xs hover:bg-teal-50 shrink-0"
        >
          Acessar Área AEE
        </button>
      </section>
    </div>
  );
}

// FE-24: falha de carregamento com mensagem compreensível e botão "Tentar de novo"
function useRetryableLoad() {
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  return { loadError, setLoadError, reloadKey, retry: () => setReloadKey((k) => k + 1) };
}

function LoadErrorNotice({ message, onRetry }: { message: string | null; onRetry: () => void }) {
  if (!message) return null;
  return (
    <div
      role="alert"
      className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#F3B5B5] bg-[#FDECEC] px-4 py-3 text-sm text-[#8A1C1C]"
    >
      <span className="flex items-start gap-2">
        <AlertTriangle size={18} aria-hidden className="mt-0.5 shrink-0" />
        <span>{message}</span>
      </span>
      <button
        type="button"
        onClick={onRetry}
        className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#1B4F8A] px-4 text-sm font-bold text-white hover:bg-[#143B66] focus:outline-none focus:ring-2 focus:ring-yellow-400"
      >
        <RefreshCw size={16} aria-hidden />
        Tentar de novo
      </button>
    </div>
  );
}

const LOAD_ERROR_FALLBACK = "Não foi possível carregar os dados agora. Tente novamente em instantes.";

// ─── Screen 2: Boletim ───────────────────────────────────────────────────────

function BoletimScreen({
  onNavigate,
  studentId,
  onSelectStudent,
  dependents,
  isStudentRole = false,
}: {
  onNavigate: (s: Screen) => void;
  studentId: number;
  onSelectStudent: (id: number) => void;
  dependents: ParentDependentSummary[];
  isStudentRole?: boolean;
}) {
  const [ano, setAno] = useState("2026");
  const [reportCard, setReportCard] = useState<ReportCardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const { loadError, setLoadError, reloadKey, retry } = useRetryableLoad();

  useEffect(() => {
    let isMounted = true;
    setLoading(true);
    setLoadError(null);
    tracesApi
      .getReportCard(studentId, parseInt(ano, 10))
      .then((data) => {
        if (isMounted) setReportCard(data);
      })
      .catch((err: any) => {
        if (!isMounted) return;
        setReportCard(null);
        setLoadError(err?.message || LOAD_ERROR_FALLBACK);
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [studentId, ano, reloadKey]);

  const selectedDependent = dependents.find((d) => d.student_id === studentId);
  const reportItems = reportCard?.report || [];
  const validGrades = reportItems
    .map((r) => r.final_average)
    .filter((g): g is number => g !== null && !Number.isNaN(g));
  const mediaNumerica =
    validGrades.length > 0
      ? validGrades.reduce((a, b) => a + b, 0) / validGrades.length
      : null;

  const attendanceRate =
    typeof selectedDependent?.attendance_rate === "number"
      ? selectedDependent.attendance_rate
      : null;
  const isGradeOk = mediaNumerica !== null && mediaNumerica >= 6.0;
  const isAttendanceOk = attendanceRate === null || attendanceRate >= 75.0;
  const hasAttention =
    (mediaNumerica !== null && mediaNumerica < 6.0) ||
    (attendanceRate !== null && attendanceRate < 75.0);

  const studentDisplayName =
    reportCard?.student_name || selectedDependent?.name || "Estudante";
  const classroomDisplay = reportCard?.classroom || selectedDependent?.classroom || "—";
  const shiftDisplay = formatShiftPtBr(selectedDependent?.shift);

  const summaryText = `Boletim Escolar (${ano}) — ${studentDisplayName} (${classroomDisplay} - ${shiftDisplay}) | Média Geral: ${formatGradePtBr(mediaNumerica, 1)} | Frequência: ${formatPercentPtBr(attendanceRate)}`;

  return (
    <div
      className="max-w-6xl mx-auto w-full px-4 sm:px-6 py-6 sm:py-8 outline-none"
      aria-label="Boletim escolar"
    >
      <BackLink label="Voltar ao Painel" onClick={() => onNavigate("dashboard")} />
      <h1 className="text-2xl sm:text-3xl font-bold text-[#1A2332] mb-6 font-['Source_Serif_4']">
        Boletim Escolar
      </h1>

      {/* Filtros */}
      <div className="bg-white rounded-xl border border-[#C8D5E8] p-5 mb-5 shadow-sm print:hidden">
        <div className="flex flex-wrap gap-5">
          <div className="min-w-[240px] flex-1 sm:flex-initial">
            <DependentSelectField
              id="sel-aluno"
              studentId={studentId}
              dependents={dependents}
              onSelectStudent={onSelectStudent}
              disabled={isStudentRole}
            />
          </div>
          <div className="min-w-[120px]">
            <SelectField
              id="sel-ano"
              label="Selecionar Ano"
              value={ano}
              onChange={setAno}
              options={["2026", "2025"]}
            />
          </div>
        </div>
      </div>

      {/* Resumo Geral (dados reais da API + cor/ícone honestos — FE-10 / FE-14) */}
      <section
        aria-label="Resumo geral do aluno"
        className="bg-white rounded-xl border border-[#C8D5E8] p-5 mb-5 shadow-sm"
      >
        <h2 className="text-xs font-bold text-[#1A2332] uppercase tracking-widest mb-4 flex flex-wrap items-center gap-2">
          <span>Resumo Geral — {studentDisplayName}</span>
          <DisabilityPictograms
            disabilities={reportCard?.disabilities || selectedDependent?.disabilities}
            studentName={studentDisplayName}
            showInlineLegend
          />
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4 text-sm">
          <div>
            <p className="text-xs text-[#374151] font-semibold mb-0.5">Série / Turma</p>
            <p className="font-bold text-[#1A2332] text-base">
              {classroomDisplay} — {shiftDisplay}
            </p>
          </div>
          <div>
            <p className="text-xs text-[#374151] font-semibold mb-0.5">Média Geral</p>
            <p
              className={`font-bold text-base flex items-center gap-1 tabular-nums ${
                mediaNumerica === null
                  ? "text-[#4A5568]"
                  : isGradeOk
                  ? "text-[#1B6B3A]"
                  : mediaNumerica >= 4.0
                  ? "text-[#8F4300]"
                  : "text-[#C0392B]"
              }`}
            >
              {mediaNumerica !== null &&
                (isGradeOk ? (
                  <Check size={14} aria-hidden />
                ) : (
                  <AlertTriangle size={14} aria-hidden />
                ))}
              {formatGradePtBr(mediaNumerica, 1)}
            </p>
          </div>
          <div>
            <p className="text-xs text-[#374151] font-semibold mb-0.5">Frequência</p>
            <p
              className={`font-bold text-base flex items-center gap-1 tabular-nums ${
                attendanceRate === null
                  ? "text-[#4A5568]"
                  : isAttendanceOk
                  ? "text-[#1B6B3A]"
                  : "text-[#C0392B]"
              }`}
            >
              {attendanceRate !== null &&
                (isAttendanceOk ? (
                  <Check size={14} aria-hidden />
                ) : (
                  <AlertTriangle size={14} aria-hidden />
                ))}
              {formatPercentPtBr(attendanceRate)}
            </p>
          </div>
          <div>
            <p className="text-xs text-[#374151] font-semibold mb-0.5">Situação Atual</p>
            <p
              className={`font-bold text-base flex items-center gap-1 ${
                hasAttention ? "text-[#8F4300]" : "text-[#1B6B3A]"
              }`}
            >
              {hasAttention ? (
                <AlertTriangle size={14} aria-hidden />
              ) : (
                <Check size={14} aria-hidden />
              )}
              {hasAttention ? "Atenção Pedagógica" : "Em Andamento (Regular)"}
            </p>
          </div>
        </div>
      </section>

      <LoadErrorNotice message={loadError} onRetry={retry} />

      {/* Tabela de Notas */}
      <section
        aria-label="Notas por disciplina e bimestre"
        className="bg-white rounded-xl border border-[#C8D5E8] shadow-sm mb-5 overflow-hidden"
        aria-busy={loading}
      >
        <div className="px-5 py-4 border-b border-[#EEF2F7] flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xs font-bold text-[#1A2332] uppercase tracking-widest">
            Rendimento por Disciplina e Bimestre (Ano Letivo {ano})
          </h2>
          {loading && (
            <span role="status" className="text-xs text-blue-600 font-semibold">
              Carregando dados... <span className="sr-only">Carregando boletim escolar oficial.</span>
            </span>
          )}
        </div>
        <p className="sm:hidden px-5 py-2 text-[11px] font-semibold text-[#4A5568] bg-[#FAFBFD] border-b border-[#EEF2F7]">
          Deslize horizontalmente para visualizar todos os bimestres →
        </p>
        <div className="table-responsive-wrapper">
          <table className="w-full text-sm" aria-label={`Boletim de notas de ${studentDisplayName}`}>
            <thead>
              <tr className="bg-[#EEF2F7] border-b border-[#C8D5E8]">
                {["Disciplina", "Professor(a)", "1º Bim", "2º Bim", "3º Bim", "4º Bim", "Média", "Status"].map(
                  (h) => (
                    <th
                      key={h}
                      scope="col"
                      className="text-left px-4 py-3 font-bold text-[#1A2332] text-xs uppercase tracking-wide first:pl-5 whitespace-nowrap"
                    >
                      {h}
                    </th>
                  )
                )}
              </tr>
            </thead>
            <tbody>
              {reportItems.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-5 py-6 text-center text-xs text-[#4A5568]">
                    {loading
                      ? "Carregando disciplinas..."
                      : `Nenhuma disciplina com notas lançadas em ${ano}.`}
                  </td>
                </tr>
              ) : (
                reportItems.map((row, i) => (
                  <tr
                    key={row.subject}
                    className={`border-b border-[#C8D5E8] hover:bg-[#EEF2F7] transition-colors ${
                      i % 2 === 1 ? "bg-[#F8FAFD]" : "bg-white"
                    }`}
                  >
                    <td className="pl-5 pr-4 py-3 font-semibold text-[#1A2332] whitespace-nowrap">
                      {row.subject}
                    </td>
                    <td className="px-4 py-3 text-[#2D3748] whitespace-nowrap">{row.teacher}</td>
                    <td className="px-4 py-3 text-center tabular-nums text-[#1A2332]">
                      {formatGradePtBr(row.bimester_grades["1"], 1)}
                    </td>
                    <td className="px-4 py-3 text-center tabular-nums text-[#1A2332]">
                      {formatGradePtBr(row.bimester_grades["2"], 1)}
                    </td>
                    <td className="px-4 py-3 text-center tabular-nums text-[#1A2332]">
                      {formatGradePtBr(row.bimester_grades["3"], 1)}
                    </td>
                    <td className="px-4 py-3 text-center tabular-nums text-[#374151]">
                      {formatGradePtBr(row.bimester_grades["4"], 1)}
                    </td>
                    <td className="px-4 py-3 text-center">
                      <StatusBadge value={row.final_average} />
                    </td>
                    <td className="px-4 py-3 text-center">
                      <span
                        className={`inline-block border text-xs font-bold px-2.5 py-1 rounded-full whitespace-nowrap ${
                          row.status === "Aprovado" || row.status === "Parcial: acima da média"
                            ? "bg-[#F0FFF4] border-[#A8D5B5] text-[#1B6B3A]"
                            : row.status === "Recuperação" || row.status === "Parcial: abaixo da média"
                            ? "bg-[#FFF8E1] border-[#F0D080] text-[#7D4E00]"
                            : row.status === "Reprovado"
                            ? "bg-[#FEE2E2] border-[#F0C0C0] text-[#C0392B]"
                            : "bg-[#EEF2F7] border-[#C8D5E8] text-[#1A2332]"
                        }`}
                      >
                        {row.status}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <div className="px-5 py-3 border-t border-[#C8D5E8]">
          <GradeLegend />
        </div>
      </section>

      <ActionBar
        onPrimary={() => onNavigate("notas")}
        primaryLabel="Ver Notas Detalhadas"
        primaryIcon={BookOpen}
        summaryText={summaryText}
      />
    </div>
  );
}

// ─── Screen 3: Notas Detalhadas ───────────────────────────────────────────────

function NotasScreen({
  onNavigate,
  studentId,
  onSelectStudent,
  dependents,
  isStudentRole = false,
}: {
  onNavigate: (s: Screen) => void;
  studentId: number;
  onSelectStudent: (id: number) => void;
  dependents: ParentDependentSummary[];
  isStudentRole?: boolean;
}) {
  const [disciplina, setDisciplina] = useState("Matemática");
  const [ano, setAno] = useState("2026");
  const [details, setDetails] = useState<DetailedAssessmentsResponse | null>(null);
  const { loadError, setLoadError, reloadKey, retry } = useRetryableLoad();
  const [subjectMeta, setSubjectMeta] = useState<{ subject: string; teacher: string }[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    tracesApi
      .getReportCard(studentId, parseInt(ano, 10))
      .then((rc) => {
        if (!active) return;
        const list = (rc.report || []).map((r) => ({ subject: r.subject, teacher: r.teacher }));
        setSubjectMeta(list);
        if (list.length > 0 && !list.some((item) => item.subject === disciplina)) {
          setDisciplina(list[0].subject);
        }
      })
      .catch(() => {
        if (active) setSubjectMeta([]);
      });
    return () => {
      active = false;
    };
  }, [studentId, ano]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setLoadError(null);
    tracesApi
      .getDetailedAssessments(studentId, disciplina, parseInt(ano, 10))
      .then((data) => {
        if (active) setDetails(data);
      })
      .catch((err: any) => {
        if (!active) return;
        setDetails(null);
        setLoadError(err?.message || LOAD_ERROR_FALLBACK);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [studentId, disciplina, ano, reloadKey]);

  const selectedDependent = dependents.find((d) => d.student_id === studentId);
  const availableSubjects =
    subjectMeta.length > 0
      ? subjectMeta.map((s) => s.subject)
      : ["Matemática", "Português", "História", "Ciências"];
  const teacherForSubject =
    subjectMeta.find((s) => s.subject === disciplina)?.teacher || "Corpo Docente";
  const bimesters = details?.bimesters || [];
  const annualAvg =
    typeof details?.annual_average === "number" && !Number.isNaN(details.annual_average)
      ? details.annual_average
      : null;

  const studentDisplayName = details?.student_name || selectedDependent?.name || "Estudante";
  const classroomDisplay = details?.classroom || selectedDependent?.classroom || "—";
  const shiftDisplay = formatShiftPtBr(selectedDependent?.shift);

  return (
    <div
      className="max-w-6xl mx-auto w-full px-4 sm:px-6 py-6 sm:py-8 outline-none"
      aria-label="Notas detalhadas"
    >
      <BackLink label="Voltar ao Boletim" onClick={() => onNavigate("boletim")} />

      <h1 className="text-2xl sm:text-3xl font-bold text-[#1A2332] mb-6 font-['Source_Serif_4']">
        Notas Detalhadas por Avaliação
      </h1>

      {/* Filtros */}
      <div className="bg-white rounded-xl border border-[#C8D5E8] p-5 mb-4 shadow-sm print:hidden">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <DependentSelectField
            id="nd-aluno"
            studentId={studentId}
            dependents={dependents}
            onSelectStudent={onSelectStudent}
            disabled={isStudentRole}
          />
          <SelectField
            id="nd-ano"
            label="Selecionar Ano"
            value={ano}
            onChange={setAno}
            options={["2026", "2025"]}
          />
          <SelectField
            id="nd-disc"
            label="Selecionar Disciplina"
            value={disciplina}
            onChange={setDisciplina}
            options={availableSubjects}
          />
        </div>
      </div>

      {/* Cabeçalho do Componente */}
      <div className="bg-white rounded-xl border border-[#C8D5E8] shadow-sm mb-4 overflow-hidden">
        <div className="px-5 py-3 border-b border-[#EEF2F7] flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <p className="font-bold text-[#1A2332] text-base">
              {studentDisplayName} · {classroomDisplay} — {shiftDisplay}
            </p>
            <DisabilityPictograms
              disabilities={details?.disabilities || selectedDependent?.disabilities}
              studentName={studentDisplayName}
              showInlineLegend
            />
          </div>
        </div>
        <div className="px-5 py-3 bg-[#F8FAFD] flex flex-wrap items-center justify-between gap-2" aria-busy={loading}>
          <p className="font-bold text-[#1B4F8A] text-base">
            {disciplina} — {teacherForSubject}
          </p>
          {loading && (
            <span role="status" className="text-xs text-blue-600 font-semibold">
              Atualizando... <span className="sr-only">Carregando composição detalhada de notas.</span>
            </span>
          )}
        </div>
      </div>
      <LoadErrorNotice message={loadError} onRetry={retry} />

      {/* Tabelas por Bimestre */}
      {bimesters.map((bim) => (
        <section
          key={bim.bimester}
          aria-label={`Notas do ${bim.bimester_name}`}
          className="bg-white rounded-xl border border-[#C8D5E8] shadow-sm mb-4 overflow-hidden"
        >
          <div className="px-5 py-4 border-b border-[#EEF2F7]">
            <h2 className="font-bold text-[#1A2332] text-lg font-['Source_Serif_4']">
              {bim.bimester_name}
            </h2>
          </div>
          <p className="sm:hidden px-5 py-2 text-[11px] font-semibold text-[#4A5568] bg-[#FAFBFD] border-b border-[#EEF2F7]">
            Deslize horizontalmente para ver todas as colunas →
          </p>
          <div className="table-responsive-wrapper">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[#EEF2F7] bg-[#FAFBFD]">
                  {["Avaliação", "Tipo", "Data", "Peso", "Nota", "Status"].map((h) => (
                    <th
                      key={h}
                      scope="col"
                      className={`py-3 font-bold text-[#1A2332] text-xs uppercase tracking-wide whitespace-nowrap ${
                        h === "Avaliação" || h === "Tipo" ? "text-left px-5" : "text-center px-4"
                      }`}
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {bim.assessments.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="text-center py-5 text-xs text-[#5A6878]">
                      Nenhuma avaliação lançada neste bimestre até o momento.
                    </td>
                  </tr>
                ) : (
                  bim.assessments.map((item, index) => (
                    <tr
                      key={item.id || index}
                      className="bg-white border-b border-[#EEF2F7] hover:bg-[#EEF2F7] transition-colors"
                    >
                      <td className="px-5 py-3 font-medium text-[#1A2332]">
                        <div className="font-bold text-[#1B4F8A]">
                          {item.seq_title || item.title || `Avaliação ${index + 1}`}
                        </div>
                        {item.description && (
                          <div className="text-xs text-[#4A5568]">{item.description}</div>
                        )}
                      </td>
                      <td className="px-5 py-3 text-[#2D3748] whitespace-nowrap">
                        {formatAssessmentTypePtBr(item.type)}
                      </td>
                      <td className="px-4 py-3 text-center tabular-nums text-xs text-[#4A5568] whitespace-nowrap">
                        {formatDatePtBr(item.date)}
                      </td>
                      <td className="px-4 py-3 text-center tabular-nums text-[#1A2332]">
                        {formatGradePtBr(item.weight, 1)}
                      </td>
                      <td className="px-4 py-3 text-center tabular-nums font-bold text-[#1A2332]">
                        {formatGradePtBr(item.score, 1)}
                      </td>
                      <td className="px-4 py-3 text-center">
                        <StatusBadge value={item.score} iconOnly />
                      </td>
                    </tr>
                  ))
                )}
                {bim.average !== null && (
                  <tr className="bg-[#F0F4FA] border-t-2 border-[#C8D5E8]">
                    <td colSpan={4} className="px-5 py-3 font-bold text-[#1A2332] text-sm">
                      Média Ponderada do Bimestre ({bim.bimester_name}):
                    </td>
                    <td className="px-4 py-3 text-center font-bold tabular-nums text-[#1A2332] text-base">
                      {formatGradePtBr(bim.average, 2)}
                    </td>
                    <td className="px-4 py-3 text-center">
                      <StatusBadge value={bim.average} iconOnly />
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      ))}

      {/* Média Anual, Fórmula e Legenda de Status (FE-10 / FE-14) */}
      <div className="bg-white rounded-xl border border-[#C8D5E8] shadow-sm mb-4 overflow-hidden">
        <div className="px-5 py-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="text-sm font-bold text-[#1A2332]">Média Ponderada Atual:</span>
            <span
              className={`text-xl font-bold tabular-nums ${
                annualAvg === null
                  ? "text-[#4A5568]"
                  : annualAvg >= 6.0
                  ? "text-[#1B6B3A]"
                  : annualAvg >= 4.0
                  ? "text-[#8F4300]"
                  : "text-[#C0392B]"
              }`}
            >
              {formatGradePtBr(annualAvg, 2)}
            </span>
            {annualAvg !== null &&
              (annualAvg >= 6.0 ? (
                <Check size={18} className="text-[#1B6B3A]" aria-label="Aprovado" />
              ) : (
                <AlertTriangle size={18} className="text-[#8F4300]" aria-label="Atenção" />
              ))}
          </div>
          <div className="text-xs text-[#4A5568] tabular-nums">
            Fórmula: <code>Σ(nota × peso) / Σ(peso)</code>
          </div>
        </div>
        <div className="px-5 pb-4">
          <GradeLegend />
        </div>
      </div>

      <ActionBar
        onPrimary={() => onNavigate("boletim")}
        primaryLabel="Ver Boletim"
        primaryIcon={FileText}
        summaryText={`Notas Detalhadas (${ano}) — ${studentDisplayName} · ${disciplina} | Média Ponderada: ${formatGradePtBr(annualAvg, 2)}`}
      />
    </div>
  );
}

// ─── Screen 4: Frequência ─────────────────────────────────────────────────────

function FrequenciaScreen({
  onNavigate,
  studentId,
  onSelectStudent,
  dependents,
  isStudentRole = false,
}: {
  onNavigate: (s: Screen) => void;
  studentId: number;
  onSelectStudent: (id: number) => void;
  dependents: ParentDependentSummary[];
  isStudentRole?: boolean;
}) {
  const [disciplina, setDisciplina] = useState("Matemática");
  // FE-10: abre no mês atual; se ele não tiver aula registrada, no último mês com registro
  const today = new Date();
  const [mesNum, setMesNum] = useState<number>(today.getMonth() + 1);
  const [ano, setAno] = useState(String(today.getFullYear()));
  const [monthResolved, setMonthResolved] = useState(false);
  const [attData, setAttData] = useState<AttendanceCalendarResponse | null>(null);
  const { loadError, setLoadError, reloadKey, retry } = useRetryableLoad();
  const [availableSubjects, setAvailableSubjects] = useState<string[]>([
    "Matemática",
    "Português",
    "História",
    "Ciências",
  ]);
  const [loading, setLoading] = useState(true);

  const mesNome = MONTHS_PT_BR.find((m) => m.num === mesNum)?.name || "Março";
  const yearInt = parseInt(ano, 10) || 2026;
  const selectedDependent = dependents.find((d) => d.student_id === studentId);

  useEffect(() => {
    let active = true;
    tracesApi
      .getReportCard(studentId, yearInt)
      .then((rc) => {
        if (!active) return;
        const subjects = (rc.report || []).map((r) => r.subject);
        if (subjects.length > 0) {
          setAvailableSubjects(subjects);
          if (!subjects.includes(disciplina)) {
            setDisciplina(subjects[0]);
          }
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [studentId, yearInt]);

  // FE-10: ao trocar de estudante, procura o mês mais recente com aula registrada (até 12 meses atrás)
  useEffect(() => {
    let active = true;
    setMonthResolved(false);
    (async () => {
      let month = today.getMonth() + 1;
      let year = today.getFullYear();
      for (let step = 0; step < 12 && active; step++) {
        try {
          const data = await tracesApi.getAttendanceCalendar(studentId, disciplina, month, year);
          if ((data?.summary?.total_classes || 0) > 0) break;
        } catch {
          break;
        }
        if (step === 11) {
          month = today.getMonth() + 1;
          year = today.getFullYear();
          break;
        }
        month -= 1;
        if (month === 0) {
          month = 12;
          year -= 1;
        }
      }
      if (!active) return;
      setMesNum(month);
      setAno(String(year));
      setMonthResolved(true);
    })();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [studentId]);

  const goToMonth = (delta: number) => {
    let month = mesNum + delta;
    let year = yearInt;
    if (month === 0) {
      month = 12;
      year -= 1;
    } else if (month === 13) {
      month = 1;
      year += 1;
    }
    setMesNum(month);
    setAno(String(year));
  };

  // Consumir dados reais da API (sem overrides/mocks locais — FE-09)
  useEffect(() => {
    if (!monthResolved) return;
    let isMounted = true;
    setLoading(true);
    setLoadError(null);

    tracesApi
      .getAttendanceCalendar(studentId, disciplina, mesNum, yearInt)
      .then((data) => {
        if (isMounted) setAttData(data);
      })
      .catch((err: any) => {
        if (!isMounted) return;
        setAttData(null);
        setLoadError(err?.message || LOAD_ERROR_FALLBACK);
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [studentId, disciplina, mesNum, yearInt, reloadKey, monthResolved]);

  // Alinhamento real do calendário (Domingo = coluna 0 .. Sábado = coluna 6 — FE-09)
  const leadingEmptyCount = new Date(yearInt, mesNum - 1, 1).getDay();
  const daysInMonth = new Date(yearInt, mesNum, 0).getDate();
  const weekdayNames = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];

  const calendarDays: CalendarDayItem[] = React.useMemo(() => {
    if (attData?.calendar && attData.calendar.length > 0) {
      return attData.calendar;
    }
    const emptyDays: CalendarDayItem[] = [];
    for (let d = 1; d <= daysInMonth; d++) {
      const dow = new Date(yearInt, mesNum - 1, d).getDay();
      emptyDays.push({
        day: d,
        date: `${yearInt}-${String(mesNum).padStart(2, "0")}-${String(d).padStart(2, "0")}`,
        weekday: weekdayNames[dow],
        status: "NO_CLASS",
        is_weekend: dow === 0 || dow === 6,
      });
    }
    return emptyDays;
  }, [attData, daysInMonth, yearInt, mesNum]);

  const summary = attData?.summary || {
    total_classes: 0,
    presences: 0,
    absences: 0,
    justified_absences: 0,
    attendance_rate: 0,
    minimum_rate: 75.0,
  };
  const justifications = attData?.justifications || [];
  const justificationByDate = React.useMemo(() => {
    const map = new Map<string, string>();
    for (const j of justifications) {
      map.set(j.date, j.reason);
    }
    return map;
  }, [justifications]);

  function dayStyle(s: string) {
    if (s === "PRESENT") return "bg-[#E6F4EA] border border-[#A3CFBB] text-[#0B4622]";
    if (s === "ABSENT") return "bg-[#FCE8E6] border border-[#F5C2C7] text-[#7A1C1C]";
    if (s === "JUSTIFIED_ABSENCE")
      return "bg-[#2D3748] border border-[#1A2332] text-white ring-2 ring-[#1A2332]";
    return "bg-[#F1F3F5] border border-[#CED4DA] text-[#2D3748]";
  }

  const bimesterName =
    mesNum <= 4 ? "1º Bimestre" : mesNum <= 7 ? "2º Bimestre" : mesNum <= 10 ? "3º Bimestre" : "4º Bimestre";
  const studentDisplayName = attData?.student_name || selectedDependent?.name || "Estudante";
  const hasRecords = summary.total_classes > 0;
  const isRateOk = hasRecords && summary.attendance_rate >= (summary.minimum_rate || 75);
  // FE-07: as contagens da API são em aulas; os dias vêm do calendário
  const absentDays = calendarDays.filter((d) => d.status === "ABSENT").length;
  const justifiedDays = calendarDays.filter((d) => d.status === "JUSTIFIED_ABSENCE").length;
  const plural = (n: number, singular: string, pluralWord: string) => `${n} ${n === 1 ? singular : pluralWord}`;
  const attendanceSentence = hasRecords
    ? `${plural(summary.presences, "presença", "presenças")} + ${plural(
        summary.justified_absences,
        "falta justificada",
        "faltas justificadas"
      )} de ${plural(summary.total_classes, "aula", "aulas")} — frequência considerada ${formatPercentPtBr(
        summary.attendance_rate
      )}`
    : "Sem aulas registradas no mês";
  // FE-08: aula registrada em sábado ou domingo merece conferência
  const weekendRecords = calendarDays.filter(
    (d) => d.is_weekend && ["PRESENT", "ABSENT", "JUSTIFIED_ABSENCE"].includes(d.status)
  );
  const WEEKDAY_FULL = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];
  const weekdayOf = (iso: string) => {
    const [y, m, dd] = iso.split("-").map(Number);
    return WEEKDAY_FULL[new Date(y, m - 1, dd).getDay()];
  };

  return (
    <div
      className="max-w-6xl mx-auto w-full px-4 sm:px-6 py-6 sm:py-8 outline-none"
      aria-label="Frequência e calendário"
    >
      <BackLink label="Voltar ao Painel" onClick={() => onNavigate("dashboard")} />

      <div className="bg-white rounded-xl border border-[#C8D5E8] shadow-sm mb-4 px-4 sm:px-5 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2 flex-wrap">
          <Info size={16} className="text-[#1B4F8A] flex-shrink-0" aria-hidden />
          <h1 className="text-base sm:text-lg font-bold text-[#1A2332] flex flex-wrap items-center gap-2">
            <span>
              Frequência — {studentDisplayName} — {ano}
            </span>
            <DisabilityPictograms
              disabilities={attData?.disabilities || selectedDependent?.disabilities}
              studentName={studentDisplayName}
              showInlineLegend
            />
          </h1>
        </div>
        <span className="text-xs font-bold text-[#0B4622] bg-[#E6F4EA] px-3 py-1 rounded-full border border-[#A3CFBB] inline-flex items-center gap-1 self-start sm:self-center whitespace-nowrap">
          <CheckCircle size={13} aria-hidden /> Atualizado em {formatDatePtBr(new Date().toISOString().slice(0, 10))}
        </span>
      </div>

      {/* Filtros (inclui Janeiro..Dezembro e grade 1 coluna no mobile 375px — FE-11 / FE-15) */}
      <div className="bg-white rounded-xl border border-[#C8D5E8] p-4 sm:p-5 mb-4 shadow-sm print:hidden">
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
          <DependentSelectField
            id="fr-aluno"
            label="Aluno(a)"
            studentId={studentId}
            dependents={dependents}
            onSelectStudent={onSelectStudent}
            disabled={isStudentRole}
          />
          <SelectField
            id="fr-disc"
            label="Disciplina"
            value={disciplina}
            onChange={setDisciplina}
            options={availableSubjects}
          />
          <div className="flex flex-col gap-1">
            <label htmlFor="fr-mes" className="text-xs font-bold text-[#1A2332] uppercase tracking-wide">
              Mês
            </label>
            <div className="relative">
              <select
                id="fr-mes"
                name="fr-mes"
                value={mesNum}
                onChange={(e) => setMesNum(Number(e.target.value))}
                className="w-full appearance-none bg-[#EEF2F7] border-2 border-[#5A6878] rounded-lg px-3 py-2.5 min-h-[44px] pr-8 text-sm text-[#1A2332] font-medium focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] focus:ring-offset-1 cursor-pointer"
              >
                {MONTHS_PT_BR.map((m) => (
                  <option key={m.num} value={m.num}>
                    {m.name}
                  </option>
                ))}
              </select>
              <ChevronDown
                size={14}
                className="absolute right-2.5 top-3.5 text-[#374151] pointer-events-none"
                aria-hidden
              />
            </div>
          </div>
          <SelectField id="fr-ano" label="Ano" value={ano} onChange={setAno} options={["2026", "2025"]} />
        </div>
      </div>

      {/* Resumo do Mês (dados reais da API — sem 100% ou faltas inventadas em mês vazio — FE-09 / FE-15) */}
      <section
        aria-label="Resumo de frequência"
        className="bg-white rounded-xl border border-[#C8D5E8] shadow-sm mb-4 overflow-hidden"
      >
        <div className="px-4 sm:px-5 py-3 border-b border-[#EEF2F7] flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Info size={14} className="text-[#1B4F8A] shrink-0" aria-hidden />
            <h2 className="text-sm font-bold text-[#1A2332]">
              Resumo de Frequência em {disciplina} ({mesNome}/{ano})
            </h2>
          </div>
          <span className="text-xs font-semibold text-[#4A5568] whitespace-nowrap">
            Referência: <strong>{bimesterName}</strong>
          </span>
        </div>
        <ul className="divide-y divide-[#EEF2F7]" role="list">
          <li className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 px-4 sm:px-5 py-3">
            <span className="text-sm text-[#1A2332]">Frequência considerada:</span>
            <span
              className={`font-bold tabular-nums text-sm sm:text-base whitespace-nowrap ${
                !hasRecords
                  ? "text-[#4A5568]"
                  : isRateOk
                  ? "text-[#1B6B3A]"
                  : "text-[#C0392B]"
              }`}
            >
              {hasRecords ? formatPercentPtBr(summary.attendance_rate) : "Sem registros no mês"}
            </span>
          </li>
          {hasRecords && (
            <li className="px-4 sm:px-5 py-3 text-sm text-[#1A2332]">
              <p className="font-semibold">{attendanceSentence}.</p>
              <p className="text-xs text-[#4A5568] mt-1">
                A falta justificada (atestado) conta como frequência. Conta: ({summary.presences} +{" "}
                {summary.justified_absences}) ÷ {summary.total_classes} aulas.
              </p>
            </li>
          )}
          <li className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 px-4 sm:px-5 py-3">
            <span className="text-sm text-[#1A2332]">Presenças:</span>
            <span className="font-bold tabular-nums text-sm sm:text-base text-[#1A2332] whitespace-nowrap">
              {plural(summary.presences, "aula", "aulas")}
            </span>
          </li>
          <li className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 px-4 sm:px-5 py-3">
            <span className="text-sm text-[#1A2332]">Faltas Não Justificadas:</span>
            <span className="font-bold tabular-nums text-sm sm:text-base text-[#C0392B] whitespace-nowrap">
              {plural(summary.absences, "aula", "aulas")} ({plural(absentDays, "dia", "dias")})
            </span>
          </li>
          <li className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 px-4 sm:px-5 py-3">
            <span className="text-sm text-[#1A2332]">Faltas Justificadas (Atestado):</span>
            <span className="font-bold tabular-nums text-sm sm:text-base text-[#7D4E00] whitespace-nowrap">
              {plural(summary.justified_absences, "aula", "aulas")} ({plural(justifiedDays, "dia", "dias")})
            </span>
          </li>
          <li className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 px-4 sm:px-5 py-3 bg-[#F8FAFD]">
            <span className="text-sm font-medium text-[#1A2332]">Limite Legal Mínimo:</span>
            <span className="font-bold tabular-nums text-sm sm:text-base text-[#1B4F8A] whitespace-nowrap">
              {formatPercentPtBr(summary.minimum_rate || 75, 0)} (LDB Art. 24, VI)
            </span>
          </li>
        </ul>
      </section>

      {/* Justificativas e Atestados Reais do Mês (FE-09) */}
      {justifications.length > 0 && (
        <section
          aria-label="Justificativas de faltas registradas"
          className="bg-white rounded-xl border border-[#C8D5E8] shadow-sm mb-4 overflow-hidden"
        >
          <div className="px-4 sm:px-5 py-3 border-b border-[#EEF2F7] bg-[#FAFBFD]">
            <h2 className="text-xs font-bold text-[#1A2332] uppercase tracking-wider">
              Justificativas e Atestados Registrados ({justifications.length})
            </h2>
          </div>
          <ul className="divide-y divide-[#EEF2F7]" role="list">
            {justifications.map((j, idx) => (
              <li
                key={`${j.date}-${idx}`}
                className="px-4 sm:px-5 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs sm:text-sm"
              >
                <div>
                  <span className="font-bold tabular-nums text-[#1B4F8A]">
                    {formatDatePtBr(j.date)}
                  </span>
                  <span className="mx-2 text-[#5A6878]" aria-hidden>
                    •
                  </span>
                  <span className="text-[#1A2332] font-medium">{j.reason}</span>
                </div>
                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#E6F4EA] text-[#0B4622] border border-[#A3CFBB] self-start sm:self-center">
                  {j.status === "APROVADA"
                    ? "Aprovada"
                    : j.status === "REJEITADA"
                    ? "Rejeitada"
                    : "Pendente"}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Calendário Tátil / Visual com offset exato do 1º dia do mês (FE-09) */}
      <LoadErrorNotice message={loadError} onRetry={retry} />
      <section
        aria-label="Calendário de frequência"
        className="bg-white rounded-xl border border-[#C8D5E8] shadow-sm mb-4 overflow-hidden"
      >
        <div
          className="flex items-center justify-between px-4 sm:px-5 py-3 border-b border-[#EEF2F7]"
          aria-busy={loading}
        >
          <div className="flex gap-2 items-center flex-wrap">
            <button
              type="button"
              onClick={() => goToMonth(-1)}
              className="min-h-[44px] px-3 rounded-lg border border-[#C8D5E8] text-sm font-semibold text-[#1B4F8A] hover:bg-[#EEF2F7] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] print:hidden"
            >
              <span aria-hidden>‹ </span>Mês anterior
            </button>
            <span className="font-bold text-[#1A2332] text-sm" aria-live="polite">
              {mesNome} <span className="tabular-nums text-[#4A5568] text-xs">{ano}</span>
            </span>
            <button
              type="button"
              onClick={() => goToMonth(1)}
              className="min-h-[44px] px-3 rounded-lg border border-[#C8D5E8] text-sm font-semibold text-[#1B4F8A] hover:bg-[#EEF2F7] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] print:hidden"
            >
              Próximo mês<span aria-hidden> ›</span>
            </button>
          </div>
          {loading && (
            <span role="status" className="text-xs text-blue-600 font-semibold">
              Atualizando... <span className="sr-only">Carregando calendário de frequência escolar.</span>
            </span>
          )}
        </div>
        <div className="p-3 sm:p-4">
          {weekendRecords.length > 0 && (
            <p role="alert" className="mb-3 rounded-lg border border-[#E2B04A] bg-[#FFF7E6] px-3 py-2 text-sm text-[#5C4100]">
              Aula registrada em fim de semana ({weekendRecords.map((d) => `${weekdayOf(d.date)}, ${d.day}`).join("; ")})
              — confira com a escola.
            </p>
          )}
          <div className="grid grid-cols-7 gap-1 mb-2" aria-hidden>
            {weekdayNames.map((abbr) => (
              <span key={abbr} className="text-center text-xs font-bold text-[#4A5568] py-1 block">
                {abbr}
              </span>
            ))}
          </div>
          <div className="grid grid-cols-7 gap-1" role="grid" aria-label={`Calendário de ${mesNome} de ${ano}`}>
            {Array.from({ length: leadingEmptyCount }).map((_, idx) => (
              <div
                key={`empty-${idx}`}
                aria-hidden="true"
                data-testid="calendar-leading-empty"
                className="rounded-md min-h-[44px] bg-transparent"
              />
            ))}
            {calendarDays.map((d) => {
              const reason = justificationByDate.get(d.date);
              const statusLabel =
                d.status === "PRESENT"
                  ? "Presente"
                  : d.status === "JUSTIFIED_ABSENCE"
                  ? reason
                    ? `Falta justificada: ${reason}`
                    : "Falta justificada"
                  : d.status === "ABSENT"
                  ? "Falta"
                  : "Sem aula";
              return (
                <div
                  key={d.day}
                  role="gridcell"
                  title={`${formatDatePtBr(d.date)} (${weekdayOf(d.date)}) — ${statusLabel}`}
                  aria-label={`${weekdayOf(d.date)}, ${d.day} de ${mesNome.toLowerCase()}: ${statusLabel}${
                    d.is_weekend ? " (fim de semana)" : ""
                  }`}
                  className={`rounded-md text-center min-h-[44px] flex flex-col items-center justify-center cursor-default transition-colors ${
                    d.is_weekend && d.status === "NO_CLASS"
                      ? "bg-[repeating-linear-gradient(135deg,#E2E8F0_0,#E2E8F0_4px,#F1F5F9_4px,#F1F5F9_8px)] border border-[#CBD5E1] text-[#4A5568]"
                      : dayStyle(d.status)
                  } ${d.is_weekend && d.status !== "NO_CLASS" ? "ring-2 ring-[#E2B04A]" : ""}`}
                >
                  <span className="text-xs font-bold leading-none mb-0.5">{d.day}</span>
                  <span className="font-bold text-[11px] leading-tight">
                    {d.status === "PRESENT"
                      ? "[P]"
                      : d.status === "JUSTIFIED_ABSENCE"
                      ? "[F*]"
                      : d.status === "ABSENT"
                      ? "[F]"
                      : "[-]"}
                  </span>
                </div>
              );
            })}
          </div>
        </div>

        {/* Legenda */}
        <div className="px-4 sm:px-5 pb-5 pt-1">
          <p className="text-xs font-bold text-[#1A2332] uppercase tracking-wide mb-2">Legenda:</p>
          <div className="flex flex-wrap gap-3" role="list">
            {[
              { code: "P", label: "Presente", tc: "#1B6B3A", bg: "#F0FFF4", bd: "#A8D5B5" },
              { code: "F", label: "Falta", tc: "#C0392B", bg: "#FFF0F0", bd: "#F0C0C0" },
              { code: "F*", label: "Falta Justificada (Atestado)", tc: "#ffffff", bg: "#374151", bd: "#1A2332" },
              { code: "–", label: "Sem Aula", tc: "#4A5568", bg: "#EEF2F7", bd: "#C8D5E8" },
              { code: "//", label: "Fim de semana", tc: "#4A5568", bg: "#E2E8F0", bd: "#CBD5E1" },
            ].map(({ code, label, tc, bg, bd }) => (
              <div key={code} role="listitem" className="flex items-center gap-1.5">
                <span
                  className="inline-flex items-center justify-center w-8 h-7 rounded text-xs font-bold border"
                  style={{ color: tc, backgroundColor: bg, borderColor: bd }}
                  aria-hidden
                >
                  {code}
                </span>
                <span className="text-xs text-[#1A2332] font-medium">{label}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      <ActionBar
        onPrimary={() => onNavigate("boletim")}
        primaryLabel="Ver Boletim"
        primaryIcon={FileText}
        summaryText={`Frequência (${mesNome}/${ano}) — ${studentDisplayName} · ${disciplina} | ${attendanceSentence}`}
      />
    </div>
  );
}

// ─── Screen 5: Avisos ─────────────────────────────────────────────────────────

function AvisosScreen({
  onNavigate,
  studentId = 1,
  onSelectStudent,
  dependents,
  onUnreadCountChange,
  isStudentRole = false,
}: {
  onNavigate: (s: Screen) => void;
  studentId?: number;
  onSelectStudent?: (id: number) => void;
  dependents: ParentDependentSummary[];
  onUnreadCountChange?: (count: number) => void;
  isStudentRole?: boolean;
}) {
  const [avisos, setAvisos] = useState<AnnouncementItem[]>([]);
  const { loadError, setLoadError, reloadKey, retry } = useRetryableLoad();
  const [lidos, setLidos] = useState<number[]>([]);
  const [expandidos, setExpandidos] = useState<number[]>([]);
  const [categoryFilter, setCategoryFilter] = useState<string>("ALL");
  const [statusFilter, setStatusFilter] = useState<"ALL" | "UNREAD" | "READ">("ALL");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  // Disparo único por mudança de studentId (elimina GET duplicado — FE-13)
  useEffect(() => {
    let active = true;
    setLoading(true);
    setLoadError(null);
    setLidos([]);
    tracesApi
      .getAnnouncements(studentId)
      .then((data) => {
        if (!active) return;
        setAvisos(data);
      })
      .catch((err: any) => {
        if (!active) return;
        setAvisos([]);
        setLoadError(err?.message || LOAD_ERROR_FALLBACK);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [studentId, reloadKey]);

  // FE-11: o contador do sino é atualizado depois da renderização (antes era chamado dentro do
  // atualizador de estado, o que gerava "Cannot update a component while rendering")
  useEffect(() => {
    if (loading || loadError) return;
    onUnreadCountChange?.(avisos.filter((a) => !a.is_read).length);
  }, [avisos, loading, loadError, onUnreadCountChange]);

  const handleStudentChange = (id: number) => {
    onSelectStudent?.(id);
  };

  const handleMarcarComoLido = async (id: number) => {
    try {
      await tracesApi.markAnnouncementAsRead(id);
      setLidos((prev) => (prev.includes(id) ? prev : [...prev, id]));
      setAvisos((prev) => prev.map((a) => (a.id === id ? { ...a, is_read: true, read_at: "Agora" } : a)));
      setToastMsg("Aviso marcado como lido com sucesso.");
      setTimeout(() => setToastMsg(null), 4000);
    } catch {
      setLidos((prev) => (prev.includes(id) ? prev : [...prev, id]));
    }
  };

  const selectedStudent = dependents.find((d) => d.student_id === studentId) || dependents[0];

  const sortAvisos = (a: AnnouncementItem, b: AnnouncementItem) => {
    const dateA = a.date_published || "";
    const dateB = b.date_published || "";
    if (dateA !== dateB) {
      return dateB.localeCompare(dateA);
    }
    return (a.title || "").localeCompare(b.title || "", "pt-BR", { sensitivity: "base" });
  };

  const matchesFilters = (aviso: AnnouncementItem) => {
    if (categoryFilter !== "ALL" && (aviso.category || "GENERAL") !== categoryFilter) {
      return false;
    }
    const q = searchQuery.trim().toLowerCase();
    if (q) {
      const hay = [
        aviso.title,
        aviso.content,
        aviso.sender,
        ...(aviso.tags || []).map((t) => t.label),
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  };

  const filteredAvisos = avisos.filter(matchesFilters);
  const naoLidos = filteredAvisos
    .filter((a) => !lidos.includes(a.id) && !a.is_read)
    .sort(sortAvisos);
  const avisosLidos = filteredAvisos
    .filter((a) => lidos.includes(a.id) || a.is_read)
    .sort(sortAvisos);

  const renderAvisoCard = (aviso: AnnouncementItem, isLido: boolean) => {
    const expanded = expandidos.includes(aviso.id);
    const cat = aviso.category || "GENERAL";
    const isLongContent = (aviso.content || "").trim().length > 180;
    return (
      <article
        key={aviso.id}
        className={`bg-white rounded-xl border-2 shadow-sm overflow-hidden transition-all ${
          isLido ? "border-[#C8D5E8] bg-[#FAFBFD]" : "border-[#C8D5E8] hover:border-[#1B4F8A]"
        }`}
        aria-label={`Aviso: ${aviso.title}`}
      >
        <div className="p-4 sm:p-5">
          <div className="flex items-start justify-between gap-3 mb-2">
            <div className="flex items-start gap-2.5 flex-1 min-w-0">
              <Info size={18} className="mt-0.5 flex-shrink-0 text-[#1B4F8A]" aria-hidden />
              <div className="min-w-0">
                <h3 className="font-bold text-[#1A2332] text-base leading-snug">{aviso.title}</h3>
                <p className="text-xs text-[#1B4F8A] font-semibold mt-0.5">
                  {aviso.sender || "Coordenação Pedagógica"}
                </p>
              </div>
            </div>
            <span
              className={`inline-flex items-center px-2.5 py-1 text-xs font-bold rounded-full flex-shrink-0 ${
                cat === "URGENT"
                  ? "bg-[#FEE2E2] text-[#7B1C1C] border border-[#FCA5A5]"
                  : cat === "IMPORTANT"
                  ? "bg-[#FEF3C7] text-[#92400E] border border-[#FDE68A]"
                  : cat === "EVENT"
                  ? "bg-[#EEF2FF] text-[#4338CA] border border-[#C7D2FE]"
                  : "bg-[#EEF2F7] text-[#1A2332] border border-[#CBD5E1]"
              }`}
            >
              {cat === "URGENT"
                ? "Urgente"
                : cat === "IMPORTANT"
                ? "Importante"
                : cat === "EVENT"
                ? "Evento"
                : "Geral"}
            </span>
          </div>

          {aviso.tags && aviso.tags.length > 0 && (
            <div className="flex items-center gap-1.5 flex-wrap ml-7 mb-3">
              {aviso.tags.map((tag, idx) => (
                <span
                  key={idx}
                  style={{
                    color: readableTagColor(tag.color || "#1B4F8A"),
                    backgroundColor: tag.bg || (tag.color ? tag.color + "18" : "#EEF2F7"),
                    borderColor: tag.color || "#C8D5E8",
                  }}
                  className="inline-flex items-center px-2 py-0.5 text-[11px] font-bold rounded-md border"
                >
                  #{tag.label}
                </span>
              ))}
            </div>
          )}

          <p
            className={`text-sm text-[#4A5568] leading-relaxed ml-7 mb-4 ${
              isLongContent && !expanded ? "line-clamp-3" : ""
            }`}
          >
            {aviso.content}
          </p>

          <div className="flex items-center justify-between gap-3 flex-wrap ml-7 pt-3 border-t border-[#EEF2F7]">
            <div className="flex flex-wrap items-center gap-2">
              {isLongContent && (
                <button
                  type="button"
                  onClick={() =>
                    setExpandidos((prev) =>
                      prev.includes(aviso.id)
                        ? prev.filter((i) => i !== aviso.id)
                        : [...prev, aviso.id]
                    )
                  }
                  className="inline-flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 text-xs font-semibold text-[#1B4F8A] border border-[#1B4F8A] rounded-lg hover:bg-[#EEF2F7] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] transition-colors"
                >
                  <Eye size={12} aria-hidden />
                  {expanded ? "Recolher Texto" : "Ler Completo"}
                </button>
              )}

              {!isLido ? (
                <button
                  type="button"
                  onClick={() => handleMarcarComoLido(aviso.id)}
                  className="inline-flex items-center gap-1.5 min-h-[36px] px-3.5 py-1.5 text-xs font-bold text-white bg-[#1B4F8A] hover:bg-[#15407A] rounded-lg focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] shadow-sm transition-colors cursor-pointer"
                >
                  <CheckCircle size={13} aria-hidden />
                  Marcar Como Lido
                </button>
              ) : (
                <span className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-bold rounded-lg bg-[#E6F4EA] text-[#0B4622] border border-[#A3CFBB]">
                  <CheckCircle size={13} aria-hidden />
                  Lido
                </span>
              )}
            </div>
            <time className="text-xs text-[#5A6878] tabular-nums">
              Publicado em: {formatDatePtBr(aviso.date_published)}
            </time>
          </div>
        </div>
      </article>
    );
  };

  return (
    <div
      className="max-w-4xl mx-auto w-full px-4 sm:px-6 py-6 sm:py-8 outline-none"
      aria-label="Avisos e comunicados"
    >
      <BackLink label="Voltar ao Painel" onClick={() => onNavigate("dashboard")} />

      {toastMsg && (
        <div
          role="status"
          aria-live="polite"
          className="mb-5 p-4 rounded-xl font-bold text-sm bg-[#F0FFF4] border-2 border-[#1B6B3A] text-[#1B6B3A] shadow-md flex items-center gap-2"
        >
          <CheckCircle size={18} aria-hidden />
          <span>{toastMsg}</span>
        </div>
      )}

      {/* Cabeçalho com Seletor de Dependente */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-5">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-[#1A2332] font-['Source_Serif_4']">
            Avisos e Comunicados
          </h1>
          <p className="text-xs text-[#4A5568] mt-1">
            Mural de avisos institucionais e recados pedagógicos dos professores.
          </p>
        </div>

        {dependents.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 bg-white px-3 py-1.5 rounded-xl border border-[#C8D5E8] shadow-sm">
            {isStudentRole ? (
              <span className="text-xs font-bold text-[#1B4F8A]">
                Estudante:{" "}
                {(() => {
                  const own = dependents.find((dep) => dep.student_id === studentId);
                  return own ? `${own.name} (${own.classroom})` : "";
                })()}
              </span>
            ) : (
              <>
                <label htmlFor="avisos-student-select" className="text-xs font-bold text-[#1A2332]">
                  Estudante:
                </label>
                <select
                  id="avisos-student-select"
                  name="avisos_student_id"
                  value={studentId}
                  onChange={(e) => handleStudentChange(Number(e.target.value))}
                  className="min-h-[44px] sm:min-h-[24px] text-xs font-bold text-[#1B4F8A] bg-transparent focus:outline-none focus:ring-2 focus:ring-[#1B4F8A] rounded cursor-pointer"
                >
                  {dependents.map((dep) => (
                    <option key={dep.student_id} value={dep.student_id}>
                      {dep.name} ({dep.classroom})
                    </option>
                  ))}
                </select>
              </>
            )}
            <DisabilityPictograms
              disabilities={selectedStudent?.disabilities}
              studentName={selectedStudent?.name}
            />
          </div>
        )}
      </div>

      {/* Filtros de Busca, Categoria e Status (FE-13) */}
      <div className="bg-white rounded-xl border border-[#C8D5E8] p-4 mb-6 shadow-sm">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="flex flex-col gap-1">
            <label htmlFor="avisos-search" className="text-xs font-bold text-[#1A2332] uppercase tracking-wide">
              Buscar comunicado
            </label>
            <div className="relative">
              <Search
                size={15}
                className="absolute left-3 top-3.5 text-[#4A5568] pointer-events-none"
                aria-hidden="true"
              />
              <input
                id="avisos-search"
                name="avisos_search"
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Assunto, remetente ou tag..."
                className="w-full min-h-[44px] pl-9 pr-3 py-2 text-sm bg-[#EEF2F7] border-2 border-[#5A6878] rounded-lg text-[#1A2332] focus:outline-none focus:ring-2 focus:ring-[#1B4F8A]"
              />
            </div>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="avisos-category" className="text-xs font-bold text-[#1A2332] uppercase tracking-wide">
              Categoria
            </label>
            <select
              id="avisos-category"
              name="avisos_category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="w-full min-h-[44px] px-3 py-2 text-sm bg-[#EEF2F7] border-2 border-[#5A6878] rounded-lg text-[#1A2332] font-medium focus:outline-none focus:ring-2 focus:ring-[#1B4F8A]"
            >
              <option value="ALL">Todas as categorias</option>
              <option value="URGENT">Urgente</option>
              <option value="IMPORTANT">Importante</option>
              <option value="EVENT">Evento</option>
              <option value="GENERAL">Geral</option>
            </select>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="avisos-status" className="text-xs font-bold text-[#1A2332] uppercase tracking-wide">
              Status de leitura
            </label>
            <select
              id="avisos-status"
              name="avisos_status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as "ALL" | "UNREAD" | "READ")}
              className="w-full min-h-[44px] px-3 py-2 text-sm bg-[#EEF2F7] border-2 border-[#5A6878] rounded-lg text-[#1A2332] font-medium focus:outline-none focus:ring-2 focus:ring-[#1B4F8A]"
            >
              <option value="ALL">Todos ({filteredAvisos.length})</option>
              <option value="UNREAD">Não lidos ({naoLidos.length})</option>
              <option value="READ">Lidos ({avisosLidos.length})</option>
            </select>
          </div>
        </div>
      </div>

      <LoadErrorNotice message={loadError} onRetry={retry} />

      {/* Avisos Não Lidos */}
      {statusFilter !== "READ" && (
        <section aria-label="Avisos não lidos" className="space-y-4 mb-6" aria-busy={loading}>
          <h2 className="text-xs font-bold text-[#1A2332] uppercase tracking-widest flex items-center gap-2">
            <Bell size={14} className="text-[#1B4F8A]" aria-hidden />
            Comunicados Importantes ({naoLidos.length})
          </h2>

          {naoLidos.map((aviso) => renderAvisoCard(aviso, false))}

          {naoLidos.length === 0 && !loading && !loadError && (
            <div role="status" className="bg-white rounded-xl border border-[#C8D5E8] p-8 text-center shadow-sm">
              <CheckCircle size={32} className="text-[#1B6B3A] mx-auto mb-3" aria-hidden />
              <p className="font-bold text-[#1A2332] text-base">Tudo em dia!</p>
              <p className="text-xs text-[#4A5568] mt-1 flex flex-wrap items-center justify-center gap-1.5">
                <span>
                  Nenhum aviso não lido encontrado para <strong>{selectedStudent?.name || "o estudante"}</strong>
                </span>
                <DisabilityPictograms
                  disabilities={selectedStudent?.disabilities}
                  studentName={selectedStudent?.name}
                />
                <span>com os filtros selecionados.</span>
              </p>
            </div>
          )}
        </section>
      )}

      {/* Avisos Já Lidos */}
      {statusFilter !== "UNREAD" && avisosLidos.length > 0 && (
        <section aria-label="Avisos já lidos" className="space-y-4 mb-6 mt-8">
          <div className="px-1 font-bold text-xs text-[#1A2332] uppercase tracking-wider flex items-center justify-between border-t border-[#CBD5E1] pt-6">
            <span className="flex items-center gap-2">
              <CheckCircle size={15} className="text-[#1B6B3A]" aria-hidden />
              Avisos Já Lidos ({avisosLidos.length})
            </span>
            <span className="text-[#1B6B3A] font-semibold text-xs flex items-center gap-1">
              Confirmados
            </span>
          </div>

          <div className="space-y-4">
            {avisosLidos.map((a) => renderAvisoCard(a, true))}
          </div>
        </section>
      )}
    </div>
  );
}

// ─── Screen 6: Professor (Lançamento Acadêmico) ──────────────────────────────

function formatClassroomNamePtBr(name?: string | null): string {
  if (!name) return "9º Ano A - Manhã";
  return name
    .replace(/\bManha\b/gi, "Manhã")
    .replace(/\bMANHA\b/g, "Manhã")
    .replace(/\bTARDE\b/g, "Tarde")
    .replace(/\bNOITE\b/g, "Noite")
    .replace(/\bINTEGRAL\b/g, "Integral");
}

function ProfessorScreen({
  activeSection = "notas",
  onNavigate,
  onDataPublished,
  highContrast = false,
}: {
  activeSection?: "notas" | "frequencia" | "avisos" | "aee";
  onNavigate: (s: Screen) => void;
  onDataPublished: () => void;
  highContrast?: boolean;
}) {
  const [classes, setClasses] = useState<ClassroomScope[]>([]);
  const [selectedClassId, setSelectedClassId] = useState<number>(1);
  const [selectedSubject, setSelectedSubject] = useState<string>("Matemática");
  const tipoRegistro: "notas" | "frequencia" | "avisos" =
    activeSection === "frequencia"
      ? "frequencia"
      : activeSection === "avisos"
      ? "avisos"
      : "notas";

  // Seletores de Escopo
  const [selectedAno, setSelectedAno] = useState<string>("2026");
  const [selectedBimester, setSelectedBimester] = useState<string>("1º BM");
  const [selectedAssessment, setSelectedAssessment] = useState<string>("Avaliação 1");

  // Frequência Diária / Mensal e Consolidada (100% SQLite — FE-16)
  const [freqBimester, setFreqBimester] = useState<string>("1º BM");
  const [freqSelectedMonthIndex, setFreqSelectedMonthIndex] = useState<number>(2); // 2 = Março
  const [showScheduleConfigModal, setShowScheduleConfigModal] = useState<boolean>(false);
  const [savingSchedule, setSavingSchedule] = useState<boolean>(false);
  const [scheduleConfig, setScheduleConfig] = useState<ClassScheduleConfig>({
    classroomId: 1,
    subject: "Matemática",
    bimester: "1º BM",
    academicYear: 2026,
    startDate: "2026-02-01",
    endDate: "2026-12-18",
    lessonDuration: 50,
    weeklyDays: [1, 3, 5],
    dailyLessons: {
      1: { lessonCount: 2, slotsText: "1º e 2º tempos (07:30 - 09:10)", startTime: "07:30", endTime: "09:10" },
      2: { lessonCount: 2, slotsText: "1º e 2º tempos (07:30 - 09:10)", startTime: "07:30", endTime: "09:10" },
      3: { lessonCount: 2, slotsText: "1º e 2º tempos (07:30 - 09:10)", startTime: "07:30", endTime: "09:10" },
      4: { lessonCount: 2, slotsText: "1º e 2º tempos (07:30 - 09:10)", startTime: "07:30", endTime: "09:10" },
      5: { lessonCount: 1, slotsText: "1º tempo (07:30 - 08:20)", startTime: "07:30", endTime: "08:20" },
      6: { lessonCount: 2, slotsText: "1º e 2º tempos (08:00 - 09:40)", startTime: "08:00", endTime: "09:40" },
    },
    exceptions: [],
  });

  // Modal Exceção Form Fields
  const [newExcDate, setNewExcDate] = useState<string>(() => new Date().toISOString().slice(0, 10));
  const [newExcType, setNewExcType] = useState<"NO_CLASS" | "EXTRA">("NO_CLASS");
  const [newExcReason, setNewExcReason] = useState<string>("");
  const [newExcLessons, setNewExcLessons] = useState<number>(2);

  // Registro de Presença Mensal + Justificativas Editáveis (FE-16)
  const [studentMonthlyAttendance, setStudentMonthlyAttendance] = useState<
    Record<number, Record<string, string>>
  >({});
  const [attendanceJustifications, setAttendanceJustifications] = useState<
    Record<string, string>
  >({});
  const [consolidatedByBimester, setConsolidatedByBimester] = useState<
    Record<
      number,
      Record<
        "b1" | "b2" | "b3" | "b4",
        { classes: number; presences: number; absences: number; justified: number; rate: number | null }
      >
    >
  >({});
  const [loadingAttendance, setLoadingAttendance] = useState<boolean>(false);

  // Dados carregados do backend (consulta consolidada — elimina N+1 — FE-20)
  const [allAssessments, setAllAssessments] = useState<AssessmentDetailItem[]>([]);
  const [studentGradesMap, setStudentGradesMap] = useState<Record<number, Record<number, number | null>>>({});
  const [studentBimesterAverages, setStudentBimesterAverages] = useState<Record<number, Record<string, number | null>>>({});
  const [editScores, setEditScores] = useState<Record<number, string>>({});
  // FE-16: o que o docente digitou ou marcou e ainda não publicou
  const [gradesDirty, setGradesDirty] = useState(false);
  const [attendanceDirty, setAttendanceDirty] = useState(false);
  useUnsavedChanges("docente-notas", gradesDirty, "Há notas digitadas que ainda não foram publicadas.");
  useUnsavedChanges("docente-chamada", attendanceDirty, "Há marcações de chamada que ainda não foram publicadas.");

  // Avisos e Comunicados
  const [teacherAnnouncements, setTeacherAnnouncements] = useState<AnnouncementItem[]>([]);
  const [annFilterTarget, setAnnFilterTarget] = useState<string>("Todos os Destinatários");
  const [annFilterCategory, setAnnFilterCategory] = useState<string>("Todas as Prioridades");
  const [showAnnModal, setShowAnnModal] = useState<boolean>(false);
  const [isEditingAnn, setIsEditingAnn] = useState<boolean>(false);
  const [editingAnnId, setEditingAnnId] = useState<number | null>(null);

  // Form Fields do Modal de Avisos (emissor restrito ao perfil docente — FE-19)
  const [annTitle, setAnnTitle] = useState<string>("");
  const [annContent, setAnnContent] = useState<string>("");
  const [annCategory, setAnnCategory] = useState<"GENERAL" | "IMPORTANT" | "URGENT" | "EVENT">("GENERAL");
  const [annTargetType, setAnnTargetType] = useState<"CLASSROOM" | "STUDENT" | "ALL">("CLASSROOM");
  const [annStudentId, setAnnStudentId] = useState<number | null>(null);
  const [annSelectedTags, setAnnSelectedTags] = useState<AnnouncementTag[]>([]);
  const [customTagInput, setCustomTagInput] = useState<string>("");
  const [customTagColor, setCustomTagColor] = useState<string>("#1B4F8A");
  const [isSavingAnn, setIsSavingAnn] = useState<boolean>(false);

  // Modais e Feedback
  const [showModal, setShowModal] = useState(false);
  const [showAddAvModal, setShowAddAvModal] = useState(false);
  const [newAvTitle, setNewAvTitle] = useState("Avaliação 2");
  const [newAvType, setNewAvType] = useState("Trabalho");
  const [newAvWeight, setNewAvWeight] = useState("1.0");
  const [newAvDesc, setNewAvDesc] = useState("");
  const [isAddingAv, setIsAddingAv] = useState(false);

  // Edição da Avaliação Selecionada
  const [showEditAvModal, setShowEditAvModal] = useState(false);
  const [editAvTitle, setEditAvTitle] = useState("");
  const [editAvType, setEditAvType] = useState("Prova");
  const [editAvWeight, setEditAvWeight] = useState("1.0");
  const [editAvDesc, setEditAvDesc] = useState("");
  const [isEditingAv, setIsEditingAv] = useState(false);

  // Diálogos de Confirmação Acessíveis (FE-19)
  const [confirmClearDay, setConfirmClearDay] = useState<{
    dateStr: string;
    dayNumber: number;
    weekdayShort: string;
    lessonCount: number;
  } | null>(null);
  const [confirmDeleteAnn, setConfirmDeleteAnn] = useState<AnnouncementItem | null>(null);

  const [toastState, setToastState] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [loading, setLoading] = useState(false);

  const showToast = (type: "success" | "error", text: string) => {
    setToastState({ type, text });
    window.setTimeout(() => {
      setToastState((curr) => (curr?.text === text ? null : curr));
    }, 5000);
  };

  // Focus Traps Acessíveis para todos os modais (WCAG 2.1.2 / 2.4.3)
  const annModalRef = useModalFocusTrap(showAnnModal, () => setShowAnnModal(false));
  const addAvModalRef = useModalFocusTrap(showAddAvModal, () => setShowAddAvModal(false));
  const editAvModalRef = useModalFocusTrap(showEditAvModal, () => setShowEditAvModal(false));
  const scheduleModalRef = useModalFocusTrap(showScheduleConfigModal, () => setShowScheduleConfigModal(false));
  const confirmModalRef = useModalFocusTrap(showModal, () => setShowModal(false));

  const bimKeyMap: Record<string, string> = {
    "1º BM": "PRIMEIRO",
    "2º BM": "SEGUNDO",
    "3º BM": "TERCEIRO",
    "4º BM": "QUARTO",
  };
  const enumToBimLabel: Record<string, string> = {
    PRIMEIRO: "1º BM",
    SEGUNDO: "2º BM",
    TERCEIRO: "3º BM",
    QUARTO: "4º BM",
  };

  const STANDARD_TAGS: AnnouncementTag[] = [
    { label: "Reunião de Pais", color: "#1B4F8A", bg: "#EEF2F7" },
    { label: "Recuperação Paralela", color: "#D97706", bg: "#FFFBEB" },
    { label: "Plantão de Dúvidas", color: "#8B5CF6", bg: "#F5F3FF" },
    { label: "Tarefa de Casa", color: "#2563EB", bg: "#EFF6FF" },
    { label: "Entrega de Trabalhos", color: "#0D9488", bg: "#F0FDFA" },
    { label: "Comportamento / Elogio", color: "#059669", bg: "#ECFDF5" },
    { label: "Evento Escolar", color: "#6366F1", bg: "#EEF2FF" },
    { label: "Saúde / Vacinação", color: "#10B981", bg: "#ECFDF5" },
  ];

  const COLOR_PALETTE = [
    { label: "Azul TrAcEs", color: "#1B4F8A" },
    { label: "Verde Esmeralda", color: "#059669" },
    { label: "Laranja Âmbar", color: "#D97706" },
    { label: "Roxo Real", color: "#7C3AED" },
    { label: "Vermelho Coral", color: "#DC2626" },
    { label: "Índigo", color: "#4F46E5" },
    { label: "Grafite", color: "#374151" },
  ];

  const yearNum = parseInt(selectedAno, 10) || 2026;

  // Carregar Turmas, Avaliações/Notas (1 endpoint consolidado — FE-18/FE-20) e Avisos
  const reloadData = async () => {
    setLoading(true);
    try {
      const clsData = await tracesApi.getTeacherClasses(1);
      setClasses(clsData);
      const currentCls = clsData.find((c) => c.classroom_id === selectedClassId) || clsData[0];
      const activeCid = currentCls?.classroom_id || selectedClassId;
      if (currentCls && currentCls.classroom_id !== selectedClassId) {
        setSelectedClassId(currentCls.classroom_id);
      }

      const [consolidatedGrades, annList] = await Promise.all([
        tracesApi.getTeacherClassroomGrades(activeCid, selectedSubject, yearNum),
        tracesApi.getTeacherAnnouncements(activeCid),
      ]);

      setTeacherAnnouncements(annList);

      // Mapear avaliações sequenciais por bimestre
      const bimCounter: Record<string, number> = {};
      const mappedAssessments: AssessmentDetailItem[] = (consolidatedGrades.assessments || []).map((a) => {
        bimCounter[a.bimester] = (bimCounter[a.bimester] || 0) + 1;
        return {
          id: a.assessment_id,
          assessment_id: a.assessment_id,
          seq_title: `Avaliação ${bimCounter[a.bimester]}`,
          title: a.title,
          type: a.assessment_type,
          description: a.description || "",
          max_score: a.max_score,
          weight: a.weight,
          score: 0,
          status: "Aprovado",
          date: a.assessment_date,
          bimester: a.bimester,
        };
      });
      setAllAssessments(mappedAssessments);

      // Montar mapa de notas e médias ponderadas sem N+1
      const gradesMap: Record<number, Record<number, number | null>> = {};
      const bimAvgMap: Record<number, Record<string, number | null>> = {};

      for (const st of consolidatedGrades.students || []) {
        gradesMap[st.student_id] = {};
        bimAvgMap[st.student_id] = { "1º BM": null, "2º BM": null, "3º BM": null, "4º BM": null };

        for (const [aidStr, scoreVal] of Object.entries(st.grades || {})) {
          gradesMap[st.student_id][Number(aidStr)] = Number(scoreVal);
        }

        // Calcular média ponderada por bimestre
        for (const [bimEnum, bimLbl] of Object.entries(enumToBimLabel)) {
          const bimAvs = mappedAssessments.filter((a) => a.bimester === bimEnum);
          let weightedSum = 0;
          let weightTotal = 0;
          for (const av of bimAvs) {
            const sc = gradesMap[st.student_id][av.assessment_id];
            if (sc !== null && sc !== undefined) {
              const w = av.weight || 1.0;
              weightedSum += sc * w;
              weightTotal += w;
            }
          }
          bimAvgMap[st.student_id][bimLbl] = weightTotal > 0 ? weightedSum / weightTotal : null;
        }
      }

      setStudentGradesMap(gradesMap);
      setStudentBimesterAverages(bimAvgMap);
    } catch (err: any) {
      showToast("error", `Erro ao carregar dados do docente: ${err?.message || "falha de comunicação."}`);
    } finally {
      setLoading(false);
    }
  };

  // FE-18: selectedAno agora dispara recarregamento real
  useEffect(() => {
    void reloadData();
  }, [selectedSubject, selectedClassId, selectedAno]);

  // FE-16: Carregar grade horária e exceções reais do SQLite
  useEffect(() => {
    let active = true;
    tracesApi
      .getTeacherSchedules(selectedClassId, selectedSubject)
      .then((sched) => {
        if (!active || !sched) return;
        const activeWeekdays = (sched.weekdays || [])
          .filter((w) => w.lessons_count > 0)
          .map((w) => w.weekday)
          .sort((a, b) => a - b);

        setScheduleConfig((prev) => {
          const nextDaily = { ...prev.dailyLessons };
          for (const w of sched.weekdays || []) {
            const cnt = w.lessons_count || 1;
            nextDaily[w.weekday] = {
              ...(nextDaily[w.weekday] || { startTime: "07:30", endTime: "09:10" }),
              lessonCount: cnt,
              slotsText:
                cnt === 1
                  ? "1º tempo (07:30 - 08:20)"
                  : cnt === 2
                  ? "1º e 2º tempos (07:30 - 09:10)"
                  : `${cnt} tempos de aula`,
            };
          }
          return {
            ...prev,
            classroomId: selectedClassId,
            subject: selectedSubject,
            academicYear: yearNum,
            startDate: sched.valid_from || prev.startDate,
            endDate: sched.valid_until || prev.endDate,
            weeklyDays: activeWeekdays.length > 0 ? activeWeekdays : prev.weeklyDays,
            dailyLessons: nextDaily,
            exceptions: (sched.exceptions || []).map((ex) => ({
              id: String(ex.exception_id),
              date: ex.exception_date,
              type: ex.lessons_count === 0 ? "NO_CLASS" : "EXTRA",
              reason: ex.reason || (ex.lessons_count === 0 ? "Sem Aula / Feriado" : "Aula Extra"),
              lessonCount: ex.lessons_count > 0 ? ex.lessons_count : undefined,
            })),
          };
        });
      })
      .catch(() => {
        // Mantém configuração padrão até o docente salvar
      });
    return () => {
      active = false;
    };
  }, [selectedClassId, selectedSubject, yearNum]);

  const currentClass = classes.find((c) => c.classroom_id === selectedClassId) || classes[0];
  const students = currentClass?.students || [];

  // Filtrar avaliações para o bimestre selecionado
  const currentBimEnum = bimKeyMap[selectedBimester] || "PRIMEIRO";
  const bimesterAssessments = allAssessments.filter((a) => a.bimester === currentBimEnum);

  const assessmentOptions =
    selectedBimester === "Consolidado"
      ? ["Todas"]
      : bimesterAssessments.length > 0
      ? [...bimesterAssessments.map((a) => a.seq_title || a.title), "Todas"]
      : ["Todas"];

  useEffect(() => {
    if (selectedBimester === "Consolidado") {
      setSelectedAssessment("Todas");
    } else if (!assessmentOptions.includes(selectedAssessment)) {
      setSelectedAssessment(assessmentOptions[0] || "Todas");
    }
  }, [selectedBimester, allAssessments]);

  const activeAssessmentObj = bimesterAssessments.find(
    (a) => (a.seq_title || a.title) === selectedAssessment
  );

  useEffect(() => {
    if (activeAssessmentObj) {
      const initialEdits: Record<number, string> = {};
      students.forEach((st) => {
        const score = studentGradesMap[st.student_id]?.[activeAssessmentObj.assessment_id];
        initialEdits[st.student_id] = score !== null && score !== undefined ? score.toString() : "";
      });
      setEditScores(initialEdits);
      setGradesDirty(false);
    }
  }, [selectedAssessment, selectedBimester, studentGradesMap, selectedSubject]);

  const handleEditScoreChange = (studentId: number, val: string) => {
    setGradesDirty(true);
    setEditScores((prev) => ({ ...prev, [studentId]: val }));
  };

  const notaValida = (val: string): boolean | null => {
    if (!val) return null;
    const n = parseFloat(val);
    return !isNaN(n) && n >= 0 && n <= 10.0;
  };

  const handleOpenAddAssessmentModal = () => {
    const nextNum = bimesterAssessments.length + 1;
    setNewAvTitle(`Avaliação ${nextNum}`);
    setNewAvType("Trabalho");
    setNewAvWeight("1.0");
    setNewAvDesc("");
    setShowAddAvModal(true);
  };

  const handleSaveNewAssessmentForClass = async () => {
    setIsAddingAv(true);
    try {
      const res = await tracesApi.addAssessment({
        subject: selectedSubject,
        bimester: currentBimEnum,
        academic_year: yearNum,
        title: newAvTitle || `Avaliação ${bimesterAssessments.length + 1}`,
        assessment_type:
          newAvType === "Prova"
            ? "PROVA"
            : newAvType === "Atividade Prática"
            ? "ATIVIDADE_PRATICA"
            : newAvType === "Seminário"
            ? "SEMINARIO"
            : "TRABALHO",
        weight: parseFloat(newAvWeight) || 1.0,
        description: newAvDesc || `${newAvTitle} de ${selectedSubject}`,
        graded_by: "Prof. Carlos Mendes",
      });

      setShowAddAvModal(false);
      showToast(
        "success",
        `${res.title || "Nova avaliação"} criada para a turma no ${selectedBimester}! Digite as notas abaixo.`
      );
      await reloadData();
      setSelectedAssessment(res.seq_title || res.title || `Avaliação ${bimesterAssessments.length + 1}`);
    } catch (err: any) {
      showToast("error", `Erro ao criar avaliação: ${err.message}`);
    } finally {
      setIsAddingAv(false);
    }
  };

  const handleOpenEditAssessmentModal = () => {
    if (!activeAssessmentObj) return;
    setEditAvTitle(activeAssessmentObj.title || activeAssessmentObj.seq_title || "Avaliação 1");
    setEditAvType(
      activeAssessmentObj.type === "PROVA"
        ? "Prova"
        : activeAssessmentObj.type === "ATIVIDADE_PRATICA"
        ? "Atividade Prática"
        : activeAssessmentObj.type === "SEMINARIO"
        ? "Seminário"
        : "Trabalho"
    );
    setEditAvWeight(activeAssessmentObj.weight.toString());
    setEditAvDesc(activeAssessmentObj.description || "");
    setShowEditAvModal(true);
  };

  const handleSaveEditAssessment = async () => {
    if (!activeAssessmentObj) return;
    setIsEditingAv(true);
    try {
      const typeFormatted =
        editAvType === "Prova"
          ? "PROVA"
          : editAvType === "Atividade Prática"
          ? "ATIVIDADE_PRATICA"
          : editAvType === "Seminário"
          ? "SEMINARIO"
          : "TRABALHO";

      await tracesApi.updateAssessment(activeAssessmentObj.assessment_id, {
        title: editAvTitle || activeAssessmentObj.title,
        assessment_type: typeFormatted,
        weight: parseFloat(editAvWeight) || 1.0,
        description: editAvDesc,
      });

      setShowEditAvModal(false);
      showToast("success", `${selectedAssessment} atualizada com sucesso no banco de dados.`);
      await reloadData();
    } catch (err: any) {
      showToast("error", `Erro ao atualizar avaliação: ${err.message}`);
    } finally {
      setIsEditingAv(false);
    }
  };

  // Avisos — Emissor sempre PROFESSOR (sem impersonação — FE-19)
  const handleOpenCreateAnnModal = () => {
    setIsEditingAnn(false);
    setEditingAnnId(null);
    setAnnTitle("");
    setAnnContent("");
    setAnnCategory("GENERAL");
    setAnnTargetType("CLASSROOM");
    setAnnStudentId(students[0]?.student_id || null);
    setAnnSelectedTags([]);
    setCustomTagInput("");
    setCustomTagColor("#1B4F8A");
    setShowAnnModal(true);
  };

  const handleOpenEditAnnModal = (ann: AnnouncementItem) => {
    setIsEditingAnn(true);
    setEditingAnnId(ann.id);
    setAnnTitle(ann.title);
    setAnnContent(ann.content);
    setAnnCategory(ann.category || "GENERAL");
    setAnnTargetType(ann.target_type || "CLASSROOM");
    setAnnStudentId(ann.student_id || students[0]?.student_id || null);
    setAnnSelectedTags(ann.tags || []);
    setCustomTagInput("");
    setCustomTagColor("#1B4F8A");
    setShowAnnModal(true);
  };

  const handleToggleTag = (tag: AnnouncementTag) => {
    if (annSelectedTags.some((t) => t.label.toLowerCase() === tag.label.toLowerCase())) {
      setAnnSelectedTags((prev) => prev.filter((t) => t.label.toLowerCase() !== tag.label.toLowerCase()));
    } else {
      setAnnSelectedTags((prev) => [...prev, tag]);
    }
  };

  const handleAddCustomTag = () => {
    const trimmed = customTagInput.trim();
    if (!trimmed) return;
    if (annSelectedTags.some((t) => t.label.toLowerCase() === trimmed.toLowerCase())) {
      setCustomTagInput("");
      return;
    }
    setAnnSelectedTags((prev) => [
      ...prev,
      { label: trimmed, color: customTagColor, bg: `${customTagColor}18` },
    ]);
    setCustomTagInput("");
  };

  const handleRemoveTag = (labelToRemove: string) => {
    setAnnSelectedTags((prev) => prev.filter((t) => t.label !== labelToRemove));
  };

  const handleSaveAnnouncement = async () => {
    if (!annTitle.trim()) {
      showToast("error", "O título do aviso é obrigatório.");
      return;
    }
    if (!annContent.trim()) {
      showToast("error", "O conteúdo do aviso é obrigatório.");
      return;
    }

    setIsSavingAnn(true);
    try {
      const payload: CreateAnnouncementPayload = {
        title: annTitle.trim(),
        content: annContent.trim(),
        category: annCategory,
        sender_role: "PROFESSOR",
        sender_name: "Prof. Carlos Mendes",
        target_type: annTargetType,
        classroom_id: annTargetType === "ALL" ? null : selectedClassId,
        student_id: annTargetType === "STUDENT" ? annStudentId : null,
        subject: selectedSubject,
        tags: annSelectedTags,
      };

      if (isEditingAnn && editingAnnId) {
        await tracesApi.updateAnnouncement(editingAnnId, payload);
        showToast("success", "Aviso atualizado com sucesso no mural!");
      } else {
        await tracesApi.createAnnouncement(payload);
        showToast("success", "Novo aviso publicado com sucesso no mural escolar!");
      }

      setShowAnnModal(false);
      await reloadData();
      onDataPublished();
    } catch (err: any) {
      showToast("error", `Erro ao salvar aviso: ${err.message}`);
    } finally {
      setIsSavingAnn(false);
    }
  };

  const handleConfirmDeleteAnnouncement = async () => {
    if (!confirmDeleteAnn) return;
    const target = confirmDeleteAnn;
    setConfirmDeleteAnn(null);
    try {
      await tracesApi.deleteAnnouncement(target.id);
      showToast("success", `Aviso "${target.title}" excluído com sucesso.`);
      await reloadData();
      onDataPublished();
    } catch (err: any) {
      showToast("error", `Erro ao excluir aviso: ${err.message}`);
    }
  };

  // Handlers SQLite para o Modal de Horários e Exceções (FE-16)
  const handleAddException = async () => {
    if (!newExcDate) return;
    try {
      const saved = await tracesApi.createTeacherScheduleException({
        classroom_id: selectedClassId,
        subject: selectedSubject,
        exception_date: newExcDate,
        lessons_count: newExcType === "NO_CLASS" ? 0 : newExcLessons || 2,
        reason: newExcReason.trim() || (newExcType === "NO_CLASS" ? "Feriado / Recesso" : "Aula Extra"),
      });
      const mapped: ScheduleException = {
        id: String(saved.exception_id),
        date: saved.exception_date,
        type: saved.lessons_count === 0 ? "NO_CLASS" : "EXTRA",
        reason: saved.reason || (saved.lessons_count === 0 ? "Sem Aula" : "Aula Extra"),
        lessonCount: saved.lessons_count > 0 ? saved.lessons_count : undefined,
      };
      setScheduleConfig((prev) => ({
        ...prev,
        exceptions: [...prev.exceptions.filter((e) => e.date !== mapped.date), mapped],
      }));
      setNewExcReason("");
      showToast("success", `Exceção (${mapped.reason}) salva para ${formatDatePtBr(mapped.date)}.`);
    } catch (err: any) {
      showToast("error", `Erro ao salvar exceção: ${err.message}`);
    }
  };

  const handleRemoveException = async (id: string) => {
    const numericId = Number(id);
    try {
      if (!Number.isNaN(numericId) && numericId > 0) {
        await tracesApi.deleteTeacherScheduleException(numericId);
      }
      setScheduleConfig((prev) => ({
        ...prev,
        exceptions: prev.exceptions.filter((e) => e.id !== id),
      }));
      showToast("success", "Exceção removida da grade horária.");
    } catch (err: any) {
      showToast("error", `Erro ao remover exceção: ${err.message}`);
    }
  };

  const handleSaveScheduleToBackend = async () => {
    setSavingSchedule(true);
    try {
      const weekdaysPayload = scheduleConfig.weeklyDays.map((dayNum) => ({
        weekday: dayNum,
        lessons_count: scheduleConfig.dailyLessons[dayNum]?.lessonCount || 2,
      }));
      await tracesApi.saveTeacherSchedules({
        classroom_id: selectedClassId,
        subject: selectedSubject,
        valid_from: scheduleConfig.startDate || null,
        valid_until: scheduleConfig.endDate || null,
        weekdays: weekdaysPayload,
      });
      setShowScheduleConfigModal(false);
      showToast("success", "Grade horária e vigência salvas com sucesso!");
    } catch (err: any) {
      showToast("error", `Erro ao salvar grade horária: ${err.message}`);
    } finally {
      setSavingSchedule(false);
    }
  };

  const handleToggleWeeklyDay = (dayNum: number) => {
    setScheduleConfig((prev) => {
      const exists = prev.weeklyDays.includes(dayNum);
      const updatedDays = exists
        ? prev.weeklyDays.filter((d) => d !== dayNum)
        : [...prev.weeklyDays, dayNum].sort();
      return { ...prev, weeklyDays: updatedDays };
    });
  };

  const bimesterMonthsMap: Record<string, { index: number; name: string }[]> = {
    "1º BM": [
      { index: 1, name: "Fevereiro" },
      { index: 2, name: "Março" },
      { index: 3, name: "Abril" },
    ],
    "2º BM": [
      { index: 4, name: "Maio" },
      { index: 5, name: "Junho" },
      { index: 6, name: "Julho" },
    ],
    "3º BM": [
      { index: 7, name: "Agosto" },
      { index: 8, name: "Setembro" },
      { index: 9, name: "Outubro" },
    ],
    "4º BM": [
      { index: 9, name: "Outubro" },
      { index: 10, name: "Novembro" },
      { index: 11, name: "Dezembro" },
    ],
  };

  useEffect(() => {
    if (freqBimester !== "Consolidado") {
      const months = bimesterMonthsMap[freqBimester];
      if (months && months.length > 0 && !months.some((m) => m.index === freqSelectedMonthIndex)) {
        setFreqSelectedMonthIndex(months[0].index);
      }
    }
  }, [freqBimester]);

  const currentMonthObj =
    (bimesterMonthsMap[freqBimester] || bimesterMonthsMap["1º BM"]).find(
      (m) => m.index === freqSelectedMonthIndex
    ) || (bimesterMonthsMap[freqBimester] || bimesterMonthsMap["1º BM"])[0];

  const monthIdx = currentMonthObj?.index ?? 2;

  // FE-15: lançamentos do mês vindos da API (mesma fonte da família) e totais publicados por aluno
  const [outsideScheduleDays, setOutsideScheduleDays] = useState<{ dateStr: string; lessonCount: number }[]>([]);
  const [monthlyApiStats, setMonthlyApiStats] = useState<
    Record<number, { totalLessons: number; presences: number; absences: number; justifiedAbsences: number; rate: number | null }>
  >({});
  const [attendanceReloadKey, setAttendanceReloadKey] = useState(0);
  // FE-17: chamada do dia (lista) como modo principal; a grade do mês fica para consulta
  const [attendanceView, setAttendanceView] = useState<"dia" | "mes">("dia");
  const [chamadaDia, setChamadaDia] = useState<string | null>(null);

  const scheduledClassDays = React.useMemo(() => {
    const daysInMonth = new Date(yearNum, monthIdx + 1, 0).getDate();
    const days: {
      dateStr: string;
      dayNumber: number;
      weekdayShort: string;
      lessonCount: number;
      slotsText: string;
      isExtra?: boolean;
      extraReason?: string;
      outsideSchedule?: boolean;
    }[] = [];

    const weekdayNames = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];

    for (let d = 1; d <= daysInMonth; d++) {
      const dateObj = new Date(yearNum, monthIdx, d);
      const dayOfWeek = dateObj.getDay();
      const dateStr = `${yearNum}-${String(monthIdx + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;

      if (scheduleConfig.exceptions.some((e) => e.date === dateStr && e.type === "NO_CLASS")) {
        continue;
      }
      const extra = scheduleConfig.exceptions.find((e) => e.date === dateStr && e.type === "EXTRA");
      if (extra) {
        days.push({
          dateStr,
          dayNumber: d,
          weekdayShort: weekdayNames[dayOfWeek],
          lessonCount: extra.lessonCount || 2,
          slotsText: `Aula Extra (${extra.lessonCount || 2}T)`,
          isExtra: true,
          extraReason: extra.reason,
        });
        continue;
      }

      if (scheduleConfig.weeklyDays.includes(dayOfWeek)) {
        const dConfig = scheduleConfig.dailyLessons[dayOfWeek] || {
          lessonCount: 2,
          slotsText: "1º e 2º tempos (07:30 - 09:10)",
        };
        days.push({
          dateStr,
          dayNumber: d,
          weekdayShort: weekdayNames[dayOfWeek],
          lessonCount: dConfig.lessonCount,
          slotsText: dConfig.slotsText,
        });
      }
    }
    return days;
  }, [yearNum, monthIdx, scheduleConfig]);

  // FE-15: dias com lançamento fora da grade configurada aparecem sinalizados (não são descartados)
  const activeClassDays = React.useMemo(() => {
    const weekdayNames = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
    const known = new Set(scheduledClassDays.map((d) => d.dateStr));
    const extras: typeof scheduledClassDays = outsideScheduleDays
      .filter((d) => !known.has(d.dateStr))
      .map((d) => {
        const [y, m, dd] = d.dateStr.split("-").map(Number);
        return {
          dateStr: d.dateStr,
          dayNumber: dd,
          weekdayShort: weekdayNames[new Date(y, m - 1, dd).getDay()],
          lessonCount: d.lessonCount,
          slotsText: "Fora da grade configurada",
          isExtra: false,
          outsideSchedule: true,
        };
      });
    return [...scheduledClassDays, ...extras].sort((a, b) => a.dateStr.localeCompare(b.dateStr));
  }, [scheduledClassDays, outsideScheduleDays]);

  // FE-15 / FE-16: chamada do mês inteiro (uma requisição) + consolidado publicado por aluno
  useEffect(() => {
    if (tipoRegistro !== "frequencia" || freqBimester === "Consolidado") {
      return;
    }
    let active = true;
    setLoadingAttendance(true);
    const month = monthIdx + 1;

    Promise.all([
      tracesApi.getTeacherAttendanceMonthly(selectedClassId, selectedSubject, month, yearNum).catch(() => null),
      tracesApi.getTeacherAttendanceConsolidated(selectedClassId, selectedSubject, month, yearNum).catch(() => null),
    ])
      .then(([monthly, consolidated]) => {
        if (!active) return;
        const nextMap: Record<number, Record<string, string>> = {};
        const nextJust: Record<string, string> = {};
        const lessonsByDate = new Map<string, number>();
        const scheduledLessons = new Map(scheduledClassDays.map((d) => [d.dateStr, d.lessonCount]));

        for (const rec of monthly?.records || []) {
          const day = { dateStr: rec.date, lessonCount: scheduledLessons.get(rec.date) || rec.lessons_count || 1 };
          lessonsByDate.set(rec.date, Math.max(lessonsByDate.get(rec.date) || 0, rec.lessons_count || 1));
          {
            if (!nextMap[rec.student_id]) nextMap[rec.student_id] = {};
            const totalL = rec.lessons_count || day.lessonCount || 1;
            const presL =
              rec.present_lessons !== undefined && rec.present_lessons !== null
                ? rec.present_lessons
                : rec.is_present
                ? totalL
                : 0;
            const absL =
              rec.absent_lessons !== undefined && rec.absent_lessons !== null
                ? rec.absent_lessons
                : rec.is_present
                ? 0
                : totalL;

            if ((rec.is_justified ?? (rec as any).justified) && absL > 0) {
              nextMap[rec.student_id][day.dateStr] = `${absL}FJ`;
              if (rec.justification) {
                nextJust[`${rec.student_id}_${day.dateStr}`] = rec.justification;
              }
            } else if (presL > 0 && absL > 0) {
              nextMap[rec.student_id][day.dateStr] = `${presL}P ${absL}F`;
            } else if (absL > 0) {
              nextMap[rec.student_id][day.dateStr] = `${absL}F`;
            } else {
              nextMap[rec.student_id][day.dateStr] = `${presL || totalL}P`;
            }
          }
        }
        setStudentMonthlyAttendance(nextMap);
        setAttendanceJustifications((prev) => ({ ...prev, ...nextJust }));
        setAttendanceDirty(false);
        setOutsideScheduleDays(
          Array.from(lessonsByDate.entries())
            .filter(([dateStr]) => !scheduledLessons.has(dateStr))
            .map(([dateStr, lessonCount]) => ({ dateStr, lessonCount }))
        );
        const statsMap: typeof monthlyApiStats = {};
        for (const row of consolidated?.students || []) {
          statsMap[row.student_id] = {
            totalLessons: row.total_lessons,
            presences: row.present_lessons,
            absences: row.unjustified_absences,
            justifiedAbsences: row.justified_absences,
            rate: row.attendance_rate,
          };
        }
        setMonthlyApiStats(statsMap);
      })
      .finally(() => {
        if (active) setLoadingAttendance(false);
      });

    return () => {
      active = false;
    };
  }, [tipoRegistro, freqBimester, selectedClassId, selectedSubject, yearNum, monthIdx, scheduledClassDays, attendanceReloadKey]);

  // FE-16: Carregar Consolidado Anual REAL do SQLite (zero dados hardcoded 48/50)
  useEffect(() => {
    if (tipoRegistro !== "frequencia" || freqBimester !== "Consolidado") return;
    let active = true;
    setLoadingAttendance(true);

    const bimMonths: { key: "b1" | "b2" | "b3" | "b4"; months: number[] }[] = [
      { key: "b1", months: [1, 2, 3, 4] },
      { key: "b2", months: [5, 6, 7] },
      { key: "b3", months: [8, 9, 10] },
      { key: "b4", months: [11, 12] },
    ];

    Promise.all(
      bimMonths.map(async ({ key, months }) => {
        const responses = await Promise.all(
          months.map((m) =>
            tracesApi
              .getTeacherAttendanceConsolidated(selectedClassId, selectedSubject, m, yearNum)
              .catch(() => null)
          )
        );
        return { key, responses };
      })
    )
      .then((results) => {
        if (!active) return;
        const map: Record<
          number,
          Record<
            "b1" | "b2" | "b3" | "b4",
            { classes: number; presences: number; absences: number; justified: number; rate: number | null }
          >
        > = {};

        for (const { key, responses } of results) {
          for (const resp of responses) {
            if (!resp?.students) continue;
            for (const row of resp.students) {
              if (!map[row.student_id]) {
                map[row.student_id] = {
                  b1: { classes: 0, presences: 0, absences: 0, justified: 0, rate: null },
                  b2: { classes: 0, presences: 0, absences: 0, justified: 0, rate: null },
                  b3: { classes: 0, presences: 0, absences: 0, justified: 0, rate: null },
                  b4: { classes: 0, presences: 0, absences: 0, justified: 0, rate: null },
                };
              }
              const bucket = map[row.student_id][key];
              bucket.classes += row.total_lessons || 0;
              bucket.presences += row.present_lessons || 0;
              bucket.absences += row.unjustified_absences || 0;
              bucket.justified += row.justified_absences || 0;
              bucket.rate =
                bucket.classes > 0
                  ? Math.round(((bucket.presences + bucket.justified) / bucket.classes) * 100)
                  : null;
            }
          }
        }
        setConsolidatedByBimester(map);
      })
      .finally(() => {
        if (active) setLoadingAttendance(false);
      });

    return () => {
      active = false;
    };
  }, [tipoRegistro, freqBimester, selectedClassId, selectedSubject, yearNum]);

  const todayIso = new Date().toISOString().slice(0, 10);
  const chamadaDiaAtual =
    activeClassDays.find((d) => d.dateStr === chamadaDia) ||
    [...activeClassDays].reverse().find((d) => d.dateStr <= todayIso) ||
    activeClassDays[0];
  const setDayCode = (studentId: number, day: { dateStr: string }, code: string) => {
    setAttendanceDirty(true);
    setStudentMonthlyAttendance((prev) => ({
      ...prev,
      [studentId]: { ...(prev[studentId] || {}), [day.dateStr]: code },
    }));
  };

  const getAttendanceCode = (studentId: number, day: { dateStr: string; lessonCount: number }) => {
    const custom = studentMonthlyAttendance[studentId]?.[day.dateStr];
    return custom !== undefined ? custom : "";
  };

  const handleCycleAttendance = (studentId: number, day: { dateStr: string; lessonCount: number }) => {
    const current = getAttendanceCode(studentId, day);
    let nextCode = "";

    if (day.lessonCount === 1) {
      if (current === "") nextCode = "1P";
      else if (current === "1P") nextCode = "1F";
      else if (current === "1F") nextCode = "1FJ";
      else nextCode = "";
    } else if (day.lessonCount === 2) {
      if (current === "") nextCode = "2P";
      else if (current === "2P") nextCode = "1P 1F";
      else if (current === "1P 1F") nextCode = "2F";
      else if (current === "2F") nextCode = "2FJ";
      else nextCode = "";
    } else {
      if (current === "") nextCode = `${day.lessonCount}P`;
      else if (current === `${day.lessonCount}P`) nextCode = `1P ${day.lessonCount - 1}F`;
      else if (current === `1P ${day.lessonCount - 1}F`) nextCode = `${day.lessonCount}F`;
      else if (current === `${day.lessonCount}F`) nextCode = `${day.lessonCount}FJ`;
      else nextCode = "";
    }

    setAttendanceDirty(true);
    setStudentMonthlyAttendance((prev) => ({
      ...prev,
      [studentId]: {
        ...(prev[studentId] || {}),
        [day.dateStr]: nextCode,
      },
    }));
  };

  const isDayFullPresence = (day: { dateStr: string; lessonCount: number }) => {
    if (students.length === 0) return false;
    return students.every((st) => getAttendanceCode(st.student_id, day) === `${day.lessonCount}P`);
  };

  const applyClearDayPresence = (day: {
    dateStr: string;
    dayNumber: number;
    weekdayShort: string;
    lessonCount: number;
  }) => {
    setAttendanceDirty(true);
    setStudentMonthlyAttendance((prev) => {
      const updated = { ...prev };
      students.forEach((st) => {
        updated[st.student_id] = { ...(updated[st.student_id] || {}), [day.dateStr]: "" };
      });
      return updated;
    });
    showToast(
      "success",
      `Presença limpa para todos os alunos no dia ${day.dayNumber} (${day.weekdayShort}).`
    );
  };

  const handleToggleDayPresence = (day: {
    dateStr: string;
    dayNumber: number;
    weekdayShort: string;
    lessonCount: number;
  }) => {
    if (isDayFullPresence(day)) {
      // FE-19: exige confirmação acessível antes de limpar a chamada do dia
      setConfirmClearDay(day);
      return;
    }
    const code = `${day.lessonCount}P`;
    setAttendanceDirty(true);
    setStudentMonthlyAttendance((prev) => {
      const updated = { ...prev };
      students.forEach((st) => {
        updated[st.student_id] = { ...(updated[st.student_id] || {}), [day.dateStr]: code };
      });
      return updated;
    });
    showToast(
      "success",
      `Presença total (${code}) aplicada para todos os alunos no dia ${day.dayNumber} (${day.weekdayShort}).`
    );
  };

  // FE-16: Totalizadores SEM dupla contagem de FJ dentro de P (AULAS = P + F + FJ)
  const parseCodeBreakdown = (code: string, lessonCount: number) => {
    if (!code) return { p: 0, f: 0, fj: 0, total: 0 };
    const partialMatch = code.match(/^(\d+)P\s+(\d+)F$/i);
    if (partialMatch) {
      const p = parseInt(partialMatch[1], 10);
      const f = parseInt(partialMatch[2], 10);
      return { p, f, fj: 0, total: p + f };
    }
    const fjMatch = code.match(/^(\d+)FJ$/i);
    if (fjMatch) {
      const fj = parseInt(fjMatch[1], 10);
      return { p: 0, f: 0, fj, total: fj };
    }
    const pMatch = code.match(/^(\d+)P$/i);
    if (pMatch) {
      const p = parseInt(pMatch[1], 10);
      return { p, f: 0, fj: 0, total: p };
    }
    const fMatch = code.match(/^(\d+)F$/i);
    if (fMatch) {
      const f = parseInt(fMatch[1], 10);
      return { p: 0, f, fj: 0, total: f };
    }
    return { p: 0, f: lessonCount, fj: 0, total: lessonCount };
  };

  // FE-15: totais e alertas vêm da API (a mesma conta que a família vê); sem recálculo local
  const getStudentMonthlyStats = (studentId: number) => {
    const fromApi = monthlyApiStats[studentId];
    if (fromApi) return fromApi;
    let totalLessons = 0;
    let presences = 0;
    let absences = 0;
    let justifiedAbsences = 0;

    activeClassDays.forEach((day) => {
      const code = getAttendanceCode(studentId, day);
      if (!code) return;
      const b = parseCodeBreakdown(code, day.lessonCount);
      totalLessons += b.total;
      presences += b.p;
      absences += b.f;
      justifiedAbsences += b.fj;
    });

    const rate =
      totalLessons > 0
        ? Math.round(((presences + justifiedAbsences) / totalLessons) * 100)
        : null;
    return { totalLessons, presences, absences, justifiedAbsences, rate };
  };

  // Lista de faltas justificadas no mês atual para edição da justificativa real (FE-16)
  const justifiedEntries = React.useMemo(() => {
    const items: { key: string; studentId: number; studentName: string; dateStr: string }[] = [];
    for (const st of students) {
      for (const day of activeClassDays) {
        const code = getAttendanceCode(st.student_id, day);
        if (code.endsWith("FJ")) {
          items.push({
            key: `${st.student_id}_${day.dateStr}`,
            studentId: st.student_id,
            studentName: st.name,
            dateStr: day.dateStr,
          });
        }
      }
    }
    return items;
  }, [students, activeClassDays, studentMonthlyAttendance]);

  const attendanceAlerts = React.useMemo(() => {
    const alerts: { id: string; title: string; description: string; severity: "warning" | "danger" }[] = [];
    if (activeClassDays.length === 0) return alerts;
    students.forEach((st) => {
      const stats = getStudentMonthlyStats(st.student_id);
      if (stats.absences > 10) {
        alerts.push({
          id: `absences-${st.student_id}`,
          title: `Alerta de Infrequência: ${st.name}`,
          description: `${st.name} acumula ${stats.absences} faltas não justificadas em ${currentMonthObj?.name}.`,
          severity: "danger",
        });
      }
      if (stats.rate !== null && stats.rate < 75 && stats.absences > 0) {
        alerts.push({
          id: `rate-${st.student_id}`,
          title: `Assiduidade abaixo de 75%: ${st.name}`,
          description: `Frequência em ${formatPercentPtBr(stats.rate)} em ${currentMonthObj?.name}/${yearNum}.`,
          severity: "warning",
        });
      }
    });
    return alerts;
  }, [students, activeClassDays, currentMonthObj, yearNum, studentMonthlyAttendance, monthlyApiStats]);

  // Publicar Notas ou Chamada (propagando falhas reais da API sem toast falso — FE-16)
  const handlePublicarConfirmado = async () => {
    setShowModal(false);
    setIsSubmitting(true);

    try {
      if (tipoRegistro === "notas") {
        if (!activeAssessmentObj) {
          throw new Error("Selecione uma avaliação específica antes de publicar notas.");
        }

        const gradesList = students
          .filter((s) => {
            const val = editScores[s.student_id];
            return val !== undefined && val !== "" && notaValida(val);
          })
          .map((s) => ({
            student_id: s.student_id,
            score: parseFloat(editScores[s.student_id]),
          }));

        if (gradesList.length === 0) {
          throw new Error("Nenhuma nota válida digitada (valores entre 0,0 e 10,0).");
        }

        const res = await tracesApi.saveBulkGrades({
          assessment_id: activeAssessmentObj.assessment_id,
          subject: selectedSubject,
          bimester: currentBimEnum,
          academic_year: yearNum,
          graded_by: "Prof. Carlos Mendes",
          grades: gradesList,
        });

        showToast(
          "success",
          `${res.records_created || gradesList.length} ${
            (res.records_created || gradesList.length) === 1 ? "nota publicada" : "notas publicadas"
          } para ${selectedAssessment}!`
        );
      } else {
        const daysToSave = activeClassDays.filter((day) =>
          students.some((s) => getAttendanceCode(s.student_id, day) !== "")
        );
        if (daysToSave.length === 0) {
          throw new Error("Marque ao menos um dia de chamada antes de publicar.");
        }

        for (const day of daysToSave) {
          const recordsPayload = students
            .map((s) => {
              const code = getAttendanceCode(s.student_id, day);
              if (!code) return null;
              const b = parseCodeBreakdown(code, day.lessonCount);
              const isJustified = b.fj > 0;
              const customJust = attendanceJustifications[`${s.student_id}_${day.dateStr}`]?.trim();
              return {
                student_id: s.student_id,
                is_present: b.f === 0 && !isJustified,
                lessons_count: b.total || day.lessonCount,
                present_lessons: b.p,
                absent_lessons: isJustified ? b.fj : b.f,
                justification: isJustified ? customJust || "Atestado médico" : undefined,
              };
            })
            .filter((item): item is NonNullable<typeof item> => item !== null);

          if (recordsPayload.length === 0) continue;

          // Propaga qualquer erro HTTP real da API (sem catch silencioso — FE-16)
          await tracesApi.saveBulkAttendance({
            date: day.dateStr,
            subject: selectedSubject,
            classroom_id: selectedClassId,
            records: recordsPayload,
          });
        }

        showToast(
          "success",
          `Chamada de ${currentMonthObj?.name}/${yearNum} (${daysToSave.length} ${
            daysToSave.length === 1 ? "dia letivo" : "dias letivos"
          }) publicada com sucesso!`
        );
      }

      if (tipoRegistro === "notas") setGradesDirty(false);
      else {
        setAttendanceDirty(false);
        setAttendanceReloadKey((k) => k + 1);
      }
      await reloadData();
      onDataPublished();
    } catch (err: any) {
      showToast("error", `Erro ao salvar no banco de dados: ${err?.message || "falha inesperada."}`);
    } finally {
      setIsSubmitting(false);
    }
  };

  const filteredTeacherAnnouncements = teacherAnnouncements
    .filter((ann) => {
      if (annFilterTarget === "Toda a Turma" && ann.target_type !== "CLASSROOM") return false;
      if (annFilterTarget.startsWith("Aluno: ")) {
        const stName = annFilterTarget.replace("Aluno: ", "");
        if (ann.student_name !== stName && !ann.title.includes(stName)) return false;
      }
      if (annFilterCategory === "Urgente" && ann.category !== "URGENT") return false;
      if (annFilterCategory === "Importante" && ann.category !== "IMPORTANT") return false;
      if (annFilterCategory === "Geral" && ann.category !== "GENERAL") return false;
      if (annFilterCategory === "Evento" && ann.category !== "EVENT") return false;
      return true;
    })
    .sort((a, b) => {
      const dateA = a.date_published || "";
      const dateB = b.date_published || "";
      if (dateA !== dateB) return dateB.localeCompare(dateA);
      return (a.title || "").localeCompare(b.title || "", "pt-BR", { sensitivity: "base" });
    });

  const isSpecificAssessmentMode =
    tipoRegistro === "notas" &&
    selectedBimester !== "Consolidado" &&
    selectedAssessment !== "Todas" &&
    activeAssessmentObj !== undefined;

  const isBimesterAllMode =
    tipoRegistro === "notas" &&
    selectedBimester !== "Consolidado" &&
    selectedAssessment === "Todas";

  if (activeSection === "aee") {
    return (
      <Suspense fallback={<div className="max-w-6xl mx-auto p-6 text-sm">Carregando módulo AEE Docente...</div>}>
        <RegenteAEEPortal
          highContrast={highContrast}
          classroomId={selectedClassId}
          defaultSubject={selectedSubject}
          onBack={() => onNavigate("professor_notas")}
        />
      </Suspense>
    );
  }

  const sectionHeading =
    tipoRegistro === "notas"
      ? "Área do Docente — Notas e Avaliações"
      : tipoRegistro === "frequencia"
      ? "Área do Docente — Frequência Diária e Consolidada"
      : "Área do Docente — Avisos e Comunicados";

  return (
    <div
      className="max-w-6xl mx-auto w-full px-4 sm:px-6 py-6 sm:py-8 outline-none"
      aria-label="Painel do professor"
    >
      {/* Feedback de sucesso ou erro honesto (FE-16) */}
      {toastState && (
        <div
          role={toastState.type === "error" ? "alert" : "status"}
          aria-live="polite"
          className={`mb-5 p-4 rounded-xl font-bold text-sm border-2 shadow-md flex items-center gap-2 ${
            toastState.type === "error"
              ? "bg-[#FEF2F2] border-[#C0392B] text-[#7B1C1C]"
              : "bg-[#F0FFF4] border-[#1B6B3A] text-[#1B6B3A]"
          }`}
        >
          {toastState.type === "error" ? (
            <AlertTriangle size={18} aria-hidden />
          ) : (
            <CheckCircle size={18} aria-hidden />
          )}
          <span>{toastState.text}</span>
        </div>
      )}

      <div className="mb-6">
        <h1 className="text-2xl sm:text-3xl font-bold text-[#1A2332] font-['Source_Serif_4']">
          {sectionHeading}
        </h1>
        {/* IA-05: sem instrução de navegação; o subtítulo diz a tarefa da seção */}
        <p className="text-xs text-[#4A5568] mt-1">
          {activeSection === "frequencia"
            ? "Registre a chamada da turma e acompanhe a frequência do mês."
            : activeSection === "avisos"
            ? "Publique avisos para a turma ou para um estudante."
            : "Lance e publique as notas das avaliações da turma."}
        </p>
      </div>

      {/* Seleção de Escopo em grid fluido sem truncamento (FE-17 / FE-20) */}
      <section aria-label="Seletores de escopo" className="bg-white rounded-xl border border-[#C8D5E8] p-5 mb-5 shadow-sm">
        <h2 className="text-xs font-bold text-[#1A2332] uppercase tracking-widest mb-4">
          Filtros da Turma e Período
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
          <div className="flex flex-col gap-1">
            <label htmlFor="prof-turma" className="text-xs font-bold text-[#1A2332] uppercase tracking-wide">
              Turma
            </label>
            <select
              id="prof-turma"
              name="prof_turma"
              value={selectedClassId}
              onChange={(e) => setSelectedClassId(Number(e.target.value))}
              className="w-full bg-[#EEF2F7] border-2 border-[#5A6878] rounded-lg px-3 py-2.5 min-h-[44px] text-sm text-[#1A2332] font-medium focus:outline-none focus:ring-2 focus:ring-[#1B4F8A]"
            >
              {classes.map((c) => (
                <option key={c.classroom_id} value={c.classroom_id}>
                  {formatClassroomNamePtBr(c.name)}
                </option>
              ))}
            </select>
          </div>

          <SelectField
            id="prof-disc"
            label="Disciplina"
            value={selectedSubject}
            onChange={setSelectedSubject}
            options={currentClass?.subjects || ["Matemática", "Português"]}
          />

          {tipoRegistro === "notas" && (
            <>
              <SelectField
                id="prof-bimestre"
                label="Bimestre / Visão"
                value={selectedBimester}
                onChange={setSelectedBimester}
                options={["1º BM", "2º BM", "3º BM", "4º BM", "Consolidado"]}
                optionLabels={BIMESTER_LABELS}
              />
              <SelectField
                id="prof-avaliacao"
                label="Avaliação"
                value={selectedAssessment}
                onChange={setSelectedAssessment}
                options={assessmentOptions}
              />
              <SelectField
                id="prof-ano-notas"
                label="Ano Letivo"
                value={selectedAno}
                onChange={setSelectedAno}
                options={["2026", "2025", "2024"]}
              />
            </>
          )}

          {tipoRegistro === "frequencia" && (
            <>
              <SelectField
                id="prof-bimestre-freq"
                label="Bimestre / Visão"
                value={freqBimester}
                onChange={setFreqBimester}
                options={["1º BM", "2º BM", "3º BM", "4º BM", "Consolidado"]}
                optionLabels={BIMESTER_LABELS}
              />
              <SelectField
                id="prof-ano-freq"
                label="Ano Letivo"
                value={selectedAno}
                onChange={setSelectedAno}
                options={["2026", "2025", "2024"]}
              />
            </>
          )}

          {tipoRegistro === "avisos" && (
            <>
              <SelectField
                id="prof-filtro-dest"
                label="Destinatário"
                value={annFilterTarget}
                onChange={setAnnFilterTarget}
                options={[
                  "Todos os Destinatários",
                  "Toda a Turma",
                  ...students.map((s) => `Aluno: ${s.name}`),
                ]}
              />
              <SelectField
                id="prof-filtro-prio"
                label="Prioridade"
                value={annFilterCategory}
                onChange={setAnnFilterCategory}
                options={["Todas as Prioridades", "Urgente", "Importante", "Geral", "Evento"]}
              />
              <SelectField
                id="prof-ano-avisos"
                label="Ano Letivo"
                value={selectedAno}
                onChange={setSelectedAno}
                options={["2026", "2025", "2024"]}
              />
            </>
          )}
        </div>
      </section>

      {/* 1. GRID DE NOTAS */}
      {tipoRegistro === "notas" && (
        <section aria-label="Tabela de lançamento de notas" className="bg-white rounded-xl border border-[#C8D5E8] shadow-sm mb-5 overflow-hidden" aria-busy={loading}>
          <div className="px-5 py-4 border-b border-[#EEF2F7] flex items-center justify-between flex-wrap gap-3">
            <div>
              <h2 className="text-sm font-bold text-[#1A2332]">
                {isSpecificAssessmentMode
                  ? `Lançamento de Notas: ${selectedAssessment} — ${selectedBimester} (${selectedSubject})`
                  : isBimesterAllMode
                  ? `Todas as Avaliações — ${selectedBimester} (${selectedSubject})`
                  : `Consolidado Anual dos 4 Bimestres — ${selectedSubject}`}
              </h2>
              <p className="text-xs text-[#4A5568] mt-0.5">
                Turma: <strong>{formatClassroomNamePtBr(currentClass?.name)}</strong> · Ano Letivo: <strong>{selectedAno}</strong>
              </p>
            </div>

            <div className="flex items-center gap-2 flex-wrap">
              {isSpecificAssessmentMode && (
                <button
                  type="button"
                  onClick={handleOpenEditAssessmentModal}
                  className="inline-flex items-center gap-1.5 min-h-[40px] px-3.5 py-2 bg-white hover:bg-[#EEF2F7] text-[#1B4F8A] border-2 border-[#1B4F8A] text-xs font-bold rounded-lg shadow-sm transition-colors"
                >
                  <Edit size={14} aria-hidden />
                  Editar Avaliação
                </button>
              )}

              {selectedBimester !== "Consolidado" && (
                <button
                  type="button"
                  onClick={handleOpenAddAssessmentModal}
                  className="inline-flex items-center gap-1.5 min-h-[40px] px-3.5 py-2 bg-[#1B4F8A] hover:bg-[#15407A] text-white text-xs font-bold rounded-lg shadow-sm transition-colors"
                >
                  <Plus size={14} aria-hidden />
                  Nova Avaliação
                </button>
              )}
            </div>
          </div>

          <div className="table-responsive-wrapper">
            {isSpecificAssessmentMode ? (
              <table className="w-full text-left text-xs border-collapse">
                <thead className="bg-[#FAFBFD] text-[#1A2332] border-b border-[#EEF2F7]">
                  <tr>
                    <th scope="col" className="px-5 py-3.5 font-bold uppercase tracking-wider">Estudante</th>
                    <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center">Matrícula</th>
                    <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center">Tipo / Descrição</th>
                    <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center">Peso</th>
                    <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center">Nota no Sistema</th>
                    <th scope="col" className="px-5 py-3.5 font-bold uppercase tracking-wider text-center w-36">
                      Digitar Nota (0–10)
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F7]">
                  {students.map((student) => {
                    const savedScore = studentGradesMap[student.student_id]?.[activeAssessmentObj?.assessment_id || 0];
                    const currentEdit = editScores[student.student_id] ?? "";
                    const isValid = notaValida(currentEdit);

                    return (
                      <tr key={student.student_id} className="hover:bg-[#FAFBFD]">
                        <td className="px-5 py-3.5 font-medium text-[#1A2332]">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-bold text-sm">{student.name}</span>
                            <DisabilityPictograms
                              disabilities={student.disabilities}
                              studentName={student.name}
                              highContrast={highContrast}
                            />
                          </div>
                        </td>
                        <td className="px-4 py-3.5 text-center tabular-nums text-xs text-[#4A5568]">
                          {student.registration}
                        </td>
                        <td className="px-4 py-3.5 text-center text-xs text-[#4A5568]">
                          <span className="font-semibold text-[#1A2332]">
                            {formatAssessmentTypePtBr(activeAssessmentObj?.type)}
                          </span>
                          {activeAssessmentObj?.description && (
                            <span className="block text-[11px] text-[#5A6878] mt-0.5">
                              {activeAssessmentObj.description}
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3.5 text-center tabular-nums font-bold text-xs text-[#1A2332]">
                          {formatGradePtBr(activeAssessmentObj?.weight ?? 1, 1)}
                        </td>
                        <td className="px-4 py-3.5 text-center tabular-nums font-bold text-sm text-[#1B4F8A]">
                          {formatGradePtBr(savedScore, 1)}
                        </td>
                        <td className="px-5 py-3.5 text-center">
                          <label htmlFor={`grade-input-${student.student_id}`} className="sr-only">
                            Nota de {student.name}
                          </label>
                          <input
                            id={`grade-input-${student.student_id}`}
                            name={`grade_student_${student.student_id}`}
                            type="number"
                            step="0.1"
                            min="0"
                            max="10"
                            value={currentEdit}
                            onChange={(e) => handleEditScoreChange(student.student_id, e.target.value)}
                            placeholder={savedScore !== null && savedScore !== undefined ? savedScore.toFixed(1) : "0.0"}
                            className={`w-24 px-3 py-1.5 min-h-[38px] border-2 rounded-lg text-center tabular-nums font-bold text-sm transition-all focus:outline-none focus:ring-2 ${
                              isValid === false
                                ? "border-[#C0392B] bg-[#FFF5F5] focus:ring-[#C0392B]"
                                : currentEdit !== ""
                                ? "border-[#1B4F8A] bg-white focus:ring-[#1B4F8A]"
                                : "border-[#C8D5E8] bg-[#FAFBFD] focus:ring-[#1B4F8A]"
                            }`}
                            aria-invalid={isValid === false}
                            aria-errormessage={isValid === false ? `error-score-${student.student_id}` : undefined}
                          />
                          {isValid === false && (
                            <span id={`error-score-${student.student_id}`} className="sr-only" role="alert">
                              Nota inválida para {student.name}. Insira um valor entre 0 e 10.
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            ) : isBimesterAllMode ? (
              <table className="w-full text-left text-xs border-collapse">
                <thead className="bg-[#FAFBFD] text-[#1A2332] border-b border-[#EEF2F7]">
                  <tr>
                    <th scope="col" className="px-5 py-3.5 font-bold uppercase tracking-wider">Estudante</th>
                    <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center">Matrícula</th>
                    {bimesterAssessments.map((av) => (
                      <th key={av.assessment_id} scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center">
                        {/* FE-18: título real e tipo da avaliação no cabeçalho */}
                        {av.original_title || av.title || av.seq_title}
                        <span className="block text-xs font-normal normal-case tracking-normal text-[#5A6878]">
                          {av.seq_title && av.seq_title !== (av.original_title || av.title) ? `${av.seq_title} · ` : ""}
                          {formatAssessmentTypePtBr(av.type)} · peso {formatGradePtBr(av.weight ?? 1, 1)}
                        </span>
                      </th>
                    ))}
                    <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center bg-[#F0F4F8] text-[#1B4F8A]">
                      Média Ponderada
                    </th>
                    <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center">Situação</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F7]">
                  {students.map((student) => {
                    const avg = studentBimesterAverages[student.student_id]?.[selectedBimester];
                    return (
                      <tr key={student.student_id} className="hover:bg-[#FAFBFD]">
                        <td className="px-5 py-3.5 font-medium text-[#1A2332]">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-bold text-sm">{student.name}</span>
                            <DisabilityPictograms disabilities={student.disabilities} studentName={student.name} highContrast={highContrast} />
                          </div>
                        </td>
                        <td className="px-4 py-3.5 text-center tabular-nums text-xs text-[#4A5568]">
                          {student.registration}
                        </td>
                        {bimesterAssessments.map((av) => {
                          const sc = studentGradesMap[student.student_id]?.[av.assessment_id];
                          return (
                            <td key={av.assessment_id} className="px-4 py-3.5 text-center tabular-nums font-bold text-sm text-[#1A2332]">
                              {formatGradePtBr(sc, 1)}
                            </td>
                          );
                        })}
                        <td className="px-4 py-3.5 text-center tabular-nums font-bold text-sm bg-[#F0F4F8] text-[#1B4F8A]">
                          {formatGradePtBr(avg, 1)}
                        </td>
                        <td className="px-4 py-3.5 text-center text-xs font-bold">
                          {avg !== null && avg !== undefined ? (
                            avg >= 6.0 ? (
                              <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-[#E6F4EA] text-[#0B4622]">
                                Aprovado
                              </span>
                            ) : (
                              <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-[#FEF3C7] text-[#92400E]">
                                Recuperação
                              </span>
                            )
                          ) : (
                            <span className="text-[#5A6878]">—</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            ) : (
              <table className="w-full text-left text-xs border-collapse">
                <thead className="bg-[#FAFBFD] text-[#1A2332] border-b border-[#EEF2F7]">
                  <tr>
                    <th scope="col" className="px-5 py-3.5 font-bold uppercase tracking-wider">Estudante</th>
                    <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center">Matrícula</th>
                    <th scope="col" className="px-2 py-3.5 font-bold uppercase tracking-wider text-center">1º bimestre</th>
                    <th scope="col" className="px-2 py-3.5 font-bold uppercase tracking-wider text-center">2º bimestre</th>
                    <th scope="col" className="px-2 py-3.5 font-bold uppercase tracking-wider text-center">3º bimestre</th>
                    <th scope="col" className="px-2 py-3.5 font-bold uppercase tracking-wider text-center">4º bimestre</th>
                    <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center bg-[#F0F4F8] text-[#1B4F8A]">
                      Média Geral
                    </th>
                    <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center">Situação Final</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F7]">
                  {students.map((student) => {
                    const b1 = studentBimesterAverages[student.student_id]?.["1º BM"];
                    const b2 = studentBimesterAverages[student.student_id]?.["2º BM"];
                    const b3 = studentBimesterAverages[student.student_id]?.["3º BM"];
                    const b4 = studentBimesterAverages[student.student_id]?.["4º BM"];

                    const validScores = [b1, b2, b3, b4].filter((n): n is number => n !== null && n !== undefined);
                    const mediaGeral =
                      validScores.length > 0
                        ? validScores.reduce((acc, curr) => acc + curr, 0) / validScores.length
                        : null;

                    // FE-09: situação final só com os 4 bimestres; antes disso, parcial
                    const situacao =
                      mediaGeral === null
                        ? "Sem notas"
                        : validScores.length < 4
                        ? mediaGeral >= 6.0
                          ? "Parcial: acima da média"
                          : "Parcial: abaixo da média"
                        : mediaGeral >= 6.0
                        ? "Aprovado"
                        : mediaGeral >= 4.0
                        ? "Recuperação"
                        : "Reprovado";

                    return (
                      <tr key={student.student_id} className="hover:bg-[#FAFBFD]">
                        <td className="px-5 py-3 font-medium text-[#1A2332]">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="font-bold">{student.name}</span>
                            <DisabilityPictograms disabilities={student.disabilities} studentName={student.name} highContrast={highContrast} />
                          </div>
                        </td>
                        <td className="px-3 py-3 text-center text-xs tabular-nums text-[#4A5568]">
                          {student.registration}
                        </td>
                        <td className="px-2 py-3 text-center tabular-nums font-bold text-sm text-[#1A2332]">
                          {formatGradePtBr(b1, 1)}
                        </td>
                        <td className="px-2 py-3 text-center tabular-nums font-bold text-sm text-[#1A2332]">
                          {formatGradePtBr(b2, 1)}
                        </td>
                        <td className="px-2 py-3 text-center tabular-nums font-bold text-sm text-[#1A2332]">
                          {formatGradePtBr(b3, 1)}
                        </td>
                        <td className="px-2 py-3 text-center tabular-nums font-bold text-sm text-[#1A2332]">
                          {formatGradePtBr(b4, 1)}
                        </td>
                        <td className="px-3 py-3 text-center tabular-nums font-bold text-sm bg-[#F0F4F8] text-[#1B4F8A]">
                          {formatGradePtBr(mediaGeral, 2)}
                        </td>
                        <td className="px-3 py-3 text-center text-xs font-bold">
                          <span
                            className={
                              situacao === "Aprovado" || situacao === "Parcial: acima da média"
                                ? "text-[#0B4622]"
                                : situacao === "Recuperação" || situacao === "Parcial: abaixo da média"
                                ? "text-[#92400E]"
                                : situacao === "Reprovado"
                                ? "text-[#7B1C1C]"
                                : "text-[#5A6878]"
                            }
                          >
                            {situacao}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>

          {/* Rodapé coerente com o modo de edição vs somente leitura (FE-18) */}
          <div className="p-4 bg-[#FAFBFD] border-t border-[#EEF2F7] text-xs text-[#4A5568] flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-[#1B4F8A] font-semibold">
              <Info size={14} aria-hidden />
              {isSpecificAssessmentMode
                ? 'Digite as notas nos campos acima e clique em "Publicar no Sistema" para salvar.'
                : "Modo de visualização consolidada (somente leitura). Selecione um bimestre e uma avaliação específica para digitar ou alterar notas."}
            </span>
          </div>
        </section>
      )}

      {/* 2. GRID DE FREQUÊNCIA E CHAMADA MENSAL (100% SQLite — FE-16) */}
      {tipoRegistro === "frequencia" && (
        <>
          {attendanceAlerts.length > 0 && (
            <div className="mb-4 bg-white rounded-xl border border-[#FDE68A] shadow-sm overflow-hidden">
              <div className="px-5 py-3 bg-[#FFFBEB] border-b border-[#FDE68A] flex items-center justify-between flex-wrap gap-2">
                <div className="flex items-center gap-2">
                  <AlertTriangle size={16} className="text-[#D97706]" aria-hidden />
                  <h2 className="text-xs font-bold text-[#92400E] uppercase tracking-wider">
                    Alertas Pedagógicos de Frequência ({attendanceAlerts.length})
                  </h2>
                </div>
              </div>
              <div className="p-4 space-y-2.5">
                {attendanceAlerts.map((alert) => (
                  <div
                    key={alert.id}
                    className={`flex items-start gap-3 p-3 rounded-lg border text-xs ${
                      alert.severity === "danger"
                        ? "bg-[#FEF2F2] border-[#FECACA] text-[#991B1B]"
                        : "bg-[#FFFBEB] border-[#FDE68A] text-[#92400E]"
                    }`}
                  >
                    <AlertTriangle size={16} className="flex-shrink-0 mt-0.5" aria-hidden />
                    <div>
                      <strong className="block font-bold">{alert.title}</strong>
                      <span className="text-[#4A5568]">{alert.description}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <section
            aria-label="Tabela de registro de frequência"
            aria-busy={loadingAttendance}
            className="bg-white rounded-xl border border-[#C8D5E8] shadow-sm mb-5 overflow-hidden"
          >
            <div className="px-5 py-4 border-b border-[#EEF2F7] flex items-center justify-between flex-wrap gap-3 bg-white">
              <div>
                <h2 className="text-sm font-bold text-[#1A2332]">
                  {freqBimester !== "Consolidado"
                    ? `Chamada Mensal — ${freqBimester} (${selectedSubject})`
                    : `Frequência Consolidada Anual — ${selectedSubject}`}
                </h2>
                <p className="text-xs text-[#4A5568] mt-0.5">
                  Turma: <strong>{formatClassroomNamePtBr(currentClass?.name)}</strong> · Ano Letivo: <strong>{selectedAno}</strong>
                </p>
              </div>

              <button
                type="button"
                onClick={() => setShowScheduleConfigModal(true)}
                className="inline-flex items-center gap-1.5 min-h-[40px] px-3.5 py-2 bg-white hover:bg-[#EEF2F7] text-[#1B4F8A] border-2 border-[#1B4F8A] text-xs font-bold rounded-lg shadow-sm transition-colors"
              >
                <Settings size={14} aria-hidden />
                Configurar Horários e Vigência
              </button>
            </div>

            {/* Único seletor de meses do bimestre (sem botões redundantes Anterior/Seguinte — FE-22) */}
            {freqBimester !== "Consolidado" && (
              <div className="bg-[#FAFBFD] px-5 py-3 border-b border-[#EEF2F7] flex items-center justify-between flex-wrap gap-3">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-xs font-bold text-[#5A6878] uppercase tracking-wider flex items-center gap-1.5">
                    <CalendarDays size={14} className="text-[#1B4F8A]" aria-hidden />
                    Mês de Referência:
                  </span>
                  <div className="flex items-center gap-1 bg-white p-1 rounded-xl border border-[#C8D5E8] shadow-sm">
                    {(bimesterMonthsMap[freqBimester] || []).map((m) => (
                      <button
                        key={m.index}
                        type="button"
                        aria-pressed={freqSelectedMonthIndex === m.index}
                        onClick={() => setFreqSelectedMonthIndex(m.index)}
                        className={`px-3 py-1.5 min-h-[36px] text-xs font-bold rounded-lg transition-all cursor-pointer ${
                          freqSelectedMonthIndex === m.index
                            ? "bg-[#1B4F8A] text-white shadow-sm"
                            : "text-[#4A5568] hover:bg-[#EEF2F7]"
                        }`}
                      >
                        {m.name}
                      </button>
                    ))}
                  </div>
                </div>
                <span className="text-xs font-bold text-[#1B4F8A] bg-[#EEF2F7] px-2.5 py-1 rounded-lg border border-[#C8D5E8]">
                  {loadingAttendance
                    ? "Carregando..."
                    : `${activeClassDays.length} dias letivos configurados`}
                </span>
              </div>
            )}

            {/* FE-17: chamada do dia em lista (fluxo principal, também no celular); a grade do mês fica para consulta */}
            {freqBimester !== "Consolidado" && (
              <div className="px-5 pt-4 flex flex-wrap items-center gap-2" role="group" aria-label="Forma de registrar a chamada">
                {(
                  [
                    ["dia", "Chamada do dia"],
                    ["mes", "Grade do mês"],
                  ] as const
                ).map(([value, label]) => (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={attendanceView === value}
                    onClick={() => setAttendanceView(value)}
                    className={`min-h-[44px] px-4 rounded-lg text-sm font-bold border-2 ${
                      attendanceView === value
                        ? "bg-[#1B4F8A] text-white border-[#1B4F8A]"
                        : "bg-white text-[#1B4F8A] border-[#C8D5E8] hover:bg-[#EEF2F7]"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            )}

            {freqBimester !== "Consolidado" && attendanceView === "dia" ? (
              <div className="p-5">
                {activeClassDays.length === 0 || !chamadaDiaAtual ? (
                  <p className="text-sm text-[#4A5568]">Não há dias de aula configurados neste mês.</p>
                ) : (
                  <>
                    <div className="flex flex-wrap items-end gap-3 mb-4">
                      <div className="flex flex-col gap-1">
                        <label htmlFor="chamada-dia" className="text-xs font-bold text-[#1A2332] uppercase tracking-wide">
                          Dia da chamada
                        </label>
                        <select
                          id="chamada-dia"
                          value={chamadaDiaAtual.dateStr}
                          onChange={(e) => setChamadaDia(e.target.value)}
                          className="min-h-[44px] rounded-lg border-2 border-[#5A6878] bg-white px-3 text-sm"
                        >
                          {activeClassDays.map((d) => (
                            <option key={d.dateStr} value={d.dateStr}>
                              {formatDatePtBr(d.dateStr)} ({d.weekdayShort}) — {d.lessonCount} {d.lessonCount === 1 ? "aula" : "aulas"}
                              {d.outsideSchedule ? " — fora da grade" : ""}
                            </option>
                          ))}
                        </select>
                      </div>
                      <button
                        type="button"
                        onClick={() => students.forEach((st) => setDayCode(st.student_id, chamadaDiaAtual, `${chamadaDiaAtual.lessonCount}P`))}
                        className="min-h-[44px] px-4 rounded-lg text-sm font-bold border-2 border-[#1B6B3A] text-[#0B4622] bg-[#E6F4EA] hover:bg-[#C8E6C9]"
                      >
                        Marcar todos presentes
                      </button>
                    </div>
                    <ul className="divide-y divide-[#EEF2F7] border border-[#EEF2F7] rounded-lg" aria-label={`Chamada de ${formatDatePtBr(chamadaDiaAtual.dateStr)}`}>
                      {students.map((st) => {
                        const code = getAttendanceCode(st.student_id, chamadaDiaAtual);
                        const lc = chamadaDiaAtual.lessonCount;
                        const opcoes: [string, string, string][] = [
                          [`${lc}P`, "Presente", "bg-[#E6F4EA] text-[#0B4622] border-[#1B6B3A]"],
                          [`${lc}F`, "Falta", "bg-[#FCE8E6] text-[#7A1C1C] border-[#B42318]"],
                          [`${lc}FJ`, "Falta justificada", "bg-[#EEF2FF] text-[#3730A3] border-[#4338CA]"],
                        ];
                        const parcial = code !== "" && !opcoes.some(([c]) => c === code);
                        return (
                          <li key={st.student_id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                            <span className="flex flex-wrap items-center gap-1.5 font-semibold text-sm text-[#1A2332]">
                              {st.name}
                              <DisabilityPictograms disabilities={st.disabilities} studentName={st.name} highContrast={highContrast} />
                              {parcial && <span className="text-xs font-normal text-[#5A6878]">(registro parcial: {code})</span>}
                              {(() => {
                                const rate = getStudentMonthlyStats(st.student_id).rate;
                                return rate !== null ? (
                                  <span className="text-xs font-normal text-[#4A5568]">
                                    · frequência no mês: <span className="font-bold tabular-nums">{formatPercentPtBr(rate)}</span>
                                  </span>
                                ) : null;
                              })()}
                            </span>
                            <span className="flex flex-wrap gap-2" role="group" aria-label={`Frequência de ${st.name}`}>
                              {opcoes.map(([valor, rotulo, ativo]) => (
                                <button
                                  key={valor}
                                  type="button"
                                  aria-pressed={code === valor}
                                  onClick={() => setDayCode(st.student_id, chamadaDiaAtual, code === valor ? "" : valor)}
                                  className={`min-h-[44px] px-3 rounded-lg border-2 text-sm font-bold ${
                                    code === valor ? ativo : "bg-white text-[#1A2332] border-[#C8D5E8] hover:bg-[#EEF2F7]"
                                  }`}
                                >
                                  {rotulo}
                                </button>
                              ))}
                            </span>
                          </li>
                        );
                      })}
                    </ul>
                  </>
                )}
              </div>
            ) : freqBimester !== "Consolidado" ? (
              <div className="table-responsive-wrapper">
                <table className="w-full text-left text-xs border-collapse min-w-[750px]">
                  <thead className="bg-[#FAFBFD] text-[#1A2332] border-b border-[#EEF2F7]">
                    <tr>
                      <th scope="col" className="px-4 py-3 font-bold uppercase tracking-wider sticky left-0 bg-[#FAFBFD] z-10 min-w-[170px]">
                        Estudante
                      </th>
                      <th scope="col" className="px-3 py-3 font-bold uppercase tracking-wider text-center">
                        Matrícula
                      </th>

                      {activeClassDays.map((day) => {
                        const isFull = isDayFullPresence(day);
                        return (
                          <th
                            key={day.dateStr}
                            scope="col"
                            className={`px-2 py-2.5 text-center border-l border-[#EEF2F7] min-w-[76px] ${
                              day.isExtra ? "bg-[#FEF3C7]/40" : ""
                            } ${day.outsideSchedule ? "bg-[#FFF7E6]" : ""}`}
                            title={
                              day.outsideSchedule
                                ? "Há lançamento neste dia, mas ele não está na grade configurada da turma. Confira a grade ou o registro."
                                : undefined
                            }
                          >
                            <div className="flex flex-col items-center gap-1">
                              <span className="text-xs text-[#5A6878] font-bold uppercase">
                                {day.weekdayShort}
                              </span>
                              {day.outsideSchedule && (
                                <span className="text-xs font-bold text-[#7D4E00] bg-[#FDE68A] px-1 rounded">
                                  fora da grade
                                </span>
                              )}
                              <span className="text-xs font-bold text-[#1A2332] tabular-nums leading-none">
                                {String(day.dayNumber).padStart(2, "0")}
                              </span>
                              <span
                                className={`text-xs font-bold px-1.5 py-0.5 rounded ${
                                  day.isExtra ? "bg-[#F59E0B] text-white" : "bg-[#EEF2F7] text-[#1B4F8A]"
                                }`}
                              >
                                {day.lessonCount}T
                              </span>
                              <button
                                type="button"
                                aria-pressed={isFull}
                                onClick={() => handleToggleDayPresence(day)}
                                aria-label={
                                  isFull
                                    ? `Limpar a chamada de ${formatDatePtBr(day.dateStr)}`
                                    : `Marcar todos os estudantes presentes em ${formatDatePtBr(day.dateStr)}`
                                }
                                title={
                                  isFull
                                    ? `Limpar a chamada do dia ${day.dayNumber}`
                                    : `Marcar todos presentes no dia ${day.dayNumber} (${day.lessonCount} ${day.lessonCount === 1 ? "aula" : "aulas"})`
                                }
                                className={`mt-0.5 min-h-[36px] px-2 py-1 text-[11px] font-bold rounded border transition-colors cursor-pointer flex items-center justify-center ${
                                  isFull
                                    ? "bg-[#FCE8E6] hover:bg-[#FAD2CF] text-[#7A1C1C] border-[#F5C2C7]"
                                    : "bg-[#E6F4EA] hover:bg-[#C8E6C9] text-[#0B4622] border-[#A3CFBB]"
                                }`}
                              >
                                {isFull ? "Limpar dia" : "Todos presentes"}
                              </button>
                            </div>
                          </th>
                        );
                      })}

                      <th scope="col" className="px-3 py-3 font-bold uppercase tracking-wider text-center bg-[#F0F4F8] border-l-2 border-[#CBD5E1]">
                        Aulas
                      </th>
                      <th scope="col" className="px-2 py-3 font-bold uppercase tracking-wider text-center text-[#0B4622] bg-[#E6F4EA]/40">
                        P
                      </th>
                      <th scope="col" className="px-2 py-3 font-bold uppercase tracking-wider text-center text-[#7A1C1C] bg-[#FCE8E6]/40">
                        F
                      </th>
                      <th scope="col" className="px-2 py-3 font-bold uppercase tracking-wider text-center text-[#4338CA] bg-[#EEF2FF]/40">
                        FJ
                      </th>
                      <th scope="col" className="px-3 py-3 font-bold uppercase tracking-wider text-center bg-[#1B4F8A] text-white">
                        % Freq.
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EEF2F7]">
                    {students.map((student) => {
                      const stats = getStudentMonthlyStats(student.student_id);
                      return (
                        <tr key={student.student_id} className="hover:bg-[#FAFBFD]">
                          <td className="px-4 py-3 font-bold text-sm text-[#1A2332] sticky left-0 bg-white z-10 shadow-xs">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span>{student.name}</span>
                              <DisabilityPictograms disabilities={student.disabilities} studentName={student.name} highContrast={highContrast} />
                            </div>
                          </td>
                          <td className="px-3 py-3 text-center tabular-nums text-xs text-[#4A5568]">
                            {student.registration}
                          </td>

                          {activeClassDays.map((day) => {
                            const code = getAttendanceCode(student.student_id, day);
                            const isP = code.endsWith("P") && !code.includes("F");
                            const isHalf = code.includes("P") && code.includes("F");
                            const isF = code.endsWith("F") && !isHalf;
                            const isFJ = code.endsWith("FJ");

                            return (
                              <td key={day.dateStr} className="px-1.5 py-2 text-center border-l border-[#EEF2F7]">
                                <button
                                  type="button"
                                  onClick={() => handleCycleAttendance(student.student_id, day)}
                                  aria-label={`Frequência de ${student.name} em ${formatDatePtBr(day.dateStr)}: ${code || "sem marcação"}`}
                                  title={`Clique para alternar presença de ${student.name} no dia ${day.dayNumber} (${day.slotsText})`}
                                  className={`min-w-[48px] min-h-[38px] px-1.5 mx-auto rounded-lg font-bold tabular-nums text-xs border transition-all flex items-center justify-center cursor-pointer shadow-xs ${
                                    isP
                                      ? "bg-[#E6F4EA] text-[#0B4622] border-[#A3CFBB] hover:bg-[#CEEAD6]"
                                      : isHalf
                                      ? "bg-[#FEF3C7] text-[#92400E] border-[#FDE68A] hover:bg-[#FDE68A]"
                                      : isF
                                      ? "bg-[#FCE8E6] text-[#7A1C1C] border-[#F5C2C7] hover:bg-[#FAD2CF]"
                                      : isFJ
                                      ? "bg-[#EEF2FF] text-[#4338CA] border-[#C7D2FE] hover:bg-[#E0E7FF]"
                                      : "bg-[#F8FAFC] text-[#64748B] border-[#CBD5E1] hover:bg-[#EEF2F7]"
                                  }`}
                                >
                                  {code || "—"}
                                </button>
                              </td>
                            );
                          })}

                          <td className="px-3 py-3 text-center tabular-nums font-bold text-xs bg-[#F0F4F8] text-[#1A2332] border-l-2 border-[#CBD5E1]">
                            {stats.totalLessons}
                          </td>
                          <td className="px-2 py-3 text-center tabular-nums font-bold text-xs text-[#0B4622] bg-[#E6F4EA]/20">
                            {stats.presences}
                          </td>
                          <td className="px-2 py-3 text-center tabular-nums font-bold text-xs text-[#7A1C1C] bg-[#FCE8E6]/20">
                            {stats.absences}
                          </td>
                          <td className="px-2 py-3 text-center tabular-nums font-bold text-xs text-[#4338CA] bg-[#EEF2FF]/20">
                            {stats.justifiedAbsences}
                          </td>
                          <td className="px-3 py-3 text-center tabular-nums font-bold text-xs text-[#1B4F8A]">
                            {stats.rate !== null ? (
                              <span
                                className={`inline-flex px-2 py-0.5 rounded-md font-bold ${
                                  stats.rate >= 75
                                    ? "bg-[#E6F4EA] text-[#0B4622]"
                                    : "bg-[#FCE8E6] text-[#7A1C1C]"
                                }`}
                              >
                                {formatPercentPtBr(stats.rate)}
                              </span>
                            ) : (
                              <span className="text-[#5A6878]">—</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              /* CONSOLIDADO ANUAL REAL DO SQLITE (FE-16) */
              <div className="table-responsive-wrapper">
                <table className="w-full text-left text-xs border-collapse">
                  <thead className="bg-[#FAFBFD] text-[#1A2332] border-b border-[#EEF2F7]">
                    <tr>
                      <th scope="col" className="px-5 py-3.5 font-bold uppercase tracking-wider">Estudante</th>
                      <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center">Matrícula</th>
                      <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center">1º Bimestre</th>
                      <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center">2º Bimestre</th>
                      <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center">3º Bimestre</th>
                      <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center">4º Bimestre</th>
                      <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center">Total Aulas</th>
                      <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center">Faltas (F)</th>
                      <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center">Justif. (FJ)</th>
                      <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center bg-[#F0F4F8] text-[#1B4F8A]">
                        % Freq. Geral
                      </th>
                      <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center">Situação</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EEF2F7]">
                    {students.map((st) => {
                      const cData = consolidatedByBimester[st.student_id] || {
                        b1: { classes: 0, presences: 0, absences: 0, justified: 0, rate: null },
                        b2: { classes: 0, presences: 0, absences: 0, justified: 0, rate: null },
                        b3: { classes: 0, presences: 0, absences: 0, justified: 0, rate: null },
                        b4: { classes: 0, presences: 0, absences: 0, justified: 0, rate: null },
                      };
                      const totalClasses =
                        cData.b1.classes + cData.b2.classes + cData.b3.classes + cData.b4.classes;
                      const totalPresences =
                        cData.b1.presences + cData.b2.presences + cData.b3.presences + cData.b4.presences;
                      const totalAbsences =
                        cData.b1.absences + cData.b2.absences + cData.b3.absences + cData.b4.absences;
                      const totalJustified =
                        cData.b1.justified + cData.b2.justified + cData.b3.justified + cData.b4.justified;
                      const overallRate =
                        totalClasses > 0
                          ? Math.round(((totalPresences + totalJustified) / totalClasses) * 100)
                          : null;

                      const renderBimCell = (b: { classes: number; absences: number; rate: number | null }) =>
                        b.classes > 0 && b.rate !== null ? (
                          <>
                            <span className="font-bold text-[#1A2332]">{b.rate}%</span>
                            <span className="block text-xs text-[#5A6878]">
                              ({b.absences}F / {b.classes} aulas)
                            </span>
                          </>
                        ) : (
                          <span className="inline-flex px-2 py-0.5 text-[11px] font-semibold text-[#5A6878] bg-[#F1F3F5] rounded border border-[#CED4DA]">
                            Sem registro
                          </span>
                        );

                      return (
                        <tr key={st.student_id} className="hover:bg-[#FAFBFD]">
                          <td className="px-5 py-3.5 font-bold text-sm text-[#1A2332]">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span>{st.name}</span>
                              <DisabilityPictograms disabilities={st.disabilities} studentName={st.name} highContrast={highContrast} />
                            </div>
                          </td>
                          <td className="px-3 py-3.5 text-center tabular-nums text-[#4A5568]">
                            {st.registration}
                          </td>
                          <td className="px-3 py-3.5 text-center">{renderBimCell(cData.b1)}</td>
                          <td className="px-3 py-3.5 text-center">{renderBimCell(cData.b2)}</td>
                          <td className="px-3 py-3.5 text-center">{renderBimCell(cData.b3)}</td>
                          <td className="px-3 py-3.5 text-center">{renderBimCell(cData.b4)}</td>
                          <td className="px-3 py-3.5 text-center tabular-nums font-bold text-sm text-[#1A2332]">
                            {totalClasses}
                          </td>
                          <td className="px-3 py-3.5 text-center tabular-nums font-bold text-sm text-[#C0392B]">
                            {totalAbsences}
                          </td>
                          <td className="px-3 py-3.5 text-center tabular-nums font-bold text-sm text-[#4338CA]">
                            {totalJustified}
                          </td>
                          <td className="px-4 py-3.5 text-center tabular-nums font-bold text-base text-[#1B4F8A] bg-[#F0F4F8]">
                            {overallRate !== null ? `${overallRate}%` : "—"}
                          </td>
                          <td className="px-4 py-3.5 text-center">
                            {overallRate === null ? (
                              <span className="text-[#5A6878] font-semibold">Sem registros</span>
                            ) : overallRate >= 75 ? (
                              <span className="inline-flex items-center gap-1 px-3 py-1 text-xs font-bold rounded-full bg-[#E6F4EA] text-[#0B4622] border border-[#A3CFBB]">
                                <CheckCircle size={13} aria-hidden /> Aprovado por Frequência
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 px-3 py-1 text-xs font-bold rounded-full bg-[#FCE8E6] text-[#7A1C1C] border border-[#F5C2C7]">
                                <AlertTriangle size={13} aria-hidden /> Abaixo de 75%
                              </span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {/* Justificativas Editáveis para Faltas Justificadas (FJ — FE-16) */}
            {freqBimester !== "Consolidado" && justifiedEntries.length > 0 && (
              <div className="px-5 py-4 bg-[#EEF2FF] border-t border-[#C7D2FE] space-y-2.5">
                <h3 className="text-xs font-bold text-[#3730A3] uppercase tracking-wider">
                  Justificativas das Faltas Justificadas (FJ) — Editável antes de publicar
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {justifiedEntries.map((item) => (
                    <div key={item.key} className="bg-white p-3 rounded-lg border border-[#C7D2FE] space-y-1">
                      <label
                        htmlFor={`just-${item.key}`}
                        className="block text-xs font-bold text-[#1A2332]"
                      >
                        {item.studentName} — {formatDatePtBr(item.dateStr)}
                      </label>
                      <input
                        id={`just-${item.key}`}
                        name={`justification_${item.key}`}
                        type="text"
                        value={attendanceJustifications[item.key] ?? ""}
                        onChange={(e) => {
                          setAttendanceDirty(true);
                          setAttendanceJustifications((prev) => ({
                            ...prev,
                            [item.key]: e.target.value,
                          }));
                        }}
                        placeholder="Ex.: Atestado médico odontológico"
                        className="w-full px-3 py-1.5 min-h-[38px] text-xs border border-[#94A3B8] rounded-lg text-[#1A2332]"
                      />
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Legenda */}
            <div className="bg-[#FAFBFD] p-4 border-t border-[#EEF2F7] text-xs text-[#4A5568] flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2 flex-wrap font-semibold">
                {/* FE-17: legenda em linguagem comum */}
                <span className="font-bold text-[#1A2332] uppercase tracking-wide mr-1">Legenda:</span>
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[#E6F4EA] text-[#0B4622] border border-[#A3CFBB]">
                  <strong>P</strong> presente
                </span>
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[#FCE8E6] text-[#7A1C1C] border border-[#F5C2C7]">
                  <strong>F</strong> falta
                </span>
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[#EEF2FF] text-[#4338CA] border border-[#C7D2FE]">
                  <strong>FJ</strong> falta justificada (atestado)
                </span>
                <span className="text-xs font-normal text-[#4A5568]">
                  O número antes da letra é a quantidade de aulas (ex.: 1P 1F = presente em uma aula e faltou na outra).
                </span>
              </div>
              <div className="text-[11px] text-[#5A6878] italic">
                Frequência mínima legal: 75% (LDB Art. 24, VI).
              </div>
            </div>
          </section>
        </>
      )}

      {/* 3. PAINEL DE GESTÃO DE AVISOS E COMUNICADOS (FE-19 / FE-20 / FE-21 / FE-22) */}
      {tipoRegistro === "avisos" && (
        <section aria-label="Gestão de avisos e comunicados" className="bg-white rounded-xl border border-[#C8D5E8] shadow-sm mb-5 overflow-hidden">
          <div className="px-5 py-4 border-b border-[#EEF2F7] flex items-center justify-between flex-wrap gap-3">
            <div>
              <h2 className="text-sm font-bold text-[#1A2332]">
                Mural de Avisos e Comunicados — {selectedSubject} ({formatClassroomNamePtBr(currentClass?.name)})
              </h2>
              <p className="text-xs text-[#4A5568] mt-0.5">
                Publique, edite ou exclua seus comunicados pedagógicos e acompanhe a confirmação de leitura.
              </p>
            </div>

            <button
              type="button"
              onClick={handleOpenCreateAnnModal}
              className="inline-flex items-center gap-1.5 min-h-[40px] px-4 py-2 bg-[#1B4F8A] hover:bg-[#15407A] text-white text-xs font-bold rounded-lg shadow-sm transition-colors"
            >
              <Plus size={14} aria-hidden />
              Novo Aviso / Comunicado
            </button>
          </div>

          <div className="table-responsive-wrapper">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-[#FAFBFD] text-[#1A2332] border-b border-[#EEF2F7]">
                <tr>
                  <th scope="col" className="px-5 py-3.5 font-bold uppercase tracking-wider min-w-[240px]">Título e Resumo</th>
                  <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center">Destinatário</th>
                  <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider">Emissor</th>
                  <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider">Prioridade & Tags</th>
                  <th scope="col" className="px-3 py-3.5 font-bold uppercase tracking-wider text-center whitespace-nowrap">Data</th>
                  <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center">Leitura</th>
                  <th scope="col" className="px-4 py-3.5 font-bold uppercase tracking-wider text-center">Ações</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF2F7]">
                {filteredTeacherAnnouncements.length > 0 ? (
                  filteredTeacherAnnouncements.map((ann) => {
                    const cat = ann.category || "GENERAL";
                    const canManage = (ann.sender_role || "").toUpperCase() === "PROFESSOR";
                    return (
                      <tr key={ann.id} className="hover:bg-[#FAFBFD]">
                        <td className="px-5 py-3.5 min-w-[240px] max-w-md">
                          <div className="font-bold text-sm text-[#1A2332] leading-snug">{ann.title}</div>
                          <div className="text-xs text-[#4A5568] line-clamp-2 mt-0.5">{ann.content}</div>
                        </td>
                        <td className="px-4 py-3.5 text-center">
                          {ann.target_type === "STUDENT" ? (
                            // FE-20: etiqueta retangular compacta, sem pictogramas (a linha da tabela fica alinhada)
                            <span
                              className="inline-flex items-center px-2 py-0.5 text-xs font-bold rounded-md bg-[#E0E7FF] text-[#3730A3] border border-[#C7D2FE] whitespace-nowrap"
                              title={ann.student_name || undefined}
                            >
                              Aluno: {shortPersonName(ann.student_name) || "específico"}
                            </span>
                          ) : ann.target_type === "CLASSROOM" ? (
                            <span className="inline-flex items-center px-2.5 py-1 text-[11px] font-bold rounded-full bg-[#F3F4F6] text-[#374151] border border-[#E5E7EB]">
                              Turma ({formatClassroomNamePtBr(currentClass?.name)})
                            </span>
                          ) : (
                            <span className="inline-flex items-center px-2.5 py-1 text-[11px] font-bold rounded-full bg-[#FEF3C7] text-[#92400E] border border-[#FDE68A]">
                              Geral (Escola Toda)
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3.5 font-semibold text-[#1A2332]">
                          {ann.sender || "Coordenação Pedagógica"}
                        </td>
                        <td className="px-4 py-3.5">
                          <div className="flex items-center gap-1.5 flex-wrap">
                            <span
                              className={`inline-flex items-center px-2 py-0.5 text-xs font-bold rounded-full ${
                                cat === "URGENT"
                                  ? "bg-[#FEE2E2] text-[#7B1C1C]"
                                  : cat === "IMPORTANT"
                                  ? "bg-[#FEF3C7] text-[#92400E]"
                                  : cat === "EVENT"
                                  ? "bg-[#EEF2FF] text-[#4338CA]"
                                  : "bg-[#EEF2F7] text-[#1A2332]"
                              }`}
                            >
                              {cat === "URGENT"
                                ? "Urgente"
                                : cat === "IMPORTANT"
                                ? "Importante"
                                : cat === "EVENT"
                                ? "Evento"
                                : "Geral"}
                            </span>
                            {ann.tags?.map((t, idx) => (
                              <span
                                key={idx}
                                style={{
                                  color: readableTagColor(t.color || "#1B4F8A"),
                                  backgroundColor: t.bg || (t.color ? `${t.color}18` : "#EEF2F7"),
                                  borderColor: t.color || "#C8D5E8",
                                }}
                                className="inline-flex items-center px-1.5 py-0.5 text-xs font-bold rounded border"
                              >
                                #{t.label}
                              </span>
                            ))}
                          </div>
                        </td>
                        <td className="px-3 py-3.5 text-center tabular-nums text-xs text-[#5A6878] whitespace-nowrap">
                          {formatDatePtBr(ann.date_published)}
                        </td>
                        <td className="px-4 py-3.5 text-center">
                          {ann.is_read ? (
                            <div>
                              <span className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-bold rounded-full bg-[#E6F4EA] text-[#0B4622] border border-[#A3CFBB] whitespace-nowrap">
                                <CheckCircle size={12} aria-hidden />
                                Lido pelo Responsável
                              </span>
                              {ann.read_at && (
                                <span className="block text-xs text-[#5A6878] tabular-nums mt-0.5">
                                  {formatDatePtBr(ann.read_at)}
                                </span>
                              )}
                            </div>
                          ) : (
                            <span className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-bold rounded-full bg-[#F3F4F6] text-[#4B5563] border border-[#E5E7EB] whitespace-nowrap">
                              <Clock size={12} aria-hidden />
                              Aguardando Leitura
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3.5 text-center">
                          {canManage ? (
                            <div className="inline-flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={() => handleOpenEditAnnModal(ann)}
                                className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-bold text-[#1B4F8A] hover:bg-[#EEF2F7] rounded-lg border border-[#1B4F8A] transition-colors"
                                aria-label={`Editar aviso ${ann.title}`}
                              >
                                <Edit size={12} aria-hidden />
                                Editar
                              </button>
                              <button
                                type="button"
                                onClick={() => setConfirmDeleteAnn(ann)}
                                className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-bold text-[#7B1C1C] bg-[#FEE2E2] hover:bg-[#FECACA] rounded-lg border border-[#FCA5A5] transition-colors"
                                aria-label={`Excluir aviso ${ann.title}`}
                              >
                                <Trash2 size={12} aria-hidden />
                                Excluir
                              </button>
                            </div>
                          ) : (
                            <span className="text-[11px] font-semibold text-[#5A6878]">Institucional</span>
                          )}
                        </td>
                      </tr>
                    );
                  })
                ) : (
                  <tr>
                    <td colSpan={7} className="px-5 py-8 text-center text-[#5A6878]">
                      Nenhum comunicado encontrado para os filtros selecionados.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Botão Publicar no Sistema */}
      {(isSpecificAssessmentMode || (tipoRegistro === "frequencia" && freqBimester !== "Consolidado")) && (
        <div className="flex gap-3">
          <button
            type="button"
            onClick={() => setShowModal(true)}
            disabled={isSubmitting}
            className="min-h-[44px] px-6 py-3 bg-[#1B4F8A] hover:bg-[#15407A] text-white font-bold rounded-xl text-sm shadow-sm transition-colors"
          >
            {isSubmitting ? "Sincronizando..." : "Publicar no Sistema"}
          </button>
        </div>
      )}

      {/* MODAL DE AVISOS (todos os campos com id/name/label htmlFor e sem impersonação — A11Y-07 / FE-19) */}
      {showAnnModal && (
        <div
          ref={annModalRef}
          role="dialog"
          aria-modal="true"
          tabIndex={-1}
          aria-labelledby="ann-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm outline-none"
        >
          <div className="relative bg-white rounded-2xl shadow-2xl max-w-2xl w-full border border-[#C8D5E8] overflow-hidden max-h-[90vh] flex flex-col">
            <div className="flex items-center justify-between px-6 pt-6 pb-4 border-b border-[#EEF2F7]">
              <h2 id="ann-modal-title" className="font-bold text-[#1A2332] text-lg font-['Source_Serif_4'] flex items-center gap-2">
                <Megaphone size={20} className="text-[#1B4F8A]" aria-hidden />
                {isEditingAnn ? "Editar Aviso / Comunicado" : "Novo Aviso / Comunicado Pedagógico"}
              </h2>
              <button
                type="button"
                onClick={() => setShowAnnModal(false)}
                className="text-gray-500 hover:text-gray-700 rounded-lg p-1.5"
                aria-label="Fechar modal de aviso"
              >
                <X size={18} aria-hidden />
              </button>
            </div>

            <div className="p-6 space-y-4 overflow-y-auto text-sm flex-1">
              <p className="text-xs text-[#4A5568] bg-[#FAFBFD] border border-[#C8D5E8] rounded-lg px-3 py-2">
                <strong>Emissor autenticado:</strong> Prof. Carlos Mendes — {selectedSubject} ({formatClassroomNamePtBr(currentClass?.name)})
              </p>

              <div>
                <label htmlFor="ann-title-input" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                  Título do Comunicado *
                </label>
                <input
                  id="ann-title-input"
                  name="ann_title"
                  type="text"
                  value={annTitle}
                  onChange={(e) => setAnnTitle(e.target.value)}
                  className="w-full px-3 py-2 min-h-[44px] border-2 border-[#5A6878] rounded-lg font-bold text-[#1A2332]"
                  placeholder="Ex.: Plantão Especial de Geometria Plana"
                />
              </div>

              <div>
                <label htmlFor="ann-content-input" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                  Mensagem / Conteúdo do Aviso *
                </label>
                <textarea
                  id="ann-content-input"
                  name="ann_content"
                  rows={3}
                  value={annContent}
                  onChange={(e) => setAnnContent(e.target.value)}
                  className="w-full px-3 py-2 border-2 border-[#5A6878] rounded-lg text-[#1A2332]"
                  placeholder="Digite o texto detalhado do comunicado para os responsáveis..."
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="ann-target-select" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                    Destinatário
                  </label>
                  <select
                    id="ann-target-select"
                    name="ann_target_type"
                    value={annTargetType}
                    onChange={(e) => setAnnTargetType(e.target.value as "CLASSROOM" | "STUDENT" | "ALL")}
                    className="w-full px-3 py-2 min-h-[44px] border-2 border-[#5A6878] rounded-lg font-semibold text-[#1A2332]"
                  >
                    <option value="CLASSROOM">Toda a Turma ({formatClassroomNamePtBr(currentClass?.name)})</option>
                    <option value="STUDENT">Aluno Específico da Turma</option>
                    <option value="ALL">Geral (Toda a Escola)</option>
                  </select>
                </div>

                {annTargetType === "STUDENT" && (
                  <div>
                    <label htmlFor="ann-student-select" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                      Selecionar Aluno Específico
                    </label>
                    <select
                      id="ann-student-select"
                      name="ann_student_id"
                      value={annStudentId || ""}
                      onChange={(e) => setAnnStudentId(Number(e.target.value))}
                      className="w-full px-3 py-2 min-h-[44px] border-2 border-[#5A6878] rounded-lg font-semibold text-[#1A2332]"
                    >
                      {students.map((st) => (
                        <option key={st.student_id} value={st.student_id}>
                          {st.name} ({st.registration})
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                <div>
                  <label htmlFor="ann-category-select" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                    Prioridade / Nível de Urgência
                  </label>
                  <select
                    id="ann-category-select"
                    name="ann_category"
                    value={annCategory}
                    onChange={(e) => setAnnCategory(e.target.value as "GENERAL" | "IMPORTANT" | "URGENT" | "EVENT")}
                    className="w-full px-3 py-2 min-h-[44px] border-2 border-[#5A6878] rounded-lg font-semibold text-[#1A2332]"
                  >
                    <option value="GENERAL">Geral (Informativo)</option>
                    <option value="IMPORTANT">Importante</option>
                    <option value="URGENT">Urgente</option>
                    <option value="EVENT">Evento Escolar</option>
                  </select>
                </div>
              </div>

              <div>
                <span className="block text-xs font-bold text-[#1A2332] uppercase mb-2">
                  Tags Padrão de Assuntos
                </span>
                <div className="flex items-center gap-2 flex-wrap">
                  {STANDARD_TAGS.map((tag) => {
                    const isSelected = annSelectedTags.some(
                      (t) => t.label.toLowerCase() === tag.label.toLowerCase()
                    );
                    return (
                      <button
                        type="button"
                        key={tag.label}
                        aria-pressed={isSelected}
                        onClick={() => handleToggleTag(tag)}
                        style={{
                          backgroundColor: isSelected ? readableTagColor(tag.color) : "#FFFFFF",
                          color: isSelected ? "#FFFFFF" : readableTagColor(tag.color),
                          borderColor: tag.color,
                        }}
                        className="px-2.5 py-1 text-xs font-bold rounded-lg border-2 transition-all flex items-center gap-1 cursor-pointer"
                      >
                        {isSelected && <Check size={12} aria-hidden />}
                        #{tag.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="bg-[#FAFBFD] p-3.5 rounded-xl border border-[#C8D5E8]">
                <label htmlFor="ann-custom-tag-input" className="block text-xs font-bold text-[#1A2332] uppercase mb-2">
                  Criar Nova Tag Personalizada
                </label>
                <div className="flex items-center gap-2 flex-wrap mb-3">
                  <input
                    id="ann-custom-tag-input"
                    name="ann_custom_tag"
                    type="text"
                    value={customTagInput}
                    onChange={(e) => setCustomTagInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        handleAddCustomTag();
                      }
                    }}
                    placeholder="Ex.: OBMEP 2026, Robótica..."
                    className="px-3 py-1.5 min-h-[38px] border-2 border-[#5A6878] rounded-lg text-xs font-bold flex-1 min-w-[160px]"
                  />

                  <div className="flex items-center gap-1.5" role="group" aria-label="Cor da tag personalizada">
                    {COLOR_PALETTE.map((c) => (
                      <button
                        type="button"
                        key={c.color}
                        aria-label={`Cor ${c.label}`}
                        aria-pressed={customTagColor === c.color}
                        onClick={() => setCustomTagColor(c.color)}
                        style={{ backgroundColor: c.color }}
                        className={`w-6 h-6 rounded-full border-2 transition-transform ${
                          customTagColor === c.color ? "scale-125 border-black" : "border-transparent"
                        }`}
                      />
                    ))}
                  </div>

                  <button
                    type="button"
                    onClick={handleAddCustomTag}
                    className="px-3 py-1.5 min-h-[38px] bg-[#1B4F8A] hover:bg-[#15407A] text-white text-xs font-bold rounded-lg flex items-center gap-1"
                  >
                    <Plus size={12} aria-hidden />
                    Adicionar Tag
                  </button>
                </div>

                {annSelectedTags.length > 0 && (
                  <div className="flex items-center gap-1.5 flex-wrap pt-2 border-t border-[#EEF2F7]">
                    <span className="text-[11px] font-bold text-[#5A6878]">Tags anexadas:</span>
                    {annSelectedTags.map((t) => (
                      <span
                        key={t.label}
                        style={{
                          color: t.color,
                          backgroundColor: t.bg || (t.color ? `${t.color}18` : "#EEF2F7"),
                          borderColor: t.color,
                        }}
                        className="inline-flex items-center gap-1 px-2 py-0.5 text-xs font-bold rounded border"
                      >
                        #{t.label}
                        <button
                          type="button"
                          onClick={() => handleRemoveTag(t.label)}
                          className="hover:opacity-75 p-0.5"
                          aria-label={`Remover tag ${t.label}`}
                        >
                          <X size={10} aria-hidden />
                        </button>
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="flex gap-3 justify-end px-6 pb-6 pt-3 border-t border-[#EEF2F7] bg-white">
              <button
                type="button"
                onClick={() => setShowAnnModal(false)}
                className="min-h-[44px] px-4 py-2 rounded-xl text-sm font-semibold border-2 border-[#C8D5E8] text-[#374151] hover:bg-[#EEF2F7]"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={handleSaveAnnouncement}
                disabled={isSavingAnn}
                className="min-h-[44px] px-6 py-2 rounded-xl text-sm font-bold bg-[#1B4F8A] text-white hover:bg-[#15407A] shadow-sm flex items-center gap-1.5"
              >
                <Send size={14} aria-hidden />
                {isSavingAnn ? "Salvando..." : isEditingAnn ? "Atualizar no Mural" : "Publicar no Mural"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal de Nova Avaliação (todos os inputs com id/name/label htmlFor — A11Y-07) */}
      {showAddAvModal && (
        <div
          ref={addAvModalRef}
          role="dialog"
          aria-modal="true"
          tabIndex={-1}
          aria-labelledby="add-av-class-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm outline-none"
        >
          <div className="relative bg-white rounded-2xl shadow-2xl max-w-md w-full border border-[#C8D5E8] overflow-hidden">
            <div className="flex items-center justify-between px-6 pt-6 pb-4 border-b border-[#EEF2F7]">
              <h2 id="add-av-class-title" className="font-bold text-[#1A2332] text-lg font-['Source_Serif_4']">
                Nova Avaliação para a Turma ({selectedBimester})
              </h2>
              <button
                type="button"
                onClick={() => setShowAddAvModal(false)}
                className="text-gray-500 hover:text-gray-700 rounded-lg p-1.5"
                aria-label="Fechar modal de nova avaliação"
              >
                <X size={18} aria-hidden />
              </button>
            </div>

            <div className="p-6 space-y-4 text-sm">
              <p className="text-xs text-[#4A5568]">
                A avaliação será criada para todos os alunos do <strong>{formatClassroomNamePtBr(currentClass?.name)}</strong> em <strong>{selectedSubject}</strong> ({selectedBimester} / {selectedAno}).
              </p>

              <div>
                <label htmlFor="new-av-title" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                  Nome da Avaliação (Sequencial)
                </label>
                <input
                  id="new-av-title"
                  name="new_av_title"
                  type="text"
                  value={newAvTitle}
                  onChange={(e) => setNewAvTitle(e.target.value)}
                  className="w-full px-3 py-2 min-h-[44px] border-2 border-[#5A6878] rounded-lg font-bold text-[#1A2332]"
                  placeholder="Ex.: Avaliação 2"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <SelectField
                  id="modal-av-tipo"
                  label="Tipo"
                  value={newAvType}
                  onChange={setNewAvType}
                  options={["Trabalho", "Prova", "Atividade Prática", "Seminário"]}
                />
                <div>
                  <label htmlFor="new-av-weight" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                    Peso
                  </label>
                  <input
                    id="new-av-weight"
                    name="new_av_weight"
                    type="number"
                    step="0.5"
                    min="0.5"
                    max="5.0"
                    value={newAvWeight}
                    onChange={(e) => setNewAvWeight(e.target.value)}
                    className="w-full px-3 py-2 min-h-[44px] border-2 border-[#5A6878] rounded-lg tabular-nums font-bold text-[#1A2332]"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="new-av-desc" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                  Descrição / Conteúdo (Opcional)
                </label>
                <input
                  id="new-av-desc"
                  name="new_av_description"
                  type="text"
                  value={newAvDesc}
                  onChange={(e) => setNewAvDesc(e.target.value)}
                  className="w-full px-3 py-2 min-h-[44px] border-2 border-[#C8D5E8] rounded-lg text-sm text-[#1A2332]"
                  placeholder="Ex.: Funções e Equações do 2º Grau"
                />
              </div>
            </div>

            <div className="flex gap-3 justify-end px-6 pb-6 pt-2 border-t border-[#EEF2F7]">
              <button
                type="button"
                onClick={() => setShowAddAvModal(false)}
                className="min-h-[44px] px-4 py-2 rounded-xl text-sm font-semibold border-2 border-[#C8D5E8] text-[#374151] hover:bg-[#EEF2F7]"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={handleSaveNewAssessmentForClass}
                disabled={isAddingAv}
                className="min-h-[44px] px-5 py-2 rounded-xl text-sm font-bold bg-[#1B4F8A] text-white hover:bg-[#15407A]"
              >
                {isAddingAv ? "Criando..." : "Criar Avaliação"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal de Edição de Avaliação (A11Y-07) */}
      {showEditAvModal && (
        <div
          ref={editAvModalRef}
          role="dialog"
          aria-modal="true"
          tabIndex={-1}
          aria-labelledby="edit-av-class-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm outline-none"
        >
          <div className="relative bg-white rounded-2xl shadow-2xl max-w-md w-full border border-[#C8D5E8] overflow-hidden">
            <div className="flex items-center justify-between px-6 pt-6 pb-4 border-b border-[#EEF2F7]">
              <h2 id="edit-av-class-title" className="font-bold text-[#1A2332] text-lg font-['Source_Serif_4']">
                Editar {selectedAssessment} ({selectedBimester})
              </h2>
              <button
                type="button"
                onClick={() => setShowEditAvModal(false)}
                className="text-gray-500 hover:text-gray-700 rounded-lg p-1.5"
                aria-label="Fechar modal de edição de avaliação"
              >
                <X size={18} aria-hidden />
              </button>
            </div>

            <div className="p-6 space-y-4 text-sm">
              <div>
                <label htmlFor="edit-av-title" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                  Título / Nome da Avaliação
                </label>
                <input
                  id="edit-av-title"
                  name="edit_av_title"
                  type="text"
                  value={editAvTitle}
                  onChange={(e) => setEditAvTitle(e.target.value)}
                  className="w-full px-3 py-2 min-h-[44px] border-2 border-[#5A6878] rounded-lg font-bold text-[#1A2332]"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <SelectField
                  id="modal-edit-av-tipo"
                  label="Tipo"
                  value={editAvType}
                  onChange={setEditAvType}
                  options={["Prova", "Trabalho", "Atividade Prática", "Seminário"]}
                />
                <div>
                  <label htmlFor="edit-av-weight" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                    Peso
                  </label>
                  <input
                    id="edit-av-weight"
                    name="edit_av_weight"
                    type="number"
                    step="0.5"
                    min="0.5"
                    max="5.0"
                    value={editAvWeight}
                    onChange={(e) => setEditAvWeight(e.target.value)}
                    className="w-full px-3 py-2 min-h-[44px] border-2 border-[#5A6878] rounded-lg tabular-nums font-bold text-[#1A2332]"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="edit-av-desc" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                  Descrição / Conteúdo (Opcional)
                </label>
                <input
                  id="edit-av-desc"
                  name="edit_av_description"
                  type="text"
                  value={editAvDesc}
                  onChange={(e) => setEditAvDesc(e.target.value)}
                  className="w-full px-3 py-2 min-h-[44px] border-2 border-[#C8D5E8] rounded-lg text-sm text-[#1A2332]"
                />
              </div>
            </div>

            <div className="flex gap-3 justify-end px-6 pb-6 pt-2 border-t border-[#EEF2F7]">
              <button
                type="button"
                onClick={() => setShowEditAvModal(false)}
                className="min-h-[44px] px-4 py-2 rounded-xl text-sm font-semibold border-2 border-[#C8D5E8] text-[#374151] hover:bg-[#EEF2F7]"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={handleSaveEditAssessment}
                disabled={isEditingAv}
                className="min-h-[44px] px-5 py-2 rounded-xl text-sm font-bold bg-[#1B4F8A] text-white hover:bg-[#15407A]"
              >
                {isEditingAv ? "Salvando..." : "Salvar Alterações"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL DE CONFIGURAÇÃO DE GRADE HORÁRIA E EXCEÇÕES (100% SQLite + A11Y-07) */}
      {showScheduleConfigModal && (
        <div
          ref={scheduleModalRef}
          role="dialog"
          aria-modal="true"
          tabIndex={-1}
          aria-labelledby="schedule-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm outline-none"
        >
          <div className="relative bg-white rounded-2xl shadow-2xl max-w-3xl w-full border border-[#C8D5E8] overflow-hidden max-h-[92vh] flex flex-col">
            <div className="flex items-center justify-between px-6 pt-6 pb-4 border-b border-[#EEF2F7]">
              <h2 id="schedule-modal-title" className="font-bold text-[#1A2332] text-lg font-['Source_Serif_4'] flex items-center gap-2">
                <Settings size={20} className="text-[#1B4F8A]" aria-hidden />
                Configurar Vigência, Grade Horária e Aulas — {selectedSubject}
              </h2>
              <button
                type="button"
                onClick={() => setShowScheduleConfigModal(false)}
                className="text-gray-500 hover:text-gray-700 rounded-lg p-1.5"
                aria-label="Fechar modal de grade horária"
              >
                <X size={18} aria-hidden />
              </button>
            </div>

            <div className="p-6 space-y-6 overflow-y-auto text-sm flex-1">
              <div className="bg-[#FAFBFD] p-4 rounded-xl border border-[#C8D5E8] space-y-4">
                <h3 className="text-xs font-bold text-[#1A2332] uppercase tracking-wider flex items-center gap-1.5">
                  <CalendarDays size={14} className="text-[#1B4F8A]" aria-hidden />
                  1. Período de Vigência e Duração dos Tempos
                </h3>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <label htmlFor="sched-start-date" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                      Data Inicial de Vigência *
                    </label>
                    <input
                      id="sched-start-date"
                      name="schedule_valid_from"
                      type="date"
                      value={scheduleConfig.startDate}
                      onChange={(e) => setScheduleConfig((prev) => ({ ...prev, startDate: e.target.value }))}
                      className="w-full px-3 py-2 min-h-[42px] border-2 border-[#5A6878] rounded-lg font-bold text-xs text-[#1A2332] tabular-nums"
                    />
                  </div>
                  <div>
                    <label htmlFor="sched-end-date" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                      Data Final de Vigência *
                    </label>
                    <input
                      id="sched-end-date"
                      name="schedule_valid_until"
                      type="date"
                      value={scheduleConfig.endDate}
                      onChange={(e) => setScheduleConfig((prev) => ({ ...prev, endDate: e.target.value }))}
                      className="w-full px-3 py-2 min-h-[42px] border-2 border-[#5A6878] rounded-lg font-bold text-xs text-[#1A2332] tabular-nums"
                    />
                  </div>
                  <div>
                    <label htmlFor="sched-duration" className="block text-xs font-bold text-[#1A2332] uppercase mb-1">
                      Duração por Tempo de Aula
                    </label>
                    <select
                      id="sched-duration"
                      name="schedule_lesson_duration"
                      value={scheduleConfig.lessonDuration}
                      onChange={(e) =>
                        setScheduleConfig((prev) => ({
                          ...prev,
                          lessonDuration: parseInt(e.target.value, 10) as 40 | 45 | 50 | 60,
                        }))
                      }
                      className="w-full px-3 py-2 min-h-[42px] border-2 border-[#5A6878] rounded-lg font-semibold text-xs text-[#1A2332]"
                    >
                      <option value="40">40 minutos</option>
                      <option value="45">45 minutos</option>
                      <option value="50">50 minutos (Padrão)</option>
                      <option value="60">60 minutos</option>
                    </select>
                  </div>
                </div>
              </div>

              <div className="bg-[#FAFBFD] p-4 rounded-xl border border-[#C8D5E8] space-y-3">
                <h3 className="text-xs font-bold text-[#1A2332] uppercase tracking-wider flex items-center gap-1.5">
                  <Clock size={14} className="text-[#1B4F8A]" aria-hidden />
                  2. Dias da Semana e Quantidade de Tempos
                </h3>
                <div className="space-y-2.5 pt-1">
                  {[
                    { dayNum: 1, label: "Segunda-feira" },
                    { dayNum: 2, label: "Terça-feira" },
                    { dayNum: 3, label: "Quarta-feira" },
                    { dayNum: 4, label: "Quinta-feira" },
                    { dayNum: 5, label: "Sexta-feira" },
                    { dayNum: 6, label: "Sábado Letivo" },
                  ].map((wd) => {
                    const isChecked = scheduleConfig.weeklyDays.includes(wd.dayNum);
                    const currentLesson = scheduleConfig.dailyLessons[wd.dayNum] || {
                      lessonCount: 2,
                      slotsText: "1º e 2º tempos (07:30 - 09:10)",
                      startTime: "07:30",
                      endTime: "09:10",
                    };
                    return (
                      <div
                        key={wd.dayNum}
                        className={`p-3 rounded-lg border transition-all ${
                          isChecked ? "bg-white border-[#1B4F8A] shadow-xs" : "bg-[#F3F4F6] border-[#E5E7EB] opacity-75"
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-3">
                          <label
                            htmlFor={`sched-day-${wd.dayNum}`}
                            className="flex items-center gap-2 cursor-pointer font-bold text-xs text-[#1A2332] min-w-[130px]"
                          >
                            <input
                              id={`sched-day-${wd.dayNum}`}
                              name={`schedule_day_${wd.dayNum}`}
                              type="checkbox"
                              checked={isChecked}
                              onChange={() => handleToggleWeeklyDay(wd.dayNum)}
                              className="w-4 h-4 text-[#1B4F8A] rounded"
                            />
                            {wd.label}
                          </label>

                          {isChecked && (
                            <div className="flex flex-wrap items-center gap-2 flex-1 justify-end">
                              <label htmlFor={`sched-count-${wd.dayNum}`} className="sr-only">
                                Quantidade de tempos em {wd.label}
                              </label>
                              <select
                                id={`sched-count-${wd.dayNum}`}
                                name={`schedule_count_${wd.dayNum}`}
                                value={currentLesson.lessonCount}
                                onChange={(e) => {
                                  const count = parseInt(e.target.value, 10);
                                  setScheduleConfig((prev) => ({
                                    ...prev,
                                    dailyLessons: {
                                      ...prev.dailyLessons,
                                      [wd.dayNum]: {
                                        ...currentLesson,
                                        lessonCount: count,
                                        slotsText: `${count} ${count === 1 ? "tempo" : "tempos"}`,
                                      },
                                    },
                                  }));
                                }}
                                className="px-2.5 py-1.5 border border-[#C8D5E8] rounded-lg text-xs font-semibold text-[#1A2332]"
                              >
                                <option value="1">1 Tempo de Aula</option>
                                <option value="2">2 Tempos de Aula</option>
                                <option value="3">3 Tempos de Aula</option>
                                <option value="4">4 Tempos de Aula</option>
                              </select>

                              <div className="flex items-center gap-1">
                                <label htmlFor={`sched-start-${wd.dayNum}`} className="text-[11px] text-[#5A6878]">
                                  Início:
                                </label>
                                <input
                                  id={`sched-start-${wd.dayNum}`}
                                  name={`schedule_start_${wd.dayNum}`}
                                  type="time"
                                  min="07:00"
                                  max="22:00"
                                  value={currentLesson.startTime || "07:30"}
                                  onChange={(e) =>
                                    setScheduleConfig((prev) => ({
                                      ...prev,
                                      dailyLessons: {
                                        ...prev.dailyLessons,
                                        [wd.dayNum]: { ...currentLesson, startTime: e.target.value },
                                      },
                                    }))
                                  }
                                  className="px-2 py-1 border border-[#C8D5E8] rounded text-xs tabular-nums font-bold"
                                />
                              </div>

                              <div className="flex items-center gap-1">
                                <label htmlFor={`sched-end-${wd.dayNum}`} className="text-[11px] text-[#5A6878]">
                                  Fim:
                                </label>
                                <input
                                  id={`sched-end-${wd.dayNum}`}
                                  name={`schedule_end_${wd.dayNum}`}
                                  type="time"
                                  min="07:00"
                                  max="22:00"
                                  value={currentLesson.endTime || "09:10"}
                                  onChange={(e) =>
                                    setScheduleConfig((prev) => ({
                                      ...prev,
                                      dailyLessons: {
                                        ...prev.dailyLessons,
                                        [wd.dayNum]: { ...currentLesson, endTime: e.target.value },
                                      },
                                    }))
                                  }
                                  className="px-2 py-1 border border-[#C8D5E8] rounded text-xs tabular-nums font-bold"
                                />
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="bg-[#FAFBFD] p-4 rounded-xl border border-[#C8D5E8] space-y-4">
                <h3 className="text-xs font-bold text-[#1A2332] uppercase tracking-wider flex items-center gap-1.5">
                  <AlertTriangle size={14} className="text-[#D97706]" aria-hidden />
                  3. Exceções do Calendário
                </h3>

                {scheduleConfig.exceptions.length === 0 ? (
                  <p className="text-xs text-[#5A6878]">Nenhuma exceção cadastrada para esta turma/disciplina.</p>
                ) : (
                  <div className="space-y-2">
                    {scheduleConfig.exceptions.map((exc) => (
                      <div
                        key={exc.id}
                        className="flex items-center justify-between px-3.5 py-2 bg-white rounded-lg border border-[#EEF2F7] text-xs"
                      >
                        <div className="flex items-center gap-2 flex-wrap">
                          <span
                            className={`inline-flex items-center px-2 py-0.5 rounded-full font-bold text-xs ${
                              exc.type === "NO_CLASS"
                                ? "bg-[#FCE8E6] text-[#7A1C1C] border border-[#F5C2C7]"
                                : "bg-[#E6F4EA] text-[#0B4622] border border-[#A3CFBB]"
                            }`}
                          >
                            {exc.type === "NO_CLASS" ? "Sem Aula / Feriado" : `Aula Extra (${exc.lessonCount || 2}T)`}
                          </span>
                          <span className="tabular-nums font-bold text-[#1A2332]">
                            {formatDatePtBr(exc.date)}
                          </span>
                          <span className="text-[#4A5568]">· {exc.reason}</span>
                        </div>
                        <button
                          type="button"
                          onClick={() => void handleRemoveException(exc.id)}
                          className="text-[#C0392B] hover:text-[#902A1F] p-1.5 rounded hover:bg-[#FEE2E2]"
                          aria-label={`Remover exceção do dia ${formatDatePtBr(exc.date)}`}
                        >
                          <Trash2 size={14} aria-hidden />
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                <div className="p-3 bg-white rounded-lg border border-[#C8D5E8] space-y-3">
                  <span className="text-xs font-bold text-[#1A2332] block">Cadastrar Nova Exceção:</span>
                  <div className="grid grid-cols-1 sm:grid-cols-4 gap-2.5 items-end">
                    <div>
                      <label htmlFor="exc-date" className="block text-xs font-bold text-[#5A6878] uppercase mb-1">
                        Data
                      </label>
                      <input
                        id="exc-date"
                        name="exception_date"
                        type="date"
                        value={newExcDate}
                        onChange={(e) => setNewExcDate(e.target.value)}
                        className="w-full px-2.5 py-1.5 min-h-[38px] border border-[#5A6878] rounded text-xs tabular-nums font-bold"
                      />
                    </div>
                    <div>
                      <label htmlFor="exc-type" className="block text-xs font-bold text-[#5A6878] uppercase mb-1">
                        Tipo de Exceção
                      </label>
                      <select
                        id="exc-type"
                        name="exception_type"
                        value={newExcType}
                        onChange={(e) => setNewExcType(e.target.value as "NO_CLASS" | "EXTRA")}
                        className="w-full px-2.5 py-1.5 min-h-[38px] border border-[#5A6878] rounded text-xs font-semibold"
                      >
                        <option value="NO_CLASS">Sem Aula / Feriado</option>
                        <option value="EXTRA">Aula Extra / Reposição</option>
                      </select>
                    </div>
                    <div>
                      <label htmlFor="exc-reason" className="block text-xs font-bold text-[#5A6878] uppercase mb-1">
                        Motivo / Descrição
                      </label>
                      <input
                        id="exc-reason"
                        name="exception_reason"
                        type="text"
                        value={newExcReason}
                        onChange={(e) => setNewExcReason(e.target.value)}
                        placeholder="Ex.: Feriado Municipal"
                        className="w-full px-2.5 py-1.5 min-h-[38px] border border-[#5A6878] rounded text-xs font-semibold"
                      />
                    </div>
                    <div>
                      <button
                        type="button"
                        onClick={() => void handleAddException()}
                        className="w-full min-h-[38px] px-3 py-1.5 bg-[#1B4F8A] hover:bg-[#15407A] text-white text-xs font-bold rounded-lg flex items-center justify-center gap-1"
                      >
                        <Plus size={13} aria-hidden />
                        Adicionar
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div className="flex gap-3 justify-end px-6 pb-6 pt-3 border-t border-[#EEF2F7] bg-white">
              <button
                type="button"
                onClick={() => setShowScheduleConfigModal(false)}
                className="min-h-[44px] px-5 py-2.5 rounded-xl text-sm font-semibold border-2 border-[#C8D5E8] text-[#374151] hover:bg-[#EEF2F7]"
              >
                Cancelar
              </button>
              <button
                type="button"
                disabled={savingSchedule}
                onClick={() => void handleSaveScheduleToBackend()}
                className="min-h-[44px] px-6 py-2.5 rounded-xl text-sm font-bold bg-[#1B4F8A] hover:bg-[#15407A] text-white shadow-sm"
              >
                {savingSchedule ? "Salvando..." : "Salvar e Aplicar Grade Horária"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal de Confirmação de Publicação */}
      {showModal && (
        <div
          ref={confirmModalRef}
          role="dialog"
          aria-modal="true"
          tabIndex={-1}
          aria-labelledby="modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm outline-none"
        >
          <div className="relative bg-white rounded-2xl shadow-2xl max-w-lg w-full border border-[#C8D5E8] overflow-hidden">
            <div className="flex items-center gap-3 px-6 pt-6 pb-4 border-b border-[#EEF2F7]">
              <AlertTriangle size={20} className="text-[#7D4E00]" aria-hidden />
              <h2 id="modal-title" className="font-bold text-[#1A2332] text-lg font-['Source_Serif_4']">
                Confirmar publicação
              </h2>
            </div>
            <div className="px-6 py-5 text-sm text-[#1A2332]">
              <p>
                Deseja publicar? Os dados ficam disponíveis imediatamente para as famílias e os estudantes.
              </p>
            </div>
            <div className="flex gap-3 justify-end px-6 pb-6">
              <button
                type="button"
                onClick={() => setShowModal(false)}
                className="min-h-[44px] px-5 py-2.5 rounded-xl text-sm font-semibold border-2 border-[#C8D5E8]"
              >
                Cancelar
              </button>
              <button
                type="button"
                onClick={() => void handlePublicarConfirmado()}
                className="min-h-[44px] px-6 py-2.5 rounded-xl text-sm font-bold bg-[#1B4F8A] text-white"
              >
                Sim, Publicar no Banco
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ConfirmDialog para Limpar Chamada do Dia (FE-19) */}
      <ConfirmDialog
        open={confirmClearDay !== null}
        destructive
        title="Limpar chamada do dia?"
        description={
          confirmClearDay
            ? `Deseja limpar as marcações de presença de todos os alunos no dia ${confirmClearDay.dayNumber} (${confirmClearDay.weekdayShort})?`
            : ""
        }
        confirmLabel="Sim, Limpar"
        onConfirm={() => {
          if (confirmClearDay) applyClearDayPresence(confirmClearDay);
          setConfirmClearDay(null);
        }}
        onCancel={() => setConfirmClearDay(null)}
      />

      {/* ConfirmDialog para Excluir Aviso do Docente (FE-19) */}
      <ConfirmDialog
        open={confirmDeleteAnn !== null}
        destructive
        title="Excluir comunicado?"
        description={
          confirmDeleteAnn
            ? `Deseja excluir permanentemente o comunicado "${confirmDeleteAnn.title}"? Ele será removido do mural dos responsáveis.`
            : ""
        }
        confirmLabel="Sim, Excluir"
        onConfirm={() => void handleConfirmDeleteAnnouncement()}
        onCancel={() => setConfirmDeleteAnn(null)}
      />
    </div>
  );
}

// ─── Developer & Institutional Screens ───────────────────────────────────────

function SwaggerApiScreen() {
  // FE-05: um único título (o Swagger embutido esconde o próprio cabeçalho) e iframe na altura do conteúdo
  const frameRef = useRef<HTMLIFrameElement | null>(null);
  const [frameHeight, setFrameHeight] = useState(900);
  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      if (event.source !== frameRef.current?.contentWindow) return;
      if (event.data?.type === "traces-swagger-height" && typeof event.data.height === "number") {
        setFrameHeight(Math.max(600, Math.ceil(event.data.height) + 16));
      }
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, []);
  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      <div className="bg-white p-5 sm:p-6 rounded-xl shadow-sm border border-[#C8D5E8]">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
          <div>
            <h1 className="text-2xl font-bold text-[#1A2332] font-['Source_Serif_4'] flex items-center gap-2">
              <Code className="text-[#1B4F8A] shrink-0" size={26} aria-hidden="true" />
              Documentação da API (Swagger UI)
            </h1>
            <p className="text-sm text-[#4A5568] mt-1">
              Especificação OpenAPI 3.0.3 com teste interativo das rotas. Faça login em <code>POST /api/auth/login</code> e
              use “Authorize” com o token.
            </p>
          </div>

          <a
            href="/docs"
            target="_blank"
            rel="noopener noreferrer"
            className="min-h-[44px] px-4 py-2 bg-[#1B4F8A] hover:bg-[#153D6B] text-white font-bold text-sm rounded-lg shadow-sm inline-flex items-center gap-2 transition-all"
          >
            <ExternalLink size={16} aria-hidden="true" />
            Abrir em página inteira
          </a>
        </div>

        <iframe
          ref={frameRef}
          src="/docs"
          title="Swagger UI — documentação interativa da API do TrAcEs"
          className="w-full border border-[#CBD5E1] rounded-xl bg-[#FAFBFD]"
          style={{ height: frameHeight }}
        />
      </div>
    </div>
  );
}

function IntegrantesScreen({
  onBack,
  apiSummary,
}: {
  onBack: () => void;
  apiSummary: { pathCount: number; operationCount: number; version: string } | null;
}) {
  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      <BackLink label="Voltar ao Painel" onClick={onBack} />

      {/* Integrantes da Equipe */}
      <section className="bg-white p-6 sm:p-8 rounded-xl shadow-sm border border-[#C8D5E8] space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-[#1A2332] font-['Source_Serif_4'] flex items-center gap-2">
            <Users className="text-[#1B4F8A] shrink-0" size={26} aria-hidden="true" />
            Integrantes da Equipe de Desenvolvimento
          </h1>
          <p className="text-sm text-[#4A5568] mt-1">
            O TrAcEs — Trilha de Acompanhamento Estudantil foi idealizado e implementado pelos seguintes discentes:
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Discente 1 */}
          <article className="p-5 rounded-xl border border-[#C8D5E8] bg-[#FAFBFD] shadow-xs space-y-3">
            <div className="flex items-center gap-3">
              <div
                aria-hidden="true"
                className="w-12 h-12 rounded-full bg-[#1B4F8A] text-white flex items-center justify-center font-bold text-lg shadow-sm shrink-0"
              >
                AT
              </div>
              <div>
                <h2 className="font-bold text-base text-[#1A2332]">Antonio Alex Dayson Tomaz</h2>
                <p className="text-xs text-[#4A5568]">Desenvolvedor Full-stack & Analista de Usabilidade</p>
              </div>
            </div>
            <div className="text-xs space-y-1 text-[#374151] border-t border-[#EEF2F7] pt-3">
              <p><strong>Curso:</strong> Análise e Desenvolvimento de Sistemas (ADS)</p>
              <p><strong>Instituição:</strong> Universidade Federal do Cariri (UFCA)</p>
              <p>
                <strong>Contato:</strong>{" "}
                <a href="mailto:alex.dayson@aluno.ufca.edu.br" className="text-[#1B4F8A] hover:underline font-semibold">
                  alex.dayson@aluno.ufca.edu.br
                </a>
              </p>
            </div>
          </article>

          {/* Discente 2 */}
          <article className="p-5 rounded-xl border border-[#C8D5E8] bg-[#FAFBFD] shadow-xs space-y-3">
            <div className="flex items-center gap-3">
              <div
                aria-hidden="true"
                className="w-12 h-12 rounded-full bg-[#0F3B6C] text-white flex items-center justify-center font-bold text-lg shadow-sm shrink-0"
              >
                MT
              </div>
              <div>
                <h2 className="font-bold text-base text-[#1A2332]">Maria Alexsandra Tomaz</h2>
                <p className="text-xs text-[#4A5568]">Designer de Interface (UI/UX) & Engenheira de Requisitos</p>
              </div>
            </div>
            <div className="text-xs space-y-1 text-[#374151] border-t border-[#EEF2F7] pt-3">
              <p><strong>Curso:</strong> Análise e Desenvolvimento de Sistemas (ADS)</p>
              <p><strong>Instituição:</strong> Universidade Federal do Cariri (UFCA)</p>
              <p>
                <strong>Contato:</strong>{" "}
                <a href="mailto:alexsandra.tomaz@aluno.ufca.edu.br" className="text-[#1B4F8A] hover:underline font-semibold">
                  alexsandra.tomaz@aluno.ufca.edu.br
                </a>
              </p>
            </div>
          </article>
        </div>
      </section>

      {/* Informações Institucionais */}
      <section className="bg-white p-6 sm:p-8 rounded-xl shadow-sm border border-[#C8D5E8] space-y-4">
        <h2 className="text-xl font-bold text-[#1A2332] font-['Source_Serif_4']">
          Informações Acadêmicas
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4 text-xs">
          <div className="p-3.5 rounded-lg bg-[#FAFBFD] border border-[#C8D5E8]">
            <span className="block text-[#4A5568] font-bold">Disciplina</span>
            <span className="font-semibold text-[#1A2332]">Projeto Integrado 4 (PI4-EP2)</span>
          </div>
          <div className="p-3.5 rounded-lg bg-[#FAFBFD] border border-[#C8D5E8]">
            <span className="block text-[#4A5568] font-bold">Curso</span>
            <span className="font-semibold text-[#1A2332]">Análise e Desenvolvimento de Sistemas</span>
          </div>
          <div className="p-3.5 rounded-lg bg-[#FAFBFD] border border-[#C8D5E8]">
            <span className="block text-[#4A5568] font-bold">Instituição</span>
            <span className="font-semibold text-[#1A2332]">Universidade Federal do Cariri (UFCA)</span>
          </div>
          <div className="p-3.5 rounded-lg bg-[#FAFBFD] border border-[#C8D5E8]">
            <span className="block text-[#4A5568] font-bold">Localização</span>
            <span className="font-semibold text-[#1A2332]">Juazeiro do Norte, Ceará, Brasil</span>
          </div>
          <div className="p-3.5 rounded-lg bg-[#FAFBFD] border border-[#C8D5E8]">
            <span className="block text-[#4A5568] font-bold">Ano de Desenvolvimento</span>
            <span className="font-semibold text-[#1A2332]">2026</span>
          </div>
          <div className="p-3.5 rounded-lg bg-[#FAFBFD] border border-[#C8D5E8]">
            <span className="block text-[#4A5568] font-bold">API & Cobertura</span>
            <span className="font-semibold text-[#0B4622]">
              {apiSummary
                ? `${apiSummary.pathCount} rotas (${apiSummary.operationCount} operações) · 128+ testes`
                : "API RESTful OpenAPI 3.0.3 · 128+ testes"}
            </span>
          </div>
        </div>
      </section>
    </div>
  );
}

function SobreScreen({
  onBack,
  apiSummary,
}: {
  onBack: () => void;
  apiSummary: { pathCount: number; operationCount: number; version: string } | null;
}) {
  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      <BackLink label="Voltar ao Painel" onClick={onBack} />

      <article className="bg-white p-6 sm:p-8 rounded-xl shadow-sm border border-[#C8D5E8] space-y-6">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-[#1A2332] font-['Source_Serif_4']">
            Sobre o TrAcEs — Trilha de Acompanhamento Estudantil
          </h1>
          <p className="text-sm text-[#4A5568] mt-2 leading-relaxed">
            O <strong>TrAcEs — Trilha de Acompanhamento Estudantil</strong> é uma plataforma digital integrada de acompanhamento pedagógico, gestão escolar inclusiva e Atendimento Educacional Especializado (AEE) desenvolvida para conectar instituições de ensino, docentes, equipes multidisciplinares e famílias.
          </p>
        </div>

        {/* Engenharia de Software */}
        <section className="space-y-3 border-t border-[#EEF2F7] pt-6">
          <h2 className="text-xl font-bold text-[#1A2332] font-['Source_Serif_4']">
            Engenharia de Software e Clean Architecture
          </h2>
          <p className="text-xs sm:text-sm text-[#374151] leading-relaxed">
            O núcleo operacional do TrAcEs foi implementado com foco em qualidade de software, modularidade, acessibilidade WCAG 2.1 AA/AAA e independência de frameworks no backend (Python 3.12 stdlib):
          </p>
          <ul className="space-y-2 text-xs sm:text-sm text-[#374151] list-disc pl-5">
            <li>
              <strong>Camada de Domínio (Domain):</strong> Entidades de negócio para gestão acadêmica, Secretaria Escolar, Recursos Humanos e Módulo AEE (PEI, Relatório Anual, Práticas Acessíveis, Escalas, Agendamentos e Laudos), com validação de CPF, telefone brasileiro, e-mail, contatos de emergência e notas.
            </li>
            <li>
              <strong>Camada de Aplicação (Application):</strong> Regras de cálculo de médias ponderadas, controle de frequência, autenticação PBKDF2-HMAC-SHA256 + JWT HS256 com RBAC para 7 perfis e exportação estruturada de documentos do AEE (HTML, Word-HTML e Markdown sanitizado).
            </li>
            <li>
              <strong>Camada de Infraestrutura (Infrastructure):</strong> Persistência relacional transacional em SQLite 3 (modo WAL, <strong>41 tabelas</strong> normalizadas e armazenamento controlado de anexos/laudos) utilizando o padrão <em>Repository Pattern</em>.
            </li>
            <li>
              <strong>Camada de Exposição RESTful (API & Controllers):</strong> Servidor HTTP nativo em Python documentado em <strong>OpenAPI 3.0.3 / Swagger UI</strong> com{" "}
              <strong>
                {apiSummary
                  ? `${apiSummary.pathCount} rotas (${apiSummary.operationCount} operações HTTP)`
                  : "mais de 60 rotas RESTful"}
              </strong>{" "}
              (GET, POST, PUT, DELETE, HEAD, OPTIONS).
            </li>
            <li>
              <strong>Frontend SPA Inclusivo:</strong> Interface responsiva em React 18, TypeScript 5, Vite 6 e Tailwind CSS v4 com <strong>7 áreas de atuação</strong> (Pais, Estudante, Docente, Docente AEE, Secretaria, Recursos Humanos e Desenvolvedor) e 10 pictogramas oficiais PCD.
            </li>
          </ul>
        </section>

        {/* Componente Extensionista */}
        <section className="space-y-3 border-t border-[#EEF2F7] pt-6">
          <h2 className="text-xl font-bold text-[#1A2332] font-['Source_Serif_4']">
            Componente Extensionista e Utilidade Social
          </h2>
          <p className="text-xs sm:text-sm text-[#374151] leading-relaxed">
            O Componente Extensionista do TrAcEs valida a utilidade social do software por meio de aplicações práticas dirigidas à comunidade educacional e projetos sociais:
          </p>
          <ol className="space-y-2.5 text-xs sm:text-sm text-[#374151] list-decimal pl-5">
            <li>
              <strong>Profissionalização de Escolas de Pequeno Porte e Cursos Livres:</strong> Automação acadêmica, gestão de matrículas e controle de pessoal acessíveis para instituições do interior (como a região do Cariri cearense).
            </li>
            <li>
              <strong>Educação Inclusiva e AEE Integrado:</strong> Acompanhamento unificado entre Secretaria, Sala Regular, Equipe AEE e famílias com pictogramas PCD, laudos sincronizados, PEI exportável e registro de estratégias acessíveis.
            </li>
            <li>
              <strong>Inclusão Digital Familiar (WCAG 2.1 AA/AAA):</strong> Modo Alto Contraste ≥ 7:1, ajuste tipográfico (80%–140%), navegação completa por teclado e aderência às 10 Heurísticas de Nielsen.
            </li>
          </ol>
        </section>

        {/* IA-03: as informações técnicas que saíram do rodapé */}
        <section className="space-y-3 border-t border-[#EEF2F7] pt-6">
          <h2 className="text-xl font-bold text-[#1A2332] font-['Source_Serif_4']">Acessibilidade e usabilidade</h2>
          <ul className="space-y-2 text-xs sm:text-sm text-[#374151] list-disc pl-5">
            <li>Interface planejada segundo as diretrizes WCAG 2.1, nível AA, com modo de alto contraste.</li>
            <li>Avaliada com base nas 10 heurísticas de usabilidade de Nielsen.</li>
            <li>Backend em Clean Architecture, banco SQLite 3 (modo WAL) e API documentada em OpenAPI 3.0.3.</li>
          </ul>
        </section>

        <section id="privacidade" className="space-y-3 border-t border-[#EEF2F7] pt-6 scroll-mt-40">
          <h2 className="text-xl font-bold text-[#1A2332] font-['Source_Serif_4']">Privacidade e dados pessoais</h2>
          <p className="text-xs sm:text-sm text-[#374151] leading-relaxed">
            O TrAcEs trata dados de estudantes, famílias e servidores apenas para o acompanhamento escolar, conforme a
            Lei Geral de Proteção de Dados (Lei nº 13.709/2018). Cada pessoa entra com a própria conta e vê somente os
            dados ligados a ela: a família vê os próprios filhos; o estudante, os próprios dados; o docente, as próprias
            turmas. Dados de saúde, laudos e informações de deficiência têm acesso restrito aos setores que precisam
            deles. Para corrigir ou pedir informações sobre seus dados, procure a secretaria da escola.
          </p>
        </section>

        {/* Qualidade de Software */}
        <section className="space-y-3 border-t border-[#EEF2F7] pt-6">
          <h2 className="text-xl font-bold text-[#1A2332] font-['Source_Serif_4']">
            Confiabilidade, CI/CD e Suíte de Testes
          </h2>
          <p className="text-xs sm:text-sm text-[#374151] leading-relaxed">
            A integridade do projeto é verificada continuamente por esteira de CI (GitHub Actions e execução local) com <strong>128+ testes automatizados em <code>pytest</code></strong> no backend, testes de componentes em <strong>Vitest</strong> e verificação estática <code>tsc --noEmit</code> + <code>vite build</code> no frontend.
          </p>
        </section>
      </article>
    </div>
  );
}

// ─── Footer ───────────────────────────────────────────────────────────────────

function Footer({
  schoolName,
  onNavigate,
  onOpenAccessibility,
}: {
  schoolName: string;
  onNavigate: (s: Screen) => void;
  onOpenAccessibility: () => void;
}) {
  // IA-03: rodapé institucional igual para todos os perfis; dados técnicos ficam em "Sobre"
  const linkClass =
    "text-white/90 hover:text-yellow-300 hover:underline focus:outline-none focus:ring-2 focus:ring-yellow-400 rounded px-1 py-0.5 min-h-[32px]";
  const goToPrivacy = () => {
    onNavigate("sobre");
    window.setTimeout(() => scrollBelowStickyHeader(document.getElementById("privacidade")), 150);
  };
  return (
    <footer
      id="footer"
      tabIndex={-1}
      role="contentinfo"
      className="mt-auto w-full bg-[#1A2332] text-white py-8 px-4 sm:px-6 print:hidden outline-none"
    >
      <div className="max-w-6xl mx-auto">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 mb-6">
          <div>
            <p className="font-bold text-white font-['Source_Serif_4'] text-lg mb-1">TrAcEs</p>
            <p className="text-white text-xs opacity-90">Trilha de Acompanhamento Estudantil</p>
            {schoolName && <p className="text-white text-xs opacity-90 mt-2">{schoolName}</p>}
            <p className="text-white text-xs opacity-80 mt-1">Dúvidas sobre dados ou acesso: secretaria da escola.</p>
          </div>
          <nav aria-label="Institucional">
            <p className="text-xs font-bold text-white uppercase tracking-wide mb-2">Institucional</p>
            <ul className="space-y-1.5 text-xs">
              <li>
                <button type="button" onClick={() => onNavigate("sobre")} className={linkClass}>
                  Sobre o TrAcEs
                </button>
              </li>
              <li>
                <button type="button" onClick={() => onNavigate("integrantes")} className={linkClass}>
                  Equipe do projeto
                </button>
              </li>
              <li>
                <button type="button" onClick={goToPrivacy} className={linkClass}>
                  Privacidade e dados pessoais
                </button>
              </li>
            </ul>
          </nav>
          <div>
            <p className="text-xs font-bold text-white uppercase tracking-wide mb-2">Acessibilidade</p>
            <ul className="space-y-1.5 text-xs">
              <li>
                <button type="button" onClick={onOpenAccessibility} className={linkClass}>
                  Central de Acessibilidade
                </button>
              </li>
              <li className="text-white/85 px-1">Alto contraste e tamanho da letra na barra do topo.</li>
            </ul>
          </div>
        </div>
        <div className="border-t border-white/20 pt-4 text-xs text-white opacity-80 text-center">
          © 2026 TrAcEs — Trilha de Acompanhamento Estudantil.
        </div>
      </div>
    </footer>
  );
}

// ─── App Root ─────────────────────────────────────────────────────────────────

/** Rota inicial respeitando a sessão: o perfil vem do token, nunca do endereço. */
function resolveRoute(sessionRole: Role | null): { role: Role; screen: Screen } {
  const parsed = parseRouteFromHash();
  if (!sessionRole) return parsed;
  if (parsed.role === sessionRole || parsed.screen === "sobre" || parsed.screen === "integrantes") {
    return { role: sessionRole, screen: isScreenAllowedForRole(sessionRole, parsed.screen) ? parsed.screen : getHomeScreenForRole(sessionRole) };
  }
  return { role: sessionRole, screen: getHomeScreenForRole(sessionRole) };
}

export default function App() {
  const [session, setSession] = useState<UserSession | null>(() => readStoredSession());
  const sessionRole: Role | null = session ? ROLE_FROM_BACKEND[session.role] ?? null : null;
  const initialRoute = resolveRoute(sessionRole);
  const [screen, setScreen] = useState<Screen>(initialRoute.screen);
  // A11Y-02: preferências de acessibilidade lembradas entre visitas (e `prefers-contrast` na primeira)
  const [highContrast, setHighContrast] = useState<boolean>(() => {
    const saved = readA11yPref("traces_alto_contraste");
    if (saved !== null) return saved === "1";
    try {
      return window.matchMedia?.("(prefers-contrast: more)").matches ?? false;
    } catch {
      return false;
    }
  });
  const [fontPercent, setFontPercent] = useState<number>(() => {
    const saved = Number(readA11yPref("traces_tamanho_fonte"));
    return saved >= FONT_MIN && saved <= FONT_MAX ? saved : 100;
  });
  useEffect(() => {
    document.documentElement.classList.toggle("high-contrast", highContrast);
    writeA11yPref("traces_alto_contraste", highContrast ? "1" : "0");
  }, [highContrast]);
  useEffect(() => {
    document.documentElement.style.fontSize = `${fontPercent}%`;
    writeA11yPref("traces_tamanho_fonte", String(fontPercent));
  }, [fontPercent]);
  const [accessibilityModalOpen, setAccessibilityModalOpen] = useState(false);
  const [activeRole, setActiveRole] = useState<Role>(initialRoute.role);
  const [loginNotice, setLoginNotice] = useState<string | null>(null);
  const [authMode, setAuthMode] = useState<string | undefined>(undefined);
  const [schoolName, setSchoolName] = useState<string>("");
  // IA-06: aviso de que o endereço pedido não existe (ou não é deste perfil) e a URL foi corrigida
  const [routeNotice, setRouteNotice] = useState(false);
  // Endereço pedido antes de entrar (ex.: link para #/secretaria/secretaria_novo), retomado após o login
  const requestedRoute = useRef<{ role: Role; screen: Screen } | null>(
    !session && /^#\/(?!entrar)[a-z]+\//.test(typeof window !== "undefined" ? window.location.hash : "")
      ? parseRouteFromHash()
      : null
  );
  const sessionRoleRef = useRef<Role | null>(sessionRole);
  sessionRoleRef.current = sessionRole;
  const [selectedStudentId, setSelectedStudentId] = useState<number>(
    session && session.role === "STUDENT" ? session.id : 1
  );
  const [dependents, setDependents] = useState<ParentDependentSummary[]>([]);
  const [dependentsLoading, setDependentsLoading] = useState<boolean>(false);
  const [unreadCount, setUnreadCount] = useState<number>(0);
  const [apiSummary, setApiSummary] = useState<{
    pathCount: number;
    operationCount: number;
    version: string;
  } | null>(null);
  const [refreshKey, setRefreshKey] = useState<number>(0);
  const [announcement, setAnnouncement] = useState("");
  const mainContentRef = useRef<HTMLElement>(null);
  const isFirstRender = useRef(true);

  useEffect(() => {
    if (typeof window !== "undefined" && window.matchMedia) {
      const contrastQuery = window.matchMedia("(prefers-contrast: more)");
      if (contrastQuery.matches) {
        setHighContrast(true);
        document.documentElement.classList.add("high-contrast");
      }
      const handleContrastChange = (e: MediaQueryListEvent) => {
        setHighContrast(e.matches);
        document.documentElement.classList.toggle("high-contrast", e.matches);
      };
      contrastQuery.addEventListener?.("change", handleContrastChange);
      return () => {
        contrastQuery.removeEventListener?.("change", handleContrastChange);
      };
    }
  }, []);

  // Sessão expirada (401 em qualquer requisição): volta para a tela de entrada com aviso (IA-01 / FE-01)
  useEffect(() => {
    onSessionExpired(() => {
      setSession(null);
      setLoginNotice("Sua sessão expirou. Entre novamente para continuar.");
    });
    return () => onSessionExpired(null);
  }, []);

  // Modo de autenticação da API (faixa "Ambiente de demonstração" quando estiver aberta)
  useEffect(() => {
    let active = true;
    tracesApi.getHealth().then((health) => {
      if (!active) return;
      setAuthMode(health?.auth_mode);
      if (health?.school_name) setSchoolName(health.school_name);
    });
    return () => {
      active = false;
    };
  }, []);

  // Lista compartilhada de dependentes (carregada uma única vez para Dashboard, Boletim, Notas, Frequência e Avisos — FE-11)
  useEffect(() => {
    if (!session) return;
    if (activeRole !== "PARENT" && activeRole !== "STUDENT") return;
    let active = true;
    setDependentsLoading(true);
    tracesApi
      .getDependents()
      .then((list) => {
        if (!active) return;
        setDependents(list);
        if (activeRole === "STUDENT") {
          // FE-06: o estudante vê somente os próprios dados
          setSelectedStudentId(session.id);
        } else if (list.length > 0 && !list.some((d) => d.student_id === selectedStudentId)) {
          setSelectedStudentId(list[0].student_id);
        }
      })
      .catch(() => {
        // Mantém estado atual em caso de indisponibilidade
      })
      .finally(() => {
        if (active) setDependentsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [activeRole, refreshKey, session]);

  // Contador dinâmico do sino de avisos não lidos (FE-04 — evita disparo duplicado quando já está em AvisosScreen, FE-13)
  useEffect(() => {
    if (!session) return;
    if (activeRole !== "PARENT" && activeRole !== "STUDENT") return;
    if (screen === "avisos") return;
    let active = true;
    tracesApi
      .getAnnouncements(selectedStudentId)
      .then((list) => {
        if (active) {
          setUnreadCount(list.filter((a) => !a.is_read).length);
        }
      })
      .catch(() => {
        // Mantém último valor conhecido
      });
    return () => {
      active = false;
    };
  }, [activeRole, selectedStudentId, refreshKey, screen, session]);

  // Métricas reais do OpenAPI para Sobre / Integrantes (FE-05)
  useEffect(() => {
    if (screen !== "sobre" && screen !== "integrantes") return;
    if (apiSummary) return;
    let active = true;
    tracesApi.getOpenApiSummary().then((summary) => {
      if (active && summary) setApiSummary(summary);
    });
    return () => {
      active = false;
    };
  }, [screen, apiSummary]);

  // Atualização de document.title, anúncio ARIA e foco pós-navegação (SEM roubar foco no mount — A11Y-03)
  useEffect(() => {
    if (!session) {
      document.title = "Entrar — TrAcEs";
      return;
    }
    const title = screenTitles[screen] || "TrAcEs — Trilha de Acompanhamento Estudantil";
    document.title = title;

    if (isFirstRender.current) {
      isFirstRender.current = false;
      return;
    }

    const pageName = title.replace(" — TrAcEs", "");
    setAnnouncement(`Página de ${pageName} carregada.`);

    // Reauditoria final: a página já foi levada ao topo; o foco não pode rolar o título para
    // baixo do cabeçalho fixo (no celular a barra de acessibilidade + cabeçalho passam de 200 px)
    const timer = setTimeout(() => {
      mainContentRef.current?.focus({ preventScroll: true });
    }, 50);
    return () => clearTimeout(timer);
  }, [screen, session]);

  // Sincronização bidirecional de rota via Hash URL (preserva perfil e tela no F5 e Voltar/Avançar — FE-02)
  useEffect(() => {
    if (typeof window === "undefined") return;
    const expectedHash = session ? buildHashForRoute(activeRole, screen) : LOGIN_HASH;
    const current = window.location.hash;
    if (current !== expectedHash) {
      // IA-06: endereço inexistente ou de outro perfil — corrige a URL e avisa
      if (session && current.startsWith("#/") && current !== LOGIN_HASH) setRouteNotice(true);
      window.history.replaceState({ screen, role: activeRole }, "", expectedHash);
    }
  }, [session]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const syncFromHash = () => {
      if (!window.location.hash.startsWith("#/")) return;
      const currentRole = sessionRoleRef.current;
      if (!currentRole) {
        if (window.location.hash !== LOGIN_HASH) {
          window.history.replaceState(null, "", LOGIN_HASH);
        }
        return;
      }
      const parsed = resolveRoute(currentRole);
      setActiveRole(parsed.role);
      setScreen(parsed.screen);
      const normalized = buildHashForRoute(parsed.role, parsed.screen);
      if (window.location.hash !== normalized) {
        setRouteNotice(true); // IA-06
        window.history.replaceState({ screen: parsed.screen, role: parsed.role }, "", normalized);
      }
      window.scrollTo({ top: 0, behavior: "instant" });
    };

    window.addEventListener("hashchange", syncFromHash);
    window.addEventListener("popstate", syncFromHash);
    return () => {
      window.removeEventListener("hashchange", syncFromHash);
      window.removeEventListener("popstate", syncFromHash);
    };
  }, []);

  const toggleContrast = () => {
    const next = !highContrast;
    setHighContrast(next);
    setAnnouncement(next ? "Modo alto contraste ativado." : "Modo alto contraste desativado.");
  };

  const changeFontSize = (delta: number) => {
    const next = Math.min(FONT_MAX, Math.max(FONT_MIN, fontPercent + delta));
    if (next === fontPercent) {
      // A11Y-05: no limite, avisa em vez de não fazer nada em silêncio
      setAnnouncement(delta > 0 ? `Tamanho máximo da fonte (${FONT_MAX}%).` : `Tamanho mínimo da fonte (${FONT_MIN}%).`);
      return;
    }
    setFontPercent(next);
    setAnnouncement(`Tamanho da fonte ajustado para ${next}%.`);
  };

  const resetFontSize = () => {
    setFontPercent(100);
    setAnnouncement("Tamanho da fonte restaurado para 100%.");
  };

  const commitRoute = (nextRole: Role, nextScreen: Screen) => {
    setRouteNotice(false);
    const resolvedScreen = isScreenAllowedForRole(nextRole, nextScreen)
      ? nextScreen
      : getHomeScreenForRole(nextRole);
    setActiveRole(nextRole);
    setScreen(resolvedScreen);

    if (typeof window !== "undefined") {
      const nextHash = buildHashForRoute(nextRole, resolvedScreen);
      if (window.location.hash !== nextHash) {
        window.history.pushState({ screen: resolvedScreen, role: nextRole }, "", nextHash);
      }
      window.scrollTo({ top: 0, behavior: "instant" });
    }
  };

  // FE-16: navegação com alterações não publicadas pede confirmação
  const unsaved = useUnsavedChangesRegistry();
  const [pendingLeave, setPendingLeave] = useState<{ action: () => void; messages: string[] } | null>(null);
  const guardLeave = (action: () => void) => {
    if (unsaved.hasUnsavedChanges()) {
      setPendingLeave({ action, messages: unsaved.pendingMessages() });
    } else {
      action();
    }
  };

  const navigate = (s: Screen) => {
    guardLeave(() => commitRoute(activeRole, s));
  };

  const handleLoggedIn = (auth: { user: UserSession }) => {
    const role = ROLE_FROM_BACKEND[auth.user.role];
    if (!role) return;
    const wanted = requestedRoute.current;
    requestedRoute.current = null;
    setDependents([]);
    setUnreadCount(0);
    setSelectedStudentId(role === "STUDENT" ? auth.user.id : 1);
    setLoginNotice(null);
    setSession(auth.user);
    const target = wanted && wanted.role === role && isScreenAllowedForRole(role, wanted.screen)
      ? wanted.screen
      : getHomeScreenForRole(role);
    commitRoute(role, target);
    setAnnouncement(`Você entrou como ${auth.user.name}.`);
  };

  const handleLogout = () => guardLeave(doLogout);

  const doLogout = () => {
    tracesApi.logout();
    setSession(null);
    setDependents([]);
    setUnreadCount(0);
    setSelectedStudentId(1);
    setLoginNotice(null);
    if (typeof window !== "undefined") {
      window.history.pushState(null, "", LOGIN_HASH);
      window.scrollTo({ top: 0, behavior: "instant" });
    }
    setAnnouncement("Você saiu do TrAcEs.");
  };

  const handleBackToRoleHome = () => {
    guardLeave(() => commitRoute(activeRole, getHomeScreenForRole(activeRole)));
  };

  const isFamilyOrStudent = activeRole === "PARENT" || activeRole === "STUDENT";

  return (
    <UnsavedChangesProvider registry={unsaved.registry} requestLeave={guardLeave}>
    <div
      className={`min-h-screen flex flex-col font-['Inter'] ${
        highContrast ? "bg-black text-white" : "bg-[#EEF2F7] text-[#1A2332]"
      }`}
    >
      <div role="status" aria-live="polite" aria-atomic className="sr-only">
        {announcement}
      </div>

      <div id="barra-fixa" className="sticky top-0 z-50 w-full shadow-md">
        <AccessibilityBar
          highContrast={highContrast}
          fontPercent={fontPercent}
          onToggleContrast={toggleContrast}
          onChangeFont={changeFontSize}
          onResetFont={resetFontSize}
          onOpenAccessibilityModal={() => setAccessibilityModalOpen(true)}
        />
        {session ? (
          <Header
            onNavigate={navigate}
            currentScreen={screen}
            highContrast={highContrast}
            activeRole={activeRole}
            userName={session.name}
            onLogout={handleLogout}
            unreadCount={unreadCount}
          />
        ) : (
          <LoginHeader highContrast={highContrast} />
        )}
        {authMode === "demo" && (
          <div
            role="note"
            className={`w-full text-center text-xs font-semibold px-3 py-1.5 ${
              highContrast ? "bg-black text-yellow-300 border-b border-yellow-400" : "bg-[#FFF4D6] text-[#5C4100]"
            }`}
          >
            Ambiente de demonstração: a API está sem autenticação obrigatória (TRACES_AUTH_MODE=demo).
          </div>
        )}
      </div>

      <main
        id="main-content"
        ref={mainContentRef}
        tabIndex={-1}
        className="flex-1 w-full py-2 outline-none focus:outline-none scroll-mt-32"
        aria-label="Conteúdo Principal"
      >
        {session && routeNotice && (
          <div className="max-w-6xl mx-auto px-4 sm:px-6 pt-4">
            <div
              role="status"
              className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E2B04A] bg-[#FFF7E6] px-4 py-2.5 text-sm text-[#5C4100]"
            >
              <span>Página não encontrada — você foi levado ao início.</span>
              <button
                type="button"
                onClick={() => setRouteNotice(false)}
                className="min-h-[44px] px-3 rounded-lg font-semibold hover:underline focus:outline-none focus:ring-2 focus:ring-[#1B4F8A]"
              >
                Fechar aviso
              </button>
            </div>
          </div>
        )}
        {screen === "sobre" ? (
          <SobreScreen onBack={handleBackToRoleHome} apiSummary={apiSummary} />
        ) : screen === "integrantes" ? (
          <IntegrantesScreen onBack={handleBackToRoleHome} apiSummary={apiSummary} />
        ) : !session ? (
          <LoginScreen onLoggedIn={handleLoggedIn} notice={loginNotice} highContrast={highContrast} />
        ) : isFamilyOrStudent ? (
          <>
            {screen === "dashboard" && (
              <DashboardScreen
                onNavigate={navigate}
                onSelectStudent={setSelectedStudentId}
                dependents={dependents}
                loading={dependentsLoading}
                isStudentRole={activeRole === "STUDENT"}
              />
            )}
            {screen === "boletim" && (
              <BoletimScreen
                onNavigate={navigate}
                studentId={selectedStudentId}
                onSelectStudent={setSelectedStudentId}
                dependents={dependents}
                isStudentRole={activeRole === "STUDENT"}
              />
            )}
            {screen === "notas" && (
              <NotasScreen
                onNavigate={navigate}
                studentId={selectedStudentId}
                onSelectStudent={setSelectedStudentId}
                dependents={dependents}
                isStudentRole={activeRole === "STUDENT"}
              />
            )}
            {screen === "frequencia" && (
              <FrequenciaScreen
                onNavigate={navigate}
                studentId={selectedStudentId}
                onSelectStudent={setSelectedStudentId}
                dependents={dependents}
                isStudentRole={activeRole === "STUDENT"}
              />
            )}
            {screen === "avisos" && (
              <AvisosScreen
                onNavigate={navigate}
                studentId={selectedStudentId}
                onSelectStudent={setSelectedStudentId}
                dependents={dependents}
                onUnreadCountChange={setUnreadCount}
                isStudentRole={activeRole === "STUDENT"}
              />
            )}
            {screen === "parent_aee" && (
              <Suspense
                fallback={
                  <div className="max-w-6xl mx-auto p-6 text-sm">Carregando módulo AEE...</div>
                }
              >
                <ParentAEEPortal
                  studentId={selectedStudentId}
                  dependents={dependents}
                  onSelectStudent={setSelectedStudentId}
                  isStudentRole={activeRole === "STUDENT"}
                  highContrast={highContrast}
                  onBack={() => navigate("dashboard")}
                />
              </Suspense>
            )}
          </>
        ) : activeRole === "TEACHER" ? (
          <ProfessorScreen
            activeSection={
              screen === "professor_frequencia"
                ? "frequencia"
                : screen === "professor_avisos"
                ? "avisos"
                : screen === "professor_aee"
                ? "aee"
                : "notas"
            }
            onNavigate={navigate}
            onDataPublished={() => setRefreshKey((k) => k + 1)}
            highContrast={highContrast}
          />
        ) : activeRole === "AEE" ? (
          <Suspense
            fallback={<div className="max-w-6xl mx-auto p-6 text-sm">Carregando módulo AEE...</div>}
          >
            <AEEScreen
              highContrast={highContrast}
              initialTab={
                screen === "aee_equipe"
                  ? "EQUIPE_AGENDA"
                  : screen === "aee_atendimentos"
                  ? "ATENDIMENTOS"
                  : screen === "aee_pei"
                  ? "PEI"
                  : screen === "aee_chamados"
                  ? "CHAMADOS"
                  : "ALUNOS"
              }
            />
          </Suspense>
        ) : activeRole === "SECRETARIA" ? (
          <Suspense
            fallback={
              <div className="max-w-6xl mx-auto p-6 text-sm">Carregando módulo Secretaria...</div>
            }
          >
            <SecretariaScreen
              highContrast={highContrast}
              initialView={screen === "secretaria_novo" ? "form" : "list"}
              onViewModeChange={(mode) => navigate(mode === "form" ? "secretaria_novo" : "secretaria")}
            />
          </Suspense>
        ) : activeRole === "RH" ? (
          <Suspense
            fallback={
              <div className="max-w-6xl mx-auto p-6 text-sm">
                Carregando módulo Recursos Humanos...
              </div>
            }
          >
            <RecursosHumanosScreen
              highContrast={highContrast}
              initialView={screen === "rh_novo" ? "form" : "list"}
              onViewModeChange={(mode) => navigate(mode === "form" ? "rh_novo" : "rh")}
            />
          </Suspense>
        ) : (
          <>
            {screen === "swagger_api" && <SwaggerApiScreen />}
            {screen === "docs_md" && (
              <Suspense
                fallback={
                  <div className="max-w-6xl mx-auto p-6 text-sm">
                    Carregando visualizador de documentação...
                  </div>
                }
              >
                <MarkdownDocsViewer />
              </Suspense>
            )}
          </>
        )}
      </main>

      <Footer
        schoolName={schoolName}
        onNavigate={navigate}
        onOpenAccessibility={() => setAccessibilityModalOpen(true)}
      />

      <AccessibilityModal
        open={accessibilityModalOpen}
        highContrast={highContrast}
        fontPercent={fontPercent}
        onToggleContrast={toggleContrast}
        onChangeFont={changeFontSize}
        onResetFont={resetFontSize}
        onClose={() => setAccessibilityModalOpen(false)}
      />

      <ConfirmDialog
        open={pendingLeave !== null}
        title="Sair sem publicar as alterações?"
        description={`${(pendingLeave?.messages || []).join(" ")} Se sair agora, essas alterações serão perdidas.`}
        confirmLabel="Sair sem salvar"
        cancelLabel="Continuar editando"
        destructive
        onConfirm={() => {
          const leave = pendingLeave?.action;
          setPendingLeave(null);
          unsaved.discardAll();
          leave?.();
        }}
        onCancel={() => setPendingLeave(null)}
      />
    </div>
    </UnsavedChangesProvider>
  );
}
