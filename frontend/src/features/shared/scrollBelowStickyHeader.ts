/**
 * Rola até o elemento deixando-o logo abaixo do bloco fixo do topo (barra de acessibilidade +
 * cabeçalho, `#barra-fixa`). A altura desse bloco muda com a largura da tela e com o tamanho da
 * letra — no celular passa de 200 px —, por isso é medida na hora, em vez de um `scroll-margin`
 * fixo, que deixava o título da seção escondido atrás do cabeçalho (reauditoria final).
 */
export function scrollBelowStickyHeader(target: HTMLElement | null, behavior: ScrollBehavior = "auto"): void {
  if (!target || typeof window === "undefined") return;
  const fixo = document.getElementById("barra-fixa");
  if (fixo?.contains(target)) return;
  const topo = target.getBoundingClientRect().top + window.scrollY - (fixo?.offsetHeight ?? 0) - 8;
  window.scrollTo?.({ top: Math.max(0, topo), behavior });
}
