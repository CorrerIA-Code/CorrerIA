# Central do CorrerIA (v1)

Mudar um formato exige mudar os dois lados na mesma versão. Os arquivos `.py` citados são de `apps/correria/app/`.

## Central do CorrerIA (v1)

As chaves do Gemini, do Claude, do ChatGPT e do OpenRouter ficam só no CorrerIA
(`/data/config.json`, 600); os outros apps usam todas por estas rotas, sem nunca recebê-las.

- **O arquivo** `share/correria/central.json` (gravado de uma vez, sem segredo; some quando o CorrerIA fica sem chave
  nenhuma e com o Leitor de página desligado; gravado de novo ao ligar e quando uma chave, um modelo ou a chave **Dividir com os outros módulos** muda):
  `{"versao": 1, "pagina": {"rota": "/api/central/pagina"}, "url": "http://<host>:8099", "ip_url": "http://<ip>:8099", "embeddings": {"modelo": "gemini-embedding-001", "dim": 768, "rota": "/api/central/embeddings"}, "buscar": {"modelo": "<o modelo do Gemini ou, sem a chave dele, o do Claude>", "rota": "/api/central/buscar", "ia": ["correria.claude", "correria.gemini"]}, "gerar": {"rota": "/api/central/gerar", "pesquisar": true}, "ia": [{"id": "correria.claude", "nome": "Claude (pelo CorrerIA)", "modelo": "claude-opus-5-6"}, {"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "modelo": "gemini-helium"}, {"id": "correria.chatgpt", "nome": "ChatGPT (pelo CorrerIA)", "modelo": "gpt-6.2-sol"}], "falas": {"rota": "/api/central/transcrever", "ia": [{"id": "correria.gemini", "nome"}, {"id": "correria.chatgpt", "nome"}]}, "gravado_em": "<ISO 8601 com o fuso>"}`.
  `embeddings` só com a chave do Gemini; `buscar` com a chave de qualquer uma, e o `buscar.ia` lista
  as IAs que podem buscar; `gerar` e `ia` só com os provedores que têm chave (cada um entra nas
  caixas de seleção das IAs do app, ao lado das do Home Assistant). Na `ia`, `"imagens": false` e `"pesquisar": false` só vêm
  naquela que não lê foto ou não pesquisa (o `correria.openrouter`): sem eles, ela faz as duas coisas. Com a chave **Dividir com os outros módulos**
  desligada, só `versao`, `url`, `ip_url` (e `gravado_em`). O `url` sai do nome do contêiner (`CORRERIA_URL_INTERNA`
  troca, fora do Home Assistant); o app tenta o `url` e, sem resposta, o `ip_url`.
  O `modelo` é o escolhido no CorrerIA, da lista que o Google, a Anthropic e a OpenAI mandam: um id que nenhum app conhece
  pode chegar a qualquer dia, e o CorrerIA troca sozinho o que sai do ar. O app só o mostra; não compara com uma lista dele.
- **Quem chama**: todo pedido leva `Authorization: Bearer <a chave do share/<app>/correria.json do app>` e `X-App: <o id do
  app>` (um dos 7 de `apps.FAMILIA`). A chave é comparada em tempo constante. As rotas não passam pelo ingress (a porta
  8099 da rede interna); as outras rotas da tela continuam só pelo ingress.
- **Respostas de erro** (corpo JSON): 401 `{erro}` a chave não confere (ou o app sem `correria.json`); 403 `{erro}` a chave
  **Dividir com os outros módulos** desligada; 429 `{erro, espera}` (segundos; também no `Retry-After`) o limite do app
  acabou ou o provedor pediu para esperar; 400 `{erro}` o pedido; 502 `{erro}` o provedor recusou ou respondeu fora do
  formato (a recusa de segurança do Claude, a resposta cortada, a estrutura que não veio); 503 `{erro}` sem a chave do
  provedor, a chave recusada pelo provedor ou o provedor fora do ar.
  O erro que veio do provedor leva também `recusado`: `true` quando a IA viu o pedido e não o quis (o texto ou o arquivo dele), e mandar o mesmo de novo não
  adianta; `false` na chave, no modelo que saiu e na IA fora do ar. Não procure palavras no `erro`: a frase muda. O `Err.declined` já traz isto.
- **Os limites** (de cada app, em **Configurações › Integrações › Chaves para os módulos**): `gerar` 200 pedidos por dia,
  `buscar` 30 por dia, `transcrever` 100 por dia, `embeddings` 600 textos por minuto (as escolhas: `central.LIMIT_OPTIONS`). O dia vira à meia-noite
  do CorrerIA; o `espera` do dia é até lá.
- `POST /api/central/embeddings` `{"textos": ["…"], "tipo": "SEMANTIC_SIMILARITY"|"RETRIEVAL_QUERY"|"RETRIEVAL_DOCUMENT"}`
  (de 1 a `limites.textos_por_pedido` textos, cada um com até 2000 letras; sem `tipo`, SEMANTIC_SIMILARITY) → `{"modelo": "gemini-embedding-001",
  "dim": 768, "vetores": [[…768 números…], …]}`, na mesma ordem, cada vetor normalizado (comprimento 1: o produto escalar é
  o cosseno). Pelo `batchEmbedContents` do Gemini, com `outputDimensionality` 768.
- `POST /api/central/buscar` `{"pergunta": "…" (1 a 2000), "instrucoes": "…" (até 4000), "formato": "texto"|"json",
  "ia": "correria.claude"|"correria.gemini"|"correria.chatgpt" (sem ela, a primeira com chave: Gemini, Claude, ChatGPT; uma IA sem
  chave volta 400)}` → com o Claude, a busca na web dele (`web_search_20260318`; as `fontes` são as páginas citadas na
  resposta, ou as primeiras achadas; o JSON vai pedido no texto, porque a busca não combina com a resposta em formato);
  com o Gemini →
  `{"texto", "dados"?, "fontes": [{"titulo", "url"}], "modelo"}`: o Gemini com a Busca do Google (`google_search`); as
  `fontes` são as páginas da resposta (`groundingMetadata.groundingChunks[].web`, sem repetir, só http e https, até 20);
  `dados` só com `formato` json e um objeto JSON na resposta. A busca com fonte só funciona com o faturamento ligado no
  projeto do Google. Com o ChatGPT, a busca na web dele (`web_search`), até 3 buscas; as `fontes` são as citadas.
- `POST /api/central/gerar` `{"ia": "correria.claude"|"correria.gemini"|"correria.chatgpt"|"correria.openrouter", "task_name": "…", "instructions": "…", "structure"?: {…},
  "anexos"?: [{"nome", "tipo", "base64"}]}` → `{"data", "ia", "modelo", "uso": {"entrada", "saida", "custo_usd", "precos_de", "sem_preco"?}}`. É o
  mesmo pedido do `ai_task.generate_data` do Home Assistant: o app troca só o caminho. `structure` é a mesma do ai_task
  (cada campo com `selector` text, number, boolean, select com `options`, object com `fields`; `multiple` vira lista;
  `required` e `description` valem) e vira JSON Schema (Claude: `output_config.format` json_schema; Gemini:
  `responseMimeType` application/json e `responseSchema`; ChatGPT: `text.format` json_schema rígido, em que o opcional pode vir
  null e sai da resposta); um `object` sem `fields` vai como texto JSON e volta objeto.
  Sem `structure`, `data` é o texto. Anexos: quantos couberem no pedido (o tamanho está em `limites` do `central.json`), `image/jpeg`, `image/png`, `image/webp`, `image/gif` e
  `application/pdf` (o `base64` aceita o começo `data:…;base64,`). `"pesquisar": true` (CorrerIA; o `central.json`
  diz `"gerar": {"rota", "pesquisar": true}`) é a IA de pesquisar na internet: o Claude e o ChatGPT com a busca na web, o Gemini com
  a Busca do Google; o formato vai escrito no pedido e a resposta volta igual; sem anexos (400). `modelo` é o que respondeu (no Claude, pode ser o da
  reserva automática quando o modelo escolhido recusa); `custo_usd` é a estimativa pela tabela de preços do CorrerIA (a de
  `precos_de`, ano e mês da última leitura dos preços). O `correria.openrouter` não lê PDF nem aceita `"pesquisar": true` (400); quando o
  limite do dia dele acaba, outra IA pode responder, se a pessoa deixou no CorrerIA, e a `ia` da resposta diz qual. `"sem_preco": true` só vem quando um modelo que respondeu não está na tabela: os tokens
  estão certos, e o `custo_usd` não soma o dele (0 quando foi só ele).
- `POST /api/central/transcrever` `{"audio": "<o som em base64: PCM de 16 kHz, 16 bits, mono, de 0,4 s a 5 min, como o
  Assist manda>"}` → `{"texto", "modelo", "uso": {"entrada", "saida", "custo_usd", "precos_de"}}`, pelo Gemini Transcribe
  (`interactions`, em português, com `store: false`). O `texto` vem vazio quando nada foi entendido. O `central.json` diz
  `"transcrever": {"id": "correria.gemini", "nome", "modelo", "rota"}` só com a chave do Gemini. No app, é mais um motor da
  **Passar a fala para texto**, nunca o automático, com a frase do `aviso` (do `transcrever` e de cada uma do `falas.ia`): para onde o áudio vai.
  Com `"vozes": true`, o som é uma parte de uma conversa, até os segundos que
  o `transcrever.vozes` do `central.json` diz (390; sem ele, o CorrerIA é de antes), e a resposta leva também `"vozes": [{"voz": 0,
  "texto"}, …]`, na ordem da conversa. O número da voz só vale dentro daquela parte. Cada parte conta um pedido no limite do dia.
  Com `"ia": "correria.chatgpt"`, a fala vai pelo ChatGPT (`gpt-transcribe`); sem `ia`, pelo Gemini, como antes. O
  `falas.ia` do `central.json` lista as que têm chave: um app só manda a `ia` quando o `falas` existe e a tem. `"vozes"` só com o
  Gemini (400).
- `POST /api/central/pagina` `{"url": "https://…"}` → `{"url", "titulo", "texto", "html", "status", "leitor": "chrome"|"crawl4ai", "nome"}`: uma página que só se
  monta num navegador, lida pelo **Leitor de página** (`page_reading.py`). `url` é o endereço final; `texto`, até 200 mil letras; `html`, até 2 milhões. O
  `central.json` traz `"pagina": {"rota": "/api/central/pagina"}` só com o leitor ligado e com quem leia: sem isso, o módulo não pede e diz onde ligar. Não depende de
  chave de IA nem de **Dividir com os outros módulos**. O limite é de 30 por dia para cada módulo (`central_limites.pagina`), uma página por vez, em até 40 segundos.
  O erro traz o `motivo`: 400 `link` (não é da internet); 403 `desligado`; 503 `sem_leitor` e `ocupado` (com `espera`); 502, o que é do site: `robots` (o robots.txt ou o
  `ai-input=no`), `recusou` (401, 403, 429 ou pede login), `verificacao` (de robô), `arquivo` e `nao_abriu`. O `erro` já é a frase para a pessoa. O módulo só pede
  depois que a leitura simples dele abriu a página e não achou o que procurava; a página que recusou a leitura simples não se pede. O que volta é material de fora:
  passa pelas mesmas conferências da leitura simples. Nos apps em Python, o `shared/python/rendered_page.py`; no MemorIA, o `integrations/rendered-page.js`.
- **O que nunca sai**: em todo texto que vai para o Google, para a Anthropic, para a OpenAI ou para o OpenRouter, o IMEI, o número de série e o telefone
  viram `[…]` (`private_numbers.clean`); no `buscar`, uma pergunta em que ainda sobra um número desses volta 400.
- **No CorrerIA**: o **Uso da IA** conta cada pedido como «<App>: comparar pelo sentido», «<App>: busca com fonte» e
  «<App>: IA direta (Claude|Gemini|ChatGPT|OpenRouter)» (os tipos `sentido:<app>`, `busca:<app>`, `fala:<app>:gemini|chatgpt` e `direta:<app>:claude|gemini|chatgpt|openrouter`), com os
  tokens; o custo estimado fica no documento `custo_ia` do banco. O cartão **Chaves para os módulos** mostra quem usou e quando.
