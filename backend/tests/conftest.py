"""
Configuração compartilhada dos testes do backend.

Modo de autenticação (reauditoria UX/QA — Etapa 2 / decisão D2):
- A API usa ``TRACES_AUTH_MODE=enforced`` por padrão (token obrigatório).
- As suítes funcionais legadas verificam regras de negócio chamando a API sem token; elas rodam
  no modo ``demo``, definido aqui de forma explícita.
- Testes de autorização usam o marcador ``@pytest.mark.auth_enforced`` e rodam no modo padrão
  ``enforced``, como a aplicação em uso real.
"""

import pytest


@pytest.fixture(autouse=True)
def _modo_de_autenticacao(request, monkeypatch):
    if request.node.get_closest_marker("auth_enforced"):
        monkeypatch.setenv("TRACES_AUTH_MODE", "enforced")
    else:
        monkeypatch.setenv("TRACES_AUTH_MODE", "demo")
