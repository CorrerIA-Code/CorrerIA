## <img src="../../../apps/gerencia/docs/icons/zap.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Conta de luz pelo consumo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/luz.webp" width="260" alt="A Conta de luz"></p>

Em **Mais › Configurações › Integrações › Conta de luz**, o GerencIA liga um fixo, a sua conta de luz, a um medidor de energia do Home Assistant, em kWh. Escolha o fixo, o medidor, o **Preço do kWh** e, se quiser, o **A mais (%)**, para o que o medidor não vê. A conta: kWh do mês × preço × (1 + o percentual).

- O cartão mostra **Até hoje** e a **Projeção do mês**. O fixo fica com a projeção até ser pago. O valor fica travado, com o cadeado: marque como **Pago** para pôr o que veio na conta.
- **Buscar o preço com IA**: escreva a cidade ou a distribuidora. Confira com a sua conta (o total dividido pelos kWh). **Buscar o preço a cada** repete sozinho: **Nunca** (de início), 7, 15, 30 dias ou **Outro**, até 365. **Avisar no celular** diz quando o preço muda.
- A **bandeira do mês** vem da ANEEL, com o que ela soma a cada 100 kWh.
- O InventarIA usa esse preço no **Gasto de luz**, e o CorrerIA, para mostrar a energia em reais.

### A luz por horário compensa?

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/luz-horario.webp" width="260" alt="A luz por horário"></p>

Na **tarifa branca**, a luz custa mais por algumas horas seguidas dos dias úteis, no começo da noite, tem um preço do meio pouco antes e pouco depois, e é mais barata no resto, no fim de semana e no feriado. De quando a quando, a **Hora mais cara** do cartão mostra.

Ligue **Comparar com a luz por horário** no cartão e escolha a **Distribuidora**. A **Hora mais cara** já vem da lista da ANEEL: confira na sua conta e, se for outra, escolha a certa. A sua sempre vale por cima da lista. O GerencIA refaz os últimos 3 meses inteiros e mostra quanto você pagaria em cada tarifa. Até 2% de diferença, dá quase na mesma.

- Precisa do medidor geral, do preço do kWh e de pelo menos um mês inteiro guardado no Home Assistant.
- É uma estimativa: o preço oficial vem sem os impostos. Com placa solar, olhe com cuidado: a compensação não entra na conta.
- Para mudar de tarifa, peça à distribuidora. O prazo quem diz é ela, e dá para voltar. Quem tem a tarifa social não pode ter a branca.
- A hora de cada distribuidora vem da tabela **Hora mais cara da luz**, que o GerencIA busca todo dia. O cartão diz o dia em que a lista foi lida, e **Mais › Configurações › Dados › Tabelas** tem a fonte e o **Atualizar agora**.
- A hora pode mudar junto com a tarifa. Quando a da sua distribuidora muda, um aviso no **Agora** leva ao cartão. Confira na conta de luz e toque em **Já conferi**, ou escolha a hora nova.
- Se a sua distribuidora muda de nome, ela continua escolhida, com a mesma hora mais cara. Uma distribuidora nova entra na lista com o nome que a ANEEL usa.
- O GerencIA pergunta à ANEEL só o nome ou o CNPJ da distribuidora.

## <img src="../../../apps/gerencia/docs/icons/hourglass.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Salário por hora

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/salario-hora.webp" width="260" alt="O Salário por hora"></p>

Para quem recebe pelas horas trabalhadas. Em **Mais › Configurações › Integrações › Salário por hora**, ligue **Atualizar o fixo pelas horas** e escolha o **Fixo (o salário)**, o **Valor da hora** e a **Estimativa** de horas do mês (160 de início). As horas de um mês viram o salário do mês seguinte.

- **Lançar horas**, no cartão **Horas** do Agora: as horas do dia (8, 7,5 ou 7:30) ou o **Início**, o **Fim** e a **Pausa** (30 min, 1 h, 1h30 ou **Outro**). **Ver horas** lista cada mês; um toque muda ou apaga.
- **Dias sem horas**: o dia útil sem nenhuma hora aparece nos Avisos, com **Lançar** e **Não trabalhei**, que tira o dia da conta. Ficam de fora os dias antes da sua primeira hora e o mês com mais de 24 h numa linha só.
- **A previsão**: as horas divididas pelos dias úteis que já passaram, vezes os do mês. 75 horas em 10 dias úteis, num mês de 22, dão 165 h. Antes da primeira hora, vale a estimativa. Não contam o fim de semana e os feriados nacionais.
- O salário do mês seguinte muda sozinho e fica travado até você marcar como **Recebido**.
- **Avisar no celular**: lembra de lançar as horas, no **Horário** e nos **Dias** escolhidos.
- **Apontamento de horas**, em **Mais › Relatório › Financeiro** (desligado de início): as horas dia a dia, na tela e no PDF.
- Pelo CorrerIA: «lança 8 horas hoje».
