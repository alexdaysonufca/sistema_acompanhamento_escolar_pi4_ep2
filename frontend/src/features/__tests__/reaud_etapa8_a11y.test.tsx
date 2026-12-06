/**
 * Reauditoria UX/QA — Etapa 8 do plano de correções: acessibilidade e padronização.
 * Cobre A11Y-01 (foco preso no modal), A11Y-02 (preferências lembradas), A11Y-05 (limite da fonte
 * anunciado), A11Y-08 (setas nas abas), FE-27 (validação dos formulários do AEE), FE-13 (pictograma
 * sem sigla desconhecida) e FE-25 (exemplos com "Ex.:").
 */
import React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../../app/App";
import { AEEScreen } from "../aee/AEEScreen";
import { AccessibilityModal } from "../shared/AccessibilityModal";
import { DisabilityPictograms } from "../shared/DisabilityPictograms";
import { SecretariaScreen } from "../secretaria/SecretariaScreen";
import { setAuthSession, tracesApi } from "../../services/api";

const CATALOGO_AEE: any = {
  disability_categories: [{ code: "TEA", requires_details: false }],
  visual_suboptions: [], hearing_suboptions: [], mobility_aids: [], accessibility_resources: [], learning_needs: [],
  support_categories: ["SALA_RECURSOS"], weekdays: ["SEGUNDA"], shifts: ["MANHA"], service_request_types: ["REUNIAO"],
  appointment_statuses: ["PENDENTE"], aee_statuses: ["ATIVO"], requester_roles: ["AEE_TEACHER"], pei_statuses: ["PUBLICADO"],
  pei_opinions: [], professionals: [{ id: 3, employee_id: 3, name: "Profa. Helena", role: "PROFESSOR", is_aee_teacher: true, active: true }],
  support_types: [], students: [], classrooms: [],
};

function mockAEE() {
  vi.spyOn(tracesApi, "getAEECatalog").mockResolvedValue(CATALOGO_AEE);
  vi.spyOn(tracesApi, "listAEEStudents").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listAEEProfessionalSchedules").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listAEEStudentSchedules").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listAEESupportTypes").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listAEESlots").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listPEIPlans").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listPEIAnnualReports").mockResolvedValue([]);
}

beforeEach(() => {
  window.sessionStorage.clear();
  window.localStorage.clear();
  window.scrollTo = vi.fn() as any;
  document.documentElement.classList.remove("high-contrast");
  document.documentElement.style.fontSize = "";
  vi.spyOn(tracesApi, "getHealth").mockResolvedValue({ auth_mode: "enforced", demo_accounts: true });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  window.localStorage.clear();
});

describe("A11Y-01 — foco preso na Central de Acessibilidade", () => {
  it("Tab no último controle volta ao primeiro; Shift+Tab no primeiro vai ao último", () => {
    render(
      <AccessibilityModal open highContrast={false} fontPercent={100} onToggleContrast={vi.fn()} onChangeFont={vi.fn()} onResetFont={vi.fn()} onClose={vi.fn()} />
    );
    const dialogo = screen.getByRole("dialog");
    const focaveis = Array.from(dialogo.querySelectorAll<HTMLElement>("button:not([disabled])"));
    const ultimo = focaveis[focaveis.length - 1];
    ultimo.focus();
    fireEvent.keyDown(window, { key: "Tab" });
    expect(document.activeElement).toBe(focaveis[0]);
    fireEvent.keyDown(window, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(ultimo);
  });
});

describe("A11Y-02 / A11Y-05 — preferências lembradas e limite da fonte", () => {
  it("alto contraste e tamanho da letra sobrevivem a uma nova visita; no máximo, A+ avisa", async () => {
    setAuthSession({ token: "t", user: { id: 1, name: "Maria Silva Oliveira", email: "maria.silva@email.com", role: "PARENT" } });
    vi.spyOn(tracesApi, "getDependents").mockResolvedValue([]);
    vi.spyOn(tracesApi, "getAnnouncements").mockResolvedValue([]);
    window.location.hash = "#/pais/dashboard";
    const { unmount } = render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /^Alto contraste$/i }));
    for (let i = 0; i < 5; i++) fireEvent.click(screen.getByRole("button", { name: /Aumentar tamanho da fonte/i }));
    const aMais = screen.getByRole("button", { name: /Aumentar tamanho da fonte — máximo atingido \(140%\)/i });
    expect(aMais.getAttribute("aria-disabled")).toBe("true");
    expect(aMais.textContent).toMatch(/máximo/);
    expect(window.localStorage.getItem("traces_alto_contraste")).toBe("1");
    expect(window.localStorage.getItem("traces_tamanho_fonte")).toBe("140");
    unmount();

    document.documentElement.classList.remove("high-contrast");
    document.documentElement.style.fontSize = "";
    render(<App />);
    await waitFor(() => expect(document.documentElement.classList.contains("high-contrast")).toBe(true));
    expect(document.documentElement.style.fontSize).toBe("140%");
    expect(screen.getByRole("button", { name: /^Alto contraste$/i }).getAttribute("aria-pressed")).toBe("true");
  });
});

describe("A11Y-08 / FE-27 — abas com setas e validação do PEI", () => {
  it("seta para a direita leva o foco e a seleção à próxima aba", async () => {
    mockAEE();
    render(<AEEScreen highContrast={false} initialTab="PEI" />);
    const lista = await screen.findByRole("tablist", { name: /Documentos pedagógicos do PEI/i });
    const abas = Array.from(lista.querySelectorAll<HTMLElement>('[role="tab"]'));
    expect(abas[0].getAttribute("tabindex")).toBe("0");
    expect(abas[1].getAttribute("tabindex")).toBe("-1");
    abas[0].focus();
    fireEvent.keyDown(lista, { key: "ArrowRight" });
    expect(document.activeElement).toBe(abas[1]);
    await waitFor(() => expect(abas[1].getAttribute("aria-selected")).toBe("true"));
    fireEvent.keyDown(lista, { key: "Home" });
    expect(document.activeElement).toBe(abas[0]);
  });

  it("PEI enviado vazio mostra o resumo de pendências e leva o foco ao primeiro campo", async () => {
    mockAEE();
    const criar = vi.spyOn(tracesApi, "createPEIPlan");
    render(<AEEScreen highContrast={false} initialTab="PEI" />);
    fireEvent.click(await screen.findByRole("button", { name: /Salvar PEI/i }));
    const resumo = await screen.findByRole("alert");
    expect(resumo.textContent).toMatch(/campos? pendentes?/);
    expect(document.activeElement?.getAttribute("aria-invalid")).toBe("true");
    expect(criar).not.toHaveBeenCalled();
  });
});

describe("FE-13 / FE-25 — pictogramas e exemplos", () => {
  it("pictograma sem sigla desconhecida e rótulo completo quando pedido", () => {
    render(<DisabilityPictograms disabilities={[{ category: "VISUAL", suboption: "BAIXA_VISAO" }]} studentName="João" />);
    expect(screen.queryByText("DV")).toBeNull();
    expect(screen.getByText("Visual")).toBeTruthy();
    cleanup();
    render(<DisabilityPictograms disabilities={[{ category: "VISUAL", suboption: "BAIXA_VISAO" }]} studentName="João" showInlineLegend />);
    // rótulo visível + dica: o texto completo aparece (ao menos uma vez visível)
    expect(screen.getAllByText(/Visual: Baixa visão/).length).toBeGreaterThan(0);
  });

  it("exemplos de preenchimento começam com 'Ex.:'", async () => {
    vi.spyOn(tracesApi, "getSecretariaCatalog").mockResolvedValue({ blood_types: [], disability_categories: [], visual_suboptions: [], hearing_suboptions: [], mobility_aids: [], accessibility_resources: [], learning_needs: [], guardian_roles: [], emergency_contact_relationships: [], states: ["CE"], classrooms: [] } as any);
    vi.spyOn(tracesApi, "listSecretariaStudents").mockResolvedValue([]);
    render(<SecretariaScreen highContrast={false} />);
    fireEvent.click(await screen.findByRole("button", { name: /Novo Cadastro de Aluno/i }));
    const comExemplo = Array.from(document.querySelectorAll<HTMLInputElement>("input[placeholder]")).map((i) => i.placeholder);
    expect(comExemplo).toContain("Ex.: Centro");
    expect(comExemplo).toContain("Ex.: 63010-000");
    expect(comExemplo.filter((t) => !t.startsWith("Ex.:") && /^\(88\)|^000\.|@email\.com$/.test(t))).toEqual([]);
  });
});
