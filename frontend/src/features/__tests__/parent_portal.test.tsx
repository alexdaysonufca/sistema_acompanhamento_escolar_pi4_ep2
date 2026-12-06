import React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../../app/App";
import { setAuthSession, tracesApi } from "../../services/api";
import {
  formatAssessmentTypePtBr,
  formatDatePtBr,
  formatGradePtBr,
  formatShiftPtBr,
} from "../shared/formatters";

beforeEach(() => {
  window.location.hash = "";
  window.scrollTo = vi.fn() as any;
  // Desde a Etapa 3 (IA-01) as telas só aparecem com sessão ativa: o teste começa autenticado
  window.sessionStorage.clear();
  setAuthSession({ token: "token-de-teste", user: { id: 1, name: "Maria Silva Oliveira", email: "maria.silva@email.com", role: "PARENT" } });
  vi.spyOn(tracesApi, "getHealth").mockResolvedValue({ auth_mode: "enforced", demo_accounts: true });
  vi.spyOn(tracesApi, "login").mockResolvedValue({
    token: "demo-jwt-token",
    user: { id: 1, name: "Maria Silva", email: "maria.silva@email.com", role: "PARENT" },
  });
  vi.spyOn(tracesApi, "getDependents").mockResolvedValue([
    {
      student_id: 1,
      name: "João Silva Oliveira",
      registration: "2024001",
      email: "joao.silva@aluno.escola.edu.br",
      classroom: "9º Ano A",
      shift: "MANHA",
      average_grade: 8.4,
      attendance_rate: 90.0,
      total_absences: 2,
      alerts: { critical_attendance: false, low_grades: false },
    },
    {
      student_id: 2,
      name: "Ana Silva Oliveira",
      registration: "2024002",
      email: "ana.silva@aluno.escola.edu.br",
      classroom: "6º Ano B",
      shift: "TARDE",
      average_grade: 5.2,
      attendance_rate: 70.0,
      total_absences: 6,
      alerts: { critical_attendance: true, low_grades: true },
    },
  ]);
  vi.spyOn(tracesApi, "getReportCard").mockResolvedValue({
    student_id: 2,
    student_name: "Ana Silva Oliveira",
    registration: "2024002",
    classroom: "6º Ano B",
    academic_year: 2026,
    report: [
      {
        subject: "Matemática",
        teacher: "Prof. Carlos Mendes",
        bimester_grades: { "1": 5.5, "2": null, "3": null, "4": null },
        final_average: 5.5,
        status: "Recuperação",
      },
    ],
  });
  // Só março/2026 tem aulas: a tela deve abrir no último mês com registro (FE-10)
  const marco2026 = {
    student_id: 1,
    student_name: "João Silva Oliveira",
    subject: "Matemática",
    month: 3,
    year: 2026,
    summary: {
      total_classes: 20,
      presences: 18,
      absences: 1,
      justified_absences: 1,
      attendance_rate: 90,
      minimum_rate: 75,
    },
    calendar: [
      { day: 1, date: "2026-03-01", weekday: "Dom", status: "NO_CLASS", is_weekend: true },
      { day: 2, date: "2026-03-02", weekday: "Seg", status: "PRESENT", is_weekend: false },
      { day: 11, date: "2026-03-11", weekday: "Qua", status: "JUSTIFIED_ABSENCE", is_weekend: false },
    ],
    justifications: [
      { date: "2026-03-11", reason: "Atestado médico odontológico", status: "APROVADA" },
    ],
  };
  vi.spyOn(tracesApi, "getAttendanceCalendar").mockImplementation(async (_id: number, subject: string, month: number, year: number) =>
    month === 3 && year === 2026
      ? (marco2026 as any)
      : ({
          ...marco2026,
          month,
          year,
          subject,
          summary: { total_classes: 0, presences: 0, absences: 0, justified_absences: 0, attendance_rate: 0, minimum_rate: 75 },
          calendar: [],
          justifications: [],
        } as any)
  );
  vi.spyOn(tracesApi, "getAnnouncements").mockResolvedValue([
    {
      id: 10,
      title: "Reunião de Pais",
      content: "Texto curto de comunicado.",
      category: "URGENT",
      sender: "Coordenação Pedagógica",
      date_published: "2026-06-20",
      is_read: false,
    },
    {
      id: 11,
      title: "Campanha de Vacinação",
      content: "Comunicado informativo sobre campanha anual de vacinação escolar.",
      category: "EVENT",
      sender: "Secretaria",
      date_published: "2026-06-15",
      is_read: true,
    },
  ]);
});

afterEach(() => {
  window.sessionStorage.clear();
  cleanup();
  vi.restoreAllMocks();
});

describe("Etapa 6 — Portal Pais / Estudantes (Dados Reais, Calendário e pt-BR)", () => {
  it("formatters.ts formata notas, datas, turnos e tipos de avaliação em pt-BR (FE-14)", () => {
    expect(formatGradePtBr(8.5)).toBe("8,5");
    expect(formatGradePtBr(null)).toBe("—");
    expect(formatDatePtBr("2026-03-11")).toBe("11/03/2026");
    expect(formatShiftPtBr("TARDE")).toBe("Tarde");
    expect(formatAssessmentTypePtBr("PROVA")).toBe("Prova");
  });

  it("Dashboard exibe alertas 100% dinâmicos em pt-BR e sem dados hardcoded (FE-10 / FE-14)", async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/Ana Silva Oliveira: Frequência em 70%/i)).toBeTruthy();
      expect(screen.getByText(/Ana Silva Oliveira: Média geral em 5,2/i)).toBeTruthy();
    });
    expect(screen.getByText("8,4")).toBeTruthy();
    expect(screen.getByText(/6º Ano B \(Tarde\)/i)).toBeTruthy();
  });

  it("FrequenciaScreen alinha calendário a partir de Domingo, inclui Janeiro e exibe justificativa real da API (FE-09 / FE-11)", async () => {
    // Hoje = 14/12/2026: dezembro não tem aula, a tela volta até março (último mês com registro — FE-10)
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 11, 14, 10, 0, 0));
    window.location.hash = "#/pais/frequencia";
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/Atestado médico odontológico/i)).toBeTruthy();
      expect(screen.getByText("11/03/2026")).toBeTruthy();
    });

    // Março/2026 começa no Domingo (0 células vazias de offset antes do dia 1)
    expect(screen.queryAllByTestId("calendar-leading-empty")).toHaveLength(0);

    // Mês Janeiro existe no seletor (FE-11)
    const monthSelect = screen.getByLabelText(/^Mês$/i) as HTMLSelectElement;
    expect(Array.from(monthSelect.options).map((o) => o.text)).toContain("Janeiro");

    // Abril/2026 começa na Quarta-feira (3 células vazias de offset: Dom, Seg, Ter)
    fireEvent.change(monthSelect, { target: { value: "4" } });
    await waitFor(() => {
      expect(screen.getAllByTestId("calendar-leading-empty")).toHaveLength(3);
    });
    vi.useRealTimers();
  });

  it("AvisosScreen filtra por categoria/busca, não duplica GET ao trocar aluno e omite 'Ler Completo' em texto curto (FE-13 / FE-15)", async () => {
    window.location.hash = "#/pais/avisos";
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("Reunião de Pais")).toBeTruthy();
      expect(screen.getByText(/20\/06\/2026/)).toBeTruthy();
    });

    // Texto curto não exibe botão "Ler Completo"
    expect(screen.queryByRole("button", { name: /Ler Completo/i })).toBeNull();

    // Sem duplicação "✓ Lido"
    expect(screen.queryByText(/✓ Lido/)).toBeNull();

    // Filtro por categoria Evento
    fireEvent.change(screen.getByLabelText(/Categoria/i), { target: { value: "EVENT" } });
    expect(screen.queryByText("Reunião de Pais")).toBeNull();
    expect(screen.getByText("Campanha de Vacinação")).toBeTruthy();

    // Trocar estudante dispara EXATAMENTE 1 única requisição de avisos (zero duplicação — FE-13)
    const callsBefore = (tracesApi.getAnnouncements as any).mock.calls.length;
    fireEvent.change(screen.getByLabelText(/Estudante:/i), { target: { value: "2" } });
    await waitFor(() => {
      expect((tracesApi.getAnnouncements as any).mock.calls.length).toBe(callsBefore + 1);
    });
  });

  it("ActionBar usa botão unificado Imprimir/PDF e feedback role='status' sem window.alert (FE-12)", async () => {
    window.location.hash = "#/pais/boletim";
    const alertSpy = vi.spyOn(window, "alert").mockImplementation(() => {});
    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Imprimir \/ Salvar em PDF/i })).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /Copiar Resumo/i }));
    expect(alertSpy).not.toHaveBeenCalled();
    expect(screen.getByText(/Resumo copiado para a área de transferência/i)).toBeTruthy();
  });
});
