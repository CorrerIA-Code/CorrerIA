## <img src="../../../apps/gerencia/docs/icons/landmark.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Bancos e cartões

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/bancos.webp" width="260" alt="Os Bancos"></p>

Em **Mais › Bancos**, diga quem tem conta em cada banco. No **Novo banco**, o nome sugere da lista oficial, com o código, que serve para a IA achar o banco num extrato ou num Pix. Os mais comuns vêm primeiro, da tabela **Bancos mais comuns**, em **Mais › Configurações › Dados › Tabelas**. Um banco com conta de mais de uma pessoa aparece uma vez para cada: **Banco Azul · Ana** e **Banco Azul · Beto**. Cada pessoa tem três abas:

- **Conta**: o **Nível da conta** e o **Próximo nível**, com quanto ele pede investido. O GerencIA soma o que a pessoa tem investido ali e diz quanto falta: «Você tem R$ 60.000 aqui; o Black pede R$ 100.000.» Os níveis sugeridos vêm da tabela **Milhas e níveis de conta**, em **Mais › Configurações › Dados › Tabelas**.
- **Cartões**: **Tem cartão de débito?** (desligado, a despesa aparece como **Pix**), o crédito, com o dia em que **fecha** e **vence**, o **Nível do cartão**, o **Limite** e os adicionais, cada um com o limite dele ou **Mesmo limite do principal**. Aparece quanto do limite já foi usado: as compras ainda não pagas. **Outro adicional** acrescenta mais um.
- **Global**: os cartões de débito e de crédito para gastar fora do país, na **Moeda** escolhida (Dólar, Euro ou Libra), com os adicionais deles.

### Cartão de crédito

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/cartao.webp" width="260" alt="Os cartões de um banco"></p>

- Uma compra entra no mês em que a fatura vence. A do dia do fechamento ou depois vai para a fatura seguinte. Num mês mais curto que o dia do fechamento, a fatura fecha no último dia.
- **Pagar fatura** (toque nela na lista) pergunta o **Total no banco**. Se for outro, o GerencIA diz quanto falta ou sobra, e **Ver as compras** mostra **Pode ser esta** na repetida. A diferença entra como **Diferença da fatura**. O **Desfazer** tira os dois.
- Mudar o dia de fechar ou de vencer vale para as compras em aberto; o que já foi pago fica onde está.
- **Estorno**: use **Adicionar › Recebimento**, escolha a conta e marque **Estorno na fatura**. Ele desconta da fatura e não entra no saldo.

### Câmbio do Banco Central

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/cambio.webp" width="260" alt="O cartão global"></p>

Num banco com cartão global aparece a cotação de venda de hoje do dólar, do euro ou da libra. Pelo CorrerIA, dá para perguntar, converter e lançar um gasto em outra moeda: ele entra em reais, e a observação guarda o valor de lá. Na fatura, o valor sai um pouco diferente, pela cotação do banco e o IOF, que o GerencIA lê de uma tabela: veja em **Mais › Configurações › Dados › Tabelas**.
