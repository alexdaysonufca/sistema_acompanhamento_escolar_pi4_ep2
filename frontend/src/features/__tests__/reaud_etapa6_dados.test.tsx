/**
 * Reauditoria UX/QA — Etapa 6 do plano de correções: cálculos exibidos, formulários
 * e perda de dados. Cobre FE-15 (docente e família com o mesmo percentual, vindo da API), FE-07
 * (resumo com unidade), FE-16 (aviso de alterações não publicadas), FE-21 (tipo sanguíneo sem valor
 * presumido), FE-22 (responsável legal = mãe/pai/outra pessoa), FE-23 (erro não acompanha a
 * listagem) e FE-11 (sem "Cannot update a component while rendering").
 */
import React from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../../app/App";
import { SecretariaScreen } from "../secretaria/SecretariaScreen";
import { setAuthSession, tracesApi } from "../../services/api";

const JOAO = { student_id: 1, name: "João Silva Oliveira", registration: "ALU-2026-000001", disabilities: [] };

beforeEach(() => {
  window.sessionStorage.clear();
  window.scrollTo = vi.fn() as any;
  vi.spyOn(tracesApi, "getHealth").mockResolvedValue({ auth_mode: "enforced", demo_accounts: true });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
  window.sessionStorage.clear();
});

function mockDocente() {
  setAuthSession({ token: "t", user: { id: 1, name: "Prof. Carlos Mendes", email: "carlos.mendes@escola.edu.br", role: "TEACHER" } });
  vi.spyOn(tracesApi, "getTeacherClasses").mockResolvedValue([
    { classroom_id: 1, name: "9º Ano A - Manhã", year: "9º Ano", identifier: "A", shift: "MANHA", level: "FUNDAMENTAL_II", subjects: ["Matemática"], students: [JOAO] },
  ] as any);
  vi.spyOn(tracesApi, "getTeacherClassroomGrades").mockResolvedValue({
    classroom_id: 1, subject: "Matemática", academic_year: 2026, assessments: [], students: [{ ...JOAO, grades: {} }],
  } as any);
  vi.spyOn(tracesApi, "getTeacherAnnouncements").mockResolvedValue([]);
  vi.spyOn(tracesApi, "getTeacherSchedules").mockResolvedValue({
    classroom_id: 1, subject: "Matemática", valid_from: "2026-02-01", valid_until: "2026-12-18",
    weekdays: [{ weekday: 1, lessons_count: 2 }], exceptions: [],
  } as any);
  // Só um registro no mês: um recálculo local daria 0% (2 faltas de 2 aulas); a API diz 95,5%
  vi.spyOn(tracesApi, "getTeacherAttendanceMonthly").mockResolvedValue({
    classroom_id: 1, subject: "Matemática", month: 3, year: 2026,
    records: [
      { attendance_id: 1, date: "2026-03-02", student_id: 1, student_name: JOAO.name, is_present: false, is_justified: false,
        justification: null, lessons_count: 2, present_lessons: 0, absent_lessons: 2 },
      // lançamento num sábado, fora da grade configurada (só segundas)
      { attendance_id: 2, date: "2026-03-07", student_id: 1, student_name: JOAO.name, is_present: true, is_justified: false,
        justification: null, lessons_count: 1, present_lessons: 1, absent_lessons: 0 },
    ],
  });
  vi.spyOn(tracesApi, "getTeacherAttendanceConsolidated").mockResolvedValue({
    classroom_id: 1, subject: "Matemática", month: 3, year: 2026,
    students: [{ student_id: 1, name: JOAO.name, registration: JOAO.registration, total_lessons: 22,
      present_lessons: 19, unjustified_absences: 1, justified_absences: 2, attendance_rate: 95.5 }],
  });
}

describe("FE-15 — docente usa os totais da API (mesma conta da família)", () => {
  it("mostra 95,5%, nenhum alerta falso de assiduidade e sinaliza o dia fora da grade", async () => {
    mockDocente();
    window.location.hash = "#/docente/professor_frequencia";
    render(<App />);
    expect(await screen.findByText("95,5%")).toBeTruthy();
    expect(screen.queryByText(/Assiduidade abaixo de 75%/i)).toBeNull();
    expect(screen.getByText(/fora da grade/i)).toBeTruthy();
  });
});

describe("FE-16 — alterações não publicadas", () => {
  it("marcar a chamada e trocar de aba pede confirmação; 'Continuar editando' mantém a tela", async () => {
    mockDocente();
    window.location.hash = "#/docente/professor_frequencia";
    render(<App />);
    // FE-17: a chamada do dia (lista) é a vista inicial
    const grupo = await screen.findByRole("group", { name: /Frequência de João Silva Oliveira/i });
    fireEvent.click(within(grupo).getByRole("button", { name: "Falta" }));
    fireEvent.click(screen.getByRole("button", { name: /^Notas$/ }));
    const dialogo = await screen.findByRole("alertdialog");
    expect(dialogo.textContent).toMatch(/Sair sem publicar as alterações\?/);
    expect(dialogo.textContent).toMatch(/chamada/);
    fireEvent.click(screen.getByRole("button", { name: /Continuar editando/i }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(window.location.hash).toBe("#/docente/professor_frequencia");
  });
});

describe("FE-07 / FE-11 — resumo da família com unidade e sem aviso do React", () => {
  it("explica a frequência considerada em aulas e dias", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 2, 20, 10, 0, 0));
    const consoleError = vi.spyOn(console, "error");
    setAuthSession({ token: "t", user: { id: 1, name: "Maria Silva Oliveira", email: "maria.silva@email.com", role: "PARENT" } });
    vi.spyOn(tracesApi, "getDependents").mockResolvedValue([
      { student_id: 1, name: JOAO.name, registration: JOAO.registration, email: "", classroom: "9º Ano A", shift: "MANHA",
        average_grade: 8, attendance_rate: 95.5, total_absences: 1, alerts: { critical_attendance: false, low_grades: false } },
    ] as any);
    vi.spyOn(tracesApi, "getAnnouncements").mockResolvedValue([
      { id: 1, title: "Reunião", content: "Texto.", category: "GENERAL", sender: "Escola", date_published: "2026-03-01", is_read: false },
    ] as any);
    vi.spyOn(tracesApi, "getReportCard").mockResolvedValue({ student_id: 1, student_name: JOAO.name, report: [] } as any);
    vi.spyOn(tracesApi, "getAttendanceCalendar").mockResolvedValue({
      student_id: 1, student_name: JOAO.name, subject: "Matemática", month: 3, year: 2026,
      summary: { total_classes: 22, presences: 19, absences: 1, justified_absences: 2, attendance_rate: 95.5, minimum_rate: 75 },
      calendar: [
        { day: 11, date: "2026-03-11", weekday: "Wed", status: "JUSTIFIED_ABSENCE", is_weekend: false },
        { day: 20, date: "2026-03-20", weekday: "Fri", status: "ABSENT", is_weekend: false },
      ],
      justifications: [{ date: "2026-03-11", reason: "Atestado", status: "APROVADA" }],
    } as any);

    window.location.hash = "#/pais/frequencia";
    render(<App />);
    expect(
      await screen.findByText(/19 presenças \+ 2 faltas justificadas de 22 aulas — frequência considerada 95,5%/)
    ).toBeTruthy();
    expect(screen.getByText(/2 aulas \(1 dia\)/)).toBeTruthy();
    expect(screen.getByRole("button", { name: /Mês anterior/i })).toBeTruthy();

    window.location.hash = "#/pais/avisos";
    await screen.findByText("Reunião");
    const avisoReact = consoleError.mock.calls.some((args) => String(args[0]).includes("Cannot update a component"));
    expect(avisoReact).toBe(false);
  });
});

describe("FE-21 / FE-22 / FE-23 — formulário da Secretaria", () => {
  beforeEach(() => {
    vi.spyOn(tracesApi, "getSecretariaCatalog").mockResolvedValue({
      blood_types: ["A+", "O+", "NAO_INFORMADO"],
      disability_categories: [], visual_suboptions: [], hearing_suboptions: [], mobility_aids: [],
      accessibility_resources: [], learning_needs: [],
      guardian_roles: ["MAE", "PAI", "RESPONSAVEL_LEGAL", "RESPONSAVEL_FINANCEIRO"],
      emergency_contact_relationships: ["PAI", "MAE", "OUTRO"], states: ["CE"], classrooms: [],
    } as any);
    vi.spyOn(tracesApi, "listSecretariaStudents").mockResolvedValue([]);
  });

  it("tipo sanguíneo e parentesco começam sem valor; envio sem escolher mostra o erro no campo", async () => {
    render(<SecretariaScreen highContrast={false} />);
    fireEvent.click(await screen.findByRole("button", { name: /Novo Cadastro de Aluno/i }));
    const sangue = document.getElementById("st-blood") as HTMLSelectElement;
    const parentesco = document.getElementById("st-emg-rel") as HTMLSelectElement;
    expect(sangue.value).toBe("");
    expect(parentesco.value).toBe("");
    expect(Array.from(sangue.options).map((o) => o.text)).toContain("Não sabe informar");

    fireEvent.click(screen.getByRole("button", { name: /Cadastrar Aluno e Gerar Matrícula/i }));
    expect(await screen.findByText(/Selecione o tipo sanguíneo ou “Não sabe informar”/)).toBeTruthy();
    expect(sangue.getAttribute("aria-invalid")).toBe("true");
    expect(screen.getByText(/Indique quem é o responsável legal/)).toBeTruthy();

    // FE-23: ao voltar para a listagem, o erro do formulário não acompanha
    fireEvent.click(screen.getByRole("button", { name: /Voltar à Listagem/i }));
    await waitFor(() => expect(screen.queryByText(/campo\(s\) pendente\(s\)/)).toBeNull());
  });

  it("'O responsável legal é: a mãe' esconde o bloco duplicado e pede o CPF da mãe", async () => {
    render(<SecretariaScreen highContrast={false} />);
    fireEvent.click(await screen.findByRole("button", { name: /Novo Cadastro de Aluno/i }));
    expect(document.getElementById("g-name-RESPONSAVEL_LEGAL")).toBeTruthy();
    expect(document.getElementById("g-cpf-MAE")).toBeNull();

    fireEvent.click(screen.getByLabelText("A mãe"));
    expect(document.getElementById("g-name-RESPONSAVEL_LEGAL")).toBeNull();
    expect(document.getElementById("g-cpf-MAE")).toBeTruthy();
    expect(screen.getByText(/Os dados da mãe serão usados como responsável legal/)).toBeTruthy();
  });
});
