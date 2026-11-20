-- Schema do Banco de Dados SQLite do TrAcEs

-- 1. Tabela de Estudantes
CREATE TABLE IF NOT EXISTS students (
    student_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(name) >= 3),
    registration TEXT NOT NULL UNIQUE CHECK (length(registration) >= 3),
    email TEXT UNIQUE CHECK (email LIKE '%@%'),
    phone TEXT,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Tabela de Responsáveis (Pais/Mães/Tutores)
CREATE TABLE IF NOT EXISTS parents (
    parent_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(name) >= 3),
    email TEXT UNIQUE CHECK (email LIKE '%@%'),
    cpf TEXT UNIQUE CHECK (length(cpf) = 11),
    phone TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Tabela de Vínculo Estudante-Responsável (Relacionamento N:N)
CREATE TABLE IF NOT EXISTS student_parent (
    student_id INTEGER NOT NULL,
    parent_id INTEGER NOT NULL,
    relationship_type TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, parent_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (parent_id) REFERENCES parents(parent_id) ON DELETE CASCADE
);

-- 4. Tabela de Professores
CREATE TABLE IF NOT EXISTS teachers (
    teacher_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(name) >= 3),
    email TEXT UNIQUE CHECK (email LIKE '%@%'),
    phone TEXT,
    registration TEXT,
    employee_id INTEGER,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Tabela de Disciplinas que o Professor Leciona
CREATE TABLE IF NOT EXISTS teacher_subjects (
    teacher_id INTEGER NOT NULL,
    subject TEXT NOT NULL,
    PRIMARY KEY (teacher_id, subject),
    FOREIGN KEY (teacher_id) REFERENCES teachers(teacher_id) ON DELETE CASCADE
);

-- 6. Tabela de Turmas
CREATE TABLE IF NOT EXISTS classrooms (
    classroom_id INTEGER PRIMARY KEY AUTOINCREMENT,
    year TEXT NOT NULL,
    identifier TEXT NOT NULL CHECK (length(identifier) = 1),
    shift TEXT NOT NULL CHECK (shift IN ('MANHA', 'TARDE', 'NOITE', 'INTEGRAL')),
    education_level TEXT NOT NULL CHECK (education_level IN ('INFANTIL', 'FUNDAMENTAL_I', 'FUNDAMENTAL_II', 'MEDIO')),
    teacher_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (year, identifier, shift),
    FOREIGN KEY (teacher_id) REFERENCES teachers(teacher_id) ON DELETE SET NULL
);

-- 7. Tabela de Matrículas nas Turmas
CREATE TABLE IF NOT EXISTS classroom_enrollments (
    enrollment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    classroom_id INTEGER NOT NULL,
    academic_year INTEGER NOT NULL,
    enrollment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status TEXT DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'TRANSFERRED', 'WITHDRAWN', 'COMPLETED')),
    UNIQUE (student_id, classroom_id, academic_year),
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (classroom_id) REFERENCES classrooms(classroom_id) ON DELETE RESTRICT
);

-- 8. Tabela de Avaliações
CREATE TABLE IF NOT EXISTS assessments (
    assessment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    subject TEXT NOT NULL,
    description TEXT,
    max_score REAL DEFAULT 10.0 CHECK (max_score BETWEEN 0.0 AND 10.0),
    weight REAL DEFAULT 1.0 CHECK (weight BETWEEN 0.0 AND 10.0),
    assessment_type TEXT NOT NULL CHECK (assessment_type IN ('PROVA', 'TRABALHO', 'SEMINARIO', 'PARTICIPACAO', 'ATIVIDADE_PRATICA', 'PROJETO')),
    bimester TEXT NOT NULL CHECK (bimester IN ('PRIMEIRO', 'SEGUNDO', 'TERCEIRO', 'QUARTO')),
    academic_year INTEGER NOT NULL,
    assessment_date TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 9. Tabela de Notas de Alunos
CREATE TABLE IF NOT EXISTS grades (
    grade_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    assessment_id INTEGER NOT NULL,
    score REAL NOT NULL CHECK (score >= 0.0),
    graded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    graded_by TEXT,
    UNIQUE (student_id, assessment_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (assessment_id) REFERENCES assessments(assessment_id) ON DELETE RESTRICT
);

-- 10. Tabela de Controle de Frequência Diária
CREATE TABLE IF NOT EXISTS attendance (
    attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    subject TEXT NOT NULL,
    attendance_date TEXT NOT NULL,
    is_present INTEGER NOT NULL CHECK (is_present IN (0, 1)),
    is_justified INTEGER DEFAULT 0 CHECK (is_justified IN (0, 1)),
    justification TEXT,
    lessons_count INTEGER NOT NULL DEFAULT 1 CHECK (lessons_count >= 1),
    present_lessons INTEGER NOT NULL DEFAULT 1 CHECK (present_lessons >= 0),
    absent_lessons INTEGER NOT NULL DEFAULT 0 CHECK (absent_lessons >= 0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, subject, attendance_date),
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- 10b. Grade Horária Semanal por Turma/Disciplina (Persistência Real do Diário Docente)
CREATE TABLE IF NOT EXISTS classroom_schedules (
    schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    classroom_id INTEGER NOT NULL,
    subject TEXT NOT NULL,
    weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    lessons_count INTEGER NOT NULL DEFAULT 0 CHECK (lessons_count BETWEEN 0 AND 10),
    valid_from TEXT,
    valid_until TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (classroom_id, subject, weekday),
    FOREIGN KEY (classroom_id) REFERENCES classrooms(classroom_id) ON DELETE CASCADE
);

-- 10c. Exceções de Grade Horária (Feriados, Reposições, Aulas Extras)
CREATE TABLE IF NOT EXISTS classroom_schedule_exceptions (
    exception_id INTEGER PRIMARY KEY AUTOINCREMENT,
    classroom_id INTEGER NOT NULL,
    subject TEXT NOT NULL,
    exception_date TEXT NOT NULL,
    lessons_count INTEGER NOT NULL DEFAULT 0 CHECK (lessons_count BETWEEN 0 AND 10),
    reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (classroom_id, subject, exception_date),
    FOREIGN KEY (classroom_id) REFERENCES classrooms(classroom_id) ON DELETE CASCADE
);

-- 10d. Credenciais de Autenticação (Hash PBKDF2-HMAC-SHA256)
CREATE TABLE IF NOT EXISTS auth_credentials (
    credential_id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK (role IN ('PARENT', 'STUDENT', 'TEACHER', 'SECRETARY', 'HR', 'AEE', 'DEV')),
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    entity_id INTEGER,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 11. Tabela de Boletins Consolidados
CREATE TABLE IF NOT EXISTS report_cards (
    report_card_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    subject TEXT NOT NULL,
    bimester TEXT NOT NULL CHECK (bimester IN ('PRIMEIRO', 'SEGUNDO', 'TERCEIRO', 'QUARTO')),
    academic_year INTEGER NOT NULL,
    education_level TEXT CHECK (education_level IN ('INFANTIL', 'FUNDAMENTAL_I', 'FUNDAMENTAL_II', 'MEDIO')),
    grade REAL CHECK (grade BETWEEN 0.0 AND 10.0),
    development_level TEXT,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, subject, bimester, academic_year),
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- 12. Tabela de Avisos e Comunicados
CREATE TABLE IF NOT EXISTS announcements (
    announcement_id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL CHECK (length(title) >= 3),
    content TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('GENERAL', 'IMPORTANT', 'URGENT', 'EVENT')),
    sender_role TEXT NOT NULL CHECK (sender_role IN ('COORDENACAO', 'DIRECAO', 'SECRETARIA', 'PROFESSOR')),
    sender_name TEXT NOT NULL,
    sender TEXT NOT NULL,
    target_type TEXT NOT NULL CHECK (target_type IN ('ALL', 'CLASSROOM', 'STUDENT')),
    classroom_id INTEGER,
    student_id INTEGER,
    subject TEXT,
    tags TEXT, -- JSON Array: [{"label": "Recuperação", "color": "#1B4F8A", "bg": "#EEF2F7"}]
    date_published TEXT NOT NULL,
    is_read INTEGER DEFAULT 0 CHECK (is_read IN (0, 1)),
    read_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (classroom_id) REFERENCES classrooms(classroom_id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- Índices Recomendados para Otimização de Consultas
CREATE INDEX IF NOT EXISTS idx_student_name ON students(name);
CREATE INDEX IF NOT EXISTS idx_parent_name ON parents(name);
CREATE INDEX IF NOT EXISTS idx_teacher_name ON teachers(name);
CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance(attendance_date);
CREATE INDEX IF NOT EXISTS idx_attendance_student_subject ON attendance(student_id, subject);
CREATE INDEX IF NOT EXISTS idx_grade_student ON grades(student_id);
CREATE INDEX IF NOT EXISTS idx_assessment_subject_bimester ON assessments(subject, bimester);
CREATE INDEX IF NOT EXISTS idx_enrollment_student ON classroom_enrollments(student_id);
CREATE INDEX IF NOT EXISTS idx_enrollment_classroom ON classroom_enrollments(classroom_id);
CREATE INDEX IF NOT EXISTS idx_report_student_year ON report_cards(student_id, academic_year);
CREATE INDEX IF NOT EXISTS idx_announcements_target ON announcements(target_type, classroom_id, student_id);

-- ============================================================================
-- EXPANSÃO SECRETARIA & RECURSOS HUMANOS (Tabelas Aditivas Relacionais)
-- ============================================================================

-- 13. Controle de Sequência de Matrículas (Diferenciação Aluno x Funcionário)
CREATE TABLE IF NOT EXISTS registration_sequences (
    entity_kind TEXT NOT NULL CHECK (entity_kind IN ('ALUNO', 'FUNCIONARIO')),
    year INTEGER NOT NULL,
    last_number INTEGER NOT NULL DEFAULT 0 CHECK (last_number >= 0),
    PRIMARY KEY (entity_kind, year)
);

-- 14. Perfil Estendido do Estudante (1:1 com students)
CREATE TABLE IF NOT EXISTS student_profiles (
    student_id INTEGER PRIMARY KEY,
    social_name TEXT,
    cpf TEXT NOT NULL UNIQUE CHECK (length(cpf) = 11),
    phone TEXT,
    birth_date TEXT NOT NULL,
    nationality TEXT NOT NULL,
    birthplace TEXT NOT NULL,
    blood_type TEXT NOT NULL CHECK (blood_type IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'NAO_INFORMADO')),
    has_food_allergy INTEGER NOT NULL DEFAULT 0 CHECK (has_food_allergy IN (0, 1)),
    food_allergy_details TEXT,
    has_learning_need INTEGER NOT NULL DEFAULT 0 CHECK (has_learning_need IN (0, 1)),
    learning_needs_json TEXT DEFAULT '[]',
    learning_need_other TEXT,
    street TEXT NOT NULL,
    number TEXT NOT NULL,
    neighborhood TEXT NOT NULL,
    cep TEXT NOT NULL CHECK (length(cep) = 8),
    city TEXT NOT NULL,
    state TEXT NOT NULL CHECK (length(state) = 2),
    complement TEXT,
    emergency_contact_name TEXT,
    emergency_contact_phone TEXT,
    emergency_contact_relationship TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- 14b. Necessidades Específicas de Aprendizagem (desacoplada de student_profiles para suporte a alunos legados no AEE - BE-30)
CREATE TABLE IF NOT EXISTS student_learning_needs (
    student_id INTEGER PRIMARY KEY,
    has_learning_need INTEGER NOT NULL DEFAULT 0 CHECK (has_learning_need IN (0, 1)),
    learning_needs_json TEXT DEFAULT '[]',
    learning_need_other TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- 15. Condições de Deficiência do Estudante (Múltipla Escolha)
CREATE TABLE IF NOT EXISTS student_disabilities (
    disability_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('FISICA', 'VISUAL', 'SURDEZ', 'INTELECTUAL', 'TEA', 'SUPERDOTACAO', 'SURDOCEGUEIRA', 'DEFICIENCIA_MULTIPLA', 'OUTRAS')),
    suboption TEXT,
    details TEXT,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- 16. Tecnologias de Locomoção / Órteses / Próteses do Estudante
CREATE TABLE IF NOT EXISTS student_mobility_aids (
    mobility_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    aid_type TEXT NOT NULL CHECK (aid_type IN ('CADEIRA_RODAS', 'MULETA', 'ANDADOR', 'ORTESE', 'PROTESE')),
    limb_location TEXT,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- 17. Recursos de Acessibilidade do Estudante
CREATE TABLE IF NOT EXISTS student_accessibility_resources (
    resource_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    resource_type TEXT NOT NULL CHECK (resource_type IN (
        'TEXTO_AMPLIADO', 'TEXTO_BRAILE', 'LEDOR', 'TRANSCRITOR',
        'INTERPRETE_LIBRAS', 'CUIDADOR', 'TECNOLOGIAS_ASSISTIVAS',
        'ADAPTACAO_ESPACOS', 'OUTROS'
    )),
    details TEXT,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- 18. Filiação e Responsáveis (Mãe, Pai, Legal e Financeiro)
CREATE TABLE IF NOT EXISTS student_guardians (
    guardian_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    guardian_role TEXT NOT NULL CHECK (guardian_role IN ('MAE', 'PAI', 'RESPONSAVEL_LEGAL', 'RESPONSAVEL_FINANCEIRO')),
    name TEXT NOT NULL CHECK (length(name) >= 3),
    cpf TEXT CHECK (cpf IS NULL OR length(cpf) = 11),
    phone TEXT,
    email TEXT,
    has_disability INTEGER NOT NULL DEFAULT 0 CHECK (has_disability IN (0, 1)),
    disability_details TEXT,
    parent_id INTEGER,
    is_legal_guardian INTEGER NOT NULL DEFAULT 0 CHECK (is_legal_guardian IN (0, 1)),
    UNIQUE (student_id, guardian_role),
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (parent_id) REFERENCES parents(parent_id) ON DELETE SET NULL
);

-- 19. Funcionários e Professores (Recursos Humanos)
CREATE TABLE IF NOT EXISTS employees (
    employee_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(name) >= 3),
    social_name TEXT,
    cpf TEXT NOT NULL UNIQUE CHECK (length(cpf) = 11),
    registration TEXT NOT NULL UNIQUE CHECK (registration LIKE 'FUN-%'),
    email TEXT UNIQUE CHECK (email IS NULL OR email = '' OR email LIKE '%@%'),
    phone TEXT,
    role TEXT NOT NULL CHECK (role IN (
        'PROFESSOR', 'SECRETARIO', 'PSICOLOGO', 'PEDAGOGO', 'CUIDADOR',
        'INTERPRETE_LIBRAS', 'TRANSCRITOR', 'AUDIODESCRITOR', 'LEDOR',
        'ASSISTENTE_SOCIAL', 'TECNICO_INFORMATICA', 'TECNICO_LABORATORIO',
        'SERVENTE', 'FAXINEIRO', 'COPEIRO', 'ZELADOR', 'COZINHEIRO',
        'FUNCIONARIO_LIMPEZA', 'SEGURANCA', 'TECNICO_SOM', 'COORDENADOR',
        'DIRETOR', 'SUPERVISOR_PEDAGOGICO', 'CONTADOR', 'OUTROS'
    )),
    role_other TEXT,
    sector TEXT CHECK (sector IS NULL OR sector IN (
        'GERAL', 'PEDAGOGICO', 'ADMINISTRATIVO', 'FINANCEIRO',
        'EDUCACAO_ESPECIAL', 'INFANTIL', 'FUNDAMENTAL_I', 'FUNDAMENTAL_II', 'MEDIO'
    )),
    employment_link TEXT NOT NULL CHECK (employment_link IN (
        'EFETIVO', 'ESTAGIO_REMUNERADO', 'ESTAGIO_NAO_REMUNERADO', 'VOLUNTARIO'
    )),
    contract_type TEXT NOT NULL CHECK (contract_type IN (
        'CLT', 'TERCEIRIZADO_HORA', 'TERCEIRIZADO_POSTO'
    )),
    contract_company TEXT,
    birth_date TEXT NOT NULL,
    nationality TEXT NOT NULL,
    birthplace TEXT NOT NULL,
    blood_type TEXT NOT NULL CHECK (blood_type IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'NAO_INFORMADO')),
    has_food_allergy INTEGER NOT NULL DEFAULT 0 CHECK (has_food_allergy IN (0, 1)),
    food_allergy_details TEXT,
    street TEXT NOT NULL,
    number TEXT NOT NULL,
    neighborhood TEXT NOT NULL,
    cep TEXT NOT NULL CHECK (length(cep) = 8),
    city TEXT NOT NULL,
    state TEXT NOT NULL CHECK (length(state) = 2),
    complement TEXT,
    mother_name TEXT NOT NULL CHECK (length(mother_name) >= 3),
    is_multifunctional_room_teacher INTEGER NOT NULL DEFAULT 0 CHECK (is_multifunctional_room_teacher IN (0, 1)),
    is_aee_teacher INTEGER NOT NULL DEFAULT 0 CHECK (is_aee_teacher IN (0, 1)),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 20. Condições de Deficiência do Funcionário
CREATE TABLE IF NOT EXISTS employee_disabilities (
    disability_id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('FISICA', 'VISUAL', 'SURDEZ', 'INTELECTUAL', 'TEA', 'SUPERDOTACAO', 'SURDOCEGUEIRA', 'DEFICIENCIA_MULTIPLA', 'OUTRAS')),
    suboption TEXT,
    details TEXT,
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE
);

-- 21. Tecnologias de Locomoção / Órteses / Próteses do Funcionário
CREATE TABLE IF NOT EXISTS employee_mobility_aids (
    mobility_id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL,
    aid_type TEXT NOT NULL CHECK (aid_type IN ('CADEIRA_RODAS', 'MULETA', 'ANDADOR', 'ORTESE', 'PROTESE')),
    limb_location TEXT,
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE
);

-- 22. Recursos de Acessibilidade do Funcionário
CREATE TABLE IF NOT EXISTS employee_accessibility_resources (
    resource_id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL,
    resource_type TEXT NOT NULL CHECK (resource_type IN (
        'TEXTO_AMPLIADO', 'TEXTO_BRAILE', 'LEDOR', 'TRANSCRITOR',
        'INTERPRETE_LIBRAS', 'CUIDADOR', 'TECNOLOGIAS_ASSISTIVAS',
        'ADAPTACAO_ESPACOS', 'OUTROS'
    )),
    details TEXT,
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE
);

-- 22b. Disciplinas Lecionadas pelo Funcionário (quando cargo = PROFESSOR)
CREATE TABLE IF NOT EXISTS employee_subjects (
    employee_id INTEGER NOT NULL,
    subject TEXT NOT NULL,
    PRIMARY KEY (employee_id, subject),
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE
);

-- 23. Laudos e Atestados Médicos Comprobatórios (Aluno ou Funcionário)
CREATE TABLE IF NOT EXISTS medical_reports (
    report_id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_kind TEXT NOT NULL CHECK (owner_kind IN ('ALUNO', 'FUNCIONARIO')),
    owner_id INTEGER NOT NULL,
    file_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    file_size INTEGER NOT NULL CHECK (file_size > 0),
    storage_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Índices para Secretaria e Recursos Humanos
CREATE INDEX IF NOT EXISTS idx_student_profile_cpf ON student_profiles(cpf);
CREATE INDEX IF NOT EXISTS idx_student_guardian_student ON student_guardians(student_id);
CREATE INDEX IF NOT EXISTS idx_employee_name ON employees(name);
CREATE INDEX IF NOT EXISTS idx_employee_cpf ON employees(cpf);
CREATE INDEX IF NOT EXISTS idx_employee_registration ON employees(registration);
CREATE INDEX IF NOT EXISTS idx_employee_role ON employees(role);
CREATE INDEX IF NOT EXISTS idx_medical_reports_owner ON medical_reports(owner_kind, owner_id);

-- ============================================================================
-- EXPANSÃO AEE — ATENDIMENTO EDUCACIONAL ESPECIALIZADO (13 Tabelas Aditivas)
-- ============================================================================

-- 24. Escala Semanal dos Profissionais no AEE (Docentes AEE, Libras, Ledores, etc.)
CREATE TABLE IF NOT EXISTS aee_professionals_schedule (
    schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL,
    role_in_aee TEXT NOT NULL,
    weekday TEXT NOT NULL CHECK (weekday IN ('SEGUNDA', 'TERCA', 'QUARTA', 'QUINTA', 'SEXTA', 'SABADO')),
    shift TEXT NOT NULL CHECK (shift IN ('MANHA', 'TARDE', 'NOITE', 'INTEGRAL')),
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    location TEXT DEFAULT 'Sala de Recursos Multifuncionais',
    notes TEXT,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE
);

-- 25. Tipos de Atividade, Suporte Necessário ou Atendimento no AEE
CREATE TABLE IF NOT EXISTS aee_support_types (
    support_type_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE CHECK (length(name) >= 3),
    category TEXT NOT NULL CHECK (category IN (
        'ATENDIMENTO_INDIVIDUAL', 'ATENDIMENTO_GRUPO', 'SALA_RECURSOS',
        'INTERPRETE_LIBRAS', 'TECNOLOGIA_ASSISTIVA', 'ADAPTACAO_MATERIAL',
        'ARTICULACAO_FAMILIA', 'ORIENTACAO_DOCENTE', 'OUTRO'
    )),
    description TEXT DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 26. Cadastro/Admissão de Estudantes no AEE (sincronizado com students/Secretaria)
CREATE TABLE IF NOT EXISTS aee_student_enrollments (
    aee_enrollment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL UNIQUE,
    responsible_employee_id INTEGER,
    start_date TEXT NOT NULL,
    weekly_frequency INTEGER NOT NULL DEFAULT 2 CHECK (weekly_frequency BETWEEN 1 AND 5),
    status TEXT NOT NULL DEFAULT 'ATIVO' CHECK (status IN ('ATIVO', 'CONCLUIDO', 'SUSPENSO')),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (responsible_employee_id) REFERENCES employees(employee_id) ON DELETE SET NULL
);

-- 27. Horário Semanal de Atendimento de Alunos no AEE
CREATE TABLE IF NOT EXISTS aee_student_schedules (
    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,
    support_type_id INTEGER,
    weekday TEXT NOT NULL CHECK (weekday IN ('SEGUNDA', 'TERCA', 'QUARTA', 'QUINTA', 'SEXTA', 'SABADO')),
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    room TEXT DEFAULT 'Sala de Recursos Multifuncionais',
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE,
    FOREIGN KEY (support_type_id) REFERENCES aee_support_types(support_type_id) ON DELETE SET NULL
);

-- 28. Horários Disponibilizados pelo AEE para Chamados / Agendamentos
CREATE TABLE IF NOT EXISTS aee_availability_slots (
    slot_id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL,
    service_type TEXT NOT NULL CHECK (service_type IN (
        'REUNIAO', 'ATENDIMENTO_ALUNO', 'INTERPRETE_LIBRAS',
        'APOIO_ESCOLAR', 'ADAPTACAO_MATERIAL', 'OUTRO_PROFISSIONAL'
    )),
    slot_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    target_audience TEXT NOT NULL DEFAULT 'TODOS' CHECK (target_audience IN ('TODOS', 'DOCENTES', 'PAIS_ESTUDANTES')),
    notes TEXT,
    is_available INTEGER NOT NULL DEFAULT 1 CHECK (is_available IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE
);

-- 29. Agendamentos e Solicitações (Pais, Estudantes, Regentes e AEE)
CREATE TABLE IF NOT EXISTS aee_appointments (
    appointment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    requester_role TEXT NOT NULL CHECK (requester_role IN ('AEE_TEACHER', 'TEACHER', 'PARENT', 'STUDENT')),
    requester_id INTEGER,
    requester_name TEXT NOT NULL,
    student_id INTEGER,
    slot_id INTEGER,
    professional_id INTEGER,
    requested_service TEXT NOT NULL CHECK (requested_service IN (
        'REUNIAO', 'ATENDIMENTO_ALUNO', 'INTERPRETE_LIBRAS',
        'APOIO_ESCOLAR', 'ADAPTACAO_MATERIAL', 'OUTRO_PROFISSIONAL'
    )),
    appointment_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    justification TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDENTE' CHECK (status IN ('PENDENTE', 'CONFIRMADO', 'CONCLUIDO', 'CANCELADO')),
    team_response TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (slot_id) REFERENCES aee_availability_slots(slot_id) ON DELETE SET NULL,
    FOREIGN KEY (professional_id) REFERENCES employees(employee_id) ON DELETE SET NULL
);

-- 30. Registro de Atendimentos Realizados (base para relatórios multi-filtro)
CREATE TABLE IF NOT EXISTS aee_session_logs (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    professional_id INTEGER NOT NULL,
    support_type_id INTEGER,
    session_date TEXT NOT NULL,
    academic_year INTEGER NOT NULL,
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    bimester INTEGER NOT NULL CHECK (bimester BETWEEN 1 AND 4),
    semester INTEGER NOT NULL CHECK (semester IN (1, 2)),
    present INTEGER NOT NULL DEFAULT 1 CHECK (present IN (0, 1)),
    summary TEXT NOT NULL,
    evolution_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (professional_id) REFERENCES employees(employee_id) ON DELETE CASCADE,
    FOREIGN KEY (support_type_id) REFERENCES aee_support_types(support_type_id) ON DELETE SET NULL
);

-- 31. Mensagens entre Pais/Estudantes, Docentes Regentes e Equipe AEE
CREATE TABLE IF NOT EXISTS aee_messages (
    message_id INTEGER PRIMARY KEY AUTOINCREMENT,
    sender_role TEXT NOT NULL CHECK (sender_role IN ('AEE_TEACHER', 'TEACHER', 'PARENT', 'STUDENT')),
    sender_id INTEGER,
    sender_name TEXT NOT NULL,
    recipient_role TEXT NOT NULL CHECK (recipient_role IN ('AEE_TEACHER', 'TEACHER', 'PARENT', 'STUDENT')),
    student_id INTEGER,
    appointment_id INTEGER,
    subject TEXT NOT NULL,
    content TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (appointment_id) REFERENCES aee_appointments(appointment_id) ON DELETE SET NULL
);

-- 32. Documentos e Materiais Didáticos Enviados para Acessibilização / Apoio AEE
CREATE TABLE IF NOT EXISTS aee_shared_documents (
    doc_id INTEGER PRIMARY KEY AUTOINCREMENT,
    sender_role TEXT NOT NULL CHECK (sender_role IN ('AEE_TEACHER', 'TEACHER', 'PARENT', 'STUDENT')),
    sender_id INTEGER,
    sender_name TEXT NOT NULL,
    student_id INTEGER,
    subject_name TEXT,
    title TEXT NOT NULL,
    description TEXT,
    justification TEXT,
    file_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    file_size INTEGER NOT NULL CHECK (file_size > 0),
    storage_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    accessibility_status TEXT NOT NULL DEFAULT 'PENDENTE' CHECK (accessibility_status IN ('PENDENTE', 'EM_ADAPTACAO', 'ACESSIBILIZADO')),
    accessible_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- 33. Plano Educacional Individualizado (PEI)
CREATE TABLE IF NOT EXISTS aee_pei_plans (
    pei_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    academic_year INTEGER NOT NULL,
    responsible_aee_employee_id INTEGER NOT NULL,
    school_name TEXT NOT NULL DEFAULT 'Escola Municipal TrAcEs',
    regular_teacher_name TEXT NOT NULL,
    support_professionals TEXT,
    case_study_anamnesis TEXT NOT NULL,
    cid_or_diagnosis TEXT,
    external_therapies TEXT,
    communication_profile TEXT,
    student_strengths TEXT NOT NULL,
    barriers_identified TEXT NOT NULL,
    aee_plan_strategies TEXT NOT NULL,
    assistive_technologies TEXT,
    srm_activities TEXT,
    weekly_frequency INTEGER NOT NULL DEFAULT 2,
    curricular_adaptations_json TEXT DEFAULT '[]',
    short_term_goals TEXT NOT NULL,
    medium_term_goals TEXT,
    long_term_goals TEXT,
    family_agreements TEXT,
    evaluation_criteria TEXT,
    monitoring_notes TEXT,
    status TEXT NOT NULL DEFAULT 'PUBLICADO' CHECK (status IN ('RASCUNHO', 'PUBLICADO', 'FINALIZADO')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, academic_year),
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (responsible_aee_employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE
);

-- 34. Relatório Anual do PEI (AEE)
CREATE TABLE IF NOT EXISTS aee_pei_annual_reports (
    report_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    academic_year INTEGER NOT NULL,
    pei_id INTEGER,
    responsible_aee_employee_id INTEGER NOT NULL,
    regular_teacher_name TEXT NOT NULL,
    attendance_period TEXT NOT NULL,
    weekly_frequency INTEGER NOT NULL DEFAULT 2,
    initial_cognitive_synthesis TEXT NOT NULL,
    initial_communication_synthesis TEXT,
    initial_motor_synthesis TEXT,
    initial_socioaffective_synthesis TEXT,
    pei_objectives_summary TEXT NOT NULL,
    aee_actions_and_resources TEXT NOT NULL,
    regular_class_and_family_articulation TEXT,
    academic_progress TEXT NOT NULL,
    autonomy_and_socialization_progress TEXT,
    persistent_challenges TEXT,
    conclusive_opinion TEXT NOT NULL DEFAULT 'PERMANENCIA_AEE' CHECK (conclusive_opinion IN (
        'PERMANENCIA_AEE', 'ADAPTACOES_CONTINUAS', 'ALTA_COM_ACOMPANHAMENTO', 'REAVALIACAO'
    )),
    referrals_and_recommendations TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, academic_year),
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (pei_id) REFERENCES aee_pei_plans(pei_id) ON DELETE SET NULL,
    FOREIGN KEY (responsible_aee_employee_id) REFERENCES employees(employee_id) ON DELETE CASCADE
);

-- 35. Práticas Educacionais Acessíveis (Professor Regente)
CREATE TABLE IF NOT EXISTS aee_inclusive_practices (
    practice_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    teacher_id INTEGER,
    teacher_name TEXT NOT NULL,
    classroom_id INTEGER,
    subject TEXT NOT NULL,
    academic_year INTEGER NOT NULL,
    practice_date TEXT NOT NULL,
    practice_title TEXT NOT NULL,
    adapted_methodology TEXT NOT NULL,
    accessibility_resources_used TEXT,
    student_engagement TEXT,
    observations TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (teacher_id) REFERENCES teachers(teacher_id) ON DELETE SET NULL,
    FOREIGN KEY (classroom_id) REFERENCES classrooms(classroom_id) ON DELETE SET NULL
);

-- 36. Relatório Final de Estratégias Educacionais Acessíveis (Professor Regente)
CREATE TABLE IF NOT EXISTS aee_final_strategy_reports (
    report_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    teacher_id INTEGER,
    teacher_name TEXT NOT NULL,
    classroom_id INTEGER,
    subject TEXT NOT NULL,
    academic_year INTEGER NOT NULL,
    strategies_summary TEXT NOT NULL,
    curricular_flexibilizations_applied TEXT NOT NULL,
    evaluation_adaptations_applied TEXT NOT NULL,
    results_achieved TEXT NOT NULL,
    recommendations_next_year TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (teacher_id) REFERENCES teachers(teacher_id) ON DELETE SET NULL,
    FOREIGN KEY (classroom_id) REFERENCES classrooms(classroom_id) ON DELETE SET NULL
);

-- Índices para o Módulo AEE
CREATE INDEX IF NOT EXISTS idx_aee_sessions_scope ON aee_session_logs(academic_year, month, bimester, semester);
CREATE INDEX IF NOT EXISTS idx_aee_sessions_student ON aee_session_logs(student_id);
CREATE INDEX IF NOT EXISTS idx_aee_appointments_status ON aee_appointments(status, appointment_date);
CREATE INDEX IF NOT EXISTS idx_aee_messages_student ON aee_messages(student_id, is_read);
CREATE INDEX IF NOT EXISTS idx_aee_docs_student ON aee_shared_documents(student_id, accessibility_status);
CREATE INDEX IF NOT EXISTS idx_aee_practices_student ON aee_inclusive_practices(student_id, academic_year);


