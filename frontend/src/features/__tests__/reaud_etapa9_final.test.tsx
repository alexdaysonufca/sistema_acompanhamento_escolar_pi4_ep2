/**
 * Reauditoria UX/QA — Etapa 9 do plano de correções: reauditoria final.
 * No celular, a barra de acessibilidade + o cabeçalho fixos passam de 200 px. Ao trocar de tela,
 * o foco no <main> rolava a página e escondia o título atrás do cabeçalho; os links de salto e a
 * navegação por blocos dos formulários usavam uma margem fixa menor que essa altura.
 */
import React from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../../app/App";
import { scrollBelowStickyHeader } from "../shared/scrollBelowStickyHeader";
import { setAuthSession, tracesApi } from "../../services/api";

beforeEach(() => {
  window.sessionStorage.clear();
  window.scrollTo = vi.fn() as any;
  vi.spyOn(tracesApi, "getHealth").mockResolvedValue({ auth_mode: "enforced", demo_accounts: true });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("Título visível depois da troca de tela", () => {
  it("o foco vai para o <main> sem rolar a página", async () => {
    setAuthSession({ token: "t", user: { id: 1, name: "Maria Silva Oliveira", email: "maria.silva@email.com", role: "PARENT" } });
    vi.spyOn(tracesApi, "getDependents").mockResolvedValue([]);
    vi.spyOn(tracesApi, "getAnnouncements").mockResolvedValue([]);
    window.location.hash = "#/pais/dashboard";
    render(<App />);
    const main = await screen.findByRole("main");
    const foco = vi.spyOn(main, "focus");
    fireEvent.click(screen.getByRole("button", { name: /^Avisos$/ }));
    await waitFor(() => expect(foco).toHaveBeenCalled());
    expect(foco).toHaveBeenCalledWith({ preventScroll: true });
  });
});

describe("Rolagem abaixo do bloco fixo do topo", () => {
  it("desconta a altura medida do cabeçalho e não rola para itens do próprio cabeçalho", () => {
    document.body.innerHTML = `<div id="barra-fixa"><nav id="menu"></nav></div><section id="alvo"></section>`;
    const fixo = document.getElementById("barra-fixa")!;
    Object.defineProperty(fixo, "offsetHeight", { configurable: true, value: 210 });
    const alvo = document.getElementById("alvo")!;
    alvo.getBoundingClientRect = () => ({ top: 900 } as DOMRect);
    scrollBelowStickyHeader(alvo, "smooth");
    expect(window.scrollTo).toHaveBeenCalledWith({ top: 900 - 210 - 8, behavior: "smooth" });

    (window.scrollTo as any).mockClear();
    scrollBelowStickyHeader(document.getElementById("menu"));
    expect(window.scrollTo).not.toHaveBeenCalled();
  });
});
