---
version: alpha
name: CorrerIA
description: Oito módulos para cuidar da casa, com a mesma cara. Letra condensada nos títulos, cartões que fecham, botões grandes e uma cor por módulo.
colors:
  primary: "#1a7f37"
  on-primary: "#ffffff"
  new: "#c83c0a"
  on-new: "#ffffff"
  light:
    background: "#fafafa"
    surface: "#ffffff"
    text: "#121820"
    text-secondary: "#3d4754"
    muted: "#5f6977"
    danger: "#c63d2f"
    good: "#0a6a48"
  dark:
    background: "#111111"
    surface: "#1c1c1c"
    text: "#eef2f6"
    text-secondary: "#b6bfcb"
    muted: "#8a94a2"
    danger: "#FF7A6B"
    good: "#4CD3A5"
  accent:
    vermelho: "#FF5A4F"
    coral: "#FF8A65"
    laranja: "#FFA23E"
    ouro: "#F2C14E"
    verde: "#8BD45F"
    menta: "#4ED3A6"
    turquesa: "#3CCBDA"
    azul: "#62B5FF"
    indigo: "#8F9BFF"
    lilas: "#B99BFF"
    rosa: "#FF77A9"
    grafite: "#B5B9C2"
typography:
  screen-title: { fontFamily: Barlow Condensed, fontSize: 34px, fontWeight: 700, lineHeight: 1.02 }
  card-title: { fontFamily: Barlow Condensed, fontSize: 23px, fontWeight: 700, lineHeight: 1.1 }
  window-title: { fontFamily: Barlow Condensed, fontSize: 22px, fontWeight: 600, lineHeight: 1.2 }
  group-title: { fontFamily: Barlow Condensed, fontSize: 20px, fontWeight: 600, lineHeight: 1.2 }
  menu-row: { fontFamily: Barlow, fontSize: 17px, fontWeight: 600 }
  body: { fontFamily: Barlow, fontSize: 16px, fontWeight: 400, lineHeight: 1.4 }
  action: { fontFamily: Barlow, fontSize: 15px, fontWeight: 500, lineHeight: 1.2 }
  label: { fontFamily: Barlow, fontSize: 14px, fontWeight: 500, lineHeight: 1.3 }
  hint: { fontFamily: Barlow, fontSize: 13px, fontWeight: 400, lineHeight: 1.45 }
rounded:
  control: 12px
  card: 20px
spacing:
  label-to-control: 8px
  between-options: 8px
  between-fields: 18px
  between-cards: 18px
  card-side: 18px
  control-height: 50px
motion:
  tab-enter: { duration: 280ms, timingFunction: "cubic-bezier(0.2, 0.8, 0.2, 1)" }
components:
  button-primary: { backgroundColor: "{colors.primary}", textColor: "{colors.on-primary}", typography: "{typography.action}", rounded: "{rounded.control}", height: 50px }
  button-new: { backgroundColor: "{colors.new}", textColor: "{colors.on-new}", typography: "{typography.action}", rounded: "{rounded.control}", height: 50px }
  input: { typography: "{typography.body}", rounded: "{rounded.control}", height: 50px, padding: 12px 14px }
  card: { rounded: "{rounded.card}", padding: 20px 18px }
---

# O jeito das telas do CorrerIA

Para uma IA ou uma ferramenta de desenho fazer uma tela com a nossa cara. No código, quem manda é a skill `ui-standards`
(`@.claude/skills/ui-standards/SKILL.md`): lá estão cada medida, as classes e o que é proibido.

## Overview

Uma ferramenta de casa, usada no celular com uma mão e no computador da sala. Direta e calma: nada pisca, nada se mexe sem motivo, e cada coisa fica sempre no
mesmo lugar nos oito módulos. Muita informação, em cartões que a pessoa fecha. Tudo se toca com o polegar.

O alto do Agora de cada módulo tem uma figura só dele, na cor do módulo: o placar que vira no GerencIA, a folha de caderno no ResolvIA. É a marca de cada um, e fica. As
listas moram em cartões com borda fina, e o que se sabe de cada linha, em etiquetas com ícone.

## Colors

- **A cor do módulo** (`accent`) vai no ícone, no escolhido e no destaque, nunca no fundo da tela. A pessoa escolhe uma das doze, ou a **Cor do dia**.
- **Verde** (`primary`) só no botão que salva ou adiciona, um por cartão ou janela. **Laranja** (`new`) só no Adicionar da tela.
- **Vermelho** (`danger`) só para apagar e para o que venceu, sempre com o texto ou o ícone junto: a cor nunca diz nada sozinha.
- A cor de uma lista, categoria ou cômodo fica no pontinho e na etiqueta dela.
- Os valores moram em `@shared/web/parts/common.css` e, nas telas em Lit, em `@shared/lit/styles/tones.js`; os oito módulos leem de lá.
- Claro e escuro têm o mesmo desenho. A linha fina e a borda forte são a mistura do cartão com o texto (9% e 19%), sem número próprio.

## Typography

**Barlow Condensed** nos títulos e nos números grandes, **Barlow** no resto; o EconomIA usa **Archivo** e **Atkinson Hyperlegible**. Os tamanhos são só os desta escala. Frase
normal, sem maiúsculas espaçadas. Número em coluna com algarismos da mesma largura. Nada menor que 12 px, e o campo nunca menor que 16 px, para o iPhone não dar
zoom.

## Layout

Uma coluna no celular, a partir de 320 px; no computador, barra lateral e cartões em grade a partir de 1000 px. O respiro de cima do cartão é igual ao de baixo.
Botões lado a lado têm o mesmo tamanho e vão até a borda do campo. Nenhum texto de botão corta: ele quebra entre as palavras.

| Largura | O que muda |
|---|---|
| 320 a 999 px | uma coluna, a barra de abas embaixo, a janela sobe do fim da tela |
| 1000 px ou mais | a barra lateral no lugar das abas, cartões em grade, a janela no meio, os botões do cartão com 280 px, à direita |

O que se toca tem 50 px de altura; o que é menor no desenho, como a lixeira de uma linha, tem a área de toque maior que ele.

## Elevation & Depth

O cartão não tem sombra: a borda de 1 px o separa do fundo. Só a janela, por cima da tela, tem sombra e o fundo escurecido.

## Shapes

Cartão com cantos de 20 px, controle com 12 px. O ícone do título vai num quadrado de 38 px, com o fundo da cor do módulo clarinha. Pílula, não.

## Motion & Micro-interaction

Curto e só para mostrar de onde a coisa veio: a janela sobe, a aba entra pelo lado. Com o **Reduzir movimento** do aparelho, nada se move.

## Voice & Content Strategy

Português simples, frases curtas, como se fala em casa. O botão começa com o verbo: **Salvar e testar**. O erro diz o que houve e o próximo passo. As regras: a
skill `ui-writing` (`@.claude/skills/ui-writing/SKILL.md`).

## Components

- **Botão de escolha**: 50 px, borda de 1,5 px, o ícone ao lado do texto; o escolhido fica cheio com a cor do módulo.
- **Campo**: o nome em cima, com o ícone, 8 px até a caixa. A borda dele é mais forte que a dos botões: 3 de contraste com o que está em volta.
- **Sim ou não**: a chave de 50×30 px no fim da linha, com a frase do que ela faz embaixo do nome.
- **Marcar itens de uma lista**: o círculo de 26 px à esquerda.
- **Janela**: o título com o ícone, o X à direita e o Salvar sempre à vista no fim.

Os estados, iguais em todos:

- **Com o foco**: contorno de 2 px na cor do módulo, só quando a pessoa anda pelo teclado. O campo em que se escreve fica com a borda na cor do módulo.
- **Desligado**: apagado, sem clique, e o motivo escrito embaixo.
- **Esperando**: o botão trava e diz o que faz («Criando…»); quando acaba, volta.
- **Recusado**: borda vermelha no campo, o aviso do que falta e, no computador, o cursor nele.
- **Com o mouse em cima**: nada muda de cor. A dica mostra a tecla do botão.

## Do's and Don'ts

- **Sim**: usar a parte pronta de `shared/web` ou `shared/lit`; o mesmo ícone para a mesma coisa nos oito módulos; testar em 320, 390 e 1280 px, no claro e no escuro.
- **Não**: ícone em cima do texto do botão; caixinha quadrada de marcar; setas no campo de número; escolher entre poucas opções numa lista; dois tamanhos para o mesmo papel; copiar
  a cara de outra marca.
