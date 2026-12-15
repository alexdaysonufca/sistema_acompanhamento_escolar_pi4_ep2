import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../../app/App";
import { ConfirmDialog } from "../shared/ConfirmDialog";
import { MarkdownDocsViewer } from "../shared/MarkdownDocsViewer";
import { setAuthSession, tracesApi } from "../../services/api";

beforeEach(() => {
  window.location.hash = "";
  window.scrollTo = vi.fn() as any;
  // Desde a Etapa 3 (IA-01) as telas só aparecem com sessão ativa: o teste começa autenticado
  window.sessionStorage.clear();
  setAuthSession({ token: "token-de-teste", user: { id: 1, name: "Maria Silva Oliveira", email: "maria.silva@email.com", role: "PARENT" } });
  vi.spyOn(tracesApi, "getHealth").mockResolvedValue({ auth_mode: "enforced", demo_accounts: true });
  vi.spyOn(tracesApi, "login").mockResolvedValue({
    token: "demo-jwt-token",
    user: { id: 1, name: "Maria Silva", email: "maria.silva@email.com", role: "PARENT" },
  });
  vi.spyOn(tracesApi, "getDependents").mockResolvedValue([
    {
      student_id: 1,
      name: "João Silva Oliveira",
      registration: "2024001",
      email: "joao.silva@aluno.escola.edu.br",
      classroom: "9º Ano A",
      shift: "MANHA",
      average_grade: 8.2,
      attendance_rate: 90.0,
      total_absences: 2,
      alerts: { critical_attendance: false, low_grades: false },
    },
  ]);
  vi.spyOn(tracesApi, "getAnnouncements").mockResolvedValue([
    {
      id: 1,
      title: "Reunião Bimestral",
      content: "Convite aos responsáveis.",
      category: "URGENT",
      sender: "Coordenação",
      date_published: "2026-06-20",
      is_read: false,
    },
    {
      id: 2,
      title: "Aviso Lido",
      content: "Comunicado antigo.",
      category: "GENERAL",
      sender: "Secretaria",
      date_published: "2026-06-10",
      is_read: true,
    },
  ]);
  vi.spyOn(tracesApi, "getOpenApiSummary").mockResolvedValue({
    pathCount: 68,
    operationCount: 140,
    version: "1.0.0",
  });
});

afterEach(() => {
  window.sessionStorage.clear();
  cleanup();
  document.documentElement.classList.remove("high-contrast");
  document.documentElement.style.fontSize = "";
  vi.restoreAllMocks();
});

describe("Etapa 5 — Shell Global, Acessibilidade, URL Routing e JWT", () => {
  it("mantém único <main id='main-content'>, não rouba foco no mount inicial e carrega sino dinâmico", async () => {
    const { container } = render(<App />);

    // Único <main> no DOM (A11Y-04)
    const mains = container.querySelectorAll("main");
    expect(mains).toHaveLength(1);
    expect(mains[0].id).toBe("main-content");
    expect(mains[0].className).toContain("scroll-mt-32");

    // Mount inicial não rouba foco para <main> (A11Y-03)
    expect(document.activeElement).not.toBe(mains[0]);

    // Sino dinâmico reflete 1 aviso não lido (FE-04)
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /1 aviso não lido/i })).toBeTruthy();
    });

    // IA-01: não existe mais login automático com senha fixa; a sessão vem da tela de entrada
    expect(tracesApi.login).not.toHaveBeenCalled();
  });

  it("abre Central de Acessibilidade, ativa Alto Contraste, ajusta fonte e fecha com Esc (FE-04 / A11Y-02)", () => {
    render(<App />);

    fireEvent.click(screen.getByRole("button", { name: /Abrir central de acessibilidade/i }));
    expect(screen.getByRole("dialog")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /Ativar Alto Contraste/i }));
    expect(document.documentElement.classList.contains("high-contrast")).toBe(true);

    fireEvent.click(screen.getAllByRole("button", { name: /Aumentar tamanho da fonte/i })[0]);
    expect(document.documentElement.style.fontSize).toBe("110%");

    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("perfil vem da sessão (sem seletor 'Modo'), normaliza a URL e abre Sobre/Integrantes pelo rodapé (IA-01 / FE-02 / FE-03)", async () => {
    // Endereço de outro perfil: a sessão é de responsável, então a URL é corrigida para o perfil dela
    window.location.hash = "#/secretaria/secretaria";
    render(<App />);

    expect(screen.queryByLabelText(/Selecionar módulo ou perfil ativo/i)).toBeNull();
    await waitFor(() => {
      expect(window.location.hash).toBe("#/pais/dashboard");
    });
    expect(screen.getByRole("button", { name: /Sair da conta de Maria Silva Oliveira/i })).toBeTruthy();

    // Abrir Sobre a partir do rodapé
    fireEvent.click(screen.getByRole("button", { name: /Sobre o TrAcEs/i }));
    await waitFor(() => {
      expect(window.location.hash).toBe("#/pais/sobre");
      expect(
        screen.getByRole("heading", {
          level: 1,
          name: /Sobre o TrAcEs — Trilha de Acompanhamento Estudantil/i,
        })
      ).toBeTruthy();
    });

    // Voltar ao Painel retorna à tela inicial do perfil da sessão
    fireEvent.click(screen.getByRole("button", { name: /Voltar ao Painel/i }));
    await waitFor(() => {
      expect(window.location.hash).toBe("#/pais/dashboard");
    });
  });

  it("ConfirmDialog renderiza alertdialog acessível e responde a Confirmar / Cancelar / Escape", () => {
    const onConfirm = vi.fn();
    const onCancel = vi.fn();
    render(
      <ConfirmDialog
        open
        destructive
        title="Excluir registro"
        description="Esta ação é irreversível."
        onConfirm={onConfirm}
        onCancel={onCancel}
      />
    );

    expect(screen.getByRole("alertdialog")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Confirmar/i }));
    expect(onConfirm).toHaveBeenCalledTimes(1);

    fireEvent.keyDown(window, { key: "Escape" });
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("MarkdownDocsViewer exibe 100% dos documentos replicados em frontend/public/docs/pi4-ep2", async () => {
    const publicEp2Dir = path.resolve(__dirname, "../../../public/docs/pi4-ep2");
    const diskDocs = fs
      .readdirSync(publicEp2Dir, { withFileTypes: true })
      .filter((entry) => entry.isFile())
      .map((entry) => entry.name)
      .sort();

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        text: async () => "# Documento EP2\n\nConteúdo validado.",
      })
    );

    render(<MarkdownDocsViewer />);
    // IA-04: o leitor não repete o menu com "Voltar ao Swagger UI"
    expect(screen.queryByRole("button", { name: /Voltar ao Swagger/i })).toBeNull();

    const docSelect = screen.getByLabelText(/2\. Selecione o Documento/i) as HTMLSelectElement;
    const optionValues = Array.from(docSelect.options)
      .map((opt) => opt.value)
      .sort();

    expect(optionValues).toEqual(diskDocs);
    // nenhum documento exibido pode ser arquivo que o git ignora (.gitignore ou .git/info/exclude)
    const ignorados = execFileSync(
      "git",
      ["ls-files", "--others", "--ignored", "--exclude-standard", "--", "."],
      { cwd: publicEp2Dir, encoding: "utf-8" }
    ).trim();
    expect(ignorados).toBe("");

    await waitFor(() => {
      expect(screen.getByText(/Documento EP2/i)).toBeTruthy();
    });

    vi.unstubAllGlobals();
  });
});
