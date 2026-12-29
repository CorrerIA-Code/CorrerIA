# Relatórios e gráficos

A página, o PDF e os gráficos.

## Relatórios

**Relatórios** (a página e o PDF, iguais em todos): o cabeçalho dos apps (o cartão com a faixa na cor do app, o ícone, o
nome com o IA na cor · o que é o app, o título, a contagem e quando; sem o nome da casa), os números, os gráficos e, no
fim, a marca CorrerIA Code como no Sobre (no PDF, no pé de cada página, com o número). O título é só **Relatório**,
como no Mais e na barra lateral, nunca «Relatório do inventário» ou «da agenda»; o nome do app já está em cima. O app do Home Assistant no
Android não imprime: o PDF é feito pelo servidor e baixado (**Baixar PDF**). No PDF, o emoji de um nome sai (a letra dele
não tem o desenho) e o resto continua: a seta, o ≥, o acento; nunca um «?» no lugar.

- **O relatório é uma tela do app** (o modelo é o `#/relatorio` do InventarIA): a rota dele, com a barra lateral do computador e o alto de toda tela (o ‹ Mais), o
  **Baixar PDF** em cima e o relatório embaixo, sem sair do app nem recarregar a página; o Voltar volta para a tela de
  onde saiu, como em qualquer tela.
- **O relatório não fecha**: os cartões do relatório ficam sempre abertos, sem a seta e sem o **Abrir tudo**; o toque no
  título não fecha. Vale contra o **Toda seção fecha e abre** das outras telas.
- **Só os filtros do relatório fecham**: tudo o que se escolhe (o período, o tipo, a lista, o **Mostrar
  itens**) fica num cartão com a linha **Filtros**, a do alto das listas: fecha pelo título, com o escolhido ao lado, e o
  aparelho lembra. O **Baixar PDF** fica fora, embaixo do cartão: 280 px à direita no computador, a largura toda no celular.
- **Mostrar itens** (o modelo é o do InventarIA): onde o relatório lista cada item, a chave **Mostrar itens** fica no
  **Filtros**, num botão com contorno (o nome à esquerda, a chave à direita). O
  aparelho guarda a escolha, e o PDF sai igual à tela; desligado, ficam o cabeçalho, os números e os gráficos. Onde começa
  desligado, o `AGENTS.md` do app diz.
- **O mesmo Período nos Gráficos e no Relatório**: as
  mesmas opções nas duas telas, por extenso, na mesma ordem e no mesmo desenho, os botões com o calendário: Esta semana,
  Últimos 7 dias, Este mês, Mês passado, Últimos 30 dias, Últimos 3 meses, Este ano, Último ano, Tudo e, no fim, **Outro**. Cada
  app usa as que servem para ele, com estes nomes, também no PDF.
- **O Relatório não filtra por pessoa**: ele é da casa toda, na tela e
  no PDF. O **De quem é** fica nos Gráficos e nas listas.
- **Gráfico só mostra**: dentro de um cartão dos Gráficos não há botão, link nem linha que abre outra tela; o
  que não cabe na lista fica só escrito («e mais 4», «+3 listas»). Clicam o título (fecha o cartão), o **Filtros**, o
  **Fechar tudo** e a **Ordem dos cartões**. Num gráfico de linha, o toque pode mostrar o valor do ponto.
- **Os números para o leitor de tela**: o gráfico desenhado diz cada mês com o número dele no `aria-label` («nov, R$ 1.200; dez, R$ 900»), até 24; o de
  linhas com o nome e o número ao lado já se lê. No PDF, o título da página é `H1`, o de cada cartão, `H2`; a lista é `L`, a tabela tem `TH` e o
  desenho é `Figure` com o `alt` (o `pdf_tags.py` e o `pdf-tags.js`). O teste chama o `problems` do `pdf_reader.py` ou do `_pdf.mjs`.
- **Trocar o filtro não pisca**: nos Gráficos e no Relatório, ao trocar o período, o calendário ou outro
  filtro, o que está na tela fica à vista até os números novos chegarem, um pouco apagado se a espera passa de 150 ms
  (`aria-busy` enquanto isso). O esqueleto de carregando aparece só na primeira vez, sem nada para mostrar.
