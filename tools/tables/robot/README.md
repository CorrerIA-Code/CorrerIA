# O robô das tabelas

As tabelas que mudam por fora ficam em `tables/`, neste repositório, e cada casa baixa uma cópia por dia. O robô lê os preços das
IAs todo dia e as outras páginas toda quarta. À mão, em **Actions › CorrerIA - Tables › Run workflow**, lê tudo.

| Tabela | O que o robô faz |
|---|---|
| `ai-prices.json` | lê as páginas de preço da Anthropic, do Google e da OpenAI, confere e faz o commit sozinho, todo dia |
| `airports.json` | na quarta, a cidade de cada aeroporto com voo comercial, da lista aberta do OurAirports |
| `holidays.json` | na quarta, compara com a BrasilAPI os feriados deste ano e dos dois que vêm, e abre uma issue quando uma data não bate |
| `popular-pharmacy.json` | acha o PDF mais novo do Ministério da Saúde, lê, confere e faz o commit sozinho |
| `vaccines.json`, `investment-tax.json`, `income-tax.json`, `medicine-icms.json`, `allergens.json` | só vigia: quando a página oficial muda, abre uma issue com o que mudou e onde olhar, uma por mudança |
| `service-addresses.json` | os endereços dos serviços: corrige-se à mão quando um muda |
| `bank-notices.json` | nada: nenhuma página traz as frases dos avisos dos bancos. Corrige-se à mão, com um exemplo novo em `exemplos` |

**Uma lista nova da Farmácia Popular só entra** se a tabela do PDF foi entendida inteira, com pelo menos 25 remédios, e se não some nem entra mais de um terço dos
códigos ou dos remédios. Senão, fica a de antes, e uma issue diz o motivo.

**Os preços das IAs** valem por página: a que não foi entendida inteira não troca nada daquela empresa e abre uma issue. O mesmo quando um preço muda mais de 20 vezes
de um dia para o outro. O modelo que sumiu da página fica com o último preço, e o preço com dia marcado entra com o `desde` dele. O resumo de cada rodada lista as
diferenças para o models.dev, só para conferir. A empresa sem leitura há mais de 7 dias usa o models.dev nas casas.

**O ICMS fica só na vigia.** Nenhuma fonte oficial junta a alíquota dos remédios de cada estado. As tabelas públicas trazem a alíquota geral, que
em alguns estados não é a dos remédios (no Distrito Federal, 20% nelas e 17% na nossa), e em dezembro de 2026 discordavam entre si sobre Alagoas (19% e 21,5%; a
nossa diz 20,5%). O robô vigia as colunas da planilha da Anvisa e a tabela geral do Brasil Indicadores; quem decide é a lei do estado.

## Corrigir uma tabela à mão

Mude o `data` e ponha o dia de hoje em `updated`: as casas só trocam por uma de dia mais novo. O módulo confere a tabela inteira e recusa a que tem erro.

## Os arquivos

- `robot/update.py` lê a internet e escreve em `tables/`; `robot/issues.py` abre as issues. `python3 robot/update.py --tables tables` só lê e diz o que faria.
- `tables/watch.json` guarda a impressão digital de cada página, e `tables/watch/`, o texto dela, para a issue dizer o que mudou. A primeira rodada só guarda.
- Em janeiro, quando a Receita publica a página do ano, o endereço dela troca em `PAGES`, no `robot/watch.py`, e o ano novo entra no `income-tax.json`.
- Uma página que não abriu deixa a rodada em vermelho; as outras seguem.
- A fonte dos programas e os testes deles ficam no repositório CorrerIA, em `tools/tables/robot/` e `shared/tests/test_tables_robot.py`: mude lá e copie para cá o
  `tables.yml` (em `.github/workflows/`) e o resto (em `robot/`).
