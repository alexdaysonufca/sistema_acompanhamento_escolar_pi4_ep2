/**
 * Tipos e Contratos da API REST do TrAcEs
 * Correspondência estrita com o Manual de Engenharia (EP2_ARQUITETURA.md)
 */

export type UserRole =
  | "PARENT"
  | "STUDENT"
  | "TEACHER"
  | "AEE"
  | "SECRETARY"
  | "HR"
  | "DEV"
  | "ADMIN";

export interface UserSession {
  id: number;
  name: string;
  email: string;
  role: UserRole;
  entity_id?: number;
  dependents?: number[];
  subjects?: string[];
}

export interface AuthResponse {
  token: string;
  token_type?: string;
  expires_in?: number;
  auth_mode?: string;
  user: UserSession;
}

export interface ParentDependentSummary {
  student_id: number;
  name: string;
  registration: string;
  email: string;
  classroom: string;
  shift: string;
  average_grade: number;
  attendance_rate: number;
  total_absences: number;
  disabilities?: DisabilityEntry[];
  alerts: {
    critical_attendance: boolean;
    low_grades: boolean;
  };
}

export interface BimesterGrades {
  "1": number | null;
  "2": number | null;
  "3": number | null;
  "4": number | null;
}

export interface ReportCardSubjectItem {
  subject: string;
  teacher: string;
  bimester_grades: BimesterGrades;
  final_average: number | null;
  /** FE-09: situação final só com os 4 bimestres; antes disso, parcial. */
  status:
    | "Aprovado"
    | "Recuperação"
    | "Reprovado"
    | "Parcial: acima da média"
    | "Parcial: abaixo da média"
    | "Em andamento";
}

export interface ReportCardResponse {
  student_id: number;
  student_name: string;
  registration: string;
  classroom: string;
  academic_year: number;
  disabilities?: DisabilityEntry[];
  report: ReportCardSubjectItem[];
}

export interface AssessmentDetailItem {
  id: number;
  assessment_id: number;
  seq_title?: string;
  title: string;
  original_title?: string;
  type: string;
  description: string;
  max_score: number;
  weight: number;
  score: number;
  status: "Aprovado" | "Recuperação" | "Reprovado";
  date: string | null;
  bimester?: string;
}

export interface BimesterDetailItem {
  bimester: string;
  bimester_name: string;
  next_seq_title?: string;
  average: number | null;
  assessments: AssessmentDetailItem[];
}

export interface AddAssessmentPayload {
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

export interface DetailedAssessmentsResponse {
  student_id: number;
  student_name: string;
  disabilities?: DisabilityEntry[];
  subject: string;
  classroom?: string;
  academic_year: number;
  annual_average: number | null;
  formula: string;
  bimesters: BimesterDetailItem[];
}

export interface CalendarDayItem {
  day: number;
  date: string;
  weekday: string;
  status: "PRESENT" | "ABSENT" | "JUSTIFIED_ABSENCE" | "NO_CLASS";
  is_weekend: boolean;
}

export interface JustificationItem {
  date: string;
  reason: string;
  status: "APROVADA" | "PENDENTE" | "REJEITADA";
}

export interface AttendanceCalendarResponse {
  student_id: number;
  student_name: string;
  disabilities?: DisabilityEntry[];
  subject: string;
  month: number;
  year: number;
  summary: {
    total_classes: number;
    presences: number;
    absences: number;
    justified_absences: number;
    attendance_rate: number;
    minimum_rate: number;
  };
  calendar: CalendarDayItem[];
  justifications: JustificationItem[];
}

export interface AnnouncementTag {
  label: string;
  color: string;
  bg?: string;
}

export interface AnnouncementItem {
  id: number;
  announcement_id?: number;
  title: string;
  content: string;
  category: "URGENT" | "GENERAL" | "EVENT" | "IMPORTANT";
  sender_role?: "COORDENACAO" | "DIRECAO" | "SECRETARIA" | "PROFESSOR";
  sender_name?: string;
  sender?: string;
  target_type?: "ALL" | "CLASSROOM" | "STUDENT";
  classroom_id?: number | null;
  student_id?: number | null;
  student_name?: string | null;
  student_registration?: string | null;
  classroom_name?: string | null;
  subject?: string | null;
  tags?: AnnouncementTag[];
  date_published: string;
  is_read: boolean;
  read_at?: string | null;
  created_at?: string;
}

export interface CreateAnnouncementPayload {
  title: string;
  content: string;
  category?: "URGENT" | "GENERAL" | "EVENT" | "IMPORTANT";
  sender_role?: "COORDENACAO" | "DIRECAO" | "SECRETARIA" | "PROFESSOR";
  sender_name?: string;
  target_type?: "ALL" | "CLASSROOM" | "STUDENT";
  classroom_id?: number | null;
  student_id?: number | null;
  subject?: string | null;
  tags?: AnnouncementTag[];
  date_published?: string;
}

export interface UpdateAnnouncementPayload {
  title?: string;
  content?: string;
  category?: "URGENT" | "GENERAL" | "EVENT" | "IMPORTANT";
  sender_role?: "COORDENACAO" | "DIRECAO" | "SECRETARIA" | "PROFESSOR";
  sender_name?: string;
  target_type?: "ALL" | "CLASSROOM" | "STUDENT";
  classroom_id?: number | null;
  student_id?: number | null;
  subject?: string | null;
  tags?: AnnouncementTag[];
  date_published?: string;
}

export interface StudentEnrolled {
  student_id: number;
  name: string;
  registration: string;
  disabilities?: DisabilityEntry[];
}

export interface ClassroomScope {
  classroom_id: number;
  name: string;
  year: string;
  identifier: string;
  shift: string;
  level: string;
  subjects: string[];
  students: StudentEnrolled[];
}

export interface BulkGradePayload {
  assessment_id?: number;
  subject?: string;
  bimester?: string;
  academic_year?: number;
  graded_by?: string;
  grades: {
    student_id: number;
    score: number;
  }[];
}

export interface BulkAttendancePayload {
  date: string;
  subject: string;
  classroom_id?: number;
  records: {
    student_id: number;
    is_present: boolean;
    justification?: string;
    lessons_count?: number;
    present_lessons?: number;
    absent_lessons?: number;
  }[];
}

export interface TeacherClassroomGradesResponse {
  classroom_id: number;
  subject: string;
  academic_year: number;
  assessments: {
    assessment_id: number;
    title: string;
    subject: string;
    description: string;
    max_score: number;
    weight: number;
    assessment_type: string;
    bimester: string;
    academic_year: number;
    assessment_date: string | null;
  }[];
  students: {
    student_id: number;
    name: string;
    registration: string;
    disabilities?: DisabilityEntry[];
    grades: Record<string, number>;
  }[];
}

export interface TeacherScheduleApiResponse {
  classroom_id: number;
  subject: string;
  valid_from?: string | null;
  valid_until?: string | null;
  weekdays: { weekday: number; lessons_count: number }[];
  exceptions: {
    exception_id: number;
    exception_date: string;
    lessons_count: number;
    reason?: string | null;
  }[];
}

export interface TeacherAttendanceDayResponse {
  classroom_id: number;
  subject: string;
  date: string;
  records: {
    attendance_id?: number;
    student_id: number;
    is_present: boolean;
    /** Nome real do campo na API (FE-15: a tela lia `justified`, que não existe). */
    is_justified?: boolean;
    justified?: boolean;
    justification?: string | null;
    lessons_count?: number;
    present_lessons?: number;
    absent_lessons?: number;
  }[];
}

export interface TeacherConsolidatedAttendanceResponse {
  classroom_id: number;
  subject: string;
  month: number;
  year: number;
  students: {
    student_id: number;
    name: string;
    registration: string;
    total_lessons: number;
    present_lessons: number;
    unjustified_absences: number;
    justified_absences: number;
    attendance_rate: number | null;
  }[];
}

/** FE-15: chamada do mês inteiro (inclusive dias fora da grade configurada). */
export interface TeacherMonthlyAttendanceResponse {
  classroom_id: number;
  subject: string;
  month: number;
  year: number;
  records: {
    attendance_id: number;
    date: string;
    student_id: number;
    student_name: string;
    is_present: boolean;
    is_justified: boolean;
    justification: string | null;
    lessons_count: number;
    present_lessons: number;
    absent_lessons: number;
  }[];
}

export interface ScheduleException {
  id: string;
  date: string;
  type: "EXTRA" | "NO_CLASS";
  reason: string;
  lessonCount?: number;
}

export interface ClassScheduleConfig {
  classroomId: number;
  subject: string;
  bimester: string;
  academicYear: number;
  startDate: string;
  endDate: string;
  lessonDuration: number; // 40 | 45 | 50 | 60
  weeklyDays: number[]; // 1=Segunda .. 6=Sábado
  dailyLessons: {
    [dayOfWeek: number]: {
      lessonCount: number; // 1, 2, 3, etc.
      slotsText: string; // "1º tempo", "1º e 2º tempos", etc.
      startTime: string; // "07:30"
      endTime: string; // "09:10"
    };
  };
  exceptions: ScheduleException[];
}

// ─── Tipos: Secretaria & Recursos Humanos ─────────────────────────────────────

export type BloodType = "A+" | "A-" | "B+" | "B-" | "AB+" | "AB-" | "O+" | "O-" | "NAO_INFORMADO";

export type DisabilityCategory =
  | "FISICA"
  | "VISUAL"
  | "SURDEZ"
  | "INTELECTUAL"
  | "TEA"
  | "SUPERDOTACAO"
  | "SURDOCEGUEIRA"
  | "DEFICIENCIA_MULTIPLA"
  | "OUTRAS";

export type EmergencyContactRelationship =
  | "PAI"
  | "MAE"
  | "AVO"
  | "IRMAO_IRMA"
  | "TIO_TIA"
  | "RESPONSAVEL_LEGAL"
  | "OUTRO";

export interface EmergencyContactData {
  name: string;
  phone: string;
  relationship: string;
}

export type MobilityAidType = "CADEIRA_RODAS" | "MULETA" | "ANDADOR" | "ORTESE" | "PROTESE";

export type AccessibilityResourceType =
  | "TEXTO_AMPLIADO"
  | "TEXTO_BRAILE"
  | "LEDOR"
  | "TRANSCRITOR"
  | "INTERPRETE_LIBRAS"
  | "CUIDADOR"
  | "TECNOLOGIAS_ASSISTIVAS"
  | "ADAPTACAO_ESPACOS"
  | "OUTROS";

export type GuardianRole = "MAE" | "PAI" | "RESPONSAVEL_LEGAL" | "RESPONSAVEL_FINANCEIRO";

export type EmployeeRoleCode =
  | "PROFESSOR"
  | "SECRETARIO"
  | "PSICOLOGO"
  | "PEDAGOGO"
  | "CUIDADOR"
  | "INTERPRETE_LIBRAS"
  | "TRANSCRITOR"
  | "AUDIODESCRITOR"
  | "LEDOR"
  | "ASSISTENTE_SOCIAL"
  | "TECNICO_INFORMATICA"
  | "TECNICO_LABORATORIO"
  | "SERVENTE"
  | "FAXINEIRO"
  | "COPEIRO"
  | "ZELADOR"
  | "COZINHEIRO"
  | "FUNCIONARIO_LIMPEZA"
  | "SEGURANCA"
  | "TECNICO_SOM"
  | "COORDENADOR"
  | "DIRETOR"
  | "SUPERVISOR_PEDAGOGICO"
  | "CONTADOR"
  | "OUTROS";

export type SchoolSector =
  | "GERAL"
  | "PEDAGOGICO"
  | "ADMINISTRATIVO"
  | "FINANCEIRO"
  | "EDUCACAO_ESPECIAL"
  | "INFANTIL"
  | "FUNDAMENTAL_I"
  | "FUNDAMENTAL_II"
  | "MEDIO";

export type EmploymentLinkType =
  | "EFETIVO"
  | "ESTAGIO_REMUNERADO"
  | "ESTAGIO_NAO_REMUNERADO"
  | "VOLUNTARIO";

export type ContractType = "CLT" | "TERCEIRIZADO_HORA" | "TERCEIRIZADO_POSTO";

export interface AddressData {
  street: string;
  number: string;
  neighborhood: string;
  cep: string;
  city: string;
  state: string;
  complement?: string | null;
}

export interface DisabilityEntry {
  category: DisabilityCategory;
  suboption?: string | null;
  details?: string | null;
}

export interface MobilityAidEntry {
  aid_type: MobilityAidType;
  limb_location?: string | null;
}

export interface AccessibilityResourceEntry {
  resource_type: AccessibilityResourceType;
  details?: string | null;
}

export interface GuardianEntry {
  role: GuardianRole;
  name: string;
  cpf?: string | null;
  phone?: string;
  email?: string;
  has_disability: boolean;
  disability_details?: string | null;
  parent_id?: number | null;
  /** BE-22: a mãe ou o pai marcado como responsável legal (sem um segundo registro da mesma pessoa). */
  is_legal_guardian?: boolean;
}

export interface MedicalReportItem {
  id: number;
  report_id: number;
  owner_kind: "ALUNO" | "FUNCIONARIO";
  owner_id: number;
  file_name: string;
  mime_type: string;
  file_size: number;
  sha256: string;
  uploaded_at?: string;
}

export interface MedicalReportUploadPayload {
  file_name: string;
  mime_type: "application/pdf" | "image/png" | "image/jpeg" | "image/jpg";
  content_base64: string;
}

export interface SecretariaStudent {
  id: number;
  student_id: number;
  name: string;
  social_name?: string | null;
  cpf?: string | null;
  registration: string;
  email: string;
  phone?: string;
  emergency_contact?: EmergencyContactData | null;
  active: boolean;
  birth_date?: string | null;
  nationality?: string | null;
  birthplace?: string | null;
  blood_type?: BloodType | null;
  has_food_allergy: boolean;
  food_allergy_details?: string | null;
  has_learning_need: boolean;
  learning_needs: string[];
  learning_need_other?: string | null;
  address?: AddressData | null;
  disabilities: DisabilityEntry[];
  mobility_aids: MobilityAidEntry[];
  accessibility_resources: AccessibilityResourceEntry[];
  guardians: GuardianEntry[];
  current_enrollment?: {
    classroom_id: number;
    academic_year: number;
    status: string;
    year: string;
    identifier: string;
    shift: string;
    education_level: string;
    label: string;
  } | null;
  medical_reports: MedicalReportItem[];
  created_at?: string;
}

export interface SecretariaStudentPayload {
  name: string;
  social_name?: string | null;
  cpf: string;
  email?: string | null;
  phone?: string;
  emergency_contact?: EmergencyContactData;
  active?: boolean;
  birth_date: string;
  nationality: string;
  birthplace: string;
  blood_type: BloodType;
  has_food_allergy: boolean;
  food_allergy_details?: string | null;
  has_learning_need: boolean;
  learning_needs: string[];
  learning_need_other?: string | null;
  address: AddressData;
  disabilities: DisabilityEntry[];
  mobility_aids: MobilityAidEntry[];
  accessibility_resources: AccessibilityResourceEntry[];
  guardians: GuardianEntry[];
  classroom_id?: number | null;
  academic_year?: number | null;
}

export interface SecretariaCatalog {
  blood_types: BloodType[];
  disability_categories: { code: DisabilityCategory; requires_details: boolean }[];
  visual_suboptions: string[];
  hearing_suboptions: string[];
  mobility_aids: { code: MobilityAidType; requires_limb: boolean }[];
  accessibility_resources: { code: AccessibilityResourceType; requires_details: boolean }[];
  learning_needs: string[];
  guardian_roles: GuardianRole[];
  emergency_contact_relationships?: string[];
  states: string[];
  classrooms: {
    id: number;
    classroom_id: number;
    name: string;
    year: string;
    identifier: string;
    shift: string;
    education_level: string;
  }[];
}

export interface EmployeeItem {
  id: number;
  employee_id: number;
  teacher_id?: number | null;
  name: string;
  social_name?: string | null;
  cpf: string;
  registration: string;
  email: string;
  phone?: string;
  role: EmployeeRoleCode;
  role_other?: string | null;
  sector?: SchoolSector | null;
  employment_link: EmploymentLinkType;
  contract_type: ContractType;
  contract_company?: string | null;
  birth_date: string;
  nationality: string;
  birthplace: string;
  blood_type: BloodType;
  has_food_allergy: boolean;
  food_allergy_details?: string | null;
  address: AddressData;
  mother_name: string;
  subjects: string[];
  is_multifunctional_room_teacher: boolean;
  is_aee_teacher: boolean;
  disabilities: DisabilityEntry[];
  mobility_aids: MobilityAidEntry[];
  accessibility_resources: AccessibilityResourceEntry[];
  medical_reports: MedicalReportItem[];
  active: boolean;
  created_at?: string;
}

export interface EmployeePayload {
  name: string;
  social_name?: string | null;
  cpf: string;
  email: string;
  phone: string;
  role: EmployeeRoleCode;
  role_other?: string | null;
  sector?: SchoolSector | null;
  employment_link: EmploymentLinkType;
  contract_type: ContractType;
  contract_company?: string | null;
  birth_date: string;
  nationality: string;
  birthplace: string;
  blood_type: BloodType;
  has_food_allergy: boolean;
  food_allergy_details?: string | null;
  address: AddressData;
  mother_name: string;
  subjects: string[];
  is_multifunctional_room_teacher: boolean;
  is_aee_teacher: boolean;
  disabilities: DisabilityEntry[];
  mobility_aids: MobilityAidEntry[];
  accessibility_resources: AccessibilityResourceEntry[];
  active?: boolean;
}

export interface RHCatalog {
  blood_types: BloodType[];
  disability_categories: { code: DisabilityCategory; requires_details: boolean }[];
  visual_suboptions: string[];
  hearing_suboptions: string[];
  mobility_aids: { code: MobilityAidType; requires_limb: boolean }[];
  accessibility_resources: { code: AccessibilityResourceType; requires_details: boolean }[];
  roles: {
    code: EmployeeRoleCode;
    requires_sector: boolean;
    requires_details: boolean;
    supports_teaching_options: boolean;
  }[];
  sectors: SchoolSector[];
  employment_links: EmploymentLinkType[];
  contract_types: { code: ContractType; requires_company: boolean }[];
  states: string[];
}

// ─── Módulo AEE (Atendimento Educacional Especializado) ──────────────────────

export type AEESupportCategory =
  | "ATENDIMENTO_INDIVIDUAL"
  | "ATENDIMENTO_GRUPO"
  | "SALA_RECURSOS"
  | "INTERPRETE_LIBRAS"
  | "TECNOLOGIA_ASSISTIVA"
  | "ADAPTACAO_MATERIAL"
  | "ARTICULACAO_FAMILIA"
  | "ORIENTACAO_DOCENTE"
  | "OUTRO";

export type Weekday = "SEGUNDA" | "TERCA" | "QUARTA" | "QUINTA" | "SEXTA" | "SABADO";
export type Shift = "MANHA" | "TARDE" | "NOITE" | "INTEGRAL";

export type AEEServiceRequestType =
  | "REUNIAO"
  | "ATENDIMENTO_ALUNO"
  | "INTERPRETE_LIBRAS"
  | "APOIO_ESCOLAR"
  | "ADAPTACAO_MATERIAL"
  | "OUTRO_PROFISSIONAL";

export type AEEAppointmentStatus = "PENDENTE" | "CONFIRMADO" | "CONCLUIDO" | "CANCELADO";
export type AEEStatus = "ATIVO" | "CONCLUIDO" | "SUSPENSO";
export type AEERequesterRole = "AEE_TEACHER" | "TEACHER" | "PARENT" | "STUDENT";
export type PEIDocumentStatus = "RASCUNHO" | "PUBLICADO" | "FINALIZADO";
export type PEIConclusiveOpinion =
  | "PERMANENCIA_AEE"
  | "ADAPTACOES_CONTINUAS"
  | "ALTA_COM_ACOMPANHAMENTO"
  | "REAVALIACAO";

export interface AEEProfessional {
  id: number;
  employee_id: number;
  name: string;
  social_name?: string | null;
  registration: string;
  email: string;
  phone?: string;
  role: EmployeeRoleCode;
  role_other?: string | null;
  sector?: SchoolSector | null;
  is_aee_teacher: boolean;
  is_multifunctional_room_teacher: boolean;
  active: boolean;
}

export interface AEESupportType {
  id: number;
  support_type_id: number;
  name: string;
  category: AEESupportCategory;
  description?: string | null;
  active: boolean;
}

export interface AEESupportTypePayload {
  name: string;
  category: AEESupportCategory;
  description?: string | null;
  active?: boolean;
}

export interface AEEProfessionalSchedule {
  id: number;
  schedule_id: number;
  employee_id: number;
  employee_name?: string;
  employee_registration?: string;
  employee_role?: EmployeeRoleCode;
  role_in_aee: string;
  weekday: Weekday;
  shift: Shift;
  start_time: string;
  end_time: string;
  location?: string | null;
  notes?: string | null;
  active: boolean;
}

export interface AEEProfessionalSchedulePayload {
  employee_id: number;
  role_in_aee: string;
  weekday: Weekday;
  shift: Shift;
  start_time: string;
  end_time: string;
  location?: string | null;
  notes?: string | null;
  active?: boolean;
}

export interface AEEStudentEnrollmentInfo {
  aee_enrollment_id: number;
  student_id: number;
  responsible_employee_id?: number | null;
  responsible_aee_name?: string | null;
  start_date: string;
  weekly_frequency: number;
  status: AEEStatus;
  notes?: string | null;
}

export interface AEEStudentItem extends SecretariaStudent {
  aee_enrollment?: AEEStudentEnrollmentInfo | null;
}

export interface AEEStudentEnrollmentPayload {
  student_id?: number;
  responsible_employee_id?: number | null;
  start_date?: string;
  weekly_frequency?: number;
  status?: AEEStatus;
  notes?: string | null;
}

export interface AEEDisabilityProfileSyncPayload {
  disabilities?: DisabilityEntry[];
  mobility_aids?: MobilityAidEntry[];
  accessibility_resources?: AccessibilityResourceEntry[];
  has_learning_need?: boolean;
  learning_needs?: string[];
  learning_need_other?: string | null;
}

export interface AEEStudentSchedule {
  id: number;
  item_id: number;
  student_id: number;
  student_name?: string;
  student_registration?: string;
  employee_id: number;
  employee_name?: string;
  support_type_id?: number | null;
  support_type_name?: string | null;
  weekday: Weekday;
  start_time: string;
  end_time: string;
  room?: string | null;
  active: boolean;
  disabilities?: DisabilityEntry[];
}

export interface AEEStudentSchedulePayload {
  student_id: number;
  employee_id: number;
  support_type_id?: number | null;
  weekday: Weekday;
  start_time: string;
  end_time: string;
  room?: string | null;
  active?: boolean;
}

export interface AEEAvailabilitySlot {
  id: number;
  slot_id: number;
  employee_id: number;
  employee_name?: string;
  employee_role?: EmployeeRoleCode;
  service_type: AEEServiceRequestType;
  slot_date: string;
  start_time: string;
  end_time: string;
  target_audience: "TODOS" | "DOCENTES" | "PAIS_ESTUDANTES";
  notes?: string | null;
  is_available: boolean;
}

export interface AEEAvailabilitySlotPayload {
  employee_id: number;
  service_type: AEEServiceRequestType;
  slot_date: string;
  start_time: string;
  end_time: string;
  target_audience?: "TODOS" | "DOCENTES" | "PAIS_ESTUDANTES";
  notes?: string | null;
  is_available?: boolean;
}

export interface AEEAppointment {
  id: number;
  appointment_id: number;
  requester_role: AEERequesterRole;
  requester_id?: number | null;
  requester_name: string;
  student_id?: number | null;
  student_name?: string | null;
  student_registration?: string | null;
  disabilities?: DisabilityEntry[];
  slot_id?: number | null;
  professional_id?: number | null;
  professional_name?: string | null;
  requested_service: AEEServiceRequestType;
  appointment_date: string;
  start_time: string;
  end_time: string;
  justification: string;
  status: AEEAppointmentStatus;
  team_response?: string | null;
  created_at?: string;
}

export interface AEEAppointmentCreatePayload {
  requester_role: AEERequesterRole;
  requester_id?: number | null;
  requester_name: string;
  student_id?: number | null;
  slot_id?: number | null;
  professional_id?: number | null;
  requested_service: AEEServiceRequestType;
  appointment_date: string;
  start_time: string;
  end_time: string;
  justification: string;
}

export interface AEEAppointmentUpdatePayload {
  status?: AEEAppointmentStatus;
  team_response?: string | null;
  professional_id?: number | null;
  appointment_date?: string;
  start_time?: string;
  end_time?: string;
  justification?: string;
}

export interface AEEMessage {
  id: number;
  message_id: number;
  sender_role: AEERequesterRole;
  sender_id?: number | null;
  sender_name: string;
  recipient_role: AEERequesterRole;
  student_id?: number | null;
  student_name?: string | null;
  appointment_id?: number | null;
  subject: string;
  content: string;
  is_read: boolean;
  read_at?: string | null;
  created_at?: string;
}

export interface AEEMessagePayload {
  sender_role: AEERequesterRole;
  sender_id?: number | null;
  sender_name: string;
  recipient_role: AEERequesterRole;
  student_id?: number | null;
  appointment_id?: number | null;
  subject: string;
  content: string;
}

export interface AEEDocumentItem {
  id: number;
  doc_id: number;
  sender_role: AEERequesterRole;
  sender_id?: number | null;
  sender_name: string;
  student_id?: number | null;
  student_name?: string | null;
  subject_name?: string | null;
  title: string;
  description?: string | null;
  justification?: string | null;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  sha256: string;
  accessibility_status: "PENDENTE" | "EM_ADAPTACAO" | "ACESSIBILIZADO";
  accessible_notes?: string | null;
  uploaded_at?: string;
}

export interface AEEDocumentUploadPayload {
  sender_role: AEERequesterRole;
  sender_id?: number | null;
  sender_name: string;
  student_id?: number | null;
  subject_name?: string | null;
  title: string;
  description?: string | null;
  justification?: string | null;
  file_name: string;
  mime_type: string;
  content_base64: string;
}

export interface AEESessionLog {
  id: number;
  session_id: number;
  student_id: number;
  student_name?: string;
  student_registration?: string;
  professional_id: number;
  professional_name?: string;
  support_type_id?: number | null;
  support_type_name?: string | null;
  session_date: string;
  bimester: number;
  semester: number;
  academic_year: number;
  present: boolean;
  summary: string;
  evolution_notes?: string | null;
  classroom_label?: string | null;
  disabilities?: DisabilityEntry[];
}

export interface AEESessionPayload {
  student_id: number;
  professional_id: number;
  support_type_id?: number | null;
  session_date: string;
  bimester?: number;
  semester?: number;
  academic_year?: number;
  present?: boolean;
  summary: string;
  evolution_notes?: string | null;
}

export interface AEEAttendanceReport {
  filters: Record<string, string | number | boolean>;
  summary: {
    total_sessions: number;
    present_sessions: number;
    absent_sessions: number;
    attendance_rate: number;
    distinct_students: number;
    sessions_by_bimester: Record<string, number>;
  };
  items: AEESessionLog[];
}

export interface PEICurricularAdaptation {
  subject: string;
  adjusted_objectives: string;
  methodological_strategies: string;
  adapted_evaluation: string;
}

export interface PEIPlan {
  id: number;
  pei_id: number;
  student_id: number;
  student_name?: string;
  student_registration?: string;
  academic_year: number;
  responsible_aee_employee_id: number;
  responsible_aee_name?: string;
  school_name?: string | null;
  regular_teacher_name: string;
  support_professionals?: string | null;
  case_study_anamnesis: string;
  cid_or_diagnosis?: string | null;
  external_therapies?: string | null;
  communication_profile?: string | null;
  student_strengths: string;
  barriers_identified: string;
  aee_plan_strategies: string;
  assistive_technologies?: string | null;
  srm_activities?: string | null;
  weekly_frequency: number;
  curricular_adaptations: PEICurricularAdaptation[];
  short_term_goals: string;
  medium_term_goals?: string | null;
  long_term_goals?: string | null;
  family_agreements?: string | null;
  evaluation_criteria?: string | null;
  monitoring_notes?: string | null;
  status: PEIDocumentStatus;
  disabilities?: DisabilityEntry[];
  created_at?: string;
  updated_at?: string;
}

export interface PEIPlanPayload {
  student_id: number;
  academic_year: number;
  responsible_aee_employee_id: number;
  school_name?: string | null;
  regular_teacher_name: string;
  support_professionals?: string | null;
  case_study_anamnesis: string;
  cid_or_diagnosis?: string | null;
  external_therapies?: string | null;
  communication_profile?: string | null;
  student_strengths: string;
  barriers_identified: string;
  aee_plan_strategies: string;
  assistive_technologies?: string | null;
  srm_activities?: string | null;
  weekly_frequency?: number;
  curricular_adaptations?: PEICurricularAdaptation[];
  short_term_goals: string;
  medium_term_goals?: string | null;
  long_term_goals?: string | null;
  family_agreements?: string | null;
  evaluation_criteria?: string | null;
  monitoring_notes?: string | null;
  status?: PEIDocumentStatus;
}

export interface PEIAnnualReport {
  id: number;
  report_id: number;
  student_id: number;
  student_name?: string;
  student_registration?: string;
  academic_year: number;
  pei_id?: number | null;
  responsible_aee_employee_id: number;
  responsible_aee_name?: string;
  regular_teacher_name: string;
  attendance_period: string;
  weekly_frequency: number;
  initial_cognitive_synthesis: string;
  initial_communication_synthesis?: string | null;
  initial_motor_synthesis?: string | null;
  initial_socioaffective_synthesis?: string | null;
  pei_objectives_summary: string;
  aee_actions_and_resources: string;
  regular_class_and_family_articulation?: string | null;
  academic_progress: string;
  autonomy_and_socialization_progress?: string | null;
  persistent_challenges?: string | null;
  conclusive_opinion: PEIConclusiveOpinion;
  referrals_and_recommendations?: string | null;
  disabilities?: DisabilityEntry[];
  created_at?: string;
}

export interface PEIAnnualReportPayload {
  student_id: number;
  academic_year: number;
  pei_id?: number | null;
  responsible_aee_employee_id: number;
  regular_teacher_name: string;
  attendance_period: string;
  weekly_frequency?: number;
  initial_cognitive_synthesis: string;
  initial_communication_synthesis?: string | null;
  initial_motor_synthesis?: string | null;
  initial_socioaffective_synthesis?: string | null;
  pei_objectives_summary: string;
  aee_actions_and_resources: string;
  regular_class_and_family_articulation?: string | null;
  academic_progress: string;
  autonomy_and_socialization_progress?: string | null;
  persistent_challenges?: string | null;
  conclusive_opinion?: PEIConclusiveOpinion;
  referrals_and_recommendations?: string | null;
}

export interface InclusivePractice {
  id: number;
  practice_id: number;
  student_id: number;
  student_name?: string;
  student_registration?: string;
  teacher_id?: number | null;
  classroom_id?: number | null;
  teacher_name: string;
  subject: string;
  academic_year: number;
  practice_date: string;
  practice_title: string;
  adapted_methodology: string;
  accessibility_resources_used?: string | null;
  student_engagement?: string | null;
  observations?: string | null;
  disabilities?: DisabilityEntry[];
}

export interface InclusivePracticePayload {
  student_id: number;
  teacher_id?: number | null;
  teacher_name: string;
  classroom_id?: number | null;
  subject: string;
  academic_year?: number;
  practice_date: string;
  practice_title: string;
  adapted_methodology: string;
  accessibility_resources_used?: string | null;
  student_engagement?: string | null;
  observations?: string | null;
}

export interface FinalStrategyReport {
  id: number;
  report_id: number;
  student_id: number;
  student_name?: string;
  student_registration?: string;
  teacher_id?: number | null;
  classroom_id?: number | null;
  teacher_name: string;
  subject: string;
  academic_year: number;
  strategies_summary: string;
  curricular_flexibilizations_applied: string;
  evaluation_adaptations_applied: string;
  results_achieved: string;
  recommendations_next_year?: string | null;
  disabilities?: DisabilityEntry[];
}

export interface FinalStrategyReportPayload {
  student_id: number;
  teacher_id?: number | null;
  teacher_name: string;
  classroom_id?: number | null;
  subject: string;
  academic_year: number;
  strategies_summary: string;
  curricular_flexibilizations_applied: string;
  evaluation_adaptations_applied: string;
  results_achieved: string;
  recommendations_next_year?: string | null;
}

export interface AEECatalog {
  disability_categories: { code: DisabilityCategory; requires_details: boolean }[];
  visual_suboptions: string[];
  hearing_suboptions: string[];
  mobility_aids: { code: MobilityAidType; requires_limb: boolean }[];
  accessibility_resources: { code: AccessibilityResourceType; requires_details: boolean }[];
  learning_needs: string[];
  support_categories: AEESupportCategory[];
  weekdays: Weekday[];
  shifts: Shift[];
  service_request_types: AEEServiceRequestType[];
  appointment_statuses: AEEAppointmentStatus[];
  aee_statuses: AEEStatus[];
  requester_roles: AEERequesterRole[];
  pei_statuses: PEIDocumentStatus[];
  pei_opinions: PEIConclusiveOpinion[];
  professionals: AEEProfessional[];
  support_types: AEESupportType[];
  students: {
    student_id: number;
    name: string;
    registration: string;
    disabilities: DisabilityEntry[];
    classroom: string;
  }[];
  classrooms: {
    classroom_id: number;
    name: string;
    year: string;
    identifier: string;
    shift: string;
  }[];
}

