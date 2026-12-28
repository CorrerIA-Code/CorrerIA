# Acessibilidade

O CorrerIA é feito para a família toda usar: com o dedo, com o mouse ou só com o teclado, no celular, no computador e na TV. Esta página diz o que
funciona, o que ainda não foi conferido e como avisar quando algo atrapalha.

## O que os módulos fazem

- **Só com o teclado.** O Tab, as setas, o Enter e o Esc andam pelas telas, pelas janelas e pelas listas, e o contorno mostra onde você está. Os atalhos
  estão no manual, em **Teclas, toques e janelas**.
- **Contraste.** A letra comum tem pelo menos 4,5 de contraste com o fundo, e a grande, 3, no tema claro e no escuro.
- **Botões fáceis de tocar.** No celular, os botões têm pelo menos 40 px, fora poucas exceções, como as barras de um gráfico.
- **Nomes para o leitor de tela.** Os botões e os campos têm nome, e as chaves e os cartões dizem se estão ligados ou abertos.
- **Menos movimento.** Com a opção de reduzir movimento do aparelho ligada, as animações param ou diminuem.
- **O teclado do celular não abre sozinho**, para não cobrir a tela.
- **Falar em vez de escrever**: o **Falar** e a **Conversa** fazem por voz ou por texto o que a tela faz. Precisam da IA ligada.

Os testes de cada módulo medem o contraste, o tamanho dos botões e o texto cortado nas telas, em 320, 390 e 1280 px de largura, nos dois temas. Uma tela que
piora não é publicada.

## Onde funciona

No Chrome, no Edge e no aplicativo do Android, com e sem o Home Assistant. Os testes automáticos rodam no Chromium, a base dos três.

## O que ainda falta

Não foi conferido:

- O uso do começo ao fim com um leitor de tela (TalkBack, NVDA, VoiceOver).
- O Firefox e o Safari.
- Os gráficos por leitor de tela.
- O aplicativo do relógio.

Já se sabe que não atende:

- A alça de arrastar e a lixeira de uma linha não entram na volta do Tab.
- Os relatórios em PDF não têm as marcas de acessibilidade do formato.

Não há uma certificação de acessibilidade.

## Achou uma barreira?

Abra um [problema](https://github.com/CorrerIA-Code/CorrerIA/issues/new?template=bug_report.yml) e conte a tela, o que você tentou fazer e o que usa: o
aparelho, o navegador, o leitor de tela ou outro recurso. Não ponha nome, valor nem endereço: a página é pública.
