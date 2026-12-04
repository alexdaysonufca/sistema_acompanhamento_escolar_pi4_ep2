import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Briefcase,
  CheckCircle,
  Edit,
  Mail,
  Phone,
  Plus,
  RotateCcw,
  Search,
  Trash2,
  UserPlus,
  X,
} from "lucide-react";
import { useLeaveGuard, useUnsavedChanges } from "../shared/UnsavedChanges";
import { scrollBelowStickyHeader } from "../shared/scrollBelowStickyHeader";
import { ApiRequestError, tracesApi } from "../../services/api";
import {
  BloodType,
  ContractType,
  EmployeeItem,
  EmployeePayload,
  EmployeeRoleCode,
  EmploymentLinkType,
  MedicalReportItem,
  MedicalReportUploadPayload,
  RHCatalog,
  SchoolSector,
} from "../../types/api";
import {
  ACCESSIBILITY_LABELS,
  BLOOD_TYPE_OPTIONS,
  CONTRACT_TYPE_LABELS,
  DISABILITY_LABELS,
  EMPLOYEE_ROLE_LABELS,
  LINK_TYPE_LABELS,
  SECTOR_LABELS,
  formatBloodTypePtBr,
  formatCepMask,
  formatCpfMask,
} from "../shared/formatLabels";
import {
  formatPhoneBrMask,
  isValidCpfDigits,
  isValidEmailFormat,
  isValidPhoneBr,
} from "../shared/formatters";
import { DisabilityPictograms } from "../shared/DisabilityPictograms";
import { ConfirmDialog } from "../shared/ConfirmDialog";
import {
  AddressFormBlock,
  InclusiveProfileBlock,
  MedicalReportManagerBlock,
  cardClass,
  inputClass,
} from "../shared/InstitutionalFormBlocks";

const SUGGESTED_SUBJECTS = [
  "Matemática",
  "Português",
  "História",
  "Ciências",
  "Geografia",
  "Física",
  "Química",
  "Biologia",
  "Inglês",
  "Libras",
  "Educação Física",
  "Educação Especial",
];

function createEmptyEmployeePayload(): EmployeePayload {
  return {
    name: "",
    social_name: "",
    cpf: "",
    phone: "",
    email: "",
    role: "PROFESSOR",
    role_other: "",
    sector: null,
    employment_link: "EFETIVO",
    contract_type: "CLT",
    contract_company: "",
    birth_date: "",
    nationality: "Brasileira",
    birthplace: "",
    blood_type: "" as BloodType, // FE-21: sem tipo sanguíneo presumido
    has_food_allergy: false,
    food_allergy_details: "",
    address: {
      street: "",
      number: "",
      neighborhood: "",
      cep: "",
      city: "",
      state: "CE",
      complement: "",
    },
    mother_name: "",
    subjects: [],
    is_multifunctional_room_teacher: false,
    is_aee_teacher: false,
    disabilities: [],
    mobility_aids: [],
    accessibility_resources: [],
    active: true,
  };
}

const RH_SECTIONS = [
  { id: "rh-bloco-1", num: 1, short: "1. Cargo e Vínculo", keys: ["role", "sector", "role_other", "employment_link", "contract_type", "contract_company", "subjects"] },
  { id: "rh-bloco-2", num: 2, short: "2. Dados Pessoais", keys: ["name", "social_name", "cpf", "phone", "email", "birth_date", "mother_name", "nationality", "birthplace", "blood_type", "food_allergy_details"] },
  { id: "rh-bloco-3", num: 3, short: "3. Deficiência", keys: ["disabilities"] },
  { id: "rh-bloco-4", num: 4, short: "4. Locomoção", keys: ["mobility_aids"] },
  { id: "rh-bloco-5", num: 5, short: "5. Acessibilidade", keys: ["accessibility_resources"] },
  { id: "rh-bloco-6", num: 6, short: "6. Laudos", keys: ["medical_reports"] },
  { id: "rh-bloco-7", num: 7, short: "7. Endereço", keys: ["address.street", "address.number", "address.cep", "address.neighborhood", "address.city", "address.state", "address.complement"] },
];

const RH_FIELD_KEY_TO_ELEMENT_ID: Record<string, string> = {
  role: "rh-role",
  sector: "rh-sector",
  role_other: "rh-role-other",
  employment_link: "rh-link",
  contract_type: "rh-contract",
  contract_company: "rh-company",
  name: "rh-name",
  social_name: "rh-social-name",
  cpf: "rh-cpf",
  phone: "rh-phone",
  email: "rh-email",
  birth_date: "rh-birth",
  mother_name: "rh-mother",
  nationality: "rh-nationality",
  birthplace: "rh-birthplace",
  blood_type: "rh-blood",
  food_allergy_details: "rh-allergy-details",
  "address.street": "rh-emp-street",
  "address.number": "rh-emp-number",
  "address.cep": "rh-emp-cep",
  "address.neighborhood": "rh-emp-neighborhood",
  "address.city": "rh-emp-city",
  "address.state": "rh-emp-state",
  "address.complement": "rh-emp-complement",
};

export function RecursosHumanosScreen({
  highContrast,
  initialView,
  onViewModeChange,
}: {
  highContrast: boolean;
  initialView?: "list" | "form";
  onViewModeChange?: (mode: "list" | "form") => void;
}) {
  const [catalog, setCatalog] = useState<RHCatalog | null>(null);
  const [employees, setEmployees] = useState<EmployeeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  // Filtros
  const [searchTerm, setSearchTerm] = useState("");
  const [filterRole, setFilterRole] = useState("");
  const [filterLink, setFilterLink] = useState("");
  const [filterContract, setFilterContract] = useState("");
  const [onlyAee, setOnlyAee] = useState(false);

  // Estado do formulário
  const [viewMode, setViewMode] = useState<"list" | "form">(initialView || "list");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingRegistration, setEditingRegistration] = useState("");
  const [existingReports, setExistingReports] = useState<MedicalReportItem[]>([]);
  const [pendingUpload, setPendingUpload] = useState<MedicalReportUploadPayload | null>(null);
  const [subjectInput, setSubjectInput] = useState("");
  const [form, setForm] = useState<EmployeePayload>(createEmptyEmployeePayload);
  const [activeSectionId, setActiveSectionId] = useState("rh-bloco-1");

  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [employeePendingDelete, setEmployeePendingDelete] = useState<EmployeeItem | null>(null);
  const feedbackRef = useRef<HTMLDivElement>(null);

  const cls = inputClass(highContrast);
  const fieldCls = (key: string) => inputClass(highContrast, Boolean(fieldErrors[key]));
  const errId = (key: string) => `rh-err-${key.replace(/[^a-zA-Z0-9_-]/g, "_")}`;

  const requestLeave = useLeaveGuard();
  // FE-16: compara o formulário com a cópia tirada ao abri-lo (novo cadastro ou edição)
  const formSnapshot = useRef<string | null>(null);
  useEffect(() => {
    formSnapshot.current = viewMode === "form" ? JSON.stringify(form) : null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viewMode, editingId]);
  const formDirty = viewMode === "form" && formSnapshot.current !== null && JSON.stringify(form) !== formSnapshot.current;
  useUnsavedChanges("rh-ficha", formDirty, "Há dados da ficha do servidor que ainda não foram salvos.");

  // FE-23: ao voltar para a listagem (pelo botão ou pelo menu), o erro do formulário não acompanha
  useEffect(() => {
    if (viewMode !== "list") return;
    setFieldErrors({});
    setFeedback((prev) => (prev?.type === "error" ? null : prev));
  }, [viewMode]);

  const changeViewMode = (mode: "list" | "form") => {
    setViewMode(mode);
    onViewModeChange?.(mode);
  };

  // Carrega o catálogo uma única vez no mount (FE-26)
  useEffect(() => {
    let active = true;
    tracesApi
      .getRHCatalog()
      .then((cat) => {
        if (active) setCatalog(cat);
      })
      .catch((err: any) => {
        if (active) {
          setFeedback({ type: "error", text: err?.message || "Erro ao carregar catálogo do RH." });
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const loadEmployees = async (overrides?: {
    q?: string;
    role?: string;
    link?: string;
    contract?: string;
    aee?: boolean;
  }) => {
    setLoading(true);
    const qVal = overrides?.q !== undefined ? overrides.q : searchTerm;
    const roleVal = overrides?.role !== undefined ? overrides.role : filterRole;
    const linkVal = overrides?.link !== undefined ? overrides.link : filterLink;
    const contractVal = overrides?.contract !== undefined ? overrides.contract : filterContract;
    const aeeVal = overrides?.aee !== undefined ? overrides.aee : onlyAee;
    try {
      const list = await tracesApi.listRHEmployees({
        q: qVal.trim() || undefined,
        role: roleVal || undefined,
        employment_link: linkVal || undefined,
        contract_type: contractVal || undefined,
        is_aee_teacher: aeeVal ? true : undefined,
      });
      setEmployees(list);
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao carregar equipe do RH." });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadEmployees();
  }, [filterRole, filterLink, filterContract, onlyAee]);

  // Sincroniza quando usuário usa atalho do Header ("Listagem" / "Novo Cadastro")
  useEffect(() => {
    if (!initialView) return;
    if (initialView === "list" && viewMode !== "list") {
      setViewMode("list");
    } else if (initialView === "form" && viewMode !== "form") {
      setEditingId(null);
      setEditingRegistration("");
      setExistingReports([]);
      setPendingUpload(null);
      setSubjectInput("");
      setForm(createEmptyEmployeePayload());
      setFeedback(null);
      setFieldErrors({});
      setActiveSectionId("rh-bloco-1");
      setViewMode("form");
    }
  }, [initialView]);

  const hasActiveFilters = Boolean(
    searchTerm.trim() || filterRole || filterLink || filterContract || onlyAee
  );

  const handleClearFilters = () => {
    setSearchTerm("");
    setFilterRole("");
    setFilterLink("");
    setFilterContract("");
    setOnlyAee(false);
    loadEmployees({ q: "", role: "", link: "", contract: "", aee: false });
  };

  const handleOpenCreate = () => {
    setEditingId(null);
    setEditingRegistration("");
    setExistingReports([]);
    setPendingUpload(null);
    setSubjectInput("");
    setForm(createEmptyEmployeePayload());
    setFeedback(null);
    setFieldErrors({});
    setActiveSectionId("rh-bloco-1");
    changeViewMode("form");
  };

  const handleOpenEdit = async (employeeId: number) => {
    setFeedback(null);
    setFieldErrors({});
    try {
      const emp = await tracesApi.getRHEmployee(employeeId);
      setEditingId(emp.employee_id);
      setEditingRegistration(emp.registration);
      setExistingReports(emp.medical_reports || []);
      setPendingUpload(null);
      setSubjectInput("");
      setActiveSectionId("rh-bloco-1");
      setForm({
        name: emp.name,
        social_name: emp.social_name ?? "",
        cpf: formatCpfMask(emp.cpf),
        phone: emp.phone ? formatPhoneBrMask(emp.phone) : "",
        email: emp.email ?? "",
        role: emp.role,
        role_other: emp.role_other ?? "",
        sector: emp.sector ?? null,
        employment_link: emp.employment_link,
        contract_type: emp.contract_type,
        contract_company: emp.contract_company ?? "",
        birth_date: emp.birth_date,
        nationality: emp.nationality,
        birthplace: emp.birthplace,
        blood_type: emp.blood_type,
        has_food_allergy: emp.has_food_allergy,
        food_allergy_details: emp.food_allergy_details ?? "",
        address: { ...emp.address, cep: formatCepMask(emp.address.cep) },
        mother_name: emp.mother_name,
        subjects: emp.subjects || [],
        is_multifunctional_room_teacher: emp.is_multifunctional_room_teacher,
        is_aee_teacher: emp.is_aee_teacher,
        disabilities: emp.disabilities || [],
        mobility_aids: emp.mobility_aids || [],
        accessibility_resources: emp.accessibility_resources || [],
        active: emp.active,
      });
      changeViewMode("form");
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao carregar ficha funcional." });
    }
  };

  const handleConfirmDeleteEmployee = async () => {
    if (!employeePendingDelete) return;
    const target = employeePendingDelete;
    setEmployeePendingDelete(null);
    setFeedback(null);
    try {
      await tracesApi.deleteRHEmployee(target.employee_id);
      setFeedback({ type: "success", text: `Funcionário ${target.name} excluído com sucesso.` });
      await loadEmployees();
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao excluir funcionário." });
    }
  };

  const addSubject = (rawSubj: string) => {
    const trimmed = rawSubj.trim();
    if (!trimmed || form.subjects.includes(trimmed)) return;
    setForm((prev) => ({ ...prev, subjects: [...prev.subjects, trimmed] }));
    setSubjectInput("");
  };

  const removeSubject = (subj: string) => {
    setForm((prev) => ({
      ...prev,
      subjects: prev.subjects.filter((s) => s !== subj),
    }));
  };

  const needsSector = form.role === "COORDENADOR" || form.role === "DIRETOR";
  const isOutsourced =
    form.contract_type === "TERCEIRIZADO_HORA" || form.contract_type === "TERCEIRIZADO_POSTO";

  const scrollAndFocusFirstError = (errors: Record<string, string>) => {
    const firstKey = Object.keys(errors)[0];
    const targetId = firstKey ? RH_FIELD_KEY_TO_ELEMENT_ID[firstKey] : undefined;
    const targetEl = targetId ? document.getElementById(targetId) : null;
    setTimeout(() => {
      if (targetEl) {
        if (typeof targetEl.scrollIntoView === "function") {
          targetEl.scrollIntoView({ behavior: "smooth", block: "center" });
        }
        targetEl.focus();
      } else if (feedbackRef.current) {
        if (typeof feedbackRef.current.scrollIntoView === "function") {
          feedbackRef.current.scrollIntoView({ behavior: "smooth", block: "center" });
        }
        feedbackRef.current.focus();
      }
    }, 50);
  };

  const validateClientForm = (): Record<string, string> => {
    const errors: Record<string, string> = {};
    if (form.role === "OUTROS" && !(form.role_other || "").trim()) {
      errors.role_other = "Especifique qual cargo o funcionário exerce.";
    }
    if (needsSector && !form.sector) {
      errors.sector = "Selecione o setor de atuação.";
    }
    if (isOutsourced && !(form.contract_company || "").trim()) {
      errors.contract_company = "Informe a empresa responsável pelo contrato terceirizado.";
    }
    if (form.name.trim().length < 3) {
      errors.name = "Informe o nome completo com pelo menos 3 caracteres.";
    }
    if (!isValidCpfDigits(form.cpf)) {
      errors.cpf = "Informe um CPF válido com 11 dígitos e dígitos verificadores corretos.";
    }
    if (!isValidPhoneBr(form.phone || "")) {
      errors.phone = "Informe um telefone brasileiro válido com DDD (10 ou 11 dígitos).";
    }
    if (!isValidEmailFormat(form.email || "")) {
      errors.email = "Informe um endereço de e-mail válido.";
    }
    if (!form.birth_date) {
      errors.birth_date = "Informe a data de nascimento.";
    }
    if (form.mother_name.trim().length < 3) {
      errors.mother_name = "Informe o nome completo da mãe (mín. 3 caracteres).";
    }
    if (form.nationality.trim().length < 2) {
      errors.nationality = "Informe a nacionalidade.";
    }
    if (form.birthplace.trim().length < 2) {
      errors.birthplace = "Informe a naturalidade.";
    }
    if (!form.blood_type) {
      errors.blood_type = "Selecione o tipo sanguíneo ou “Não sabe informar”.";
    }
    if (form.has_food_allergy && !(form.food_allergy_details || "").trim()) {
      errors.food_allergy_details = "Especifique qual alergia ou intolerância alimentar.";
    }
    if (!form.address.street.trim()) errors["address.street"] = "Informe a rua / logradouro.";
    if (!form.address.number.trim()) errors["address.number"] = "Informe o número.";
    if (form.address.cep.replace(/\D/g, "").length !== 8) {
      errors["address.cep"] = "Informe um CEP válido com 8 dígitos.";
    }
    if (!form.address.neighborhood.trim()) errors["address.neighborhood"] = "Informe o bairro.";
    if (!form.address.city.trim()) errors["address.city"] = "Informe a cidade.";
    if (!form.address.state.trim()) errors["address.state"] = "Selecione o estado (UF).";
    return errors;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    setFieldErrors({});

    const clientErrors = validateClientForm();
    if (Object.keys(clientErrors).length > 0) {
      setFieldErrors(clientErrors);
      setFeedback({
        type: "error",
        text: `Existem ${Object.keys(clientErrors).length} campo(s) pendente(s) ou inválido(s). Revise os campos destacados abaixo.`,
      });
      scrollAndFocusFirstError(clientErrors);
      return;
    }

    setSaving(true);
    try {
      const payload: EmployeePayload = {
        ...form,
        social_name: form.social_name?.trim() || null,
        phone: (form.phone || "").trim(),
        email: (form.email || "").trim().toLowerCase(),
        role_other: form.role === "OUTROS" ? form.role_other || null : null,
        sector: needsSector ? form.sector || "PEDAGOGICO" : null,
        contract_company: isOutsourced ? form.contract_company || null : null,
        food_allergy_details: form.has_food_allergy ? form.food_allergy_details || null : null,
        subjects: form.role === "PROFESSOR" ? form.subjects : [],
        is_multifunctional_room_teacher:
          form.role === "PROFESSOR" ? form.is_multifunctional_room_teacher : false,
        is_aee_teacher: form.role === "PROFESSOR" ? form.is_aee_teacher : false,
      };

      let saved: EmployeeItem;
      if (editingId) {
        saved = await tracesApi.updateRHEmployee(editingId, payload);
      } else {
        saved = await tracesApi.createRHEmployee(payload);
        if (pendingUpload) {
          await tracesApi.uploadEmployeeMedicalReport(saved.employee_id, pendingUpload);
          saved = await tracesApi.getRHEmployee(saved.employee_id);
        }
      }

      setFeedback({
        type: "success",
        text: editingId
          ? `Ficha funcional atualizada! Matrícula mantida: ${saved.registration}`
          : `Funcionário cadastrado com sucesso! Matrícula gerada: ${saved.registration}`,
      });
      changeViewMode("list");
      await loadEmployees();
    } catch (err: any) {
      const errs = err instanceof ApiRequestError ? err.fieldErrors || {} : {};
      if (Object.keys(errs).length > 0) {
        setFieldErrors(errs);
      }
      setFeedback({ type: "error", text: err?.message || "Erro ao salvar cadastro no RH." });
      scrollAndFocusFirstError(errs);
    } finally {
      setSaving(false);
    }
  };

  const sectionHasError = (section: (typeof RH_SECTIONS)[number]) =>
    Object.keys(fieldErrors).some((errKey) =>
      section.keys.some((k) => errKey === k || errKey.startsWith(`${k}.`))
    );

  const jumpToSection = (sectionId: string) => {
    setActiveSectionId(sectionId);
    scrollBelowStickyHeader(document.getElementById(sectionId), "smooth");
  };

  return (
    <section
      aria-label="Módulo Recursos Humanos — Professores e Demais Funcionários"
      className="max-w-6xl mx-auto px-4 sm:px-6 py-4 space-y-5"
    >
      {/* Cabeçalho (FE-25: título padronizado sem dualidade "Secretaria /") */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold font-['Source_Serif_4'] flex items-center gap-2">
            <Briefcase size={24} aria-hidden />
            Recursos Humanos — Professores e Funcionários
          </h1>
          <p className="text-xs sm:text-sm opacity-80">
            Cadastre e acompanhe professores e funcionários: cargo, contrato, atuação no AEE e ficha de inclusão.
          </p>
        </div>

        <div className="w-full sm:w-auto">
          {viewMode === "form" ? (
            <button
              type="button"
              onClick={() => requestLeave(() => changeViewMode("list"))}
              className="w-full sm:w-auto px-4 py-2 min-h-[44px] rounded-lg border border-slate-300 bg-white text-[#1A2332] font-semibold text-sm hover:bg-slate-50"
            >
              Voltar à Listagem
            </button>
          ) : (
            <button
              type="button"
              onClick={handleOpenCreate}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 min-h-[44px] rounded-lg bg-[#1B4F8A] text-white font-semibold text-sm hover:bg-[#143B66] shadow-sm focus:outline-none focus:ring-2 focus:ring-yellow-400"
            >
              <UserPlus size={17} aria-hidden />
              Novo Cadastro de Funcionário
            </button>
          )}
        </div>
      </div>

      {feedback && (
        <div
          ref={feedbackRef}
          tabIndex={-1}
          role={feedback.type === "error" ? "alert" : "status"}
          className={`flex items-start gap-2.5 p-3.5 rounded-xl border text-sm font-medium outline-none focus:ring-2 focus:ring-yellow-400 ${
            feedback.type === "error"
              ? "bg-red-50 border-red-300 text-red-900"
              : "bg-emerald-50 border-emerald-300 text-emerald-900"
          }`}
        >
          {feedback.type === "error" ? (
            <AlertTriangle size={18} className="mt-0.5 flex-shrink-0" aria-hidden />
          ) : (
            <CheckCircle size={18} className="mt-0.5 flex-shrink-0" aria-hidden />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {viewMode === "list" ? (
        <>
          {/* Filtros */}
          <div className={cardClass(highContrast)}>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                loadEmployees();
              }}
              className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end"
            >
              <div className="lg:col-span-2">
                <label htmlFor="rh-search" className="block text-xs font-semibold mb-1">
                  Buscar por nome, CPF ou matrícula FUN
                </label>
                <div className="flex gap-2">
                  <input
                    id="rh-search"
                    name="rh_search"
                    type="text"
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                    placeholder="Ex.: FUN-2026 ou Beatriz..."
                    className={cls}
                  />
                  <button
                    type="submit"
                    aria-label="Pesquisar funcionários"
                    className="px-3.5 min-h-[44px] rounded-lg bg-[#1B4F8A] text-white hover:bg-[#143B66] flex items-center justify-center"
                  >
                    <Search size={17} aria-hidden />
                  </button>
                </div>
              </div>

              <div>
                <label htmlFor="rh-filter-role" className="block text-xs font-semibold mb-1">
                  Cargo
                </label>
                <select
                  id="rh-filter-role"
                  name="rh_filter_role"
                  value={filterRole}
                  onChange={(e) => setFilterRole(e.target.value)}
                  className={cls}
                >
                  <option value="">Todos os cargos</option>
                  {(Object.keys(EMPLOYEE_ROLE_LABELS) as EmployeeRoleCode[]).map((code) => (
                    <option key={code} value={code}>
                      {EMPLOYEE_ROLE_LABELS[code]}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="rh-filter-link" className="block text-xs font-semibold mb-1">
                  Vínculo
                </label>
                <select
                  id="rh-filter-link"
                  name="rh_filter_link"
                  value={filterLink}
                  onChange={(e) => setFilterLink(e.target.value)}
                  className={cls}
                >
                  <option value="">Todos os vínculos</option>
                  {(Object.keys(LINK_TYPE_LABELS) as EmploymentLinkType[]).map((l) => (
                    <option key={l} value={l}>
                      {LINK_TYPE_LABELS[l]}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="rh-filter-contract" className="block text-xs font-semibold mb-1">
                  Contrato
                </label>
                <select
                  id="rh-filter-contract"
                  name="rh_filter_contract"
                  value={filterContract}
                  onChange={(e) => setFilterContract(e.target.value)}
                  className={cls}
                >
                  <option value="">Todos</option>
                  {(Object.keys(CONTRACT_TYPE_LABELS) as ContractType[]).map((c) => (
                    <option key={c} value={c}>
                      {CONTRACT_TYPE_LABELS[c]}
                    </option>
                  ))}
                </select>
              </div>
            </form>

            <div className="mt-3 pt-3 border-t border-slate-200/80 flex flex-wrap items-center justify-between gap-2 text-xs">
              <div className="flex flex-wrap items-center gap-4">
                <label
                  htmlFor="rh-filter-only-aee"
                  className="inline-flex items-center gap-2 font-semibold cursor-pointer"
                >
                  <input
                    id="rh-filter-only-aee"
                    name="rh_filter_only_aee"
                    type="checkbox"
                    checked={onlyAee}
                    onChange={(e) => setOnlyAee(e.target.checked)}
                    className="w-4 h-4 accent-[#1B4F8A]"
                  />
                  Filtrar apenas docentes de Atendimento Educacional Especializado (AEE)
                </label>
                <span className="font-semibold opacity-85" role="status" aria-live="polite">
                  {loading
                    ? "Consultando equipe..."
                    : `Exibindo ${employees.length} ${employees.length === 1 ? "profissional" : "profissionais"}`}
                </span>
              </div>

              {hasActiveFilters && (
                <button
                  type="button"
                  onClick={handleClearFilters}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 min-h-[36px] rounded-lg border border-slate-300 font-semibold hover:bg-slate-100"
                >
                  <RotateCcw size={13} aria-hidden />
                  Limpar filtros
                </button>
              )}
            </div>
          </div>

          {/* Cards de Funcionários */}
          {loading ? (
            <div className={cardClass(highContrast)}>Carregando equipe do RH...</div>
          ) : employees.length === 0 ? (
            <div className={cardClass(highContrast)}>
              Nenhum professor ou funcionário cadastrado com os filtros atuais.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {employees.map((emp) => (
                <article key={emp.employee_id} className={cardClass(highContrast)}>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5 mb-1">
                        <span className="inline-block text-[11px] tabular-nums font-bold px-2 py-0.5 rounded bg-indigo-100 text-indigo-950">
                          Matrícula: {emp.registration}
                        </span>
                        {emp.is_aee_teacher && (
                          <span className="inline-block text-[11px] font-bold px-2 py-0.5 rounded bg-teal-100 text-teal-900 border border-teal-300">
                            AEE
                          </span>
                        )}
                        {emp.is_multifunctional_room_teacher && (
                          <span className="inline-block text-[11px] font-bold px-2 py-0.5 rounded bg-sky-100 text-sky-900 border border-sky-300">
                            SRM
                          </span>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-base font-bold">{emp.name}</h2>
                        <DisabilityPictograms
                          disabilities={emp.disabilities}
                          studentName={emp.name}
                          highContrast={highContrast}
                        />
                      </div>
                      {emp.social_name && (
                        <p className="text-xs opacity-80">Nome social: {emp.social_name}</p>
                      )}
                    </div>
                    <span
                      className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${
                        emp.active ? "bg-emerald-100 text-emerald-900" : "bg-slate-200 text-slate-700"
                      }`}
                    >
                      {emp.active ? "Ativo" : "Inativo"}
                    </span>
                  </div>

                  <div className="mt-2.5 text-xs space-y-1.5 opacity-90">
                    <p>
                      <strong>Cargo:</strong>{" "}
                      {emp.role === "OUTROS" && emp.role_other
                        ? `Outros (${emp.role_other})`
                        : EMPLOYEE_ROLE_LABELS[emp.role] || emp.role}
                      {emp.sector ? ` · Setor: ${SECTOR_LABELS[emp.sector] || emp.sector}` : ""}
                    </p>
                    <p>
                      <strong>CPF:</strong> {formatCpfMask(emp.cpf)} ·{" "}
                      <strong>Vínculo:</strong>{" "}
                      {LINK_TYPE_LABELS[emp.employment_link] || emp.employment_link} ·{" "}
                      <strong>Contrato:</strong>{" "}
                      {CONTRACT_TYPE_LABELS[emp.contract_type] || emp.contract_type}
                      {emp.contract_company ? ` (${emp.contract_company})` : ""}
                    </p>
                    <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <span className="inline-flex items-center gap-1">
                        <Phone size={12} aria-hidden />
                        <strong>Telefone:</strong>{" "}
                        {emp.phone ? formatPhoneBrMask(emp.phone) : "Não informado"}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Mail size={12} aria-hidden />
                        <strong>E-mail:</strong> {emp.email || "Não informado"}
                      </span>
                    </p>
                    {emp.role === "PROFESSOR" && (
                      <p>
                        <strong>Disciplinas:</strong>{" "}
                        {emp.subjects.length > 0 ? emp.subjects.join(", ") : "Nenhuma definida"}
                      </p>
                    )}
                    {emp.disabilities.length > 0 && (
                      <p>
                        <strong>Deficiência(s):</strong>{" "}
                        {emp.disabilities
                          .map((d) => DISABILITY_LABELS[d.category] || d.category)
                          .join(", ")}
                      </p>
                    )}
                    {emp.accessibility_resources.length > 0 && (
                      <p>
                        <strong>Acessibilidade:</strong>{" "}
                        {emp.accessibility_resources
                          .map((a) => ACCESSIBILITY_LABELS[a.resource_type] || a.resource_type)
                          .join(", ")}
                      </p>
                    )}
                  </div>

                  <div className="mt-4 pt-3 border-t border-slate-200 flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleOpenEdit(emp.employee_id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 min-h-[40px] rounded-lg bg-[#1B4F8A] text-white text-xs font-semibold hover:bg-[#143B66]"
                    >
                      <Edit size={14} aria-hidden />
                      Editar Ficha
                    </button>
                    <button
                      type="button"
                      onClick={() => setEmployeePendingDelete(emp)}
                      className="sm:ml-auto inline-flex items-center gap-1.5 px-3 py-1.5 min-h-[40px] rounded-lg bg-red-50 text-red-800 border border-red-200 text-xs font-semibold hover:bg-red-100"
                    >
                      <Trash2 size={14} aria-hidden />
                      Excluir
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </>
      ) : (
        /* Formulário Completo de Recursos Humanos com Navegação Rápida por Seções (FE-24) */
        <form onSubmit={handleSubmit} noValidate className="space-y-5">
          <div className={cardClass(highContrast)}>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
              <h2 className="text-base font-bold">
                {editingId
                  ? `Editar Ficha Funcional (${editingRegistration})`
                  : "Novo Cadastro de Professor ou Funcionário"}
              </h2>
              <span className="text-xs opacity-75">Campos marcados com * são obrigatórios</span>
            </div>
            <nav aria-label="Navegação rápida entre seções do cadastro funcional" className="flex flex-wrap gap-1.5">
              {RH_SECTIONS.map((sec) => {
                const hasErr = sectionHasError(sec);
                const isActive = activeSectionId === sec.id;
                return (
                  <button
                    key={sec.id}
                    type="button"
                    onClick={() => jumpToSection(sec.id)}
                    aria-current={isActive ? "step" : undefined}
                    className={`px-2.5 py-1.5 min-h-[36px] rounded-lg text-xs font-semibold border transition-colors ${
                      hasErr
                        ? "bg-red-50 border-red-400 text-red-900"
                        : isActive
                        ? highContrast
                          ? "bg-yellow-400 text-black border-yellow-400"
                          : "bg-[#1B4F8A] text-white border-[#1B4F8A]"
                        : highContrast
                        ? "border-yellow-400/50 text-yellow-200 hover:bg-yellow-400/10"
                        : "bg-slate-50 border-slate-200 text-[#1A2332] hover:bg-blue-50"
                    }`}
                  >
                    {sec.short}
                    {hasErr ? " !" : ""}
                  </button>
                );
              })}
            </nav>
          </div>

          {/* Bloco 1: Cargo, Setor, Vínculo, Contrato e Opções Docentes */}
          <fieldset id="rh-bloco-1" className={`${cardClass(highContrast)} scroll-mt-36`}>
            <legend className="px-2 text-sm font-bold tracking-tight">
              1. Cargo, Vínculo, Contratação e Matrícula Funcional
            </legend>

            <div className="mt-2 mb-4 p-3 rounded-lg bg-indigo-50 border border-indigo-200 text-xs text-indigo-950 flex flex-wrap items-center justify-between gap-2">
              <span>
                <strong>Matrícula diferenciada de funcionário:</strong>{" "}
                {editingId ? (
                  <code className="font-mono font-bold">{editingRegistration}</code>
                ) : (
                  "Será gerada automaticamente no formato FUN-AAAA-NNNNNN (distinta de ALU-)."
                )}
              </span>
              <label htmlFor="rh-active" className="inline-flex items-center gap-2 font-semibold cursor-pointer">
                <input
                  id="rh-active"
                  name="active"
                  type="checkbox"
                  checked={form.active ?? true}
                  onChange={(e) => setForm({ ...form, active: e.target.checked })}
                  className="w-4 h-4 accent-[#1B4F8A]"
                />
                Funcionário Ativo
              </label>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              <div>
                <label htmlFor="rh-role" className="block text-xs font-semibold mb-1">
                  Cargo *
                </label>
                <select
                  id="rh-role"
                  name="role"
                  value={form.role}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      role: e.target.value as EmployeeRoleCode,
                      sector:
                        e.target.value === "COORDENADOR" || e.target.value === "DIRETOR"
                          ? form.sector || "PEDAGOGICO"
                          : null,
                    })
                  }
                  className={fieldCls("role")}
                >
                  {(Object.keys(EMPLOYEE_ROLE_LABELS) as EmployeeRoleCode[]).map((code) => (
                    <option key={code} value={code}>
                      {EMPLOYEE_ROLE_LABELS[code]}
                    </option>
                  ))}
                </select>
              </div>

              {needsSector && (
                <div>
                  <label htmlFor="rh-sector" className="block text-xs font-semibold mb-1">
                    Setor ({form.role === "DIRETOR" ? "Direção" : "Coordenação"}) *
                  </label>
                  <select
                    id="rh-sector"
                    name="sector"
                    value={form.sector ?? "PEDAGOGICO"}
                    onChange={(e) =>
                      setForm({ ...form, sector: e.target.value as SchoolSector })
                    }
                    aria-invalid={Boolean(fieldErrors.sector)}
                    aria-describedby={fieldErrors.sector ? errId("sector") : undefined}
                    className={fieldCls("sector")}
                    required
                  >
                    {(Object.keys(SECTOR_LABELS) as SchoolSector[]).map((sec) => (
                      <option key={sec} value={sec}>
                        {SECTOR_LABELS[sec]}
                      </option>
                    ))}
                  </select>
                  {fieldErrors.sector && (
                    <p id={errId("sector")} className="mt-1 text-[11px] text-red-700 font-medium">
                      {fieldErrors.sector}
                    </p>
                  )}
                </div>
              )}

              {form.role === "OUTROS" && (
                <div>
                  <label htmlFor="rh-role-other" className="block text-xs font-semibold mb-1">
                    Especificar Cargo *
                  </label>
                  <input
                    id="rh-role-other"
                    name="role_other"
                    type="text"
                    value={form.role_other ?? ""}
                    onChange={(e) => setForm({ ...form, role_other: e.target.value })}
                    placeholder="Informe o cargo exercido"
                    aria-invalid={Boolean(fieldErrors.role_other)}
                    aria-describedby={fieldErrors.role_other ? errId("role_other") : undefined}
                    className={fieldCls("role_other")}
                    required
                  />
                  {fieldErrors.role_other && (
                    <p id={errId("role_other")} className="mt-1 text-[11px] text-red-700 font-medium">
                      {fieldErrors.role_other}
                    </p>
                  )}
                </div>
              )}

              <div>
                <label htmlFor="rh-link" className="block text-xs font-semibold mb-1">
                  Vínculo *
                </label>
                <select
                  id="rh-link"
                  name="employment_link"
                  value={form.employment_link}
                  onChange={(e) =>
                    setForm({ ...form, employment_link: e.target.value as EmploymentLinkType })
                  }
                  className={fieldCls("employment_link")}
                >
                  {(Object.keys(LINK_TYPE_LABELS) as EmploymentLinkType[]).map((l) => (
                    <option key={l} value={l}>
                      {LINK_TYPE_LABELS[l]}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="rh-contract" className="block text-xs font-semibold mb-1">
                  Contrato *
                </label>
                <select
                  id="rh-contract"
                  name="contract_type"
                  value={form.contract_type}
                  onChange={(e) =>
                    setForm({ ...form, contract_type: e.target.value as ContractType })
                  }
                  className={fieldCls("contract_type")}
                >
                  {(Object.keys(CONTRACT_TYPE_LABELS) as ContractType[]).map((c) => (
                    <option key={c} value={c}>
                      {CONTRACT_TYPE_LABELS[c]}
                    </option>
                  ))}
                </select>
              </div>

              {isOutsourced && (
                <div className="sm:col-span-2">
                  <label htmlFor="rh-company" className="block text-xs font-semibold mb-1">
                    Empresa Responsável pelo Contrato (Terceirizado) *
                  </label>
                  <input
                    id="rh-company"
                    name="contract_company"
                    type="text"
                    autoComplete="organization"
                    value={form.contract_company ?? ""}
                    onChange={(e) => setForm({ ...form, contract_company: e.target.value })}
                    placeholder="Razão social da empresa contratada"
                    aria-invalid={Boolean(fieldErrors.contract_company)}
                    aria-describedby={
                      fieldErrors.contract_company ? errId("contract_company") : undefined
                    }
                    className={fieldCls("contract_company")}
                    required
                  />
                  {fieldErrors.contract_company && (
                    <p
                      id={errId("contract_company")}
                      className="mt-1 text-[11px] text-red-700 font-medium"
                    >
                      {fieldErrors.contract_company}
                    </p>
                  )}
                </div>
              )}
            </div>

            {/* Opções específicas para Professores */}
            {form.role === "PROFESSOR" && (
              <div className="mt-4 pt-4 border-t border-slate-200 space-y-3">
                <h3 className="text-xs sm:text-sm font-bold">
                  Atuação Pedagógica do Professor(a)
                </h3>

                <div className="flex flex-wrap gap-4">
                  <label
                    htmlFor="rh-srm"
                    className="inline-flex items-center gap-2 text-xs sm:text-sm font-medium cursor-pointer"
                  >
                    <input
                      id="rh-srm"
                      name="is_multifunctional_room_teacher"
                      type="checkbox"
                      checked={form.is_multifunctional_room_teacher}
                      onChange={(e) =>
                        setForm({
                          ...form,
                          is_multifunctional_room_teacher: e.target.checked,
                        })
                      }
                      className="w-4 h-4 accent-[#1B4F8A]"
                    />
                    Sala de Recursos Multifuncionais
                  </label>

                  <label
                    htmlFor="rh-aee"
                    className="inline-flex items-center gap-2 text-xs sm:text-sm font-medium cursor-pointer"
                  >
                    <input
                      id="rh-aee"
                      name="is_aee_teacher"
                      type="checkbox"
                      checked={form.is_aee_teacher}
                      onChange={(e) => setForm({ ...form, is_aee_teacher: e.target.checked })}
                      className="w-4 h-4 accent-[#1B4F8A]"
                    />
                    Atendimento Educacional Especializado (AEE)
                  </label>
                </div>

                <div>
                  <label htmlFor="rh-subj-input" className="block text-xs font-semibold mb-1">
                    Disciplinas Lecionadas
                  </label>
                  <div className="flex flex-wrap gap-2">
                    <input
                      id="rh-subj-input"
                      name="rh_subject_input"
                      type="text"
                      value={subjectInput}
                      onChange={(e) => setSubjectInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault();
                          addSubject(subjectInput);
                        }
                      }}
                      placeholder="Digite a disciplina e clique em Adicionar"
                      className={`${cls} flex-1 min-w-[220px]`}
                    />
                    <button
                      type="button"
                      onClick={() => addSubject(subjectInput)}
                      className="inline-flex items-center gap-1 px-3.5 min-h-[44px] rounded-lg bg-[#1B4F8A] text-white text-xs font-semibold hover:bg-[#143B66]"
                    >
                      <Plus size={15} aria-hidden />
                      Adicionar
                    </button>
                  </div>

                  <div className="flex flex-wrap gap-1.5 mt-2">
                    {SUGGESTED_SUBJECTS.filter((s) => !form.subjects.includes(s)).map((sug) => (
                      <button
                        key={sug}
                        type="button"
                        onClick={() => addSubject(sug)}
                        className="text-[11px] px-2 py-1 rounded border border-slate-300 hover:bg-blue-50"
                      >
                        + {sug}
                      </button>
                    ))}
                  </div>

                  {form.subjects.length > 0 && (
                    <div className="flex flex-wrap gap-2 mt-2">
                      {form.subjects.map((subj) => (
                        <span
                          key={subj}
                          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-blue-100 text-blue-950 text-xs font-semibold"
                        >
                          {subj}
                          <button
                            type="button"
                            onClick={() => removeSubject(subj)}
                            aria-label={`Remover disciplina ${subj}`}
                            className="hover:text-red-700"
                          >
                            <X size={13} aria-hidden />
                          </button>
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
          </fieldset>

          {/* Bloco 2: Dados Pessoais, Contatos Obrigatórios, Mãe e Saúde */}
          <fieldset id="rh-bloco-2" className={`${cardClass(highContrast)} scroll-mt-36`}>
            <legend className="px-2 text-sm font-bold tracking-tight">
              2. Dados Pessoais, Contatos, Filiação Materna e Saúde
            </legend>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 mt-2">
              <div>
                <label htmlFor="rh-name" className="block text-xs font-semibold mb-1">
                  Nome Completo *
                </label>
                <input
                  id="rh-name"
                  name="name"
                  type="text"
                  autoComplete="name"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  aria-invalid={Boolean(fieldErrors.name)}
                  aria-describedby={fieldErrors.name ? errId("name") : undefined}
                  className={fieldCls("name")}
                  required
                />
                {fieldErrors.name && (
                  <p id={errId("name")} className="mt-1 text-[11px] text-red-700 font-medium">
                    {fieldErrors.name}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="rh-social-name" className="block text-xs font-semibold mb-1">
                  Nome Social (opcional)
                </label>
                <input
                  id="rh-social-name"
                  name="social_name"
                  type="text"
                  autoComplete="off"
                  value={form.social_name ?? ""}
                  onChange={(e) => setForm({ ...form, social_name: e.target.value })}
                  className={cls}
                />
              </div>

              <div>
                <label htmlFor="rh-cpf" className="block text-xs font-semibold mb-1">
                  CPF *
                </label>
                <input
                  id="rh-cpf"
                  name="cpf"
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  maxLength={14}
                  placeholder="Ex.: 000.000.000-00"
                  value={form.cpf}
                  onChange={(e) => setForm({ ...form, cpf: formatCpfMask(e.target.value) })}
                  aria-invalid={Boolean(fieldErrors.cpf)}
                  aria-describedby={fieldErrors.cpf ? errId("cpf") : undefined}
                  className={fieldCls("cpf")}
                  required
                />
                {fieldErrors.cpf && (
                  <p id={errId("cpf")} className="mt-1 text-[11px] text-red-700 font-medium">
                    {fieldErrors.cpf}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="rh-phone" className="block text-xs font-semibold mb-1">
                  Telefone *
                </label>
                <input
                  id="rh-phone"
                  name="phone"
                  type="tel"
                  inputMode="tel"
                  autoComplete="tel"
                  maxLength={15}
                  placeholder="Ex.: (88) 99999-0000"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: formatPhoneBrMask(e.target.value) })}
                  aria-invalid={Boolean(fieldErrors.phone)}
                  aria-describedby={fieldErrors.phone ? errId("phone") : undefined}
                  className={fieldCls("phone")}
                  required
                />
                {fieldErrors.phone && (
                  <p id={errId("phone")} className="mt-1 text-[11px] text-red-700 font-medium">
                    {fieldErrors.phone}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="rh-email" className="block text-xs font-semibold mb-1">
                  E-mail *
                </label>
                <input
                  id="rh-email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  placeholder="Ex.: profissional@email.com"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  aria-invalid={Boolean(fieldErrors.email)}
                  aria-describedby={fieldErrors.email ? errId("email") : undefined}
                  className={fieldCls("email")}
                  required
                />
                {fieldErrors.email && (
                  <p id={errId("email")} className="mt-1 text-[11px] text-red-700 font-medium">
                    {fieldErrors.email}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="rh-birth" className="block text-xs font-semibold mb-1">
                  Data de Nascimento *
                </label>
                <input
                  id="rh-birth"
                  name="birth_date"
                  type="date"
                  autoComplete="off"
                  value={form.birth_date}
                  onChange={(e) => setForm({ ...form, birth_date: e.target.value })}
                  aria-invalid={Boolean(fieldErrors.birth_date)}
                  aria-describedby={fieldErrors.birth_date ? errId("birth_date") : undefined}
                  className={fieldCls("birth_date")}
                  required
                />
                {fieldErrors.birth_date && (
                  <p id={errId("birth_date")} className="mt-1 text-[11px] text-red-700 font-medium">
                    {fieldErrors.birth_date}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="rh-mother" className="block text-xs font-semibold mb-1">
                  Nome da Mãe *
                </label>
                <input
                  id="rh-mother"
                  name="mother_name"
                  type="text"
                  autoComplete="off"
                  value={form.mother_name}
                  onChange={(e) => setForm({ ...form, mother_name: e.target.value })}
                  aria-invalid={Boolean(fieldErrors.mother_name)}
                  aria-describedby={fieldErrors.mother_name ? errId("mother_name") : undefined}
                  className={fieldCls("mother_name")}
                  required
                />
                {fieldErrors.mother_name && (
                  <p id={errId("mother_name")} className="mt-1 text-[11px] text-red-700 font-medium">
                    {fieldErrors.mother_name}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="rh-nationality" className="block text-xs font-semibold mb-1">
                  Nacionalidade *
                </label>
                <input
                  id="rh-nationality"
                  name="nationality"
                  type="text"
                  autoComplete="country-name"
                  value={form.nationality}
                  onChange={(e) => setForm({ ...form, nationality: e.target.value })}
                  aria-invalid={Boolean(fieldErrors.nationality)}
                  aria-describedby={fieldErrors.nationality ? errId("nationality") : undefined}
                  className={fieldCls("nationality")}
                  required
                />
                {fieldErrors.nationality && (
                  <p id={errId("nationality")} className="mt-1 text-[11px] text-red-700 font-medium">
                    {fieldErrors.nationality}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="rh-birthplace" className="block text-xs font-semibold mb-1">
                  Naturalidade *
                </label>
                <input
                  id="rh-birthplace"
                  name="birthplace"
                  type="text"
                  autoComplete="off"
                  value={form.birthplace}
                  onChange={(e) => setForm({ ...form, birthplace: e.target.value })}
                  aria-invalid={Boolean(fieldErrors.birthplace)}
                  aria-describedby={fieldErrors.birthplace ? errId("birthplace") : undefined}
                  className={fieldCls("birthplace")}
                  required
                />
                {fieldErrors.birthplace && (
                  <p id={errId("birthplace")} className="mt-1 text-[11px] text-red-700 font-medium">
                    {fieldErrors.birthplace}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="rh-blood" className="block text-xs font-semibold mb-1">
                  Tipo Sanguíneo *
                </label>
                <select
                  id="rh-blood"
                  name="blood_type"
                  value={form.blood_type}
                  onChange={(e) => setForm({ ...form, blood_type: e.target.value as BloodType })}
                  aria-invalid={Boolean(fieldErrors.blood_type)}
                  aria-describedby={fieldErrors.blood_type ? errId("blood_type") : undefined}
                  className={fieldCls("blood_type")}
                  required
                >
                  <option value="" disabled>
                    Selecione…
                  </option>
                  {(catalog?.blood_types || BLOOD_TYPE_OPTIONS).map((bt) => (
                    <option key={bt} value={bt}>
                      {formatBloodTypePtBr(bt)}
                    </option>
                  ))}
                </select>
                {fieldErrors.blood_type && (
                  <p id={errId("blood_type")} className="mt-1 text-[11px] text-red-700 font-medium">
                    {fieldErrors.blood_type}
                  </p>
                )}
              </div>
            </div>

            <fieldset className="mt-4 pt-4 border-t border-slate-200 space-y-2 border-x-0 border-b-0 p-0 m-0">
              <legend className="block text-xs font-semibold pt-2">
                Alguma alergia ou intolerância alimentar?
              </legend>
              <div className="flex items-center gap-4">
                <label htmlFor="rh-allergy-no" className="inline-flex items-center gap-2 text-sm cursor-pointer">
                  <input
                    id="rh-allergy-no"
                    type="radio"
                    name="rh_allergy"
                    checked={!form.has_food_allergy}
                    onChange={() =>
                      setForm({ ...form, has_food_allergy: false, food_allergy_details: "" })
                    }
                  />
                  Não
                </label>
                <label htmlFor="rh-allergy-yes" className="inline-flex items-center gap-2 text-sm cursor-pointer">
                  <input
                    id="rh-allergy-yes"
                    type="radio"
                    name="rh_allergy"
                    checked={form.has_food_allergy}
                    onChange={() => setForm({ ...form, has_food_allergy: true })}
                  />
                  Sim
                </label>
              </div>
              {form.has_food_allergy && (
                <div>
                  <label htmlFor="rh-allergy-details" className="block text-xs font-semibold mb-1">
                    Se sim, especificar qual *
                  </label>
                  <input
                    id="rh-allergy-details"
                    name="food_allergy_details"
                    type="text"
                    value={form.food_allergy_details ?? ""}
                    onChange={(e) => setForm({ ...form, food_allergy_details: e.target.value })}
                    placeholder="Especifique a alergia ou intolerância alimentar"
                    aria-invalid={Boolean(fieldErrors.food_allergy_details)}
                    aria-describedby={
                      fieldErrors.food_allergy_details
                        ? errId("food_allergy_details")
                        : undefined
                    }
                    className={fieldCls("food_allergy_details")}
                    required
                  />
                  {fieldErrors.food_allergy_details && (
                    <p
                      id={errId("food_allergy_details")}
                      className="mt-1 text-[11px] text-red-700 font-medium"
                    >
                      {fieldErrors.food_allergy_details}
                    </p>
                  )}
                </div>
              )}
            </fieldset>
          </fieldset>

          {/* Blocos 3, 4 e 5: Inclusão */}
          <InclusiveProfileBlock
            idPrefix="rh-emp"
            sectionIds={["rh-bloco-3", "rh-bloco-4", "rh-bloco-5"]}
            sectionNumbers={[3, 4, 5]}
            disabilities={form.disabilities}
            mobilityAids={form.mobility_aids}
            accessibilityResources={form.accessibility_resources}
            highContrast={highContrast}
            onChangeDisabilities={(disabilities) => setForm({ ...form, disabilities })}
            onChangeMobility={(mobility_aids) => setForm({ ...form, mobility_aids })}
            onChangeAccessibility={(accessibility_resources) =>
              setForm({ ...form, accessibility_resources })
            }
          />

          {/* Bloco 6: Laudo Médico */}
          <MedicalReportManagerBlock
            idPrefix="rh-emp"
            sectionId="rh-bloco-6"
            sectionNumber={6}
            ownerKind="rh/employees"
            ownerId={editingId}
            existingReports={existingReports}
            pendingUpload={pendingUpload}
            highContrast={highContrast}
            onSelectPendingUpload={setPendingUpload}
            onUploadImmediate={async (up) => {
              if (!editingId) return;
              const created = await tracesApi.uploadEmployeeMedicalReport(editingId, up);
              setExistingReports((prev) => [created, ...prev]);
            }}
            onDeleteExisting={async (rid) => {
              if (!editingId) return;
              await tracesApi.deleteEmployeeMedicalReport(editingId, rid);
              setExistingReports((prev) => prev.filter((r) => r.report_id !== rid));
            }}
          />

          {/* Bloco 7: Endereço */}
          <AddressFormBlock
            idPrefix="rh-emp"
            sectionId="rh-bloco-7"
            sectionNumber={7}
            address={form.address}
            states={catalog?.states || []}
            highContrast={highContrast}
            fieldErrors={fieldErrors}
            onChange={(address) => setForm({ ...form, address })}
          />

          <div className="flex flex-col-reverse sm:flex-row sm:items-center sm:justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={() => requestLeave(() => changeViewMode("list"))}
              className="w-full sm:w-auto px-4 py-2.5 min-h-[44px] rounded-lg border border-slate-300 bg-white text-[#1A2332] font-semibold text-sm hover:bg-slate-50"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={saving}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 min-h-[44px] rounded-lg bg-[#1B4F8A] text-white font-bold text-sm hover:bg-[#143B66] shadow-md disabled:opacity-60"
            >
              <Briefcase size={17} aria-hidden />
              {saving
                ? "Salvando..."
                : editingId
                ? "Salvar Alterações"
                : "Cadastrar Funcionário e Gerar Matrícula"}
            </button>
          </div>
        </form>
      )}

      <ConfirmDialog
        open={Boolean(employeePendingDelete)}
        title="Excluir funcionário"
        description={
          employeePendingDelete
            ? `Confirmar exclusão do funcionário "${employeePendingDelete.name}" (${employeePendingDelete.registration})?`
            : ""
        }
        confirmLabel="Excluir funcionário"
        cancelLabel="Cancelar"
        destructive
        onConfirm={handleConfirmDeleteEmployee}
        onCancel={() => setEmployeePendingDelete(null)}
      />
    </section>
  );
}
