# Especificação de Tecnologias do Frontend, Acessibilidade e Testes — PI4-EP2

- **Projeto:** TrAcEs — Trilha de Acompanhamento Estudantil
- **Entregável:** Entregável Parcial 2 (EP2) — Frontend SPA Integrado à API RESTful Completa
- **Disciplina:** Projeto Integrado IV `[ADS0039]` — Integração de Sistemas
- **Instituição:** Universidade Federal do Cariri (UFCA) — Centro de Educação a Distância (CEAD)
- **Curso:** Análise e Desenvolvimento de Sistemas (ADS)
- **Estudantes:** Antonio Alex Dayson Tomaz (`2023009790`) e Maria Alexsandra Tomaz (`2023018799`)
- **Data:** 14/12/2026

---

## 1. Arquitetura e Stack Tecnológico do Frontend (`frontend/`)

A camada de interface do **TrAcEs** foi construída como uma **Single Page Application (SPA)** orientada a módulos de domínio, com tipagem estática rigorosa, carregamento sob demanda (`React.lazy` + `Suspense`), roteamento via hash (`#/<perfil>/<tela>`) e cobertura automatizada de componentes no **Vitest**.

| Tecnologia | Versão | Finalidade no Projeto (PI4-EP2) |
| :--- | :---: | :--- |
| **React & React DOM** | `18.3.1` | Construção declarativa dos `7` portais RBAC (`PARENT`, `STUDENT`, `TEACHER`, `SECRETARY`, `HR`, `AEE`, `DEV`) e componentes reutilizáveis |
| **TypeScript** | `5.x` | Contratos estáticos de API (`api.ts`), DTOs de Secretaria/RH/AEE e verificação obrigatória `tsc --noEmit` (`0` erros no CI) |
| **Vite** | `6.3.5` | Bundler com HMR, code-splitting automático (chunk principal `index-*.js` ~`374 kB`) e proxy local (`/api`, `/docs`, `/openapi.json`) |
| **Tailwind CSS** | `4.1.12` | Tokens de design acessível, modo Alto Contraste AAA (`html.high-contrast`), folhas de impressão e layout responsivo (`375px`–`1280px`) |
| **Radix UI & Lucide React** | `1.x` / `0.487` | Primitivas acessíveis e ícones vetoriais SVG com `aria-hidden="true"` para codificação semântica tripla |
| **react-markdown & remark-gfm** | `10.x` / `4.x` | Renderização estruturada de documentação GFM (tabelas, blocos de código com cópia e diagramas Mermaid sob demanda) no Modo Dev |
| **Mermaid.js** | `11.x` | Carregado dinamicamente (`import("mermaid")`) apenas quando o usuário abre documentos com diagramas arquiteturais |
| **Vitest & Testing Library** | `3.x` / `16.x` | Suíte automatizada de **`55` testes em `10` arquivos** integrada ao `scripts/ci_local.py` e ao GitHub Actions |

---

## 2. Organização Modular de Pastas (`frontend/src/`)

O diretório `frontend/src/` reúne **`78` arquivos** (`27.993` linhas de código TypeScript/TSX/CSS) distribuídos por domínio funcional:

```text
frontend/src/
├── app/
│   └── App.tsx                       # Shell global, hash routing, React.lazy + Suspense, JWT em background
├── assets/
│   └── pictograms/
│       └── pcd/                      # 10 pictogramas oficiais PCD otimizados (128x128 PNG, 78,5 KB total)
├── services/
│   └── api.ts                        # Cliente REST tipado (GET/POST/PUT/DELETE, Bearer JWT, fallback API)
├── styles/
│   └── globals.css                   # Design tokens, Alto Contraste AAA (>= 7:1), print e mobile 375px
└── features/
    ├── parent/                       # Dashboard, Boletim, Notas (read-only), Frequência, Avisos, AEE Família
    ├── teacher/                      # Painel Docente, Grade/Chamada real SQLite, Notas em lote, AEE Regente
    ├── secretaria/                   # Dossiê ALU, contatos obrigatórios, Contato de Emergência, inclusão, laudos
    ├── rh/                           # Servidores FUN, 25 cargos, vínculo/terceirização, atuação SRM/AEE
    ├── aee/                          # Módulo AEE pleno (equipe, slots, busca/matrícula, PEI, sessões, relatórios)
    ├── shared/                       # Header, Footer, AccessibilityModal, ConfirmDialog, Pictogramas, DocsViewer
    └── __tests__/                    # 10 suítes Vitest (55 testes automatizados)
```

---

## 3. Recursos de Acessibilidade Digital (`WCAG 2.1 AA` / `AAA`) e Pictogramas PCD

1. **Central de Acessibilidade (`AccessibilityModal`) e Barra Superior:**
   - Alternância de **Alto Contraste AAA (`>= 7:1`)** com sincronização de foco visível e suporte a `prefers-contrast: more`.
   - Controle de escala tipográfica (`80%` a `140%` em `rem`) e respeito a `prefers-reduced-motion: reduce`.
   - Skip Links (`#main-content`, `#main-nav`, `#footer`), único `<main id="main-content">` por tela e `scroll-mt-32` para evitar ocultação sob o cabeçalho fixo.
2. **Interação Segura e Semântica:**
   - `ConfirmDialog` acessível (`role="alertdialog"`, `Escape`, foco controlado) substituindo integralmente `window.confirm` e `window.alert`.
   - Validação inline com destaque de erro por campo, máscaras visuais de CPF/CEP/telefone e `aria-live="polite"` para feedbacks assíncronos.
3. **Pictogramas Oficiais PCD (`DisabilityPictogramBadges.tsx`):**
   - `10` pictogramas oficiais otimizados em `frontend/src/assets/pictograms/pcd/` (Deficiência Física, Cadeirante, Deficiência Visual, Baixa Visão, Surdez/Deficiência Auditiva, Libras, Deficiência Intelectual, TEA/Autismo, Altas Habilidades/Superdotação e Acessibilidade Geral), sempre com `alt` e legenda textual acessíveis em todos os módulos.

---

## 4. Suíte de Testes Automatizados do Frontend (Vitest — `29` Testes)

Os testes em `frontend/src/features/__tests__/` validam os contratos visuais, de acessibilidade e de integração com `tracesApi` em todas as entregas de CI:

| Arquivo de Teste | Escopo Validado |
| :--- | :--- |
| `shell_accessibility.test.tsx` | Único `<main>`, preservação do foco no mount, sino dinâmico de avisos, JWT em background, `AccessibilityModal`, URL hash routing (incluindo `STUDENT`) e `ConfirmDialog` |
| `parent_portal.test.tsx` | Fluxo da família: dependentes, boletim, notas somente leitura, frequência, leitura de avisos e isolamento do canal AEE |
| `teacher_portal.test.tsx` | Fluxo docente: turmas, lançamento de notas, grade horária/chamada real e canal AEE do professor regente |
| `secretaria_rh.test.tsx` | Fluxos de Secretaria (contatos obrigatórios, Contato de Emergência, laudos, enturmação) e RH (`25` cargos, terceirização, docente AEE/SRM) |
| `aee_pictograms.test.tsx` | Renderização dos `10` pictogramas oficiais PCD com texto alternativo e fluxos do módulo AEE |

---

## 5. Validação na Esteira de Integração Contínua (`frontend-ci`)

No GitHub Actions (`.github/workflows/ci.yml`) e no executor local (`scripts/ci_local.py`), o frontend passa por quatro verificações determinísticas em **Node.js `22.20.0`**:

1. `npm ci` — instalação determinística via `frontend/package-lock.json`.
2. `npm run typecheck` (`tsc --noEmit`) — verificação estática integral sem erros.
3. `npm run test` (`vitest run`) — `55/55` testes aprovados.
4. `npm run build` (`vite build`) — geração otimizada de `frontend/dist/` com lazy chunks e zero avisos bloqueantes.
