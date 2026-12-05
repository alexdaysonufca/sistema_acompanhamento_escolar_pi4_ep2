import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  BookOpenCheck,
  CheckCircle,
  Download,
  Edit,
  FileText,
  Save,
  Trash2,
  Users,
} from "lucide-react";
import { ValidatedForm } from "../shared/ValidatedForm";
import { handleTabListKeyDown } from "../shared/tabKeyboard";
import { tracesApi } from "../../services/api";
import {
  AEECatalog,
  AEEStudentItem,
  FinalStrategyReport,
  FinalStrategyReportPayload,
  InclusivePractice,
  InclusivePracticePayload,
  PEIPlan,
} from "../../types/api";
import { ConfirmDialog } from "../shared/ConfirmDialog";
import { DisabilityPictograms } from "../shared/DisabilityPictograms";
import { formatDatePtBr } from "../shared/formatters";
import { cardClass, inputClass } from "../shared/InstitutionalFormBlocks";
import { ACCESSIBILITY_LABELS, PEI_STATUS_LABELS } from "../shared/formatLabels";
import { AEEInteractionPanel, AllowedStudentOption } from "./AEEInteractionPanel";

type RegenteTab =
  | "ALUNOS_PEI"
  | "PRATICAS"
  | "ESTRATEGIAS"
  | "AGENDAMENTOS"
  | "MENSAGENS"
  | "DOCUMENTOS";

const EXPORT_FORMAT_LABELS: Record<"html" | "doc" | "md", string> = {
  html: "HTML (Imprimir/PDF)",
  doc: "Word (.doc)",
  md: "Markdown (.md)",
};

function getTodayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

export function RegenteAEEPortal({
  highContrast,
  teacherName = "Prof. Carlos Mendes",
  teacherId = 1,
  classroomId = 1,
  defaultSubject = "Matemática",
  onBack,
  showBackButton = false,
}: {
  highContrast: boolean;
  teacherName?: string;
  teacherId?: number;
  classroomId?: number;
  defaultSubject?: string;
  onBack: () => void;
  showBackButton?: boolean;
}) {
  const [tab, setTab] = useState<RegenteTab>("ALUNOS_PEI");
  const [expandedPeiId, setExpandedPeiId] = useState<number | null>(null);
  const [catalog, setCatalog] = useState<AEECatalog | null>(null);
  const [students, setStudents] = useState<AEEStudentItem[]>([]);
  const [peis, setPeis] = useState<PEIPlan[]>([]);
  const [practices, setPractices] = useState<InclusivePractice[]>([]);
  const [strategyReports, setStrategyReports] = useState<FinalStrategyReport[]>([]);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  // Estados de edição e confirmação acessível (FE-19)
  const [editingPracticeId, setEditingPracticeId] = useState<number | null>(null);
  const [editingStrategyId, setEditingStrategyId] = useState<number | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<{
    kind: "practice" | "strategy";
    id: number;
    label: string;
  } | null>(null);

  const buildEmptyPracticeForm = (studentId = 1): InclusivePracticePayload => ({
    student_id: studentId,
    teacher_id: teacherId,
    teacher_name: teacherName,
    classroom_id: classroomId,
    subject: defaultSubject,
    academic_year: new Date().getFullYear(),
    practice_date: getTodayIso(),
    practice_title: "",
    adapted_methodology: "",
    accessibility_resources_used: "",
    student_engagement: "",
    observations: "",
  });

  const buildEmptyStrategyForm = (studentId = 1): FinalStrategyReportPayload => ({
    student_id: studentId,
    teacher_id: teacherId,
    teacher_name: teacherName,
    classroom_id: classroomId,
    subject: defaultSubject,
    academic_year: new Date().getFullYear(),
    strategies_summary: "",
    curricular_flexibilizations_applied: "",
    evaluation_adaptations_applied: "",
    results_achieved: "",
    recommendations_next_year: "",
  });

  const [practiceForm, setPracticeForm] = useState<InclusivePracticePayload>(() =>
    buildEmptyPracticeForm(1)
  );
  const [strategyForm, setStrategyForm] = useState<FinalStrategyReportPayload>(() =>
    buildEmptyStrategyForm(1)
  );

  const loadData = async () => {
    try {
      const [cat, stu, planList, pracList, repList] = await Promise.all([
        tracesApi.getAEECatalog(),
        tracesApi.listTeacherStudentsWithDisabilities(teacherId),
        tracesApi.listPEIPlans(),
        tracesApi.listInclusivePractices(undefined, teacherId),
        tracesApi.listFinalStrategyReports(undefined, teacherId),
      ]);
      setCatalog(cat);
      setStudents(stu);
      setPeis(planList);
      setPractices(pracList);
      setStrategyReports(repList);
      const firstId = stu[0]?.student_id || cat.students[0]?.student_id || 1;
      setPracticeForm((prev) => ({ ...prev, student_id: prev.student_id || firstId }));
      setStrategyForm((prev) => ({ ...prev, student_id: prev.student_id || firstId }));
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao carregar portal AEE docente." });
    }
  };

  useEffect(() => {
    void loadData();
  }, [teacherId]);

  const handleSavePractice = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingPracticeId) {
        await tracesApi.updateInclusivePractice(editingPracticeId, practiceForm);
        setFeedback({ type: "success", text: "Prática educacional acessível atualizada!" });
      } else {
        await tracesApi.createInclusivePractice(practiceForm);
        setFeedback({ type: "success", text: "Prática educacional acessível registrada!" });
      }
      setEditingPracticeId(null);
      setPracticeForm(buildEmptyPracticeForm(students[0]?.student_id || practiceForm.student_id));
      await loadData();
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao salvar prática acessível." });
    }
  };

  const handleEditPractice = (pr: InclusivePractice) => {
    setEditingPracticeId(pr.practice_id);
    setPracticeForm({
      student_id: pr.student_id,
      teacher_id: pr.teacher_id || teacherId,
      teacher_name: pr.teacher_name || teacherName,
      classroom_id: pr.classroom_id || classroomId,
      subject: pr.subject,
      academic_year: pr.academic_year || new Date().getFullYear(),
      practice_date: pr.practice_date,
      practice_title: pr.practice_title,
      adapted_methodology: pr.adapted_methodology,
      accessibility_resources_used: pr.accessibility_resources_used || "",
      student_engagement: pr.student_engagement || "",
      observations: pr.observations || "",
    });
    setTab("PRATICAS");
  };

  const handleSaveStrategy = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingStrategyId) {
        await tracesApi.updateFinalStrategyReport(editingStrategyId, strategyForm);
        setFeedback({
          type: "success",
          text: "Relatório Final de Estratégias Educacionais Acessíveis atualizado!",
        });
      } else {
        await tracesApi.createFinalStrategyReport(strategyForm);
        setFeedback({
          type: "success",
          text: "Relatório Final de Estratégias Educacionais Acessíveis salvo e pronto para exportação!",
        });
      }
      setEditingStrategyId(null);
      setStrategyForm(buildEmptyStrategyForm(students[0]?.student_id || strategyForm.student_id));
      await loadData();
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao salvar relatório final." });
    }
  };

  const handleEditStrategy = (rep: FinalStrategyReport) => {
    setEditingStrategyId(rep.report_id);
    setStrategyForm({
      student_id: rep.student_id,
      teacher_id: rep.teacher_id || teacherId,
      teacher_name: rep.teacher_name || teacherName,
      classroom_id: rep.classroom_id || classroomId,
      subject: rep.subject,
      academic_year: rep.academic_year,
      strategies_summary: rep.strategies_summary,
      curricular_flexibilizations_applied: rep.curricular_flexibilizations_applied,
      evaluation_adaptations_applied: rep.evaluation_adaptations_applied,
      results_achieved: rep.results_achieved,
      recommendations_next_year: rep.recommendations_next_year || "",
    });
    setTab("ESTRATEGIAS");
  };

  const handleConfirmDelete = async () => {
    if (!confirmDelete) return;
    const target = confirmDelete;
    setConfirmDelete(null);
    try {
      if (target.kind === "practice") {
        await tracesApi.deleteInclusivePractice(target.id);
        setFeedback({ type: "success", text: "Prática acessível removida com sucesso." });
      } else {
        await tracesApi.deleteFinalStrategyReport(target.id);
        setFeedback({ type: "success", text: "Relatório final de estratégias removido." });
      }
      await loadData();
    } catch (err: any) {
      setFeedback({ type: "error", text: err?.message || "Erro ao excluir registro." });
    }
  };

  const cls = inputClass(highContrast);
  const teacherAllowedStudents: AllowedStudentOption[] = students.map((st) => ({
    student_id: st.student_id,
    name: st.name,
    classroom: st.current_enrollment?.label,
    disabilities: st.disabilities,
  }));

  return (
    <section
      aria-label="Módulo AEE do Professor Regente"
      className="max-w-6xl mx-auto w-full px-4 sm:px-6 py-6 space-y-5"
    >
      <div className="space-y-4">
        <div>
          {showBackButton && (
            <button
              type="button"
              onClick={onBack}
              className="inline-flex items-center gap-1.5 text-xs font-bold text-[#1B4F8A] hover:underline mb-2"
            >
              <ArrowLeft size={14} aria-hidden /> Voltar ao Lançamento Acadêmico
            </button>
          )}
          <h1 className="text-2xl font-bold font-['Source_Serif_4']">
            Módulo AEE — Apoio ao Professor Regente
          </h1>
          <p className="text-xs opacity-80 mt-0.5">
            Consulte alunos com deficiência das suas turmas, visualize o PEI, registre práticas acessíveis, emita relatórios finais e interaja diretamente com a equipe do AEE.
          </p>
        </div>

        {/* Barra única plana de abas (elimina empilhamento de 3 níveis no mobile — FE-17 / A11Y-07) */}
        <div
          role="tablist"
            onKeyDown={handleTabListKeyDown}
          aria-label="Seções do módulo AEE para professor regente"
          className="flex flex-wrap gap-2"
        >
          {[
            { key: "ALUNOS_PEI" as RegenteTab, label: "Alunos & PEI" },
            { key: "PRATICAS" as RegenteTab, label: "Práticas Acessíveis" },
            { key: "ESTRATEGIAS" as RegenteTab, label: "Relatório Final" },
            { key: "AGENDAMENTOS" as RegenteTab, label: "Agendamentos AEE" },
            { key: "MENSAGENS" as RegenteTab, label: "Mensagens AEE" },
            { key: "DOCUMENTOS" as RegenteTab, label: "Materiais & Docs" },
          ].map((item) => (
            <button
              key={item.key}
              type="button"
              role="tab"
              aria-selected={tab === item.key}
                  tabIndex={tab === item.key ? 0 : -1}
              onClick={() => setTab(item.key)}
              className={`px-3.5 py-2 min-h-[44px] rounded-lg text-xs font-bold transition-colors ${
                tab === item.key
                  ? "bg-[#0F4C5C] text-white"
                  : "bg-white text-[#1A2332] border border-slate-300 hover:bg-slate-50"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {feedback && (
        <div
          role={feedback.type === "error" ? "alert" : "status"}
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

      {tab === "ALUNOS_PEI" && (
        <div className="space-y-4">
          <div className={cardClass(highContrast)}>
            <h2 className="text-base font-bold mb-3 flex items-center gap-2">
              <Users size={18} aria-hidden /> Alunos com Deficiência nas Turmas ({students.length})
            </h2>
            {students.length === 0 ? (
              <p className="text-xs opacity-80">
                Nenhum estudante com deficiência vinculado às turmas no momento.
              </p>
            ) : (
              <div
                className={`grid grid-cols-1 ${
                  students.length > 1 ? "md:grid-cols-2" : ""
                } gap-4`}
              >
                {students.map((st) => {
                  const studentPei = peis.find((p) => p.student_id === st.student_id);
                  const isExpanded = studentPei ? expandedPeiId === studentPei.pei_id : false;
                  return (
                    <article
                      key={st.student_id}
                      className="p-4 rounded-xl border border-slate-200 space-y-2"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-base font-bold">{st.name}</h3>
                        <DisabilityPictograms
                          disabilities={st.disabilities}
                          studentName={st.name}
                          highContrast={highContrast}
                          showInlineLegend
                        />
                      </div>
                      <p className="text-xs opacity-80">
                        Matrícula: {st.registration} · Turma:{" "}
                        {st.current_enrollment?.label || "Sem enturmação"}
                      </p>
                      {st.accessibility_resources.length > 0 && (
                        <p className="text-xs">
                          <strong>Recursos necessários:</strong>{" "}
                          {st.accessibility_resources
                            .map((r) => ACCESSIBILITY_LABELS[r.resource_type] || r.resource_type)
                            .join(", ")}
                        </p>
                      )}
                      {studentPei ? (
                        <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1.5">
                          <p className="font-bold text-[#0F4C5C]">
                            PEI {studentPei.academic_year} ({PEI_STATUS_LABELS[studentPei.status] || studentPei.status})
                          </p>
                          <p>
                            <strong>Estratégias AEE:</strong> {studentPei.aee_plan_strategies}
                          </p>
                          <p>
                            <strong>Metas de Curto Prazo:</strong> {studentPei.short_term_goals}
                          </p>
                          {isExpanded && (
                            <div className="mt-2 pt-2 border-t border-slate-300 space-y-1">
                              <p>
                                <strong>Estudo de Caso:</strong> {studentPei.case_study_anamnesis}
                              </p>
                              <p>
                                <strong>Potencialidades:</strong> {studentPei.student_strengths}
                              </p>
                              <p>
                                <strong>Barreiras Identificadas:</strong>{" "}
                                {studentPei.barriers_identified}
                              </p>
                              {studentPei.assistive_technologies && (
                                <p>
                                  <strong>Tecnologias Assistivas:</strong>{" "}
                                  {studentPei.assistive_technologies}
                                </p>
                              )}
                              {studentPei.curricular_adaptations?.length > 0 && (
                                <p>
                                  <strong>Adaptações Curriculares:</strong>{" "}
                                  {studentPei.curricular_adaptations
                                    .map((a) => `${a.subject}: ${a.methodological_strategies}`)
                                    .join(" | ")}
                                </p>
                              )}
                            </div>
                          )}
                          <div className="flex flex-wrap gap-2 pt-1">
                            <button
                              type="button"
                              aria-expanded={isExpanded}
                              onClick={() =>
                                setExpandedPeiId(isExpanded ? null : studentPei.pei_id)
                              }
                              className="px-3 py-1.5 min-h-[36px] rounded bg-blue-100 text-blue-900 font-bold"
                            >
                              {isExpanded ? "Ocultar Detalhes PEI" : "Ver PEI Completo"}
                            </button>
                            {(["html", "doc", "md"] as const).map((fmt) => (
                              <button
                                key={fmt}
                                type="button"
                                onClick={() =>
                                  void tracesApi.exportAeeDocumentFile("pei", studentPei.pei_id, fmt)
                                }
                                className="inline-flex items-center gap-1 px-3 py-1.5 min-h-[36px] rounded bg-emerald-100 text-emerald-950 font-bold"
                              >
                                <Download size={12} aria-hidden /> Baixar {EXPORT_FORMAT_LABELS[fmt]}
                              </button>
                            ))}
                          </div>
                        </div>
                      ) : (
                        <p className="text-xs italic opacity-75">PEI ainda não publicado pelo AEE.</p>
                      )}
                    </article>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "PRATICAS" && (
        <div className="space-y-4">
          <ValidatedForm onValidSubmit={handleSavePractice} className={cardClass(highContrast)}>
            <h2 className="text-base font-bold mb-3 flex items-center gap-2">
              <BookOpenCheck size={18} aria-hidden />{" "}
              {editingPracticeId
                ? "Editar Prática Educacional Acessível"
                : "Registrar Prática Educacional Acessível"}
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              <div>
                <label htmlFor="prac-student" className="block text-xs font-semibold mb-1">
                  Estudante *
                </label>
                <select
                  id="prac-student"
                  name="practice_student_id"
                  value={practiceForm.student_id}
                  onChange={(e) =>
                    setPracticeForm({ ...practiceForm, student_id: Number(e.target.value) })
                  }
                  className={cls}
                >
                  {(students.length > 0 ? students : catalog?.students || []).map((st) => (
                    <option key={st.student_id} value={st.student_id}>
                      {st.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="prac-subject" className="block text-xs font-semibold mb-1">
                  Disciplina *
                </label>
                <input
                  id="prac-subject"
                  name="practice_subject"
                  type="text"
                  value={practiceForm.subject}
                  onChange={(e) => setPracticeForm({ ...practiceForm, subject: e.target.value })}
                  placeholder="Disciplina"
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="prac-date" className="block text-xs font-semibold mb-1">
                  Data da prática *
                </label>
                <input
                  id="prac-date"
                  name="practice_date"
                  type="date"
                  value={practiceForm.practice_date}
                  onChange={(e) =>
                    setPracticeForm({ ...practiceForm, practice_date: e.target.value })
                  }
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="prac-title" className="block text-xs font-semibold mb-1">
                  Título da prática *
                </label>
                <input
                  id="prac-title"
                  name="practice_title"
                  type="text"
                  value={practiceForm.practice_title}
                  onChange={(e) =>
                    setPracticeForm({ ...practiceForm, practice_title: e.target.value })
                  }
                  placeholder="Ex.: Oficina de frações com material tátil"
                  className={cls}
                  required
                />
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-3">
              <div>
                <label htmlFor="prac-methodology" className="block text-xs font-semibold mb-1">
                  Metodologia adaptada *
                </label>
                <textarea
                  id="prac-methodology"
                  name="practice_methodology"
                  rows={2}
                  value={practiceForm.adapted_methodology}
                  onChange={(e) =>
                    setPracticeForm({ ...practiceForm, adapted_methodology: e.target.value })
                  }
                  placeholder="Descreva a metodologia adaptada implementada..."
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="prac-resources" className="block text-xs font-semibold mb-1">
                  Recursos de acessibilidade utilizados
                </label>
                <textarea
                  id="prac-resources"
                  name="practice_resources"
                  rows={2}
                  value={practiceForm.accessibility_resources_used ?? ""}
                  onChange={(e) =>
                    setPracticeForm({
                      ...practiceForm,
                      accessibility_resources_used: e.target.value,
                    })
                  }
                  placeholder="Recursos utilizados (texto ampliado, suporte visual, tempo estendido...)"
                  className={cls}
                />
              </div>
            </div>
            <div className="flex flex-wrap gap-2 mt-3">
              <button
                type="submit"
                className="inline-flex items-center gap-2 px-4 py-2.5 min-h-[44px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold"
              >
                <Save size={14} aria-hidden />{" "}
                {editingPracticeId ? "Salvar Alterações" : "Registrar Prática Acessível"}
              </button>
              {editingPracticeId && (
                <button
                  type="button"
                  onClick={() => {
                    setEditingPracticeId(null);
                    setPracticeForm(buildEmptyPracticeForm(students[0]?.student_id || 1));
                  }}
                  className="px-4 py-2.5 min-h-[44px] rounded-lg border border-slate-300 text-xs font-bold"
                >
                  Cancelar Edição
                </button>
              )}
            </div>
          </ValidatedForm>

          {practices.length === 0 ? (
            <div role="status" className={`${cardClass(highContrast)} text-center py-6`}>
              <p className="text-sm font-bold">Nenhuma prática acessível registrada ainda.</p>
              <p className="text-xs opacity-80 mt-1">
                Utilize o formulário acima para registrar metodologias adaptadas aplicadas em sala regular.
              </p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {practices.map((pr) => (
                <article key={pr.practice_id} className={cardClass(highContrast)}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-bold">{pr.practice_title}</h3>
                      <span className="text-xs font-semibold">· {pr.student_name}</span>
                      <DisabilityPictograms
                        disabilities={pr.disabilities}
                        studentName={pr.student_name}
                        highContrast={highContrast}
                      />
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      <button
                        type="button"
                        onClick={() => handleEditPractice(pr)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-blue-100 text-blue-900 text-xs font-bold"
                      >
                        <Edit size={12} aria-hidden /> Editar
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setConfirmDelete({
                            kind: "practice",
                            id: pr.practice_id,
                            label: pr.practice_title,
                          })
                        }
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-red-100 text-red-800 text-xs font-bold"
                      >
                        <Trash2 size={12} aria-hidden /> Excluir
                      </button>
                    </div>
                  </div>
                  <p className="text-xs opacity-80 mt-1">
                    {formatDatePtBr(pr.practice_date)} · {pr.subject}
                  </p>
                  <p className="text-xs mt-1">{pr.adapted_methodology}</p>
                </article>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === "ESTRATEGIAS" && (
        <div className="space-y-4">
          <ValidatedForm onValidSubmit={handleSaveStrategy} className={cardClass(highContrast)}>
            <h2 className="text-base font-bold mb-3 flex items-center gap-2">
              <FileText size={18} aria-hidden />{" "}
              {editingStrategyId
                ? "Editar Relatório Final de Estratégias Acessíveis"
                : "Relatório Final de Estratégias Educacionais Acessíveis"}
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-3">
              <div>
                <label htmlFor="strat-student" className="block text-xs font-semibold mb-1">
                  Estudante *
                </label>
                <select
                  id="strat-student"
                  name="strategy_student_id"
                  value={strategyForm.student_id}
                  onChange={(e) =>
                    setStrategyForm({ ...strategyForm, student_id: Number(e.target.value) })
                  }
                  className={cls}
                >
                  {(students.length > 0 ? students : catalog?.students || []).map((st) => (
                    <option key={st.student_id} value={st.student_id}>
                      {st.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="strat-subject" className="block text-xs font-semibold mb-1">
                  Componente curricular *
                </label>
                <input
                  id="strat-subject"
                  name="strategy_subject"
                  type="text"
                  value={strategyForm.subject}
                  onChange={(e) => setStrategyForm({ ...strategyForm, subject: e.target.value })}
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="strat-year" className="block text-xs font-semibold mb-1">
                  Ano letivo *
                </label>
                <input
                  id="strat-year"
                  name="strategy_year"
                  type="number"
                  min={2020}
                  max={2035}
                  value={strategyForm.academic_year}
                  onChange={(e) =>
                    setStrategyForm({ ...strategyForm, academic_year: Number(e.target.value) })
                  }
                  className={cls}
                  required
                />
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label htmlFor="strat-summary" className="block text-xs font-semibold mb-1">
                  Síntese das estratégias educacionais acessíveis *
                </label>
                <textarea
                  id="strat-summary"
                  name="strategies_summary"
                  rows={2}
                  value={strategyForm.strategies_summary}
                  onChange={(e) =>
                    setStrategyForm({ ...strategyForm, strategies_summary: e.target.value })
                  }
                  placeholder="Descreva as estratégias aplicadas ao longo do ano..."
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="strat-flex" className="block text-xs font-semibold mb-1">
                  Flexibilizações curriculares aplicadas *
                </label>
                <textarea
                  id="strat-flex"
                  name="curricular_flexibilizations_applied"
                  rows={2}
                  value={strategyForm.curricular_flexibilizations_applied}
                  onChange={(e) =>
                    setStrategyForm({
                      ...strategyForm,
                      curricular_flexibilizations_applied: e.target.value,
                    })
                  }
                  placeholder="Adaptações de objetivos, conteúdos ou tempos..."
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="strat-eval" className="block text-xs font-semibold mb-1">
                  Adaptações avaliativas adotadas *
                </label>
                <textarea
                  id="strat-eval"
                  name="evaluation_adaptations_applied"
                  rows={2}
                  value={strategyForm.evaluation_adaptations_applied}
                  onChange={(e) =>
                    setStrategyForm({
                      ...strategyForm,
                      evaluation_adaptations_applied: e.target.value,
                    })
                  }
                  placeholder="Provas ampliadas, avaliações orais, tempo estendido..."
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="strat-results" className="block text-xs font-semibold mb-1">
                  Resultados de aprendizagem alcançados *
                </label>
                <textarea
                  id="strat-results"
                  name="results_achieved"
                  rows={2}
                  value={strategyForm.results_achieved}
                  onChange={(e) =>
                    setStrategyForm({ ...strategyForm, results_achieved: e.target.value })
                  }
                  placeholder="Avanços observados na aprendizagem e participação..."
                  className={cls}
                  required
                />
              </div>
            </div>
            <div className="flex flex-wrap gap-2 mt-3">
              <button
                type="submit"
                className="inline-flex items-center gap-2 px-4 py-2.5 min-h-[44px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold"
              >
                <Save size={14} aria-hidden />{" "}
                {editingStrategyId
                  ? "Salvar Alterações do Relatório"
                  : "Emitir Relatório Final de Estratégias"}
              </button>
              {editingStrategyId && (
                <button
                  type="button"
                  onClick={() => {
                    setEditingStrategyId(null);
                    setStrategyForm(buildEmptyStrategyForm(students[0]?.student_id || 1));
                  }}
                  className="px-4 py-2.5 min-h-[44px] rounded-lg border border-slate-300 text-xs font-bold"
                >
                  Cancelar Edição
                </button>
              )}
            </div>
          </ValidatedForm>

          {strategyReports.length === 0 ? (
            <div role="status" className={`${cardClass(highContrast)} text-center py-6`}>
              <p className="text-sm font-bold">Nenhum relatório final de estratégias emitido ainda.</p>
              <p className="text-xs opacity-80 mt-1">
                Preencha o formulário acima para consolidar e exportar as estratégias acessíveis da disciplina.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {strategyReports.map((rep) => (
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
                    <span className="text-xs font-bold">
                      {rep.subject} · {rep.academic_year}
                    </span>
                  </div>
                  <p className="text-xs mb-3">{rep.strategies_summary}</p>
                  <div className="flex flex-wrap gap-2">
                    {(["html", "doc", "md"] as const).map((fmt) => (
                      <button
                        key={fmt}
                        type="button"
                        onClick={() =>
                          void tracesApi.exportAeeDocumentFile(
                            "final-strategy-reports",
                            rep.report_id,
                            fmt
                          )
                        }
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-emerald-100 text-emerald-950 text-xs font-bold"
                      >
                        <Download size={12} aria-hidden /> {EXPORT_FORMAT_LABELS[fmt]}
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => handleEditStrategy(rep)}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-blue-100 text-blue-900 text-xs font-bold"
                    >
                      <Edit size={12} aria-hidden /> Editar
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setConfirmDelete({
                          kind: "strategy",
                          id: rep.report_id,
                          label: `Relatório de ${rep.student_name} (${rep.subject})`,
                        })
                      }
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-red-100 text-red-800 text-xs font-bold"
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

      {(tab === "AGENDAMENTOS" || tab === "MENSAGENS" || tab === "DOCUMENTOS") && (
        <AEEInteractionPanel
          viewerRole="TEACHER"
          requesterName={teacherName}
          defaultStudentId={students[0]?.student_id}
          highContrast={highContrast}
          catalog={catalog}
          forcedTab={tab}
          hideInternalTabs
          allowedStudents={teacherAllowedStudents}
          onFeedback={setFeedback}
        />
      )}

      <ConfirmDialog
        open={confirmDelete !== null}
        destructive
        title="Confirmar exclusão?"
        description={
          confirmDelete
            ? `Deseja excluir permanentemente "${confirmDelete.label}"? Esta ação não pode ser desfeita.`
            : ""
        }
        confirmLabel="Sim, Excluir"
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setConfirmDelete(null)}
      />
    </section>
  );
}
