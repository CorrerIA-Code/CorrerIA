---
name: self-hosted
description: Use ao criar ou mudar num app CorrerIA qualquer coisa que dependa do Home Assistant (pessoas, listas, agendas, avisos, localização, tempo, IA, fala, sensores, aparelhos, pasta share), um texto que cite o Home Assistant, um endereço da tela, ou as pastas site/ e android/ e a página de demonstração. Explica os apps fora do Home Assistant - o site do CorrerIA (Docker, /correria/[app]), a casa sem Home Assistant, a casa que só liga os aparelhos dele e os aplicativos de Android e de relógio.
---

# Com e sem o Home Assistant

Os 8 apps funcionam dos dois jeitos, com a mesma imagem. Toda novidade é pensada para as três casas:

| A casa | O que há |
|---|---|
| **No Home Assistant** | o add-on, aberto pela barra lateral |
| **No site, sem ele** | pessoas, listas, agendas, avisos, lugares e tempo são do site; a IA e a fala vêm do CorrerIA |
| **No site, com os aparelhos dele** | a base é do site; do Home Assistant, só luzes, portas, sensores, medidores e caixas de som |

O site responde aos apps com as **mesmas palavras** do Home Assistant (`person.*`, `todo.*`, `calendar.*`, `notify.mobile_app_site_<id>`,
`zone.*`, `weather.site_casa`). Por isso o servidor do app quase nunca pergunta onde está: se precisou perguntar, veja antes se é o
site que deve responder igual.

## Na tela

1. Cartão, passo ou frase que só existe com o Home Assistant pergunta antes ao `appsDoSite.casa()` (`ha`, `aparelhos`) e some
   quando não há. O `shared/web/site-apps.js` explica o que mais ele diz (`maquina`, `noFolder`…).
2. Frase que serve nos dois casos não cita o Home Assistant: «a casa», «as pessoas da casa». Nunca «para o Home Assistant» no
   nome, na descrição ou no manual do app.
3. Endereço da tela sempre relativo, ou pelo `new-tab.js`: no site é `/correria/<app>`, no Home Assistant é `/<slug>`.
4. Passos do aplicativo do Home Assistant (atalho, sensor do celular, câmera) têm o par do aplicativo CorrerIA ou do navegador.

## No servidor

- Um serviço, um estado ou um comando novo do Home Assistant que o app passe a usar precisa existir no site: `site/app/lib/requests.js`
  diz o que é daqui e o que vai para lá; as listas, as agendas e as pessoas são do `house.js`; os avisos, do `notices.js`; o celular, do
  `device.js`. Sem isso, a novidade não funciona na casa sem Home Assistant.
- O que o Home Assistant não respondeu e o que não existe são coisas diferentes: diga qual é.
- `modelo` (`/api/template`) não existe no site: tire o mesmo dos estados.
- O nome de uma integração (`platform`) não decide nada: vale o que o aparelho diz que faz (`supported_features`, `device_class`, os atributos), e a pessoa escolhe.

## O programa do site e os aplicativos

- `site/`: as regras de cada parte estão em `reference/site.md`; como instalar e testar, no `site/README.md`.
- `android/`: as regras estão em `reference/android.md`; como montar, no `android/README.md`. O nome do pacote
  (`br.com.correria.app`) não muda: com outro, o celular trata como outro aplicativo.

## Provar

- No app: o teste da tela com `window.correriaSite` de mentira (veja o `test_site_apps.py` ou o `site-texts.test.mjs`).
- O site: os testes de `site/tests/` (os comandos, no `site/README.md`), com um Home Assistant, um Google e um Outlook de mentira.
- Mudou uma rota que a tela do CorrerIA ou do OdisseIA lê ao abrir: ela entra no `site/demo/record.py`, senão a demonstração quebra.
- O manual (`DOCS.md`) diz os dois jeitos; o que só existe num deles começa por «No Home Assistant» ou «Sem o Home Assistant».

## Publicar o site, a demonstração e os aplicativos

As ações `demo.yml`, `site.yml` e `android.yml` (`.github/workflows/`) saem sozinhas com a publicação: as três a cada versão nova de um módulo, e cada uma
também quando a pasta dela muda. O aplicativo leva a demonstração dentro, e espera a nova. À mão, só se a publicação avisar que uma não ligou, nessa ordem.
A chave que assina o aplicativo só existe nos *secrets*: nunca gere outra.
