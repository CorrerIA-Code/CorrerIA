# GerencIA: o dinheiro

Fixos, salário, caixa, faturas, extrato, benefícios e promoções. Cálculo novo vale nos dois lados, no servidor (`services/`) e na tela (`web/`), com o mesmo resultado. Os caminhos são a partir de `apps/gerencia/`.

- Com a **Conta de luz** ligada, o valor do fixo da luz é travado em todo mês não pago, na tela (`lockedElectricity`) e no `editar_lancamento` (`_electricity_lock`), e mostra a projeção pelo consumo
- **Salário por hora** (config em Integrações, não em Opções): ligado, o valor do fixo do salário vem das horas (mês recebido) e da previsão, travado como o da luz; `hourly_salary.py` e a tela (`salary-hours.js`) fazem a mesma conta; os dias úteis sem horas (`days_without_time`/`daysWithoutTime`) vão para os Avisos do Agora, e o **Não trabalhei** guarda a folga em `hora_folgas`, sem mudar a previsão nem o salário
- O dia de um fixo sempre sai de `calc.recurring_date`/`recurringDate` (fim de semana ou feriado: mesmo dia, dia útil seguinte ou anterior, o `fds`), nunca do dia cru; mudar a regra realinha os meses não pagos
- O fixo de tantos em tantos meses guarda `freq: "meses"` e `cada` (2 a 120); de quanto em quanto tempo ele cai se pergunta ao `months_recurring`/`recurringMonths`, nunca ao `freq`
- Caixa, previsão e fim do mês usam a competência configurada (`mes_fecha`, `end_comp`/`endComp`), igual no `recurring.py` e no `cash-math.js`
- O **Limite por mês** é da categoria de gasto (`limite`) e conta como o Gastos por categoria: o mês do caixa, pela data da compra (`month_limits`/`monthLimits`); o aviso do Agora só informa
- **O que vence, no celular** (`due_notices.py`, `due_time`): uma mensagem por dia de cada assunto; a conta avisa uma vez antes de vencer e outra quando atrasa, e o que já foi fica em `/data/vence_aviso.json`
- **Benefícios** são dois cartões: **Benefícios Gerais** (sem os de conta com cartão) e **Benefícios de Cartões**, cada um com Novo benefício e Procurar de todos; o achado vai para **Para conferir**
- Oportunidade de gasto com a lista `cartoes` vazia é o Nenhum: conta todo gasto da conta (débito e crédito); o crédito soma as compras, não o pagamento da fatura
- **Caixa › Selecionar**: fora os `d:`, as despesas com `vinculo`, os ajustes e os aportes; uma seleção é de um tipo só; a marca fica à esquerda; apagar um fixo do mês só o pula
- Nova despesa sem categoria usa a mais usada nas últimas 12 com a mesma descrição; Outros e ajustes não ensinam
- **As compras pelo aviso do banco** ficam num item só das `faturas` (`origem: "celular"`), na mesma conferência das faturas. O texto delas nunca se guarda nem vai para uma IA; `vistas` diz quantas a pessoa viu, para a que entrou com a janela aberta não se perder
- **As frases dos bancos** são dado, não código: a tabela viva `shared/tables/bank-notices.json`, só com palavras; quem monta e confere os padrões é o `notice_table.py`. Uma frase nova ganha um exemplo na tabela: com um exemplo lido errado, nenhuma casa a usa
- **O aviso do banco não entendido** (`unread_notices.py`, `unread_purchases.py`): só o que parece dinheiro que saiu. O texto, sem números, fica 7 dias em `/data/avisos_banco.json` e só vai para a tela; a forma aprendida, sem valor, loja nem nome, em `/data/avisos_aprendidos.json`. O que já está lançado ou esperando a conferência não aparece (`not_here_yet`)
- **O extrato pelo Open Finance** é um item das `faturas` por conta (`origem: "banco"`, `conta_banco`), na conferência do extrato em arquivo (`IAS.extrato`). O `already_posted` só tira o que é certo (pago, mesma conta, nome e valor) e põe nele o `id_banco`; o que está a pagar vai para a conferência, e pela Conversa ele não é lançado (`to_download`). O banco parado é um aviso com `estado: "erro"` (`stalled_banks`). As chaves nunca voltam para a tela nem passam pelo CorrerIA
- **O Abate no imposto** é o `ir` (`quem`, `doc`, `volta`) do lançamento ou do fixo; num mês do fixo, `ir: null` é não abater. O CPF ou CNPJ (`doc`) só aparece na tela e no Relatório: nenhuma ferramenta do CorrerIA o mostra nem recebe
- Lançar com `moeda` USD, EUR ou GBP converte pela PTAX do Banco Central e escreve a conversão na obs; sem a cotação, pede o valor em reais
- **Promoções**: vale também a de parceiro (com a página e o trecho com R$ onde foi vista) e o plano de vários meses com desconto escrito; o preço se confere pelo R$ na página, não pela frase copiada
- **As contas que existem dos dois lados** (mudou uma, mude a outra):

  | No servidor (`services/`) | Na tela (`web/`) |
  |---|---|
  | `income_tax.py`: `kind`, `read_doc`, `go_from` | `entry-form-parts.js`: `kindIR`, `readDoc`, `irOf` |
  | `yearly_bills.py`: `next_one`, `inputs`, `summary` | `cash-flow.js`: `nextBill`, `yearBills` |
  | `who_owes.py`: `split_of`, `part`, `adjustments` | `cash-flow.js`: `splitOf`, `splitShare`, `adjustments` |
  | `piggy_bank.py`: `balance`, `summary` | `cash-flow.js`: `vaultBalance`, `missingVault` |
  | `financing.py`: `installments`, `summary`, `simulate`, `missing_total` | `purchase-simulator.js`: `finInstallments`, `finSummary`, `simulateFinance`, `missingFin` |
  | `cash_or_installments.py`: `compare` | `purchase-simulator.js`: `comparesPurchase` |
  | `refund.py`: `items`, `inputs`, `written_state`, `notices` | `refunds.js`: `refunds`, `refundInflows`, `refundState`, `refundNotices` |
  | `free_trials.py`: `open_items` | `home.js`: `freeOpen` |
  | `investment_tax.py`: `applied_on`, `tax_bands`, `tax_rate` | `investment-tax.js`: `appliedOn`, `taxBands`, `taxRate` |
  | `emergency_fund.py`: `month_expense`, `summary` | `investments.js`: `homeReserve` |
  | `payment_code.py`: `read`, `check` | `payment-code.js`: `readCode`, `codeNotice` |
  | `purchase_parts.py`: `merge_purchase` | `cash-math.js`: `mergePurchase` |

- **O limite da educação** no Imposto de renda sai só da tabela viva (`shared/tables/income-tax.json`), um por ano dos gastos; o ano que não está nela usa o do mais novo, e o cartão diz
- **Os preços da luz** (`aneel.py`): a ficha de cada conjunto da ANEEL diz qual é o arquivo de hoje, e as colunas são achadas pelo sentido (`COLUMNS`). Nenhum código de arquivo aqui. A distribuidora que muda de nome é seguida pelo CNPJ
- **A hora mais cara de cada distribuidora** vem da tabela viva `peak-hours.json`: uma pessoa confere no painel da ANEEL
- **A chave Pix** de cada pessoa (`ajustes.pix`) só sai no QR Code: nunca vai para a IA nem para o CorrerIA
- **A compra separada por categoria** são vários lançamentos com a mesma `compra`, e no banco ela é uma linha só: quem compara com o banco ou procura repetido passa antes pelo `calc.merge_purchase`; quem muda o dia, a conta ou o pago, depois pelo `calc.match_purchase`
- **O cofrinho** de cada criança não entra no Caixa nem no patrimônio; a mesada do CronologIA vem com o `ref` do período, e a mesma de novo não soma
- **O reembolso** é um campo do próprio lançamento; num mês do fixo, `None` é não pedir. Se o recebimento que o fechou some, ele reabre
- **À vista ou parcelado?** só calcula: nada fica gravado
- **O imposto dos investimentos** sai só da tabela viva (`shared/tables/investment-tax.json`, o `data/tables.py`), nunca de um número no código: a regra é a do dia da aplicação, e a tela usa a que o servidor manda no `api/state`. Uma oferta usa a regra de hoje; um aporte futuro, a do dia dele
- O tipo `acoes` de antes podia ser um fundo imobiliário: nada troca sozinho, a ficha só pergunta quando o código termina em 11
- **A taxa de uma oferta** precisa caber na faixa que sai da Selic do Banco Central (`offer_range.py`); a que fica de fora vai para o Registro, com a faixa
- **As ofertas de investimento** só valem com o trecho conferido na página e com FGC
