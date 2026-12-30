# <img src="../apps/correria/docs/icons/smartphone.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;Os aplicativos do Android

O do celular (`phone`) e o do relógio (`watch`); o que os dois usam está em `shared`.

## <img src="../apps/correria/docs/icons/smartphone.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O do celular

O site do CorrerIA (a pasta `site`) em tela cheia no celular, com os avisos, o Compartilhar e o que os módulos usam do celular. Android 12 ou
mais novo; as medidas de saúde, do Android 14 em diante. O endereço do site é escrito na primeira tela: ele não está em lugar nenhum daqui.

### Instalar

1. No GitHub, abra **Actions › CorrerIA - Android**, a execução mais nova, e baixe o **CorrerIA-apk** em **Artifacts** (precisa estar com a sua conta).
2. Descompacte e abra o `CorrerIA.apk` no celular. O Android pede para permitir a instalação por aquele aplicativo (o navegador ou o de arquivos).
3. Abra o CorrerIA, escreva o endereço do site e entre com o seu nome e a sua senha.
4. Em **A sua conta**, ligue **Receber avisos** e toque em **Escolher o que os módulos usam**.

Se o Android não deixar ligar o aviso do banco ou o último aplicativo usado («configuração restrita»), abra **Informações do app**, toque nos três
pontos e em **Permitir configurações restritas**. Isso só acontece com um aplicativo instalado fora da loja.

Com o site na rede da casa, do Android 17 em diante o Android pergunta se o CorrerIA pode achar os dispositivos por perto. Permita: sem isso, o aplicativo não chega ao
site. Um site na internet não pede nada.

Para trocar o endereço: segure o ícone do CorrerIA e toque em **Trocar o endereço**, ou use o botão em **A sua conta**.

Antes de escrever o endereço, **Ver a demonstração** abre uma casa inventada, que vai dentro do aplicativo e funciona sem internet. A página
vem da release `demo` (a ação **CorrerIA - Demo** a refaz); sem ela, o APK sai com um recado no lugar.

## <img src="../apps/correria/docs/icons/clock.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O do relógio

O dia da pessoa com o Feito, a lista de compras e a pergunta falada, num relógio com o Wear OS (Android 11 ou mais novo: Galaxy Watch4 em diante, Pixel
Watch e os parecidos). Ele fala direto com o site, com uma chave só dele.

### Instalar

1. Baixe o **CorrerIA-watch-apk** em **Artifacts**, na mesma execução do **CorrerIA-apk**, e descompacte. Os dois precisam vir assinados com a mesma chave.
2. No relógio, em **Configurações › Sobre o relógio › Informações do software**, toque sete vezes na versão. Em **Opções do desenvolvedor**, ligue
   **Depuração ADB** e **Depuração sem fio**. O relógio e o celular (ou o computador) ficam no mesmo Wi-Fi.
3. No celular, um instalador de aplicativos de relógio (o Wear Installer 2 ou o GeminiMan WearOS Manager, da Play Store) manda o APK. No computador, com o
   endereço, a porta e o código de **Depuração sem fio › Parear novo dispositivo**: `adb pair <endereço>:<porta>`; depois, com a porta da tela anterior,
   `adb connect <endereço>:<porta>` e `adb install CorrerIA-watch.apk`.
4. Abra o CorrerIA no relógio. No aplicativo do celular, em **A sua conta › Relógio**, toque em **Ligar o relógio**.
5. Desligue a depuração.

Antes de ligar, **Ver a demonstração** abre uma casa inventada, sem rede. O relógio aparece em **Aparelhos conectados** e sai de lá com um toque; sai
também quando a senha muda e quando a pessoa é tirada do site.

### Como funciona

Em `watch/src/main/java/br/com/correria/relogio/`:

- `DoCelular.kt`: o `WatchLink.kt` do celular manda o endereço do site e um código (5 minutos, uma vez) pela ligação que o Android já tem entre os dois
  aparelhos; só chega o que vem do mesmo aplicativo com a mesma assinatura. O relógio troca o código por uma chave (`site/app/lib/watch.js`), que só abre as
  rotas dele. A senha e a sessão da pessoa não vão para o relógio.
  Com o site na rede da casa, o código espera a pessoa permitir (`resumeLink`), do Android 17 em diante.
- `Home.kt`: os pedidos ao site e a fila dos toques sem rede. O toque diz como o item fica e de que dia é, então mandar duas vezes dá no mesmo, e o de ontem
  não vale hoje. `Depois.kt` manda a fila quando a rede volta. `Store.kt`: o que fica no relógio (fora do backup); some quando a chave deixa de valer.
- `MainActivity.kt`, `ChecklistActivity.kt` e `AskActivity.kt`: as telas, em cima do `WatchActivity.kt`. `Screen.kt`: o que o CorrerIA mandou (`apps/correria/app/integrations/watch_app.py`). `Demo.kt`: a casa inventada.
  `ViewKit.kt`: as medidas: letra de 14 para cima, toque de 52, as margens da tela redonda e a coroa.

## <img src="../apps/correria/docs/icons/type.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Os nomes que ficam em português

Já estão gravados no aparelho de quem instalou, ou combinados com o site. Trocar um deles tira da pessoa o ícone da tela inicial, uma permissão ou o que o
aplicativo guardou. O `StoredNamesTest.kt` (celular) e o `storedKeysKeepTheirNames` (relógio) conferem.

- **As telas que o Android conhece por nome** (`.Principal`, `.Contar`, `.Compartilhar`, `.ParaFora`, `.ParaQueSaude`): a classe tem o nome em inglês, e o de antes é
  um `activity-alias` no `AndroidManifest.xml`.
- **Os serviços e os recebedores** (`Envio`, `Bancos`, `AvisoChegou`, `BotaoTocado`, `Mudou`, `LugarMudou`; no relógio, `Depois` e `DoCelular`): o Android não tem alias para
  eles, e guarda o nome da classe no trabalho agendado, na permissão de ler os avisos e no botão de um aviso que está na tela. Um novo nasce em inglês (`TouchSender`).
- **Os textos entre aspas** que são chave do `Store.kt`, canal de aviso, atalho, ação e campo de um Intent, arquivo, caminho entre o celular e o relógio, pedido da página
  e campo do site.

## <img src="../apps/correria/docs/icons/key.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A chave que assina

O Android só atualiza um aplicativo por outro assinado com a mesma chave. A do CorrerIA fica só nos segredos do repositório (**Settings › Secrets and
variables › Actions**): `ANDROID_KEYSTORE_BASE64` (o arquivo PKCS12 em base64), `ANDROID_KEYSTORE_PASSWORD` e `ANDROID_KEY_ALIAS`. Se ela for apagada ou trocada, a próxima versão pede para
desinstalar o aplicativo e instalar de novo. A ação confere a impressão do certificado antes de guardar o APK.

Sem os segredos (num fork, por exemplo), o APK sai com a chave de teste do Android, que muda a cada execução. Nunca ponha uma chave no repositório: ele é
público.

## <img src="../apps/correria/docs/icons/route.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Como funciona o do celular

Em `phone/src/main/java/br/com/correria/app/`:

- `MainActivity.kt`: o site no WebView, a tela do endereço e a de sem ligação. A página fala com o aplicativo por um canal (`correriaCanal`) que só existe no
  endereço do site; `site/app/www/android-app.js` e `assets/page.js` são o outro lado.
- `WatchLink.kt`: acha o relógio que tem o aplicativo e manda o código.
- `HomeNetwork.kt` (em `shared`, também do relógio): do Android 17 em diante, a permissão `ACCESS_LOCAL_NETWORK`. Diz se o endereço do site é de dentro de casa, e só então a
  tela pede. Sem ela, a ligação não dá erro: fica parada até o tempo acabar. Com o aplicativo fechado, sai um aviso só (`Notices.askHomeNetwork`).
- `SiteAddress.kt` (em `shared`): o que a pessoa escreve vira a origem do site, e o que é ou não dele. `Site.kt`: os pedidos ao site com a sessão da pessoa. `Store.kt`: o que
  fica no celular (fora do backup do Android).
- `Notices.kt` e `NoticeCipher.kt`: o Web Push do site (RFC 8291). Quem entrega é o serviço do Google do celular, pelo distribuidor do UnifiedPush que vai dentro do
  aplicativo: sem conta, sem projeto e sem chave do Firebase. O Google leva o aviso cifrado e não o lê.
- `DeviceDataActivity.kt`: a tela **O que os módulos usam**; tudo nasce desligado. `DeviceData.kt`, `HealthData.kt` e `Bancos.kt`: de onde vem cada coisa. `Envio.kt`: manda ao site
  quando muda e de 15 em 15 minutos. No site, é o `site/app/lib/device.js`.
- `Demo.kt`: a casa inventada, em `assets/demo`: começa em `correria/`, e o endereço de uma tela sem arquivo abre o `index.html` mais perto. Ela
  é outro site para o navegador, com os dados apagados ao entrar e ao sair, e o que não está na pasta não existe: nenhum pedido sai do celular.
- As etiquetas de encostar (NFC): `TagCode.kt`, o que vai na etiqueta (só um código sorteado, no tipo `application/vnd.correria.etiqueta`) e quando ela é gravada;
  `TagReader.kt`, o Ler agora de uma tela (`window.CorreriaNfc`, no `assets/page.js`; os passos são do `shared/web/tag-reader.js`); `TagTouch.kt`, o que abre quando uma nossa é
  encostada fora dele, e que só o NFC do Android abre (a permission `DISPATCH_NFC_MESSAGE`); `TouchQueue.kt`, os toques que esperam a internet, com a hora e o número de cada um, por até 7 dias. No site, é o `site/app/lib/tag-touch.js`, que
  pergunta ao CronologIA e ao InventarIA o que o código faz. Celular sem NFC instala e usa o resto.
- `ShareActivity.kt`: o Compartilhar do Android. `Downloader.kt`: os arquivos vão para Downloads. `Voice.kt` (em `shared`): a voz da Conversa (`window.CorreriaApp`: `falar`, `calar` e
  `falando`), porque o WebView não tem a dele. O compartilhar, a tela acesa e o imprimir, que faltam no WebView, também são do `assets/page.js`. `ViewKit.kt`: os botões, os cartões e os campos das telas daqui, com as medidas da família.

O registro do Android nunca diz o endereço, a sessão, a posição, uma medida nem o texto de um aviso: o teste do emulador confere.

## <img src="../apps/correria/docs/icons/clipboard-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Testes

A ação **CorrerIA - Android** (`.github/workflows/android.yml`) monta os dois APKs, roda os testes e prova o aplicativo no Android 12, no 13, no 15, no 16 e no 17, contra o site
de verdade com uma casa inventada (`tests/house.mjs`), nos três jeitos dele: sem o Home Assistant, com a base nele e com ele só para os aparelhos. As fotos da tela ficam na execução, e em cada tela fotografada, também as do relógio, roda a conferência de acessibilidade do Google (`shared/androidTest`). Um push num ramo `test-android…` roda tudo sem publicar nada.

O do relógio passa por dois redondos (Android 14 e 17, o do Wear OS 7) e um quadrado (Android 11), com o site e o CorrerIA de verdade (`tests/correria.py`) e os apps de
mentira. Uma etiqueta é o intent `NDEF_DISCOVERED` (`TagTouchTest.kt`): o emulador não tem NFC, e gravar uma de verdade só se prova num celular. O que o emulador também não tem: o celular ao lado (o teste entrega o recado no lugar dele), a voz do Google (o teste responde por ela) e o som.

Com o Android SDK na máquina, de dentro desta pasta: `gradle testDebugUnitTest lintDebug assembleRelease assembleDebug assembleDebugAndroidTest`, e
`bash tests/phone.sh` (celular) ou `bash tests/watch.sh` (relógio) com um emulador ligado.
