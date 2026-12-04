import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle,
  Edit,
  FilePlus2,
  GraduationCap,
  Mail,
  Phone,
  RotateCcw,
  Search,
  PhoneCall,
  ShieldAlert,
  Trash2,
  UserPlus,
  Users,
} from "lucide-react";
import { useLeaveGuard, useUnsavedChanges } from "../shared/UnsavedChanges";
import { scrollBelowStickyHeader } from "../shared/scrollBelowStickyHeader";
import { ApiRequestError, tracesApi } from "../../services/api";
import {
  AccessibilityResourceType,
  BloodType,
  DisabilityCategory,
  GuardianEntry,
  GuardianRole,
  MedicalReportItem,
  MedicalReportUploadPayload,
  SecretariaCatalog,
  SecretariaStudent,
  SecretariaStudentPayload,
} from "../../types/api";
import {
  ACCESSIBILITY_LABELS,
  BLOOD_TYPE_OPTIONS,
  DISABILITY_LABELS,
  EMERGENCY_RELATIONSHIP_LABELS,
  GUARDIAN_ROLE_LABELS,
  LEARNING_NEED_LABELS,
  formatBloodTypePtBr,
  formatCepMask,
  formatCpfMask,
} from "../shared/formatLabels";
import {
  formatClassroomLabelPtBr,
  formatClassroomOptionPtBr,
  formatEmergencyRelationshipPtBr,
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

const DEFAULT_GUARDIANS: GuardianEntry[] = [
  { role: "MAE", name: "", cpf: "", phone: "", email: "", has_disability: false, disability_details: "" },
  { role: "PAI", name: "", cpf: "", phone: "", email: "", has_disability: false, disability_details: "" },
  {
    role: "RESPONSAVEL_LEGAL",
    name: "",
    cpf: "",
    phone: "",
    email: "",
    has_disability: false,
    disability_details: "",
  },
  {
    role: "RESPONSAVEL_FINANCEIRO",
    name: "",
    cpf: "",
    phone: "",
    email: "",
    has_disability: false,
    disability_details: "",
  },
];

const STANDARD_EMERGENCY_RELS = [
  "PAI",
  "MAE",
  "AVO",
  "IRMAO_IRMA",
  "TIO_TIA",
  "RESPONSAVEL_LEGAL",
  "OUTRO",
];

function createEmptyStudentPayload(): SecretariaStudentPayload {
  return {
    name: "",
    social_name: "",
    cpf: "",
    phone: "",
    email: "",
    emergency_contact: {
      name: "",
      phone: "",
      relationship: "", // FE-21: sem parentesco presumido
    },
    active: true,
    birth_date: "",
    nationality: "Brasileira",
    birthplace: "",
    blood_type: "" as BloodType, // FE-21: sem tipo sanguíneo presumido (dado de emergência)
    has_food_allergy: false,
    food_allergy_details: "",
    has_learning_need: false,
    learning_needs: [],
    learning_need_other: "",
    address: {
      street: "",
      number: "",
      neighborhood: "",
      cep: "",
      city: "",
      state: "CE",
      complement: "",
    },
    disabilities: [],
    mobility_aids: [],
    accessibility_resources: [],
    guardians: DEFAULT_GUARDIANS.map((g) => ({ ...g })),
    classroom_id: null,
    academic_year: 2026,
  };
}

const SECRETARIA_SECTIONS = [
  { id: "sec-bloco-1", num: 1, short: "1. Identificação", keys: ["name", "social_name", "cpf", "phone", "email", "birth_date", "nationality", "birthplace", "classroom_id"] },
  { id: "sec-bloco-2", num: 2, short: "2. Emergência", keys: ["emergency_contact", "emergency_contact.name", "emergency_contact.phone", "emergency_contact.relationship"] },
  { id: "sec-bloco-3", num: 3, short: "3. Saúde", keys: ["blood_type", "food_allergy_details", "learning_needs", "learning_need_other"] },
  { id: "sec-bloco-4", num: 4, short: "4. Deficiência", keys: ["disabilities"] },
  { id: "sec-bloco-5", num: 5, short: "5. Locomoção", keys: ["mobility_aids"] },
  { id: "sec-bloco-6", num: 6, short: "6. Acessibilidade", keys: ["accessibility_resources"] },
  { id: "sec-bloco-7", num: 7, short: "7. Laudos", keys: ["medical_reports"] },
  { id: "sec-bloco-8", num: 8, short: "8. Endereço", keys: ["address.street", "address.number", "address.cep", "address.neighborhood", "address.city", "address.state", "address.complement"] },
  { id: "sec-bloco-9", num: 9, short: "9. Responsáveis", keys: ["guardians"] },
];

const FIELD_KEY_TO_ELEMENT_ID: Record<string, string> = {
  name: "st-name",
  social_name: "st-social-name",
  cpf: "st-cpf",
  phone: "st-phone",
  email: "st-email",
  birth_date: "st-birth",
  nationality: "st-nationality",
  birthplace: "st-birthplace",
  blood_type: "st-blood",
  "guardian.legal_choice": "sec-legal-choice-MAE",
  classroom_id: "st-classroom",
  "emergency_contact.name": "st-emg-name",
  "emergency_contact.phone": "st-emg-phone",
  "emergency_contact.relationship": "st-emg-rel",
  "emergency_contact.relationship_other": "st-emg-rel-other",
  food_allergy_details: "st-allergy-details",
  learning_needs: "st-learning-yes",
  "address.street": "sec-student-street",
  "address.number": "sec-student-number",
  "address.cep": "sec-student-cep",
  "address.neighborhood": "sec-student-neighborhood",
  "address.city": "sec-student-city",
  "address.state": "sec-student-state",
  "address.complement": "sec-student-complement",
};

export function SecretariaScreen({
  highContrast,
  initialView,
  onViewModeChange,
}: {
  highContrast: boolean;
  initialView?: "list" | "form";
  onViewModeChange?: (mode: "list" | "form") => void;
}) {
  const [catalog, setCatalog] = useState<SecretariaCatalog | null>(null);
  const [students, setStudents] = useState<SecretariaStudent[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  // Filtros da listagem
  const [searchTerm, setSearchTerm] = useState("");
  const [filterClassroom, setFilterClassroom] = useState<string>("");
  const [filterDisability, setFilterDisability] = useState<string>("");
  const [filterAccess, setFilterAccess] = useState<string>("");

  // Estado do formulário / edição
  const [viewMode, setViewMode] = useState<"list" | "form">(initialView || "list");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingRegistration, setEditingRegistration] = useState<string>("");
  const [existingReports, setExistingReports] = useState<MedicalReportItem[]>([]);
  const [pendingUpload, setPendingUpload] = useState<MedicalReportUploadPayload | null>(null);
  const [form, setForm] = useState<SecretariaStudentPayload>(createEmptyStudentPayload);
  const [emergencyRelOther, setEmergencyRelOther] = useState("");
  const [activeSectionId, setActiveSectionId] = useState("sec-bloco-1");

  // Feedback para o usuário e confirmação acessível
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  // FE-22: quem é o responsável legal — a mãe, o pai (sem repetir os dados) ou outra pessoa
  const [legalChoice, setLegalChoice] = useState<"" | "MAE" | "PAI" | "OUTRO">("");
  const [studentPendingDelete, setStudentPendingDelete] = useState<SecretariaStudent | null>(null);
  const feedbackRef = useRef<HTMLDivElement>(null);

  // Enturmação rápida direto da listagem
  const [quickEnrollId, setQuickEnrollId] = useState<number | null>(null);
  const [quickEnrollClassroomId, setQuickEnrollClassroomId] = useState<string>("");
  const [quickEnrollSaving, setQuickEnrollSaving] = useState(false);

  const cls = inputClass(highContrast);
  const fieldCls = (key: string) => inputClass(highContrast, Boolean(fieldErrors[key]));
  const errId = (key: string) => `sec-err-${key.replace(/[^a-zA-Z0-9_-]/g, "_")}`;

  const requestLeave = useLeaveGuard();
  // FE-16: compara o formulário com a cópia tirada ao abri-lo (novo cadastro ou edição)
  const formSnapshot = useRef<string | null>(null);
  useEffect(() => {
    formSnapshot.current = viewMode === "form" ? JSON.stringify(form) : null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viewMode, editingId]);
  const formDirty = viewMode === "form" && formSnapshot.current !== null && JSON.stringify(form) !== formSnapshot.current;
  useUnsavedChanges("secretaria-ficha", formDirty, "Há dados da ficha do estudante que ainda não foram salvos.");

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
      .getSecretariaCatalog()
      .then((cat) => {
        if (active) setCatalog(cat);
      })
      .catch((err: any) => {
        if (active) {
          setFeedback({
            type: "error",
            text: err?.message || "Erro ao carregar catálogos da Secretaria.",
          });
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const loadStudents = async (overrides?: {
    q?: string;
    classroom?: string;
    disability?: string;
    access?: string;
  }) => {
    setLoading(true);
    const qVal = overrides?.q !== undefined ? overrides.q : searchTerm;
    const classVal = overrides?.classroom !== undefined ? overrides.classroom : filterClassroom;
    const disVal = overrides?.disability !== undefined ? overrides.disability : filterDisability;
    const accVal = overrides?.access !== undefined ? overrides.access : filterAccess;
    try {
      const list = await tracesApi.listSecretariaStudents({
        q: qVal.trim() || undefined,
        classroom_id: classVal ? Number(classVal) : undefined,
        disability_category: disVal || undefined,
        accessibility_resource: accVal || undefined,
      });
      setStudents(list);
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao carregar estudantes da Secretaria." });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStudents();
  }, [filterClassroom, filterDisability, filterAccess]);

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
      setEmergencyRelOther("");
      setLegalChoice("");
      setForm(createEmptyStudentPayload());
      setFeedback(null);
      setFieldErrors({});
      setActiveSectionId("sec-bloco-1");
      setViewMode("form");
    }
  }, [initialView]);

  const hasActiveFilters = Boolean(
    searchTerm.trim() || filterClassroom || filterDisability || filterAccess
  );

  const handleClearFilters = () => {
    setSearchTerm("");
    setFilterClassroom("");
    setFilterDisability("");
    setFilterAccess("");
    loadStudents({ q: "", classroom: "", disability: "", access: "" });
  };

  const handleOpenCreate = () => {
    setEditingId(null);
    setEditingRegistration("");
    setExistingReports([]);
    setPendingUpload(null);
    setEmergencyRelOther("");
    setLegalChoice("");
    setForm(createEmptyStudentPayload());
    setFeedback(null);
    setFieldErrors({});
    setActiveSectionId("sec-bloco-1");
    changeViewMode("form");
  };

  const handleOpenEdit = async (studentId: number) => {
    setFeedback(null);
    setFieldErrors({});
    try {
      const full = await tracesApi.getSecretariaStudent(studentId);
      // FE-22 / BE-22: a mãe ou o pai marcado como responsável legal; senão, outra pessoa
      const legalParent = full.guardians.find(
        (g) => g.is_legal_guardian && (g.role === "MAE" || g.role === "PAI")
      );
      setLegalChoice(
        legalParent
          ? (legalParent.role as "MAE" | "PAI")
          : full.guardians.some((g) => g.role === "RESPONSAVEL_LEGAL")
          ? "OUTRO"
          : ""
      );
      const mergedGuardians: GuardianEntry[] = DEFAULT_GUARDIANS.map((def) => {
        const found = full.guardians.find((g) => g.role === def.role);
        return found
          ? {
              role: def.role,
              name: found.name,
              cpf: found.cpf ? formatCpfMask(found.cpf) : "",
              phone: found.phone ? formatPhoneBrMask(found.phone) : "",
              email: found.email ?? "",
              has_disability: Boolean(found.has_disability),
              disability_details: found.disability_details ?? "",
              parent_id: found.parent_id ?? null,
            }
          : { ...def };
      });

      const rawRel = (full.emergency_contact?.relationship || "MAE").trim();
      const upperRel = rawRel.toUpperCase();
      const isStandardRel = STANDARD_EMERGENCY_RELS.includes(upperRel);

      setEditingId(full.student_id);
      setEditingRegistration(full.registration);
      setExistingReports(full.medical_reports || []);
      setPendingUpload(null);
      setEmergencyRelOther(isStandardRel ? "" : rawRel);
      setActiveSectionId("sec-bloco-1");
      setForm({
        name: full.name || "",
        social_name: full.social_name ?? "",
        cpf: full.cpf ? formatCpfMask(full.cpf) : "",
        phone: full.phone ? formatPhoneBrMask(full.phone) : "",
        email: full.email ?? "",
        emergency_contact: {
          name: full.emergency_contact?.name || "",
          phone: full.emergency_contact?.phone
            ? formatPhoneBrMask(full.emergency_contact.phone)
            : "",
          relationship: isStandardRel ? upperRel : "OUTRO",
        },
        active: full.active,
        birth_date: full.birth_date ?? "",
        nationality: full.nationality ?? "Brasileira",
        birthplace: full.birthplace ?? "",
        blood_type: (full.blood_type as BloodType) || ("" as BloodType),
        has_food_allergy: Boolean(full.has_food_allergy),
        food_allergy_details: full.food_allergy_details ?? "",
        has_learning_need: Boolean(full.has_learning_need),
        learning_needs: full.learning_needs || [],
        learning_need_other: full.learning_need_other ?? "",
        address: full.address
          ? { ...full.address, cep: formatCepMask(full.address.cep) }
          : {
              street: "",
              number: "",
              neighborhood: "",
              cep: "",
              city: "",
              state: "CE",
              complement: "",
            },
        disabilities: full.disabilities || [],
        mobility_aids: full.mobility_aids || [],
        accessibility_resources: full.accessibility_resources || [],
        guardians: mergedGuardians,
        classroom_id: full.current_enrollment?.classroom_id ?? null,
        academic_year: full.current_enrollment?.academic_year ?? 2026,
      });
      changeViewMode("form");
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Não foi possível carregar o dossiê do aluno." });
    }
  };

  const handleConfirmDeleteStudent = async () => {
    if (!studentPendingDelete) return;
    const target = studentPendingDelete;
    setStudentPendingDelete(null);
    setFeedback(null);
    try {
      await tracesApi.deleteSecretariaStudent(target.student_id);
      setFeedback({
        type: "success",
        text: `Cadastro de ${target.name} removido com sucesso.`,
      });
      await loadStudents();
    } catch (err: any) {
      setFeedback({
        type: "error",
        text: err?.message || "Não foi possível excluir este estudante.",
      });
    }
  };

  const handleQuickEnrollSubmit = async (student: SecretariaStudent) => {
    if (!quickEnrollClassroomId) {
      setFeedback({ type: "error", text: "Selecione uma turma para realizar a enturmação." });
      return;
    }
    setFeedback(null);
    setQuickEnrollSaving(true);
    try {
      const updated = await tracesApi.enrollSecretariaStudent(
        student.student_id,
        Number(quickEnrollClassroomId),
        student.current_enrollment?.academic_year || 2026
      );
      setFeedback({
        type: "success",
        text: `Enturmação atualizada para ${updated.name} (${formatClassroomLabelPtBr(updated.current_enrollment?.label)}) mantendo matrícula ${updated.registration}.`,
      });
      setQuickEnrollId(null);
      await loadStudents();
    } catch (err: any) {
      setFeedback({
        type: "error",
        text: err?.message || "Erro ao atualizar enturmação do estudante.",
      });
    } finally {
      setQuickEnrollSaving(false);
    }
  };

  const handleGuardianChange = (role: GuardianRole, patch: Partial<GuardianEntry>) => {
    setForm((prev) => ({
      ...prev,
      guardians: prev.guardians.map((g) => (g.role === role ? { ...g, ...patch } : g)),
    }));
  };

  const handleToggleLearningNeed = (code: string, checked: boolean) => {
    setForm((prev) => {
      const next = checked
        ? [...prev.learning_needs, code]
        : prev.learning_needs.filter((item) => item !== code);
      return { ...prev, learning_needs: next };
    });
  };

  const scrollAndFocusFirstError = (errors: Record<string, string>) => {
    const firstKey = Object.keys(errors)[0];
    let targetEl: HTMLElement | null = null;
    if (firstKey) {
      if (FIELD_KEY_TO_ELEMENT_ID[firstKey]) {
        targetEl = document.getElementById(FIELD_KEY_TO_ELEMENT_ID[firstKey]);
      } else if (firstKey.startsWith("guardian.")) {
        const [, role, field] = firstKey.split(".");
        const map: Record<string, string> = {
          name: `g-name-${role}`,
          cpf: `g-cpf-${role}`,
          phone: `g-phone-${role}`,
          email: `g-email-${role}`,
          disability_details: `g-dis-${role}`,
        };
        if (map[field]) targetEl = document.getElementById(map[field]);
      }
    }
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

  const validateClientForm = (): {
    errors: Record<string, string>;
    cleanedGuardians: GuardianEntry[];
    guardianIndexToRole: GuardianRole[];
    resolvedEmergencyRel: string;
  } => {
    const errors: Record<string, string> = {};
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
      errors.birth_date = "Informe a data de nascimento do estudante.";
    }
    if (form.nationality.trim().length < 2) {
      errors.nationality = "Informe a nacionalidade do estudante.";
    }
    if (form.birthplace.trim().length < 2) {
      errors.birthplace = "Informe a naturalidade do estudante.";
    }
    if (!form.blood_type) {
      errors.blood_type = "Selecione o tipo sanguíneo ou “Não sabe informar”.";
    }

    const ec = form.emergency_contact || { name: "", phone: "", relationship: "" };
    const resolvedEmergencyRel =
      ec.relationship === "OUTRO" ? emergencyRelOther.trim() : ec.relationship.trim();

    if (ec.name.trim().length < 3) {
      errors["emergency_contact.name"] =
        "Informe o nome do contato de emergência (mín. 3 caracteres).";
    }
    if (!isValidPhoneBr(ec.phone || "")) {
      errors["emergency_contact.phone"] =
        "Informe um telefone brasileiro válido com DDD para o contato de emergência.";
    }
    if (ec.relationship === "OUTRO" && emergencyRelOther.trim().length < 2) {
      errors["emergency_contact.relationship_other"] =
        "Especifique o grau de parentesco do contato de emergência.";
    } else if (resolvedEmergencyRel.length < 2) {
      errors["emergency_contact.relationship"] = "Selecione o grau de parentesco.";
    }

    if (form.has_food_allergy && !(form.food_allergy_details || "").trim()) {
      errors.food_allergy_details = "Especifique qual alergia ou intolerância alimentar.";
    }
    if (
      form.has_learning_need &&
      form.learning_needs.length === 0 &&
      !(form.learning_need_other || "").trim()
    ) {
      errors.learning_needs = "Selecione ao menos uma necessidade de aprendizagem ou especifique.";
    }

    if (!form.address.street.trim()) errors["address.street"] = "Informe a rua / logradouro.";
    if (!form.address.number.trim()) errors["address.number"] = "Informe o número.";
    if (form.address.cep.replace(/\D/g, "").length !== 8) {
      errors["address.cep"] = "Informe um CEP válido com 8 dígitos.";
    }
    if (!form.address.neighborhood.trim()) errors["address.neighborhood"] = "Informe o bairro.";
    if (!form.address.city.trim()) errors["address.city"] = "Informe a cidade.";
    if (!form.address.state.trim()) errors["address.state"] = "Selecione o estado (UF).";

    const guardianIndexToRole: GuardianRole[] = [];
    const cleanedGuardians: GuardianEntry[] = [];

    if (!legalChoice) {
      errors["guardian.legal_choice"] = "Indique quem é o responsável legal.";
    }
    for (const g of form.guardians) {
      // FE-22: com a mãe ou o pai como responsável legal, o bloco "Responsável Legal" não é enviado
      if (g.role === "RESPONSAVEL_LEGAL" && legalChoice !== "OUTRO") continue;
      const hasAnyData = Boolean(
        g.name.trim() ||
          (g.cpf && g.cpf.trim()) ||
          (g.phone && g.phone.trim()) ||
          (g.email && g.email.trim())
      );
      const isLegalGuardian =
        g.role === legalChoice || (g.role === "RESPONSAVEL_LEGAL" && legalChoice === "OUTRO");
      if (!isLegalGuardian && !hasAnyData) continue;

      if (g.name.trim().length < 3) {
        errors[`guardian.${g.role}.name`] = "Informe o nome completo (mín. 3 caracteres).";
      }
      if (isLegalGuardian || g.role === "RESPONSAVEL_FINANCEIRO") {
        if (!isValidCpfDigits(g.cpf || "")) {
          errors[`guardian.${g.role}.cpf`] = "Informe um CPF válido com dígitos verificadores.";
        }
      }
      if (!isValidPhoneBr(g.phone || "")) {
        errors[`guardian.${g.role}.phone`] = "Informe um telefone válido com DDD.";
      }
      if (!isValidEmailFormat(g.email || "")) {
        errors[`guardian.${g.role}.email`] = "Informe um e-mail válido.";
      }
      if (g.has_disability && !(g.disability_details || "").trim()) {
        errors[`guardian.${g.role}.disability_details`] = "Especifique qual deficiência possui.";
      }

      guardianIndexToRole.push(g.role);
      cleanedGuardians.push({
        ...g,
        name: g.name.trim(),
        cpf: g.cpf?.trim() ? g.cpf.trim() : null,
        phone: (g.phone || "").trim(),
        email: (g.email || "").trim().toLowerCase(),
        disability_details: g.has_disability ? (g.disability_details || "").trim() : null,
        ...(g.role === "MAE" || g.role === "PAI" ? { is_legal_guardian: g.role === legalChoice } : {}),
      });
    }

    return { errors, cleanedGuardians, guardianIndexToRole, resolvedEmergencyRel };
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    setFieldErrors({});

    const { errors: clientErrors, cleanedGuardians, guardianIndexToRole, resolvedEmergencyRel } =
      validateClientForm();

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
      const payload: SecretariaStudentPayload = {
        ...form,
        social_name: form.social_name?.trim() || null,
        phone: (form.phone || "").trim(),
        email: (form.email || "").trim().toLowerCase(),
        emergency_contact: {
          name: (form.emergency_contact?.name || "").trim(),
          phone: (form.emergency_contact?.phone || "").trim(),
          relationship: resolvedEmergencyRel,
        },
        food_allergy_details: form.has_food_allergy ? form.food_allergy_details : null,
        learning_needs: form.has_learning_need ? form.learning_needs : [],
        learning_need_other: form.has_learning_need ? form.learning_need_other || null : null,
        guardians: cleanedGuardians,
        classroom_id: form.classroom_id ? Number(form.classroom_id) : null,
      };

      let saved: SecretariaStudent;
      if (editingId) {
        saved = await tracesApi.updateSecretariaStudent(editingId, payload);
      } else {
        saved = await tracesApi.createSecretariaStudent(payload);
        if (pendingUpload) {
          await tracesApi.uploadStudentMedicalReport(saved.student_id, pendingUpload);
          saved = await tracesApi.getSecretariaStudent(saved.student_id);
        }
      }

      setFeedback({
        type: "success",
        text: editingId
          ? `Dossiê atualizado! Matrícula vitalícia mantida: ${saved.registration}`
          : `Aluno cadastrado com sucesso! Matrícula vitalícia gerada: ${saved.registration}`,
      });
      changeViewMode("list");
      await loadStudents();
    } catch (err: any) {
      const mappedErrors: Record<string, string> = {};
      if (err instanceof ApiRequestError) {
        Object.entries(err.fieldErrors || {}).forEach(([k, v]) => {
          const gMatch = k.match(/^guardians\[(\d+)\]\.(.+)$/);
          if (gMatch) {
            const role = guardianIndexToRole[Number(gMatch[1])];
            if (role) {
              mappedErrors[`guardian.${role}.${gMatch[2]}`] = v;
              return;
            }
          }
          mappedErrors[k] = v;
        });
        setFieldErrors(mappedErrors);
      }
      setFeedback({
        type: "error",
        text: err?.message || "Erro ao salvar cadastro do estudante.",
      });
      scrollAndFocusFirstError(mappedErrors);
    } finally {
      setSaving(false);
    }
  };

  const emergencyRelationshipOptions =
    catalog?.emergency_contact_relationships && catalog.emergency_contact_relationships.length > 0
      ? catalog.emergency_contact_relationships
      : STANDARD_EMERGENCY_RELS;

  const sectionHasError = (section: (typeof SECRETARIA_SECTIONS)[number]) =>
    Object.keys(fieldErrors).some((errKey) => {
      if (section.id === "sec-bloco-9" && errKey.startsWith("guardian.")) return true;
      return section.keys.some((k) => errKey === k || errKey.startsWith(`${k}.`));
    });

  const jumpToSection = (sectionId: string) => {
    setActiveSectionId(sectionId);
    scrollBelowStickyHeader(document.getElementById(sectionId), "smooth");
  };

  return (
    <section
      aria-label="Módulo Secretaria — Gestão Discente e Inclusão"
      className="max-w-6xl mx-auto px-4 sm:px-6 py-4 space-y-5"
    >
      {/* Cabeçalho do Módulo */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold font-['Source_Serif_4'] flex items-center gap-2">
            <Users size={24} aria-hidden />
            Secretaria Escolar — Cadastro Discente e Acessibilidade
          </h1>
          <p className="text-xs sm:text-sm opacity-80">
            Cadastre e acompanhe os estudantes: ficha, contatos, inclusão, laudos, matrícula e responsáveis.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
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
              Novo Cadastro de Aluno
            </button>
          )}
        </div>
      </div>

      {/* Alerta de feedback */}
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
          {/* Filtros de Pesquisa */}
          <div className={cardClass(highContrast)}>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                loadStudents();
              }}
              className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end"
            >
              <div className="lg:col-span-2">
                <label htmlFor="sec-search" className="block text-xs font-semibold mb-1">
                  Buscar por nome, nome social, CPF ou matrícula
                </label>
                <div className="flex gap-2">
                  <input
                    id="sec-search"
                    name="sec_search"
                    type="text"
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                    placeholder="Ex.: ALU-2026 ou Clara..."
                    className={cls}
                  />
                  <button
                    type="submit"
                    aria-label="Pesquisar alunos"
                    className="px-3.5 min-h-[44px] rounded-lg bg-[#1B4F8A] text-white hover:bg-[#143B66] flex items-center justify-center"
                  >
                    <Search size={17} aria-hidden />
                  </button>
                </div>
              </div>

              <div>
                <label htmlFor="sec-filter-class" className="block text-xs font-semibold mb-1">
                  Turma Atual
                </label>
                <select
                  id="sec-filter-class"
                  name="sec_filter_class"
                  value={filterClassroom}
                  onChange={(e) => setFilterClassroom(e.target.value)}
                  className={cls}
                >
                  <option value="">Todas as turmas</option>
                  {catalog?.classrooms.map((c) => (
                    <option key={c.classroom_id} value={c.classroom_id}>
                      {formatClassroomOptionPtBr(c)}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="sec-filter-dis" className="block text-xs font-semibold mb-1">
                  Deficiência
                </label>
                <select
                  id="sec-filter-dis"
                  name="sec_filter_dis"
                  value={filterDisability}
                  onChange={(e) => setFilterDisability(e.target.value)}
                  className={cls}
                >
                  <option value="">Todas</option>
                  {(Object.keys(DISABILITY_LABELS) as DisabilityCategory[]).map((cat) => (
                    <option key={cat} value={cat}>
                      {DISABILITY_LABELS[cat]}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="sec-filter-acc" className="block text-xs font-semibold mb-1">
                  Acessibilidade
                </label>
                <select
                  id="sec-filter-acc"
                  name="sec_filter_acc"
                  value={filterAccess}
                  onChange={(e) => setFilterAccess(e.target.value)}
                  className={cls}
                >
                  <option value="">Todos</option>
                  {(Object.keys(ACCESSIBILITY_LABELS) as AccessibilityResourceType[]).map((a) => (
                    <option key={a} value={a}>
                      {ACCESSIBILITY_LABELS[a]}
                    </option>
                  ))}
                </select>
              </div>
            </form>

            <div className="mt-3 pt-3 border-t border-slate-200/80 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-semibold opacity-85" role="status" aria-live="polite">
                {loading
                  ? "Consultando registros..."
                  : `Exibindo ${students.length} ${students.length === 1 ? "estudante" : "estudantes"}`}
              </span>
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

          {/* Lista de Alunos */}
          {loading ? (
            <div className={cardClass(highContrast)}>Carregando registros da Secretaria...</div>
          ) : students.length === 0 ? (
            <div className={cardClass(highContrast)}>
              Nenhum estudante encontrado com os filtros aplicados.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {students.map((st) => (
                <article key={st.student_id} className={cardClass(highContrast)}>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="inline-block text-[11px] tabular-nums font-bold px-2 py-0.5 rounded bg-blue-100 text-blue-900 mb-1">
                        Matrícula: {st.registration}
                      </span>
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-base font-bold">{st.name}</h2>
                        <DisabilityPictograms
                          disabilities={st.disabilities}
                          studentName={st.name}
                          highContrast={highContrast}
                        />
                      </div>
                      {st.social_name && (
                        <p className="text-xs opacity-80">Nome social: {st.social_name}</p>
                      )}
                    </div>
                    <span
                      className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${
                        st.active ? "bg-emerald-100 text-emerald-900" : "bg-slate-200 text-slate-700"
                      }`}
                    >
                      {st.active ? "Ativo" : "Inativo"}
                    </span>
                  </div>

                  <div className="mt-2.5 text-xs space-y-1.5 opacity-90">
                    <p>
                      <strong>Turma atual:</strong>{" "}
                      {st.current_enrollment
                        ? formatClassroomOptionPtBr(st.current_enrollment)
                        : "Sem enturmação ativa"}
                    </p>
                    <p>
                      <strong>CPF:</strong> {st.cpf ? formatCpfMask(st.cpf) : "Não informado"} ·{" "}
                      <strong>Tipo sanguíneo:</strong> {st.blood_type ? formatBloodTypePtBr(st.blood_type) : "—"}
                    </p>
                    <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <span className="inline-flex items-center gap-1">
                        <Phone size={12} aria-hidden />
                        <strong>Telefone:</strong>{" "}
                        {st.phone ? formatPhoneBrMask(st.phone) : "Não informado"}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Mail size={12} aria-hidden />
                        <strong>E-mail:</strong> {st.email || "Não informado"}
                      </span>
                    </p>
                    {st.emergency_contact && st.emergency_contact.name && (
                      <p className="inline-flex flex-wrap items-center gap-1 text-slate-700 bg-slate-50 border border-slate-200 rounded px-2 py-1">
                        <PhoneCall size={13} aria-hidden />
                        <strong>Emergência:</strong> {st.emergency_contact.name} (
                        {formatEmergencyRelationshipPtBr(st.emergency_contact.relationship)}) ·{" "}
                        {formatPhoneBrMask(st.emergency_contact.phone)}
                      </p>
                    )}
                    {st.disabilities.length > 0 && (
                      <p>
                        <strong>Deficiência(s):</strong>{" "}
                        {st.disabilities
                          .map((d) => DISABILITY_LABELS[d.category] || d.category)
                          .join(", ")}
                      </p>
                    )}
                    {st.accessibility_resources.length > 0 && (
                      <p>
                        <strong>Acessibilidade:</strong>{" "}
                        {st.accessibility_resources
                          .map((a) => ACCESSIBILITY_LABELS[a.resource_type] || a.resource_type)
                          .join(", ")}
                      </p>
                    )}
                    {st.has_food_allergy && (
                      <p className="text-amber-700 font-semibold">
                        Alergia/intolerância: {st.food_allergy_details}
                      </p>
                    )}
                    {st.medical_reports.length > 0 && (
                      <p className="text-blue-800 font-semibold">
                        {st.medical_reports.length} laudo(s)/atestado(s) anexado(s)
                      </p>
                    )}
                  </div>

                  <div className="mt-4 pt-3 border-t border-slate-200 flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleOpenEdit(st.student_id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 min-h-[40px] rounded-lg bg-[#1B4F8A] text-white text-xs font-semibold hover:bg-[#143B66]"
                    >
                      <Edit size={14} aria-hidden />
                      Editar Dossiê
                    </button>
                    <button
                      type="button"
                      aria-expanded={quickEnrollId === st.student_id}
                      aria-controls={`quick-enroll-panel-${st.student_id}`}
                      onClick={() => {
                        if (quickEnrollId === st.student_id) {
                          setQuickEnrollId(null);
                        } else {
                          setQuickEnrollId(st.student_id);
                          setQuickEnrollClassroomId(
                            st.current_enrollment?.classroom_id
                              ? String(st.current_enrollment.classroom_id)
                              : String(catalog?.classrooms[0]?.classroom_id || "")
                          );
                        }
                      }}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 min-h-[40px] rounded-lg bg-blue-50 text-[#1B4F8A] border border-blue-200 text-xs font-semibold hover:bg-blue-100"
                    >
                      <GraduationCap size={14} aria-hidden />
                      Enturmação Rápida
                    </button>
                    <button
                      type="button"
                      onClick={() => setStudentPendingDelete(st)}
                      className="sm:ml-auto inline-flex items-center gap-1.5 px-3 py-1.5 min-h-[40px] rounded-lg bg-red-50 text-red-800 border border-red-200 text-xs font-semibold hover:bg-red-100"
                    >
                      <Trash2 size={14} aria-hidden />
                      Excluir
                    </button>
                  </div>

                  {quickEnrollId === st.student_id && (
                    <div
                      id={`quick-enroll-panel-${st.student_id}`}
                      className="mt-3 p-3 rounded-lg border border-blue-200 bg-blue-50/70 space-y-2"
                    >
                      <label
                        htmlFor={`quick-enroll-${st.student_id}`}
                        className="block text-xs font-semibold text-blue-950"
                      >
                        Selecionar nova série/turma/turno (mantém matrícula {st.registration}):
                      </label>
                      <div className="flex flex-wrap gap-2">
                        <select
                          id={`quick-enroll-${st.student_id}`}
                          name={`quick_enroll_${st.student_id}`}
                          value={quickEnrollClassroomId}
                          onChange={(e) => setQuickEnrollClassroomId(e.target.value)}
                          className={`${cls} flex-1 min-w-[180px]`}
                        >
                          <option value="">Escolha a turma...</option>
                          {catalog?.classrooms.map((c) => (
                            <option key={c.classroom_id} value={c.classroom_id}>
                              {formatClassroomOptionPtBr(c)}
                            </option>
                          ))}
                        </select>
                        <button
                          type="button"
                          disabled={quickEnrollSaving}
                          onClick={() => handleQuickEnrollSubmit(st)}
                          className="px-3.5 py-2 min-h-[44px] rounded-lg bg-[#1B4F8A] text-white text-xs font-semibold hover:bg-[#143B66] disabled:opacity-60"
                        >
                          {quickEnrollSaving ? "Enturmando..." : "Confirmar Turma"}
                        </button>
                        <button
                          type="button"
                          onClick={() => setQuickEnrollId(null)}
                          className="px-3.5 py-2 min-h-[44px] rounded-lg border border-slate-300 bg-white text-[#1A2332] text-xs font-semibold hover:bg-slate-50"
                        >
                          Cancelar
                        </button>
                      </div>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </>
      ) : (
        /* Formulário Completo de Secretaria com Navegação Rápida por Seções (FE-24) */
        <form onSubmit={handleSubmit} noValidate className="space-y-5">
          <div className={cardClass(highContrast)}>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
              <h2 className="text-base font-bold">
                {editingId
                  ? `Editar Dossiê do Estudante (${editingRegistration})`
                  : "Novo Cadastro Completo de Estudante"}
              </h2>
              <span className="text-xs opacity-75">Campos marcados com * são obrigatórios</span>
            </div>
            <nav aria-label="Navegação rápida entre seções do cadastro discente" className="flex flex-wrap gap-1.5">
              {SECRETARIA_SECTIONS.map((sec) => {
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

          {/* Bloco 1: Identificação, Contatos, Matrícula Vitalícia e Enturmação */}
          <fieldset id="sec-bloco-1" className={`${cardClass(highContrast)} scroll-mt-36`}>
            <legend className="px-2 text-sm font-bold tracking-tight">
              1. Identificação do Estudante, Contatos e Enturmação Atual
            </legend>

            <div className="mt-2 mb-4 p-3 rounded-lg bg-blue-50 border border-blue-200 text-xs text-blue-950 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <GraduationCap size={16} aria-hidden />
                <span>
                  <strong>Matrícula vitalícia do aluno:</strong>{" "}
                  {editingId ? (
                    <code className="font-mono font-bold">{editingRegistration}</code>
                  ) : (
                    "Será gerada automaticamente no formato ALU-AAAA-NNNNNN (acompanha toda a vida escolar)."
                  )}
                </span>
                {form.disabilities.length > 0 && (
                  <DisabilityPictograms
                    disabilities={form.disabilities}
                    studentName={form.name || undefined}
                    highContrast={highContrast}
                    showInlineLegend
                  />
                )}
              </div>
              <label htmlFor="st-active" className="inline-flex items-center gap-2 font-semibold cursor-pointer">
                <input
                  id="st-active"
                  name="active"
                  type="checkbox"
                  checked={form.active ?? true}
                  onChange={(e) => setForm({ ...form, active: e.target.checked })}
                  className="w-4 h-4 accent-[#1B4F8A]"
                />
                Cadastro Ativo
              </label>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              <div>
                <label htmlFor="st-name" className="block text-xs font-semibold mb-1">
                  Nome Completo *
                </label>
                <input
                  id="st-name"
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
                <label htmlFor="st-social-name" className="block text-xs font-semibold mb-1">
                  Nome Social (opcional)
                </label>
                <input
                  id="st-social-name"
                  name="social_name"
                  type="text"
                  autoComplete="off"
                  value={form.social_name ?? ""}
                  onChange={(e) => setForm({ ...form, social_name: e.target.value })}
                  className={fieldCls("social_name")}
                />
              </div>

              <div>
                <label htmlFor="st-cpf" className="block text-xs font-semibold mb-1">
                  CPF *
                </label>
                <input
                  id="st-cpf"
                  name="cpf"
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  maxLength={14}
                  value={form.cpf}
                  onChange={(e) => setForm({ ...form, cpf: formatCpfMask(e.target.value) })}
                  placeholder="Ex.: 000.000.000-00"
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
                <label htmlFor="st-phone" className="block text-xs font-semibold mb-1">
                  Telefone *
                </label>
                <input
                  id="st-phone"
                  name="phone"
                  type="tel"
                  inputMode="tel"
                  autoComplete="tel"
                  maxLength={15}
                  value={form.phone ?? ""}
                  onChange={(e) => setForm({ ...form, phone: formatPhoneBrMask(e.target.value) })}
                  placeholder="Ex.: (88) 99999-0000"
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
                <label htmlFor="st-email" className="block text-xs font-semibold mb-1">
                  E-mail *
                </label>
                <input
                  id="st-email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  value={form.email ?? ""}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  placeholder="Ex.: estudante@email.com"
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
                <label htmlFor="st-birth" className="block text-xs font-semibold mb-1">
                  Data de Nascimento *
                </label>
                <input
                  id="st-birth"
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
                <label htmlFor="st-nationality" className="block text-xs font-semibold mb-1">
                  Nacionalidade *
                </label>
                <input
                  id="st-nationality"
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
                <label htmlFor="st-birthplace" className="block text-xs font-semibold mb-1">
                  Naturalidade *
                </label>
                <input
                  id="st-birthplace"
                  name="birthplace"
                  type="text"
                  autoComplete="off"
                  value={form.birthplace}
                  onChange={(e) => setForm({ ...form, birthplace: e.target.value })}
                  placeholder="Ex.: Juazeiro do Norte - CE"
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
                <label htmlFor="st-classroom" className="block text-xs font-semibold mb-1">
                  Série, Turma e Turno Atual
                </label>
                <select
                  id="st-classroom"
                  name="classroom_id"
                  value={form.classroom_id ?? ""}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      classroom_id: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                  className={cls}
                >
                  <option value="">Definir posteriormente</option>
                  {catalog?.classrooms.map((c) => (
                    <option key={c.classroom_id} value={c.classroom_id}>
                      {formatClassroomOptionPtBr(c)}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </fieldset>

          {/* Bloco 2: Contato de Emergência (FE-23) */}
          <fieldset id="sec-bloco-2" className={`${cardClass(highContrast)} scroll-mt-36`}>
            <legend className="px-2 text-sm font-bold tracking-tight">
              2. Contato de Emergência
            </legend>
            <p className="text-xs opacity-80 mb-3">
              Pessoa de referência a ser acionada imediatamente em caso de urgência escolar ou de saúde.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label htmlFor="st-emg-name" className="block text-xs font-semibold mb-1">
                  Nome do Contato de Emergência *
                </label>
                <input
                  id="st-emg-name"
                  name="emergency_contact_name"
                  type="text"
                  autoComplete="off"
                  value={form.emergency_contact?.name ?? ""}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      emergency_contact: {
                        name: e.target.value,
                        phone: form.emergency_contact?.phone ?? "",
                        relationship: form.emergency_contact?.relationship ?? "",
                      },
                    })
                  }
                  placeholder="Ex.: Maria das Graças"
                  aria-invalid={Boolean(fieldErrors["emergency_contact.name"])}
                  aria-describedby={
                    fieldErrors["emergency_contact.name"]
                      ? errId("emergency_contact.name")
                      : undefined
                  }
                  className={fieldCls("emergency_contact.name")}
                  required
                />
                {fieldErrors["emergency_contact.name"] && (
                  <p
                    id={errId("emergency_contact.name")}
                    className="mt-1 text-[11px] text-red-700 font-medium"
                  >
                    {fieldErrors["emergency_contact.name"]}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="st-emg-phone" className="block text-xs font-semibold mb-1">
                  Telefone de Emergência *
                </label>
                <input
                  id="st-emg-phone"
                  name="emergency_contact_phone"
                  type="tel"
                  inputMode="tel"
                  autoComplete="off"
                  maxLength={15}
                  value={form.emergency_contact?.phone ?? ""}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      emergency_contact: {
                        name: form.emergency_contact?.name ?? "",
                        phone: formatPhoneBrMask(e.target.value),
                        relationship: form.emergency_contact?.relationship ?? "",
                      },
                    })
                  }
                  placeholder="Ex.: (88) 99999-0000"
                  aria-invalid={Boolean(fieldErrors["emergency_contact.phone"])}
                  aria-describedby={
                    fieldErrors["emergency_contact.phone"]
                      ? errId("emergency_contact.phone")
                      : undefined
                  }
                  className={fieldCls("emergency_contact.phone")}
                  required
                />
                {fieldErrors["emergency_contact.phone"] && (
                  <p
                    id={errId("emergency_contact.phone")}
                    className="mt-1 text-[11px] text-red-700 font-medium"
                  >
                    {fieldErrors["emergency_contact.phone"]}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="st-emg-rel" className="block text-xs font-semibold mb-1">
                  Parentesco *
                </label>
                <select
                  id="st-emg-rel"
                  name="emergency_contact_relationship"
                  value={form.emergency_contact?.relationship ?? ""}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      emergency_contact: {
                        name: form.emergency_contact?.name ?? "",
                        phone: form.emergency_contact?.phone ?? "",
                        relationship: e.target.value,
                      },
                    })
                  }
                  aria-invalid={Boolean(fieldErrors["emergency_contact.relationship"])}
                  aria-describedby={
                    fieldErrors["emergency_contact.relationship"]
                      ? errId("emergency_contact.relationship")
                      : undefined
                  }
                  className={fieldCls("emergency_contact.relationship")}
                  required
                >
                  <option value="" disabled>
                    Selecione…
                  </option>
                  {emergencyRelationshipOptions.map((rel) => (
                    <option key={rel} value={rel}>
                      {EMERGENCY_RELATIONSHIP_LABELS[rel] || formatEmergencyRelationshipPtBr(rel)}
                    </option>
                  ))}
                </select>
                {fieldErrors["emergency_contact.relationship"] && (
                  <p
                    id={errId("emergency_contact.relationship")}
                    className="mt-1 text-[11px] text-red-700 font-medium"
                  >
                    {fieldErrors["emergency_contact.relationship"]}
                  </p>
                )}
              </div>

              {form.emergency_contact?.relationship === "OUTRO" && (
                <div className="sm:col-span-3">
                  <label htmlFor="st-emg-rel-other" className="block text-xs font-semibold mb-1">
                    Especificar Parentesco *
                  </label>
                  <input
                    id="st-emg-rel-other"
                    name="emergency_contact_relationship_other"
                    type="text"
                    value={emergencyRelOther}
                    onChange={(e) => setEmergencyRelOther(e.target.value)}
                    placeholder="Ex.: Madrinha, Vizinho autorizado, Primo..."
                    aria-invalid={Boolean(fieldErrors["emergency_contact.relationship_other"])}
                    aria-describedby={
                      fieldErrors["emergency_contact.relationship_other"]
                        ? errId("emergency_contact.relationship_other")
                        : undefined
                    }
                    className={fieldCls("emergency_contact.relationship_other")}
                    required
                  />
                  {fieldErrors["emergency_contact.relationship_other"] && (
                    <p
                      id={errId("emergency_contact.relationship_other")}
                      className="mt-1 text-[11px] text-red-700 font-medium"
                    >
                      {fieldErrors["emergency_contact.relationship_other"]}
                    </p>
                  )}
                </div>
              )}
            </div>
          </fieldset>

          {/* Bloco 3: Saúde, Alergias e Necessidades de Aprendizagem */}
          <fieldset id="sec-bloco-3" className={`${cardClass(highContrast)} scroll-mt-36`}>
            <legend className="px-2 text-sm font-bold tracking-tight">
              3. Saúde, Alergias Alimentares e Aprendizagem
            </legend>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mt-2">
              <div>
                <label htmlFor="st-blood" className="block text-xs font-semibold mb-1">
                  Tipo Sanguíneo *
                </label>
                <select
                  id="st-blood"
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

              <fieldset className="sm:col-span-2 space-y-2 border-0 p-0 m-0">
                <legend className="block text-xs font-semibold mb-1">
                  Alguma alergia ou intolerância alimentar?
                </legend>
                <div className="flex items-center gap-4">
                  <label htmlFor="st-allergy-no" className="inline-flex items-center gap-2 text-sm cursor-pointer">
                    <input
                      id="st-allergy-no"
                      type="radio"
                      name="st_allergy"
                      checked={!form.has_food_allergy}
                      onChange={() =>
                        setForm({ ...form, has_food_allergy: false, food_allergy_details: "" })
                      }
                    />
                    Não
                  </label>
                  <label htmlFor="st-allergy-yes" className="inline-flex items-center gap-2 text-sm cursor-pointer">
                    <input
                      id="st-allergy-yes"
                      type="radio"
                      name="st_allergy"
                      checked={form.has_food_allergy}
                      onChange={() => setForm({ ...form, has_food_allergy: true })}
                    />
                    Sim
                  </label>
                </div>
                {form.has_food_allergy && (
                  <div>
                    <label htmlFor="st-allergy-details" className="block text-xs font-semibold mb-1">
                      Se sim, especificar qual alergia ou intolerância *
                    </label>
                    <input
                      id="st-allergy-details"
                      name="food_allergy_details"
                      type="text"
                      value={form.food_allergy_details ?? ""}
                      onChange={(e) =>
                        setForm({ ...form, food_allergy_details: e.target.value })
                      }
                      placeholder="Ex.: Intolerância à lactose, alergia a amendoim..."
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
            </div>

            <fieldset className="mt-4 pt-4 border-t border-slate-200 space-y-3 border-x-0 border-b-0 p-0 m-0">
              <legend className="block text-xs font-semibold pt-2">
                Necessidades específicas de aprendizagem?
              </legend>
              <div className="flex items-center gap-4">
                <label htmlFor="st-learning-no" className="inline-flex items-center gap-2 text-sm cursor-pointer">
                  <input
                    id="st-learning-no"
                    type="radio"
                    name="st_learning"
                    checked={!form.has_learning_need}
                    onChange={() =>
                      setForm({
                        ...form,
                        has_learning_need: false,
                        learning_needs: [],
                        learning_need_other: "",
                      })
                    }
                  />
                  Não
                </label>
                <label htmlFor="st-learning-yes" className="inline-flex items-center gap-2 text-sm cursor-pointer">
                  <input
                    id="st-learning-yes"
                    type="radio"
                    name="st_learning"
                    checked={form.has_learning_need}
                    onChange={() => setForm({ ...form, has_learning_need: true })}
                  />
                  Sim
                </label>
              </div>

              {form.has_learning_need && (
                <div className="space-y-3">
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                    {Object.entries(LEARNING_NEED_LABELS).map(([code, lbl]) => (
                      <label
                        key={code}
                        htmlFor={`st-ln-${code}`}
                        className="flex items-center gap-2 p-2 rounded border border-slate-200 text-xs sm:text-sm cursor-pointer"
                      >
                        <input
                          id={`st-ln-${code}`}
                          name={`learning_need_${code}`}
                          type="checkbox"
                          checked={form.learning_needs.includes(code)}
                          onChange={(e) => handleToggleLearningNeed(code, e.target.checked)}
                          className="w-4 h-4 accent-[#1B4F8A]"
                        />
                        <span>{lbl}</span>
                      </label>
                    ))}
                  </div>
                  {fieldErrors.learning_needs && (
                    <p id={errId("learning_needs")} className="text-[11px] text-red-700 font-medium">
                      {fieldErrors.learning_needs}
                    </p>
                  )}
                  <div>
                    <label htmlFor="st-learning-other" className="block text-xs font-semibold mb-1">
                      Outras especificações de aprendizagem (opcional ou se marcou Outras)
                    </label>
                    <input
                      id="st-learning-other"
                      name="learning_need_other"
                      type="text"
                      value={form.learning_need_other ?? ""}
                      onChange={(e) =>
                        setForm({ ...form, learning_need_other: e.target.value })
                      }
                      placeholder="Especifique outras necessidades de aprendizagem"
                      className={cls}
                    />
                  </div>
                </div>
              )}
            </fieldset>
          </fieldset>

          {/* Blocos 4, 5 e 6: Deficiência, Locomoção e Acessibilidade */}
          <InclusiveProfileBlock
            idPrefix="sec-student"
            sectionIds={["sec-bloco-4", "sec-bloco-5", "sec-bloco-6"]}
            sectionNumbers={[4, 5, 6]}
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

          {/* Bloco 7: Laudo Médico */}
          <MedicalReportManagerBlock
            idPrefix="sec-student"
            sectionId="sec-bloco-7"
            sectionNumber={7}
            ownerKind="secretaria/students"
            ownerId={editingId}
            existingReports={existingReports}
            pendingUpload={pendingUpload}
            highContrast={highContrast}
            onSelectPendingUpload={setPendingUpload}
            onUploadImmediate={async (up) => {
              if (!editingId) return;
              const created = await tracesApi.uploadStudentMedicalReport(editingId, up);
              setExistingReports((prev) => [created, ...prev]);
            }}
            onDeleteExisting={async (rid) => {
              if (!editingId) return;
              await tracesApi.deleteStudentMedicalReport(editingId, rid);
              setExistingReports((prev) => prev.filter((r) => r.report_id !== rid));
            }}
          />

          {/* Bloco 8: Endereço */}
          <AddressFormBlock
            idPrefix="sec-student"
            sectionId="sec-bloco-8"
            sectionNumber={8}
            address={form.address}
            states={catalog?.states || []}
            highContrast={highContrast}
            fieldErrors={fieldErrors}
            onChange={(address) => setForm({ ...form, address })}
          />

          {/* Bloco 9: Filiação e Responsáveis */}
          <fieldset id="sec-bloco-9" className={`${cardClass(highContrast)} scroll-mt-36`}>
            <legend className="px-2 text-sm font-bold tracking-tight">
              9. Filiação e Responsáveis (Legal e Financeiro)
            </legend>
            <fieldset
              id="sec-legal-choice"
              className="mt-2 mb-3 border-0 p-0"
              aria-describedby={fieldErrors["guardian.legal_choice"] ? errId("guardian.legal_choice") : undefined}
            >
              <legend className="text-xs font-semibold mb-1.5">O responsável legal é: *</legend>
              <div className="flex flex-wrap gap-2">
                {(
                  [
                    ["MAE", "A mãe"],
                    ["PAI", "O pai"],
                    ["OUTRO", "Outra pessoa"],
                  ] as const
                ).map(([value, label]) => (
                  <label
                    key={value}
                    className={`inline-flex items-center gap-2 min-h-[44px] px-3 rounded-lg border cursor-pointer text-sm ${
                      legalChoice === value ? "border-[#1B4F8A] bg-[#EAF1FA] font-semibold" : "border-slate-300"
                    }`}
                  >
                    <input
                      id={`sec-legal-choice-${value}`}
                      type="radio"
                      name="legal_choice"
                      value={value}
                      checked={legalChoice === value}
                      onChange={() => {
                        setLegalChoice(value);
                        setFieldErrors((prev) => {
                          const { ["guardian.legal_choice"]: _resolvido, ...rest } = prev;
                          return rest;
                        });
                      }}
                    />
                    {label}
                  </label>
                ))}
              </div>
              {legalChoice === "MAE" || legalChoice === "PAI" ? (
                <p className="mt-1.5 text-xs text-slate-600">
                  Os dados {legalChoice === "MAE" ? "da mãe" : "do pai"} serão usados como responsável legal; o CPF
                  passa a ser obrigatório.
                </p>
              ) : null}
              {fieldErrors["guardian.legal_choice"] && (
                <p id={errId("guardian.legal_choice")} className="mt-1 text-[11px] text-red-700 font-medium">
                  {fieldErrors["guardian.legal_choice"]}
                </p>
              )}
            </fieldset>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-2">
              {form.guardians
                .filter((g) => g.role !== "RESPONSAVEL_LEGAL" || legalChoice === "OUTRO" || legalChoice === "")
                .map((g) => {
                const isLegalRequired =
                  g.role === legalChoice ||
                  (g.role === "RESPONSAVEL_LEGAL" && legalChoice !== "MAE" && legalChoice !== "PAI");
                const showsCpf =
                  g.role === "RESPONSAVEL_LEGAL" || g.role === "RESPONSAVEL_FINANCEIRO" || g.role === legalChoice;
                const hasAnyData = Boolean(
                  g.name.trim() ||
                    (g.cpf && g.cpf.trim()) ||
                    (g.phone && g.phone.trim()) ||
                    (g.email && g.email.trim())
                );
                const reqFields = isLegalRequired || hasAnyData;
                const cpfRequired = showsCpf && reqFields;
                const gErr = (f: string) => fieldErrors[`guardian.${g.role}.${f}`];
                const gErrId = (f: string) => errId(`guardian.${g.role}.${f}`);
                return (
                  <div key={g.role} className="p-3.5 rounded-lg border border-slate-200 space-y-2.5">
                    <h3 className="text-sm font-bold">
                      {GUARDIAN_ROLE_LABELS[g.role]}{" "}
                      {isLegalRequired ? "*" : "(informe se aplicável)"}
                      {g.role === legalChoice ? " — responsável legal" : ""}
                    </h3>

                    <div>
                      <label
                        htmlFor={`g-name-${g.role}`}
                        className="block text-xs font-semibold mb-1"
                      >
                        Nome completo {reqFields ? "*" : ""}
                      </label>
                      <input
                        id={`g-name-${g.role}`}
                        name={`g_name_${g.role}`}
                        type="text"
                        autoComplete="off"
                        value={g.name}
                        onChange={(e) => handleGuardianChange(g.role, { name: e.target.value })}
                        aria-invalid={Boolean(gErr("name"))}
                        aria-describedby={gErr("name") ? gErrId("name") : undefined}
                        className={inputClass(highContrast, Boolean(gErr("name")))}
                        required={reqFields}
                      />
                      {gErr("name") && (
                        <p id={gErrId("name")} className="mt-1 text-[11px] text-red-700 font-medium">
                          {gErr("name")}
                        </p>
                      )}
                    </div>

                    {showsCpf && (
                      <div>
                        <label
                          htmlFor={`g-cpf-${g.role}`}
                          className="block text-xs font-semibold mb-1"
                        >
                          CPF {cpfRequired ? "*" : "(obrigatório se informado)"}
                        </label>
                        <input
                          id={`g-cpf-${g.role}`}
                          name={`g_cpf_${g.role}`}
                          type="text"
                          inputMode="numeric"
                          autoComplete="off"
                          maxLength={14}
                          placeholder="Ex.: 000.000.000-00"
                          value={g.cpf ?? ""}
                          onChange={(e) =>
                            handleGuardianChange(g.role, { cpf: formatCpfMask(e.target.value) })
                          }
                          aria-invalid={Boolean(gErr("cpf"))}
                          aria-describedby={gErr("cpf") ? gErrId("cpf") : undefined}
                          className={inputClass(highContrast, Boolean(gErr("cpf")))}
                          required={cpfRequired}
                        />
                        {gErr("cpf") && (
                          <p id={gErrId("cpf")} className="mt-1 text-[11px] text-red-700 font-medium">
                            {gErr("cpf")}
                          </p>
                        )}
                      </div>
                    )}

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      <div>
                        <label
                          htmlFor={`g-phone-${g.role}`}
                          className="block text-xs font-semibold mb-1"
                        >
                          Telefone {reqFields ? "*" : ""}
                        </label>
                        <input
                          id={`g-phone-${g.role}`}
                          name={`g_phone_${g.role}`}
                          type="tel"
                          inputMode="tel"
                          autoComplete="off"
                          maxLength={15}
                          placeholder="Ex.: (88) 99999-0000"
                          value={g.phone ?? ""}
                          onChange={(e) =>
                            handleGuardianChange(g.role, {
                              phone: formatPhoneBrMask(e.target.value),
                            })
                          }
                          aria-invalid={Boolean(gErr("phone"))}
                          aria-describedby={gErr("phone") ? gErrId("phone") : undefined}
                          className={inputClass(highContrast, Boolean(gErr("phone")))}
                          required={reqFields}
                        />
                        {gErr("phone") && (
                          <p id={gErrId("phone")} className="mt-1 text-[11px] text-red-700 font-medium">
                            {gErr("phone")}
                          </p>
                        )}
                      </div>

                      <div>
                        <label
                          htmlFor={`g-email-${g.role}`}
                          className="block text-xs font-semibold mb-1"
                        >
                          E-mail {reqFields ? "*" : ""}
                        </label>
                        <input
                          id={`g-email-${g.role}`}
                          name={`g_email_${g.role}`}
                          type="email"
                          autoComplete="off"
                          placeholder="Ex.: responsavel@email.com"
                          value={g.email ?? ""}
                          onChange={(e) => handleGuardianChange(g.role, { email: e.target.value })}
                          aria-invalid={Boolean(gErr("email"))}
                          aria-describedby={gErr("email") ? gErrId("email") : undefined}
                          className={inputClass(highContrast, Boolean(gErr("email")))}
                          required={reqFields}
                        />
                        {gErr("email") && (
                          <p id={gErrId("email")} className="mt-1 text-[11px] text-red-700 font-medium">
                            {gErr("email")}
                          </p>
                        )}
                      </div>
                    </div>

                    <label
                      htmlFor={`g-has-dis-${g.role}`}
                      className="inline-flex items-center gap-2 text-xs sm:text-sm font-medium cursor-pointer"
                    >
                      <input
                        id={`g-has-dis-${g.role}`}
                        name={`g_has_dis_${g.role}`}
                        type="checkbox"
                        checked={g.has_disability}
                        onChange={(e) =>
                          handleGuardianChange(g.role, {
                            has_disability: e.target.checked,
                            disability_details: e.target.checked ? g.disability_details : "",
                          })
                        }
                        className="w-4 h-4 accent-[#1B4F8A]"
                      />
                      Possui deficiência?
                    </label>

                    {g.has_disability && (
                      <div>
                        <label
                          htmlFor={`g-dis-${g.role}`}
                          className="block text-xs font-semibold mb-1"
                        >
                          Se sim, qual deficiência? *
                        </label>
                        <input
                          id={`g-dis-${g.role}`}
                          name={`g_dis_${g.role}`}
                          type="text"
                          value={g.disability_details ?? ""}
                          onChange={(e) =>
                            handleGuardianChange(g.role, { disability_details: e.target.value })
                          }
                          aria-invalid={Boolean(gErr("disability_details"))}
                          aria-describedby={
                            gErr("disability_details") ? gErrId("disability_details") : undefined
                          }
                          className={inputClass(highContrast, Boolean(gErr("disability_details")))}
                          required
                        />
                        {gErr("disability_details") && (
                          <p
                            id={gErrId("disability_details")}
                            className="mt-1 text-[11px] text-red-700 font-medium"
                          >
                            {gErr("disability_details")}
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </fieldset>

          {/* Ações finais do formulário (w-full no mobile — FE-28) */}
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
              <FilePlus2 size={17} aria-hidden />
              {saving
                ? "Salvando..."
                : editingId
                ? "Salvar Alterações do Aluno"
                : "Cadastrar Aluno e Gerar Matrícula"}
            </button>
          </div>
        </form>
      )}

      <ConfirmDialog
        open={Boolean(studentPendingDelete)}
        title="Excluir cadastro de estudante"
        description={
          studentPendingDelete
            ? `Confirmar exclusão do cadastro de "${studentPendingDelete.name}" (${studentPendingDelete.registration})?`
            : ""
        }
        confirmLabel="Excluir estudante"
        cancelLabel="Cancelar"
        destructive
        onConfirm={handleConfirmDeleteStudent}
        onCancel={() => setStudentPendingDelete(null)}
      />
    </section>
  );
}
