import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText, Plus, RotateCcw, Save, Trash2, X } from "lucide-react";
import { ValidatedForm } from "../shared/ValidatedForm";
import { handleTabListKeyDown } from "../shared/tabKeyboard";
import { tracesApi } from "../../services/api";
import {
  AEEAttendanceReport,
  AEECatalog,
  AEESessionPayload,
  AEEStudentItem,
  PEIAnnualReport,
  PEIAnnualReportPayload,
  PEIConclusiveOpinion,
  PEICurricularAdaptation,
  PEIDocumentStatus,
  PEIPlan,
  PEIPlanPayload,
} from "../../types/api";
import { ConfirmDialog } from "../shared/ConfirmDialog";
import { DisabilityPictograms } from "../shared/DisabilityPictograms";
import { cardClass, inputClass } from "../shared/InstitutionalFormBlocks";
import { DISABILITY_LABELS, PEI_OPINION_LABELS } from "../shared/formatLabels";
import { MONTHS_PT_BR, formatClassroomLabelPtBr, formatDatePtBr } from "../shared/formatters";

export interface AEEPedagogicalTabsProps {
  mode: "sessions" | "pei";
  highContrast: boolean;
  catalog: AEECatalog;
  aeeStudents?: AEEStudentItem[];
  onFeedback: (msg: { type: "success" | "error"; text: string }) => void;
}

const PEI_STATUS_LABELS: Record<string, string> = {
  RASCUNHO: "Rascunho",
  PUBLICADO: "Publicado",
  FINALIZADO: "Finalizado",
};

const EXPORT_FORMAT_LABELS: Record<"html" | "doc" | "md", string> = {
  html: "HTML (Imprimir/PDF)",
  doc: "Word (.doc)",
  md: "Markdown (.md)",
};

function getTodayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

type ConfirmDeleteItem =
  | { kind: "session"; id: number }
  | { kind: "pei"; id: number; label: string }
  | { kind: "annual"; id: number; label: string }
  | null;

export function AEEPedagogicalTabs({
  mode,
  highContrast,
  catalog,
  aeeStudents = [],
  onFeedback,
}: AEEPedagogicalTabsProps) {
  const [includeNonAee, setIncludeNonAee] = useState(false);

  const studentOptions =
    !includeNonAee && aeeStudents.length > 0
      ? aeeStudents.map((s) => ({
          student_id: s.student_id,
          name: s.name,
          classroom: formatClassroomLabelPtBr(s.current_enrollment?.label || ""),
          disabilities: s.disabilities || [],
        }))
      : catalog.students.map((s) => ({
          student_id: s.student_id,
          name: s.name,
          classroom: formatClassroomLabelPtBr(s.classroom),
          disabilities: s.disabilities || [],
        }));

  const defaultStudentId = studentOptions[0]?.student_id || catalog.students[0]?.student_id || 0;
  const defaultProfId = catalog.professionals[0]?.employee_id || 0;

  // ─── Sessões e Relatório Multi-Filtro ─────────────────────────────────────
  const [report, setReport] = useState<AEEAttendanceReport | null>(null);
  const [fltStudent, setFltStudent] = useState("");
  const [fltClassroom, setFltClassroom] = useState("");
  const [fltSeries, setFltSeries] = useState("");
  const [fltYear, setFltYear] = useState(String(new Date().getFullYear()));
  const [fltMonth, setFltMonth] = useState("");
  const [fltBimester, setFltBimester] = useState("");
  const [fltSemester, setFltSemester] = useState("");
  const [fltDisability, setFltDisability] = useState("");
  const [pendingDelete, setPendingDelete] = useState<ConfirmDeleteItem>(null);

  const [sessionForm, setSessionForm] = useState<AEESessionPayload>({
    student_id: defaultStudentId,
    professional_id: defaultProfId,
    support_type_id: catalog.support_types[0]?.support_type_id || null,
    session_date: getTodayIso(),
    bimester: 2,
    semester: 1,
    academic_year: new Date().getFullYear(),
    present: true,
    summary: "",
    evolution_notes: "",
  });

  // ─── PEI & Relatório Anual PEI ────────────────────────────────────────────
  const [peiSubTab, setPeiSubTab] = useState<"PEI" | "ANUAL">("PEI");
  const [peiPlans, setPeiPlans] = useState<PEIPlan[]>([]);
  const [annualReports, setAnnualReports] = useState<PEIAnnualReport[]>([]);
  const [editingPeiId, setEditingPeiId] = useState<number | null>(null);
  const [editingAnnualId, setEditingAnnualId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);

  const [peiForm, setPeiForm] = useState<PEIPlanPayload>({
    student_id: defaultStudentId,
    academic_year: new Date().getFullYear(),
    responsible_aee_employee_id: defaultProfId,
    school_name: "Escola Municipal TrAcEs",
    regular_teacher_name: "Prof. Carlos Mendes",
    support_professionals: "",
    case_study_anamnesis: "",
    cid_or_diagnosis: "",
    external_therapies: "",
    communication_profile: "",
    student_strengths: "",
    barriers_identified: "",
    aee_plan_strategies: "",
    assistive_technologies: "",
    srm_activities: "",
    weekly_frequency: 2,
    curricular_adaptations: [
      {
        subject: "Matemática",
        adjusted_objectives: "",
        methodological_strategies: "",
        adapted_evaluation: "",
      },
    ],
    short_term_goals: "",
    medium_term_goals: "",
    long_term_goals: "",
    family_agreements: "",
    evaluation_criteria: "",
    monitoring_notes: "",
    status: "PUBLICADO",
  });

  const [annualForm, setAnnualForm] = useState<PEIAnnualReportPayload>({
    student_id: defaultStudentId,
    academic_year: new Date().getFullYear(),
    pei_id: null,
    responsible_aee_employee_id: defaultProfId,
    regular_teacher_name: "Prof. Carlos Mendes",
    attendance_period: `Fevereiro a Dezembro de ${new Date().getFullYear()}`,
    weekly_frequency: 2,
    initial_cognitive_synthesis: "",
    initial_communication_synthesis: "",
    initial_motor_synthesis: "",
    initial_socioaffective_synthesis: "",
    pei_objectives_summary: "",
    aee_actions_and_resources: "",
    regular_class_and_family_articulation: "",
    academic_progress: "",
    autonomy_and_socialization_progress: "",
    persistent_challenges: "",
    conclusive_opinion: "PERMANENCIA_AEE",
    referrals_and_recommendations: "",
  });

  const loadAttendanceReport = async (overrides?: {
    student?: string;
    classroom?: string;
    series?: string;
    year?: string;
    month?: string;
    bimester?: string;
    semester?: string;
    disability?: string;
  }) => {
    setBusy(true);
    try {
      const data = await tracesApi.getAEEAttendanceReport({
        student_id: (overrides?.student ?? fltStudent) || undefined,
        classroom_id: (overrides?.classroom ?? fltClassroom) || undefined,
        series_year: (overrides?.series ?? fltSeries) || undefined,
        academic_year: (overrides?.year ?? fltYear) || undefined,
        month: (overrides?.month ?? fltMonth) || undefined,
        bimester: (overrides?.bimester ?? fltBimester) || undefined,
        semester: (overrides?.semester ?? fltSemester) || undefined,
        disability_category: (overrides?.disability ?? fltDisability) || undefined,
      });
      setReport(data);
    } catch (err: any) {
      onFeedback({ type: "error", text: err?.message || "Erro ao consultar atendimentos AEE." });
    } finally {
      setBusy(false);
    }
  };

  const loadPeiAndAnnual = async () => {
    setBusy(true);
    try {
      const [plans, annuals] = await Promise.all([
        tracesApi.listPEIPlans(),
        tracesApi.listPEIAnnualReports(),
      ]);
      setPeiPlans(plans);
      setAnnualReports(annuals);
    } catch (err: any) {
      onFeedback({
        type: "error",
        text: err?.message || "Erro ao carregar PEIs e Relatórios Anuais.",
      });
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (mode === "sessions") {
      void loadAttendanceReport();
    } else {
      void loadPeiAndAnnual();
    }
  }, [mode]);

  const handleSaveSession = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await tracesApi.createAEESession(sessionForm);
      setSessionForm((prev) => ({ ...prev, summary: "", evolution_notes: "" }));
      onFeedback({ type: "success", text: "Atendimento AEE registrado com sucesso!" });
      await loadAttendanceReport();
    } catch (err: any) {
      onFeedback({ type: "error", text: err?.message || "Erro ao registrar atendimento." });
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!pendingDelete) return;
    const item = pendingDelete;
    setPendingDelete(null);
    setBusy(true);
    try {
      if (item.kind === "session") {
        await tracesApi.deleteAEESession(item.id);
        onFeedback({ type: "success", text: "Atendimento removido." });
        await loadAttendanceReport();
      } else if (item.kind === "pei") {
        await tracesApi.deletePEIPlan(item.id);
        if (editingPeiId === item.id) setEditingPeiId(null);
        onFeedback({ type: "success", text: `PEI "${item.label}" removido.` });
        await loadPeiAndAnnual();
      } else if (item.kind === "annual") {
        await tracesApi.deletePEIAnnualReport(item.id);
        if (editingAnnualId === item.id) setEditingAnnualId(null);
        onFeedback({ type: "success", text: `Relatório Anual "${item.label}" removido.` });
        await loadPeiAndAnnual();
      }
    } catch (err: any) {
      onFeedback({ type: "error", text: err?.message || "Erro ao remover registro." });
    } finally {
      setBusy(false);
    }
  };

  const addAdaptationRow = () => {
    setPeiForm((prev) => ({
      ...prev,
      curricular_adaptations: [
        ...(prev.curricular_adaptations || []),
        {
          subject: "",
          adjusted_objectives: "",
          methodological_strategies: "",
          adapted_evaluation: "",
        },
      ],
    }));
  };

  const removeAdaptationRow = (idx: number) => {
    setPeiForm((prev) => ({
      ...prev,
      curricular_adaptations: (prev.curricular_adaptations || []).filter((_, i) => i !== idx),
    }));
  };

  const updateAdaptationRow = (
    idx: number,
    field: keyof PEICurricularAdaptation,
    value: string
  ) => {
    setPeiForm((prev) => {
      const list = [...(prev.curricular_adaptations || [])];
      list[idx] = { ...list[idx], [field]: value };
      return { ...prev, curricular_adaptations: list };
    });
  };

  const handleSavePei = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const cleanedAdaptations = (peiForm.curricular_adaptations || []).filter(
        (a) =>
          a.subject.trim() &&
          a.adjusted_objectives.trim() &&
          a.methodological_strategies.trim() &&
          a.adapted_evaluation.trim()
      );
      const payload: PEIPlanPayload = {
        ...peiForm,
        curricular_adaptations: cleanedAdaptations,
      };
      if (editingPeiId) {
        await tracesApi.updatePEIPlan(editingPeiId, payload);
        onFeedback({ type: "success", text: `PEI #${editingPeiId} atualizado!` });
      } else {
        await tracesApi.createPEIPlan(payload);
        onFeedback({ type: "success", text: "PEI salvo e pronto para geração/download de arquivo!" });
      }
      setEditingPeiId(null);
      await loadPeiAndAnnual();
    } catch (err: any) {
      onFeedback({ type: "error", text: err?.message || "Erro ao salvar PEI." });
    } finally {
      setBusy(false);
    }
  };

  const handleEditPei = (plan: PEIPlan) => {
    setEditingPeiId(plan.pei_id);
    setPeiForm({
      student_id: plan.student_id,
      academic_year: plan.academic_year,
      responsible_aee_employee_id: plan.responsible_aee_employee_id,
      school_name: plan.school_name || "",
      regular_teacher_name: plan.regular_teacher_name,
      support_professionals: plan.support_professionals || "",
      case_study_anamnesis: plan.case_study_anamnesis,
      cid_or_diagnosis: plan.cid_or_diagnosis || "",
      external_therapies: plan.external_therapies || "",
      communication_profile: plan.communication_profile || "",
      student_strengths: plan.student_strengths,
      barriers_identified: plan.barriers_identified,
      aee_plan_strategies: plan.aee_plan_strategies,
      assistive_technologies: plan.assistive_technologies || "",
      srm_activities: plan.srm_activities || "",
      weekly_frequency: plan.weekly_frequency,
      curricular_adaptations: plan.curricular_adaptations || [],
      short_term_goals: plan.short_term_goals,
      medium_term_goals: plan.medium_term_goals || "",
      long_term_goals: plan.long_term_goals || "",
      family_agreements: plan.family_agreements || "",
      evaluation_criteria: plan.evaluation_criteria || "",
      monitoring_notes: plan.monitoring_notes || "",
      status: plan.status,
    });
  };

  const handleSaveAnnual = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      if (editingAnnualId) {
        await tracesApi.updatePEIAnnualReport(editingAnnualId, annualForm);
        onFeedback({ type: "success", text: `Relatório Anual #${editingAnnualId} atualizado!` });
      } else {
        await tracesApi.createPEIAnnualReport(annualForm);
        onFeedback({ type: "success", text: "Relatório Anual do PEI gerado e salvo!" });
      }
      setEditingAnnualId(null);
      await loadPeiAndAnnual();
    } catch (err: any) {
      onFeedback({ type: "error", text: err?.message || "Erro ao salvar Relatório Anual." });
    } finally {
      setBusy(false);
    }
  };

  const handleEditAnnual = (rep: PEIAnnualReport) => {
    setEditingAnnualId(rep.report_id);
    setAnnualForm({
      student_id: rep.student_id,
      academic_year: rep.academic_year,
      pei_id: rep.pei_id ?? null,
      responsible_aee_employee_id: rep.responsible_aee_employee_id,
      regular_teacher_name: rep.regular_teacher_name,
      attendance_period: rep.attendance_period,
      weekly_frequency: rep.weekly_frequency,
      initial_cognitive_synthesis: rep.initial_cognitive_synthesis,
      initial_communication_synthesis: rep.initial_communication_synthesis || "",
      initial_motor_synthesis: rep.initial_motor_synthesis || "",
      initial_socioaffective_synthesis: rep.initial_socioaffective_synthesis || "",
      pei_objectives_summary: rep.pei_objectives_summary,
      aee_actions_and_resources: rep.aee_actions_and_resources,
      regular_class_and_family_articulation: rep.regular_class_and_family_articulation || "",
      academic_progress: rep.academic_progress,
      autonomy_and_socialization_progress: rep.autonomy_and_socialization_progress || "",
      persistent_challenges: rep.persistent_challenges || "",
      conclusive_opinion: rep.conclusive_opinion,
      referrals_and_recommendations: rep.referrals_and_recommendations || "",
    });
  };

  const handleClearReportFilters = () => {
    setFltStudent("");
    setFltClassroom("");
    setFltSeries("");
    setFltYear("");
    setFltMonth("");
    setFltBimester("");
    setFltSemester("");
    setFltDisability("");
    void loadAttendanceReport({
      student: "",
      classroom: "",
      series: "",
      year: "",
      month: "",
      bimester: "",
      semester: "",
      disability: "",
    });
  };

  const hasReportFilters = Boolean(
    fltStudent ||
      fltClassroom ||
      fltSeries.trim() ||
      fltYear.trim() ||
      fltMonth ||
      fltBimester ||
      fltSemester ||
      fltDisability
  );

  const cls = inputClass(highContrast);

  const confirmDialogEl = (
    <ConfirmDialog
      open={pendingDelete !== null}
      title="Confirmar exclusão"
      description={
        pendingDelete?.kind === "session"
          ? "Confirmar exclusão deste registro de atendimento AEE?"
          : pendingDelete
          ? `Confirmar exclusão de "${pendingDelete.label}"? Esta ação não pode ser desfeita.`
          : ""
      }
      confirmLabel="Confirmar exclusão"
      cancelLabel="Cancelar"
      destructive
      onConfirm={handleConfirmDelete}
      onCancel={() => setPendingDelete(null)}
    />
  );

  if (mode === "sessions") {
    return (
      <div className="space-y-5">
        <ValidatedForm onValidSubmit={handleSaveSession} className={cardClass(highContrast)}>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 className="text-base font-bold">Registrar Atendimento Realizado no AEE</h2>
            <label
              htmlFor="sess-include-non-aee"
              className="inline-flex items-center gap-1.5 text-xs font-semibold cursor-pointer"
            >
              <input
                id="sess-include-non-aee"
                name="sess_include_non_aee"
                type="checkbox"
                checked={includeNonAee}
                onChange={(e) => setIncludeNonAee(e.target.checked)}
                className="w-3.5 h-3.5 accent-[#0F4C5C]"
              />
              Mostrar também estudantes fora do AEE
            </label>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label htmlFor="sess-student" className="block text-xs font-semibold mb-1">
                Estudante *
              </label>
              <select
                id="sess-student"
                name="sess_student_id"
                value={sessionForm.student_id}
                onChange={(e) =>
                  setSessionForm({ ...sessionForm, student_id: Number(e.target.value) })
                }
                className={cls}
              >
                {studentOptions.map((st) => (
                  <option key={st.student_id} value={st.student_id}>
                    {st.name}
                    {st.classroom ? ` — ${st.classroom}` : ""}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="sess-prof" className="block text-xs font-semibold mb-1">
                Profissional AEE *
              </label>
              <select
                id="sess-prof"
                name="sess_professional_id"
                value={sessionForm.professional_id}
                onChange={(e) =>
                  setSessionForm({ ...sessionForm, professional_id: Number(e.target.value) })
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
              <label htmlFor="sess-sup" className="block text-xs font-semibold mb-1">
                Tipo de Suporte / Atividade
              </label>
              <select
                id="sess-sup"
                name="sess_support_type_id"
                value={sessionForm.support_type_id ?? ""}
                onChange={(e) =>
                  setSessionForm({
                    ...sessionForm,
                    support_type_id: e.target.value ? Number(e.target.value) : null,
                  })
                }
                className={cls}
              >
                <option value="">Atendimento Geral</option>
                {catalog.support_types.map((t) => (
                  <option key={t.support_type_id} value={t.support_type_id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="sess-date" className="block text-xs font-semibold mb-1">
                Data do Atendimento *
              </label>
              <input
                id="sess-date"
                name="sess_date"
                type="date"
                value={sessionForm.session_date}
                onChange={(e) => setSessionForm({ ...sessionForm, session_date: e.target.value })}
                className={cls}
                required
              />
            </div>
            <div>
              <label htmlFor="sess-bim" className="block text-xs font-semibold mb-1">
                Bimestre
              </label>
              <select
                id="sess-bim"
                name="sess_bimester"
                value={sessionForm.bimester ?? 1}
                onChange={(e) =>
                  setSessionForm({ ...sessionForm, bimester: Number(e.target.value) })
                }
                className={cls}
              >
                {[1, 2, 3, 4].map((b) => (
                  <option key={b} value={b}>
                    {b}º Bimestre
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="sess-sem" className="block text-xs font-semibold mb-1">
                Semestre
              </label>
              <select
                id="sess-sem"
                name="sess_semester"
                value={sessionForm.semester ?? 1}
                onChange={(e) =>
                  setSessionForm({ ...sessionForm, semester: Number(e.target.value) })
                }
                className={cls}
              >
                <option value={1}>1º Semestre</option>
                <option value={2}>2º Semestre</option>
              </select>
            </div>
            <div className="flex items-end pb-2 sm:col-span-2">
              <label
                htmlFor="sess-present"
                className="inline-flex items-center gap-2 text-xs font-bold cursor-pointer"
              >
                <input
                  id="sess-present"
                  name="sess_present"
                  type="checkbox"
                  checked={sessionForm.present ?? true}
                  onChange={(e) => setSessionForm({ ...sessionForm, present: e.target.checked })}
                  className="w-4 h-4 accent-[#0F4C5C]"
                />
                Estudante Presente no Atendimento
              </label>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-3">
            <div>
              <label htmlFor="sess-sum" className="block text-xs font-semibold mb-1">
                Atividades Desenvolvidas / Resumo *
              </label>
              <textarea
                id="sess-sum"
                name="sess_summary"
                rows={2}
                value={sessionForm.summary}
                onChange={(e) => setSessionForm({ ...sessionForm, summary: e.target.value })}
                className={cls}
                required
              />
            </div>
            <div>
              <label htmlFor="sess-evo" className="block text-xs font-semibold mb-1">
                Observações de Evolução
              </label>
              <textarea
                id="sess-evo"
                name="sess_evolution_notes"
                rows={2}
                value={sessionForm.evolution_notes ?? ""}
                onChange={(e) => setSessionForm({ ...sessionForm, evolution_notes: e.target.value })}
                className={cls}
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={busy}
            className="mt-3 inline-flex items-center gap-2 px-4 py-2.5 min-h-[44px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48]"
          >
            <Save size={15} aria-hidden /> Registrar Atendimento
          </button>
        </ValidatedForm>

        {/* Relatório e Consultas Multi-Filtro (A11Y-09 + FE-33: labels visíveis, meses por extenso e Limpar filtros) */}
        <section className={cardClass(highContrast)} aria-label="Relatório multi-filtro do AEE">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 className="text-base font-bold flex items-center gap-2">
              <FileSpreadsheet size={18} aria-hidden />
              Consultas e Relatórios de Atendimentos Realizados
            </h2>
            <div className="flex flex-wrap gap-2">
              {hasReportFilters && (
                <button
                  type="button"
                  onClick={handleClearReportFilters}
                  className="inline-flex items-center gap-1.5 px-3 py-2 min-h-[40px] rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50"
                >
                  <RotateCcw size={13} aria-hidden /> Limpar filtros
                </button>
              )}
              <button
                type="button"
                onClick={() => void loadAttendanceReport()}
                className="px-4 py-2 min-h-[40px] rounded-lg bg-[#1B4F8A] text-white text-xs font-bold hover:bg-[#143B66]"
              >
                Aplicar Filtros
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
            <div>
              <label htmlFor="rep-flt-student" className="block text-xs font-semibold mb-1">
                Estudante
              </label>
              <select
                id="rep-flt-student"
                name="rep_flt_student"
                value={fltStudent}
                onChange={(e) => setFltStudent(e.target.value)}
                className={cls}
              >
                <option value="">Todos os estudantes</option>
                {catalog.students.map((st) => (
                  <option key={st.student_id} value={st.student_id}>
                    {st.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="rep-flt-classroom" className="block text-xs font-semibold mb-1">
                Turma
              </label>
              <select
                id="rep-flt-classroom"
                name="rep_flt_classroom"
                value={fltClassroom}
                onChange={(e) => setFltClassroom(e.target.value)}
                className={cls}
              >
                <option value="">Todas as turmas</option>
                {catalog.classrooms.map((c) => (
                  <option key={c.classroom_id} value={c.classroom_id}>
                    {formatClassroomLabelPtBr(c.name)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="rep-flt-series" className="block text-xs font-semibold mb-1">
                Série / Ano Escolar
              </label>
              <input
                id="rep-flt-series"
                name="rep_flt_series"
                type="text"
                value={fltSeries}
                onChange={(e) => setFltSeries(e.target.value)}
                placeholder="Ex.: 9º Ano"
                className={cls}
              />
            </div>
            <div>
              <label htmlFor="rep-flt-year" className="block text-xs font-semibold mb-1">
                Ano Letivo
              </label>
              <input
                id="rep-flt-year"
                name="rep_flt_year"
                type="number"
                min={2020}
                max={2035}
                value={fltYear}
                onChange={(e) => setFltYear(e.target.value)}
                placeholder="Ex.: 2026"
                className={cls}
              />
            </div>
            <div>
              <label htmlFor="rep-flt-month" className="block text-xs font-semibold mb-1">
                Mês
              </label>
              <select
                id="rep-flt-month"
                name="rep_flt_month"
                value={fltMonth}
                onChange={(e) => setFltMonth(e.target.value)}
                className={cls}
              >
                <option value="">Todos os meses</option>
                {MONTHS_PT_BR.map((m) => (
                  <option key={m.num} value={m.num}>
                    {m.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="rep-flt-bimester" className="block text-xs font-semibold mb-1">
                Bimestre
              </label>
              <select
                id="rep-flt-bimester"
                name="rep_flt_bimester"
                value={fltBimester}
                onChange={(e) => setFltBimester(e.target.value)}
                className={cls}
              >
                <option value="">Todos os bimestres</option>
                {[1, 2, 3, 4].map((b) => (
                  <option key={b} value={b}>
                    {b}º Bimestre
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="rep-flt-semester" className="block text-xs font-semibold mb-1">
                Semestre
              </label>
              <select
                id="rep-flt-semester"
                name="rep_flt_semester"
                value={fltSemester}
                onChange={(e) => setFltSemester(e.target.value)}
                className={cls}
              >
                <option value="">Todos os semestres</option>
                <option value="1">1º Semestre</option>
                <option value="2">2º Semestre</option>
              </select>
            </div>
            <div>
              <label htmlFor="rep-flt-disability" className="block text-xs font-semibold mb-1">
                Condição de Deficiência
              </label>
              <select
                id="rep-flt-disability"
                name="rep_flt_disability"
                value={fltDisability}
                onChange={(e) => setFltDisability(e.target.value)}
                className={cls}
              >
                <option value="">Todas as deficiências</option>
                {catalog.disability_categories.map((d) => (
                  <option key={d.code} value={d.code}>
                    {DISABILITY_LABELS[d.code] || d.code}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {report && (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 mb-4 text-center">
                <div className="p-3 rounded-lg bg-slate-100 text-[#1A2332]">
                  <p className="text-[11px] font-bold uppercase">Total Sessões</p>
                  <p className="text-xl font-black">{report.summary.total_sessions}</p>
                </div>
                <div className="p-3 rounded-lg bg-emerald-100 text-emerald-950">
                  <p className="text-[11px] font-bold uppercase">Presenças</p>
                  <p className="text-xl font-black">{report.summary.present_sessions}</p>
                </div>
                <div className="p-3 rounded-lg bg-red-100 text-red-950">
                  <p className="text-[11px] font-bold uppercase">Faltas</p>
                  <p className="text-xl font-black">{report.summary.absent_sessions}</p>
                </div>
                <div className="p-3 rounded-lg bg-blue-100 text-blue-950">
                  <p className="text-[11px] font-bold uppercase">Frequência AEE</p>
                  <p className="text-xl font-black">
                    {String(report.summary.attendance_rate).replace(".", ",")}%
                  </p>
                </div>
                <div className="p-3 rounded-lg bg-purple-100 text-purple-950">
                  <p className="text-[11px] font-bold uppercase">Alunos Atendidos</p>
                  <p className="text-xl font-black">{report.summary.distinct_students}</p>
                </div>
              </div>

              <div className="space-y-2">
                {report.items.length === 0 ? (
                  <p className="text-xs opacity-80">
                    Nenhum atendimento encontrado para os filtros informados.
                  </p>
                ) : (
                  report.items.map((item) => (
                    <article
                      key={item.session_id}
                      className="p-3 rounded-lg border border-slate-200 text-xs flex flex-wrap items-center justify-between gap-2"
                    >
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2 font-bold">
                          <span>{item.student_name}</span>
                          <DisabilityPictograms
                            disabilities={item.disabilities}
                            studentName={item.student_name}
                            highContrast={highContrast}
                          />
                          <span className="opacity-75">
                            · {formatDatePtBr(item.session_date)} · {item.bimester}º Bim /{" "}
                            {item.semester}º Sem
                          </span>
                        </div>
                        <p>
                          <strong>Profissional:</strong> {item.professional_name}{" "}
                          {item.support_type_name ? `· Suporte: ${item.support_type_name}` : ""} ·{" "}
                          <strong>{item.present ? "Presente" : "Falta"}</strong>
                        </p>
                        <p>{item.summary}</p>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          setPendingDelete({ kind: "session", id: item.session_id })
                        }
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 min-h-[36px] rounded bg-red-100 text-red-800 font-bold hover:bg-red-200"
                      >
                        <Trash2 size={12} aria-hidden /> Excluir
                      </button>
                    </article>
                  ))
                )}
              </div>
            </>
          )}
        </section>

        {confirmDialogEl}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="tablist"
            onKeyDown={handleTabListKeyDown} aria-label="Documentos pedagógicos do PEI" className="flex flex-wrap gap-2">
          <button
            type="button"
            role="tab"
            aria-selected={peiSubTab === "PEI"}
                  tabIndex={peiSubTab === "PEI" ? 0 : -1}
            onClick={() => setPeiSubTab("PEI")}
            className={`px-4 py-2 min-h-[44px] rounded-lg text-xs font-bold ${
              peiSubTab === "PEI"
                ? "bg-[#0F4C5C] text-white"
                : "bg-white text-[#1A2332] border border-slate-300"
            }`}
          >
            Plano Educacional Individualizado (PEI) ({peiPlans.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={peiSubTab === "ANUAL"}
                  tabIndex={peiSubTab === "ANUAL" ? 0 : -1}
            onClick={() => setPeiSubTab("ANUAL")}
            className={`px-4 py-2 min-h-[44px] rounded-lg text-xs font-bold ${
              peiSubTab === "ANUAL"
                ? "bg-[#0F4C5C] text-white"
                : "bg-white text-[#1A2332] border border-slate-300"
            }`}
          >
            Relatório Anual do PEI ({annualReports.length})
          </button>
        </div>

        <label
          htmlFor="pei-include-non-aee"
          className="inline-flex items-center gap-1.5 text-xs font-semibold cursor-pointer"
        >
          <input
            id="pei-include-non-aee"
            name="pei_include_non_aee"
            type="checkbox"
            checked={includeNonAee}
            onChange={(e) => setIncludeNonAee(e.target.checked)}
            className="w-3.5 h-3.5 accent-[#0F4C5C]"
          />
          Mostrar também estudantes fora do AEE
        </label>
      </div>

      {peiSubTab === "PEI" ? (
        <div className="space-y-5">
          <ValidatedForm onValidSubmit={handleSavePei} className={cardClass(highContrast)}>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <h2 className="text-base font-bold flex items-center gap-2">
                <FileText size={18} aria-hidden />
                {editingPeiId
                  ? `Editando PEI #${editingPeiId}`
                  : "Novo Plano Educacional Individualizado (PEI)"}
              </h2>
              {editingPeiId && (
                <button
                  type="button"
                  onClick={() => setEditingPeiId(null)}
                  className="text-xs underline font-semibold"
                >
                  Cancelar edição
                </button>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              <div>
                <label htmlFor="pei-student" className="block text-xs font-semibold mb-1">
                  Estudante *
                </label>
                <select
                  id="pei-student"
                  name="pei_student_id"
                  value={peiForm.student_id}
                  onChange={(e) => setPeiForm({ ...peiForm, student_id: Number(e.target.value) })}
                  className={cls}
                >
                  {studentOptions.map((st) => (
                    <option key={st.student_id} value={st.student_id}>
                      {st.name}
                      {st.classroom ? ` — ${st.classroom}` : ""}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="pei-prof" className="block text-xs font-semibold mb-1">
                  Profissional AEE Responsável *
                </label>
                <select
                  id="pei-prof"
                  name="pei_professional_id"
                  value={peiForm.responsible_aee_employee_id}
                  onChange={(e) =>
                    setPeiForm({ ...peiForm, responsible_aee_employee_id: Number(e.target.value) })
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
                <label htmlFor="pei-regente" className="block text-xs font-semibold mb-1">
                  Professor(a) Regente *
                </label>
                <input
                  id="pei-regente"
                  name="pei_regular_teacher"
                  type="text"
                  value={peiForm.regular_teacher_name}
                  onChange={(e) => setPeiForm({ ...peiForm, regular_teacher_name: e.target.value })}
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="pei-status" className="block text-xs font-semibold mb-1">
                  Status do PEI
                </label>
                <select
                  id="pei-status"
                  name="pei_status"
                  value={peiForm.status || "PUBLICADO"}
                  onChange={(e) =>
                    setPeiForm({ ...peiForm, status: e.target.value as PEIDocumentStatus })
                  }
                  className={cls}
                >
                  <option value="RASCUNHO">Rascunho</option>
                  <option value="PUBLICADO">Publicado</option>
                  <option value="FINALIZADO">Finalizado</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-3">
              <div>
                <label htmlFor="pei-anamnesis" className="block text-xs font-semibold mb-1">
                  Estudo de Caso / Anamnese Pedagógica *
                </label>
                <textarea
                  id="pei-anamnesis"
                  name="pei_anamnesis"
                  rows={2}
                  value={peiForm.case_study_anamnesis}
                  onChange={(e) => setPeiForm({ ...peiForm, case_study_anamnesis: e.target.value })}
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="pei-strengths" className="block text-xs font-semibold mb-1">
                  Potencialidades e Interesses do Aluno *
                </label>
                <textarea
                  id="pei-strengths"
                  name="pei_strengths"
                  rows={2}
                  value={peiForm.student_strengths}
                  onChange={(e) => setPeiForm({ ...peiForm, student_strengths: e.target.value })}
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="pei-barriers" className="block text-xs font-semibold mb-1">
                  Barreiras Identificadas (LBI / DUA) *
                </label>
                <textarea
                  id="pei-barriers"
                  name="pei_barriers"
                  rows={2}
                  value={peiForm.barriers_identified}
                  onChange={(e) => setPeiForm({ ...peiForm, barriers_identified: e.target.value })}
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="pei-strat" className="block text-xs font-semibold mb-1">
                  Estratégias Pedagógicas do AEE & SRM *
                </label>
                <textarea
                  id="pei-strat"
                  name="pei_strategies"
                  rows={2}
                  value={peiForm.aee_plan_strategies}
                  onChange={(e) => setPeiForm({ ...peiForm, aee_plan_strategies: e.target.value })}
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="pei-goals-short" className="block text-xs font-semibold mb-1">
                  Metas de Curto Prazo *
                </label>
                <textarea
                  id="pei-goals-short"
                  name="pei_short_goals"
                  rows={2}
                  value={peiForm.short_term_goals}
                  onChange={(e) => setPeiForm({ ...peiForm, short_term_goals: e.target.value })}
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="pei-tech" className="block text-xs font-semibold mb-1">
                  Tecnologias Assistivas & Articulação com a Família
                </label>
                <textarea
                  id="pei-tech"
                  name="pei_tech"
                  rows={2}
                  value={peiForm.assistive_technologies ?? ""}
                  onChange={(e) =>
                    setPeiForm({ ...peiForm, assistive_technologies: e.target.value })
                  }
                  className={cls}
                />
              </div>
            </div>

            <div className="mt-4 pt-3 border-t border-slate-200">
              <div className="flex items-center justify-between mb-2">
                <h3 className="text-xs font-bold uppercase">
                  Adaptações Curriculares por Componente
                </h3>
                <button
                  type="button"
                  onClick={addAdaptationRow}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 min-h-[36px] rounded bg-slate-200 text-[#1A2332] text-xs font-bold hover:bg-slate-300"
                >
                  <Plus size={13} aria-hidden /> Adicionar Disciplina
                </button>
              </div>
              <div className="space-y-3">
                {(peiForm.curricular_adaptations || []).map((ad, idx) => (
                  <div
                    key={idx}
                    className="p-3 rounded-lg border border-slate-200 bg-slate-50/60 space-y-2"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-bold opacity-80">
                        Componente Curricular #{idx + 1}
                      </span>
                      {(peiForm.curricular_adaptations || []).length > 1 && (
                        <button
                          type="button"
                          onClick={() => removeAdaptationRow(idx)}
                          aria-label={`Remover adaptação curricular ${idx + 1}`}
                          className="inline-flex items-center gap-1 text-xs font-bold text-red-700 hover:underline"
                        >
                          <X size={13} aria-hidden /> Remover linha
                        </button>
                      )}
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
                      <div>
                        <label
                          htmlFor={`pei-ad-subj-${idx}`}
                          className="block text-[11px] font-semibold mb-1"
                        >
                          Disciplina
                        </label>
                        <input
                          id={`pei-ad-subj-${idx}`}
                          name={`pei_ad_subject_${idx}`}
                          type="text"
                          value={ad.subject}
                          onChange={(e) => updateAdaptationRow(idx, "subject", e.target.value)}
                          placeholder="Disciplina"
                          className={cls}
                        />
                      </div>
                      <div>
                        <label
                          htmlFor={`pei-ad-obj-${idx}`}
                          className="block text-[11px] font-semibold mb-1"
                        >
                          Objetivos Ajustados
                        </label>
                        <input
                          id={`pei-ad-obj-${idx}`}
                          name={`pei_ad_objectives_${idx}`}
                          type="text"
                          value={ad.adjusted_objectives}
                          onChange={(e) =>
                            updateAdaptationRow(idx, "adjusted_objectives", e.target.value)
                          }
                          placeholder="Objetivos ajustados"
                          className={cls}
                        />
                      </div>
                      <div>
                        <label
                          htmlFor={`pei-ad-met-${idx}`}
                          className="block text-[11px] font-semibold mb-1"
                        >
                          Metodologia / Recursos
                        </label>
                        <input
                          id={`pei-ad-met-${idx}`}
                          name={`pei_ad_methodology_${idx}`}
                          type="text"
                          value={ad.methodological_strategies}
                          onChange={(e) =>
                            updateAdaptationRow(idx, "methodological_strategies", e.target.value)
                          }
                          placeholder="Metodologia / Recursos"
                          className={cls}
                        />
                      </div>
                      <div>
                        <label
                          htmlFor={`pei-ad-eval-${idx}`}
                          className="block text-[11px] font-semibold mb-1"
                        >
                          Avaliação Adaptada
                        </label>
                        <input
                          id={`pei-ad-eval-${idx}`}
                          name={`pei_ad_evaluation_${idx}`}
                          type="text"
                          value={ad.adapted_evaluation}
                          onChange={(e) =>
                            updateAdaptationRow(idx, "adapted_evaluation", e.target.value)
                          }
                          placeholder="Avaliação adaptada"
                          className={cls}
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <button
              type="submit"
              disabled={busy}
              className="mt-4 inline-flex items-center gap-2 px-5 py-2.5 min-h-[44px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48]"
            >
              <Save size={15} aria-hidden />
              {editingPeiId ? "Atualizar PEI" : "Salvar PEI e Habilitar Geração de Arquivo"}
            </button>
          </ValidatedForm>

          {peiPlans.length === 0 ? (
            <div className={cardClass(highContrast)}>
              <p className="text-xs opacity-80">
                Nenhum Plano Educacional Individualizado (PEI) cadastrado ainda. Preencha o formulário acima para criar o primeiro PEI.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {peiPlans.map((plan) => (
                <article key={plan.pei_id} className={cardClass(highContrast)}>
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-bold">{plan.student_name}</h3>
                      <DisabilityPictograms
                        disabilities={plan.disabilities}
                        studentName={plan.student_name}
                        highContrast={highContrast}
                      />
                    </div>
                    <span className="px-2 py-0.5 rounded bg-blue-100 text-blue-900 text-[11px] font-bold">
                      PEI {plan.academic_year} · {PEI_STATUS_LABELS[plan.status] || plan.status}
                    </span>
                  </div>
                  <p className="text-xs opacity-80 mb-2">
                    AEE: {plan.responsible_aee_name} · Regente: {plan.regular_teacher_name}
                  </p>
                  <p className="text-xs mb-3">
                    <strong>Metas Curto Prazo:</strong> {plan.short_term_goals}
                  </p>
                  <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-200">
                    <button
                      type="button"
                      onClick={() => handleEditPei(plan)}
                      className="px-2.5 py-1.5 min-h-[36px] rounded bg-[#1B4F8A] text-white text-xs font-bold hover:bg-[#143B66]"
                    >
                      Editar
                    </button>
                    {(["html", "doc", "md"] as const).map((fmt) => (
                      <button
                        key={fmt}
                        type="button"
                        onClick={() => void tracesApi.exportAeeDocumentFile("pei", plan.pei_id, fmt)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 min-h-[36px] rounded bg-emerald-100 text-emerald-950 text-xs font-bold hover:bg-emerald-200"
                      >
                        <Download size={12} aria-hidden /> {EXPORT_FORMAT_LABELS[fmt]}
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() =>
                        setPendingDelete({
                          kind: "pei",
                          id: plan.pei_id,
                          label: `PEI ${plan.academic_year} — ${plan.student_name}`,
                        })
                      }
                      className="sm:ml-auto inline-flex items-center gap-1 px-2.5 py-1.5 min-h-[36px] rounded bg-red-100 text-red-800 text-xs font-bold hover:bg-red-200"
                    >
                      <Trash2 size={12} aria-hidden /> Excluir
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-5">
          <ValidatedForm onValidSubmit={handleSaveAnnual} className={cardClass(highContrast)}>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <h2 className="text-base font-bold">
                {editingAnnualId
                  ? `Editando Relatório Anual #${editingAnnualId}`
                  : "Elaborar Relatório Anual do PEI"}
              </h2>
              {editingAnnualId && (
                <button
                  type="button"
                  onClick={() => setEditingAnnualId(null)}
                  className="text-xs underline font-semibold"
                >
                  Cancelar edição
                </button>
              )}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              <div>
                <label htmlFor="ann-student" className="block text-xs font-semibold mb-1">
                  Estudante *
                </label>
                <select
                  id="ann-student"
                  name="ann_student_id"
                  value={annualForm.student_id}
                  onChange={(e) =>
                    setAnnualForm({ ...annualForm, student_id: Number(e.target.value) })
                  }
                  className={cls}
                >
                  {studentOptions.map((st) => (
                    <option key={st.student_id} value={st.student_id}>
                      {st.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="ann-prof" className="block text-xs font-semibold mb-1">
                  Profissional AEE *
                </label>
                <select
                  id="ann-prof"
                  name="ann_professional_id"
                  value={annualForm.responsible_aee_employee_id}
                  onChange={(e) =>
                    setAnnualForm({
                      ...annualForm,
                      responsible_aee_employee_id: Number(e.target.value),
                    })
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
                <label htmlFor="ann-period" className="block text-xs font-semibold mb-1">
                  Período de Atendimento *
                </label>
                <input
                  id="ann-period"
                  name="ann_period"
                  type="text"
                  value={annualForm.attendance_period}
                  onChange={(e) =>
                    setAnnualForm({ ...annualForm, attendance_period: e.target.value })
                  }
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="ann-opinion" className="block text-xs font-semibold mb-1">
                  Parecer Conclusivo *
                </label>
                <select
                  id="ann-opinion"
                  name="ann_opinion"
                  value={annualForm.conclusive_opinion || "PERMANENCIA_AEE"}
                  onChange={(e) =>
                    setAnnualForm({
                      ...annualForm,
                      conclusive_opinion: e.target.value as PEIConclusiveOpinion,
                    })
                  }
                  className={cls}
                >
                  {Object.entries(PEI_OPINION_LABELS).map(([k, lbl]) => (
                    <option key={k} value={k}>
                      {lbl}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-3">
              <div>
                <label htmlFor="ann-cog" className="block text-xs font-semibold mb-1">
                  Síntese Diagnóstica Inicial (Cognitiva/Pedagógica) *
                </label>
                <textarea
                  id="ann-cog"
                  name="ann_cog"
                  rows={2}
                  value={annualForm.initial_cognitive_synthesis}
                  onChange={(e) =>
                    setAnnualForm({ ...annualForm, initial_cognitive_synthesis: e.target.value })
                  }
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="ann-obj" className="block text-xs font-semibold mb-1">
                  Objetivos Trabalhados no PEI *
                </label>
                <textarea
                  id="ann-obj"
                  name="ann_obj"
                  rows={2}
                  value={annualForm.pei_objectives_summary}
                  onChange={(e) =>
                    setAnnualForm({ ...annualForm, pei_objectives_summary: e.target.value })
                  }
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="ann-act" className="block text-xs font-semibold mb-1">
                  Ações, Recursos e Tecnologias Assistivas Utilizados *
                </label>
                <textarea
                  id="ann-act"
                  name="ann_act"
                  rows={2}
                  value={annualForm.aee_actions_and_resources}
                  onChange={(e) =>
                    setAnnualForm({ ...annualForm, aee_actions_and_resources: e.target.value })
                  }
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="ann-prog" className="block text-xs font-semibold mb-1">
                  Evolução e Avanços Acadêmicos Alcançados *
                </label>
                <textarea
                  id="ann-prog"
                  name="ann_prog"
                  rows={2}
                  value={annualForm.academic_progress}
                  onChange={(e) =>
                    setAnnualForm({ ...annualForm, academic_progress: e.target.value })
                  }
                  className={cls}
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={busy}
              className="mt-4 inline-flex items-center gap-2 px-5 py-2.5 min-h-[44px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48]"
            >
              <Save size={15} aria-hidden />
              {editingAnnualId ? "Atualizar Relatório Anual" : "Salvar Relatório Anual do PEI"}
            </button>
          </ValidatedForm>

          {annualReports.length === 0 ? (
            <div className={cardClass(highContrast)}>
              <p className="text-xs opacity-80">
                Nenhum Relatório Anual do PEI foi elaborado até o momento. Preencha o formulário acima para registrar a avaliação anual.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {annualReports.map((rep) => (
                <article key={rep.report_id} className={cardClass(highContrast)}>
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-bold">{rep.student_name}</h3>
                      <DisabilityPictograms
                        disabilities={rep.disabilities}
                        studentName={rep.student_name}
                        highContrast={highContrast}
                      />
                    </div>
                    <span className="px-2 py-0.5 rounded bg-purple-100 text-purple-900 text-[11px] font-bold">
                      Anual {rep.academic_year}
                    </span>
                  </div>
                  <p className="text-xs mb-2">
                    <strong>Parecer:</strong>{" "}
                    {PEI_OPINION_LABELS[rep.conclusive_opinion] || rep.conclusive_opinion}
                  </p>
                  <p className="text-xs mb-3">{rep.academic_progress}</p>
                  <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-200">
                    <button
                      type="button"
                      onClick={() => handleEditAnnual(rep)}
                      className="px-2.5 py-1.5 min-h-[36px] rounded bg-[#1B4F8A] text-white text-xs font-bold hover:bg-[#143B66]"
                    >
                      Editar
                    </button>
                    {(["html", "doc", "md"] as const).map((fmt) => (
                      <button
                        key={fmt}
                        type="button"
                        onClick={() =>
                          void tracesApi.exportAeeDocumentFile(
                            "pei-annual-reports",
                            rep.report_id,
                            fmt
                          )
                        }
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 min-h-[36px] rounded bg-emerald-100 text-emerald-950 text-xs font-bold hover:bg-emerald-200"
                      >
                        <Download size={12} aria-hidden /> {EXPORT_FORMAT_LABELS[fmt]}
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() =>
                        setPendingDelete({
                          kind: "annual",
                          id: rep.report_id,
                          label: `Relatório Anual ${rep.academic_year} — ${rep.student_name}`,
                        })
                      }
                      className="sm:ml-auto inline-flex items-center gap-1 px-2.5 py-1.5 min-h-[36px] rounded bg-red-100 text-red-800 text-xs font-bold hover:bg-red-200"
                    >
                      <Trash2 size={12} aria-hidden /> Excluir
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      )}

      {confirmDialogEl}
    </div>
  );
}
