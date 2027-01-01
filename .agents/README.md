# As instruções para as IAs

Tudo o que uma IA precisa saber para mexer aqui mora nesta pasta e no `AGENTS.md`, uma vez só, para qualquer ferramenta.

| Pasta | O que é | Quem abre sozinho |
|---|---|---|
| `skills/` | o passo a passo de cada assunto | as que leem `.agents/skills`, como o Codex, o Gemini CLI, o Cursor e o Copilot; o Claude Code, pelo atalho |
| `rules/` | as regras curtas, por parte do código | o Claude Code, pelo atalho; nas outras, leia a da parte em que vai mexer |
| `agents/` | o ajudante que só lê: procura, varre e resume, à parte, para a conversa não carregar tudo | o Claude Code, que o recebe montado |
| `models.json` | o modelo de IA de cada ajudante | o `tools/link_agents.py`, na hora de montar |
| `hooks/` | o que roda antes de uma leitura grande e depois de cada edição | o Claude Code, pelo `.claude/settings.json`; o Antigravity, só o da leitura, pelo `hooks.json` daqui |

O Claude Code só procura na `.claude/`. O `python3 tools/build.py` cria ali os atalhos para cá. Na `.claude/` só fica o `settings.json`, que é dele: nada se escreve nela.

## O modelo do ajudante

Quem só lê não precisa do modelo mais caro. O de todos está no `models.json`; para trocar só no seu computador:

```
python3 tools/link_agents.py --model investigator haiku
```

Vale `haiku`, `sonnet`, `opus`, o nome inteiro de um modelo ou `inherit`, que é o da conversa. Sem o modelo no fim, volta ao de todos. As skills `fixed-values`, `ci-failures` e `text-review` rodam nele.

Uma ferramenta nova que procura noutro lugar ganha um atalho no `tools/link_agents.py`, nunca uma cópia.
