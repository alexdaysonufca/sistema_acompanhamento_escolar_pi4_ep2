/**
 * Cliente HTTP da API TrAcEs
 * Comunicação assíncrona com o backend Python REST (http://127.0.0.1:8000)
 */

import {
  AuthResponse,
  ParentDependentSummary,
  ReportCardResponse,
  DetailedAssessmentsResponse,
  AttendanceCalendarResponse,
  AnnouncementItem,
  CreateAnnouncementPayload,
  UpdateAnnouncementPayload,
  ClassroomScope,
  AssessmentDetailItem,
  BulkGradePayload,
  BulkAttendancePayload,
  TeacherClassroomGradesResponse,
  TeacherScheduleApiResponse,
  TeacherAttendanceDayResponse,
  TeacherConsolidatedAttendanceResponse,
  TeacherMonthlyAttendanceResponse,
  SecretariaCatalog,
  SecretariaStudent,
  SecretariaStudentPayload,
  RHCatalog,
  EmployeeItem,
  EmployeePayload,
  MedicalReportItem,
  MedicalReportUploadPayload,
  AEECatalog,
  AEEProfessional,
  AEEProfessionalSchedule,
  AEEProfessionalSchedulePayload,
  AEESupportType,
  AEESupportTypePayload,
  AEEStudentItem,
  AEEStudentEnrollmentPayload,
  AEEDisabilityProfileSyncPayload,
  AEEStudentSchedule,
  AEEStudentSchedulePayload,
  AEEAvailabilitySlot,
  AEEAvailabilitySlotPayload,
  AEEAppointment,
  AEEAppointmentCreatePayload,
  AEEAppointmentUpdatePayload,
  AEEMessage,
  AEEMessagePayload,
  AEEDocumentItem,
  AEEDocumentUploadPayload,
  AEESessionLog,
  AEESessionPayload,
  AEEAttendanceReport,
  PEIPlan,
  PEIPlanPayload,
  PEIAnnualReport,
  PEIAnnualReportPayload,
  InclusivePractice,
  InclusivePracticePayload,
  FinalStrategyReport,
  FinalStrategyReportPayload,
} from "../types/api";

const API_BASE_URL = "/api";
const FALLBACK_BASE_URL = "http://127.0.0.1:8000/api";
const AUTH_TOKEN_KEY = "traces_auth_token";
const AUTH_USER_KEY = "traces_auth_user";

export function getAuthToken(): string | null {
  try {
    return typeof window !== "undefined" ? window.sessionStorage.getItem(AUTH_TOKEN_KEY) : null;
  } catch {
    return null;
  }
}

export function getAuthUser(): AuthResponse["user"] | null {
  try {
    const raw =
      typeof window !== "undefined" ? window.sessionStorage.getItem(AUTH_USER_KEY) : null;
    return raw ? (JSON.parse(raw) as AuthResponse["user"]) : null;
  } catch {
    return null;
  }
}

export function setAuthSession(auth: AuthResponse): void {
  try {
    if (typeof window !== "undefined") {
      window.sessionStorage.setItem(AUTH_TOKEN_KEY, auth.token);
      window.sessionStorage.setItem(AUTH_USER_KEY, JSON.stringify(auth.user));
    }
  } catch {
    // Ignora falhas de quota/modo privado
  }
}

export function clearAuthSession(): void {
  try {
    if (typeof window !== "undefined") {
      window.sessionStorage.removeItem(AUTH_TOKEN_KEY);
      window.sessionStorage.removeItem(AUTH_USER_KEY);
    }
  } catch {
    // Ignora falhas de modo privado
  }
}

function buildAuthHeader(): Record<string, string> {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export class ApiRequestError extends Error {
  readonly status: number;
  readonly fieldErrors: Record<string, string>;

  constructor(message: string, status: number, fieldErrors: Record<string, string> = {}) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

async function fetchWithFallback(endpoint: string, options: RequestInit = {}): Promise<Response> {
  const tryFetch = async (baseUrl: string): Promise<Response> =>
    fetch(`${baseUrl}${endpoint}`, options);

  try {
    return await tryFetch(API_BASE_URL);
  } catch {
    // Se /api falhar (ex: rodando build dist/ sem proxy Vite), tenta URL direta do backend Python
    return tryFetch(FALLBACK_BASE_URL);
  }
}

/**
 * Sessão expirada ou ausente (401). O App registra um tratador que limpa a sessão e volta para a
 * tela de entrada com o aviso "Sua sessão expirou" (IA-01 / FE-01).
 */
let sessionExpiredHandler: (() => void) | null = null;

export function onSessionExpired(handler: (() => void) | null): void {
  sessionExpiredHandler = handler;
}

/**
 * FE-24: mensagem que o usuário vê para cada tipo de falha. O texto técnico do servidor vai só
 * para o console. Mensagens de regra de negócio (400/404/409 e 403 específicos) vêm do campo
 * `mensagem` da API, já escrito para o usuário.
 */
export function friendlyErrorMessage(status: number, data: any): string {
  const serverMessage: string = (data && (data.mensagem || data.error)) || "";
  const technical = /\/api\/|Bearer|Authorization|Perfil '/i.test(serverMessage);
  if (status === 401) {
    return "Sua sessão expirou ou não está ativa. Entre novamente para continuar.";
  }
  if (status === 403) {
    return technical || !serverMessage
      ? "Seu perfil não tem acesso a esta informação."
      : serverMessage;
  }
  if (status >= 500 || status === 0) {
    return "Não foi possível concluir a operação agora. Tente novamente em instantes.";
  }
  return technical || !serverMessage ? `Não foi possível concluir a operação (código ${status}).` : serverMessage;
}

function handleUnauthorized(endpoint: string): void {
  if (endpoint === "/auth/login") return;
  clearAuthSession();
  sessionExpiredHandler?.();
}

async function triggerBinaryDownload(
  endpoint: string,
  fileName: string,
  errorPrefix: string
): Promise<void> {
  const res = await fetchWithFallback(endpoint, {
    method: "GET",
    headers: { Accept: "*/*", ...buildAuthHeader() },
  });
  if (!res.ok) {
    const errData = await res.json().catch(() => ({}));
    console.error(`[TrAcEs API Error] ${errorPrefix} (HTTP ${res.status}):`, errData?.error || res.statusText);
    if (res.status === 401) handleUnauthorized(endpoint);
    throw new Error(friendlyErrorMessage(res.status, errData));
  }
  const blob = await res.blob();
  const blobUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
}

async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const defaultHeaders: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "application/json",
    ...buildAuthHeader(),
  };

  let res: Response;
  try {
    res = await fetchWithFallback(endpoint, {
      ...options,
      headers: {
        ...defaultHeaders,
        ...options.headers,
      },
    });
  } catch (err: any) {
    console.error(`[TrAcEs API Error] Falha de rede em ${endpoint}:`, err?.message);
    throw new ApiRequestError(friendlyErrorMessage(0, null), 0);
  }

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ error: res.statusText }));
    console.error(`[TrAcEs API Error] ${endpoint} (HTTP ${res.status}):`, errorData?.error);
    if (res.status === 401) {
      handleUnauthorized(endpoint);
    }
    const fieldErrors: Record<string, string> =
      errorData?.errors && typeof errorData.errors === "object" ? errorData.errors : {};
    const detail = Object.values(fieldErrors).join(" ");
    const base = friendlyErrorMessage(res.status, errorData);
    const msg = detail && res.status === 400 ? `${base} ${detail}` : base;
    throw new ApiRequestError(msg, res.status, fieldErrors);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return await res.json();
}

export const tracesApi = {
  // Autenticação JWT (PBKDF2 + HS256)
  /** Entrada com e-mail e senha; o perfil vem da conta (o campo `role` é opcional na API). */
  login: async (email: string, password: string): Promise<AuthResponse> => {
    const auth = await request<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    if (auth?.token) {
      setAuthSession(auth);
    }
    return auth;
  },

  logout: (): void => {
    clearAuthSession();
  },

  /** Estado público da API: modo de autenticação e se as contas de demonstração estão ativas. */
  getHealth: async (): Promise<{ auth_mode?: string; demo_accounts?: boolean; school_name?: string }> => {
    try {
      return await request<{ auth_mode?: string; demo_accounts?: boolean; school_name?: string }>("/health");
    } catch {
      return {};
    }
  },

  getAuthMe: async (): Promise<{ user: AuthResponse["user"]; auth_mode?: string }> => {
    return request<{ user: AuthResponse["user"]; auth_mode?: string }>("/auth/me");
  },

  getOpenApiSummary: async (): Promise<{
    pathCount: number;
    operationCount: number;
    version: string;
  } | null> => {
    const urls = ["/openapi.json", "http://127.0.0.1:8000/openapi.json"];
    for (const url of urls) {
      try {
        const res = await fetch(url, { headers: { Accept: "application/json" } });
        if (!res.ok) continue;
        const spec = await res.json();
        const paths = spec?.paths || {};
        const pathKeys = Object.keys(paths);
        let operationCount = 0;
        for (const p of pathKeys) {
          const methods = Object.keys(paths[p] || {}).filter((m) =>
            ["get", "post", "put", "delete", "patch"].includes(m.toLowerCase())
          );
          operationCount += methods.length;
        }
        return {
          pathCount: pathKeys.length,
          operationCount,
          version: spec?.info?.version || "1.0.0",
        };
      } catch {
        // Tenta fallback
      }
    }
    return null;
  },

  // Responsável: Dependentes
  /** Dependentes do responsável logado (ou o próprio estudante); a API usa o token. */
  getDependents: async (parentId?: number): Promise<ParentDependentSummary[]> => {
    const query = parentId !== undefined ? `?parent_id=${parentId}` : "";
    return request<ParentDependentSummary[]>(`/parent/dependents${query}`);
  },
  getParentDependents: async (parentId: number = 1): Promise<ParentDependentSummary[]> => {
    return request<ParentDependentSummary[]>(`/parent/dependents?parent_id=${parentId}`);
  },

  // Responsável: Boletim Escolar
  getReportCard: async (studentId: number, year: number = 2026): Promise<ReportCardResponse> => {
    return request<ReportCardResponse>(`/students/${studentId}/report-card?year=${year}`);
  },

  // Responsável: Notas Detalhadas
  getDetailedAssessments: async (
    studentId: number,
    subject: string = "Matemática",
    year: number = 2026
  ): Promise<DetailedAssessmentsResponse> => {
    return request<DetailedAssessmentsResponse>(
      `/students/${studentId}/assessments?subject=${encodeURIComponent(subject)}&year=${year}`
    );
  },

  // Responsável: Frequência e Calendário
  getAttendanceCalendar: async (
    studentId: number,
    subject: string = "Matemática",
    month: number = 3,
    year: number = 2026
  ): Promise<AttendanceCalendarResponse> => {
    return request<AttendanceCalendarResponse>(
      `/students/${studentId}/attendance?subject=${encodeURIComponent(subject)}&month=${month}&year=${year}`
    );
  },

  // Responsável: Mural de Avisos
  getAnnouncements: async (studentId?: number, parentId?: number): Promise<AnnouncementItem[]> => {
    const params = new URLSearchParams();
    if (studentId) params.append("student_id", String(studentId));
    if (parentId) params.append("parent_id", String(parentId));
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<AnnouncementItem[]>(`/parent/announcements${qs}`);
  },

  // Responsável: Marcar Aviso como Lido
  markAnnouncementAsRead: async (announcementId: number): Promise<{ status: string; is_read: boolean; message: string }> => {
    return request<{ status: string; is_read: boolean; message: string }>(
      `/parent/announcements/${announcementId}/read`,
      { method: "POST" }
    );
  },

  // Docente: Escopo de Turmas e Estudantes
  getTeacherClasses: async (teacherId: number = 1): Promise<ClassroomScope[]> => {
    return request<ClassroomScope[]>(`/teacher/classes?teacher_id=${teacherId}`);
  },

  // Docente: Listagem de Avaliações por Disciplina e Bimestre
  getAssessments: async (
    subject: string = "Matemática",
    bimester?: string,
    year: number = 2026
  ): Promise<AssessmentDetailItem[]> => {
    const qBim = bimester && bimester !== "Consolidado" && bimester !== "Todas" ? `&bimester=${encodeURIComponent(bimester)}` : "";
    return request<AssessmentDetailItem[]>(`/teacher/assessments?subject=${encodeURIComponent(subject)}&year=${year}${qBim}`);
  },

  // Docente: Listagem de Avisos e Comunicados da Turma
  getTeacherAnnouncements: async (classroomId?: number, teacherId?: number): Promise<AnnouncementItem[]> => {
    const params = new URLSearchParams();
    if (classroomId) params.append("classroom_id", String(classroomId));
    if (teacherId) params.append("teacher_id", String(teacherId));
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<AnnouncementItem[]>(`/teacher/announcements${qs}`);
  },

  // Docente: Criar Novo Aviso / Comunicado
  createAnnouncement: async (
    payload: CreateAnnouncementPayload
  ): Promise<{ status: string; message: string; announcement: AnnouncementItem }> => {
    return request<{ status: string; message: string; announcement: AnnouncementItem }>(
      "/teacher/announcements",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  // Docente: Editar Aviso Existente
  updateAnnouncement: async (
    announcementId: number,
    payload: UpdateAnnouncementPayload
  ): Promise<{ status: string; message: string; announcement: AnnouncementItem }> => {
    return request<{ status: string; message: string; announcement: AnnouncementItem }>(
      `/teacher/announcements/${announcementId}`,
      {
        method: "PUT",
        body: JSON.stringify(payload),
      }
    );
  },

  // Docente: Excluir Aviso
  deleteAnnouncement: async (announcementId: number): Promise<void> => {
    await request<void>(`/teacher/announcements/${announcementId}`, {
      method: "DELETE",
    });
  },

  // Docente: Consulta Consolidada de Avaliações e Notas da Turma (elimina N+1 — FE-20)
  getTeacherClassroomGrades: async (
    classroomId: number,
    subject: string = "Matemática",
    year: number = 2026
  ): Promise<TeacherClassroomGradesResponse> => {
    return request<TeacherClassroomGradesResponse>(
      `/teacher/classrooms/${classroomId}/grades?subject=${encodeURIComponent(subject)}&year=${year}`
    );
  },

  // Docente: Grade Horária e Exceções persistidas no SQLite (FE-16)
  getTeacherSchedules: async (
    classroomId: number,
    subject: string = "Matemática"
  ): Promise<TeacherScheduleApiResponse> => {
    return request<TeacherScheduleApiResponse>(
      `/teacher/schedules?classroom_id=${classroomId}&subject=${encodeURIComponent(subject)}`
    );
  },

  saveTeacherSchedules: async (payload: {
    classroom_id: number;
    subject: string;
    valid_from?: string | null;
    valid_until?: string | null;
    weekdays: { weekday: number; lessons_count: number }[];
  }): Promise<TeacherScheduleApiResponse> => {
    return request<TeacherScheduleApiResponse>("/teacher/schedules", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  createTeacherScheduleException: async (payload: {
    classroom_id: number;
    subject: string;
    exception_date: string;
    lessons_count: number;
    reason?: string | null;
  }): Promise<{
    exception_id: number;
    exception_date: string;
    lessons_count: number;
    reason?: string | null;
  }> => {
    return request("/teacher/schedules/exceptions", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  deleteTeacherScheduleException: async (exceptionId: number): Promise<void> => {
    await request<void>(`/teacher/schedules/exceptions/${exceptionId}`, {
      method: "DELETE",
    });
  },

  // Docente: Chamada Diária e Consolidado Mensal reais do SQLite (FE-16)
  getTeacherAttendanceByDate: async (
    classroomId: number,
    subject: string,
    date: string
  ): Promise<TeacherAttendanceDayResponse> => {
    return request<TeacherAttendanceDayResponse>(
      `/teacher/attendance?classroom_id=${classroomId}&subject=${encodeURIComponent(subject)}&date=${encodeURIComponent(date)}`
    );
  },

  getTeacherAttendanceMonthly: async (
    classroomId: number,
    subject: string,
    month: number,
    year: number
  ): Promise<TeacherMonthlyAttendanceResponse> => {
    return request<TeacherMonthlyAttendanceResponse>(
      `/teacher/attendance/monthly?classroom_id=${classroomId}&subject=${encodeURIComponent(subject)}&month=${month}&year=${year}`
    );
  },

  getTeacherAttendanceConsolidated: async (
    classroomId: number,
    subject: string,
    month: number,
    year: number
  ): Promise<TeacherConsolidatedAttendanceResponse> => {
    return request<TeacherConsolidatedAttendanceResponse>(
      `/teacher/attendance/consolidated?classroom_id=${classroomId}&subject=${encodeURIComponent(subject)}&month=${month}&year=${year}`
    );
  },

  // Docente: Lançamento de Notas em Lote
  saveBulkGrades: async (
    payload: BulkGradePayload
  ): Promise<{ status: string; message: string; records_created?: number }> => {
    return request<{ status: string; message: string; records_created?: number }>("/teacher/grades/bulk", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  // Docente: Registro de Chamada em Lote
  saveBulkAttendance: async (
    payload: BulkAttendancePayload
  ): Promise<{ status: string; message: string }> => {
    return request<{ status: string; message: string }>("/teacher/attendance/bulk", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  // Docente / Sistema: Adicionar Nova Avaliação Sequencial
  addAssessment: async (
    payload: {
      student_id?: number;
      subject: string;
      bimester: string;
      academic_year?: number;
      title?: string;
      assessment_type?: string;
      weight?: number;
      score?: number;
      description?: string;
      graded_by?: string;
    }
  ): Promise<{ status: string; assessment_id: number; title: string; seq_title?: string; message: string }> => {
    return request<{ status: string; assessment_id: number; title: string; seq_title?: string; message: string }>(
      "/teacher/assessments/add",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  // Docente / Sistema: Editar Avaliação Existente
  updateAssessment: async (
    assessmentId: number,
    payload: {
      title?: string;
      assessment_type?: string;
      weight?: number;
      description?: string;
      max_score?: number;
    }
  ): Promise<{ status: string; assessment_id: number; title: string; weight: number; type: string; message: string }> => {
    return request<{ status: string; assessment_id: number; title: string; weight: number; type: string; message: string }>(
      `/teacher/assessments/${assessmentId}`,
      {
        method: "PUT",
        body: JSON.stringify(payload),
      }
    );
  },

  // ─── Módulo Secretaria ─────────────────────────────────────────────────────
  getSecretariaCatalog: async (): Promise<SecretariaCatalog> => {
    return request<SecretariaCatalog>("/secretaria/catalog");
  },

  listSecretariaStudents: async (filters?: {
    q?: string;
    classroom_id?: number;
    disability_category?: string;
    accessibility_resource?: string;
    active?: boolean;
  }): Promise<SecretariaStudent[]> => {
    const params = new URLSearchParams();
    if (filters?.q) params.append("q", filters.q);
    if (filters?.classroom_id) params.append("classroom_id", String(filters.classroom_id));
    if (filters?.disability_category) params.append("disability_category", filters.disability_category);
    if (filters?.accessibility_resource) params.append("accessibility_resource", filters.accessibility_resource);
    if (filters?.active !== undefined) params.append("active", String(filters.active));
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<SecretariaStudent[]>(`/secretaria/students${qs}`);
  },

  getSecretariaStudent: async (studentId: number): Promise<SecretariaStudent> => {
    return request<SecretariaStudent>(`/secretaria/students/${studentId}`);
  },

  createSecretariaStudent: async (payload: SecretariaStudentPayload): Promise<SecretariaStudent> => {
    return request<SecretariaStudent>("/secretaria/students", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updateSecretariaStudent: async (
    studentId: number,
    payload: SecretariaStudentPayload
  ): Promise<SecretariaStudent> => {
    return request<SecretariaStudent>(`/secretaria/students/${studentId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  deleteSecretariaStudent: async (studentId: number): Promise<void> => {
    return request<void>(`/secretaria/students/${studentId}`, { method: "DELETE" });
  },

  enrollSecretariaStudent: async (
    studentId: number,
    classroomId: number,
    academicYear: number = 2026
  ): Promise<SecretariaStudent> => {
    return request<SecretariaStudent>(`/secretaria/students/${studentId}/enrollments`, {
      method: "POST",
      body: JSON.stringify({ classroom_id: classroomId, academic_year: academicYear }),
    });
  },

  uploadStudentMedicalReport: async (
    studentId: number,
    payload: MedicalReportUploadPayload
  ): Promise<MedicalReportItem> => {
    return request<MedicalReportItem>(`/secretaria/students/${studentId}/medical-report`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  deleteStudentMedicalReport: async (studentId: number, reportId: number): Promise<void> => {
    return request<void>(`/secretaria/students/${studentId}/medical-report/${reportId}`, {
      method: "DELETE",
    });
  },

  // ─── Módulo Recursos Humanos ───────────────────────────────────────────────
  getRHCatalog: async (): Promise<RHCatalog> => {
    return request<RHCatalog>("/rh/catalog");
  },

  listRHEmployees: async (filters?: {
    q?: string;
    role?: string;
    employment_link?: string;
    contract_type?: string;
    is_aee_teacher?: boolean;
    is_multifunctional_room_teacher?: boolean;
  }): Promise<EmployeeItem[]> => {
    const params = new URLSearchParams();
    if (filters?.q) params.append("q", filters.q);
    if (filters?.role) params.append("role", filters.role);
    if (filters?.employment_link) params.append("employment_link", filters.employment_link);
    if (filters?.contract_type) params.append("contract_type", filters.contract_type);
    if (filters?.is_aee_teacher !== undefined) params.append("is_aee_teacher", String(filters.is_aee_teacher));
    if (filters?.is_multifunctional_room_teacher !== undefined) {
      params.append("is_multifunctional_room_teacher", String(filters.is_multifunctional_room_teacher));
    }
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<EmployeeItem[]>(`/rh/employees${qs}`);
  },

  getRHEmployee: async (employeeId: number): Promise<EmployeeItem> => {
    return request<EmployeeItem>(`/rh/employees/${employeeId}`);
  },

  createRHEmployee: async (payload: EmployeePayload): Promise<EmployeeItem> => {
    return request<EmployeeItem>("/rh/employees", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updateRHEmployee: async (employeeId: number, payload: EmployeePayload): Promise<EmployeeItem> => {
    return request<EmployeeItem>(`/rh/employees/${employeeId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  deleteRHEmployee: async (employeeId: number): Promise<void> => {
    return request<void>(`/rh/employees/${employeeId}`, { method: "DELETE" });
  },

  uploadEmployeeMedicalReport: async (
    employeeId: number,
    payload: MedicalReportUploadPayload
  ): Promise<MedicalReportItem> => {
    return request<MedicalReportItem>(`/rh/employees/${employeeId}/medical-report`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  deleteEmployeeMedicalReport: async (employeeId: number, reportId: number): Promise<void> => {
    return request<void>(`/rh/employees/${employeeId}/medical-report/${reportId}`, {
      method: "DELETE",
    });
  },

  downloadMedicalReport: async (
    ownerKind: "secretaria/students" | "rh/employees" | "aee/students",
    ownerId: number,
    reportId: number,
    fileName: string
  ): Promise<void> => {
    await triggerBinaryDownload(
      `/${ownerKind}/${ownerId}/medical-report/${reportId}/download`,
      fileName || "laudo_medico",
      "Falha ao baixar laudo"
    );
  },

  // ─── Módulo AEE (Atendimento Educacional Especializado) ────────────────────
  getAEECatalog: async (): Promise<AEECatalog> => request<AEECatalog>("/aee/catalog"),

  listAEEProfessionals: async (): Promise<AEEProfessional[]> =>
    request<AEEProfessional[]>("/aee/professionals"),

  listAEEProfessionalSchedules: async (employeeId?: number): Promise<AEEProfessionalSchedule[]> => {
    const qs = employeeId ? `?employee_id=${employeeId}` : "";
    return request<AEEProfessionalSchedule[]>(`/aee/professionals/schedules${qs}`);
  },

  createAEEProfessionalSchedule: async (
    payload: AEEProfessionalSchedulePayload
  ): Promise<AEEProfessionalSchedule> =>
    request<AEEProfessionalSchedule>("/aee/professionals/schedules", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateAEEProfessionalSchedule: async (
    scheduleId: number,
    payload: AEEProfessionalSchedulePayload
  ): Promise<AEEProfessionalSchedule> =>
    request<AEEProfessionalSchedule>(`/aee/professionals/schedules/${scheduleId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteAEEProfessionalSchedule: async (scheduleId: number): Promise<void> =>
    request<void>(`/aee/professionals/schedules/${scheduleId}`, { method: "DELETE" }),

  listAEESupportTypes: async (activeOnly = false): Promise<AEESupportType[]> =>
    request<AEESupportType[]>(`/aee/support-types${activeOnly ? "?active_only=true" : ""}`),

  createAEESupportType: async (payload: AEESupportTypePayload): Promise<AEESupportType> =>
    request<AEESupportType>("/aee/support-types", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateAEESupportType: async (typeId: number, payload: AEESupportTypePayload): Promise<AEESupportType> =>
    request<AEESupportType>(`/aee/support-types/${typeId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteAEESupportType: async (typeId: number): Promise<void> =>
    request<void>(`/aee/support-types/${typeId}`, { method: "DELETE" }),

  listAEEStudents: async (filters?: {
    q?: string;
    status?: string;
    disability_category?: string;
  }): Promise<AEEStudentItem[]> => {
    const params = new URLSearchParams();
    if (filters?.q) params.append("q", filters.q);
    if (filters?.status) params.append("status", filters.status);
    if (filters?.disability_category) params.append("disability_category", filters.disability_category);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<AEEStudentItem[]>(`/aee/students${qs}`);
  },

  getAEEStudent: async (studentId: number): Promise<AEEStudentItem> =>
    request<AEEStudentItem>(`/aee/students/${studentId}`),

  enrollAEEStudent: async (payload: AEEStudentEnrollmentPayload): Promise<AEEStudentItem> =>
    request<AEEStudentItem>("/aee/students", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateAEEStudentEnrollment: async (
    studentId: number,
    payload: AEEStudentEnrollmentPayload
  ): Promise<AEEStudentItem> =>
    request<AEEStudentItem>(`/aee/students/${studentId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  removeAEEStudentEnrollment: async (studentId: number): Promise<void> =>
    request<void>(`/aee/students/${studentId}`, { method: "DELETE" }),

  syncAEEDisabilityProfile: async (
    studentId: number,
    payload: AEEDisabilityProfileSyncPayload
  ): Promise<AEEStudentItem> =>
    request<AEEStudentItem>(`/aee/students/${studentId}/disability-profile`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  uploadAEEMedicalReport: async (
    studentId: number,
    payload: MedicalReportUploadPayload
  ): Promise<MedicalReportItem> =>
    request<MedicalReportItem>(`/aee/students/${studentId}/medical-report`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteAEEMedicalReport: async (studentId: number, reportId: number): Promise<void> =>
    request<void>(`/aee/students/${studentId}/medical-report/${reportId}`, { method: "DELETE" }),

  listAEEStudentSchedules: async (studentId?: number, employeeId?: number): Promise<AEEStudentSchedule[]> => {
    const params = new URLSearchParams();
    if (studentId) params.append("student_id", String(studentId));
    if (employeeId) params.append("employee_id", String(employeeId));
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<AEEStudentSchedule[]>(`/aee/student-schedules${qs}`);
  },

  createAEEStudentSchedule: async (payload: AEEStudentSchedulePayload): Promise<AEEStudentSchedule> =>
    request<AEEStudentSchedule>("/aee/student-schedules", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateAEEStudentSchedule: async (
    itemId: number,
    payload: AEEStudentSchedulePayload
  ): Promise<AEEStudentSchedule> =>
    request<AEEStudentSchedule>(`/aee/student-schedules/${itemId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteAEEStudentSchedule: async (itemId: number): Promise<void> =>
    request<void>(`/aee/student-schedules/${itemId}`, { method: "DELETE" }),

  listAEESlots: async (availableOnly = false, serviceType?: string): Promise<AEEAvailabilitySlot[]> => {
    const params = new URLSearchParams();
    if (availableOnly) params.append("available_only", "true");
    if (serviceType) params.append("service_type", serviceType);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<AEEAvailabilitySlot[]>(`/aee/slots${qs}`);
  },

  createAEESlot: async (payload: AEEAvailabilitySlotPayload): Promise<AEEAvailabilitySlot> =>
    request<AEEAvailabilitySlot>("/aee/slots", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateAEESlot: async (slotId: number, payload: AEEAvailabilitySlotPayload): Promise<AEEAvailabilitySlot> =>
    request<AEEAvailabilitySlot>(`/aee/slots/${slotId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteAEESlot: async (slotId: number): Promise<void> =>
    request<void>(`/aee/slots/${slotId}`, { method: "DELETE" }),

  listAEEAppointments: async (filters?: {
    student_id?: number;
    requester_role?: string;
    status?: string;
  }): Promise<AEEAppointment[]> => {
    const params = new URLSearchParams();
    if (filters?.student_id) params.append("student_id", String(filters.student_id));
    if (filters?.requester_role) params.append("requester_role", filters.requester_role);
    if (filters?.status) params.append("status", filters.status);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<AEEAppointment[]>(`/aee/appointments${qs}`);
  },

  createAEEAppointment: async (payload: AEEAppointmentCreatePayload): Promise<AEEAppointment> =>
    request<AEEAppointment>("/aee/appointments", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateAEEAppointment: async (
    appointmentId: number,
    payload: AEEAppointmentUpdatePayload
  ): Promise<AEEAppointment> =>
    request<AEEAppointment>(`/aee/appointments/${appointmentId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteAEEAppointment: async (appointmentId: number): Promise<void> =>
    request<void>(`/aee/appointments/${appointmentId}`, { method: "DELETE" }),

  listAEEMessages: async (studentId?: number, role?: string): Promise<AEEMessage[]> => {
    const params = new URLSearchParams();
    if (studentId) params.append("student_id", String(studentId));
    if (role) params.append("role", role);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<AEEMessage[]>(`/aee/messages${qs}`);
  },

  createAEEMessage: async (payload: AEEMessagePayload): Promise<AEEMessage> =>
    request<AEEMessage>("/aee/messages", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  markAEEMessageRead: async (messageId: number): Promise<AEEMessage> =>
    request<AEEMessage>(`/aee/messages/${messageId}/read`, { method: "POST", body: "{}" }),

  deleteAEEMessage: async (messageId: number): Promise<void> =>
    request<void>(`/aee/messages/${messageId}`, { method: "DELETE" }),

  listAEEDocuments: async (studentId?: number, senderRole?: string): Promise<AEEDocumentItem[]> => {
    const params = new URLSearchParams();
    if (studentId) params.append("student_id", String(studentId));
    if (senderRole) params.append("sender_role", senderRole);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<AEEDocumentItem[]>(`/aee/documents${qs}`);
  },

  uploadAEEDocument: async (payload: AEEDocumentUploadPayload): Promise<AEEDocumentItem> =>
    request<AEEDocumentItem>("/aee/documents", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateAEEDocumentStatus: async (
    docId: number,
    payload: { accessibility_status: "PENDENTE" | "EM_ADAPTACAO" | "ACESSIBILIZADO"; accessible_notes?: string | null }
  ): Promise<AEEDocumentItem> =>
    request<AEEDocumentItem>(`/aee/documents/${docId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteAEEDocument: async (docId: number): Promise<void> =>
    request<void>(`/aee/documents/${docId}`, { method: "DELETE" }),

  downloadAEEDocument: async (docId: number, fileName: string): Promise<void> => {
    await triggerBinaryDownload(
      `/aee/documents/${docId}/download`,
      fileName || "documento_aee",
      "Falha ao baixar documento"
    );
  },

  listAEESessions: async (filters?: Record<string, string | number | boolean | undefined>): Promise<AEESessionLog[]> => {
    const params = new URLSearchParams();
    if (filters) {
      Object.entries(filters).forEach(([k, v]) => {
        if (v !== undefined && v !== null && String(v) !== "") {
          params.append(k, String(v));
        }
      });
    }
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<AEESessionLog[]>(`/aee/sessions${qs}`);
  },

  createAEESession: async (payload: AEESessionPayload): Promise<AEESessionLog> =>
    request<AEESessionLog>("/aee/sessions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateAEESession: async (sessionId: number, payload: AEESessionPayload): Promise<AEESessionLog> =>
    request<AEESessionLog>(`/aee/sessions/${sessionId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteAEESession: async (sessionId: number): Promise<void> =>
    request<void>(`/aee/sessions/${sessionId}`, { method: "DELETE" }),

  getAEEAttendanceReport: async (
    filters?: Record<string, string | number | boolean | undefined>
  ): Promise<AEEAttendanceReport> => {
    const params = new URLSearchParams();
    if (filters) {
      Object.entries(filters).forEach(([k, v]) => {
        if (v !== undefined && v !== null && String(v) !== "") {
          params.append(k, String(v));
        }
      });
    }
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<AEEAttendanceReport>(`/aee/reports/attendances${qs}`);
  },

  listPEIPlans: async (studentId?: number, academicYear?: number): Promise<PEIPlan[]> => {
    const params = new URLSearchParams();
    if (studentId) params.append("student_id", String(studentId));
    if (academicYear) params.append("academic_year", String(academicYear));
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<PEIPlan[]>(`/aee/pei${qs}`);
  },

  createPEIPlan: async (payload: PEIPlanPayload): Promise<PEIPlan> =>
    request<PEIPlan>("/aee/pei", { method: "POST", body: JSON.stringify(payload) }),

  updatePEIPlan: async (peiId: number, payload: PEIPlanPayload): Promise<PEIPlan> =>
    request<PEIPlan>(`/aee/pei/${peiId}`, { method: "PUT", body: JSON.stringify(payload) }),

  deletePEIPlan: async (peiId: number): Promise<void> =>
    request<void>(`/aee/pei/${peiId}`, { method: "DELETE" }),

  listPEIAnnualReports: async (studentId?: number, academicYear?: number): Promise<PEIAnnualReport[]> => {
    const params = new URLSearchParams();
    if (studentId) params.append("student_id", String(studentId));
    if (academicYear) params.append("academic_year", String(academicYear));
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<PEIAnnualReport[]>(`/aee/pei-annual-reports${qs}`);
  },

  createPEIAnnualReport: async (payload: PEIAnnualReportPayload): Promise<PEIAnnualReport> =>
    request<PEIAnnualReport>("/aee/pei-annual-reports", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updatePEIAnnualReport: async (
    reportId: number,
    payload: PEIAnnualReportPayload
  ): Promise<PEIAnnualReport> =>
    request<PEIAnnualReport>(`/aee/pei-annual-reports/${reportId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deletePEIAnnualReport: async (reportId: number): Promise<void> =>
    request<void>(`/aee/pei-annual-reports/${reportId}`, { method: "DELETE" }),

  listTeacherStudentsWithDisabilities: async (teacherId?: number): Promise<AEEStudentItem[]> => {
    const qs = teacherId ? `?teacher_id=${teacherId}` : "";
    return request<AEEStudentItem[]>(`/aee/teacher/students-with-disabilities${qs}`);
  },

  listInclusivePractices: async (studentId?: number, teacherId?: number): Promise<InclusivePractice[]> => {
    const params = new URLSearchParams();
    if (studentId) params.append("student_id", String(studentId));
    if (teacherId) params.append("teacher_id", String(teacherId));
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<InclusivePractice[]>(`/aee/inclusive-practices${qs}`);
  },

  createInclusivePractice: async (payload: InclusivePracticePayload): Promise<InclusivePractice> =>
    request<InclusivePractice>("/aee/inclusive-practices", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateInclusivePractice: async (
    practiceId: number,
    payload: InclusivePracticePayload
  ): Promise<InclusivePractice> =>
    request<InclusivePractice>(`/aee/inclusive-practices/${practiceId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteInclusivePractice: async (practiceId: number): Promise<void> =>
    request<void>(`/aee/inclusive-practices/${practiceId}`, { method: "DELETE" }),

  listFinalStrategyReports: async (
    studentId?: number,
    teacherId?: number
  ): Promise<FinalStrategyReport[]> => {
    const params = new URLSearchParams();
    if (studentId) params.append("student_id", String(studentId));
    if (teacherId) params.append("teacher_id", String(teacherId));
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<FinalStrategyReport[]>(`/aee/final-strategy-reports${qs}`);
  },

  createFinalStrategyReport: async (
    payload: FinalStrategyReportPayload
  ): Promise<FinalStrategyReport> =>
    request<FinalStrategyReport>("/aee/final-strategy-reports", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateFinalStrategyReport: async (
    reportId: number,
    payload: FinalStrategyReportPayload
  ): Promise<FinalStrategyReport> =>
    request<FinalStrategyReport>(`/aee/final-strategy-reports/${reportId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteFinalStrategyReport: async (reportId: number): Promise<void> =>
    request<void>(`/aee/final-strategy-reports/${reportId}`, { method: "DELETE" }),

  exportAeeDocumentFile: async (
    resource: "pei" | "pei-annual-reports" | "final-strategy-reports",
    recordId: number,
    format: "html" | "doc" | "md"
  ): Promise<void> => {
    const ext = format === "doc" ? "doc" : format === "md" ? "md" : "html";
    await triggerBinaryDownload(
      `/aee/${resource}/${recordId}/export?format=${format}`,
      `${resource}_${recordId}.${ext}`,
      "Falha ao exportar documento"
    );
  },
};

