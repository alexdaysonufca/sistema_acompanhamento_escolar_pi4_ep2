/**
 * FE-16: alterações pendentes (notas e chamada não publicadas, formulários longos não salvos).
 *
 * Cada tela informa, por uma chave, se tem algo não salvo (`useUnsavedChanges`). O App consulta
 * `hasUnsavedChanges()` antes de navegar pelo menu, pelos links de voltar ou pelo "Sair" e pede
 * confirmação; ao recarregar ou fechar a aba, o navegador mostra o próprio aviso (`beforeunload`).
 */
import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";

type Registry = {
  setPending: (key: string, message: string | null) => void;
};

type ContextValue = Registry & {
  /** Executa `action` direto ou, se houver algo não salvo, depois da confirmação do usuário. */
  requestLeave: (action: () => void) => void;
};

const UnsavedChangesContext = createContext<ContextValue>({
  setPending: () => undefined,
  requestLeave: (action) => action(),
});

export function useUnsavedChangesRegistry() {
  const pendingRef = useRef<Map<string, string>>(new Map());
  const [count, setCount] = useState(0);

  const setPending = useCallback((key: string, message: string | null) => {
    const map = pendingRef.current;
    const had = map.has(key);
    if (message) map.set(key, message);
    else map.delete(key);
    if (had !== map.has(key)) setCount(map.size);
  }, []);

  const hasUnsavedChanges = useCallback(() => pendingRef.current.size > 0, []);
  const pendingMessages = useCallback(() => Array.from(pendingRef.current.values()), []);
  const discardAll = useCallback(() => {
    pendingRef.current.clear();
    setCount(0);
  }, []);

  useEffect(() => {
    if (count === 0 || typeof window === "undefined") return;
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, [count]);

  const registry = useMemo<Registry>(() => ({ setPending }), [setPending]);
  return { registry, hasUnsavedChanges, pendingMessages, discardAll };
}

export function UnsavedChangesProvider({
  registry,
  requestLeave,
  children,
}: {
  registry: Registry;
  requestLeave: (action: () => void) => void;
  children: React.ReactNode;
}) {
  const value = useMemo(() => ({ ...registry, requestLeave }), [registry, requestLeave]);
  return <UnsavedChangesContext.Provider value={value}>{children}</UnsavedChangesContext.Provider>;
}

/** Guarda de saída para botões dentro das telas (ex.: "Voltar à listagem" de um formulário). */
export function useLeaveGuard() {
  return useContext(UnsavedChangesContext).requestLeave;
}

/** Marca a tela como tendo alterações não salvas enquanto `dirty` for verdadeiro. */
export function useUnsavedChanges(key: string, dirty: boolean, message: string) {
  const { setPending } = useContext(UnsavedChangesContext);
  useEffect(() => {
    setPending(key, dirty ? message : null);
  }, [key, dirty, message, setPending]);
  useEffect(() => () => setPending(key, null), [key, setPending]);
}
