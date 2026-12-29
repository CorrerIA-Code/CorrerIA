---
name: compare-screens
description: Use quando uma mudança não devia aparecer na tela - trocar nomes de classes ou de arquivos, limpar o CSS, juntar código repetido, subir a versão do Lit ou de uma ferramenta - e quando perguntarem se alguma tela mudou sem querer. Abre as telas dos oito módulos antes e depois e diz quais saíram diferentes.
---

# Comparar as telas antes e depois

Um teste diz se a tela funciona. Se ela **ficou igual**, só olhando, e ninguém olha duzentas telas. A ferramenta olha.

```
git worktree add <pasta> <commit de antes>            # ou uma cópia que já exista
python3 tools/build.py && python3 site/demo/build.py <antes>     # nela
python3 tools/build.py && python3 site/demo/build.py <depois>    # na sua, com a mudança
python3 tools/compare_screens.py <antes> <depois> --out <imagens>     # uns 5 minutos, em segundo plano; com o nome de um módulo, 1
```

Ela abre cada tela do menu e cada aba das Configurações, no celular e no computador, no claro e no escuro, com a hora parada, e conta os pontos diferentes.

- **Zero diferentes** é o certo quando a mudança não devia aparecer. O número da versão, no **Mais**, conta como diferença: deixe a versão para depois da comparação.
- **Uma diferente**: abra as três imagens dela na pasta (`1-antes`, `2-depois`, `3-onde`, com o que mudou em rosa). Uma classe que perdeu o nome no CSS ou no JavaScript costuma aparecer em muitas telas de uma vez: comece pela
  que se repete.
- **«não abriu mais»** é o pior caso: o botão do caminho sumiu ou a tela quebrou.

O que ela não abre: as janelas de criar e editar, o relatório e a Tela cheia. Para essas, os testes de tela (a skill `testing`). Se a mudança **devia** aparecer, a ferramenta é a régua, `tools/measures.py` (a skill `ui-standards`).
