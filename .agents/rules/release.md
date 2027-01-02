---
paths:
  - "apps/*/config.yaml"
  - "apps/*/CHANGELOG.md"
  - "apps/*/DOCS.md"
  - "apps/*/README.md"
  - ".github/workflows/**"
---

# Fechar uma versão (o resumo)

O passo a passo: a skill `release`. Os testes: a skill `testing`.

1. `git pull --rebase` antes do commit (outras sessões publicam; a versão pode colidir).
2. `python3 tools/build.py`, os testes do que mudou, `python3 tools/check.py` e o `/code-review`. Mudança grande: a
   **Conferência final** inteira, com o resultado de cada uma no texto do commit (a skill `release`).
3. Versão só no `config.yaml` (no GerencIA, `tools/bump_version.py`): correção = patch, novidade = minor.
4. `CHANGELOG.md`: a seção nova no topo, do ponto de vista de quem usa (leia só o topo). `DOCS.md` se muda o
   comportamento, com e sem o Home Assistant.
5. O motivo, com as suas palavras e os nomes das funções, vai no texto do commit. O repositório é público: nenhuma conversa, nome ou dado de verdade entra em arquivo nem em commit.
6. Regra nova: só do app, em `apps/<app>/docs/rules/`; para todos, na skill do assunto.
7. `python3 tools/publish.py`, em segundo plano: manda para o `release`, espera e confere. O `main` anda sozinho quando a imagem está guardada.
