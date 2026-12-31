# GerencIA

As finanças da casa: o caixa (recebimentos, despesas, fixos, cartões e faturas), os investimentos com projeção, o patrimônio, os bens do
InventarIA e a leitura por IA (fatura, print, foto, mensagem ou fala).

> Os caminhos são a partir de `apps/gerencia/`; `shared/`, `site/`, `android/`, `tools/build.py`, `tools/test.py` e
> `tools/check.py` ficam na raiz. O que vale para os 8 apps (publicar, testar, a tela, os textos, os segredos) está no `AGENTS.md` da raiz e nas
> skills: aqui, só o que é deste. O que há em cada arquivo: `python3 tools/code_map.py gerencia`, na raiz.

## Como é feito

- **O servidor** é Python, só com a biblioteca padrão: `app/server.py` recebe os pedidos, e cada assunto tem o seu arquivo nas pastas do `app/`.
- **A tela** é em Lit, no DOM comum (`` html`…` `` e `desenhar`; o jeito e as armadilhas: `docs/technical/screens-lit.md`, na raiz), em partes por assunto na `web/`
  (`core`, `api`, `helpers`, `components`, `screens`, `styles`). O `web/main.js` traz todas as partes de JavaScript, e elas rodam na ordem dele: uma nova entra lá. O
  `tools/build.py` junta tudo em `app/www/` (o CSS, pelo `web/order.json`): não edite os gerados. As ações vão por `data-a`; as janelas de baixo, com `openSheet`,
  `renderSheet` e `closeSheet`; a gravação, com `persist`.
- **O que a tela ganha depois de desenhada** (o ícone e o escolhido no título de um campo, o campo que fecha) sai no `clearDecorations` antes da pintura seguinte e
  volta depois dela: uma decoração nova entra nos dois.
- **Cálculo novo vale nos dois lados**, com o mesmo resultado: o servidor (o arquivo do assunto em `services/`; o `calc.py` junta as contas que os outros chamam) e a tela (`web/helpers/cash-math.js` e a tela
  do assunto).
- **Os dados** ficam no banco `/data/gerencia.db`, só por `load()`/`save()` e pelo `DATABASE`. Uma lista nova entra no `ALL_LISTS` e ganha a tabela dela.
  O PUT com revisão velha recebe 409, e a tela refaz a mudança campo a campo (`mergeDatum`).
- **Quem abre**: nasce só para quem administra, porque são as finanças da casa. É conferido a cada pedido (`is_released()`, do
  `shared/python/http_app.py`). **Uma rota nova da tela passa pelo `is_allowed()`, sem exceção.**
- **A versão fica em três lugares** (`config.yaml`, `app/settings.py` e `web/core/constants.js`), porque cada um é lido sozinho: quem escreve é o
  `python3 tools/bump_version.py patch` (ou `minor`), e o `tests/test_version.py` confere.

## Rodar no computador

```
cd app
GERENCIA_DEV=1 GERENCIA_IA_MOCK=1 GERENCIA_DATA=/tmp/g/data GERENCIA_SHARE=/tmp/g/share GERENCIA_MEDIA=/tmp/g/media python3 server.py
```

Abra `http://localhost:8099`; em **Carregar exemplo** aparecem dados inventados. A prévia sem servidor sai em `preview/`
(`tools/build_preview.py`). As capturas do README: `tools/readme_shots.py`.

## O que mais escapa aqui

- **Só valores inventados** em teste, exemplo e captura: nunca um nome, banco, investimento ou valor da casa.
- **As chaves e as contas da casa**: gravar, trocar, ligar e apagar é só de quem administra (`refused("chaves")`). As senhas dos PDFs e a chave da
  brapi ficam em arquivos próprios (600), fora do banco e das exportações.
- **O código do boleto** fica só no lançamento e nunca vai para uma IA.
- **O valor da luz e o kWh** têm um lugar só, a Conta de luz: o fixo da luz é travado, e o CorrerIA e o InventarIA leem daqui.
- **O dia de um fixo** sai sempre de `calc.recurring_date`/`recurringDate`; o mês, da competência configurada (`mes_fecha`).
- **Casa nova começa no básico** (`new_home()`); a casa antiga fica como estava.
- **O número em vermelho do Agora** é o que pede uma ação da pessoa, e sai da mesma conta dos cartões.
- Uma janela aberta de dentro de outra volta para ela no Voltar, no X e no Cancelar (`openSheet(..., sobre)`).

## Vai mexer em quê → leia isto

| Em | Leia |
|---|---|
| Uma tela, uma janela, o Agora, os Gráficos, o Relatório | `docs/rules/ui.md` |
| Fixos, salário, caixa, limite, faturas, extrato, imposto, benefícios, promoções | `docs/rules/finance.md` |
| CronologIA, InventarIA, EconomIA, OdisseIA, CorrerIA, o Home Assistant | `docs/rules/integrations.md` |
| O formato dos dados, as chaves, as Versões, o Começar do zero | `docs/rules/data.md` |
| Onde fica cada coisa | `docs/technical/structure.md`, na raiz, e o `python3 tools/code_map.py gerencia [palavra]` |
| Os testes | `tests/README.md` e a skill `testing` |
