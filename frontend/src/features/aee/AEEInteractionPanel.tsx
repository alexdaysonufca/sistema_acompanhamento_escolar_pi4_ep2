import React, { useEffect, useState } from "react";
import {
  CalendarClock,
  Check,
  CheckCircle,
  Download,
  FileUp,
  MessageSquare,
  Send,
  Trash2,
} from "lucide-react";
import { ValidatedForm } from "../shared/ValidatedForm";
import { handleTabListKeyDown } from "../shared/tabKeyboard";
import { tracesApi } from "../../services/api";
import {
  AEEAppointment,
  AEEAppointmentStatus,
  AEECatalog,
  AEEDocumentItem,
  AEEMessage,
  AEERequesterRole,
  AEEServiceRequestType,
  AEEAvailabilitySlot,
  DisabilityEntry,
} from "../../types/api";
import { ConfirmDialog } from "../shared/ConfirmDialog";
import { DisabilityPictograms } from "../shared/DisabilityPictograms";
import { cardClass, inputClass } from "../shared/InstitutionalFormBlocks";
import {
  APPOINTMENT_STATUS_LABELS,
  DOC_ACCESS_STATUS_LABELS,
  EMPLOYEE_ROLE_LABELS,
  SERVICE_REQUEST_LABELS,
  readSharedFilePayload,
} from "../shared/formatLabels";
import { formatClassroomLabelPtBr, formatDatePtBr } from "../shared/formatters";

export type PanelTab = "AGENDAMENTOS" | "MENSAGENS" | "DOCUMENTOS";

export interface AllowedStudentOption {
  student_id: number;
  name: string;
  classroom?: string;
  disabilities?: DisabilityEntry[];
}

export interface AEEInteractionPanelProps {
  viewerRole: AEERequesterRole;
  requesterName: string;
  defaultStudentId?: number;
  highContrast: boolean;
  catalog: AEECatalog | null;
  allowedTabs?: PanelTab[];
  forcedTab?: PanelTab;
  hideInternalTabs?: boolean;
  allowedStudents?: AllowedStudentOption[];
  scopedStudentId?: number;
  hideStudentSelector?: boolean;
  initialSlots?: AEEAvailabilitySlot[];
  /** IA-07: formulário "Publicar horário disponível" da equipe, exibido junto dos pedidos recebidos. */
  slotPublisher?: React.ReactNode;
  onFeedback?: (msg: { type: "success" | "error"; text: string }) => void;
}

const AUDIENCE_LABELS: Record<string, string> = {
  TODOS: "Todos",
  DOCENTES: "Docentes",
  PAIS_ESTUDANTES: "Pais e Estudantes",
};

const ROLE_LABELS: Record<string, string> = {
  AEE_TEACHER: "Equipe AEE",
  TEACHER: "Professor(a)",
  PARENT: "Responsável",
  STUDENT: "Estudante",
};

function getTodayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

export function AEEInteractionPanel({
  viewerRole,
  requesterName,
  defaultStudentId,
  highContrast,
  catalog,
  allowedTabs = ["AGENDAMENTOS", "MENSAGENS", "DOCUMENTOS"],
  forcedTab,
  hideInternalTabs = false,
  allowedStudents,
  scopedStudentId,
  hideStudentSelector = false,
  initialSlots,
  slotPublisher,
  onFeedback,
}: AEEInteractionPanelProps) {
  const [subTab, setSubTab] = useState<PanelTab>(forcedTab || allowedTabs[0] || "AGENDAMENTOS");
  const [activeActorRole, setActiveActorRole] = useState<AEERequesterRole>(viewerRole);
  const [actorName, setActorName] = useState<string>(requesterName);

  const [slots, setSlots] = useState<AEEAvailabilitySlot[]>(initialSlots || []);
  const [appointments, setAppointments] = useState<AEEAppointment[]>([]);
  const [messages, setMessages] = useState<AEEMessage[]>([]);
  const [documents, setDocuments] = useState<AEEDocumentItem[]>([]);
  const [busy, setBusy] = useState(false);
  const [confirmDeleteApptId, setConfirmDeleteApptId] = useState<number | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("PENDENTE");
  const initialSlotsProvided = initialSlots !== undefined;

  // Form Agendamento
  const [selectedSlotId, setSelectedSlotId] = useState<number | "">("");
  const [apptStudentId, setApptStudentId] = useState<string>(
    defaultStudentId ? String(defaultStudentId) : ""
  );
  const [apptProfessionalId, setApptProfessionalId] = useState<string>("");
  const [apptService, setApptService] = useState<AEEServiceRequestType>("REUNIAO");
  const [apptDate, setApptDate] = useState(getTodayIso);
  const [apptStart, setApptStart] = useState("09:00");
  const [apptEnd, setApptEnd] = useState("10:00");
  const [apptJustification, setApptJustification] = useState("");

  // Resposta rápida da equipe AEE em agendamento
  const [responseDrafts, setResponseDrafts] = useState<Record<number, string>>({});

  // Form Mensagem
  const [msgStudentId, setMsgStudentId] = useState<string>(
    defaultStudentId ? String(defaultStudentId) : ""
  );
  const [msgRecipientRole, setMsgRecipientRole] = useState<AEERequesterRole>(
    viewerRole === "AEE_TEACHER" ? "PARENT" : "AEE_TEACHER"
  );
  const [msgSubject, setMsgSubject] = useState("");
  const [msgContent, setMsgContent] = useState("");

  // Form Documento / Material
  const [docStudentId, setDocStudentId] = useState<string>(
    defaultStudentId ? String(defaultStudentId) : ""
  );
  const [docSubjectName, setDocSubjectName] = useState("");
  const [docTitle, setDocTitle] = useState("");
  const [docDescription, setDocDescription] = useState("");
  const [docJustification, setDocJustification] = useState("");
  const [docFile, setDocFile] = useState<{
    file_name: string;
    mime_type: string;
    content_base64: string;
  } | null>(null);
  const [docAccessNotesDraft, setDocAccessNotesDraft] = useState<Record<number, string>>({});

  useEffect(() => {
    if (forcedTab) {
      setSubTab(forcedTab);
    }
  }, [forcedTab]);

  const notify = (type: "success" | "error", text: string) => {
    onFeedback?.({ type, text });
  };

  useEffect(() => {
    if (initialSlots) {
      setSlots(initialSlots);
    }
  }, [initialSlots]);

  const loadData = async (forceRefreshSlots = false) => {
    setBusy(true);
    try {
      const shouldFetchSlots = forceRefreshSlots || !initialSlotsProvided;
      const [sl, ap, ms, dc] = await Promise.all([
        shouldFetchSlots
          ? tracesApi.listAEESlots(viewerRole !== "AEE_TEACHER")
          : Promise.resolve(slots),
        tracesApi.listAEEAppointments(scopedStudentId ? { student_id: scopedStudentId } : undefined),
        tracesApi.listAEEMessages(scopedStudentId),
        tracesApi.listAEEDocuments(scopedStudentId),
      ]);
      if (shouldFetchSlots) setSlots(sl);
      setAppointments(ap);
      setMessages(ms);
      setDocuments(dc);
    } catch (err: any) {
      notify("error", err?.message || "Erro ao carregar atendimentos e comunicação do AEE.");
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    setActiveActorRole(viewerRole);
    setActorName(requesterName);
  }, [viewerRole, requesterName]);

  useEffect(() => {
    const resolvedId = scopedStudentId ?? defaultStudentId;
    if (resolvedId) {
      const v = String(resolvedId);
      setApptStudentId(v);
      setMsgStudentId(v);
      setDocStudentId(v);
    }
  }, [defaultStudentId, scopedStudentId]);

  useEffect(() => {
    void loadData(false);
  }, [viewerRole, scopedStudentId]);

  const handleSelectSlot = (slot: AEEAvailabilitySlot) => {
    setSelectedSlotId(slot.slot_id);
    setApptProfessionalId(String(slot.employee_id));
    setApptService(slot.service_type);
    setApptDate(slot.slot_date);
    setApptStart(slot.start_time);
    setApptEnd(slot.end_time);
  };

  const handleCreateAppointment = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await tracesApi.createAEEAppointment({
        requester_role: activeActorRole,
        requester_name: actorName.trim() || requesterName,
        student_id: apptStudentId ? Number(apptStudentId) : null,
        slot_id: selectedSlotId ? Number(selectedSlotId) : null,
        professional_id: apptProfessionalId ? Number(apptProfessionalId) : null,
        requested_service: apptService,
        appointment_date: apptDate,
        start_time: apptStart,
        end_time: apptEnd,
        justification: apptJustification,
      });
      setSelectedSlotId("");
      setApptJustification("");
      notify("success", "Agendamento / chamado registrado com sucesso no AEE!");
      await loadData(true);
    } catch (err: any) {
      notify("error", err?.message || "Falha ao registrar agendamento no AEE.");
    } finally {
      setBusy(false);
    }
  };

  const handleUpdateAppointment = async (
    appointmentId: number,
    status: AEEAppointmentStatus
  ) => {
    setBusy(true);
    try {
      await tracesApi.updateAEEAppointment(appointmentId, {
        status,
        team_response: responseDrafts[appointmentId] || null,
      });
      notify(
        "success",
        `Status do agendamento atualizado para ${APPOINTMENT_STATUS_LABELS[status]}.`
      );
      await loadData();
    } catch (err: any) {
      notify("error", err?.message || "Erro ao atualizar agendamento.");
    } finally {
      setBusy(false);
    }
  };

  const executeDeleteAppointment = async () => {
    if (confirmDeleteApptId === null) return;
    const id = confirmDeleteApptId;
    setConfirmDeleteApptId(null);
    setBusy(true);
    try {
      await tracesApi.deleteAEEAppointment(id);
      notify("success", "Agendamento removido com sucesso.");
      await loadData(true);
    } catch (err: any) {
      notify("error", err?.message || "Erro ao remover agendamento.");
    } finally {
      setBusy(false);
    }
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await tracesApi.createAEEMessage({
        sender_role: activeActorRole,
        sender_name: actorName.trim() || requesterName,
        recipient_role: viewerRole === "AEE_TEACHER" ? msgRecipientRole : "AEE_TEACHER",
        student_id: msgStudentId ? Number(msgStudentId) : null,
        subject: msgSubject,
        content: msgContent,
      });
      setMsgSubject("");
      setMsgContent("");
      notify("success", "Mensagem enviada com sucesso ao módulo AEE!");
      await loadData();
    } catch (err: any) {
      notify("error", err?.message || "Erro ao enviar mensagem.");
    } finally {
      setBusy(false);
    }
  };

  const handleMarkRead = async (messageId: number) => {
    try {
      await tracesApi.markAEEMessageRead(messageId);
      await loadData();
    } catch (err: any) {
      notify("error", err?.message || "Erro ao marcar mensagem como lida.");
    }
  };

  const handleDocumentFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const payload = await readSharedFilePayload(file);
      setDocFile(payload);
    } catch (err: any) {
      notify("error", err?.message || "Arquivo inválido.");
    } finally {
      e.target.value = "";
    }
  };

  const handleUploadDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!docFile) {
      notify("error", "Selecione um arquivo (PDF, PNG, JPEG, TXT ou DOCX) antes de enviar.");
      return;
    }
    setBusy(true);
    try {
      await tracesApi.uploadAEEDocument({
        sender_role: activeActorRole,
        sender_name: actorName.trim() || requesterName,
        student_id: docStudentId ? Number(docStudentId) : null,
        subject_name: docSubjectName || null,
        title: docTitle,
        description: docDescription || null,
        justification: docJustification || null,
        ...docFile,
      });
      setDocTitle("");
      setDocSubjectName("");
      setDocDescription("");
      setDocJustification("");
      setDocFile(null);
      notify(
        "success",
        viewerRole === "AEE_TEACHER"
          ? "Material / documento publicado com sucesso!"
          : "Material / documento enviado para o AEE com sucesso!"
      );
      await loadData();
    } catch (err: any) {
      notify("error", err?.message || "Erro ao enviar documento.");
    } finally {
      setBusy(false);
    }
  };

  const handleUpdateDocStatus = async (
    docId: number,
    accessibility_status: "PENDENTE" | "EM_ADAPTACAO" | "ACESSIBILIZADO"
  ) => {
    setBusy(true);
    try {
      await tracesApi.updateAEEDocumentStatus(docId, {
        accessibility_status,
        accessible_notes: docAccessNotesDraft[docId] || null,
      });
      notify(
        "success",
        `Status do material atualizado para ${DOC_ACCESS_STATUS_LABELS[accessibility_status]}.`
      );
      await loadData();
    } catch (err: any) {
      notify("error", err?.message || "Erro ao atualizar status do material.");
    } finally {
      setBusy(false);
    }
  };

  const students: AllowedStudentOption[] =
    allowedStudents !== undefined
      ? allowedStudents
      : (catalog?.students || []).map((st) => ({
          student_id: st.student_id,
          name: st.name,
          classroom: st.classroom,
          disabilities: st.disabilities,
        }));
  const professionals = catalog?.professionals || [];
  const cls = inputClass(highContrast);

  const isScopedToSingleStudent = Boolean(scopedStudentId) || hideStudentSelector;
  const scopedStudentOption = students.find(
    (s) => String(s.student_id) === String(scopedStudentId ?? defaultStudentId ?? "")
  );

  const selectedApptStudent = students.find((s) => String(s.student_id) === apptStudentId);
  const selectedMsgStudent = students.find((s) => String(s.student_id) === msgStudentId);
  const selectedDocStudent = students.find((s) => String(s.student_id) === docStudentId);

  const activeTab = forcedTab || subTab;
  const isAeeTeam = viewerRole === "AEE_TEACHER";
  const pendingCount = appointments.filter((ap) => ap.status === "PENDENTE").length;
  const visibleAppointments =
    isAeeTeam && statusFilter ? appointments.filter((ap) => ap.status === statusFilter) : appointments;

  const requestCard = (
          <div className={cardClass(highContrast)}>
            <h2 className="text-sm font-bold mb-2">
              1. Horários Disponibilizados pelo AEE (Reuniões, Atendimentos e Intérpretes)
            </h2>
            {slots.length === 0 ? (
              <p className="text-xs opacity-80">
                Nenhum horário pré-publicado disponível no momento. Você ainda pode solicitar um horário livre abaixo.
              </p>
            ) : (
              <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
                {slots.map((sl) => (
                  <div
                    key={sl.slot_id}
                    className={`p-2.5 rounded-lg border text-xs flex flex-wrap items-center justify-between gap-2 ${
                      selectedSlotId === sl.slot_id
                        ? "border-[#0F4C5C] bg-teal-50"
                        : "border-slate-200 bg-slate-50"
                    }`}
                  >
                    <div>
                      <p className="font-bold">
                        {SERVICE_REQUEST_LABELS[sl.service_type] || sl.service_type} ·{" "}
                        {formatDatePtBr(sl.slot_date)} ({sl.start_time}–{sl.end_time})
                      </p>
                      <p className="opacity-80">
                        Profissional: {sl.employee_name || `#${sl.employee_id}`} · Público:{" "}
                        {AUDIENCE_LABELS[sl.target_audience] || sl.target_audience}
                      </p>
                    </div>
                    {sl.is_available ? (
                      <button
                        type="button"
                        onClick={() => handleSelectSlot(sl)}
                        className="px-3 py-1.5 min-h-[36px] rounded bg-[#0F4C5C] text-white font-bold hover:bg-[#0B3B48]"
                      >
                        Selecionar
                      </button>
                    ) : (
                      <span className="px-2 py-0.5 rounded bg-slate-200 text-slate-700 font-bold">
                        Reservado
                      </span>
                    )}
                  </div>
                ))}
              </div>
            )}

            <ValidatedForm
              onValidSubmit={handleCreateAppointment}
              className="space-y-3 mt-4 pt-3 border-t border-slate-200"
            >
              <h3 className="text-xs font-bold uppercase tracking-wide">
                2. Solicitar Agendamento / Chamado {selectedSlotId ? `(Horário #${selectedSlotId})` : ""}
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <div>
                  <label htmlFor="appt-service" className="block text-xs font-semibold mb-1">
                    Tipo de Solicitação *
                  </label>
                  <select
                    id="appt-service"
                    name="appt_service"
                    value={apptService}
                    onChange={(e) => setApptService(e.target.value as AEEServiceRequestType)}
                    className={cls}
                  >
                    {Object.entries(SERVICE_REQUEST_LABELS).map(([k, lbl]) => (
                      <option key={k} value={k}>
                        {lbl}
                      </option>
                    ))}
                  </select>
                </div>
                {/* FE-14: com o estudante já escolhido no topo da tela, o campo não se repete */}
                {!(isScopedToSingleStudent && scopedStudentOption) && (
                  <div>
                    <>
                      <label htmlFor="appt-student" className="block text-xs font-semibold mb-1">
                        Estudante Relacionado (opcional)
                      </label>
                      <select
                        id="appt-student"
                        name="appt_student_id"
                        value={apptStudentId}
                        onChange={(e) => setApptStudentId(e.target.value)}
                        className={cls}
                      >
                        <option value="">Sem vínculo específico</option>
                        {students.map((st) => (
                          <option key={st.student_id} value={st.student_id}>
                            {st.name}
                            {st.classroom ? ` — ${formatClassroomLabelPtBr(st.classroom)}` : ""}
                          </option>
                        ))}
                      </select>
                      {selectedApptStudent?.disabilities && selectedApptStudent.disabilities.length > 0 && (
                        <div className="mt-1.5">
                          <DisabilityPictograms
                            disabilities={selectedApptStudent.disabilities}
                            studentName={selectedApptStudent.name}
                            highContrast={highContrast}
                          />
                        </div>
                      )}
                    </>
                  </div>
                )}
                <div>
                  <label htmlFor="appt-prof" className="block text-xs font-semibold mb-1">
                    Profissional Desejado
                  </label>
                  <select
                    id="appt-prof"
                    name="appt_professional_id"
                    value={apptProfessionalId}
                    onChange={(e) => setApptProfessionalId(e.target.value)}
                    className={cls}
                  >
                    <option value="">A definir pela equipe AEE</option>
                    {professionals.map((p) => (
                      <option key={p.employee_id} value={p.employee_id}>
                        {p.name} ({EMPLOYEE_ROLE_LABELS[p.role] || p.role})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="appt-date" className="block text-xs font-semibold mb-1">
                    Data *
                  </label>
                  <input
                    id="appt-date"
                    name="appt_date"
                    type="date"
                    value={apptDate}
                    onChange={(e) => setApptDate(e.target.value)}
                    className={cls}
                    required
                  />
                </div>
                <div>
                  <label htmlFor="appt-start" className="block text-xs font-semibold mb-1">
                    Início (HH:MM) *
                  </label>
                  <input
                    id="appt-start"
                    name="appt_start"
                    type="time"
                    value={apptStart}
                    onChange={(e) => setApptStart(e.target.value)}
                    className={cls}
                    required
                  />
                </div>
                <div>
                  <label htmlFor="appt-end" className="block text-xs font-semibold mb-1">
                    Término (HH:MM) *
                  </label>
                  <input
                    id="appt-end"
                    name="appt_end"
                    type="time"
                    value={apptEnd}
                    onChange={(e) => setApptEnd(e.target.value)}
                    className={cls}
                    required
                  />
                </div>
              </div>
              <div>
                <label htmlFor="appt-just" className="block text-xs font-semibold mb-1">
                  Justificativa / Motivo do Chamado *
                </label>
                <textarea
                  id="appt-just"
                  name="appt_justification"
                  rows={2}
                  value={apptJustification}
                  onChange={(e) => setApptJustification(e.target.value)}
                  placeholder="Descreva a necessidade (ex.: intérprete de Libras para prova, reunião sobre PEI...)"
                  className={cls}
                  required
                />
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="submit"
                  disabled={busy}
                  className="inline-flex items-center gap-2 px-4 py-2.5 min-h-[44px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48] disabled:opacity-60"
                >
                  <Send size={14} aria-hidden />
                  Confirmar Solicitação de Agendamento
                </button>
                {selectedSlotId && (
                  <button
                    type="button"
                    onClick={() => setSelectedSlotId("")}
                    className="px-3 py-2 min-h-[44px] rounded-lg border border-slate-300 text-xs font-semibold"
                  >
                    Limpar horário selecionado
                  </button>
                )}
              </div>
            </ValidatedForm>
          </div>
  );

  const inboxCard = (
          <div className={cardClass(highContrast)}>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <h2 className="text-sm font-bold">
                {isAeeTeam
                  ? `Pedidos recebidos (${pendingCount} ${pendingCount === 1 ? "pendente" : "pendentes"})`
                  : `Meus agendamentos e chamados (${appointments.length})`}
              </h2>
              {isAeeTeam && (
                <div className="flex items-center gap-2 text-xs">
                  <label htmlFor="appt-status-filter" className="text-xs font-semibold">
                    Mostrar
                  </label>
                  <select
                    id="appt-status-filter"
                    name="appt_status_filter"
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    className="px-2.5 py-1.5 min-h-[40px] rounded-lg border border-slate-300 bg-white text-[#1A2332] font-semibold"
                  >
                    <option value="PENDENTE">Pendentes</option>
                    <option value="CONFIRMADO">Confirmados</option>
                    <option value="CONCLUIDO">Concluídos</option>
                    <option value="CANCELADO">Recusados / cancelados</option>
                    <option value="">Todos</option>
                  </select>
                </div>
              )}
            </div>
            {visibleAppointments.length === 0 ? (
              <p className="text-xs opacity-80">
                {isAeeTeam && statusFilter === "PENDENTE"
                  ? "Nenhum pedido aguardando resposta."
                  : "Nenhum agendamento registrado até o momento."}
              </p>
            ) : (
              <div className="space-y-3 max-h-[520px] overflow-y-auto pr-1">
                {visibleAppointments.map((ap) => (
                  <article
                    key={ap.appointment_id}
                    className="p-3 rounded-lg border border-slate-200 text-xs space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-bold">
                        {SERVICE_REQUEST_LABELS[ap.requested_service] || ap.requested_service} ·{" "}
                        {formatDatePtBr(ap.appointment_date)} ({ap.start_time}–{ap.end_time})
                      </span>
                      <span
                        className={`px-2 py-0.5 rounded-full font-bold ${
                          ap.status === "CONFIRMADO"
                            ? "bg-emerald-100 text-emerald-900"
                            : ap.status === "CANCELADO"
                            ? "bg-red-100 text-red-900"
                            : "bg-amber-100 text-amber-900"
                        }`}
                      >
                        {APPOINTMENT_STATUS_LABELS[ap.status] || ap.status}
                      </span>
                    </div>
                    <p>
                      <strong>Solicitante:</strong> {ap.requester_name} (
                      {ROLE_LABELS[ap.requester_role] || ap.requester_role})
                    </p>
                    {ap.student_name && (
                      <div className="flex flex-wrap items-center gap-1.5">
                        <strong>Estudante:</strong>
                        <span>{ap.student_name}</span>
                        <DisabilityPictograms
                          disabilities={ap.disabilities}
                          studentName={ap.student_name}
                          highContrast={highContrast}
                        />
                      </div>
                    )}
                    <p>
                      <strong>Justificativa:</strong> {ap.justification}
                    </p>
                    {ap.team_response && (
                      <p className="text-[#0F4C5C] font-semibold">
                        Retorno AEE: {ap.team_response}
                      </p>
                    )}

                    {viewerRole === "AEE_TEACHER" && (
                      <div className="pt-2 border-t border-slate-200 space-y-2">
                        <label
                          htmlFor={`appt-resp-${ap.appointment_id}`}
                          className="block text-[11px] font-semibold"
                        >
                          Parecer / retorno da equipe AEE
                        </label>
                        <input
                          id={`appt-resp-${ap.appointment_id}`}
                          name={`appt_response_${ap.appointment_id}`}
                          type="text"
                          value={responseDrafts[ap.appointment_id] ?? ap.team_response ?? ""}
                          onChange={(e) =>
                            setResponseDrafts((prev) => ({
                              ...prev,
                              [ap.appointment_id]: e.target.value,
                            }))
                          }
                          placeholder="Parecer / observação da equipe AEE..."
                          className="w-full px-2.5 py-1.5 rounded border border-slate-300 text-xs"
                        />
                        <div className="flex flex-wrap gap-1.5">
                          <button
                            type="button"
                            onClick={() => handleUpdateAppointment(ap.appointment_id, "CONFIRMADO")}
                            className="px-2.5 py-1.5 rounded bg-[#047857] text-white font-bold"
                          >
                            Confirmar
                          </button>
                          <button
                            type="button"
                            onClick={() => handleUpdateAppointment(ap.appointment_id, "CONCLUIDO")}
                            className="px-2.5 py-1.5 rounded bg-[#1B4F8A] text-white font-bold"
                          >
                            Concluir
                          </button>
                          <button
                            type="button"
                            onClick={() => handleUpdateAppointment(ap.appointment_id, "CANCELADO")}
                            className="px-2.5 py-1.5 rounded bg-[#B45309] text-white font-bold"
                          >
                            {ap.status === "PENDENTE" ? "Recusar" : "Cancelar"}
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteApptId(ap.appointment_id)}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-red-100 text-red-800 font-bold"
                          >
                            <Trash2 size={12} aria-hidden /> Excluir
                          </button>
                        </div>
                      </div>
                    )}
                  </article>
                ))}
              </div>
            )}
          </div>
  );

  return (
    <div className="space-y-4">
      {/* Navegação interna (ocultável quando parent já oferece abas planas — FE-17) e alternador opcional */}
      {!hideInternalTabs && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          {!hideInternalTabs && (
            <div className="flex flex-wrap gap-2" role="tablist"
            onKeyDown={handleTabListKeyDown} aria-label="Canais de atendimento AEE">
              {allowedTabs.includes("AGENDAMENTOS") && (
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === "AGENDAMENTOS"}
                  tabIndex={activeTab === "AGENDAMENTOS" ? 0 : -1}
                  onClick={() => setSubTab("AGENDAMENTOS")}
                  className={`inline-flex items-center gap-2 px-4 py-2 min-h-[44px] rounded-lg text-xs font-bold transition-colors ${
                    activeTab === "AGENDAMENTOS"
                      ? "bg-[#0F4C5C] text-white"
                      : "bg-white text-[#1A2332] border border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  <CalendarClock size={15} aria-hidden />
                  Agendamentos & Chamados ({appointments.length})
                </button>
              )}
              {allowedTabs.includes("MENSAGENS") && (
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === "MENSAGENS"}
                  tabIndex={activeTab === "MENSAGENS" ? 0 : -1}
                  onClick={() => setSubTab("MENSAGENS")}
                  className={`inline-flex items-center gap-2 px-4 py-2 min-h-[44px] rounded-lg text-xs font-bold transition-colors ${
                    activeTab === "MENSAGENS"
                      ? "bg-[#0F4C5C] text-white"
                      : "bg-white text-[#1A2332] border border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  <MessageSquare size={15} aria-hidden />
                  Mensagens AEE ({messages.length})
                </button>
              )}
              {allowedTabs.includes("DOCUMENTOS") && (
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === "DOCUMENTOS"}
                  tabIndex={activeTab === "DOCUMENTOS" ? 0 : -1}
                  onClick={() => setSubTab("DOCUMENTOS")}
                  className={`inline-flex items-center gap-2 px-4 py-2 min-h-[44px] rounded-lg text-xs font-bold transition-colors ${
                    activeTab === "DOCUMENTOS"
                      ? "bg-[#0F4C5C] text-white"
                      : "bg-white text-[#1A2332] border border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  <FileUp size={15} aria-hidden />
                  {isAeeTeam
                    ? `Materiais e Documentos (${documents.length})`
                    : `Enviar Documentos / Materiais (${documents.length})`}
                </button>
              )}
            </div>
          )}

        </div>
      )}

      {/* ABA 1: AGENDAMENTOS E SLOTS */}
      {activeTab === "AGENDAMENTOS" &&
        (isAeeTeam ? (
          // IA-07: a tarefa principal da equipe é responder pedidos; publicar horários fica no mesmo
          // lugar; registrar um pedido em nome de alguém é ação secundária
          <div className="space-y-4">
            {inboxCard}
            {slotPublisher}
            <details className={cardClass(highContrast)}>
              <summary className="cursor-pointer text-sm font-bold min-h-[44px] flex items-center">
                Registrar um pedido em nome de família ou docente
              </summary>
              <div className="mt-3">{requestCard}</div>
            </details>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {requestCard}
            {inboxCard}
          </div>
        ))}

      {/* ABA 2: MENSAGENS */}
      {activeTab === "MENSAGENS" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <ValidatedForm onValidSubmit={handleSendMessage} className={cardClass(highContrast)}>
            <h2 className="text-sm font-bold mb-3">Enviar Mensagem</h2>
            <div className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <div>
                  {isScopedToSingleStudent && scopedStudentOption ? (
                    <>
                      <span className="block text-xs font-semibold mb-1">Estudante</span>
                      <div
                        className="px-3 py-2.5 min-h-[44px] rounded-lg border border-slate-200 bg-slate-50 text-xs font-semibold flex flex-wrap items-center gap-1.5"
                      >
                        <span>{scopedStudentOption.name}</span>
                      </div>
                    </>
                  ) : (
                    <>
                      <label htmlFor="msg-student" className="block text-xs font-semibold mb-1">
                        Estudante (opcional)
                      </label>
                      <select
                        id="msg-student"
                        name="msg_student_id"
                        value={msgStudentId}
                        onChange={(e) => setMsgStudentId(e.target.value)}
                        className={cls}
                      >
                        <option value="">Assunto geral</option>
                        {students.map((st) => (
                          <option key={st.student_id} value={st.student_id}>
                            {st.name}
                            {st.classroom ? ` — ${formatClassroomLabelPtBr(st.classroom)}` : ""}
                          </option>
                        ))}
                      </select>
                      {selectedMsgStudent?.disabilities && selectedMsgStudent.disabilities.length > 0 && (
                        <div className="mt-1.5">
                          <DisabilityPictograms
                            disabilities={selectedMsgStudent.disabilities}
                            studentName={selectedMsgStudent.name}
                            highContrast={highContrast}
                          />
                        </div>
                      )}
                    </>
                  )}
                </div>
                {viewerRole === "AEE_TEACHER" && (
                  <div>
                    <label htmlFor="msg-recipient" className="block text-xs font-semibold mb-1">
                      Destinatário
                    </label>
                    <select
                      id="msg-recipient"
                      name="msg_recipient_role"
                      value={msgRecipientRole}
                      onChange={(e) => setMsgRecipientRole(e.target.value as AEERequesterRole)}
                      className={cls}
                    >
                      <option value="PARENT">Pais / Responsável</option>
                      <option value="TEACHER">Professor Regente</option>
                      <option value="STUDENT">Estudante</option>
                    </select>
                  </div>
                )}
              </div>
              <div>
                <label htmlFor="msg-subj" className="block text-xs font-semibold mb-1">
                  Assunto *
                </label>
                <input
                  id="msg-subj"
                  name="msg_subject"
                  type="text"
                  value={msgSubject}
                  onChange={(e) => setMsgSubject(e.target.value)}
                  placeholder="Ex.: Alinhamento de avaliação adaptada"
                  className={cls}
                  required
                />
              </div>
              <div>
                <label htmlFor="msg-body" className="block text-xs font-semibold mb-1">
                  Mensagem *
                </label>
                <textarea
                  id="msg-body"
                  name="msg_content"
                  rows={4}
                  value={msgContent}
                  onChange={(e) => setMsgContent(e.target.value)}
                  placeholder="Escreva sua mensagem para a equipe..."
                  className={cls}
                  required
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="inline-flex items-center gap-2 px-4 py-2.5 min-h-[44px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48]"
              >
                <Send size={14} aria-hidden />
                Enviar Mensagem
              </button>
            </div>
          </ValidatedForm>

          <div className={cardClass(highContrast)}>
            <h2 className="text-sm font-bold mb-3">Histórico de Mensagens ({messages.length})</h2>
            {messages.length === 0 ? (
              <p className="text-xs opacity-80">Nenhuma mensagem registrada.</p>
            ) : (
              <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
                {messages.map((m) => (
                  <article
                    key={m.message_id}
                    className="p-3 rounded-lg border border-slate-200 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold">{m.subject}</span>
                      {m.is_read ? (
                        <span className="inline-flex items-center gap-1 text-emerald-700 font-bold">
                          <CheckCircle size={12} aria-hidden /> Lida
                        </span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => handleMarkRead(m.message_id)}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-blue-100 text-blue-900 font-bold"
                        >
                          <Check size={12} aria-hidden /> Marcar lida
                        </button>
                      )}
                    </div>
                    <p className="opacity-75">
                      De: {m.sender_name} ({ROLE_LABELS[m.sender_role] || m.sender_role}) → Para:{" "}
                      {ROLE_LABELS[m.recipient_role] || m.recipient_role}
                      {m.student_name ? ` · Aluno: ${m.student_name}` : ""}
                    </p>
                    <p>{m.content}</p>
                  </article>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ABA 3: DOCUMENTOS E MATERIAIS DIDÁTICOS */}
      {activeTab === "DOCUMENTOS" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <ValidatedForm onValidSubmit={handleUploadDocument} className={cardClass(highContrast)}>
            <h2 className="text-sm font-bold mb-1">
              {isAeeTeam
                ? "Publicar Material Didático Adaptado ou Documento Pedagógico"
                : "Enviar Material Didático para Adaptação / Documento"}
            </h2>
            <p className="text-[11px] opacity-80 mb-3">
              {isAeeTeam
                ? "Use este canal para compartilhar materiais acessibilizados com docentes e famílias. Laudos médicos oficiais devem ser anexados na ficha em Estudantes AEE (sincronizada com a Secretaria)."
                : "Envie atividades, provas ou materiais para adaptação acessível pela equipe do AEE."}
            </p>
            <div className="space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <div>
                  {isScopedToSingleStudent && scopedStudentOption ? (
                    <>
                      <span className="block text-xs font-semibold mb-1">Estudante</span>
                      <div
                        className="px-3 py-2.5 min-h-[44px] rounded-lg border border-slate-200 bg-slate-50 text-xs font-semibold flex flex-wrap items-center gap-1.5"
                      >
                        <span>{scopedStudentOption.name}</span>
                      </div>
                    </>
                  ) : (
                    <>
                      <label htmlFor="doc-student" className="block text-xs font-semibold mb-1">
                        Estudante
                      </label>
                      <select
                        id="doc-student"
                        name="doc_student_id"
                        value={docStudentId}
                        onChange={(e) => setDocStudentId(e.target.value)}
                        className={cls}
                      >
                        <option value="">Geral / Uso institucional</option>
                        {students.map((st) => (
                          <option key={st.student_id} value={st.student_id}>
                            {st.name}
                            {st.classroom ? ` — ${formatClassroomLabelPtBr(st.classroom)}` : ""}
                          </option>
                        ))}
                      </select>
                      {selectedDocStudent?.disabilities && selectedDocStudent.disabilities.length > 0 && (
                        <div className="mt-1.5">
                          <DisabilityPictograms
                            disabilities={selectedDocStudent.disabilities}
                            studentName={selectedDocStudent.name}
                            highContrast={highContrast}
                          />
                        </div>
                      )}
                    </>
                  )}
                </div>
                <div>
                  <label htmlFor="doc-subj" className="block text-xs font-semibold mb-1">
                    Disciplina (opcional)
                  </label>
                  <input
                    id="doc-subj"
                    name="doc_subject_name"
                    type="text"
                    value={docSubjectName}
                    onChange={(e) => setDocSubjectName(e.target.value)}
                    placeholder="Ex.: Matemática / Biologia"
                    className={cls}
                  />
                </div>
              </div>

              <div>
                <label htmlFor="doc-title" className="block text-xs font-semibold mb-1">
                  Título do Documento / Material *
                </label>
                <input
                  id="doc-title"
                  name="doc_title"
                  type="text"
                  value={docTitle}
                  onChange={(e) => setDocTitle(e.target.value)}
                  placeholder="Ex.: Prova de Álgebra para ampliação de fonte e Braile"
                  className={cls}
                  required
                />
              </div>

              <div>
                <label htmlFor="doc-just" className="block text-xs font-semibold mb-1">
                  Justificativa / Orientações de Adaptação
                </label>
                <textarea
                  id="doc-just"
                  name="doc_justification"
                  rows={2}
                  value={docJustification}
                  onChange={(e) => setDocJustification(e.target.value)}
                  placeholder="Ex.: Necessita texto ampliado fonte 20pt e contraste elevado até sexta-feira."
                  className={cls}
                />
              </div>

              <div>
                <label
                  htmlFor="doc-upload-input"
                  className="inline-flex items-center gap-2 px-4 py-2.5 min-h-[44px] rounded-lg bg-[#1B4F8A] text-white text-xs font-bold cursor-pointer hover:bg-[#143B66]"
                >
                  <FileUp size={15} aria-hidden />
                  <span>
                    {docFile
                      ? `Selecionado: ${docFile.file_name}`
                      : "Selecionar Arquivo (PDF/PNG/JPEG/TXT/DOCX)"}
                  </span>
                  <input
                    id="doc-upload-input"
                    name="doc_file"
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg,.txt,.docx"
                    onChange={handleDocumentFileSelect}
                    className="sr-only"
                  />
                </label>
              </div>

              <button
                type="submit"
                disabled={busy}
                className="inline-flex items-center gap-2 px-4 py-2.5 min-h-[44px] rounded-lg bg-[#0F4C5C] text-white text-xs font-bold hover:bg-[#0B3B48]"
              >
                <Send size={14} aria-hidden />
                {isAeeTeam ? "Publicar Material / Documento" : "Enviar Material / Documento para o AEE"}
              </button>
            </div>
          </ValidatedForm>

          <div className={cardClass(highContrast)}>
            <h2 className="text-sm font-bold mb-3">
              Repositório de Materiais & Documentos ({documents.length})
            </h2>
            {documents.length === 0 ? (
              <p className="text-xs opacity-80">Nenhum documento enviado até o momento.</p>
            ) : (
              <div className="space-y-3 max-h-[440px] overflow-y-auto pr-1">
                {documents.map((doc) => (
                  <article
                    key={doc.doc_id}
                    className="p-3 rounded-lg border border-slate-200 text-xs space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-bold">{doc.title}</span>
                      <span className="px-2 py-0.5 rounded-full bg-blue-100 text-blue-900 font-bold">
                        {DOC_ACCESS_STATUS_LABELS[doc.accessibility_status] ||
                          doc.accessibility_status}
                      </span>
                    </div>
                    <p className="opacity-80">
                      Arquivo: <strong>{doc.file_name}</strong> · Remetente: {doc.sender_name}
                      {doc.student_name ? ` · Aluno: ${doc.student_name}` : ""}
                      {doc.subject_name ? ` · ${doc.subject_name}` : ""}
                    </p>
                    {doc.justification && (
                      <p>
                        <strong>Justificativa:</strong> {doc.justification}
                      </p>
                    )}
                    {doc.accessible_notes && (
                      <p className="text-emerald-800 font-semibold">
                        Devolutiva AEE: {doc.accessible_notes}
                      </p>
                    )}
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => void tracesApi.downloadAEEDocument(doc.doc_id, doc.file_name)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-slate-100 text-[#1A2332] font-bold hover:bg-slate-200"
                      >
                        <Download size={13} aria-hidden /> Baixar
                      </button>

                      {viewerRole === "AEE_TEACHER" && (
                        <>
                          <label htmlFor={`doc-notes-${doc.doc_id}`} className="sr-only">
                            Notas da acessibilização do documento {doc.title}
                          </label>
                          <input
                            id={`doc-notes-${doc.doc_id}`}
                            name={`doc_access_notes_${doc.doc_id}`}
                            type="text"
                            value={docAccessNotesDraft[doc.doc_id] ?? doc.accessible_notes ?? ""}
                            onChange={(e) =>
                              setDocAccessNotesDraft((prev) => ({
                                ...prev,
                                [doc.doc_id]: e.target.value,
                              }))
                            }
                            placeholder="Notas da acessibilização..."
                            className="flex-1 min-w-[140px] px-2 py-1 rounded border border-slate-300"
                          />
                          <button
                            type="button"
                            onClick={() => void handleUpdateDocStatus(doc.doc_id, "EM_ADAPTACAO")}
                            className="px-2 py-1 rounded bg-[#B45309] text-white font-bold"
                          >
                            Em Adaptação
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleUpdateDocStatus(doc.doc_id, "ACESSIBILIZADO")}
                            className="px-2 py-1 rounded bg-[#047857] text-white font-bold"
                          >
                            Concluir Acessibilização
                          </button>
                        </>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      <ConfirmDialog
        open={confirmDeleteApptId !== null}
        destructive
        title="Cancelar e excluir agendamento?"
        description="Esta ação remove definitivamente o agendamento selecionado e libera o horário correspondente."
        confirmLabel="Sim, Excluir"
        onConfirm={() => void executeDeleteAppointment()}
        onCancel={() => setConfirmDeleteApptId(null)}
      />
    </div>
  );
}
