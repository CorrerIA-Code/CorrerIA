---
paths:
  - "apps/**/*.py"
  - "apps/**/*.js"
  - "apps/**/*.mjs"
  - "shared/**/*.py"
  - "shared/**/*.js"
  - "site/**/*.js"
  - "tools/**/*.py"
---

# Regras do código

1. **Procure antes de escrever**: `python3 tools/code_map.py <app> [palavra]` diz o que há em cada arquivo; `shared/`, o que já serve para todos.
2. **Serve para mais de um app? Vai para `shared/`** e para o `shared/manifest.json`. Nunca copie de um app para o outro.
3. **A cópia de `shared/` dentro de um app não se edita**: mude em `shared/` e rode `python3 tools/build.py`. O que é gerado, também não.
4. Só o que já vem com o Python ou o Node, sem instalar pacote. A tela em Lit usa o de `shared/vendor`.
5. **Código novo em arquivo próprio, na pasta do assunto**, nunca no fim de um arquivo gigante:

   | No servidor | O que mora ali |
   |---|---|
   | `routes` | recebe o pedido, confere quem pode e chama a regra; nenhuma conta |
   | `services` | as regras do negócio, sem rede e sem tela |
   | `data` | ler, gravar e converter o que se guarda |
   | `integrations` | Home Assistant, os outros apps, sites e serviços de fora |
   | `ai` | a guarda, os pedidos à IA e as ferramentas |
   | `assistant` | as ferramentas do CorrerIA por assunto (nos apps em Python) |
   | `reports` | o Relatório, os gráficos dele e o PDF |
   | `helpers` | contas de texto, data e número, sem saber do app |

   | Na tela | O que mora ali |
   |---|---|
   | `screens` | uma tela por arquivo |
   | `components` | o que se repete em mais de uma tela |
   | `helpers` | formatar, somar, comparar |
   | `api` | os pedidos ao servidor |
   | `core` | o estado, o desenhar, os cliques, o Voltar e o que grava |

   As outras pastas: `docs/technical/structure.md`.

6. Função até 60 linhas, arquivo até 900. Um arquivo que já passou disso não cresce: tire um pedaço quando mexer nele.
7. **Erro nunca é engolido calado**: trate, avise ou escreva numa linha por que pode ser ignorado.
8. **Todo nome de código em inglês**, na convenção da linguagem; comentário só quando diz um porquê que o código não mostra: a skill `code-standards`.
   O arquivo começa com uma linha do que ele faz: o mapa é feito dela.
9. No fim, `python3 tools/check.py`.
