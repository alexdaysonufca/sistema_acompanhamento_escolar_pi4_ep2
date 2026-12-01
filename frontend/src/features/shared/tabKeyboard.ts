/**
 * A11Y-08: padrão WAI-ARIA de abas — setas (← → ↑ ↓), Home e End movem o foco e ativam a aba.
 * Uso: `onKeyDown={handleTabListKeyDown}` no elemento `role="tablist"` e
 * `tabIndex={selecionada ? 0 : -1}` em cada `role="tab"` (só a aba ativa entra na ordem do Tab).
 */
import type React from "react";

export function handleTabListKeyDown(event: React.KeyboardEvent<HTMLElement>) {
  const tabs = Array.from(event.currentTarget.querySelectorAll<HTMLElement>('[role="tab"]')).filter(
    (tab) => !tab.hasAttribute("disabled")
  );
  const current = tabs.indexOf(document.activeElement as HTMLElement);
  if (current < 0 || tabs.length === 0) return;
  let next = -1;
  if (event.key === "ArrowRight" || event.key === "ArrowDown") next = (current + 1) % tabs.length;
  else if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = (current - 1 + tabs.length) % tabs.length;
  else if (event.key === "Home") next = 0;
  else if (event.key === "End") next = tabs.length - 1;
  if (next < 0) return;
  event.preventDefault();
  tabs[next].focus();
  tabs[next].click();
}
