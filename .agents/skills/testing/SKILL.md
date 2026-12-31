---
name: testing
description: Use para criar, mudar ou consertar um teste de um app CorrerIA, quando um teste falha (no GitHub ou só no Windows), para saber quais testes rodar depois de uma mudança, para medir a cobertura, a régua das telas ou o pé das janelas, e para testar o que um app lê do outro. Diz onde mora cada tipo de teste, o comando de cada app e o que nunca fazer.
---

# Testar

## O comando

Da raiz do repositório:

```
python3 tools/test.py <app>                      # os do servidor e da tela (o mesmo que unit)
python3 tools/test.py <app> unit [filtro …]      # só estes
python3 tools/test.py <app> visual [nome …]      # os visuais, no Chromium (Playwright)
python3 tools/test.py --changed                  # os apps que mudaram desde o main
python3 tools/check.py                           # as conferências: tela, tamanho, cópias, instruções da IA
```

O `tools/test.py` põe em dia as cópias de `shared/` e as telas geradas e chama o `apps/<app>/tests/run.sh` ou o `apps/<app>/tests/e2e/run.sh`
(sozinhos, rode antes o `python3 tools/build.py <app>`). Mostre só o fim da saída (`… 2>&1 | tail -n 60`). Falhou? Guarde a saída e procure as falhas, sem ler tudo:
`… > /tmp/t.log 2>&1; grep -n -B2 -A12 "✖\|FAIL\|Error" /tmp/t.log | head -80`.

## Quando rodar

1. **Rode só o que a mudança toca**: os unitários do app e os visuais da tela mudada. O GitHub roda o resto.
2. **Num trabalho grande, de vários passos, os testes rodam uma vez, no fim**, não a cada passo. No meio, basta o programa abrir sem erro.
3. **Nunca duas baterias ao mesmo tempo**, nem de dois apps, nem de duas pessoas ou IAs: os visuais usam as mesmas portas e o
   `run.sh` fecha os servidores que sobraram.
4. Mudou um arquivo de `shared/`: rode os testes de todos os apps que o usam (o `shared/manifest.json` diz quais).
5. Mudou o que um app grava ou lê de outro: rode os testes dos dois, e os visuais que abrem os dois juntos (abaixo).
6. **Com o relógio adiantado**, no GitHub (`gh workflow run tests.yml --ref <ramo> -f apps=all -f days=31`): depois de mexer numa conta de data, e antes da virada do mês ou do ano. Falhou só
   assim? Veja primeiro se o programa erra naquele dia; se é o teste, ele passa a fazer a conta a partir de hoje.

## Regras

1. **Toda mudança e todo erro corrigido vêm com o teste.** O do erro falha antes do conserto e passa depois.
2. **A cobertura mínima é 95% em tudo**: linhas, caminhos e funções, no servidor e na
   tela, em cada app. Onde a ferramenta só mede as linhas (os apps em Python), as linhas. O comando de cada um está em
   `reference/apps.md`.
3. **Nunca o relógio de verdade** num unitário: passe a data ou use o relógio de mentira. Nos visuais, calcule o esperado a partir da
   hora. A versão esperada vem do `config.yaml`, nunca escrita no teste.
4. **Só a casa inventada**: Ana, Beto, valores e lojas inventados. Nunca um dado da casa de verdade nem o que veio num print.
5. **Nunca mude o teste só para ele passar.** Se o esperado mudou, o texto do commit diz por quê. E não pule um teste: só o que é de outro módulo
   (`APP_NAME`) ou uma condição com o motivo escrito.
6. Um teste não depende da internet: há um Home Assistant, lojas, Google e IAs de mentira (`reference/apps.md`).
7. Tela ou janela nova entra na lista da régua e na do pé (abaixo).

## Onde mora cada tipo

| Tipo | Onde |
|---|---|
| Uma função, sem servidor nem tela | `apps/<app>/tests/` (`test_*.py` ou `*.test.mjs`; no InventarIA, `tests/unit/`) |
| O servidor de verdade com um Home Assistant de mentira | no ResolvIA, no CronologIA e no InventarIA, `tests/integration/` do app; no MemorIA, `tests/*.test.mjs`; nos outros, `tests/test_*.py` |
| A tela montada sem navegador | CronologIA, `tests/ui/` |
| A tela no Chromium | `tests/e2e/` do app; CorrerIA, OdisseIA e GerencIA, também os `tests/test_screen*.py`; MemorIA, os `tests/*_check.py` |
| O que é de `shared/` | `shared/testing/python` e `shared/testing/node`: cada app roda a sua cópia |
| O site e os aplicativos | `site/tests/` e `android/tests/` |

## A régua das telas e o pé das janelas

- **A régua das telas** (`shared/testing/python/screen_ruler.py`): abre cada tela com nomes de 60 letras, em 320, 390 e 1280 px, nos dois
  temas, e reprova texto cortado, letra com menos de 4,5 de contraste, botão coberto ou com menos de 40 px para o dedo, número
  fora da barra, «R$» longe do número e erro sem botão. O teste de cada app diz as telas (`SCREEN_LIST`): a nova entra ali. O que não dá
  para consertar entra em `accepted`, com o motivo.
- **O pé** (`shared/testing/python/window_footer.py`): abre cada janela em 390, 320 e 1280 px e confere se o Salvar e a lixeira estão à vista,
  presos no fim. Janela nova entra na lista do teste do app.
- **A abertura** (`shared/testing/python/opening.py`): a logo animada antes do CSS e do app.js, parada com o reduced-motion, fora quando o app abre ou
  diz o que faltou, e de volta no Tentar de novo.
- **O leitor de tela e o Tab** (`shared/testing/python/screen_reader.py`): rodam dentro dos dois, em cada tela e janela; a nova entra sozinha. Reprova o que
  não tem nome, papel ou estado, o gráfico sem os números, o foco que se perde e, no computador, a que abre sem o cursor no campo. `SCREEN_READER=only` mede só isso, num navegador só;
  `SCREEN_READER=cursor`, só o cursor. O que um app
  ainda não consertou: `tests/screen_reader_gaps.txt`, que só encurta.
- **No Firefox e no WebKit** (o motor do Safari): `BROWSER=firefox python3 tools/test.py <app> visual <nome>`. O GitHub roda os dois em alguns visuais
  (o `BROWSERS` do `tools/ci_plan.py`); a tela que depende do navegador entra ali.
- `REGUA_FOTOS=<pasta>` e `PE_FOTOS=<pasta>` guardam a foto de cada uma.
- Um elemento novo contra a referência do mesmo papel: a régua em JavaScript do `measures.md`, na skill `ui-standards`.

## O que um app lê do outro

Mudou o `integracao.json`, o `recados.json`, uma ferramenta do CorrerIA, os pontos ou a rotina levada para a lista? Os visuais do ResolvIA, do
CronologIA e do GerencIA abrem os outros apps de verdade, na pasta `apps/` ao lado (ou nas variáveis `E2E_*`), com um Home Assistant de mentira.
Prove os casos: **o outro app aberto, fechado e abrindo depois**, e o de uma versão antiga. É aí que ficam as falhas que os testes de
cada app sozinho não veem.

## Falhou só no Windows

Antes de achar que a mudança quebrou um teste, compare com um worktree do HEAD. A lista do que só falha aqui e o que instalar numa
máquina nova: `reference/windows.md`.
