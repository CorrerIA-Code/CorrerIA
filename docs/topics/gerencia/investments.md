## <img src="../../../apps/gerencia/docs/icons/trending-up.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Investimentos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/invest.png" width="260" alt="Os investimentos"></p>

A aba **Invest** tem o **Procurar**, o **Filtros** (**De quem**: Todos, Meus ou De terceiros; **Banco**; **Ocultar bens e imóveis**; **Descontar IR**) e as seções:

- **Carteira**: a lista. **Agrupar por**: **Banco**, **De quem**, **Vencimento** ou **Nenhum**.
- **Evolução**: quanto o patrimônio subiu ou caiu em 12 meses e a projeção, no **Horizonte** de 1, 2, 5, 10 anos ou **Outro**, até 50.
- **Divisão**: por banco, de quem, tipo ou liquidez. Na liquidez, os **Vencimentos** mostram quando o dinheiro libera, **Por ano** ou **Por mês**. **Imediato** é o que tem liquidez diária, não tem vencimento ou já venceu. Tocar numa coluna mostra os investimentos dela.

Num investimento aberto:

- **Aplicar mais**: diga quanto e a data ou, em **Quanto tem agora**, o total que o banco mostra. No caixa, dá para dar baixa no aporte do mês, lançar à parte ou não lançar.
- **Transferir**: quanto (ou **Tudo**) e para qual. O caixa não muda. Se passar tudo, dá para manter o investimento zerado ou tirá-lo.
- **Ação, fundo imobiliário ou fundo com cota**: ao aplicar ou transferir, a janela também pergunta a **Quantidade que fica**. Ela já vem com a conta pela última cotação: confira no extrato e corrija, se for outra. É por essa quantidade que a próxima cotação refaz o valor.
- **Imagens guardadas**: um comprovante ou um print, sem IA. Entram no backup.

### Rendimento no padrão de mercado

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/indices.webp" width="260" alt="Os Índices de mercado"></p>

| Escolha | Exemplo | Como calcula |
|---|---|---|
| % do CDI | 110% do CDI | CDI × 110% |
| CDI + | CDI + 1,5% a.a. | (1 + CDI) × (1 + 1,5%) − 1 |
| Prefixado | 13,5% a.a. | taxa fixa |
| IPCA + | IPCA + 7% a.a. | (1 + IPCA) × (1 + 7%) − 1 |
| Selic + | Selic + 0,05% a.a. | (1 + Selic) × (1 + 0,05%) − 1 |
| Poupança | — | o rendimento do mês, que o Banco Central publica; sem ele, a [regra da lei](https://www2.camara.leg.br/legin/fed/lei/1991/lei-8177-1-marco-1991-365113-normaatualizada-pl.html), com a Selic e a TR |
| Estimado | 10% a.a. | sua estimativa (ações, FIIs, ouro); não corrige o valor sozinho |
| Sem rendimento | — | o valor fica parado |

- O valor de hoje parte do último que você informou, em dias úteis (base 252). Atualize com o saldo do banco de vez em quando: o GerencIA avisa quando passa de 2 meses.
- **Dinheiro em espécie** só pede nome e valor. O **Ouro** vem com 10% ao ano, para você trocar.
- Os índices vêm do Banco Central a cada 12 horas e ficam em **Mais › Índices e oportunidades › Índices de mercado**, onde também dá para digitar.
- As projeções usam os índices de hoje, e a previsão do caixa, os fixos, as parcelas e as médias. São estimativas, não promessas.

### Imposto de renda dos investimentos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/imposto-investimento.webp" width="260" alt="O Aplicado em e o Imposto de renda de uma LCI"></p>

**Descontar imposto de renda**, em **Invest › Filtros**, mostra a projeção já sem o imposto. A mesma alíquota vale no À vista ou parcelado, nos Financiamentos, nas Dicas e nas Oportunidades.

| Tipo | Quanto paga |
|---|---|
| CDB, Tesouro, Caixinha, Fundo e Outro | uma parte do que rendeu, menor a cada faixa de tempo |
| LCI/LCA, com CRI e CRA | depende do dia da aplicação: nada nas antigas, uma parte pequena do que rendeu nas novas |
| Ações, com ETF e BDR | uma parte do ganho na venda |
| Fundo imobiliário | uma parte do ganho na venda, maior que a das ações |
| Ouro | uma parte do ganho |
| Poupança | nada |
| Previdência | não entra na conta, porque depende do seu plano |

**Quanto é**: abra o investimento e, nele, **Imposto de renda**. A linha embaixo do campo diz a alíquota de hoje daquele tipo.

- **LCI e LCA**: abra o investimento e confira o **Aplicado em**. A data da aplicação decide o imposto, e quem aplicou antes de a lei mudar fica isento até o fim. A linha embaixo do **Imposto de renda** diz quanto a sua paga. Aplicou mais depois da mudança? Cadastre como outro investimento.
- **Fundo imobiliário**: antes, ele ficava no tipo **Ações/FII**. O que você já cadastrou continua em **Ações** até você trocar. Abra o investimento e, embaixo do código que termina em 11, toque em **Mudar o tipo**.
- **Outra alíquota**: abra **Imposto de renda** no investimento e escreva a sua. Sem um número, vale a da tabela.

### A tabela do imposto

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/tabelas.webp" width="260" alt="O cartão Tabelas"></p>

As alíquotas vêm de uma tabela, que muda quando a lei muda. O GerencIA busca a versão nova todo dia. Em **Mais › Configurações › Dados › Tabelas** ficam o dia em que ela foi conferida e a fonte, e **Atualizar agora** busca na hora. Sem internet, vale a que já está no GerencIA.

O mesmo cartão tem as outras: o limite da educação no Imposto de renda, as frases dos avisos dos bancos e as datas dos feriados.

### Aporte

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/aporte.webp" width="260" alt="O Aporte por mês"></p>

Um aporte é uma conta a pagar: o compromisso de aplicar. Em **Adicionar › Aporte**, diga o valor, o dia, de onde sai e se é **Todo mês**.

- No **Apliquei**, diga **em qual investimento** foi: o valor soma nele, e o GerencIA lembra. Passou do dia sem aplicar, ele aparece como atrasado. Voltar para **A aplicar** tira o que somou.
- O **aporte por mês** da projeção é a soma dos fixos (os de todo ano contam divididos por 12). O gráfico mostra o de cada mês. Um aporte de uma vez só não entra. Para mudar, **Mudar o aporte** ou **Outro aporte**, em **Invest › Aporte por mês**.
- Vale só para o seu dinheiro: com o filtro De terceiros, não entra na projeção.
- Pago no CronologIA ou pelo CorrerIA, também soma no investimento.

### Reserva

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/reserva.webp" width="260" alt="A Reserva"></p>

Em **Invest › Reserva**, quantos meses você vive com o que dá para sacar na hora, se a renda parar. Aparece quando há um investimento seu e os gastos de um mês inteiro.

- **O que conta**: os seus investimentos com liquidez diária. Ações, fundos imobiliários, ouro, bens e o que é de outra pessoa ficam de fora.
- **Gasto por mês**: o do meio dos últimos 6 meses fechados, com o que vence de vez em quando dividido pelos meses. Os aportes não contam.
- **Mudar a meta**: 3, 6 ou 12 meses, ou outro número, até 60.

### Financiamentos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/financiamentos.webp" width="260" alt="Os Financiamentos"></p>

Ligue em **Mais › Configurações › Opções › Investimentos › Financiamentos**. A tela **Mais › Financiamentos** mostra quanto falta para quitar a casa, o carro ou o empréstimo, e o **Patrimônio** desconta esse valor.

- **Novo financiamento**: o valor, os juros (a taxa efetiva do contrato), as parcelas, a data da primeira e se elas são **Todas iguais** (Price) ou **Vão diminuindo** (SAC). A parcela com vencimento antes de hoje conta como paga.
- **Antecipar quanto?**: R$ 1.000, R$ 5.000, R$ 10.000, **Quitar** ou **Outro**, para **Cortar parcelas** ou **Baixar a parcela**. A resposta traz os juros que você deixa de pagar e quanto o mesmo dinheiro renderia investido, no seu investimento de liquidez diária que mais rende; sem nenhum, a 100% do CDI.
- **Já antecipei** anota um valor que você já pagou ao banco. **Acertar pelo banco** ajusta quanto falta e quantas parcelas. Nada é pago nem lançado no Caixa por aqui.
- O número oficial é o do banco: seguros, taxas e correção ficam fora desta conta.

### Cotações da B3

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/b3.webp" width="260" alt="O cartão Cotações da B3"></p>

Para ações, fundos imobiliários, ETFs e BDRs. No investimento do tipo **Ações** ou **Fundo imobiliário**, preencha o **Código na bolsa** (como PETR4) e a **Quantidade**: o valor passa a ser a quantidade vezes a cotação. Cada papel é um investimento.

Crie uma conta grátis na [brapi](https://brapi.dev), copie a chave e cole em **Mais › Configurações › Integrações › Cotações da B3 › Salvar e testar**. O GerencIA busca de 6 em 6 horas nos dias de semana. Cada código gasta uma consulta, e o cartão mostra quantas o seu plano ainda tem. Se elas não derem até a cota voltar, ele busca mais devagar, um tanto de cada vez, sempre os de valor mais antigo. **O dia de cada valor**, no cartão, diz de quando é cada um. **Atualizar agora** busca na hora. A chave fica só no seu Home Assistant. As cotações têm atraso: servem para acompanhar, não para negociar.

### Cota dos fundos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/funds.webp" width="260" alt="O cartão Cota dos fundos"></p>

Um fundo de investimento fica com o valor de hoje sem você digitar: a quantidade de cotas vezes a cota que a [CVM](https://dados.cvm.gov.br/dataset/fi-doc-inf_diario) publica. É grátis e sem chave. Vem desligado.

1. Ligue **Acompanhar a cota** em **Mais › Configurações › Integrações › Cota dos fundos**. Só quem administra liga e desliga.
2. Abra ou crie um investimento do tipo **Fundo**. Em **Fundo na CVM**, procure pelo nome ou pelo CNPJ, como no extrato, e toque no seu.
3. Preencha **Quantas cotas** e salve.

- A cota chega com alguns dias de atraso. O investimento mostra o dia dela («valor de 24/12»), e dali até hoje conta o **Rendimento** que você escolheu.
- O GerencIA busca uma vez por dia, depois das 7h. **Atualizar agora** busca na hora.
- Se o fundo tem subclasses, elas aparecem na procura com o nome delas: escolha a sua.
- Comprou? Use **Aplicar mais** e confira quantas cotas ficam. Resgatou? Mude **Quantas cotas**: a próxima cota refaz o valor. O come-cotas também muda a quantidade.
- Quando a cota de um fundo para de chegar por mais de 7 dias úteis, o cartão e o investimento avisam, com o link para ver o fundo na CVM.
- Ficam de fora os fundos imobiliários (veja **Cotações da B3**), os FIDC e os fundos de participações, que não têm cota diária na CVM.
- O GerencIA baixa a lista de fundos e o arquivo do mês, os mesmos para todo mundo: os seus fundos e valores não saem da casa.
- Pela Conversa, com o CorrerIA: «procura o fundo tal», «tenho 120,5 cotas do fundo tal».

### Bens no InventarIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/bens.webp" width="260" alt="O cartão Bens no InventarIA"></p>

Os itens e os bens do InventarIA entram no patrimônio. **Somar os bens** se desliga em **Mais › Configurações › Integrações › Bens no InventarIA**. O valor muda só lá.

- Cada categoria **perde** ou **valoriza** uma % por ano, desde a data em que o valor mudou: veículos 15%, eletrônicos 20%, móveis 10%, cozinha 10%, decoração 5%, roupas 25%. Imóveis mantêm. Mude em **Mais › Configurações › Opções › Valor dos bens por ano**. Uma categoria nova começa em 10%. As mesmas taxas vão para o **Valor de hoje** do InventarIA.
- **Bens da casa**, no Resumo, abre os valores por categoria e por cômodo e quanto valem em 1, 5 e 10 anos.
- **Bens de terceiros, ou seus sem o InventarIA**: em **Adicionar › Investimento**, tipo **Bens**, com nome, valor e categoria. Os de terceiros não entram no seu patrimônio. **Separar o valor por categoria** divide o total.
- **Com o InventarIA fechado**, valem os da última leitura, e a tela diz de que dia são. Eles são lidos a cada 10 minutos ou no **Atualizar do InventarIA**.
