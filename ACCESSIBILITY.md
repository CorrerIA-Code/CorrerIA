# <img src="apps/correria/docs/icons/users.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;Acessibilidade

O CorrerIA é feito para a família toda usar: com o dedo, com o mouse ou só com o teclado, no celular, no computador e na TV. Esta página diz o que
funciona e como avisar quando algo atrapalha.

Quem confere são os testes automáticos. Falta uma pessoa usar os módulos do começo ao fim com um leitor de tela (TalkBack, NVDA ou VoiceOver) e no Safari de
um iPhone ou de um Mac. Não há uma certificação de acessibilidade.

## <img src="apps/correria/docs/icons/circle-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O que os módulos fazem

- **Só com o teclado.** O Tab, as setas, o Enter e o Esc andam pelas telas, pelas janelas e pelas listas, e o contorno mostra onde você está. **Alt** com as
  setas muda uma linha de lugar, e **Alt+Delete** toca na lixeira dela. Os atalhos estão no manual, em **Teclas, toques e janelas**.
- **Contraste.** A letra comum tem pelo menos 4,5 de contraste com o fundo, e a grande, 3, no tema claro e no escuro.
- **Botões fáceis de tocar.** No celular, os botões têm pelo menos 40 px, fora poucas exceções, como as barras de um gráfico.
- **Nomes para o leitor de tela.** Os botões, os campos e as janelas têm nome. As chaves e as escolhas dizem se estão ligadas; os cartões, se estão abertos.
- **O foco no lugar certo.** A janela que abre recebe o foco e, ao fechar, ele volta para quem a abriu.
- **Os gráficos em números.** O leitor de tela lê cada mês ou cada item com o número dele.
- **Relatórios em PDF marcados.** Eles dizem a língua, os títulos, as listas, as tabelas e o que cada figura mostra. As letras são as do próprio leitor de
  PDF, e por isso não seguem o padrão PDF/UA inteiro.
- **Menos movimento.** Com a opção de reduzir movimento do aparelho ligada, as animações param ou diminuem.
- **O teclado do celular não abre sozinho**, para não cobrir a tela.
- **Falar em vez de escrever**: o **Falar** e a **Conversa** fazem por voz ou por texto o que a tela faz. Precisam da IA ligada.

Os testes de cada módulo medem o contraste, o tamanho dos botões e o texto cortado nas telas, em 320, 390 e 1280 px de largura, nos dois temas. Em cada tela
e em cada janela, conferem também o que o leitor de tela encontra (com o axe-core) e a volta do Tab. Uma tela que piora não é publicada. O aplicativo do
Android e o do relógio passam pela conferência de acessibilidade do Google.

## <img src="apps/correria/docs/icons/monitor.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Onde funciona

No Chrome, no Edge e no aplicativo do Android, com e sem o Home Assistant. Os testes automáticos rodam no Chromium, a base dos três. As telas de cada módulo
são conferidas também no Firefox e no WebKit, o motor do Safari.

## <img src="apps/correria/docs/icons/hand.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Achou uma barreira?

Abra um [problema](https://github.com/CorrerIA-Code/CorrerIA/issues/new?template=bug_report.yml) e conte a tela, o que você tentou fazer e o que usa: o
aparelho, o navegador, o leitor de tela ou outro recurso. Não ponha nome, valor nem endereço: a página é pública.
