/**
 * Reauditoria UX/QA — Etapa 7 do plano de correções: arquitetura de informação, menus
 * e linguagem. Cobre IA-02 (um nível de navegação no AEE e um só `header`), IA-04 (sem menu
 * "Listagem / Novo Cadastro"), IA-03 (rodapé institucional sem jargão técnico), IA-06 (rota
 * inválida corrige a URL e avisa) e FE-26 (remover do AEE não é "exclusão").
 */
import React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../../app/App";
import { AEEScreen } from "../aee/AEEScreen";
import { setAuthSession, tracesApi } from "../../services/api";

const CATALOGO_AEE: any = {
  disability_categories: [{ code: "TEA", requires_details: false }],
  visual_suboptions: [], hearing_suboptions: [], mobility_aids: [], accessibility_resources: [], learning_needs: [],
  support_categories: ["SALA_RECURSOS"], weekdays: ["SEGUNDA"], shifts: ["MANHA"], service_request_types: ["REUNIAO"],
  appointment_statuses: ["PENDENTE"], aee_statuses: ["ATIVO"], requester_roles: ["AEE_TEACHER"], pei_statuses: ["PUBLICADO"],
  pei_opinions: [], professionals: [], support_types: [], students: [], classrooms: [],
};
const JOAO_AEE: any = {
  student_id: 1, name: "João Silva Oliveira", registration: "ALU-2026-000001", disabilities: [{ category: "TEA" }],
  current_enrollment: { label: "9º Ano A - Manhã" }, aee_enrollment: { status: "ATIVO", weekly_frequency: 2 },
  emergency_contact: { name: "Maria Silva Oliveira", phone: "(88) 99900-1001", relationship: "MAE" },
  guardians: [], medical_reports: [],
};

function mockAEE(students: any[] = []) {
  vi.spyOn(tracesApi, "getAEECatalog").mockResolvedValue(CATALOGO_AEE);
  vi.spyOn(tracesApi, "listAEEStudents").mockResolvedValue(students);
  vi.spyOn(tracesApi, "listAEEProfessionalSchedules").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listAEEStudentSchedules").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listAEESupportTypes").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listAEESlots").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listAEEAppointments").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listAEEMessages").mockResolvedValue([]);
  vi.spyOn(tracesApi, "listAEEDocuments").mockResolvedValue([]);
}

beforeEach(() => {
  window.sessionStorage.clear();
  window.scrollTo = vi.fn() as any;
  vi.spyOn(tracesApi, "getHealth").mockResolvedValue({ auth_mode: "enforced", demo_accounts: true, school_name: "EMEF Padre Cícero" });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  window.sessionStorage.clear();
});

describe("IA-02 / IA-03 — AEE com um único nível de navegação", () => {
  it("cabeçalho com os 5 destinos, sem abas internas repetidas e com um só header", async () => {
    setAuthSession({ token: "t", user: { id: 5, name: "Equipe AEE", email: "aee@escola.edu.br", role: "AEE" } });
    mockAEE();
    window.location.hash = "#/aee/aee_equipe";
    render(<App />);
    expect(await screen.findByRole("heading", { level: 1, name: "Equipe e Agenda" })).toBeTruthy();
    const menu = screen.getByRole("navigation", { name: /Navegação principal/i });
    expect(Array.from(menu.querySelectorAll("button")).map((b) => b.textContent?.trim())).toEqual([
      "Estudantes", "Equipe e Agenda", "Atendimentos", "PEI", "Chamados",
    ]);
    expect(screen.queryByRole("tablist", { name: /Seções do módulo AEE/i })).toBeNull();
    expect(document.querySelectorAll("header")).toHaveLength(1);
    // subtítulo com a tarefa, sem jargão técnico
    expect(screen.getByText(/Organize as escalas da equipe/i)).toBeTruthy();
  });
});

describe("IA-04 / IA-03 — menus sem redundância e rodapé institucional", () => {
  it("Secretaria sem menu 'Listagem / Novo Cadastro'; rodapé sem termos técnicos e com privacidade", async () => {
    setAuthSession({ token: "t", user: { id: 6, name: "Secretaria Escolar", email: "secretaria@escola.edu.br", role: "SECRETARY" } });
    vi.spyOn(tracesApi, "getSecretariaCatalog").mockResolvedValue({ blood_types: [], disability_categories: [], visual_suboptions: [], hearing_suboptions: [], mobility_aids: [], accessibility_resources: [], learning_needs: [], guardian_roles: [], emergency_contact_relationships: [], states: [], classrooms: [] } as any);
    vi.spyOn(tracesApi, "listSecretariaStudents").mockResolvedValue([]);
    window.location.hash = "#/secretaria/secretaria";
    render(<App />);
    expect(await screen.findByRole("button", { name: /Novo Cadastro de Aluno/i })).toBeTruthy();
    expect(screen.queryByRole("navigation", { name: /Navegação principal/i })).toBeNull();

    const rodape = screen.getByRole("contentinfo");
    expect(rodape.textContent).not.toMatch(/SQLite|WCAG|OpenAPI|Clean Architecture|Nielsen/);
    expect(rodape.textContent).toMatch(/Privacidade e dados pessoais/);
    expect(await screen.findByText("EMEF Padre Cícero")).toBeTruthy();
  });
});

describe("IA-06 — rota inexistente", () => {
  it("corrige a URL para o início do perfil e avisa", async () => {
    setAuthSession({ token: "t", user: { id: 1, name: "Maria Silva Oliveira", email: "maria.silva@email.com", role: "PARENT" } });
    vi.spyOn(tracesApi, "getDependents").mockResolvedValue([]);
    vi.spyOn(tracesApi, "getAnnouncements").mockResolvedValue([]);
    window.location.hash = "#/secretaria/aee_pei";
    render(<App />);
    await waitFor(() => expect(window.location.hash).toBe("#/pais/dashboard"));
    expect(await screen.findByText(/Página não encontrada — você foi levado ao início/i)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Fechar aviso/i }));
    expect(screen.queryByText(/Página não encontrada/i)).toBeNull();
  });
});

describe("FE-26 — remover do AEE", () => {
  it("explica que só o vínculo com o AEE é desfeito", async () => {
    mockAEE([JOAO_AEE]);
    render(<AEEScreen highContrast={false} initialTab="ALUNOS" />);
    fireEvent.click(await screen.findByRole("button", { name: /Remover do AEE/i }));
    const dialogo = await screen.findByRole("alertdialog");
    expect(dialogo.textContent).toMatch(/Remover João do atendimento AEE\?/);
    expect(dialogo.textContent).toMatch(/A ficha na Secretaria, os laudos e os PEIs anteriores serão mantidos/);
    expect(dialogo.textContent).not.toMatch(/não pode ser desfeita/);
  });
});
