# O site do CorrerIA

As regras do programa do site (`site/`): a entrada, os avisos, os lugares, os aparelhos e a ligação com o Home Assistant. Os nomes `lib/…` são de `site/app/lib/`; os `.py`, de `apps/correria/app/`.

- **O site do CorrerIA**: fora do Home Assistant, os 8 abrem em `/correria/<app>` (a pasta `site/` da raiz). A lista de apps da barra
  lateral e a do nome no alto são do `shared/web/site-apps.js`, que só aparece com `window.parent.correriaSite`.
  Cartão ou frase que só existe com o Home Assistant pergunta ao `appsDoSite.casa()` (`ha`, `aparelhos`) antes de aparecer.
- **A base e os aparelhos do site** são duas escolhas (`Ponte.modo()`; na tela, `appsDoSite.casa()`: `ha` e `aparelhos`): `ha` (tudo vem do Home Assistant), `site` (sem ele) e `aparelhos` (a base no site,
  e ele só com as luzes, as portas e os sensores); vazio, ninguém escolheu ainda e os apps esperam. `lib/house.js` guarda as listas e as agendas em `dados/site/casa/`,
  com as respostas iguais às do Home Assistant; `lib/requests.js` decide o que é daqui e o que vai para lá. Quem se cadastra no admin aparece no CronologIA; o
  contrário, não. Um quadro pronto
  que precisa dos aparelhos entra em `DOS_APARELHOS`, no `board/catalog.py`.
- **Os avisos do site**: cada navegador com o Receber avisos é, para os apps, um `notify.mobile_app_site_<id>` com o
  rastreador `device_tracker.site_<id>` na pessoa: nenhum app sabe a diferença, e um serviço ou um campo de aviso novo entra ali. O endereço que o navegador
  manda só vale nos serviços de aviso conhecidos (a tabela viva `push-services.json`, conferida no `lib/push-services.js`, que guarda os domínios de cada empresa): fora deles, o site mandaria pedidos a
  qualquer lugar. O que não está nela vai para o registro, só com o nome do servidor. Só recebe o aparelho com a sessão aberta. O
  corpo do aviso e o segredo de um botão nunca vão para o registro, e o botão que pede o aparelho desbloqueado só vale tocado dentro do site (`/-/responder`).
- **Os lugares e o tempo do site**: com a base no site, a casa, os lugares, o tempo e quem está em cada um são
  `zone.home`, `zone.site_<lugar>`, `weather.site_casa` e `device_tracker.site_<id>`, com as palavras do Home Assistant: nenhum app sabe a diferença. Um serviço
  de tempo novo entra no `FONTES`. A posição e a chave nunca vão para o registro nem para um erro, e ao serviço vai a posição arredondada. O site não responde a
  modelos (`/api/template`): o CorrerIA cai no `pelo_modelo`, que tira o mesmo dos estados.
- **Trazer do Home Assistant**: só com a base no site e ele ligado para os aparelhos (`pode`). O id da lista e o uid de cada item
  ficam os de lá, porque os apps guardam ligações com eles; a que já veio não vem de novo, e nada é escrito no Home Assistant.
- **Resposta em voz alta**: a voz é a do aparelho (`speechSynthesis`, ou `window.CorreriaApp` no app do Android), nunca um serviço pago. Só fala
  sozinha a resposta de quem perguntou falando; a chave é do aparelho (`correria-voz-alta`).
- **Um pedido, uma ligação**: o portão do site leva cada pedido ao app numa ligação só dele (`agent: false`) e recusa um corpo onde ele não cabe (`corpoForaDoLugar`). Sem
  isto, o corpo escondido de um GET chegava ao app como outro pedido, com a pessoa que ele dissesse: caminho novo para um app passa pelo `_levar`.
- **A ligação do site com o Home Assistant** fica em `dados/site/`, escrita pela tela (`lib/connection.js`); o token nunca volta ao navegador, e
  mudar o endereço pede o token de novo. Quem é cadastrado só no site (`daqui`) entra pela ponte nas respostas do `config/auth/list`, do
  `person/list` e do `get_states` (`lib/household.js`): um app que passar a ler as pessoas de outro jeito precisa entrar ali.
