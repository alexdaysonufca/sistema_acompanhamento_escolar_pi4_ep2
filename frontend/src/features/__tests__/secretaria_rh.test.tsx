import React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { formatCepMask, formatCpfMask } from "../shared/formatLabels";
import { formatPhoneBrMask, isValidCpfDigits } from "../shared/formatters";
import { MedicalReportManagerBlock } from "../shared/InstitutionalFormBlocks";
import { SecretariaScreen } from "../secretaria/SecretariaScreen";
import { RecursosHumanosScreen } from "../rh/RecursosHumanosScreen";
import { tracesApi } from "../../services/api";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("Utilitários de máscara visual e validação (CPF/CEP/Telefone)", () => {
  it("formata CPF, CEP e Telefone BR e valida dígitos verificadores de CPF", () => {
    expect(formatCpfMask("52998224725")).toBe("529.982.247-25");
    expect(formatCepMask("63010010")).toBe("63010-010");
    expect(formatPhoneBrMask("88999112233")).toBe("(88) 99911-2233");
    expect(isValidCpfDigits("529.982.247-25")).toBe(true);
    expect(isValidCpfDigits("111.111.111-11")).toBe(false);
    expect(isValidCpfDigits("529.982.247-00")).toBe(false);
  });
});

describe("MedicalReportManagerBlock — ConfirmDialog acessível, erro na exclusão e download", () => {
  it("abre ConfirmDialog acessível e exibe erro visual caso a exclusão de laudo falhe (FE-25)", async () => {
    const onDelete = vi.fn().mockRejectedValue(new Error("Falha de rede ao remover laudo"));

    render(
      <MedicalReportManagerBlock
        idPrefix="test"
        ownerKind="secretaria/students"
        ownerId={10}
        existingReports={[
          {
            id: 99,
            report_id: 99,
            owner_kind: "ALUNO",
            owner_id: 10,
            file_name: "laudo_teste.pdf",
            mime_type: "application/pdf",
            file_size: 2048,
            sha256: "abc123",
            uploaded_at: "2026-12-22T00:00:00",
          },
        ]}
        pendingUpload={null}
        highContrast={false}
        onSelectPendingUpload={vi.fn()}
        onDeleteExisting={onDelete}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /^Excluir$/i }));
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog.textContent).toContain("laudo_teste.pdf");

    fireEvent.click(screen.getByRole("button", { name: /Excluir laudo/i }));
    await waitFor(() => {
      expect(onDelete).toHaveBeenCalledWith(99);
    });

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Falha de rede ao remover laudo");
  });

  it("aciona download via tracesApi com fallback fora do proxy Vite", async () => {
    const dlSpy = vi.spyOn(tracesApi, "downloadMedicalReport").mockResolvedValue(undefined);

    render(
      <MedicalReportManagerBlock
        idPrefix="test-dl"
        ownerKind="rh/employees"
        ownerId={5}
        existingReports={[
          {
            id: 77,
            report_id: 77,
            owner_kind: "FUNCIONARIO",
            owner_id: 5,
            file_name: "atestado.png",
            mime_type: "image/png",
            file_size: 1024,
            sha256: "def456",
            uploaded_at: "2026-12-22T00:00:00",
          },
        ]}
        pendingUpload={null}
        highContrast={false}
        onSelectPendingUpload={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Baixar/i }));
    await waitFor(() => {
      expect(dlSpy).toHaveBeenCalledWith("rh/employees", 5, 77, "atestado.png");
    });
  });
});

describe("SecretariaScreen — Contatos obrigatórios, Emergência, Stepper, Enturmação e WCAG", () => {
  let catalogSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    catalogSpy = vi.spyOn(tracesApi, "getSecretariaCatalog").mockResolvedValue({
      blood_types: ["O+"],
      disability_categories: [{ code: "TEA", requires_details: false }],
      visual_suboptions: [],
      hearing_suboptions: [],
      mobility_aids: [],
      accessibility_resources: [],
      learning_needs: ["DISLEXIA"],
      guardian_roles: ["MAE", "PAI", "RESPONSAVEL_LEGAL", "RESPONSAVEL_FINANCEIRO"],
      emergency_contact_relationships: [
        "PAI",
        "MAE",
        "AVO",
        "IRMAO_IRMA",
        "TIO_TIA",
        "RESPONSAVEL_LEGAL",
        "OUTRO",
      ],
      states: ["CE"],
      classrooms: [
        {
          id: 1,
          classroom_id: 1,
          name: "9º Ano A - MANHA",
          year: "9º Ano",
          identifier: "A",
          shift: "MANHA",
          education_level: "FUNDAMENTAL_II",
        },
        {
          id: 2,
          classroom_id: 2,
          name: "8º Ano B - TARDE",
          year: "8º Ano",
          identifier: "B",
          shift: "TARDE",
          education_level: "FUNDAMENTAL_II",
        },
      ],
    });

    vi.spyOn(tracesApi, "listSecretariaStudents").mockResolvedValue([
      {
        id: 1,
        student_id: 1,
        name: "João Silva (Legado)",
        social_name: null,
        cpf: "52998224725",
        registration: "ALU-2026-000001",
        email: "joao@escola.edu.br",
        phone: "(88) 99911-2233",
        emergency_contact: {
          name: "Maria Silva",
          phone: "(88) 98800-1122",
          relationship: "MAE",
        },
        active: true,
        birth_date: null,
        nationality: null,
        birthplace: null,
        blood_type: "O+",
        has_food_allergy: false,
        food_allergy_details: null,
        has_learning_need: false,
        learning_needs: [],
        learning_need_other: null,
        address: null,
        disabilities: [],
        mobility_aids: [],
        accessibility_resources: [],
        guardians: [],
        current_enrollment: {
          classroom_id: 1,
          academic_year: 2026,
          status: "ACTIVE",
          year: "9º Ano",
          identifier: "A",
          shift: "MANHA",
          education_level: "FUNDAMENTAL_II",
          label: "9º Ano A - MANHA",
        },
        medical_reports: [],
      },
    ]);
  });

  it("exibe telefone, e-mail, contato de emergência e CPF mascarado nos cards e carrega /catalog apenas 1 vez (FE-23 / FE-26 / FE-27)", async () => {
    render(<SecretariaScreen highContrast={false} />);

    expect(await screen.findByText("João Silva (Legado)")).toBeTruthy();
    expect(screen.getByText(/529\.982\.247-25/)).toBeTruthy();
    expect(screen.getByText(/\(88\) 99911-2233/)).toBeTruthy();
    expect(screen.getByText(/joao@escola\.edu\.br/)).toBeTruthy();
    expect(screen.getByText(/Maria Silva/)).toBeTruthy();
    expect(screen.getAllByText(/9º Ano A — Manhã · Fundamental II/).length).toBeGreaterThanOrEqual(
      1
    );
    expect(screen.getByText(/Exibindo 1 estudante/)).toBeTruthy();

    // Alterar filtro dispara listSecretariaStudents mas NÃO refaz getSecretariaCatalog
    fireEvent.change(screen.getByLabelText(/Deficiência/i), { target: { value: "TEA" } });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Limpar filtros/i })).toBeTruthy();
    });
    expect(catalogSpy).toHaveBeenCalledTimes(1);
  });

  it("permite enturmação rápida com aria-expanded e botão Cancelar (FE-25 / A11Y-08)", async () => {
    const enrollSpy = vi.spyOn(tracesApi, "enrollSecretariaStudent").mockResolvedValue({
      id: 1,
      student_id: 1,
      name: "João Silva (Legado)",
      social_name: null,
      cpf: "52998224725",
      registration: "ALU-2026-000001",
      email: "joao@escola.edu.br",
      phone: "(88) 99911-2233",
      active: true,
      birth_date: null,
      nationality: null,
      birthplace: null,
      blood_type: null,
      has_food_allergy: false,
      food_allergy_details: null,
      has_learning_need: false,
      learning_needs: [],
      learning_need_other: null,
      address: null,
      disabilities: [],
      mobility_aids: [],
      accessibility_resources: [],
      guardians: [],
      current_enrollment: {
        classroom_id: 2,
        academic_year: 2026,
        status: "ACTIVE",
        year: "8º Ano",
        identifier: "B",
        shift: "TARDE",
        education_level: "FUNDAMENTAL_II",
        label: "8º Ano B - TARDE",
      },
      medical_reports: [],
    });

    render(<SecretariaScreen highContrast={false} />);

    const btnEnroll = await screen.findByRole("button", { name: /Enturmação Rápida/i });
    expect(btnEnroll.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(btnEnroll);
    expect(btnEnroll.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByRole("button", { name: /Cancelar/i })).toBeTruthy();

    const select = screen.getByLabelText(/Selecionar nova série\/turma\/turno/i) as HTMLSelectElement;
    fireEvent.change(select, { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: /Confirmar Turma/i }));

    await waitFor(() => {
      expect(enrollSpy).toHaveBeenCalledWith(1, 2, 2026);
    });
  });

  it("exige Telefone *, E-mail * (sem 'Escolar') e Contato de Emergência, valida inline e mantém Financeiro opcional (FE-23 / FE-24 / A11Y-08)", async () => {
    render(<SecretariaScreen highContrast={false} />);
    await screen.findByText("João Silva (Legado)");

    fireEvent.click(screen.getByRole("button", { name: /Novo Cadastro de Aluno/i }));

    const phoneInput = document.getElementById("st-phone") as HTMLInputElement;
    const emailInput = document.getElementById("st-email") as HTMLInputElement;
    const emgName = document.getElementById("st-emg-name") as HTMLInputElement;
    const emgPhone = document.getElementById("st-emg-phone") as HTMLInputElement;
    const emgRel = document.getElementById("st-emg-rel") as HTMLSelectElement;
    const legalName = document.getElementById("g-name-RESPONSAVEL_LEGAL") as HTMLInputElement;
    const finName = document.getElementById("g-name-RESPONSAVEL_FINANCEIRO") as HTMLInputElement;

    expect(phoneInput.required).toBe(true);
    expect(emailInput.required).toBe(true);
    expect(emgName.required).toBe(true);
    expect(emgPhone.required).toBe(true);
    expect(legalName.required).toBe(true);
    expect(finName.required).toBe(false);
    expect(screen.queryByText(/E-mail Escolar/i)).toBeNull();

    // Seleciona parentesco OUTRO -> abre campo de especificação
    fireEvent.change(emgRel, { target: { value: "OUTRO" } });
    expect(document.getElementById("st-emg-rel-other")).toBeTruthy();

    // Submete vazio -> valida inline com aria-invalid e aria-describedby
    fireEvent.click(screen.getByRole("button", { name: /Cadastrar Aluno e Gerar Matrícula/i }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("campo(s) pendente(s)");
    expect(phoneInput.getAttribute("aria-invalid")).toBe("true");
    expect(phoneInput.getAttribute("aria-describedby")).toBe("sec-err-phone");
  });
});

describe("RecursosHumanosScreen — Contatos obrigatórios, badges AEE/SRM e catálogo único", () => {
  it("renderiza título padronizado, badges AEE/SRM, telefone/e-mail e exige Telefone * e E-mail * sem 'Institucional' (FE-23 / FE-25 / FE-28)", async () => {
    const rhCatalogSpy = vi.spyOn(tracesApi, "getRHCatalog").mockResolvedValue({
      blood_types: ["O+"],
      disability_categories: [],
      visual_suboptions: [],
      hearing_suboptions: [],
      mobility_aids: [],
      accessibility_resources: [],
      roles: [{ code: "PROFESSOR", requires_sector: false, requires_details: false, supports_teaching_options: true }],
      sectors: ["EDUCACAO_ESPECIAL"],
      employment_links: ["EFETIVO"],
      contract_types: [{ code: "CLT", requires_company: false }],
      states: ["CE"],
    });
    vi.spyOn(tracesApi, "listRHEmployees").mockResolvedValue([
      {
        id: 1,
        employee_id: 1,
        teacher_id: 3,
        name: "Profa. Beatriz Albuquerque",
        social_name: null,
        cpf: "52998224725",
        registration: "FUN-2026-000001",
        email: "beatriz@escola.edu.br",
        phone: "(88) 99988-7766",
        role: "PROFESSOR",
        role_other: null,
        sector: null,
        employment_link: "EFETIVO",
        contract_type: "CLT",
        contract_company: null,
        birth_date: "1987-03-22",
        nationality: "Brasileira",
        birthplace: "Crato - CE",
        blood_type: "O+",
        has_food_allergy: false,
        food_allergy_details: null,
        address: {
          street: "Rua A",
          number: "10",
          neighborhood: "Centro",
          cep: "63100000",
          city: "Crato",
          state: "CE",
          complement: null,
        },
        mother_name: "Maria das Dores",
        subjects: ["Libras"],
        is_multifunctional_room_teacher: true,
        is_aee_teacher: true,
        disabilities: [],
        mobility_aids: [],
        accessibility_resources: [],
        medical_reports: [],
        active: true,
      },
    ]);

    render(<RecursosHumanosScreen highContrast={false} />);

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: /Recursos Humanos — Professores e Funcionários/i,
      })
    ).toBeTruthy();
    expect(screen.getByText(/FUN-2026-000001/)).toBeTruthy();
    expect(screen.getByText("AEE")).toBeTruthy();
    expect(screen.getByText("SRM")).toBeTruthy();
    expect(screen.getByText(/\(88\) 99988-7766/)).toBeTruthy();
    expect(screen.getByText(/beatriz@escola\.edu\.br/)).toBeTruthy();

    fireEvent.click(screen.getByLabelText(/Filtrar apenas docentes de Atendimento Educacional/i));
    await waitFor(() => {
      expect(rhCatalogSpy).toHaveBeenCalledTimes(1);
    });

    fireEvent.click(screen.getByRole("button", { name: /Novo Cadastro de Funcionário/i }));

    expect(screen.getByLabelText(/Sala de Recursos Multifuncionais/i)).toBeTruthy();
    expect(screen.getByLabelText(/Atendimento Educacional Especializado/i)).toBeTruthy();
    expect(screen.queryByText(/E-mail Institucional/i)).toBeNull();

    const rhPhone = document.getElementById("rh-phone") as HTMLInputElement;
    const rhEmail = document.getElementById("rh-email") as HTMLInputElement;
    expect(rhPhone.required).toBe(true);
    expect(rhEmail.required).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: /Cadastrar Funcionário e Gerar Matrícula/i }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("campo(s) pendente(s)");
    expect(rhPhone.getAttribute("aria-invalid")).toBe("true");
    expect(rhEmail.getAttribute("aria-invalid")).toBe("true");
  });
});
