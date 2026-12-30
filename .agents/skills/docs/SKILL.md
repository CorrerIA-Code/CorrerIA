---
name: docs
description: Use sempre que uma mudança aparece para quem usa (tela, janela, botão, opção, texto, caminho, integração, regra) e quando pedirem para revisar o manual, o README, uma imagem ou uma captura. Diz onde se escreve o manual, como refazer a imagem da tela, o que o GitHub confere e como dizer que não era o caso.
---

# A documentação anda junto com a tela

O manual é a página Documentação do app e a fonte do «Como faço para…?» da IA: um caminho antigo faz a IA mandar a pessoa para o lugar errado. Por isso
ele muda no mesmo commit da tela, nunca «depois».

## O que o GitHub recusa

O `tools/together.py` (dentro do `tools/check.py`) compara o ramo com o que está publicado:

| Mudou | Tem que mudar junto |
|---|---|
| código de um app, ou de `shared/` que ele usa | a versão do `config.yaml` (e o topo do `CHANGELOG.md`) |
| código de um app ou de `shared/` | um teste dele; a cobertura mínima é conferida à parte e não desce |
| tela (`screens/` ou `components/`) | o assunto em `docs/topics/` e a imagem em `apps/<app>/docs/` |

Não era o caso? Diga por quê no texto do commit, uma linha por item, com o motivo de verdade: `Sem manual: só o nome de uma função mudou`,
`Sem imagem: …`, `Sem teste: …`, `Sem versão: …`. Nunca escreva um motivo para passar: se a pessoa vê diferença, o manual muda.

## O ícone de cada título

Todo título (`#` e `##`) de um documento que uma pessoa lê tem ícone: o README, os guias, os assuntos e as páginas do repositório das tabelas. Escreva só o título e rode
`python3 tools/build_docs.py`, que põe o ícone. Um título novo entra em `documents`, no `docs/icons.json`; sem isso, a conferência recusa. O que só a IA lê fica sem.

## O manual

1. A fonte é `docs/topics/<app>/<assunto>.md`; o que vale para mais de um app, `docs/topics/common/`. O `apps/<app>/DOCS.md` é montado: nunca mexa nele.
2. Ache onde a tela está explicada: `grep -rn "nome da tela ou do botão" docs/topics`. Um assunto novo entra no `docs/topics/index.json`.
3. Um caminho se escreve inteiro e em negrito, com os nomes que a tela mostra: **Mais › Configurações › Opções › Nova folha › Receita da internet**. A IA abre a
   tela por ele: não separe o último nome do resto.
4. Diga o que a pessoa faz e o que acontece, do jeito da skill `ui-writing`. O que só existe com o Home Assistant, ou só sem ele, começa dizendo isso.
5. Tirou uma opção? Tire do manual. Mudou um nome? Troque em todos os assuntos.
6. `python3 tools/build_docs.py`.

## As imagens

Toda tela explicada tem a imagem dela, logo depois do título, numa linha que começa com `<p `.

1. `python3 tools/build.py && python3 site/demo/build.py <pasta>` monta a demonstração, com as pessoas inventadas.
2. `python3 tools/manual_shots.py <pasta> <app>/<nome>` refaz uma imagem; sem o nome, todas as do app. Tela nova: os passos entram na tabela do programa.
   A tela só aparece depois de uma resposta da IA, de uma chave ou de outro módulo? Arme a cena no `tools/manual_shots_stages.js`. As do site (`correria/site-…`)
   são do `tools/manual_shots_site.py`.
3. Abra a imagem e olhe: a tela certa, inteira, sem erro nem espera, e só com dados inventados.
4. `python3 tools/manual_shots.py --check`: toda imagem citada existe, e nenhuma sobra.

## O README e o que é técnico

- `apps/<app>/README.md`: a lista do que o módulo faz e as capturas; muda quando a lista muda.
- `docs/technical/` e `apps/<app>/docs/`: como o código é feito. Mudou a organização, um arquivo guardado ou o que um app manda para o outro? Muda ali.
- `CHANGELOG.md`: a skill `release`.

## Revisar tudo

Um app por vez: abra a tela ao lado do assunto e confira cada caminho, cada nome e cada imagem. O teste do «como usar» de cada app acusa o caminho que
o manual não tem mais.
