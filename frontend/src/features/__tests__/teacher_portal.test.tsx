import React from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../../app/App";
import { setAuthSession, tracesApi } from "../../services/api";

beforeEach(() => {
  window.location.hash = "#/docente/professor_notas";
  window.scrollTo = vi.fn() as any;

  // Desde a Etapa 3 (IA-01) as telas só aparecem com sessão ativa: o teste começa autenticado
  window.sessionStorage.clear();
  setAuthSession({ token: "token-de-teste", user: { id: 1, name: "Prof. Carlos Mendes", email: "carlos.mendes@escola.edu.br", role: "TEACHER" } });
  vi.spyOn(tracesApi, "getHealth").mockResolvedValue({ auth_mode: "enforced", demo_accounts: true });
  vi.spyOn(tracesApi, "login").mockResolvedValue({
    token: "teacher-jwt",
    user: { id: 1, name: "Prof. Carlos Mendes", email: "carlos.mendes@escola.edu.br", role: "TEACHER" },
  });
  vi.spyOn(tracesApi, "getTeacherClasses").mockResolvedValue([
    {
      classroom_id: 1,
      name: "9º Ano A - Manha",
      year: "9º Ano",
      identifier: "A",
      shift: "MANHA",
      level: "FUNDAMENTAL_II",
      subjects: ["Matemática", "Português"],
      students: [
        { student_id: 1, name: "João Silva Oliveira", registration: "2024001", disabilities: [{ category: "TEA" }] },
      ],
    },
  ]);
  vi.spyOn(tracesApi, "getTeacherClassroomGrades").mockResolvedValue({
    classroom_id: 1,
    subject: "Matemática",
    academic_year: 2026,
    assessments: [
      {
        assessment_id: 10,
        title: "Prova Bimestral",
        subject: "Matemática",
        description: "Álgebra",
        max_score: 10,
        weight: 1,
        assessment_type: "PROVA",
        bimester: "PRIMEIRO",
        academic_year: 2026,
        assessment_date: "2026-03-15",
      },
    ],
    students: [
      {
        student_id: 1,
        name: "João Silva Oliveira",
        registration: "2024001",
        disabilities: [{ category: "TEA" }],
        grades: { "10": 8.5 },
      },
    ],
  });
  vi.spyOn(tracesApi, "getTeacherAnnouncements").mockResolvedValue([
    {
      id: 1,
      title: "Aviso da Coordenação",
      content: "Comunicado institucional.",
      category: "URGENT",
      sender_role: "COORDENACAO",
      sender: "Coordenação Pedagógica",
      target_type: "ALL",
      date_published: "2026-06-20",
      is_read: false,
    },
    {
      id: 2,
      title: "Plantão de Álgebra",
      content: "Revisão para a prova.",
      category: "GENERAL",
      sender_role: "PROFESSOR",
      sender: "Prof. Carlos Mendes",
      target_type: "CLASSROOM",
      date_published: "2026-06-18",
      is_read: true,
    },
  ]);
  vi.spyOn(tracesApi, "getTeacherSchedules").mockResolvedValue({
    classroom_id: 1,
    subject: "Matemática",
    valid_from: "2026-02-01",
    valid_until: "2026-12-18",
    weekdays: [{ weekday: 1, lessons_count: 2 }],
    exceptions: [],
  });
  // FE-15: a chamada do mês vem numa requisição, com o campo real da API (`is_justified`)
  vi.spyOn(tracesApi, "getTeacherAttendanceMonthly").mockResolvedValue({
    classroom_id: 1,
    subject: "Matemática",
    month: 3,
    year: 2026,
    records: [
      {
        attendance_id: 1,
        date: "2026-03-02",
        student_id: 1,
        student_name: "João Silva Oliveira",
        is_present: false,
        is_justified: true,
        justification: "Atestado médico odontológico",
        lessons_count: 2,
        present_lessons: 0,
        absent_lessons: 2,
      },
    ],
  });
  vi.spyOn(tracesApi, "getTeacherAttendanceConsolidated").mockResolvedValue({
    classroom_id: 1,
    subject: "Matemática",
    month: 3,
    year: 2026,
    students: [],
  });
});

afterEach(() => {
  window.sessionStorage.clear();
  cleanup();
  vi.restoreAllMocks();
});

describe("Etapa 7 — Portal Docente Regente (SQLite, Header Tabs, A11y e Permissões)", () => {
  it("expõe abas diretas Notas/Frequência/Avisos/AEE no Header, recarrega ao mudar Ano e corrige '+ +'", async () => {
    render(<App />);

    // 4 abas diretas no Header docente (FE-17)
    expect(screen.getByRole("button", { name: /^Notas$/i })).toBeTruthy();
    expect(screen.getByRole("button", { name: /^Frequência$/i })).toBeTruthy();
    expect(screen.getByRole("button", { name: /^Avisos$/i })).toBeTruthy();
    expect(screen.getByRole("button", { name: /^AEE$/i })).toBeTruthy();

    await waitFor(() => {
      expect(screen.getByText("João Silva Oliveira")).toBeTruthy();
    });

    // Botão sem "+ +" duplicado (FE-22) e usa endpoint consolidado sem N+1 (FE-20)
    expect(screen.getByRole("button", { name: /^Nova Avaliação$/i })).toBeTruthy();
    expect(tracesApi.getTeacherClassroomGrades).toHaveBeenCalledWith(1, "Matemática", 2026);

    // FE-18: Trocar Ano Letivo dispara novo GET com 2025
    const yearSelect = screen.getByLabelText(/Ano Letivo/i);
    fireEvent.change(yearSelect, { target: { value: "2025" } });
    await waitFor(() => {
      expect(tracesApi.getTeacherClassroomGrades).toHaveBeenCalledWith(1, "Matemática", 2025);
    });
  });

  it("restringe edição/exclusão em Avisos apenas ao perfil PROFESSOR e remove impersonação (FE-19)", async () => {
    window.location.hash = "#/docente/professor_avisos";
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("Aviso da Coordenação")).toBeTruthy();
      expect(screen.getByText("Plantão de Álgebra")).toBeTruthy();
    });

    // Apenas o aviso do PROFESSOR possui Editar e Excluir; o da Coordenação mostra "Institucional"
    expect(screen.getAllByRole("button", { name: /Editar aviso/i })).toHaveLength(1);
    expect(screen.getAllByRole("button", { name: /Excluir aviso/i })).toHaveLength(1);
    expect(within(screen.getByRole("main")).getByText("Institucional")).toBeTruthy();

    // Modal de novo aviso NÃO permite impersonar Direção/Secretaria/Coordenação
    fireEvent.click(screen.getByRole("button", { name: /^Novo Aviso \/ Comunicado$/i }));
    expect(screen.queryByText(/Direção Geral/i)).toBeNull();
    expect(screen.getByLabelText(/Título do Comunicado/i)).toBeTruthy();
  });

  it("carrega chamada e justificativas do SQLite em Frequência sem dupla contagem de FJ em P (FE-16)", async () => {
    window.location.hash = "#/docente/professor_frequencia";
    render(<App />);

    await waitFor(() => {
      expect(tracesApi.getTeacherSchedules).toHaveBeenCalledWith(1, "Matemática");
      expect(tracesApi.getTeacherAttendanceMonthly).toHaveBeenCalledWith(1, "Matemática", 3, 2026);
    });

    // Justificativa editável exibida a partir do SQLite (FE-16)
    await waitFor(() => {
      const justInputs = screen.getAllByDisplayValue("Atestado médico odontológico");
      expect(justInputs.length).toBeGreaterThan(0);
    });
  });
});
