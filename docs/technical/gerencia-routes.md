# <img src="../../apps/correria/docs/icons/route.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;As rotas do GerencIA para os outros apps

Para quem mexe no código. O GerencIA grava em `share/gerencia/integracao.json` o endereço dele na rede interna e uma chave. O CronologIA, o InventarIA, o OdisseIA e o EconomIA usam essa chave, com `Authorization: Bearer <chave>`. Desligar o **Compartilhar com os outros módulos** apaga o arquivo.

| Método | Rota | Quem usa | O que faz |
|---|---|---|---|
| GET | `/api/integracao/contas?de=AAAA-MM-DD&ate=AAAA-MM-DD` | CronologIA | as contas do período e todas as atrasadas: `{id, tipo: conta\|fixo\|fatura, descricao, valor, vencimento, pago, atrasada, categoria, conta}`, as categorias de gasto e, em `repete` e `no_mes`, o que o `/nova` aceita |
| POST | `/api/integracao/pagar` | CronologIA | `{id, valor?, data?}`: dá baixa, e um aporte soma no investimento. `data`: qualquer dia até hoje; sem ela, hoje. O `integracao.json` diz `"paga_com_data": true` |
| POST | `/api/integracao/desfazer` | CronologIA, InventarIA | `{id}`: volta para a pagar e tira o que o aporte somou. Com `compra:<número>`, apaga todas as partes de uma compra separada |
| POST | `/api/integracao/nova` | CronologIA, InventarIA | `{descricao, valor, vencimento, repete: nao\|mensal\|anual\|meses, cada?, no_mes?, categoria?}`. Com `repete: meses`, `cada` vai de 1 a 120. Com `mensal` ou `meses`, `no_mes` é `ultimo_dia` ou `ultimo_dia_util`. Com `tipo: receita` e `pago: true`, um recebimento já recebido (uma venda) |
| POST | `/api/integracao/nova`, com `partes` | InventarIA | `{compra, descricao, data, valor, conta?, cartao?, parcelas?, obs?, partes: [{categoria, valor}, …]}`: uma parte para cada categoria, todas ou nenhuma → `{id: "compra:<número>", ja, partes}`. `compra` (4 a 40 letras, números, `-` ou `_`) repetida não lança outra vez, e `ja` vem `true`. A soma das partes tem de dar o `valor`. O `integracao.json` diz `"partes": true` |
| GET | `/api/integracao/assinaturas` | OdisseIA | `{versao, assinaturas: [nome, …]}`, só os nomes das que valem neste mês |
| GET | `/api/integracao/limites` | EconomIA | `{versao, ate, limites: [{nome, gasto, limite}, …]}`, só as categorias com **Limite por mês**; `ate` é o último dia do mês do caixa |
| POST | `/api/integracao/cofrinho` | CronologIA | `{pessoa, valor, nome?, data?, ref}`: põe a mesada dos pontos no cofrinho da pessoa. `ref` repetida não entra outra vez; com `valor` 0, só abre o cofrinho. Os cofrinhos vêm no `cofrinhos` da resposta das contas |
