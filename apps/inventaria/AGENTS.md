# InventarIA

O inventário da casa: cômodos (com zonas), itens com fotos, valores e categorias, bens, consumíveis, vendas, relatório em PDF, leitura de fotos
por IA, fotos da internet, novidades dos produtos, Conversar e Falar.

> Os caminhos são a partir de `apps/inventaria/`; `shared/`, `site/`, `android/`, `tools/build.py`, `tools/test.py` e
> `tools/check.py` ficam na raiz. O que vale para os 8 apps (publicar, testar, a tela, os textos, os segredos) está no `AGENTS.md` da raiz e nas
> skills: aqui, só o que é deste. O que há em cada arquivo: `python3 tools/code_map.py inventaria`, na raiz.

## Como é feito

- **O servidor** é Python, só com a biblioteca padrão (`python:3.15-alpine`): `app/server.py` só liga; as rotas ficam em `app/routes/`, as regras em
  `app/services/` e o que se guarda em `app/data/`.
- **A tela** é em Lit, no DOM comum (`` html`…` `` e `desenhar`; o jeito e as armadilhas: `docs/technical/screens-lit.md`, na raiz), em partes por assunto na `web/`
  (`core`, `api`, `helpers`, `components`, `screens`, `styles`). O `tools/build.py` junta tudo em `app/web/`, a partir do `web/main.js` e, no CSS, do `web/order.json`: não
  edite os gerados. A prévia usa a mesma tela: se a mudança depende do servidor, imite em `preview/preview.js`.
- **Os dados** ficam no banco `/data/inventaria.db` (`shared/python/database.py`) e as fotos em JPG. Um arquivo novo de dados da casa entra no `DOCS` e no `OF_BANK`.
- **Quem abre**: nasce só para quem administra, porque o inventário tem os valores da casa. É conferido a cada pedido (`is_released()`, chamado no
  `dispatch`). O caminho para outro app passa pelo `whose_opener`.

## Os dados da casa nunca saem dela

- O inventário de verdade (itens, valores, fotos, cômodos) nunca entra no repositório: nem em teste, exemplo, captura ou commit. Use a casa inventada
  (`tests/fixtures/home`, `tools/demo.py`), e a pasta `seed/` fica vazia.
- **Nunca guarde IMEI, número de série ou telefone.** Quem tira é o `remove_ids` (`helpers/text_inventaria.py`), no `build_item` e no `update_item`; uma entrada nova de
  texto (rota, ferramenta, resposta da IA) passa por ele, com um teste no `test_u_no_serial_numbers`.
- **O valor que a pessoa informou é dela**: nada (script, migração, IA) muda um valor gravado sem ela pedir.
- Antes de cada push, o diff conferido: nomes, valores e números que não sejam da casa de teste.

## Rodar no computador

```
dev/run.sh              # http://127.0.0.1:8099, casa de teste, IA simulada
dev/run.sh --vazio      # como numa instalação nova
dev/run.sh --limpar     # volta ao começo
```

À mão: `cd app` e `INV_DEV=1 INV_DATA=/tmp/i/data INV_SEED=../tests/fixtures/home INV_WEB=./web INV_SHARE=/tmp/i/share INV_MEDIA=/tmp/i/media INV_AI_MOCK=1
python3 server.py`. `INV_PORT` muda a porta; `INV_URL_INTERNA` é o endereço que os outros apps usam. Para os testes:

| Variável | O que troca |
|---|---|
| `INV_HA_API`, `INV_HA_WS`, `SUPERVISOR_TOKEN` | outro Home Assistant (o `tests/fake_ha.py`) |
| `INV_MOCK_SEARCH`, `INV_MOCK_NEWS` | um JSON com a resposta da busca na internet e das novidades |
| `INV_WEB_ALLOW_LOCAL=1` | deixa baixar fotos de 127.0.0.1 |
| `INV_ALLOW` | libera endereços fora do Ingress |
| `INV_HOJE` (AAAA-MM-DD) | o «hoje» das novidades (os testes usam 2026-11-04, para os exemplos não envelhecerem) |
| `INV_NEWS_TICK` (segundos; 1800 de início) | de quanto em quanto tempo o servidor olha se está na hora de conferir as novidades |

A prévia: `tools/build_preview.py`. As capturas do README: `tools/readme_shots.py`. O ícone e a marca: `tools/make_logo.py`.

## O que mais escapa aqui

- **O módulo é `inventaria`; o identificador dele, gravado nas casas, é `inventario`**: o `slug`, `share/inventario`, o `X-App`, as ferramentas da
  IA (`inventario_buscar_itens`), o `inventario.json`. Quem liga um ao outro é o `tools/modules.py` e, no site, o `addresses.js`.
- **São três tipos, cada um com a sua chave**: itens da casa, bens e consumíveis. O que é de um tipo desligado some de tudo.
- **O número de um item (SAL-003) nunca volta**, nem depois de apagado. O endereço da etiqueta (`/comodo/<id>`) está impresso e colado: não muda nunca.
- **Toda chamada que gera texto por IA passa pelo `ai_generate`**, o único `ai_task.generate_data` do servidor.
- **As chaves da casa**: gravar, trocar ou apagar é só de quem administra (`touches_key`).
- **O que depende de outro app diz por quê** quando ele não compartilha; nunca some calado.
- Mudou as rotas `/api/integracao/*`? O GerencIA, o ResolvIA, o CronologIA e o EconomIA leem daqui: rode os testes deles (a skill `testing`).
- Tela ou janela nova entra em `tests/e2e/e2e_screens.py`; janela nova, também no `DIALOGS` do `e2e_window_footer.py`.

## Vai mexer em quê → leia isto

| Em | Leia |
|---|---|
| Uma tela, uma janela, o Agora, os Gráficos, o Relatório | `docs/rules/ui.md` |
| Item, bem, consumível, venda, garantia, devolver, novidades, manual, recall, aparelhos, luz | `docs/rules/items.md` |
| ResolvIA, CronologIA, GerencIA, EconomIA, MemorIA, CorrerIA, a Central, os avisos | `docs/rules/integrations.md` |
| O banco, os Anexos, os Apagados, as chaves, os dados de verdade | `docs/rules/data.md` |
| Onde fica cada coisa | `docs/technical/structure.md`, na raiz, e o `python3 tools/code_map.py inventaria [palavra]` |
| Os testes | `tests/README.md` e a skill `testing` |
