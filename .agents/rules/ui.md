---
paths:
  - "apps/*/frontend/src/**"
  - "apps/*/web/**"
  - "apps/*/frontend/*.html"
  - "shared/web/**"
  - "shared/lit/**"
  - "shared/opening/**"
  - "site/app/www/**"
---

# Regras de tela (as que mais escapam)

O detalhe de cada uma: a skill `ui-standards`. O texto: a skill `ui-writing`.

1. Tudo em português do Brasil. Textos curtos, cada coisa dita uma vez, sem explicar o óbvio. **Apagar**, nunca Excluir.
2. Celular primeiro: 390 px, e nada passa da largura em 320 px. Com 1000 px ou mais, a barra lateral, as janelas no
   meio e os cartões que se repetem em duas colunas, em mosaico.
3. O Voltar do celular fecha o que abriu por último (a janela, a Conversa, a seleção, a confirmação) antes de mudar de tela.
4. Todo botão com texto tem o ícone. O texto nunca é cortado: primeiro quebra entre as palavras, depois a letra diminui
   até 80% ou 12 px, só então a fileira perde os ícones. Nunca «…». O nome de cada linha de uma lista também sai inteiro.
5. Um botão cheio por cartão ou janela, o da ação principal: verde `#1a7f37`. Nova e Adicionar das telas: laranja
   `#c83c0a`. Apagar: contorno e texto vermelhos, com a lixeira. Os outros, com contorno.
6. Botões lado a lado com o mesmo tamanho e alinhados. Escolhas em botões com a borda, a marcada cheia na cor do app;
   a barra cinza é só das **Abas**.
7. Janela que cria: **Adicionar e abrir outro** (contorno) à esquerda do **Adicionar** verde, do mesmo tamanho.
8. Janela com **Salvar**, mudou algo e fechou (X, fora ou Voltar): «Salvar as mudanças?», com **Descartar** (vermelho) e **Salvar**.
9. Caixas de seleção pelo `select-sheet.js`; nunca `type="date"`, `type="time"` nem `list=`.
10. Campo fechado mostra o escolhido ao lado do título («Prazo · Sem prazo»); sem nada, «Nenhum».
11. No celular, nada abre o teclado sozinho. No computador, a tela e a janela já abrem com o cursor no campo. Com uma janela aberta, o Tab fica
    nela. O contorno do foco só aparece com o teclado.
12. Tela ou janela com cartões ou grupos que abrem: **Abrir tudo** e **Fechar tudo** na cor do app (o `fold-all.js`).
13. Toda busca tem o X no fim assim que há algo escrito, e todas as buscas são iguais.
14. **Agrupar por** fora dos Filtros. Inativos no fim, recolhidos. Mudar a ordem é arrastar e soltar.
15. Espaçamentos fixos: 18 px entre dois blocos; a linha sem cartão tem 40 px.
16. Passar o mouse não pinta nada. Rolagem fina no computador.
17. Opção desligada some de tudo (filtros, Agrupar por, campos, relatórios); de início, só o básico ligado.
18. O relatório é uma tela do app, igual em todos; o Voltar volta para a tela de onde saiu.
19. O que só existe com o Home Assistant pergunta ao `appsDoSite.casa()` e some sem ele.
20. Exemplos, testes e capturas com a casa inventada. Uma captura de tela de verdade nunca vai para lugar nenhum.
21. Cada papel tem uma medida só: a tabela está na skill. Nunca maiúsculas espaçadas num título, `type="number"`, a caixinha
    do navegador nem `style="…px"`: o `tools/check.py` confere, e o GitHub reprova o caso novo.
