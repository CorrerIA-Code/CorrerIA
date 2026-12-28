# Os aplicativos e a demonstração

O do celular (`android/phone`), o do relógio (`android/watch`) e a página de demonstração (`site/demo/`). Os nomes `lib/…` são de `site/app/lib/`; os `.py`, de `apps/correria/app/`. Entre parênteses, a versão do CorrerIA em que a regra nasceu.

- **O aplicativo do Android**: o site num WebView, e o que o celular conta (`site/app/lib/aparelho.js`) chega aos apps como os sensores do
  aplicativo do Home Assistant: nenhum app sabe a diferença. Tudo nasce desligado, e o endereço do site, a sessão, a posição e o texto de um aviso nunca vão para o registro. Com a base no Home
  Assistant, a localização é a do aplicativo dele (`baseHA`). Um texto que manda ligar algo no aplicativo do Home Assistant tem o par sem ele (`noCel`, no app.js). Quem monta, assina e prova é a
  ação **Aplicativo do Android**: a chave só existe nos segredos do repositório.
- **A demonstração**: `montar.py` junta os 8 apps em páginas prontas com a casa inventada: a página do GitHub, o demo e 1234 do site e o modo de
  demonstração do Android usam a mesma pasta, que a ação **Demonstração** refaz e guarda na release `demonstracao`. A casca é a do site, com o endereço depois do # (`D.solta`).
  Rota nova que a tela do CorrerIA ou do OdisseIA lê ao abrir entra no `gravar.py`, e o que ela grava, no `correria.js` ou no `odisseia.js`. Nada montado entra no git.
- **O aplicativo do relógio**: o relógio pede só pelo site, com uma chave que não abre mais nada. O toque diz como o item fica, com o dia, e só vale para o que está no dia ou na lista daquela pessoa agora; nada de dinheiro na tela dele (`DINHEIRO_RE`); a pergunta é a Conversa, e um «sim» sem o código da mudança não confirma nada. O que muda na resposta das rotas muda também o `android/watch`, que pode ser o de antes.
