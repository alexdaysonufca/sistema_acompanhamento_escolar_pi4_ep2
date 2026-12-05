import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Calendar,
  CheckCircle,
  Edit,
  Mail,
  Phone,
  Plus,
  RotateCcw,
  Search,
  PhoneCall,
  ShieldAlert,
  Sparkles,
  Trash2,
  UserPlus,
  Users,
} from "lucide-react";
import { ValidatedForm } from "../shared/ValidatedForm";
import { tracesApi } from "../../services/api";
import {
  AEEAvailabilitySlot,
  AEEAvailabilitySlotPayload,
  AEECatalog,
  AEEProfessionalSchedule,
  AEEProfessionalSchedulePayload,
  AEEServiceRequestType,
  AEEStatus,
  AEEStudentItem,
  AEEStudentSchedule,
  AEEStudentSchedulePayload,
  AEESupportCategory,
  AEESupportType,
  AEESupportTypePayload,
  AccessibilityResourceEntry,
  DisabilityEntry,
  MobilityAidEntry,
  Shift,
  Weekday,
} from "../../types/api";
import { ConfirmDialog } from "../shared/ConfirmDialog";
import { DisabilityPictograms } from "../shared/DisabilityPictograms";
import {
  InclusiveProfileBlock,
  MedicalReportManagerBlock,
  cardClass,
  inputClass,
} from "../shared/InstitutionalFormBlocks";
import {
  AEE_STATUS_LABELS,
  DISABILITY_LABELS,
  EMPLOYEE_ROLE_LABELS,
  LEARNING_NEED_LABELS,
  SERVICE_REQUEST_LABELS,
  SHIFT_LABELS,
  SUPPORT_CATEGORY_LABELS,
  WEEKDAY_LABELS,
} from "../shared/formatLabels";
import {
  formatClassroomLabelPtBr,
  formatDatePtBr,
  formatEmergencyRelationshipPtBr,
  formatPhoneBrMask,
} from "../shared/formatters";
import { AEEInteractionPanel } from "./AEEInteractionPanel";
import { AEEPedagogicalTabs } from "./AEEPedagogicalTabs";

export type AEEMainTab = "ALUNOS" | "EQUIPE_AGENDA" | "ATENDIMENTOS" | "PEI" | "CHAMADOS";

const AUDIENCE_LABELS: Record<string, string> = {
  TODOS: "Todos (Docentes, Pais e Estudantes)",
  DOCENTES: "Somente Docentes",
  PAIS_ESTUDANTES: "Somente Pais e Estudantes",
};

function getTodayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

type ConfirmDeleteState =
  | { kind: "enrollment"; id: number; label: string }
  | { kind: "profSched"; id: number; label: string }
  | { kind: "stuSched"; id: number; label: string }
  | { kind: "support"; id: number; label: string }
  | { kind: "slot"; id: number; label: string }
  | null;

/** IA-08: seção recolhível (padrão de "accordion": botão com aria-expanded controlando o painel). */
function AgendaSection({
  id,
  title,
  description,
  open,
  onToggle,
  highContrast,
  children,
}: {
  id: string;
  title: string;
  description: string;
  open: boolean;
  onToggle: () => void;
  highContrast: boolean;
  children: React.ReactNode;
}) {
  return (
    <section className={`rounded-xl border ${highContrast ? "border-yellow-400" : "border-slate-200 bg-white"}`}>
      <h2>
        <button
          type="button"
          id={`agenda-${id}-botao`}
          aria-expanded={open}
          aria-controls={`agenda-${id}-painel`}
          onClick={onToggle}
          className="w-full min-h-[44px] flex items-center justify-between gap-3 px-4 py-3 text-left focus:outline-none focus:ring-2 focus:ring-[#0F4C5C] rounded-xl"
        >
          <span>
            <span className="block text-sm font-bold">{title}</span>
            <span className="block text-xs opacity-80 font-normal">{description}</span>
          </span>
          <span aria-hidden className="text-lg">{open ? "−" : "+"}</span>
        </button>
      </h2>
      {open && (
        <div id={`agenda-${id}-painel`} role="region" aria-labelledby={`agenda-${id}-botao`} className="px-2 pb-2">
          {children}
        </div>
      )}
    </section>
  );
}

export function AEEScreen({
  highContrast,
  initialTab,
}: {
  highContrast: boolean;
  initialTab?: AEEMainTab;
}) {
  const [tab, setTab] = useState<AEEMainTab>(initialTab || "ALUNOS");
  const [openAgendaSection, setOpenAgendaSection] = useState<"escalas" | "horarios" | "tipos" | null>("escalas");
  const [catalog, setCatalog] = useState<AEECatalog | null>(null);
  const [aeeStudents, setAeeStudents] = useState<AEEStudentItem[]>([]);
  const [profSchedules, setProfSchedules] = useState<AEEProfessionalSchedule[]>([]);
  const [studentSchedules, setStudentSchedules] = useState<AEEStudentSchedule[]>([]);
  const [supportTypes, setSupportTypes] = useState<AEESupportType[]>([]);
  const [slots, setSlots] = useState<AEEAvailabilitySlot[]>([]);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );
  const [pendingDelete, setPendingDelete] = useState<ConfirmDeleteState>(null);

  // Filtros Alunos AEE
  const [searchQ, setSearchQ] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [filterDisability, setFilterDisability] = useState("");

  // Formulário Matrícula no AEE (mediante consulta por nome ou matrícula)
  const [enrollQuery, setEnrollQuery] = useState("");
  const [enrollSearching, setEnrollSearching] = useState(false);
  const [enrollSearched, setEnrollSearched] = useState(false);
  const [enrollCandidates, setEnrollCandidates] = useState<
    {
      student_id: number;
      name: string;
      registration: string;
      classroom: string;
      disabilities: DisabilityEntry[];
    }[]
  >([]);
  const [enrollSelectedStudent, setEnrollSelectedStudent] = useState<{
    student_id: number;
    name: string;
    registration: string;
    classroom: string;
    disabilities: DisabilityEntry[];
  } | null>(null);
  const [enrollForm, setEnrollForm] = useState({
    student_id: 0,
    responsible_employee_id: "" as string | number,
    weekly_frequency: 2,
    status: "ATIVO" as AEEStatus,
    notes: "",
  });

  // Ficha Inclusiva Selecionada para Edição Sincronizada c/ Secretaria
  const [selectedStudent, setSelectedStudent] = useState<AEEStudentItem | null>(null);
  const [syncDisabilities, setSyncDisabilities] = useState<DisabilityEntry[]>([]);
  const [syncMobility, setSyncMobility] = useState<MobilityAidEntry[]>([]);
  const [syncAccessibility, setSyncAccessibility] = useState<AccessibilityResourceEntry[]>([]);
  const [syncHasLearningNeed, setSyncHasLearningNeed] = useState(false);
  const [syncLearningNeeds, setSyncLearningNeeds] = useState<string[]>([]);
  const [syncLearningOther, setSyncLearningOther] = useState("");

  // Controle de inclusão de alunos fora do AEE na Aba 2 (FE-30)
  const [includeNonAeeInSched, setIncludeNonAeeInSched] = useState(false);

  // Estados de edição na Aba 2 (FE-30)
  const [editingProfSchedId, setEditingProfSchedId] = useState<number | null>(null);
  const [editingStuSchedId, setEditingStuSchedId] = useState<number | null>(null);
  const [editingSupportId, setEditingSupportId] = useState<number | null>(null);
  const [editingSlotId, setEditingSlotId] = useState<number | null>(null);

  // Forms Equipe / Horários / Suportes / Slots
  const [profSchedForm, setProfSchedForm] = useState<AEEProfessionalSchedulePayload>({
    employee_id: 1,
    role_in_aee: "Professor(a) de AEE / SRM",
    weekday: "SEGUNDA",
    shift: "TARDE",
    start_time: "13:30",
    end_time: "17:30",
    location: "Sala de Recursos Multifuncionais",
    notes: "",
  });

  const [stuSchedForm, setStuSchedForm] = useState<AEEStudentSchedulePayload>({
    student_id: 0,
    employee_id: 1,
    support_type_id: null,
    weekday: "QUARTA",
    start_time: "14:00",
    end_time: "15:00",
    room: "SRM 01",
  });

  const [supForm, setSupForm] = useState<AEESupportTypePayload>({
    name: "",
    category: "SALA_RECURSOS",
    description: "",
  });

  const [slotForm, setSlotForm] = useState<AEEAvailabilitySlotPayload>({
    employee_id: 1,
    service_type: "INTERPRETE_LIBRAS",
    slot_date: getTodayIso(),
    start_time: "09:00",
    end_time: "10:00",
    target_audience: "TODOS",
    notes: "",
  });

  useEffect(() => {
    if (initialTab && initialTab !== tab) {
      setTab(initialTab);
    }
  }, [initialTab]);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [cat, studentsList, pScheds, sScheds, sTypes, slotList] = await Promise.all([
        tracesApi.getAEECatalog(),
        tracesApi.listAEEStudents({
          q: searchQ || undefined,
          status: filterStatus || undefined,
          disability_category: filterDisability || undefined,
        }),
        tracesApi.listAEEProfessionalSchedules(),
        tracesApi.listAEEStudentSchedules(),
        tracesApi.listAEESupportTypes(),
        tracesApi.listAEESlots(false).catch(() => []),
      ]);
      setCatalog(cat);
      setAeeStudents(studentsList);
      setProfSchedules(pScheds);
      setStudentSchedules(sScheds);
      setSupportTypes(sTypes);
      setSlots(slotList);

      // Prioriza aluno já vinculado ao AEE em vez de aluno fora do AEE (FE-30)
      const firstAeeStuId =
        studentsList[0]?.student_id || cat.students[0]?.student_id || 0;
      const firstProfId = cat.professionals[0]?.employee_id || 0;
      setEnrollForm((prev) => ({
        ...prev,
        responsible_employee_id:
          prev.responsible_employee_id !== ""
            ? prev.responsible_employee_id
            : firstProfId || "",
      }));
      setProfSchedForm((prev) => ({
        ...prev,
        employee_id: prev.employee_id || firstProfId,
      }));
      setStuSchedForm((prev) => ({
        ...prev,
        student_id: prev.student_id || firstAeeStuId,
        employee_id: prev.employee_id || firstProfId,
        support_type_id: prev.support_type_id ?? (sTypes[0]?.support_type_id || null),
      }));
      setSlotForm((prev) => ({
        ...prev,
        employee_id: prev.employee_id || firstProfId,
      }));
    } catch (err: any) {
      setFeedback({
        type: "error",
        text: err?.message || "Erro ao carregar dados do módulo AEE.",
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const refreshStudentsOnly = async (overrides?: {
    q?: string;
    status?: string;
    disability?: string;
  }) => {
    const qVal = overrides?.q !== undefined ? overrides.q : searchQ;
    const stVal = overrides?.status !== undefined ? overrides.status : filterStatus;
    const disVal = overrides?.disability !== undefined ? overrides.disability : filterDisability;
    const list = await tracesApi.listAEEStudents({
      q: qVal.trim() || undefined,
      status: stVal || undefined,
      disability_category: disVal || undefined,
    });
    setAeeStudents(list);
    if (selectedStudent) {
      const fresh = await tracesApi.getAEEStudent(selectedStudent.student_id);
      setSelectedStudent(fresh);
    }
  };

  const handleSelectStudentDossier = async (studentId: number) => {
    setBusy(true);
    try {
      const full = await tracesApi.getAEEStudent(studentId);
      setSelectedStudent(full);
      setSyncDisabilities(full.disabilities || []);
      setSyncMobility(full.mobility_aids || []);
      setSyncAccessibility(full.accessibility_resources || []);
      setSyncHasLearningNeed(Boolean(full.has_learning_need));
      setSyncLearningNeeds(full.learning_needs || []);
      setSyncLearningOther(full.learning_need_other || "");
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao carregar ficha do estudante." });
    } finally {
      setBusy(false);
    }
  };

  const handleLookupEnrollStudents = async (rawQuery: string = enrollQuery) => {
    const q = rawQuery.trim();
    if (!q) {
      setEnrollCandidates([]);
      setEnrollSearched(false);
      return;
    }
    setEnrollSearching(true);
    setEnrollSearched(true);
    try {
      const remote = await tracesApi.listSecretariaStudents({ q, active: true });
      setEnrollCandidates(
        remote.map((s) => ({
          student_id: s.student_id,
          name: s.name,
          registration: s.registration,
          classroom: formatClassroomLabelPtBr(s.current_enrollment?.label || "Sem enturmação"),
          disabilities: s.disabilities || [],
        }))
      );
    } catch {
      const norm = q.toLowerCase();
      const localMatches = (catalog?.students || [])
        .filter(
          (s) =>
            s.name.toLowerCase().includes(norm) ||
            s.registration.toLowerCase().includes(norm)
        )
        .map((s) => ({ ...s, classroom: formatClassroomLabelPtBr(s.classroom) }));
      setEnrollCandidates(localMatches);
    } finally {
      setEnrollSearching(false);
    }
  };

  const handleEnrollStudent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!enrollSelectedStudent || enrollForm.student_id <= 0) {
      setFeedback({
        type: "error",
        text: "Consulte e selecione um estudante por nome ou matrícula antes de cadastrar no AEE.",
      });
      return;
    }
    setBusy(true);
    setFeedback(null);
    try {
      await tracesApi.enrollAEEStudent({
        student_id: Number(enrollForm.student_id),
        responsible_employee_id: enrollForm.responsible_employee_id
          ? Number(enrollForm.responsible_employee_id)
          : null,
        weekly_frequency: Number(enrollForm.weekly_frequency),
        status: enrollForm.status,
        notes: enrollForm.notes || null,
      });
      setEnrollForm((prev) => ({ ...prev, student_id: 0, notes: "" }));
      setEnrollSelectedStudent(null);
      setEnrollQuery("");
      setEnrollCandidates([]);
      setEnrollSearched(false);
      setFeedback({
        type: "success",
        text: "Estudante vinculado ao Atendimento Educacional Especializado!",
      });
      await refreshStudentsOnly();
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao matricular aluno no AEE." });
    } finally {
      setBusy(false);
    }
  };

  const handleSaveDisabilitySync = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedStudent) return;
    setBusy(true);
    setFeedback(null);
    try {
      const updated = await tracesApi.syncAEEDisabilityProfile(selectedStudent.student_id, {
        disabilities: syncDisabilities,
        mobility_aids: syncMobility,
        accessibility_resources: syncAccessibility,
        has_learning_need: syncHasLearningNeed,
        learning_needs: syncHasLearningNeed ? syncLearningNeeds : [],
        learning_need_other: syncHasLearningNeed ? syncLearningOther || null : null,
      });
      setSelectedStudent(updated);
      setFeedback({
        type: "success",
        text: `Perfil de deficiência e acessibilidade de ${updated.name} sincronizado imediatamente com a Secretaria!`,
      });
      await refreshStudentsOnly();
    } catch (err: any) {
      setFeedback({
        type: "error",
        text: err?.message || "Erro ao sincronizar perfil de deficiência.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!pendingDelete) return;
    const item = pendingDelete;
    setPendingDelete(null);
    setBusy(true);
    setFeedback(null);
    try {
      if (item.kind === "enrollment") {
        await tracesApi.removeAEEStudentEnrollment(item.id);
        if (selectedStudent?.student_id === item.id) setSelectedStudent(null);
        setFeedback({ type: "success", text: `Vínculo de ${item.label} no AEE removido.` });
        await refreshStudentsOnly();
      } else if (item.kind === "profSched") {
        await tracesApi.deleteAEEProfessionalSchedule(item.id);
        if (editingProfSchedId === item.id) setEditingProfSchedId(null);
        setFeedback({ type: "success", text: `Escala profissional removida.` });
        await loadAll();
      } else if (item.kind === "stuSched") {
        await tracesApi.deleteAEEStudentSchedule(item.id);
        if (editingStuSchedId === item.id) setEditingStuSchedId(null);
        setFeedback({ type: "success", text: `Horário do estudante removido.` });
        await loadAll();
      } else if (item.kind === "support") {
        await tracesApi.deleteAEESupportType(item.id);
        if (editingSupportId === item.id) setEditingSupportId(null);
        setFeedback({ type: "success", text: `Tipo de suporte "${item.label}" removido.` });
        await loadAll();
      } else if (item.kind === "slot") {
        await tracesApi.deleteAEESlot(item.id);
        if (editingSlotId === item.id) setEditingSlotId(null);
        setFeedback({ type: "success", text: `Horário disponibilizado removido.` });
        await loadAll();
      }
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao excluir registro." });
    } finally {
      setBusy(false);
    }
  };

  const handleSaveProfSched = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      if (editingProfSchedId) {
        await tracesApi.updateAEEProfessionalSchedule(editingProfSchedId, profSchedForm);
        setEditingProfSchedId(null);
        setFeedback({ type: "success", text: "Escala de profissional AEE atualizada!" });
      } else {
        await tracesApi.createAEEProfessionalSchedule(profSchedForm);
        setFeedback({ type: "success", text: "Escala de profissional do AEE cadastrada!" });
      }
      await loadAll();
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao salvar escala." });
    } finally {
      setBusy(false);
    }
  };

  const handleSaveStudentSched = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      if (editingStuSchedId) {
        await tracesApi.updateAEEStudentSchedule(editingStuSchedId, stuSchedForm);
        setEditingStuSchedId(null);
        setFeedback({ type: "success", text: "Horário de atendimento do estudante atualizado!" });
      } else {
        await tracesApi.createAEEStudentSchedule(stuSchedForm);
        setFeedback({ type: "success", text: "Horário de atendimento do aluno cadastrado!" });
      }
      await loadAll();
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao salvar horário do aluno." });
    } finally {
      setBusy(false);
    }
  };

  const handleSaveSupportType = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      if (editingSupportId) {
        await tracesApi.updateAEESupportType(editingSupportId, supForm);
        setEditingSupportId(null);
        setFeedback({ type: "success", text: "Tipo de suporte / atividade atualizado!" });
      } else {
        await tracesApi.createAEESupportType(supForm);
        setFeedback({ type: "success", text: "Tipo de suporte / atividade cadastrado no AEE!" });
      }
      setSupForm({ name: "", category: "SALA_RECURSOS", description: "" });
      await loadAll();
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao salvar tipo de suporte." });
    } finally {
      setBusy(false);
    }
  };

  const handleSaveSlot = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      if (editingSlotId) {
        await tracesApi.updateAEESlot(editingSlotId, slotForm);
        setEditingSlotId(null);
        setFeedback({ type: "success", text: "Horário disponibilizado atualizado!" });
      } else {
        await tracesApi.createAEESlot(slotForm);
        setFeedback({
          type: "success",
          text: "Horário disponibilizado para chamados (reuniões, atendimentos ou intérprete de Libras)!",
        });
      }
      await loadAll();
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao salvar horário disponível." });
    } finally {
      setBusy(false);
    }
  };

  const cls = inputClass(highContrast);

  const schedStudentOptions =
    !includeNonAeeInSched && aeeStudents.length > 0
      ? aeeStudents.map((s) => ({
          student_id: s.student_id,
          name: s.name,
          classroom: formatClassroomLabelPtBr(s.current_enrollment?.label || ""),
        }))
      : (catalog?.students || []).map((s) => ({
          student_id: s.student_id,
          name: s.name,
          classroom: formatClassroomLabelPtBr(s.classroom),
        }));

  const hasStudentFilters = Boolean(searchQ.trim() || filterStatus || filterDisability);

  const handleClearStudentFilters = () => {
    setSearchQ("");
    setFilterStatus("");
    setFilterDisability("");
    void refreshStudentsOnly({ q: "", status: "", disability: "" });
  };

  // IA-02: um único nível de navegação — os destinos ficam só no cabeçalho, com os mesmos rótulos;
  // aqui, o título da seção e um subtítulo com a tarefa (IA-03)
  const aeeSections: Record<AEEMainTab, { title: string; task: string }> = {
    ALUNOS: { title: "Estudantes", task: "Inclua estudantes no atendimento e acompanhe a ficha de inclusão de cada um." },
    EQUIPE_AGENDA: { title: "Equipe e Agenda", task: "Organize as escalas da equipe, os horários dos estudantes e os tipos de apoio." },
    ATENDIMENTOS: { title: "Atendimentos", task: "Registre os atendimentos realizados e consulte os relatórios por período." },
    PEI: { title: "PEI", task: "Elabore o Plano Educacional Individualizado e o relatório anual de cada estudante." },
    CHAMADOS: { title: "Chamados", task: "Responda aos pedidos de famílias e docentes e publique horários disponíveis." },
  };
  const section = aeeSections[tab];

  return (
    <section
      aria-label="Módulo Atendimento Educacional Especializado (AEE)"
      className="max-w-6xl mx-auto w-full px-4 sm:px-6 py-6 space-y-5"
    >
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-[#0F4C5C] flex items-center gap-1.5">
          <Sparkles size={14} aria-hidden /> Atendimento Educacional Especializado
        </p>
        <h1 className="text-2xl sm:text-3xl font-bold font-['Source_Serif_4'] mt-1">{section.title}</h1>
        <p className="text-xs sm:text-sm opacity-80 mt-1">{section.task}</p>
      </div>

      {feedback && (
        <div
          role={feedback.type === "error" ? "alert" : "status"}
          aria-live="polite"
          className={`p-3.5 rounded-xl border text-sm font-medium flex items-center gap-2 ${
            feedback.type === "success"
              ? "bg-emerald-50 border-emerald-400 text-emerald-950"
              : "bg-red-50 border-red-400 text-red-900"
          }`}
        >
          {feedback.type === "success" ? (
            <CheckCircle size={18} aria-hidden />
          ) : (
            <AlertTriangle size={18} aria-hidden />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {loading || !catalog ? (
        <div className={cardClass(highContrast)}>Carregando ambiente AEE...</div>
      ) : (
        <>
          {/* ABA 1: ESTUDANTES AEE E SINCRONIA COM A SECRETARIA */}
          {tab === "ALUNOS" && (
            <div className="space-y-5">
              <ValidatedForm onValidSubmit={handleEnrollStudent} className={cardClass(highContrast)}>
                <h2 className="text-sm font-bold mb-3 flex items-center gap-2">
                  <UserPlus size={16} aria-hidden /> Cadastrar / Vincular Estudante no AEE
                </h2>

                {/* 1. Consulta obrigatória por Nome ou Matrícula */}
                <div className="mb-3 space-y-2">
                  <label htmlFor="aee-enr-lookup" className="block text-xs font-semibold">
                    1. Consultar Estudante na Secretaria por Nome ou Matrícula *
                  </label>
                  <div className="flex flex-col sm:flex-row gap-2">
                    <div className="relative flex-1">
                      <Search size={15} className="absolute left-3 top-3.5 text-slate-400" aria-hidden />
                      <input
                        id="aee-enr-lookup"
                        name="aee_enroll_lookup"
                        type="search"
                        value={enrollQuery}
                        onChange={(e) => {
                          const val = e.target.value;
                          setEnrollQuery(val);
                          if (!val.trim()) {
                            setEnrollCandidates([]);
                            setEnrollSearched(false);
                          }
                        }}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") {
                            e.preventDefault();
                            void handleLookupEnrollStudents();
                          }
                        }}
                        placeholder="Digite o nome completo ou matrícula (ex.: ALU-2026-000001)"
                        className={`${cls} pl-9`}
                      />
                    </div>
                    <button
                      type="button"
                      disabled={enrollSearching || !enrollQuery.trim()}
                      onClick={() => void handleLookupEnrollStudents()}
                      className="px-4 py-2.5 min-h-[44px] rounded-lg bg-[#1B4F8A] text-white text-xs font-bold hover:bg-[#143B66] disabled:opacity-50"
                    >
                      {enrollSearching ? "Buscando..." : "Buscar Aluno"}
                    </button>
                  </div>

                  {enrollSearched && !enrollSearching && enrollCandidates.length === 0 && (
                    <p className="text-xs text-amber-800 font-semibold bg-amber-50 border border-amber-300 rounded-lg px-3 py-2">
                      Nenhum estudante ativo encontrado na Secretaria para &ldquo;{enrollQuery}&rdquo;.
                    </p>
                  )}

                  {enrollCandidates.length > 0 && (
                    <ul
                      aria-label="Resultados da consulta por nome ou matrícula"
                      className="space-y-1.5 max-h-48 overflow-y-auto p-2 rounded-lg border border-slate-200 bg-slate-50"
                    >
                      {enrollCandidates.map((cand) => {
                        const alreadyInAee = aeeStudents.some(
                          (s) => s.student_id === cand.student_id
                        );
                        const isSelected = enrollSelectedStudent?.student_id === cand.student_id;
                        return (
                          <li
                            key={cand.student_id}
                            className={`flex flex-wrap items-center justify-between gap-2 p-2 rounded-lg border text-xs ${
                              isSelected
                                ? "bg-teal-50 border-[#0F4C5C]"
                                : "bg-white border-slate-200"
                            }`}
                          >
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="tabular-nums font-bold text-[#0F4C5C]">
                                {cand.registration}
                              </span>
                              <span className="font-bold">{cand.name}</span>
                              <DisabilityPictograms
                                disabilities={cand.disabilities}
                                studentName={cand.name}
                                highContrast={highContrast}
                              />
                              <span className="opacity-75">({cand.classroom})</span>
                            </div>
                            {alreadyInAee ? (
                              <span className="px-2.5 py-1 rounded-full bg-slate-200 text-slate-700 font-bold">
                                Já vinculado no AEE
                              </span>
                            ) : (
                              <button
                                type="button"
                                onClick={() => {
                                  setEnrollSelectedStudent(cand);
                                  setEnrollForm((prev) => ({
                                    ...prev,
                                    student_id: cand.student_id,
                                  }));
                                }}
                                className={`px-3 py-1.5 min-h-[36px] rounded-lg font-bold ${
                                  isSelected
                                    ? "bg-[#047857] text-white"
                                    : "bg-[#0F4C5C] text-white hover:bg-[#0B3B48]"
                                }`}
                              >
                                {isSelected ? "Selecionado" : "Selecionar"}
                              </button>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  )}

                  {enrollSelectedStudent && (
                    <div className="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-lg bg-teal-50 border border-[#0F4C5C] text-xs text-[#1A2332]">
                      <div className="flex flex-wrap items-center gap-2">
                        <strong>Estudante selecionado:</strong>
                        <span>{enrollSelectedStudent.name}</span>
                        <span className="tabular-nums font-bold text-[#0F4C5C]">
                          · Matrícula {enrollSelectedStudent.registration}
                        </span>
                        <span>({enrollSelectedStudent.classroom})</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setEnrollSelectedStudent(null);
                          setEnrollForm((prev) => ({ ...prev, student_id: 0 }));
                        }}
                        className="font-bold text-red-700 hover:underline"
                      >
                        Limpar seleção
                      </button>
                    </div>
                  )}
                </div>

                {/* 2. Parâmetros do vínculo no AEE */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  <div>
                    <label htmlFor="aee-enr-prof" className="block text-xs font-semibold mb-1">
                      Profissional Responsável
                    </label>
                    <select
                      id="aee-enr-prof"
                      name="aee_enroll_prof"
                      value={enrollForm.responsible_employee_id}
                      onChange={(e) =>
                        setEnrollForm({ ...enrollForm, responsible_employee_id: e.target.value })
                      }
                      className={cls}
                    >
                      <option value="">Sem definição prévia</option>
                      {catalog.professionals.map((p) => (
                        <option key={p.employee_id} value={p.employee_id}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="aee-enr-freq" className="block text-xs font-semibold mb-1">
                      Frequência Semanal
                    </label>
                    <select
                      id="aee-enr-freq"
                      name="aee_enroll_freq"
                      value={enrollForm.weekly_frequency}
                      onChange={(e) =>
                        setEnrollForm({ ...enrollForm, weekly_frequency: Number(e.target.value) })
                      }
                      className={cls}
                    >
                      {[1, 2, 3, 4, 5].map((n) => (
                        <option key={n} value={n}>
                          {n}x na semana
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="aee-enr-status" className="block text-xs font-semibold mb-1">
                      Status no AEE
                    </label>
                    <select
                      id="aee-enr-status"
                      name="aee_enroll_status"
                      value={enrollForm.status}
                      onChange={(e) =>
                        setEnrollForm({ ...enrollForm, status: e.target.value as AEEStatus })
                      }
                      className={cls}
                    >
                      {Object.entries(AEE_STATUS_LABELS).map(([k, lbl]) => (
                        <option key={k} value={k}>
                          {lbl}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="flex items-end">
                    <button
                      type="submit"
                      disabled={busy || !enrollSelectedStudent}
                      className="w-full px-4 py-2.5 min-h-[44px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48] disabled:opacity-50"
                    >
                      Cadastrar no AEE
                    </button>
                  </div>
                </div>
              </ValidatedForm>

              <div className={cardClass(highContrast)}>
                <div className="grid grid-cols-1 md:grid-cols-5 gap-3 mb-3 items-end">
                  <div className="md:col-span-2">
                    <label htmlFor="aee-list-search" className="block text-xs font-semibold mb-1">
                      Buscar estudante no AEE
                    </label>
                    <div className="relative">
                      <Search size={15} className="absolute left-3 top-3.5 text-slate-400" aria-hidden />
                      <input
                        id="aee-list-search"
                        name="aee_list_search"
                        type="search"
                        value={searchQ}
                        onChange={(e) => setSearchQ(e.target.value)}
                        placeholder="Nome ou matrícula..."
                        className={`${cls} pl-9`}
                      />
                    </div>
                  </div>
                  <div>
                    <label htmlFor="aee-list-status" className="block text-xs font-semibold mb-1">
                      Status AEE
                    </label>
                    <select
                      id="aee-list-status"
                      name="aee_list_status"
                      value={filterStatus}
                      onChange={(e) => setFilterStatus(e.target.value)}
                      className={cls}
                    >
                      <option value="">Todos os status</option>
                      {Object.entries(AEE_STATUS_LABELS).map(([k, lbl]) => (
                        <option key={k} value={k}>
                          {lbl}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="aee-list-dis" className="block text-xs font-semibold mb-1">
                      Condição de Deficiência
                    </label>
                    <select
                      id="aee-list-dis"
                      name="aee_list_dis"
                      value={filterDisability}
                      onChange={(e) => setFilterDisability(e.target.value)}
                      className={cls}
                    >
                      <option value="">Todas deficiências</option>
                      {catalog.disability_categories.map((d) => (
                        <option key={d.code} value={d.code}>
                          {DISABILITY_LABELS[d.code] || d.code}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => void refreshStudentsOnly()}
                      className="flex-1 px-4 py-2 min-h-[44px] rounded-lg bg-[#1B4F8A] text-white text-xs font-bold hover:bg-[#143B66]"
                    >
                      Consultar
                    </button>
                    {hasStudentFilters && (
                      <button
                        type="button"
                        onClick={handleClearStudentFilters}
                        aria-label="Limpar filtros de estudantes AEE"
                        className="px-3 py-2 min-h-[44px] rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50"
                      >
                        <RotateCcw size={14} aria-hidden />
                      </button>
                    )}
                  </div>
                </div>

                {aeeStudents.length === 0 ? (
                  <p className="text-xs opacity-80 py-3">
                    Nenhum estudante vinculado ao AEE encontrado com os filtros atuais.
                  </p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {aeeStudents.map((st) => (
                      <article
                        key={st.student_id}
                        className="p-4 rounded-xl border border-slate-200 space-y-2"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <span className="text-[11px] tabular-nums font-bold text-[#0F4C5C]">
                              {st.registration}
                            </span>
                            <div className="flex flex-wrap items-center gap-2">
                              <h3 className="text-base font-bold">{st.name}</h3>
                              <DisabilityPictograms
                                disabilities={st.disabilities}
                                studentName={st.name}
                                highContrast={highContrast}
                              />
                            </div>
                          </div>
                          <span className="px-2 py-0.5 rounded-full bg-teal-100 text-teal-950 text-[11px] font-bold">
                            {AEE_STATUS_LABELS[st.aee_enrollment?.status || "ATIVO"] ||
                              st.aee_enrollment?.status ||
                              "Ativo no AEE"}
                          </span>
                        </div>
                        <p className="text-xs opacity-85">
                          <strong>Turma:</strong>{" "}
                          {formatClassroomLabelPtBr(st.current_enrollment?.label || "Sem enturmação")}{" "}
                          · <strong>Prof. AEE:</strong>{" "}
                          {st.aee_enrollment?.responsible_aee_name || "Equipe AEE"} ·{" "}
                          <strong>Laudos:</strong> {st.medical_reports?.length || 0}
                        </p>
                        {/* Contatos e Emergência (FE-32) */}
                        <div className="text-xs space-y-1 opacity-90">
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
                            <p className="inline-flex flex-wrap items-center gap-1 text-slate-700 bg-slate-50 border border-slate-200 rounded px-2 py-0.5">
                              <PhoneCall size={12} aria-hidden />
                              <strong>Emergência:</strong> {st.emergency_contact.name} (
                              {formatEmergencyRelationshipPtBr(st.emergency_contact.relationship)}) ·{" "}
                              {formatPhoneBrMask(st.emergency_contact.phone)}
                            </p>
                          )}
                        </div>
                        <div className="flex flex-wrap items-center gap-2 pt-2">
                          <button
                            type="button"
                            onClick={() => void handleSelectStudentDossier(st.student_id)}
                            className="inline-flex items-center gap-1 px-3 py-1.5 min-h-[36px] rounded bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48]"
                          >
                            <Edit size={13} aria-hidden /> Editar Deficiência & Laudos (Secretaria)
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              setPendingDelete({
                                kind: "enrollment",
                                id: st.student_id,
                                label: st.name,
                              })
                            }
                            className="sm:ml-auto inline-flex items-center gap-1 px-3 py-1.5 min-h-[36px] rounded bg-red-100 text-red-800 text-xs font-bold hover:bg-red-200"
                          >
                            <Trash2 size={13} aria-hidden /> Remover do AEE
                          </button>
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </div>

              {selectedStudent && (
                <ValidatedForm onValidSubmit={handleSaveDisabilitySync} className="space-y-4">
                  <div className="p-4 rounded-xl bg-teal-50 border-2 border-[#0F4C5C] text-[#1A2332] flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <strong className="text-sm">
                        Ficha de Inclusão Sincronizada (AEE ↔ Secretaria): {selectedStudent.name} (
                        {selectedStudent.registration})
                      </strong>
                      <DisabilityPictograms
                        disabilities={syncDisabilities}
                        studentName={selectedStudent.name}
                        highContrast={highContrast}
                        showInlineLegend
                      />
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedStudent(null)}
                      className="text-xs font-bold underline"
                    >
                      Fechar ficha
                    </button>
                  </div>

                  <InclusiveProfileBlock
                    idPrefix={`aee-sync-${selectedStudent.student_id}`}
                    disabilities={syncDisabilities}
                    mobilityAids={syncMobility}
                    accessibilityResources={syncAccessibility}
                    highContrast={highContrast}
                    onChangeDisabilities={setSyncDisabilities}
                    onChangeMobility={setSyncMobility}
                    onChangeAccessibility={setSyncAccessibility}
                  />

                  <fieldset className={cardClass(highContrast)}>
                    <legend className="px-2 text-sm font-bold tracking-tight">
                      Necessidades Específicas de Aprendizagem
                    </legend>
                    <label
                      htmlFor={`aee-sync-has-ln-${selectedStudent.student_id}`}
                      className="inline-flex items-center gap-2 text-xs font-bold mt-2 cursor-pointer"
                    >
                      <input
                        id={`aee-sync-has-ln-${selectedStudent.student_id}`}
                        name="sync_has_learning_need"
                        type="checkbox"
                        checked={syncHasLearningNeed}
                        onChange={(e) => setSyncHasLearningNeed(e.target.checked)}
                        className="w-4 h-4 accent-[#0F4C5C]"
                      />
                      Possui necessidade específica de aprendizagem (Dislexia, TDAH, Discalculia etc.)
                    </label>
                    {syncHasLearningNeed && (
                      <div className="mt-3 space-y-2">
                        <div className="flex flex-wrap gap-3">
                          {Object.entries(LEARNING_NEED_LABELS).map(([code, lbl]) => {
                            const checked = syncLearningNeeds.includes(code);
                            const chkId = `aee-sync-ln-${selectedStudent.student_id}-${code}`;
                            return (
                              <label
                                key={code}
                                htmlFor={chkId}
                                className="inline-flex items-center gap-1.5 text-xs font-semibold cursor-pointer"
                              >
                                <input
                                  id={chkId}
                                  name={`sync_ln_${code}`}
                                  type="checkbox"
                                  checked={checked}
                                  onChange={(e) =>
                                    setSyncLearningNeeds(
                                      e.target.checked
                                        ? [...syncLearningNeeds, code]
                                        : syncLearningNeeds.filter((c) => c !== code)
                                    )
                                  }
                                />
                                {lbl}
                              </label>
                            );
                          })}
                        </div>
                        <div>
                          <label
                            htmlFor={`aee-sync-ln-other-${selectedStudent.student_id}`}
                            className="block text-xs font-semibold mb-1"
                          >
                            Outras observações de aprendizagem
                          </label>
                          <input
                            id={`aee-sync-ln-other-${selectedStudent.student_id}`}
                            name="sync_learning_other"
                            type="text"
                            value={syncLearningOther}
                            onChange={(e) => setSyncLearningOther(e.target.value)}
                            placeholder="Observações / especificar outra necessidade de aprendizagem"
                            className={cls}
                          />
                        </div>
                      </div>
                    )}
                  </fieldset>

                  <MedicalReportManagerBlock
                    idPrefix={`aee-med-${selectedStudent.student_id}`}
                    ownerKind="aee/students"
                    ownerId={selectedStudent.student_id}
                    existingReports={selectedStudent.medical_reports || []}
                    pendingUpload={null}
                    highContrast={highContrast}
                    onSelectPendingUpload={() => {}}
                    onUploadImmediate={async (up) => {
                      await tracesApi.uploadAEEMedicalReport(selectedStudent.student_id, up);
                      await handleSelectStudentDossier(selectedStudent.student_id);
                      await refreshStudentsOnly();
                      setFeedback({
                        type: "success",
                        text: "Laudo médico anexado via AEE e sincronizado com a Secretaria!",
                      });
                    }}
                    onDeleteExisting={async (rid) => {
                      await tracesApi.deleteAEEMedicalReport(selectedStudent.student_id, rid);
                      await handleSelectStudentDossier(selectedStudent.student_id);
                      await refreshStudentsOnly();
                      setFeedback({ type: "success", text: "Laudo médico removido em sincronia." });
                    }}
                  />

                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full sm:w-auto px-5 py-3 min-h-[44px] rounded-xl bg-[#0F4C5C] text-white text-sm font-bold hover:bg-[#0B3B48]"
                  >
                    Salvar Alterações de Deficiência e Sincronizar com Secretaria
                  </button>
                </ValidatedForm>
              )}
            </div>
          )}

          {/* ABA 2: EQUIPE AEE, ESCALAS, HORÁRIOS DOS ALUNOS, TIPOS DE SUPORTE E SLOTS (FE-30 / A11Y-09 / FE-32) */}
          {tab === "EQUIPE_AGENDA" && (
            <div className="space-y-5">
              <div className={cardClass(highContrast)}>
                <h2 className="text-base font-bold mb-3 flex items-center gap-2">
                  <Users size={18} aria-hidden /> Equipe Especializada Lotada no AEE (
                  {catalog.professionals.length})
                </h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                  {catalog.professionals.map((p) => (
                    <div
                      key={p.employee_id}
                      className="p-3 rounded-lg border border-slate-200 text-xs space-y-1"
                    >
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="tabular-nums text-[11px] text-[#0F4C5C] font-bold">
                          {p.registration}
                        </span>
                        {p.is_aee_teacher && (
                          <span className="px-1.5 py-0.5 rounded bg-teal-100 text-teal-900 text-xs font-bold">
                            AEE
                          </span>
                        )}
                        {p.is_multifunctional_room_teacher && (
                          <span className="px-1.5 py-0.5 rounded bg-sky-100 text-sky-900 text-xs font-bold">
                            SRM
                          </span>
                        )}
                      </div>
                      <p className="font-bold text-sm">{p.name}</p>
                      <p className="opacity-85">
                        <strong>Cargo:</strong> {EMPLOYEE_ROLE_LABELS[p.role] || p.role}
                      </p>
                      <p className="opacity-85 flex flex-wrap items-center gap-x-2 gap-y-0.5">
                        {p.phone && (
                          <span className="inline-flex items-center gap-1">
                            <Phone size={11} aria-hidden /> {formatPhoneBrMask(p.phone)}
                          </span>
                        )}
                        {p.email && (
                          <span className="inline-flex items-center gap-1">
                            <Mail size={11} aria-hidden /> {p.email}
                          </span>
                        )}
                      </p>
                    </div>
                  ))}
                </div>
              </div>

              {/* IA-08: uma tarefa por vez — seções recolhíveis, uma aberta de cada vez */}
              <div className="space-y-3">
                <AgendaSection
                  id="escalas"
                  title="Escalas da equipe"
                  description="Dias e horários de cada profissional do AEE."
                  open={openAgendaSection === "escalas"}
                  onToggle={() => setOpenAgendaSection((cur) => (cur === "escalas" ? null : "escalas"))}
                  highContrast={highContrast}
                >
                <ValidatedForm onValidSubmit={handleSaveProfSched} className={cardClass(highContrast)}>
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <h3 className="text-sm font-bold">
                      {editingProfSchedId
                        ? `Editar Escala Profissional #${editingProfSchedId}`
                        : "Nova escala de profissional"}
                    </h3>
                    {editingProfSchedId && (
                      <button
                        type="button"
                        onClick={() => setEditingProfSchedId(null)}
                        className="text-xs font-semibold underline"
                      >
                        Cancelar edição
                      </button>
                    )}
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <div>
                      <label htmlFor="aee-ps-prof" className="block text-xs font-semibold mb-1">
                        Profissional AEE *
                      </label>
                      <select
                        id="aee-ps-prof"
                        name="ps_employee_id"
                        value={profSchedForm.employee_id}
                        onChange={(e) =>
                          setProfSchedForm({ ...profSchedForm, employee_id: Number(e.target.value) })
                        }
                        className={cls}
                      >
                        {catalog.professionals.map((p) => (
                          <option key={p.employee_id} value={p.employee_id}>
                            {p.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="aee-ps-role" className="block text-xs font-semibold mb-1">
                        Função no AEE *
                      </label>
                      <input
                        id="aee-ps-role"
                        name="ps_role_in_aee"
                        type="text"
                        value={profSchedForm.role_in_aee}
                        onChange={(e) =>
                          setProfSchedForm({ ...profSchedForm, role_in_aee: e.target.value })
                        }
                        placeholder="Ex.: Professor(a) de AEE / SRM"
                        className={cls}
                        required
                      />
                    </div>
                    <div>
                      <label htmlFor="aee-ps-day" className="block text-xs font-semibold mb-1">
                        Dia da Semana *
                      </label>
                      <select
                        id="aee-ps-day"
                        name="ps_weekday"
                        value={profSchedForm.weekday}
                        onChange={(e) =>
                          setProfSchedForm({ ...profSchedForm, weekday: e.target.value as Weekday })
                        }
                        className={cls}
                      >
                        {Object.entries(WEEKDAY_LABELS).map(([k, lbl]) => (
                          <option key={k} value={k}>
                            {lbl}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="aee-ps-shift" className="block text-xs font-semibold mb-1">
                        Turno *
                      </label>
                      <select
                        id="aee-ps-shift"
                        name="ps_shift"
                        value={profSchedForm.shift}
                        onChange={(e) =>
                          setProfSchedForm({ ...profSchedForm, shift: e.target.value as Shift })
                        }
                        className={cls}
                      >
                        {Object.entries(SHIFT_LABELS).map(([k, lbl]) => (
                          <option key={k} value={k}>
                            {lbl}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="aee-ps-start" className="block text-xs font-semibold mb-1">
                        Horário de Início *
                      </label>
                      <input
                        id="aee-ps-start"
                        name="ps_start_time"
                        type="time"
                        value={profSchedForm.start_time}
                        onChange={(e) =>
                          setProfSchedForm({ ...profSchedForm, start_time: e.target.value })
                        }
                        className={cls}
                        required
                      />
                    </div>
                    <div>
                      <label htmlFor="aee-ps-end" className="block text-xs font-semibold mb-1">
                        Horário de Término *
                      </label>
                      <input
                        id="aee-ps-end"
                        name="ps_end_time"
                        type="time"
                        value={profSchedForm.end_time}
                        onChange={(e) =>
                          setProfSchedForm({ ...profSchedForm, end_time: e.target.value })
                        }
                        className={cls}
                        required
                      />
                    </div>
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="mt-3 px-4 py-2 min-h-[40px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48]"
                  >
                    {editingProfSchedId ? "Atualizar Escala" : "Adicionar à Escala AEE"}
                  </button>

                  <div className="mt-4 pt-3 border-t border-slate-200">
                    <p className="text-xs font-bold mb-2">
                      Escalas Cadastradas ({profSchedules.length})
                    </p>
                    {profSchedules.length === 0 ? (
                      <p className="text-xs opacity-75">
                        Nenhuma escala profissional cadastrada até o momento.
                      </p>
                    ) : (
                      <ul className="space-y-1.5 text-xs" aria-label="Escalas de profissionais AEE">
                        {profSchedules.map((sc) => (
                          <li
                            key={sc.schedule_id}
                            className="flex flex-wrap items-center justify-between gap-2 p-2.5 bg-slate-50 border border-slate-200 rounded-lg"
                          >
                            <span>
                              <strong>{sc.employee_name}</strong> ({sc.role_in_aee}) ·{" "}
                              {WEEKDAY_LABELS[sc.weekday] || sc.weekday} ·{" "}
                              {SHIFT_LABELS[sc.shift] || sc.shift} ({sc.start_time}–{sc.end_time})
                            </span>
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() => {
                                  setEditingProfSchedId(sc.schedule_id);
                                  setProfSchedForm({
                                    employee_id: sc.employee_id,
                                    role_in_aee: sc.role_in_aee,
                                    weekday: sc.weekday,
                                    shift: sc.shift,
                                    start_time: sc.start_time,
                                    end_time: sc.end_time,
                                    location: sc.location || "",
                                    notes: sc.notes || "",
                                  });
                                }}
                                className="text-[#1B4F8A] font-bold hover:underline"
                              >
                                Editar
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  setPendingDelete({
                                    kind: "profSched",
                                    id: sc.schedule_id,
                                    label: `${sc.employee_name} (${WEEKDAY_LABELS[sc.weekday] || sc.weekday})`,
                                  })
                                }
                                className="text-red-700 font-bold hover:underline"
                              >
                                Excluir
                              </button>
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </ValidatedForm>

                </AgendaSection>
                <AgendaSection
                  id="horarios"
                  title="Horários dos estudantes"
                  description="Quando cada estudante é atendido e por quem."
                  open={openAgendaSection === "horarios"}
                  onToggle={() => setOpenAgendaSection((cur) => (cur === "horarios" ? null : "horarios"))}
                  highContrast={highContrast}
                >
                <ValidatedForm onValidSubmit={handleSaveStudentSched} className={cardClass(highContrast)}>
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <h3 className="text-sm font-bold">
                      {editingStuSchedId
                        ? `Editar Horário de Aluno #${editingStuSchedId}`
                        : "Novo horário de atendimento"}
                    </h3>
                    {editingStuSchedId && (
                      <button
                        type="button"
                        onClick={() => setEditingStuSchedId(null)}
                        className="text-xs font-semibold underline"
                      >
                        Cancelar edição
                      </button>
                    )}
                  </div>
                  <label
                    htmlFor="aee-ss-include-all"
                    className="inline-flex items-center gap-2 text-[11px] font-semibold mb-2.5 cursor-pointer"
                  >
                    <input
                      id="aee-ss-include-all"
                      name="ss_include_all_students"
                      type="checkbox"
                      checked={includeNonAeeInSched}
                      onChange={(e) => setIncludeNonAeeInSched(e.target.checked)}
                      className="w-3.5 h-3.5 accent-[#0F4C5C]"
                    />
                    Incluir estudantes sem vínculo ativo no AEE
                  </label>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <div>
                      <label htmlFor="aee-ss-student" className="block text-xs font-semibold mb-1">
                        Estudante *
                      </label>
                      <select
                        id="aee-ss-student"
                        name="ss_student_id"
                        value={stuSchedForm.student_id}
                        onChange={(e) =>
                          setStuSchedForm({ ...stuSchedForm, student_id: Number(e.target.value) })
                        }
                        className={cls}
                      >
                        {schedStudentOptions.map((st) => (
                          <option key={st.student_id} value={st.student_id}>
                            {st.name}
                            {st.classroom ? ` — ${st.classroom}` : ""}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="aee-ss-prof" className="block text-xs font-semibold mb-1">
                        Profissional Responsável *
                      </label>
                      <select
                        id="aee-ss-prof"
                        name="ss_employee_id"
                        value={stuSchedForm.employee_id}
                        onChange={(e) =>
                          setStuSchedForm({ ...stuSchedForm, employee_id: Number(e.target.value) })
                        }
                        className={cls}
                      >
                        {catalog.professionals.map((p) => (
                          <option key={p.employee_id} value={p.employee_id}>
                            {p.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="aee-ss-support" className="block text-xs font-semibold mb-1">
                        Tipo de Suporte / Atividade
                      </label>
                      <select
                        id="aee-ss-support"
                        name="ss_support_type_id"
                        value={stuSchedForm.support_type_id ?? ""}
                        onChange={(e) =>
                          setStuSchedForm({
                            ...stuSchedForm,
                            support_type_id: e.target.value ? Number(e.target.value) : null,
                          })
                        }
                        className={cls}
                      >
                        <option value="">Atendimento AEE</option>
                        {supportTypes.map((st) => (
                          <option key={st.support_type_id} value={st.support_type_id}>
                            {st.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="aee-ss-day" className="block text-xs font-semibold mb-1">
                        Dia da Semana *
                      </label>
                      <select
                        id="aee-ss-day"
                        name="ss_weekday"
                        value={stuSchedForm.weekday}
                        onChange={(e) =>
                          setStuSchedForm({ ...stuSchedForm, weekday: e.target.value as Weekday })
                        }
                        className={cls}
                      >
                        {Object.entries(WEEKDAY_LABELS).map(([k, lbl]) => (
                          <option key={k} value={k}>
                            {lbl}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="aee-ss-start" className="block text-xs font-semibold mb-1">
                        Horário de Início *
                      </label>
                      <input
                        id="aee-ss-start"
                        name="ss_start_time"
                        type="time"
                        value={stuSchedForm.start_time}
                        onChange={(e) =>
                          setStuSchedForm({ ...stuSchedForm, start_time: e.target.value })
                        }
                        className={cls}
                        required
                      />
                    </div>
                    <div>
                      <label htmlFor="aee-ss-end" className="block text-xs font-semibold mb-1">
                        Horário de Término *
                      </label>
                      <input
                        id="aee-ss-end"
                        name="ss_end_time"
                        type="time"
                        value={stuSchedForm.end_time}
                        onChange={(e) =>
                          setStuSchedForm({ ...stuSchedForm, end_time: e.target.value })
                        }
                        className={cls}
                        required
                      />
                    </div>
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="mt-3 px-4 py-2 min-h-[40px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48]"
                  >
                    {editingStuSchedId ? "Atualizar Horário" : "Salvar Horário do Aluno"}
                  </button>

                  <div className="mt-4 pt-3 border-t border-slate-200">
                    <p className="text-xs font-bold mb-2">
                      Horários de Estudantes Cadastrados ({studentSchedules.length})
                    </p>
                    {studentSchedules.length === 0 ? (
                      <p className="text-xs opacity-75">
                        Nenhum horário semanal de estudante cadastrado ainda.
                      </p>
                    ) : (
                      <ul
                        className="space-y-1.5 text-xs"
                        aria-label="Horários de atendimento de estudantes"
                      >
                        {studentSchedules.map((it) => (
                          <li
                            key={it.item_id}
                            className="flex flex-wrap items-center justify-between gap-2 p-2.5 bg-slate-50 border border-slate-200 rounded-lg"
                          >
                            <span className="flex flex-wrap items-center gap-1.5">
                              <strong>{it.student_name}</strong>
                              <DisabilityPictograms
                                disabilities={it.disabilities}
                                studentName={it.student_name}
                                highContrast={highContrast}
                              />
                              · {WEEKDAY_LABELS[it.weekday] || it.weekday} {it.start_time}–
                              {it.end_time} ({it.employee_name})
                            </span>
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() => {
                                  setEditingStuSchedId(it.item_id);
                                  setStuSchedForm({
                                    student_id: it.student_id,
                                    employee_id: it.employee_id,
                                    support_type_id: it.support_type_id ?? null,
                                    weekday: it.weekday,
                                    start_time: it.start_time,
                                    end_time: it.end_time,
                                    room: it.room || "",
                                  });
                                }}
                                className="text-[#1B4F8A] font-bold hover:underline"
                              >
                                Editar
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  setPendingDelete({
                                    kind: "stuSched",
                                    id: it.item_id,
                                    label: `${it.student_name} (${WEEKDAY_LABELS[it.weekday] || it.weekday})`,
                                  })
                                }
                                className="text-red-700 font-bold hover:underline"
                              >
                                Excluir
                              </button>
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </ValidatedForm>

                </AgendaSection>
                <AgendaSection
                  id="tipos"
                  title="Tipos de apoio"
                  description="Atividades oferecidas pelo AEE (sala de recursos, intérprete, adaptação de material...)."
                  open={openAgendaSection === "tipos"}
                  onToggle={() => setOpenAgendaSection((cur) => (cur === "tipos" ? null : "tipos"))}
                  highContrast={highContrast}
                >
                <ValidatedForm onValidSubmit={handleSaveSupportType} className={cardClass(highContrast)}>
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <h3 className="text-sm font-bold">
                      {editingSupportId
                        ? `Editar Tipo de Suporte #${editingSupportId}`
                        : "Novo tipo de apoio"}
                    </h3>
                    {editingSupportId && (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingSupportId(null);
                          setSupForm({ name: "", category: "SALA_RECURSOS", description: "" });
                        }}
                        className="text-xs font-semibold underline"
                      >
                        Cancelar edição
                      </button>
                    )}
                  </div>
                  <div className="space-y-2.5">
                    <div>
                      <label htmlFor="aee-sup-name" className="block text-xs font-semibold mb-1">
                        Nome do Atendimento ou Suporte *
                      </label>
                      <input
                        id="aee-sup-name"
                        name="sup_name"
                        type="text"
                        value={supForm.name}
                        onChange={(e) => setSupForm({ ...supForm, name: e.target.value })}
                        placeholder="Ex.: Transcrição Braile, Atendimento SRM"
                        className={cls}
                        required
                      />
                    </div>
                    <div>
                      <label htmlFor="aee-sup-cat" className="block text-xs font-semibold mb-1">
                        Categoria do Suporte *
                      </label>
                      <select
                        id="aee-sup-cat"
                        name="sup_category"
                        value={supForm.category}
                        onChange={(e) =>
                          setSupForm({ ...supForm, category: e.target.value as AEESupportCategory })
                        }
                        className={cls}
                      >
                        {Object.entries(SUPPORT_CATEGORY_LABELS).map(([k, lbl]) => (
                          <option key={k} value={k}>
                            {lbl}
                          </option>
                        ))}
                      </select>
                    </div>
                    <button
                      type="submit"
                      disabled={busy}
                      className="inline-flex items-center gap-1 px-4 py-2 min-h-[40px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48]"
                    >
                      <Plus size={14} aria-hidden />
                      {editingSupportId ? "Atualizar Suporte" : "Cadastrar Tipo de Suporte"}
                    </button>

                    <div className="pt-3 border-t border-slate-200">
                      <p className="text-xs font-bold mb-2">
                        Suportes Cadastrados ({supportTypes.length})
                      </p>
                      {supportTypes.length === 0 ? (
                        <p className="text-xs opacity-75">
                          Nenhum tipo de suporte cadastrado ainda.
                        </p>
                      ) : (
                        <ul className="space-y-1.5 text-xs" aria-label="Tipos de suporte AEE">
                          {supportTypes.map((st) => (
                            <li
                              key={st.support_type_id}
                              className="flex flex-wrap items-center justify-between gap-2 p-2.5 bg-slate-50 border border-slate-200 rounded-lg"
                            >
                              <span>
                                <strong>{st.name}</strong> (
                                {SUPPORT_CATEGORY_LABELS[st.category] || st.category})
                              </span>
                              <div className="flex items-center gap-2">
                                <button
                                  type="button"
                                  onClick={() => {
                                    setEditingSupportId(st.support_type_id);
                                    setSupForm({
                                      name: st.name,
                                      category: st.category,
                                      description: st.description || "",
                                    });
                                  }}
                                  className="text-[#1B4F8A] font-bold hover:underline"
                                >
                                  Editar
                                </button>
                                <button
                                  type="button"
                                  onClick={() =>
                                    setPendingDelete({
                                      kind: "support",
                                      id: st.support_type_id,
                                      label: st.name,
                                    })
                                  }
                                  className="text-red-700 font-bold hover:underline"
                                >
                                  Excluir
                                </button>
                              </div>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>
                </ValidatedForm>

                </AgendaSection>
              </div>
            </div>
          )}

          {tab === "ATENDIMENTOS" && (
            <AEEPedagogicalTabs
              mode="sessions"
              highContrast={highContrast}
              catalog={catalog}
              aeeStudents={aeeStudents}
              onFeedback={setFeedback}
            />
          )}

          {tab === "PEI" && (
            <AEEPedagogicalTabs
              mode="pei"
              highContrast={highContrast}
              catalog={catalog}
              aeeStudents={aeeStudents}
              onFeedback={setFeedback}
            />
          )}

          {tab === "CHAMADOS" && (
            <AEEInteractionPanel
              viewerRole="AEE_TEACHER"
              requesterName="Equipe AEE"
              highContrast={highContrast}
              catalog={catalog}
              initialSlots={slots}
              onFeedback={setFeedback}
              slotPublisher={
                // IA-07: publicar horário disponível fica onde os pedidos chegam
                <ValidatedForm onValidSubmit={handleSaveSlot} className={cardClass(highContrast)}>
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <h3 className="text-sm font-bold flex items-center gap-1.5">
                      <Calendar size={15} aria-hidden />
                      {editingSlotId
                        ? `Editar Horário Disponível #${editingSlotId}`
                        : "Publicar horário disponível"}
                    </h3>
                    {editingSlotId && (
                      <button
                        type="button"
                        onClick={() => setEditingSlotId(null)}
                        className="text-xs font-semibold underline"
                      >
                        Cancelar edição
                      </button>
                    )}
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <div>
                      <label htmlFor="aee-sl-prof" className="block text-xs font-semibold mb-1">
                        Profissional AEE *
                      </label>
                      <select
                        id="aee-sl-prof"
                        name="sl_employee_id"
                        value={slotForm.employee_id}
                        onChange={(e) =>
                          setSlotForm({ ...slotForm, employee_id: Number(e.target.value) })
                        }
                        className={cls}
                      >
                        {catalog.professionals.map((p) => (
                          <option key={p.employee_id} value={p.employee_id}>
                            {p.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="aee-sl-service" className="block text-xs font-semibold mb-1">
                        Tipo de Serviço / Chamado *
                      </label>
                      <select
                        id="aee-sl-service"
                        name="sl_service_type"
                        value={slotForm.service_type}
                        onChange={(e) =>
                          setSlotForm({
                            ...slotForm,
                            service_type: e.target.value as AEEServiceRequestType,
                          })
                        }
                        className={cls}
                      >
                        {Object.entries(SERVICE_REQUEST_LABELS).map(([k, lbl]) => (
                          <option key={k} value={k}>
                            {lbl}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="aee-sl-date" className="block text-xs font-semibold mb-1">
                        Data do Horário *
                      </label>
                      <input
                        id="aee-sl-date"
                        name="sl_date"
                        type="date"
                        value={slotForm.slot_date}
                        onChange={(e) => setSlotForm({ ...slotForm, slot_date: e.target.value })}
                        className={cls}
                        required
                      />
                    </div>
                    <div>
                      <label htmlFor="aee-sl-audience" className="block text-xs font-semibold mb-1">
                        Público-Alvo *
                      </label>
                      <select
                        id="aee-sl-audience"
                        name="sl_target_audience"
                        value={slotForm.target_audience || "TODOS"}
                        onChange={(e) =>
                          setSlotForm({
                            ...slotForm,
                            target_audience: e.target.value as
                              | "TODOS"
                              | "DOCENTES"
                              | "PAIS_ESTUDANTES",
                          })
                        }
                        className={cls}
                      >
                        {Object.entries(AUDIENCE_LABELS).map(([k, lbl]) => (
                          <option key={k} value={k}>
                            {lbl}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="aee-sl-start" className="block text-xs font-semibold mb-1">
                        Hora Início *
                      </label>
                      <input
                        id="aee-sl-start"
                        name="sl_start_time"
                        type="time"
                        value={slotForm.start_time}
                        onChange={(e) => setSlotForm({ ...slotForm, start_time: e.target.value })}
                        className={cls}
                        required
                      />
                    </div>
                    <div>
                      <label htmlFor="aee-sl-end" className="block text-xs font-semibold mb-1">
                        Hora Término *
                      </label>
                      <input
                        id="aee-sl-end"
                        name="sl_end_time"
                        type="time"
                        value={slotForm.end_time}
                        onChange={(e) => setSlotForm({ ...slotForm, end_time: e.target.value })}
                        className={cls}
                        required
                      />
                    </div>
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="mt-3 px-4 py-2 min-h-[40px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48]"
                  >
                    {editingSlotId ? "Atualizar Horário Disponível" : "Publicar Horário Disponível"}
                  </button>

                  <div className="mt-4 pt-3 border-t border-slate-200">
                    <p className="text-xs font-bold mb-2">
                      Horários Publicados ({slots.length})
                    </p>
                    {slots.length === 0 ? (
                      <p className="text-xs opacity-75">
                        Nenhum horário publicado para agendamentos ainda.
                      </p>
                    ) : (
                      <ul
                        className="space-y-1.5 text-xs"
                        aria-label="Horários disponibilizados para chamados"
                      >
                        {slots.map((sl) => (
                          <li
                            key={sl.slot_id}
                            className="flex flex-wrap items-center justify-between gap-2 p-2.5 bg-slate-50 border border-slate-200 rounded-lg"
                          >
                            <span>
                              <strong>
                                {SERVICE_REQUEST_LABELS[sl.service_type] || sl.service_type}
                              </strong>{" "}
                              · {formatDatePtBr(sl.slot_date)} ({sl.start_time}–{sl.end_time}) ·{" "}
                              {sl.is_available ? "Disponível" : "Reservado"}
                            </span>
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() => {
                                  setEditingSlotId(sl.slot_id);
                                  setSlotForm({
                                    employee_id: sl.employee_id,
                                    service_type: sl.service_type,
                                    slot_date: sl.slot_date,
                                    start_time: sl.start_time,
                                    end_time: sl.end_time,
                                    target_audience: sl.target_audience,
                                    notes: sl.notes || "",
                                    is_available: sl.is_available,
                                  });
                                }}
                                className="text-[#1B4F8A] font-bold hover:underline"
                              >
                                Editar
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  setPendingDelete({
                                    kind: "slot",
                                    id: sl.slot_id,
                                    label: `${SERVICE_REQUEST_LABELS[sl.service_type] || sl.service_type} (${formatDatePtBr(sl.slot_date)})`,
                                  })
                                }
                                className="text-red-700 font-bold hover:underline"
                              >
                                Excluir
                              </button>
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </ValidatedForm>
              }
            />
          )}
        </>
      )}

      <ConfirmDialog
        open={pendingDelete !== null}
        title={
          pendingDelete?.kind === "enrollment"
            ? `Remover ${pendingDelete.label.split(" ")[0]} do atendimento AEE?`
            : "Confirmar exclusão"
        }
        description={
          // FE-26: remover do AEE desfaz só o vínculo com o atendimento; nada é apagado da escola
          pendingDelete?.kind === "enrollment"
            ? `${pendingDelete.label} deixa de constar no atendimento AEE. A ficha na Secretaria, os laudos e os PEIs anteriores serão mantidos.`
            : pendingDelete
            ? `Confirmar exclusão de "${pendingDelete.label}"? Esta ação não pode ser desfeita.`
            : ""
        }
        confirmLabel={pendingDelete?.kind === "enrollment" ? "Remover do AEE" : "Confirmar exclusão"}
        cancelLabel="Cancelar"
        destructive
        onConfirm={handleConfirmDelete}
        onCancel={() => setPendingDelete(null)}
      />
    </section>
  );
}
