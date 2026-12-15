# Relatório Executivo — Sistema Web Funcional e API RESTful (PI4-EP2)

- **Projeto:** TrAcEs — Trilha de Acompanhamento Estudantil
- **Entregável:** Entregável Parcial 2 (EP2) — Sistema Full-Stack com API RESTful Completa, Módulos Institucionais e Inclusão
- **Disciplina:** Projeto Integrado IV `[ADS0039]` — Integração de Sistemas
- **Instituição:** Universidade Federal do Cariri (UFCA) — Centro de Educação a Distância (CEAD)
- **Curso:** Análise e Desenvolvimento de Sistemas (ADS)
- **Estudantes:** Antonio Alex Dayson Tomaz (`2023009790`) e Maria Alexsandra Tomaz (`2023018799`)
- **Data:** 14/12/2026
- **Status:** Sistema Full-Stack validado ao vivo no Chrome e no CI (`86` rotas REST · `7` perfis RBAC · `270` testes aprovados · `0` erros de console e `0` requisições recusadas na reauditoria final)

---

## 1. Síntese da Evolução do Sistema Funcional no EP2

No **EP2**, o **TrAcEs** evoluiu do MVP acadêmico inicial para um **sistema escolar e inclusivo completo**, sustentado por uma **API RESTful de `86` rotas (`150` operações)** em Python 3.12 com SQLite 3 (`41` tabelas em modo `WAL`) e uma interface **React 18 + TypeScript 5 + Vite 6** auditada segundo as **10 Heurísticas de Nielsen** e as diretrizes **WCAG 2.1 Nível AA**.

---

## 2. Capacidades Funcionais por Perfil de Acesso (RBAC)

| Perfil | Papel RBAC | Funcionalidades Validadas em Execução Real |
| :--- | :---: | :--- |
| **Família (Responsável)** | `PARENT` | Dashboard de dependentes com pictogramas PCD, Boletim dos 4 bimestres, Notas Detalhadas (100% somente leitura), Frequência com calendário tátil, Mural de Avisos com confirmação de leitura sincronizada e Canal AEE isolado por `student_id` (LGPD). |
| **Estudante** | `STUDENT` | Acesso dedicado ao próprio painel acadêmico (`#/estudante/dashboard`), consulta de boletim, notas, frequência, avisos e interações com a equipe AEE. |
| **Docente Regente** | `TEACHER` | Seleção de turma/disciplina, criação/edição de avaliações, lançamento de notas em lote, grade horária real e chamada diária persistida no SQLite, publicação/edição de avisos e Canal AEE do Regente (envio de materiais acessíveis, registro de práticas inclusivas e relatório final de estratégias). |
| **Secretaria Escolar** | `SECRETARY` | Cadastro e edição de dossiê completo de estudantes com matrícula vitalícia `ALU-AAAA-NNNNNN`, busca textual (inclusive por CPF formatado), contatos obrigatórios (`Telefone *` e `E-mail *`), **Contato de Emergência** (nome, telefone e parentesco), deficiências múltiplas, recursos de acessibilidade, upload/download/exclusão de laudos (`SHA-256`) e enturmação rápida. |
| **Recursos Humanos** | `HR` | Cadastro e gestão de docentes e demais servidores (`FUN-AAAA-NNNNNN`), `25` cargos, controle de vínculo/contrato/terceirização, disciplinas lecionadas, atuação em SRM/AEE, contatos obrigatórios e laudos. |
| **Equipe AEE** | `AEE` | Gestão de equipe e escalas, tipos de suporte, cadastro de estudantes no AEE via busca por nome/matrícula com sincronia bidirecional AEE ↔ Secretaria, agenda com reserva atômica (`409`), mensagens, materiais, sessões com filtros múltiplos, PEI e Relatório Anual exportáveis (`HTML`, `DOC`, `MD`). |
| **Desenvolvedor** | `DEV` | Painel de engenharia com Swagger UI integrado (`/docs`), Leitor de Documentação Markdown/Mermaid com todas as entregas (`pi2-ep2` a `pi4-ep2`), Integrantes e visão arquitetural. |

---

## 3. Destaques de Usabilidade, Acessibilidade e Confiabilidade

- **Pictogramas Oficiais PCD em Todos os Módulos:** `10` pictogramas oficiais otimizados (`128×128`, `78,5 KB`) em `frontend/src/assets/pictograms/pcd/`, sempre acompanhados de texto alternativo (`alt`) e legenda descritiva junto ao nome dos estudantes com deficiência.
- **Acessibilidade Prática (`WCAG 2.1 AA` / Contraste `AAA`):**
  - Barra e Central de Acessibilidade (`AccessibilityModal`) com Modo Alto Contraste (`>= 7:1`), ajuste de fonte (`80%`–`140%`), Skip Links e foco gerenciado sem roubo no carregamento inicial.
  - Substituição integral de diálogos nativos (`window.confirm`/`window.alert`) pelo componente acessível `ConfirmDialog` (`role="alertdialog"`, suporte a `Escape`).
  - Responsividade mobile validada em viewport `375px` sem overflow horizontal.
- **Performance e Estabilidade:** carregamento sob demanda (`React.lazy` + `Suspense`) nas telas administrativas e no leitor de documentação, reduzindo o chunk inicial para ~`374 kB`, com `0` erros de console e `0` falhas de rede na reauditoria final no Chrome (81 telas dos 7 perfis em 1366, 768 e 375 px).

---

## 4. Evidências de Qualidade e Testes Executados

| Camada de Validação | Ferramenta / Comando | Resultado Verificado |
| :--- | :--- | :--- |
| **Sintaxe Backend** | `python -m compileall -q backend/src backend/main.py` | `0` erros |
| **Testes Backend** | `pytest -v --junitxml=reports/pytest-results.xml` | **`215` testes aprovados** (`33` arquivos, `100%`) |
| **Tipagem Frontend** | `npm run typecheck` (`tsc --noEmit`) | `0` erros |
| **Testes Frontend** | `npm run test` (`vitest run`) | **`55` testes aprovados** (`10` suítes, `100%`) |
| **Build de Produção** | `npm run build` (`vite build`) | Aprovado com code-splitting ativo |
| **Evidências Visuais** | Navegação real no Chrome (`docs/pi4-ep2/evidencias/`) | **`85` capturas PNG** (`01-` a `35-` do registro do EP2, incluindo `07b-`, com código-fonte e terminal do CI; na reauditoria final, `14` do roteiro na Swagger UI, `8` telas, `8` da documentação na Swagger UI, `6` de código-fonte e o terminal do CI; na publicação, `4` do GitHub: commits, Actions e README; e `8` recortes da Swagger UI usados no relatório final) |

---

## 5. Conclusão

O sistema **TrAcEs** no **PI4-EP2** demonstra maturidade full-stack completa: a API RESTful atende integralmente os contratos OpenAPI 3.0.3 com persistência durável e segurança JWT/RBAC, enquanto o frontend SPA oferece uma experiência profissional, acessível e responsiva em todos os `7` perfis de uso.
