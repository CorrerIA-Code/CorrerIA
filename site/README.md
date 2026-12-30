# <img src="../apps/correria/docs/icons/globe.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;O site do CorrerIA

Os 8 apps num endereço só (`/correria`, `/correria/economia`…), fora do Home Assistant, ligados a ele ou sozinhos. Para instalar, siga
**Sem o Home Assistant** no [manual do CorrerIA](../apps/correria/DOCS.md#sem-o-home-assistant). Aqui, o que serve para mexer no código.

- `app/server.js`: liga o portão (porta 8080, o que o navegador abre) e a ponte (porta 80, só na rede dos apps).
- `app/lib/gate.js`: quem é a pessoa, a página de cada app e o caminho até ele. `people.js`: senhas, convites e aparelhos.
- `app/lib/bridge.js`: o que os apps pedem ao Home Assistant, pelo nome `supervisor`. `ws.js`: o WebSocket dos dois lados.
- `app/lib/connection.js`: o endereço e o token do Home Assistant, escritos na tela. `household.js`: quem foi cadastrado só no site, como pessoa da casa para os apps.
- `app/lib/house.js`: as listas e as agendas guardadas no site (`dados/site/casa/`), os sensores que os apps contam e os recados entre eles, com as respostas do Home Assistant. `todo-list.js` e `calendar.js`: as regras de cada uma. `recurrence.js`: a repetição (RRULE). `safe-write.js`: gravar sem perder.
- `app/lib/external.js`: as agendas e as listas do Google e do Outlook ao lado das do site: a cópia (`dados/site/casa/fora/`), o relógio e a gravação. `google.js` e `outlook.js`: a conversa com cada serviço. O login e as escolhas vêm do CorrerIA (`POST /core/api/correria/agendas`), e o acesso de uma hora fica só na memória.
- `app/lib/from-home-assistant.js`: o **Trazer do Home Assistant**: copia as listas e as agendas de lá para o site, com os mesmos ids.
- `app/lib/places.js` e `app/lib/weather.js`: onde fica a casa, os outros lugares, quem está em cada um e a previsão do tempo (Open-Meteo, OpenWeather ou WeatherAPI.com), na pasta `dados/site/`.
- `app/lib/notices.js`: os avisos nos navegadores (Web Push, sem pacote): as chaves, os aparelhos (em `dados/site/`), a cifra e o envio. Para os apps, cada aparelho é um `notify.mobile_app_site_<id>`. `app/www/notices.js`: o programa que o navegador guarda para mostrar os avisos. `app/www/receive-notices.js`: ligar e desligar.
- `app/lib/tables.js`: as tabelas que mudam por fora e que o site baixa uma vez por dia (`dados/site/tabelas/`); hoje, quem entrega o aviso de cada navegador (`push-services.js`), a versão da API do Google, da Microsoft e do tempo (`api-versions.js`) e os motivos com que o Google recusa um pedido (`service-errors.js`). O `live-tables.js`, o `api-versions.js` e a pasta `app/tables/` são cópias de `shared/`, feitas pelo `tools/sync_shared.py`: elas vão para o git, porque o site se monta na máquina de cada casa.
- `app/lib/device.js`: o que o aplicativo do Android conta (a pasta `android/phone` da raiz), como os sensores do aplicativo do Home Assistant (`sensor.site_<id>_battery_level`…), em `dados/site/`. O texto de um aviso do banco fica só na memória, e a posição vai para a casa (`casa.lugar`). `app/www/android-app.js`: o que a tela pede ao aplicativo.
- `app/lib/watch.js`: o aplicativo do relógio (a pasta `android/watch` da raiz). O celular pede um código em `conta/relogio` (5 minutos, uma vez) e o relógio o troca por uma chave só dele, guardada em resumo como uma sessão marcada `so: "relogio"`: ela abre só `/correria/-/api/relogio/…`, e o cookie da pessoa não abre essas rotas.
- `app/lib/requests.js`: o que a casa responde e o que vai ao Home Assistant, em cada modo (`ha`, `site` e `aparelhos`). `wire.js`: a ligação de um app, com os dois lados.
- `app/lib/addresses.js`: os 8 apps e os endereços; o mesmo arquivo no servidor e no navegador. O `id` é o nome gravado nas casas; o `address`, o do endereço
  quando é outro (só no InventarIA). O endereço de antes, com o `id`, leva ao de hoje.
- `app/www/shell.js`: a página em volta do app, que imita a do Home Assistant, e a lista de apps. `site.js`: entrar, convite, o primeiro acesso, conta e administrar.
- `app/import-backup.js` e `app/lib/tar.js`: o backup do Home Assistant vira a pasta `dados`. `app/folders.js`: as pastas vazias.
- A lista de apps dentro de cada app é do `shared/web/site-apps.js`, que procura o `window.parent.correriaSite`.

## <img src="../apps/correria/docs/icons/clipboard-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Testes

```
node --test tests/*.test.mjs                               a entrada, a ponte, o backup e o compose.yml
python -m unittest discover -s tests -p "test_screen.py"     o site na tela (pede o playwright), com apps de mentira
```

O Google, o Outlook e o serviço de avisos dos testes são de mentira (`tests/_google.mjs`, `tests/_outlook.mjs`, `tests/_push.mjs`), e os do tempo também (`tests/_weather.mjs`).

Com `SITE_FOTOS=<pasta>`, o segundo guarda as capturas. O `test_installed.py` roda no GitHub (a ação **CorrerIA - Site**): liga o `compose.yml` com as
imagens publicadas e abre os 8.

## <img src="../apps/correria/docs/icons/play.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A demonstração

`demo/build.py` junta os 8 apps em páginas prontas, sem servidor, com uma casa inventada: as prévias que os apps já têm e, no OdisseIA e no CorrerIA, as respostas do servidor de verdade
gravadas pelo `demo/record.py`. A mesma pasta serve três lugares: a página do GitHub (a ação **CorrerIA - Demo**), o demo e 1234 do site (`app/lib/demo.js`, ligado com `COMPOSE_PROFILES=casa,demo`)
e o modo de demonstração do aplicativo do Android. `demo/check.py` abre tudo num Chromium: nenhum erro, nenhum pedido à internet, nenhum dado de alguém. Nada do que se monta entra no git.

```
python demo/build.py <a pasta de saída>     depois do tools/build.py
python demo/check.py <a pasta de saída>
```
