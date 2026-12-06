import React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DisabilityPictograms } from "../shared/DisabilityPictograms";
import { ParentAEEPortal } from "../aee/ParentAEEPortal";
import { RegenteAEEPortal } from "../aee/RegenteAEEPortal";
import { AEEScreen } from "../aee/AEEScreen";
import { tracesApi } from "../../services/api";
import { AEECatalog, DisabilityEntry } from "../../types/api";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const MOCK_CATALOG: AEECatalog = {
  disability_categories: [
    { code: "FISICA", requires_details: true },
    { code: "VISUAL", requires_details: false },
    { code: "SURDEZ", requires_details: false },
    { code: "INTELECTUAL", requires_details: false },
    { code: "TEA", requires_details: false },
    { code: "SUPERDOTACAO", requires_details: false },
    { code: "OUTRAS", requires_details: true },
  ],
  visual_suboptions: ["CEGUEIRA", "BAIXA_VISAO", "VISAO_MONOCULAR"],
  hearing_suboptions: ["BILATERAL", "UNILATERAL"],
  mobility_aids: [{ code: "CADEIRA_RODAS", requires_limb: false }],
  accessibility_resources: [{ code: "INTERPRETE_LIBRAS", requires_details: false }],
  learning_needs: ["TDAH", "DISLEXIA"],
  support_categories: ["SALA_RECURSOS", "INTERPRETE_LIBRAS"],
  weekdays: ["SEGUNDA", "QUARTA"],
  shifts: ["MANHA", "TARDE"],
  service_request_types: ["REUNIAO", "INTERPRETE_LIBRAS"],
  appointment_statuses: ["PENDENTE", "CONFIRMADO", "CONCLUIDO", "CANCELADO"],
  aee_statuses: ["ATIVO", "CONCLUIDO", "SUSPENSO"],
  requester_roles: ["AEE_TEACHER", "TEACHER", "PARENT", "STUDENT"],
  pei_statuses: ["RASCUNHO", "PUBLICADO", "FINALIZADO"],
  pei_opinions: ["PERMANENCIA_AEE"],
  professionals: [
    {
      id: 3,
      employee_id: 3,
      name: "Profa. Aline AEE",
      registration: "FUN-2026-000003",
      email: "aline@escola.edu.br",
      role: "PROFESSOR",
      is_aee_teacher: true,
      is_multifunctional_room_teacher: true,
      active: true,
    },
  ],
  support_types: [
    {
      id: 1,
      support_type_id: 1,
      name: "Atendimento SRM",
      category: "SALA_RECURSOS",
      active: true,
    },
  ],
  students: [
    {
      student_id: 1,
      name: "João Silva Oliveira",
      registration: "2024001",
      disabilities: [
        { category: "TEA" },
        { category: "VISUAL", suboption: "BAIXA_VISAO" },
      ],
      classroom: "9º Ano A - Manhã",
    },
  ],
  classrooms: [
    { classroom_id: 1, name: "9º Ano A - Manhã", year: "9º Ano", identifier: "A", shift: "MANHA" },
  ],
};

describe("DisabilityPictograms — Pictogramas Oficiais PCD e WCAG", () => {
  it("renderiza os 10 pictogramas oficiais (incluindo subopções VISUAL, SURDOCEGUEIRA e DEFICIENCIA_MULTIPLA) com placa contrastada e sem duplicação na árvore acessível", () => {
    const entries: DisabilityEntry[] = [
      { category: "FISICA", details: "Paraparesia" },
      { category: "VISUAL", suboption: "CEGUEIRA" },
      { category: "VISUAL", suboption: "BAIXA_VISAO" },
      { category: "VISUAL", suboption: "VISAO_MONOCULAR" },
      { category: "SURDEZ", suboption: "BILATERAL" },
      { category: "INTELECTUAL" },
      { category: "TEA" },
      { category: "SUPERDOTACAO" },
      { category: "SURDOCEGUEIRA" },
      { category: "DEFICIENCIA_MULTIPLA" },
      { category: "OUTRAS", details: "Condição rara" },
    ];

    render(<DisabilityPictograms disabilities={entries} studentName="João Silva" highContrast />);

    const fisicaBadge = screen.getByTestId("disability-pictogram-FISICA");
    expect(fisicaBadge.className).toContain("bg-black");
    expect(fisicaBadge.getAttribute("data-pictogram-asset")).toBe("deficiencia-fisica");

    // Cada condição aparece exatamente 1 vez como role='img' com o rótulo completo (sem triplicação)
    const expectedLabels = [
      "Física (Paraparesia)",
      "Visual: Cegueira",
      "Visual: Baixa visão",
      "Visual: Visão Monocular",
      "Surdez / Perda Auditiva: Perda auditiva bilateral",
      "Intelectual",
      "Transtorno do Espectro Autista (TEA)",
      "Superdotação / Altas Habilidades",
      "Surdocegueira",
      "Deficiência Múltipla",
      "Outras (Condição rara)",
    ];
    for (const label of expectedLabels) {
      const matches = screen.getAllByRole("img", { name: label });
      expect(matches).toHaveLength(1);
    }

    // Subopções de VISUAL resolvem cada uma para seu asset oficial distinto
    const visualBadges = screen.getAllByTestId("disability-pictogram-VISUAL");
    expect(visualBadges.map((el) => el.getAttribute("data-pictogram-asset"))).toEqual([
      "deficiencia-visual-cegueira",
      "deficiencia-visual-baixa-visao",
      "deficiencia-visual-monocular",
    ]);

    // Imagem interna é decorativa (alt="" e aria-hidden="true") dentro de placa branca contrastada
    const innerImg = fisicaBadge.querySelector("img");
    expect(innerImg).toBeTruthy();
    expect(innerImg?.getAttribute("alt")).toBe("");
    expect(innerImg?.getAttribute("aria-hidden")).toBe("true");
    expect(innerImg?.parentElement?.className).toContain("bg-white");
  });

  it("exibe tooltip ao focar via teclado e fecha ao pressionar Escape (A11Y-06)", () => {
    render(<DisabilityPictograms disabilities={[{ category: "TEA" }]} studentName="João Silva" />);

    const badge = screen.getByTestId("disability-pictogram-TEA");
    expect(badge.getAttribute("tabindex")).toBe("0");
    expect(badge.getAttribute("data-tooltip-open")).toBe("false");

    fireEvent.focus(badge);
    expect(badge.getAttribute("data-tooltip-open")).toBe("true");
    expect(badge.getAttribute("aria-describedby")).toBeTruthy();

    fireEvent.keyDown(badge, { key: "Escape" });
    expect(badge.getAttribute("data-tooltip-open")).toBe("false");
    expect(badge.getAttribute("aria-describedby")).toBeNull();
  });

  it("adiciona indicador oficial de Surdocegueira para combinação VISUAL + SURDEZ", () => {
    render(
      <DisabilityPictograms
        disabilities={[
          { category: "VISUAL", suboption: "CEGUEIRA" },
          { category: "SURDEZ", suboption: "BILATERAL" },
        ]}
      />
    );
    const scBadge = screen.getByTestId("disability-pictogram-SURDOCEGUEIRA");
    expect(scBadge.getAttribute("data-pictogram-asset")).toBe("surdocegueira");
  });

  it("não renderiza nada quando estudante não possui condições de deficiência", () => {
    const { container } = render(<DisabilityPictograms disabilities={[]} />);
    expect(container.firstChild).toBeNull();
  });
});

describe("Portais do Módulo AEE (Docente AEE, Professor Regente e Pais/Estudantes)", () => {
  it("AEEScreen exibe alunos com pictogramas e botão de sincronia com a Secretaria", async () => {
    vi.spyOn(tracesApi, "getAEECatalog").mockResolvedValue(MOCK_CATALOG);
    vi.spyOn(tracesApi, "listAEEStudents").mockResolvedValue([
      {
        id: 1,
        student_id: 1,
        name: "João Silva Oliveira",
        cpf: "111.111.111-11",
        registration: "2024001",
        email: "joao@escola.edu.br",
        birth_date: "2011-03-10",
        nationality: "Brasileira",
        birthplace: "Juazeiro do Norte - CE",
        blood_type: "O+",
        has_food_allergy: false,
        address: { street: "Rua A", number: "10", neighborhood: "Centro", cep: "63010-000", city: "Juazeiro do Norte", state: "CE" },
        guardians: [],
        disabilities: [{ category: "TEA" }],
        mobility_aids: [],
        has_learning_need: true,
        learning_needs: ["TDAH"],
        accessibility_resources: [{ resource_type: "TEXTO_AMPLIADO" }],
        medical_reports: [],
        active: true,
        aee_enrollment: {
          aee_enrollment_id: 10,
          student_id: 1,
          responsible_employee_id: 3,
          responsible_aee_name: "Profa. Aline AEE",
          start_date: "2026-03-01",
          weekly_frequency: 2,
          status: "ATIVO",
        },
      },
    ]);
    vi.spyOn(tracesApi, "listAEEProfessionalSchedules").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listAEEStudentSchedules").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listAEESupportTypes").mockResolvedValue(MOCK_CATALOG.support_types);
    vi.spyOn(tracesApi, "listAEESlots").mockResolvedValue([]);

    render(<AEEScreen highContrast={false} />);

    await waitFor(() => {
      expect(screen.getByText("João Silva Oliveira")).toBeTruthy();
    });
    expect(screen.getByTestId("disability-pictogram-TEA")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Editar Deficiência & Laudos/i })).toBeTruthy();
  });

  it("AEEScreen exige consulta por nome ou matrícula antes de cadastrar estudante no AEE", async () => {
    vi.spyOn(tracesApi, "getAEECatalog").mockResolvedValue(MOCK_CATALOG);
    vi.spyOn(tracesApi, "listAEEStudents").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listAEEProfessionalSchedules").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listAEEStudentSchedules").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listAEESupportTypes").mockResolvedValue(MOCK_CATALOG.support_types);
    vi.spyOn(tracesApi, "listAEESlots").mockResolvedValue([]);
    const secLookupSpy = vi.spyOn(tracesApi, "listSecretariaStudents").mockResolvedValue([
      {
        id: 2,
        student_id: 2,
        name: "Ana Silva Oliveira",
        cpf: "222.222.222-22",
        registration: "2024002",
        email: "ana@escola.edu.br",
        birth_date: "2013-07-14",
        nationality: "Brasileira",
        birthplace: "Juazeiro do Norte - CE",
        blood_type: "A+",
        has_food_allergy: false,
        address: { street: "Rua B", number: "20", neighborhood: "Centro", cep: "63010-000", city: "Juazeiro do Norte", state: "CE" },
        guardians: [],
        disabilities: [{ category: "SURDEZ", suboption: "BILATERAL" }],
        mobility_aids: [],
        has_learning_need: false,
        learning_needs: [],
        accessibility_resources: [],
        medical_reports: [],
        active: true,
        current_enrollment: {
          classroom_id: 2,
          academic_year: 2026,
          status: "ACTIVE",
          year: "6º Ano",
          identifier: "B",
          shift: "MANHA",
          education_level: "FUNDAMENTAL_II",
          label: "6º Ano B - Manhã",
        },
      },
    ]);
    const enrollSpy = vi.spyOn(tracesApi, "enrollAEEStudent").mockResolvedValue({} as any);

    render(<AEEScreen highContrast={false} />);

    const submitBtn = await screen.findByRole("button", { name: /^Cadastrar no AEE$/i });
    expect((submitBtn as HTMLButtonElement).disabled).toBe(true);

    const searchInput = screen.getByLabelText(/Consultar Estudante na Secretaria por Nome ou Matrícula/i);
    fireEvent.change(searchInput, { target: { value: "2024002" } });
    fireEvent.click(screen.getByRole("button", { name: /Buscar Aluno/i }));

    await waitFor(() => {
      expect(secLookupSpy).toHaveBeenCalledWith({ q: "2024002", active: true });
      expect(screen.getByText("Ana Silva Oliveira")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /Selecionar/i }));
    expect((submitBtn as HTMLButtonElement).disabled).toBe(false);

    fireEvent.click(submitBtn);
    await waitFor(() => {
      expect(enrollSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          student_id: 2,
        })
      );
    });
  });

  it("RegenteAEEPortal exibe aluno com pictograma, PEI e aba de práticas/estratégias", async () => {
    vi.spyOn(tracesApi, "getAEECatalog").mockResolvedValue(MOCK_CATALOG);
    vi.spyOn(tracesApi, "listTeacherStudentsWithDisabilities").mockResolvedValue([
      {
        id: 1,
        student_id: 1,
        name: "João Silva Oliveira",
        cpf: "111.111.111-11",
        registration: "2024001",
        email: "joao@escola.edu.br",
        birth_date: "2011-03-10",
        nationality: "Brasileira",
        birthplace: "Juazeiro do Norte - CE",
        blood_type: "O+",
        has_food_allergy: false,
        address: { street: "Rua A", number: "10", neighborhood: "Centro", cep: "63010-000", city: "Juazeiro do Norte", state: "CE" },
        guardians: [],
        disabilities: [{ category: "VISUAL", suboption: "BAIXA_VISAO" }],
        mobility_aids: [],
        has_learning_need: false,
        learning_needs: [],
        accessibility_resources: [{ resource_type: "TEXTO_AMPLIADO" }],
        medical_reports: [],
        active: true,
      },
    ]);
    vi.spyOn(tracesApi, "listPEIPlans").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listInclusivePractices").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listFinalStrategyReports").mockResolvedValue([]);

    render(<RegenteAEEPortal highContrast={false} onBack={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText("João Silva Oliveira")).toBeTruthy();
    });
    expect(screen.getByTestId("disability-pictogram-VISUAL")).toBeTruthy();

    fireEvent.click(screen.getByRole("tab", { name: /Práticas Acessíveis/i }));
    expect(screen.getByRole("button", { name: /Registrar Prática Acessível/i })).toBeTruthy();
  });

  it("ParentAEEPortal isola chamadas por student_id (LGPD — FE-29), exibe profissional/contatos/laudos (FE-32) e remove seletor duplicado", async () => {
    vi.spyOn(tracesApi, "getAEECatalog").mockResolvedValue(MOCK_CATALOG);
    vi.spyOn(tracesApi, "getAEEStudent").mockResolvedValue({
      id: 1,
      student_id: 1,
      name: "João Silva Oliveira",
      cpf: "111.111.111-11",
      registration: "2024001",
      email: "joao@escola.edu.br",
      phone: "(88) 99911-2233",
      emergency_contact: {
        name: "Maria Silva",
        phone: "(88) 98800-1122",
        relationship: "MAE",
      },
      birth_date: "2011-03-10",
      nationality: "Brasileira",
      birthplace: "Juazeiro do Norte - CE",
      blood_type: "O+",
      has_food_allergy: false,
      address: { street: "Rua A", number: "10", neighborhood: "Centro", cep: "63010-000", city: "Juazeiro do Norte", state: "CE" },
      guardians: [],
      disabilities: [{ category: "TEA" }],
      mobility_aids: [],
      has_learning_need: false,
      learning_needs: [],
      accessibility_resources: [],
      medical_reports: [
        {
          id: 55,
          report_id: 55,
          owner_kind: "ALUNO",
          owner_id: 1,
          file_name: "laudo_tea_joao.pdf",
          mime_type: "application/pdf",
          file_size: 4096,
          sha256: "abc",
        },
      ],
      active: true,
      aee_enrollment: {
        aee_enrollment_id: 10,
        student_id: 1,
        responsible_employee_id: 3,
        responsible_aee_name: "Profa. Aline AEE",
        start_date: "2026-03-01",
        weekly_frequency: 2,
        status: "ATIVO",
      },
    });
    vi.spyOn(tracesApi, "listAEEStudentSchedules").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listPEIPlans").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listAEESlots").mockResolvedValue([]);
    const apptSpy = vi.spyOn(tracesApi, "listAEEAppointments").mockResolvedValue([]);
    const msgSpy = vi.spyOn(tracesApi, "listAEEMessages").mockResolvedValue([]);
    const docSpy = vi.spyOn(tracesApi, "listAEEDocuments").mockResolvedValue([]);

    render(
      <ParentAEEPortal
        studentId={1}
        dependents={[]}
        highContrast={false}
        onBack={vi.fn()}
      />
    );

    await waitFor(() => {
      expect(screen.getByRole("tab", { name: /Agendamentos & Chamados/i })).toBeTruthy();
    });
    expect(screen.getByRole("tab", { name: /Mensagens AEE/i })).toBeTruthy();
    expect(screen.getByRole("tab", { name: /Enviar Documentos \/ Materiais/i })).toBeTruthy();

    // LGPD: todas as 3 consultas são obrigatoriamente filtradas por student_id=1
    expect(apptSpy).toHaveBeenCalledWith({ student_id: 1 });
    expect(msgSpy).toHaveBeenCalledWith(1);
    expect(docSpy).toHaveBeenCalledWith(1);

    // FE-32: exibe profissional responsável, contatos, emergência e laudo anexado
    expect(screen.getAllByText(/Profa\. Aline AEE/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/\(88\) 99911-2233/)).toBeTruthy();
    expect(screen.getByText(/laudo_tea_joao\.pdf/)).toBeTruthy();
    // FE-31: sem seletor <select> redundante de estudante no painel inferior
    expect(document.querySelector("select#appt-student")).toBeNull();
  });

  it("AEEScreen Aba 2 renderiza listagens com edição/exclusão, traduz cargo e Aba 5 não duplica GET /slots (FE-30 / FE-31 / FE-34)", async () => {
    vi.spyOn(tracesApi, "getAEECatalog").mockResolvedValue(MOCK_CATALOG);
    vi.spyOn(tracesApi, "listAEEStudents").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listAEEProfessionalSchedules").mockResolvedValue([
      {
        id: 1,
        schedule_id: 1,
        employee_id: 3,
        employee_name: "Profa. Aline AEE",
        role_in_aee: "Atendimento SRM",
        weekday: "SEGUNDA",
        shift: "TARDE",
        start_time: "13:30",
        end_time: "17:30",
        active: true,
      },
    ]);
    vi.spyOn(tracesApi, "listAEEStudentSchedules").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listAEESupportTypes").mockResolvedValue(MOCK_CATALOG.support_types);
    const slotsSpy = vi.spyOn(tracesApi, "listAEESlots").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listAEEAppointments").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listAEEMessages").mockResolvedValue([]);
    vi.spyOn(tracesApi, "listAEEDocuments").mockResolvedValue([]);

    // IA-02: a seção vem do cabeçalho do App (um único nível de navegação, sem abas internas)
    const { rerender } = render(<AEEScreen highContrast={false} initialTab="EQUIPE_AGENDA" />);
    expect(await screen.findByRole("heading", { level: 1, name: "Equipe e Agenda" })).toBeTruthy();
    expect(screen.queryByRole("tablist", { name: /Seções do módulo AEE/i })).toBeNull();

    expect(screen.getByText(/Cargo:/i).parentElement?.textContent).toContain("Professor(a)");
    expect(screen.getByText(/Escalas Cadastradas \(1\)/i)).toBeTruthy();
    // IA-08: seções recolhíveis, uma aberta por vez
    expect(screen.queryByText(/Suportes Cadastrados \(1\)/i)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Tipos de apoio/i }));
    expect(screen.getByText(/Suportes Cadastrados \(1\)/i)).toBeTruthy();
    expect(screen.queryByText(/Escalas Cadastradas \(1\)/i)).toBeNull();

    // Chamados: pedidos recebidos primeiro e "publicar horário" na mesma tela (IA-07); reutiliza os slots (1 GET)
    rerender(<AEEScreen highContrast={false} initialTab="CHAMADOS" />);
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Pedidos recebidos \(0 pendentes\)/i })).toBeTruthy();
    });
    expect(screen.getByRole("heading", { name: /Publicar horário disponível/i })).toBeTruthy();
    expect(screen.getByRole("tab", { name: /Materiais e Documentos/i })).toBeTruthy();
    expect(slotsSpy).toHaveBeenCalledTimes(1);
  });
});
