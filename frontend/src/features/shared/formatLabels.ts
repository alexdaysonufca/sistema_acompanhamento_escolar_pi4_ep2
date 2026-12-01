import {
  AccessibilityResourceType,
  ContractType,
  DisabilityCategory,
  EmployeeRoleCode,
  EmploymentLinkType,
  GuardianRole,
  MedicalReportUploadPayload,
  MobilityAidType,
  SchoolSector,
} from "../../types/api";

/** FE-21: opções do tipo sanguíneo (dado usado em emergência; sem valor presumido). */
export const BLOOD_TYPE_OPTIONS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "NAO_INFORMADO"];

export function formatBloodTypePtBr(value: string | null | undefined): string {
  if (!value) return "Não informado";
  return value === "NAO_INFORMADO" ? "Não sabe informar" : value;
}

export const DISABILITY_LABELS: Record<DisabilityCategory, string> = {
  FISICA: "Física",
  VISUAL: "Visual",
  SURDEZ: "Surdez / Perda Auditiva",
  INTELECTUAL: "Intelectual",
  TEA: "Transtorno do Espectro Autista (TEA)",
  SUPERDOTACAO: "Superdotação / Altas Habilidades",
  SURDOCEGUEIRA: "Surdocegueira",
  DEFICIENCIA_MULTIPLA: "Deficiência Múltipla",
  OUTRAS: "Outras",
};

export const EMERGENCY_RELATIONSHIP_LABELS: Record<string, string> = {
  PAI: "Pai",
  MAE: "Mãe",
  AVO: "Avô / Avó",
  IRMAO_IRMA: "Irmão / Irmã",
  TIO_TIA: "Tio / Tia",
  RESPONSAVEL_LEGAL: "Responsável Legal",
  OUTRO: "Outro",
};

export const VISUAL_LABELS: Record<string, string> = {
  CEGUEIRA: "Cegueira",
  BAIXA_VISAO: "Baixa visão",
  VISAO_MONOCULAR: "Visão Monocular",
};

export const HEARING_LABELS: Record<string, string> = {
  BILATERAL: "Perda auditiva bilateral",
  UNILATERAL: "Perda auditiva unilateral",
};

export const MOBILITY_LABELS: Record<MobilityAidType, string> = {
  CADEIRA_RODAS: "Cadeira de rodas",
  MULETA: "Muleta",
  ANDADOR: "Andador",
  ORTESE: "Órtese (especificar membro)",
  PROTESE: "Prótese (especificar membro)",
};

export const ACCESSIBILITY_LABELS: Record<AccessibilityResourceType, string> = {
  TEXTO_AMPLIADO: "Texto ampliado",
  TEXTO_BRAILE: "Texto em braile",
  LEDOR: "Ledor(a)",
  TRANSCRITOR: "Transcritor(a)",
  INTERPRETE_LIBRAS: "Intérprete de Libras",
  CUIDADOR: "Cuidador(a)",
  TECNOLOGIAS_ASSISTIVAS: "Tecnologias assistivas",
  ADAPTACAO_ESPACOS: "Adaptação de espaços",
  OUTROS: "Outros (especificar)",
};

export const LEARNING_NEED_LABELS: Record<string, string> = {
  DISLEXIA: "Dislexia",
  TDAH: "TDAH",
  DISCALCULIA: "Discalculia",
  DISGRAFIA: "Disgrafia",
  TPA: "TPA (Processamento Auditivo)",
  OUTRAS: "Outras",
};

export const GUARDIAN_ROLE_LABELS: Record<GuardianRole, string> = {
  MAE: "Mãe",
  PAI: "Pai",
  RESPONSAVEL_LEGAL: "Responsável Legal",
  RESPONSAVEL_FINANCEIRO: "Responsável Financeiro",
};

export const EMPLOYEE_ROLE_LABELS: Record<EmployeeRoleCode, string> = {
  PROFESSOR: "Professor(a)",
  SECRETARIO: "Secretário(a)",
  PSICOLOGO: "Psicólogo(a)",
  PEDAGOGO: "Pedagogo(a)",
  CUIDADOR: "Cuidador(a)",
  INTERPRETE_LIBRAS: "Intérprete de Libras",
  TRANSCRITOR: "Transcritor(a)",
  AUDIODESCRITOR: "Audiodescritor(a)",
  LEDOR: "Ledor(a)",
  ASSISTENTE_SOCIAL: "Assistente Social",
  TECNICO_INFORMATICA: "Técnico de Informática",
  TECNICO_LABORATORIO: "Técnico de Laboratório",
  SERVENTE: "Servente",
  FAXINEIRO: "Faxineiro(a)",
  COPEIRO: "Copeiro(a)",
  ZELADOR: "Zelador(a)",
  COZINHEIRO: "Cozinheiro(a)",
  FUNCIONARIO_LIMPEZA: "Funcionário(a) de Limpeza",
  SEGURANCA: "Segurança",
  TECNICO_SOM: "Técnico de Som",
  COORDENADOR: "Coordenador(a)",
  DIRETOR: "Diretor(a)",
  SUPERVISOR_PEDAGOGICO: "Supervisor(a) Pedagógico(a)",
  CONTADOR: "Contador(a)",
  OUTROS: "Outros (especificar)",
};

export const SECTOR_LABELS: Record<SchoolSector, string> = {
  GERAL: "Direção / Coordenação Geral",
  PEDAGOGICO: "Pedagógico",
  ADMINISTRATIVO: "Administrativo",
  FINANCEIRO: "Financeiro",
  EDUCACAO_ESPECIAL: "Educação Especial / Inclusiva",
  INFANTIL: "Educação Infantil",
  FUNDAMENTAL_I: "Ensino Fundamental I",
  FUNDAMENTAL_II: "Ensino Fundamental II",
  MEDIO: "Ensino Médio",
};

export const LINK_TYPE_LABELS: Record<EmploymentLinkType, string> = {
  EFETIVO: "Efetivo",
  ESTAGIO_REMUNERADO: "Estágio remunerado",
  ESTAGIO_NAO_REMUNERADO: "Estágio não remunerado",
  VOLUNTARIO: "Voluntário",
};

export const CONTRACT_TYPE_LABELS: Record<ContractType, string> = {
  CLT: "CLT",
  TERCEIRIZADO_HORA: "Terceirizado por hora",
  TERCEIRIZADO_POSTO: "Terceirizado por posto",
};

export const SUPPORT_CATEGORY_LABELS: Record<string, string> = {
  ATENDIMENTO_INDIVIDUAL: "Atendimento Individual",
  ATENDIMENTO_GRUPO: "Atendimento em Grupo",
  SALA_RECURSOS: "Sala de Recursos Multifuncionais (SRM)",
  INTERPRETE_LIBRAS: "Intérprete de Libras",
  TECNOLOGIA_ASSISTIVA: "Tecnologia Assistiva",
  ADAPTACAO_MATERIAL: "Adaptação de Material Didático",
  ARTICULACAO_FAMILIA: "Articulação com a Família",
  ORIENTACAO_DOCENTE: "Orientação a Professores",
  OUTRO: "Outro",
};

export const WEEKDAY_LABELS: Record<string, string> = {
  SEGUNDA: "Segunda-feira",
  TERCA: "Terça-feira",
  QUARTA: "Quarta-feira",
  QUINTA: "Quinta-feira",
  SEXTA: "Sexta-feira",
  SABADO: "Sábado",
};

export const SHIFT_LABELS: Record<string, string> = {
  MANHA: "Manhã",
  TARDE: "Tarde",
  NOITE: "Noite",
  INTEGRAL: "Integral",
};

export const SERVICE_REQUEST_LABELS: Record<string, string> = {
  REUNIAO: "Reunião com Equipe AEE",
  ATENDIMENTO_ALUNO: "Atendimento ao Aluno",
  INTERPRETE_LIBRAS: "Pedido de Intérprete de Libras",
  APOIO_ESCOLAR: "Solicitação de Ledor / Transcritor / Cuidador",
  ADAPTACAO_MATERIAL: "Acessibilização de Material Didático",
  OUTRO_PROFISSIONAL: "Outros Profissionais / Especialistas",
};

export const APPOINTMENT_STATUS_LABELS: Record<string, string> = {
  PENDENTE: "Pendente",
  CONFIRMADO: "Confirmado",
  CONCLUIDO: "Concluído",
  CANCELADO: "Cancelado",
};

export const AEE_STATUS_LABELS: Record<string, string> = {
  ATIVO: "Ativo no AEE",
  CONCLUIDO: "Concluído / Alta",
  SUSPENSO: "Suspenso Temporariamente",
};

export const PEI_OPINION_LABELS: Record<string, string> = {
  PERMANENCIA_AEE: "Permanência no AEE no próximo período",
  ADAPTACOES_CONTINUAS: "Manutenção de adaptações curriculares contínuas",
  ALTA_COM_ACOMPANHAMENTO: "Alta do AEE com acompanhamento preventivo",
  REAVALIACAO: "Reavaliação multidisciplinar recomendada",
};

/** FE-19: status do PEI em português. */
export const PEI_STATUS_LABELS: Record<string, string> = {
  RASCUNHO: "Rascunho",
  PUBLICADO: "Publicado",
  FINALIZADO: "Finalizado",
};

export const DOC_ACCESS_STATUS_LABELS: Record<string, string> = {
  PENDENTE: "Pendente de Análise",
  EM_ADAPTACAO: "Em Adaptação / Acessibilização",
  ACESSIBILIZADO: "Material Acessibilizado",
};

export function formatCpfMask(value: string): string {
  const digits = (value || "").replace(/\D/g, "").slice(0, 11);
  if (digits.length <= 3) return digits;
  if (digits.length <= 6) return `${digits.slice(0, 3)}.${digits.slice(3)}`;
  if (digits.length <= 9) return `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6)}`;
  return `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6, 9)}-${digits.slice(9)}`;
}

export function formatCepMask(value: string): string {
  const digits = (value || "").replace(/\D/g, "").slice(0, 8);
  if (digits.length <= 5) return digits;
  return `${digits.slice(0, 5)}-${digits.slice(5)}`;
}

function readFileAsBase64(
  file: File,
  allowedMimes: string[],
  invalidMsg: string
): Promise<{ file_name: string; mime_type: string; content_base64: string }> {
  const maxBytes = 5 * 1024 * 1024;
  if (file.size > maxBytes) {
    return Promise.reject(new Error("O arquivo excede o limite de 5 MB."));
  }
  const lower = (file.type || "").toLowerCase();
  const ext = file.name.split(".").pop()?.toLowerCase() || "";
  let mime = lower;
  if (!mime && ext === "txt") mime = "text/plain";
  if (!mime && ext === "docx") {
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
  }
  if (!allowedMimes.includes(mime)) {
    return Promise.reject(new Error(invalidMsg));
  }

  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const res = typeof reader.result === "string" ? reader.result : "";
      resolve({
        file_name: file.name,
        mime_type: mime,
        content_base64: res,
      });
    };
    reader.onerror = () => reject(new Error("Falha ao ler arquivo selecionado."));
    reader.readAsDataURL(file);
  });
}

export function readFileAsUploadPayload(file: File): Promise<MedicalReportUploadPayload> {
  return readFileAsBase64(
    file,
    ["application/pdf", "image/png", "image/jpeg", "image/jpg"],
    "Formato inválido. Envie PDF (.pdf), PNG (.png) ou JPEG (.jpg/.jpeg)."
  ) as Promise<MedicalReportUploadPayload>;
}

export function readSharedFilePayload(
  file: File
): Promise<{ file_name: string; mime_type: string; content_base64: string }> {
  return readFileAsBase64(
    file,
    [
      "application/pdf",
      "image/png",
      "image/jpeg",
      "image/jpg",
      "text/plain",
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ],
    "Formato inválido. Envie PDF, PNG, JPEG, TXT ou DOCX (até 5 MB)."
  );
}
