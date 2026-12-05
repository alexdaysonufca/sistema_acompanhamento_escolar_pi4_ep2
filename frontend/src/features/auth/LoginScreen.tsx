/**
 * Tela de entrada (Etapa 3 do plano de correções — IA-01 / decisão D1).
 *
 * - Formulário de e-mail e senha: o perfil vem da conta autenticada pela API.
 * - Atalhos "Entrar como…" com as contas de demonstração: só aparecem quando `GET /api/health`
 *   informa `demo_accounts: true` (ambiente de desenvolvimento). Cada atalho faz o mesmo login
 *   real, com e-mail e senha, pelo `POST /api/auth/login`.
 */
import React, { useEffect, useId, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Briefcase,
  ClipboardList,
  Code2,
  GraduationCap,
  HeartHandshake,
  Info,
  LogIn,
  Users,
} from "lucide-react";
import { tracesApi } from "../../services/api";
import type { AuthResponse } from "../../types/api";

/** Senha das contas de demonstração, documentada no README (existem só com ENV=development). */
export const DEMO_PASSWORD = "traces123";

export const DEMO_ACCOUNTS = [
  { email: "maria.silva@email.com", perfil: "Responsável", nome: "Maria Silva Oliveira", tarefa: "Boletim, frequência, avisos e AEE dos três filhos", Icon: Users },
  { email: "joao.silva@aluno.escola.edu.br", perfil: "Estudante", nome: "João Silva Oliveira", tarefa: "Os próprios dados escolares e o AEE", Icon: GraduationCap },
  { email: "carlos.mendes@escola.edu.br", perfil: "Docente", nome: "Prof. Carlos Mendes", tarefa: "Notas, chamada, avisos e apoio do AEE", Icon: BookOpen },
  { email: "aee@escola.edu.br", perfil: "Equipe AEE", nome: "Atendimento Educacional Especializado", tarefa: "Estudantes, agenda, PEI e chamados", Icon: HeartHandshake },
  { email: "secretaria@escola.edu.br", perfil: "Secretaria", nome: "Secretaria Escolar", tarefa: "Fichas, matrículas, enturmação e laudos", Icon: ClipboardList },
  { email: "rh@escola.edu.br", perfil: "Recursos Humanos", nome: "Recursos Humanos", tarefa: "Professores e funcionários", Icon: Briefcase },
  { email: "dev@traces.edu.br", perfil: "Desenvolvedor", nome: "Equipe de desenvolvimento", tarefa: "Documentação da API e Swagger UI", Icon: Code2 },
] as const;

export function LoginScreen({
  onLoggedIn,
  notice,
  highContrast,
}: {
  onLoggedIn: (auth: AuthResponse) => void;
  notice?: string | null;
  highContrast: boolean;
}) {
  const formId = useId();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState<string | null>(null);
  const [demoAvailable, setDemoAvailable] = useState(false);

  useEffect(() => {
    let active = true;
    tracesApi.getHealth().then((health) => {
      if (active) setDemoAvailable(health?.demo_accounts === true);
    });
    return () => {
      active = false;
    };
  }, []);

  const signIn = async (loginEmail: string, loginPassword: string, origin: string) => {
    setError(null);
    setSubmitting(origin);
    try {
      const auth = await tracesApi.login(loginEmail.trim(), loginPassword);
      onLoggedIn(auth);
    } catch (err: any) {
      setError(
        err?.status === 401
          ? "E-mail ou senha incorretos. Confira os dados e tente de novo."
          : err?.message || "Não foi possível entrar agora. Tente novamente em instantes."
      );
    } finally {
      setSubmitting(null);
    }
  };

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    const errors: { email?: string; password?: string } = {};
    if (!email.trim()) errors.email = "Informe o seu e-mail.";
    if (!password) errors.password = "Informe a sua senha.";
    setFieldErrors(errors);
    if (errors.email || errors.password) {
      document.getElementById(errors.email ? `${formId}-email` : `${formId}-password`)?.focus();
      return;
    }
    void signIn(email, password, "form");
  };

  const card = highContrast
    ? "bg-black border-2 border-yellow-400 text-white"
    : "bg-white border border-[#D5DEEA] text-[#1A2332] shadow-sm";
  const input = highContrast
    ? "bg-black border-2 border-yellow-400 text-white placeholder:text-gray-300"
    : "bg-white border-2 border-[#5A6878] text-[#1A2332] placeholder:text-[#5A6878]";
  const primaryButton = highContrast
    ? "bg-yellow-400 text-black border-2 border-yellow-400"
    : "bg-[#1B4F8A] text-white hover:bg-[#143B66]";

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8">
      <h1 className="text-2xl sm:text-3xl font-bold font-['Source_Serif_4']">Entrar no TrAcEs</h1>
      <p className={`mt-1 text-sm ${highContrast ? "text-gray-200" : "text-[#4A5568]"}`}>
        Acompanhamento escolar para famílias, estudantes, docentes e equipe da escola.
      </p>

      {notice && (
        <div
          role="status"
          className={`mt-4 flex items-start gap-2 rounded-lg px-4 py-3 text-sm ${
            highContrast ? "border-2 border-yellow-400" : "bg-[#FFF7E6] border border-[#E2B04A] text-[#5C4100]"
          }`}
        >
          <Info size={18} aria-hidden className="mt-0.5 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      <div className={`mt-6 grid gap-6 ${demoAvailable ? "lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]" : "max-w-md"}`}>
        <section aria-labelledby={`${formId}-form-title`} className={`rounded-xl p-5 sm:p-6 ${card}`}>
          <h2 id={`${formId}-form-title`} className="text-lg font-bold">
            Entrar com e-mail e senha
          </h2>
          <form onSubmit={handleSubmit} noValidate className="mt-4 flex flex-col gap-4">
            <div className="flex flex-col gap-1">
              <label htmlFor={`${formId}-email`} className="text-sm font-semibold">
                E-mail
              </label>
              <input
                id={`${formId}-email`}
                name="email"
                type="email"
                autoComplete="username"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                aria-invalid={fieldErrors.email ? "true" : "false"}
                aria-describedby={fieldErrors.email ? `${formId}-email-error` : undefined}
                className={`min-h-[44px] rounded-lg px-3 text-sm focus:outline-none focus:ring-2 focus:ring-yellow-400 ${input}`}
              />
              {fieldErrors.email && (
                <p id={`${formId}-email-error`} className={`text-xs font-semibold ${highContrast ? "text-yellow-300" : "text-[#B42318]"}`}>
                  {fieldErrors.email}
                </p>
              )}
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor={`${formId}-password`} className="text-sm font-semibold">
                Senha
              </label>
              <input
                id={`${formId}-password`}
                name="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-invalid={fieldErrors.password ? "true" : "false"}
                aria-describedby={fieldErrors.password ? `${formId}-password-error` : undefined}
                className={`min-h-[44px] rounded-lg px-3 text-sm focus:outline-none focus:ring-2 focus:ring-yellow-400 ${input}`}
              />
              {fieldErrors.password && (
                <p id={`${formId}-password-error`} className={`text-xs font-semibold ${highContrast ? "text-yellow-300" : "text-[#B42318]"}`}>
                  {fieldErrors.password}
                </p>
              )}
            </div>
            {error && (
              <div
                role="alert"
                className={`flex items-start gap-2 rounded-lg px-3 py-2 text-sm ${
                  highContrast ? "border-2 border-yellow-400 text-yellow-300" : "bg-[#FDECEC] border border-[#F3B5B5] text-[#8A1C1C]"
                }`}
              >
                <AlertTriangle size={16} aria-hidden className="mt-0.5 shrink-0" />
                <span>{error}</span>
              </div>
            )}
            <button
              type="submit"
              disabled={submitting !== null}
              className={`min-h-[44px] inline-flex items-center justify-center gap-2 rounded-lg px-4 text-sm font-bold focus:outline-none focus:ring-2 focus:ring-yellow-400 disabled:opacity-60 ${primaryButton}`}
            >
              <LogIn size={18} aria-hidden />
              {submitting === "form" ? "Entrando..." : "Entrar"}
            </button>
          </form>
        </section>

        {demoAvailable && (
          <section aria-labelledby={`${formId}-demo-title`} className={`rounded-xl p-5 sm:p-6 ${card}`}>
            <h2 id={`${formId}-demo-title`} className="text-lg font-bold">
              Acesso rápido — contas de demonstração
            </h2>
            <p className={`mt-1 text-sm ${highContrast ? "text-gray-200" : "text-[#4A5568]"}`}>
              Ambiente de desenvolvimento. Cada botão entra com a conta de exemplo do perfil (senha{" "}
              <code className="font-mono">{DEMO_PASSWORD}</code>). Para trocar de perfil, use “Sair” no topo da página.
            </p>
            <ul className="mt-4 grid gap-2 sm:grid-cols-2">
              {DEMO_ACCOUNTS.map(({ email: accountEmail, perfil, nome, tarefa, Icon }) => (
                <li key={accountEmail}>
                  <button
                    type="button"
                    disabled={submitting !== null}
                    onClick={() => void signIn(accountEmail, DEMO_PASSWORD, accountEmail)}
                    aria-label={`Entrar como ${perfil}: ${nome}`}
                    className={`w-full h-full min-h-[44px] text-left rounded-lg px-3 py-2.5 flex items-start gap-3 focus:outline-none focus:ring-2 focus:ring-yellow-400 disabled:opacity-60 ${
                      highContrast
                        ? "border-2 border-yellow-400 hover:bg-yellow-400 hover:text-black"
                        : "border border-[#C8D5E8] bg-[#F7FAFD] hover:bg-[#EAF1FA] hover:border-[#1B4F8A]"
                    }`}
                  >
                    <Icon size={20} aria-hidden className="mt-0.5 shrink-0" />
                    <span className="flex flex-col">
                      <span className="text-sm font-bold">
                        {submitting === accountEmail ? "Entrando..." : perfil}
                      </span>
                      <span className="text-xs">{nome}</span>
                      <span className={`text-xs ${highContrast ? "text-gray-200" : "text-[#4A5568]"}`}>{tarefa}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  );
}
