# <img src="../docs/icons/clipboard-check.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;Testes do ResolvIA

Três camadas, todas rodando a cada push no GitHub (aba Actions):

| Camada | Onde | Como rodar | O que confere |
|---|---|---|---|
| Unitários | `tests/*.test.mjs` | `npm run test:unit` | cada parte do servidor (`rootfs/app`) e as partes puras da tela, sem Home Assistant |
| Integração | `tests/integration/*.test.mjs` | `npm run test:integration` | o servidor de verdade contra o Home Assistant simulado (`dev/fake-ha.mjs`), pelo WebSocket e pelo HTTP: listas, pontos, cômodos e equipamentos (com um InventarIA simulado), IA, Falar, exportar e restaurar, as ferramentas do CorrerIA, segurança |
| Visuais | `tests/e2e/*.py` | `tests/e2e/run.sh` | as telas no Chromium (Playwright): clica, digita, confere o que aparece e grava capturas de tela |

Os visuais cobrem: itens (adicionar, colar várias linhas, editar, prazo e horário: **Outra data** no mês do app e **Outro horário** na caixa do app, sem janela do celular, concluir, Desfazer, apagar, reordenar, mover, Limpar concluídos: `rv_items`), o que cada tipo de lista permite (`rv_features`), Buscar (`rv_search`), Buscar › Selecionar e Alterar em lote (`rv_bulk`), Prazos (`rv_due`), o menu Mais, suas telas e Configurações em 320 px, 390 px e computador, claro e escuro (`rv_menu`), Mais › Gráficos (`rv_charts`), Mais › Listas (`rv_lists`), as listas ocultas no fim, recolhidas em Inativas, em Mais › Listas e na aba Listas (`rv_inactive`), Integrações › CorrerIA (`rv_correria`), queda e volta da conexão (`rv_reconnect`), o que se anota e se marca sem conexão (`rv_queue`), salvar com o servidor parado e em dois celulares (`rv_save`), o Catálogo, uma lista e Tarefas no mesmo jeito (`rv_screens`), as medidas, as cores e os nomes em 320, 360, 390, 1000 e 1280 px (`rv_measures`), repetição (`rv_e2e`, `rv_repeat`), e cada recurso nos demais `rv_*.py` (dados, IA, Falar, pontos, cômodos, sugestões, computador, aparência). Os scripts novos leem as portas de `E2E_HA_PORT` e `E2E_APP_PORT` (padrão 8123 e 8099).

`tests/run.sh` (ou `npm test`) roda as duas primeiras (só Node 24, sem instalar nada; uns 30 segundos); `tests/run.sh tests/store.test.mjs` roda só um arquivo. `tests/version.test.mjs` confere que a versão está escrita só no `config.yaml` e que o build a levou ao servidor (`helpers/version.js`), à tela e à prévia. Os visuais precisam de `python3` e `pip install playwright && playwright install chromium`, e dos outros apps da família ao lado deste (`../cronologia`, `../inventaria`, `../gerencia`) ou nas variáveis `E2E_*`; um teste que precisa de um app que não está lá é pulado. As capturas ficam em `$E2E_TMP/shots`: sem `E2E_TMP`, numa pasta nova (`mktemp -d`) que sai quando tudo passa e fica, com o caminho no fim da saída, quando algo falha. Os testes não deixam nada na pasta temporária do sistema: as pastas deles saem no fim, também com falha (o `tmpDir` do `tests/_helpers.mjs`).

Um clique ou uma leitura que não acha o que procura desiste em 8 s (o `set_default_timeout(8000)` de cada página ou contexto; o padrão do Playwright é 30 s); um download espera até 30 s, com o motivo ao lado. No GitHub, os visuais rodam em 4 máquinas ao mesmo tempo: `E2E_PARTE=k E2E_PARTES=n tests/e2e/run.sh` roda um script a cada n, a partir do k-ésimo.

`npm run test:coverage` mostra quanto do código os testes percorrem.

Quem abre este módulo (2.196.0): as regras em `tests/access.test.mjs` e o cartão em `tests/access-screen.test.mjs` (iguais nos três apps em Node), o servidor em `tests/integration/access.test.mjs` e o visual em `rv_access` (também o `/tarefa/<id>`).

«Como faço para…?» (2.197.0): a busca no manual em `tests/manual.test.mjs` e o Abrir em `tests/open-path.test.mjs` (iguais nos três apps em Node), a Conversa em `tests/chat.test.mjs` e `tests/how-to-use.test.mjs`, e o visual em `rv_how_to_use`, que abre todo caminho escrito no manual.

`tests/site-apps.test.mjs` (2.198.0, igual nos três apps em Node): a lista de apps do site do CorrerIA, com a página do site em volta e sem ela.

O banco SQLite (2.201.0): `tests/database.test.mjs` (o `shared/database.js`, o mesmo nos apps em Node: a primeira abertura, gravar, ler, o banco estragado, o que sumiu, a cópia do dia e o programa morto em cada passo), `tests/resolvia-database.test.mjs` (as tabelas e as visões daqui e o Baixar banco de dados) e o visual em `rv_database` (a linha do Exportar e o cartão de quando os dados não passaram).

## <img src="../docs/icons/wrench.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Peças que ajudam

- O que o app guardou: `kept(dir, doc)` do `tests/_helpers.mjs`, `stack.guardado(doc)` do `tests/integration/_harness.mjs` e `kept(DATA)` do `tests/e2e/database_lib.py` leem o banco de fora; `stashes(dir, doc, dados)` põe um documento, com o app fechado. Um `resolvia.json` posto na pasta antes de o app abrir também vale: ele passa para o banco.
- `tests/_lit.mjs`: deixa testar no Node os mixins da tela (Lit) sem navegador. Importe antes do módulo da tela; `text(view)` lê o que a pessoa veria, `click(view, "rótulo")` e `fire(view, rótulo, "change", ev)` rodam o que o botão faz, e `hostOf(Mixin)` dá um painel de mentira (toasts, janelas, preferências salvas) com `fakeHass({tipo: resposta})`.
- `tests/_house.mjs`: a casa da Ana e do Beto com as janelas de uma lista (Personalizar, Nova lista, Selecionar, Mover e Alterar) e um servidor de mentira que guarda o que a tela manda. `openHouse()` dá o painel, `p.window` é a janela aberta, `p.saved` o que ficou guardado, e `p.recusa = noNetwork("add_item")` derruba um pedido.
- `tests/_server.mjs`: o servidor de verdade na memória do teste, sem porta e com um Home Assistant que o teste responde (`await openServer()`): `s.list(id, nome, o que ela aceita, tarefas)` põe uma lista, `s.tool("resumo")` chama uma ferramenta do CorrerIA, `s.screen()` abre uma tela, `s.web("/relatorio")` faz um pedido HTTP, e `s.sent` guarda tudo o que foi pedido ao Home Assistant. Abre em menos de meio segundo.
- `FAKE_FAIL=get_config,todo/item/subscribe` no `dev/fake-ha.mjs`: esses comandos do Home Assistant respondem com erro (ver `tests/integration/resilience.test.mjs`).

O que a tela tem igual nos três apps em Lit é testado uma vez, em `shared/testing/node/` (a cópia vem para `tests/`): a câmera e as fotos (`camera`), o Falar (`falar`), os cartões da IA (`ia-cartoes`), a aba Dados (`dados-tela`), a moldura (`moldura`), o Voltar do celular (`navegacao`), os cartões e os campos que fecham (`dobras`), a ligação com o servidor (`ligacao`), a mudança de repositório (`mudanca`), os backups e as Versões anteriores (`arquivos-de-copia`) e o nome colado na borda do botão (`semcorte-borda`). Os que montam a tela usam o `tests/_screen.mjs`: `with_(Mixin)` dá uma tela com o servidor respondendo pelo nome do pedido, e `pedidos` diz o que foi mandado a ele.

Um teste que lê o código como texto importa o `readFileSync` (e o `readdirSync`) do `tests/_source.mjs`, e não do `node:fs`: ele junta, pela lista do `tests/_source.json`, os arquivos de uma tela ou de um servidor dividido por assunto. Ao dividir um arquivo ou levar uma parte para o `shared/`, atualize essa lista.
