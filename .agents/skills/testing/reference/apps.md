# Os testes de cada app

A lista do que cada teste cobre está no `apps/<app>/tests/README.md`. Aqui, só o que muda de um app para o outro. Os comandos são a partir
de `apps/<app>/`.

| App | O que há de próprio |
|---|---|
| **ResolvIA** | `tests/run.sh` roda os unitários e a integração (uns 30 s). `tests/e2e/run.sh rv_xxx …` precisa do CronologIA, do InventarIA e do GerencIA ao lado, em `apps/` (ou nas variáveis `E2E_*`). Portas 8099, 8123 e 8097; os scripts mais novos leem `E2E_APP_PORT` e `E2E_HA_PORT` |
| **CronologIA** | `tests/run.sh [unit\|ui\|integration\|coverage]` (cerca de um minuto). `tests/e2e/run.sh cr_xxx …` precisa do ResolvIA, do InventarIA e do GerencIA ao lado; as mesmas portas. A ordem das rotinas depende da hora: calcule o esperado |
| **MemorIA** | `tests/run.sh`; a cobertura, `tests/run.sh --cobertura`. As conferências da tela rodam na prévia: monte antes (`tools/build.py memoria`) e rode `tests/e2e/run.sh archive more` (os `tests/<nome>_check.py`). Mudou algo do servidor? Imite no `frontend/preview/mock-api.js` |
| **GerencIA** | `tests/run.sh [test_calc.py]`; `tests/e2e/run.sh main_flow goods_e2e`. A cobertura do servidor: `python3 tools/coverage.py gerencia`, da raiz (mostra também as linhas que faltam); a da tela: `python3 tools/screen_coverage.py`. O teste de tela vai no `tests/test_screen_<área>.py`; o visual, com as verificações do `_checks.py`. Usa as portas 8099 e 8098 (o InventarIA ao lado) |
| **InventarIA** | `tests/run.sh [unit\|integration]` (uns 40 s); `E2E_JOBS=4 tests/e2e/run.sh e2e_items e2e_screens` roda quatro de cada vez, em portas livres. A cobertura do servidor: `python3 tools/coverage.py inventaria`, da raiz; a da tela: `python3 tools/screen_coverage.py [e2e_items …]`. Tela ou janela nova entra no `tests/e2e/e2e_screens.py`. O dia de hoje é fixo (`INV_HOJE`). Mudou `/api/integracao/*`: rode também os visuais `goods_e2e goods_charts inventory_categories` do GerencIA e o `tests/run.sh` do ResolvIA |
| **EconomIA** | `tests/run.sh`; `tests/e2e/run.sh ec_list …`. A cobertura do servidor: `tests/run.sh --cobertura` (97% no GitHub); a da tela: `python3 tools/screen_coverage.py [ec_list …]`. As lojas de mentira e o servidor numa pasta passageira estão no `tests/support.py`; o Home Assistant de mentira, no `tests/fake_ha.py`. `python3 tools/build_page.py --conferir` diz se a página está em dia |
| **OdisseIA** | `tests/run.sh` roda o servidor e a tela; `tests/run.sh --cobertura`; `tests/e2e/run.sh central_e2e`. O TMDB e o IGDB de mentira estão no `tests/support.py`; as lojas, no `tests/fake_stores.py` |
| **CorrerIA** | `tests/run.sh` roda o servidor e a tela (o https precisa do `openssl`); só a tela: `tests/e2e/run.sh test_sobre …`; `tests/run.sh --cobertura`. Sem o `DEV`, o teste chama o painel pelo `via_panel(S)` do `tests/base.py`. As 30 perguntas da IA de verdade ficam em `tests/llm/` e só rodam à mão |

As variáveis que trocam os serviços de fora por falsos estão no `AGENTS.md` ou no `tests/README.md` de cada app.
