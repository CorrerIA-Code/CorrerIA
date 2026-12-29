# As instruções para as IAs

Tudo o que uma IA precisa saber para mexer aqui mora nesta pasta e no `AGENTS.md`, uma vez só, para qualquer ferramenta.

| Pasta | O que é | Quem abre sozinho |
|---|---|---|
| `skills/` | o passo a passo de cada assunto | as que leem `.agents/skills`, como o Codex, o Gemini CLI, o Cursor e o Copilot; o Claude Code, pelo atalho |
| `rules/` | as regras curtas, por parte do código | o Claude Code, pelo atalho; nas outras, leia a da parte em que vai mexer |
| `agents/` | o ajudante que só procura | o Claude Code, pelo atalho |
| `hooks/` | o que roda antes de uma leitura grande | o Claude Code, pelo `.claude/settings.json` |

O Claude Code só procura na `.claude/`. O `python3 tools/build.py` cria ali os atalhos para cá. Na `.claude/` só fica o `settings.json`, que é dele: nada se escreve nela.

Uma ferramenta nova que procura noutro lugar ganha um atalho no `tools/link_agents.py`, nunca uma cópia.
