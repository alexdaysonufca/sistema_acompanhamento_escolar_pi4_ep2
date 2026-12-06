/**
 * Reauditoria UX/QA — Etapa 3 do plano de correções: login, sessão e perfis.
 * Cobre IA-01 (tela de entrada, "Sair", sem seletor de perfis nem senha fixa), FE-01 (telas só
 * montam com sessão; 401 leva de volta à entrada), FE-06 (estudante sem seletor de dependentes)
 * e FE-24 (mensagens de erro compreensíveis).
 */
import React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../../app/App";
import {
  ApiRequestError,
  friendlyErrorMessage,
  getAuthToken,
  setAuthSession,
  tracesApi,
} from "../../services/api";

const DEPENDENTES = [
  {
    student_id: 1,
    name: "João Silva Oliveira",
    registration: "2024001",
    email: "joao.silva@aluno.escola.edu.br",
    classroom: "9º Ano A",
    shift: "MANHA",
    average_grade: 8.6,
    attendance_rate: 95.2,
    total_absences: 1,
    alerts: { critical_attendance: false, low_grades: false },
  },
];

function mockPortalFamilia() {
  vi.spyOn(tracesApi, "getDependents").mockResolvedValue(DEPENDENTES as any);
  vi.spyOn(tracesApi, "getAnnouncements").mockResolvedValue([]);
}

beforeEach(() => {
  window.sessionStorage.clear();
  window.location.hash = "";
  window.scrollTo = vi.fn() as any;
  vi.spyOn(tracesApi, "getHealth").mockResolvedValue({ auth_mode: "enforced", demo_accounts: true });
});

afterEach(() => {
  cleanup();
  window.sessionStorage.clear();
  vi.restoreAllMocks();
});

describe("Etapa 3 — Tela de entrada e sessão (IA-01 / FE-01)", () => {
  it("sem sessão mostra a tela de entrada, sem menu de perfis nem dados de nenhum perfil", async () => {
    const dependents = vi.spyOn(tracesApi, "getDependents");
    render(<App />);
    expect(screen.getByRole("heading", { level: 1, name: /Entrar no TrAcEs/i })).toBeTruthy();
    expect(screen.queryByLabelText(/Selecionar módulo ou perfil ativo/i)).toBeNull();
    expect(screen.queryByRole("navigation", { name: /Navegação principal/i })).toBeNull();
    await waitFor(() => expect(window.location.hash).toBe("#/entrar"));
    expect(dependents).not.toHaveBeenCalled();
    expect(document.title).toBe("Entrar — TrAcEs");
  });

  it("atalhos de demonstração só aparecem quando a API informa contas de demonstração ativas", async () => {
    render(<App />);
    expect(await screen.findByRole("button", { name: /Entrar como Secretaria/i })).toBeTruthy();
    expect(screen.getAllByRole("button", { name: /^Entrar como /i })).toHaveLength(7);
    cleanup();

    vi.spyOn(tracesApi, "getHealth").mockResolvedValue({ auth_mode: "enforced", demo_accounts: false });
    render(<App />);
    await waitFor(() => expect(tracesApi.getHealth).toHaveBeenCalled());
    expect(screen.queryByRole("button", { name: /^Entrar como /i })).toBeNull();
    expect(screen.getByLabelText("E-mail")).toBeTruthy();
  });

  it("valida campos vazios sem chamar a API e mostra erro claro para senha incorreta", async () => {
    const login = vi
      .spyOn(tracesApi, "login")
      .mockRejectedValue(new ApiRequestError("Sua sessão expirou", 401));
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /^Entrar$/i }));
    expect(await screen.findByText(/Informe o seu e-mail/i)).toBeTruthy();
    expect(screen.getByText(/Informe a sua senha/i)).toBeTruthy();
    expect(login).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("E-mail"), { target: { value: "maria.silva@email.com" } });
    fireEvent.change(screen.getByLabelText("Senha"), { target: { value: "errada" } });
    fireEvent.click(screen.getByRole("button", { name: /^Entrar$/i }));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toMatch(/E-mail ou senha incorretos/i);
    expect(login).toHaveBeenCalledWith("maria.silva@email.com", "errada");
  });

  it("atalho faz login real com e-mail e senha, abre o perfil da conta e retoma o endereço pedido", async () => {
    mockPortalFamilia();
    window.location.hash = "#/pais/avisos";
    vi.spyOn(tracesApi, "login").mockImplementation(async (email: string) => {
      const auth = { token: "token-maria", user: { id: 1, name: "Maria Silva Oliveira", email, role: "PARENT" as const } };
      setAuthSession(auth);
      return auth;
    });
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: /Entrar como Responsável/i }));
    expect(tracesApi.login).toHaveBeenCalledWith("maria.silva@email.com", "traces123");
    await waitFor(() => expect(window.location.hash).toBe("#/pais/avisos"));
    expect(screen.getByRole("button", { name: /Sair da conta de Maria Silva Oliveira/i })).toBeTruthy();
    expect(getAuthToken()).toBe("token-maria");
  });

  it("Sair encerra a sessão e volta para a tela de entrada", async () => {
    mockPortalFamilia();
    setAuthSession({ token: "token-maria", user: { id: 1, name: "Maria Silva Oliveira", email: "maria.silva@email.com", role: "PARENT" } });
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: /Sair da conta de Maria Silva Oliveira/i }));
    expect(await screen.findByRole("heading", { level: 1, name: /Entrar no TrAcEs/i })).toBeTruthy();
    expect(getAuthToken()).toBeNull();
    expect(window.location.hash).toBe("#/entrar");
  });

  it("401 em qualquer tela (sessão expirada) volta para a entrada com aviso, sem mensagem técnica", async () => {
    setAuthSession({ token: "token-vencido", user: { id: 1, name: "Maria Silva Oliveira", email: "maria.silva@email.com", role: "PARENT" } });
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({ error: "Token JWT expirado.", mensagem: "Token JWT expirado.", code: 401 }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      ) as any
    );
    render(<App />);
    expect(await screen.findByRole("heading", { level: 1, name: /Entrar no TrAcEs/i })).toBeTruthy();
    expect(screen.getByText(/Sua sessão expirou. Entre novamente para continuar./i)).toBeTruthy();
    expect(screen.queryByText(/Token JWT expirado/i)).toBeNull();
    expect(getAuthToken()).toBeNull();
  });
});

describe("Etapa 3 — Estudante só vê os próprios dados (FE-06)", () => {
  it("perfil Estudante não tem seletor de dependentes e usa o id do próprio token", async () => {
    mockPortalFamilia();
    setAuthSession({ token: "token-joao", user: { id: 1, name: "João Silva Oliveira", email: "joao.silva@aluno.escola.edu.br", role: "STUDENT" } });
    window.location.hash = "#/estudante/avisos";
    render(<App />);
    await waitFor(() => expect(tracesApi.getDependents).toHaveBeenCalledWith());
    expect(await screen.findByText(/Estudante:\s*João Silva Oliveira \(9º Ano A\)/i)).toBeTruthy();
    expect(screen.queryByLabelText(/^Estudante:$/i)).toBeNull();
    await waitFor(() => expect(tracesApi.getAnnouncements).toHaveBeenCalledWith(1));
  });
});

describe("Etapa 3 — Mensagens de erro compreensíveis (FE-24)", () => {
  it("traduz códigos HTTP e esconde detalhes técnicos", () => {
    expect(friendlyErrorMessage(401, { error: "Token JWT expirado." })).toMatch(/Sua sessão expirou/);
    expect(
      friendlyErrorMessage(403, {
        error: "Perfil 'PARENT' não autorizado para GET /api/secretaria/students.",
        mensagem: "Perfil 'PARENT' não autorizado para GET /api/secretaria/students.",
      })
    ).toBe("Seu perfil não tem acesso a esta informação.");
    expect(
      friendlyErrorMessage(403, { mensagem: "Somente a equipe do AEE pode confirmar, concluir ou responder agendamentos." })
    ).toMatch(/Somente a equipe do AEE/);
    expect(friendlyErrorMessage(500, { error: "Traceback ..." })).toMatch(/Tente novamente em instantes/);
    expect(friendlyErrorMessage(409, { mensagem: "Já existe um estudante com este e-mail." })).toBe(
      "Já existe um estudante com este e-mail."
    );
  });

  it("falha de carregamento mostra aviso com 'Tentar de novo', que repete a consulta", async () => {
    let indisponivel = true;
    vi.spyOn(tracesApi, "getDependents").mockResolvedValue(DEPENDENTES as any);
    vi.spyOn(tracesApi, "getAnnouncements").mockImplementation(async () => {
      if (indisponivel) {
        throw new ApiRequestError(friendlyErrorMessage(500, { error: "Traceback ..." }), 500);
      }
      return [];
    });
    setAuthSession({ token: "token-maria", user: { id: 1, name: "Maria Silva Oliveira", email: "maria.silva@email.com", role: "PARENT" } });
    window.location.hash = "#/pais/avisos";
    render(<App />);
    const retry = await screen.findByRole("button", { name: /Tentar de novo/i });
    expect(screen.getByText(/Não foi possível concluir a operação agora/i)).toBeTruthy();
    expect(screen.queryByText(/Traceback/)).toBeNull();
    expect(screen.queryByText(/Tudo em dia!/i)).toBeNull();

    indisponivel = false;
    fireEvent.click(retry);
    expect(await screen.findByText(/Tudo em dia!/i)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Tentar de novo/i })).toBeNull();
  });
});
