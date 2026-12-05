import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Calendar,
  CheckCircle,
  Download,
  FileText,
  Mail,
  Phone,
  PhoneCall,
  ShieldAlert,
  Sparkles,
  UserCheck,
} from "lucide-react";
import { getAuthUser, tracesApi } from "../../services/api";
import {
  AEECatalog,
  AEEStudentItem,
  AEEStudentSchedule,
  PEIPlan,
  ParentDependentSummary,
} from "../../types/api";
import { DisabilityPictograms } from "../shared/DisabilityPictograms";
import { cardClass } from "../shared/InstitutionalFormBlocks";
import { AEE_STATUS_LABELS, WEEKDAY_LABELS } from "../shared/formatLabels";
import {
  formatClassroomLabelPtBr,
  formatEmergencyRelationshipPtBr,
  formatPhoneBrMask,
} from "../shared/formatters";
import { AEEInteractionPanel, AllowedStudentOption } from "./AEEInteractionPanel";

export function ParentAEEPortal({
  studentId,
  highContrast,
  onBack,
  dependents: externalDependents,
  onSelectStudent,
  isStudentRole = false,
}: {
  studentId: number;
  highContrast: boolean;
  onBack: () => void;
  dependents?: ParentDependentSummary[];
  onSelectStudent?: (id: number) => void;
  isStudentRole?: boolean;
}) {
  const [activeStudentId, setActiveStudentId] = useState<number>(studentId);
  const [dependents, setDependents] = useState<ParentDependentSummary[]>(externalDependents || []);
  const [catalog, setCatalog] = useState<AEECatalog | null>(null);
  const [studentInfo, setStudentInfo] = useState<AEEStudentItem | null>(null);
  const [schedules, setSchedules] = useState<AEEStudentSchedule[]>([]);
  const [peis, setPeis] = useState<PEIPlan[]>([]);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  useEffect(() => {
    setActiveStudentId(studentId);
  }, [studentId]);

  useEffect(() => {
    if (externalDependents && externalDependents.length > 0) {
      setDependents(externalDependents);
    }
  }, [externalDependents]);

  // Evita refetch duplicado de dependents quando App já forneceu a lista (FE-34)
  useEffect(() => {
    if (externalDependents !== undefined) return;
    tracesApi.getDependents(1).then(setDependents).catch(() => {});
  }, [externalDependents]);

  // Carrega o catálogo AEE uma única vez no mount (FE-34)
  useEffect(() => {
    tracesApi
      .getAEECatalog()
      .then(setCatalog)
      .catch((err) =>
        setFeedback({ type: "error", text: err?.message || "Erro ao carregar catálogo AEE." })
      );
  }, []);

  useEffect(() => {
    Promise.all([
      tracesApi.getAEEStudent(activeStudentId).catch(() => null),
      tracesApi.listAEEStudentSchedules(activeStudentId).catch(() => []),
      tracesApi.listPEIPlans(activeStudentId).catch(() => []),
    ])
      .then(([stu, sched, planList]) => {
        setStudentInfo(stu);
        setSchedules(sched);
        setPeis(planList);
      })
      .catch((err) =>
        setFeedback({ type: "error", text: err?.message || "Erro ao carregar área AEE." })
      );
  }, [activeStudentId]);

  const handleSelectDependent = (nextId: number) => {
    setActiveStudentId(nextId);
    onSelectStudent?.(nextId);
  };

  const activeDependent = dependents.find((d) => d.student_id === activeStudentId);
  const scopedAllowedStudents: AllowedStudentOption[] = studentInfo
    ? [
        {
          student_id: studentInfo.student_id,
          name: studentInfo.name,
          classroom: studentInfo.current_enrollment?.label,
          disabilities: studentInfo.disabilities,
        },
      ]
    : activeDependent
    ? [
        {
          student_id: activeDependent.student_id,
          name: activeDependent.name,
          classroom: activeDependent.classroom,
        },
      ]
    : [];

  return (
    <section
      aria-label="Atendimento Educacional Especializado para Famílias e Estudantes"
      className="max-w-6xl mx-auto w-full px-4 sm:px-6 py-6 space-y-5"
    >
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-1.5 min-h-[44px] sm:min-h-[24px] text-xs font-bold text-[#1B4F8A] hover:underline mb-2"
          >
            <ArrowLeft size={14} aria-hidden /> Voltar ao Painel Principal
          </button>
          <h1 className="text-2xl sm:text-3xl font-bold font-['Source_Serif_4'] flex items-center gap-2">
            <Sparkles size={24} className="text-[#0F4C5C]" aria-hidden />
            Acompanhamento no AEE — Família e Estudante
          </h1>
          <p className="text-xs sm:text-sm opacity-80 mt-1">
            Envie mensagens à equipe AEE, solicite agendamentos/reuniões, envie materiais para adaptação e consulte horários, laudos e o PEI do estudante selecionado.
          </p>
        </div>

        {!isStudentRole && dependents.length > 0 && (
          <div className="flex items-center gap-2 bg-white px-3 py-2 rounded-xl border border-slate-300 shadow-sm text-xs text-[#1A2332]">
            <label htmlFor="parent-aee-dep" className="font-bold whitespace-nowrap">
              Estudante:
            </label>
            <select
              id="parent-aee-dep"
              name="parent_aee_dependent"
              value={activeStudentId}
              onChange={(e) => handleSelectDependent(Number(e.target.value))}
              className="min-h-[44px] sm:min-h-[24px] font-bold text-[#0F4C5C] bg-transparent focus:outline-none min-w-[200px]"
            >
              {dependents.map((d) => (
                <option key={d.student_id} value={d.student_id}>
                  {d.name} ({formatClassroomLabelPtBr(d.classroom)})
                </option>
              ))}
            </select>
          </div>
        )}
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

      {/* Resumo e Consultas do Estudante no AEE (FE-32: profissional, contatos, emergência e laudos) */}
      {studentInfo && (
        <div className={cardClass(highContrast)}>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-bold">{studentInfo.name}</h2>
              <DisabilityPictograms
                disabilities={studentInfo.disabilities}
                studentName={studentInfo.name}
                highContrast={highContrast}
                showInlineLegend
              />
            </div>
            <span className="px-2.5 py-1 rounded-full bg-teal-100 text-teal-950 text-xs font-bold">
              {studentInfo.aee_enrollment
                ? AEE_STATUS_LABELS[studentInfo.aee_enrollment.status]
                : "Acompanhamento / Consulta Disponível"}
            </span>
          </div>

          {/* Dados de acompanhamento, contatos e emergência (FE-32) */}
          <div className="mb-4 p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1.5">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
              <span className="inline-flex items-center gap-1">
                <UserCheck size={13} className="text-[#0F4C5C]" aria-hidden />
                <strong>Profissional AEE Responsável:</strong>{" "}
                {studentInfo.aee_enrollment?.responsible_aee_name || "Equipe AEE"}
                {studentInfo.aee_enrollment?.weekly_frequency
                  ? ` (${studentInfo.aee_enrollment.weekly_frequency}x/semana)`
                  : ""}
              </span>
              {studentInfo.phone && (
                <span className="inline-flex items-center gap-1">
                  <Phone size={12} aria-hidden />
                  <strong>Telefone:</strong> {formatPhoneBrMask(studentInfo.phone)}
                </span>
              )}
              {studentInfo.email && (
                <span className="inline-flex items-center gap-1">
                  <Mail size={12} aria-hidden />
                  <strong>E-mail:</strong> {studentInfo.email}
                </span>
              )}
            </div>
            {studentInfo.emergency_contact && studentInfo.emergency_contact.name && (
              <p className="inline-flex flex-wrap items-center gap-1 text-slate-700">
                <PhoneCall size={13} aria-hidden />
                <strong>Contato de Emergência:</strong> {studentInfo.emergency_contact.name} (
                {formatEmergencyRelationshipPtBr(studentInfo.emergency_contact.relationship)}) ·{" "}
                {formatPhoneBrMask(studentInfo.emergency_contact.phone)}
              </p>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            <div>
              <h3 className="font-bold uppercase tracking-wide mb-2 flex items-center gap-1.5">
                <Calendar size={14} aria-hidden /> Horários de Atendimento AEE
              </h3>
              {schedules.length === 0 ? (
                <p className="opacity-75">
                  Nenhum horário semanal cadastrado para este estudante ainda.
                </p>
              ) : (
                <ul className="space-y-1.5">
                  {schedules.map((s) => (
                    <li key={s.item_id} className="p-2 rounded bg-slate-50 border border-slate-200">
                      <strong>{WEEKDAY_LABELS[s.weekday] || s.weekday}</strong> ({s.start_time}–
                      {s.end_time}) · {s.employee_name} {s.room ? `· ${/^sala\b/i.test(s.room) ? s.room : `Sala ${s.room}`}` : ""}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div>
              <h3 className="font-bold uppercase tracking-wide mb-2">
                Plano Educacional Individualizado (PEI)
              </h3>
              {peis.length === 0 ? (
                <p className="opacity-75">Nenhum PEI publicado para este estudante ainda.</p>
              ) : (
                <div className="p-3 rounded bg-slate-50 border border-slate-200 space-y-2">
                  <p>
                    <strong>Ano {peis[0].academic_year}:</strong> {peis[0].short_term_goals}
                  </p>
                  <button
                    type="button"
                    onClick={() =>
                      void tracesApi.exportAeeDocumentFile("pei", peis[0].pei_id, "html")
                    }
                    className="inline-flex items-center gap-1 px-3 py-1.5 min-h-[36px] rounded bg-[#0F4C5C] text-white font-bold"
                  >
                    <Download size={13} aria-hidden /> Baixar Documento do PEI
                  </button>
                </div>
              )}
            </div>

            <div>
              <h3 className="font-bold uppercase tracking-wide mb-2 flex items-center gap-1.5">
                <FileText size={14} aria-hidden /> Laudos Anexados na Ficha
              </h3>
              {!studentInfo.medical_reports || studentInfo.medical_reports.length === 0 ? (
                <p className="opacity-75">
                  Nenhum laudo ou atestado médico anexado na ficha escolar.
                </p>
              ) : (
                <ul className="space-y-1.5">
                  {studentInfo.medical_reports.map((rep) => (
                    <li
                      key={rep.report_id}
                      className="p-2 rounded bg-slate-50 border border-slate-200 flex items-center justify-between gap-2"
                    >
                      <span className="truncate font-semibold">{rep.file_name}</span>
                      <button
                        type="button"
                        onClick={() =>
                          void tracesApi.downloadMedicalReport(
                            "aee/students",
                            studentInfo.student_id,
                            rep.report_id,
                            rep.file_name
                          )
                        }
                        className="inline-flex items-center gap-1 px-2 py-1 rounded bg-blue-100 text-blue-900 font-bold shrink-0"
                      >
                        <Download size={12} aria-hidden /> Baixar
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Canal unificado com isolamento estrito por student_id (LGPD — FE-29) e sem seletor redundante (FE-31) */}
      <AEEInteractionPanel
        viewerRole={isStudentRole ? "STUDENT" : "PARENT"}
        // FE-14: o solicitante é quem está logado (sem escolha de "quem sou eu" na tela)
        requesterName={
          getAuthUser()?.name ||
          (isStudentRole ? studentInfo?.name || activeDependent?.name || "Estudante" : "Responsável")
        }
        defaultStudentId={activeStudentId}
        scopedStudentId={activeStudentId}
        hideStudentSelector
        allowedStudents={scopedAllowedStudents}
        highContrast={highContrast}
        catalog={catalog}
        onFeedback={setFeedback}
      />
    </section>
  );
}
