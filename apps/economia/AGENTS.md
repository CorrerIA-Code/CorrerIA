# EconomIA

Compara a lista de compras da casa nas farmácias, mercados e pet shops perto do CEP e no online.

> Os caminhos são a partir de `apps/economia/`; `shared/`, `site/`, `android/`, `tools/build.py`, `tools/test.py` e
> `tools/check.py` ficam na raiz. O que vale para os 8 apps (publicar, testar, a tela, os textos, os segredos) está no `AGENTS.md` da raiz e nas
> skills: aqui, só o que é deste. O que há em cada arquivo: `python3 tools/code_map.py economia`, na raiz.

## Como é feito

- **O servidor** é Python, só com a biblioteca padrão: `app/server.py` recebe os pedidos, as buscas ficam em `app/search/` e `app/stores/`, e o
  resto, nas pastas por assunto.
- **A tela** é em Lit, no DOM comum, em partes por assunto na `web/` (`core`, `api`, `helpers`, `components`, `screens`, `markup`, `styles`): leia o
  `docs/technical/screens-lit.md`, na raiz. O `web/main.js` traz todas as partes de JavaScript, e elas rodam na ordem dele: uma nova entra lá. O
  `tools/build.py` monta o `page/app.js` e, com o CSS e o HTML, a página (`page/painel.html`); dela o `tools/build_page.py` (o build roda ele)
  faz a do `app/www/`, com os componentes de `shared/web` embutidos: nunca edite as geradas. A página roda sozinha com os dados de exemplo, sem erros
  no console.
- **Os dados** ficam no banco `/data/economia.db`; as chaves, em `/data/segredos.json` (600).
- **Quem abre**: nasce só para quem administra; é conferido a cada pedido (`is_released()`, do `shared/python/http_app.py`).
- **Como cada parte funciona por dentro** está no `docs/technical.md`: leia a seção do que for mexer (`grep -n "^## "`) e atualize na mesma versão.
- O `slug` é `ofertas_do_bairro` (o nome de antes): não muda, senão a casa perde os dados.

## Regras que não mudam

- **Dados pessoais só dentro do Home Assistant** (`/data`). O GitHub tem só o código. Nunca mandar o e-mail de alguém
  (ou de ninguém) para serviço externo, cabeçalho ou URL.
- **Chaves e senhas** (Shopee, AliExpress, SerpApi, TomTom, Google, Brave, Instagram, Mercado Livre) ficam só em `/data/segredos.json` (modo 600) e
  **nunca voltam para a página** (a API devolve só "tem chave"). Ninguém pede chave pelo chat: o usuário cola no app.
  Gravar, trocar, conectar e apagar é só de quem administra: um serviço novo entra no `WITH_KEY` (`integrations/keys.py`) e no `renderWhoTouches` da página.
- **Toda resposta da rede é lida pelo `_read_it(r, limite)`** (`integrations/web.py`), nunca com o `r.read` direto: a que chega cortada no meio conta como a
  conexão que caiu. Uma API que para no meio passa pelo `_api_stopped`, para os preços de antes dos outros itens ficarem.
- **Não contornar bloqueios**: nada de burlar verificação de robô (captcha, Cloudflare, "playwright-bot-bypass"),
  nada de fingir ser o usuário, nada de usar login ou chave que a loja não abriu para nós. Respeitar o `robots.txt`
  (`robots.is_allowed`) e o `Content-Signal: ai-input=no`. Site bloqueado fica de fora e o app diz por quê.
  Os sites de folhetos são os da tabela `flyer-sites` (Kimbino, Seus Folhetos, Portafolhetos e Catálogos Ofertas): o que pedir verificação de
  robô ou proibir no `robots.txt` fica fora daquela busca.
  Ficam de fora: Raia (403), Tiendeo (sem downloads), VipCommerce (busca só com chave da plataforma), SiteMercado (token de sessão), Instabuy (bloqueia o IP por horas). A consulta da NFC-e da SEF/SC (`sat.sef.sc.gov.br`, a página do QR code da nota): o `robots.txt` do site não deixa robôs entrarem, então a nota é lida pela foto (`ler_arquivo` com `nota`). O Brave
  não serve para guardar preços.
- **Primeiro o que não gasta IA** (busca direta VTEX, busca do site, páginas de produto, catálogos, Shopee, AliExpress, folhetos);
  a IA do Home Assistant (`ai_task.generate_data`) entra por último, só para o que faltou, e pode ser desligada.
- **A Conversa (`POST /api/chat`, `talk` no servidor) só usa tarefa de IA** (`conversation_ai`: `ai_task.*`, ou o
  Claude, o Gemini, o ChatGPT e o OpenRouter do CorrerIA), nunca um assistente `conversation.*`, que pode mexer na casa. A IA só **sugere** ações (`valid_actions` confere
  cada uma com a lista); quem faz é a página, quando a pessoa toca no botão.
- O casamento item × produto é **aprendido** (vocabulário das lojas, seção da loja, código de barras, previsor do
  Mercado Livre), não uma lista fixa de palavras. Veja "Casamento do item com o produto" em `docs/technical.md`.

## Rodar no computador

```
OFERTAS_DATA=/tmp/economia OFERTAS_PORT=8099 OFERTAS_ALLOW_ALL=1 python3 app/server.py
python3 tools/build_page.py --conferir     # a página do add-on está em dia com a fonte?
python3 tools/readme_shots.py                # refaz as imagens do README, com o exemplo embutido
```

Só para testes: `OFERTAS_VTEX_TESTE` (lojas VTEX falsas), `OFERTAS_ML_API`/`OFERTAS_ML_AUTH` (Mercado Livre), `OFERTAS_OFF` (Open Food Facts, o endereço até a versão),
`OFERTAS_SHOPEE_API`, `OFERTAS_ALIEXPRESS_API`, `OFERTAS_OVERPASS`, `OFERTAS_GOOGLE_PLACES`, `OFERTAS_BRAVE`, `OFERTAS_GRAPH`,
`OFERTAS_RDAP` (desde quando existe um site), `OFERTAS_CMED` (a página da Anvisa), `OFERTAS_HA_API`/`OFERTAS_HA_WS`, `OFERTAS_CASA`,
`OFERTAS_VOZ_SIMULADA`. As lojas falsas (`FakeStores`) e o servidor numa pasta passageira (`server()`) estão no `tests/support.py`; o Home Assistant falso, no
`tests/fake_ha.py`.

## O que mais escapa aqui

- **O CEP e o endereço da casa nunca saem** por uma ferramenta, pela pergunta à internet, pelo registro nem por um teste. Exemplos: cidade
  «Exemplópolis», CEPs 01001-000 e 01000-000.
- **Lojas, páginas e APIs só abrem pelo `internet.opener()`** (o `web.download` já usa).
- **Comprar um item é sempre o `purchaseToday(its, lista)`** da página, venha de onde vier.
- **O preço guardado só sai quando a loja dele respondeu**: loja fora do ar não apaga preço.
- **Os odiados do InventarIA somem de tudo**; só o Escolher a marca os mostra, no fim, em cinza.
- **A lista gerada não se edita à mão**: `app/matching/common_items.txt` (`tools/common_items.py` e, para as marcas, `tools/brand_items.py`).
- **O que muda por decisão do governo** (o ICMS dos remédios, a lista da Farmácia Popular) nunca fica no código: vem do `official_tables.py`, que confere a
  tabela. O robô que cuida delas: `tools/tables/robot/README.md`, na raiz.
- Uma ideia para propor? Veja antes as que já foram recusadas: `docs/rules/ideas.md`.

## Vai mexer em quê → leia isto

| Em | Leia |
|---|---|
| Uma tela, uma janela, os Gráficos, o Relatório, a cor | `docs/rules/ui.md` |
| A lista, a Reposição, o casamento dos produtos, o Roteiro, combustíveis, remédios, fontes de preço | `docs/rules/shopping.md` e a seção do `docs/technical.md` |
| InventarIA, CronologIA, GerencIA, MemorIA, CorrerIA, a Central | `docs/rules/integrations.md` |
| O banco, o que se grava, a revisão da página, o que abre na internet | `docs/rules/data.md` |
| Onde fica cada coisa | `docs/technical/structure.md`, na raiz, e o `python3 tools/code_map.py economia [palavra]` |
| Os testes | `tests/README.md` e a skill `testing` |
