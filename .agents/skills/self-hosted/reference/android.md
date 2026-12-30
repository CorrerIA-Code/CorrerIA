# Os aplicativos e a demonstração

O do celular (`android/phone`), o do relógio (`android/watch`) e a página de demonstração (`site/demo/`). Os nomes `lib/…` são de `site/app/lib/`; os `.py`, de `apps/correria/app/`.

- **O aplicativo do Android**: o site num WebView, e o que o celular conta (`site/app/lib/device.js`) chega aos apps como os sensores do
  aplicativo do Home Assistant: nenhum app sabe a diferença. Tudo nasce desligado, e o endereço do site, a sessão, a posição e o texto de um aviso nunca vão para o registro. Com a base no Home
  Assistant, a localização é a do aplicativo dele (`baseHA`). Um texto que manda ligar algo no aplicativo do Home Assistant tem o par sem ele (`noCel`, no `web/screens/settings-apps.js`). Quem monta, assina e prova é a
  ação **CorrerIA - Android**: a chave só existe nos segredos do repositório.
- **O site na rede da casa**: do Android 17 em diante, falar com ele pede a permissão dos Dispositivos por perto (`HomeNetwork.kt`, em `android/shared`). Quem abre uma ligação nova com o site passa por lá; só uma tela
  pergunta, e só quando o endereço é de dentro de casa. No emulador, o computador é o `10.0.2.2`, que é da rede da casa; o `localhost` não é.
- **O Android novo** (o robô abre a issue): leia o que muda para quem mira o nível e para todos, compare cada linha com o código dos dois aplicativos, ponha o emulador dele no `android.yml` e só então suba o
  `targetSdk`.
- **Os nomes já gravados no aparelho não mudam**: componente do `AndroidManifest.xml`, chave do `Store.kt`, canal, atalho, ação e campo de Intent, caminho entre o celular e o relógio. A lista e o porquê: `android/README.md`,
  «Os nomes que ficam em português». Trocou o nome de uma Activity? O de antes fica num `activity-alias`.
- **A etiqueta de encostar (NFC)**: na etiqueta vai só um código sorteado, nunca um nome, um endereço ou uma chave; quem sabe o que ele faz é cada app, na rota `/api/etiqueta/toque`, com a pessoa da
  sessão. O código nunca vai para o registro. Um app novo que use a etiqueta entra no `WHO_KNOWS` do `lib/tag-touch.js`, com a tela pelo `shared/web/tag-reader.js`. Toque que muda alguma coisa leva o número dele, e o
  mesmo número não vale duas vezes.
- **A demonstração**: `build.py` junta os 8 apps em páginas prontas com a casa inventada: a página do GitHub, o demo e 1234 do site e o modo de
  demonstração do Android usam a mesma pasta, que a ação **CorrerIA - Demo** refaz e guarda na release `demo`. A casca é a do site, com o endereço depois do # (`D.solta`).
  Rota nova que a tela do CorrerIA ou do OdisseIA lê ao abrir entra no `record.py`, e o que ela grava, no `correria.js` ou no `odisseia.js`. Nada montado entra no git.
- **O aplicativo do relógio**: o relógio pede só pelo site, com uma chave que não abre mais nada. O toque diz como o item fica, com o dia, e só vale para o que está no dia ou na lista daquela pessoa agora; nada de dinheiro na tela dele (`DINHEIRO_RE`); a pergunta é a Conversa, e um «sim» sem o código da mudança não confirma nada. O que muda na resposta das rotas muda também o `android/watch`, que pode ser o de antes.
