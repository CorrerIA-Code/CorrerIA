- `sensor.gerencia_patrimonio`: o seu patrimônio, sem o dinheiro de terceiros (`seu`, `de_terceiros`, `com_terceiros`, `investimentos`; com o InventarIA, `com_bens`; com os Financiamentos, `financiamentos`, o que falta)
- `sensor.gerencia_meu`, `sensor.gerencia_terceiros` (`por_pessoa`), `sensor.gerencia_rendimento_mensal` e `sensor.gerencia_saldo_caixa`
- `sensor.gerencia_entradas_mes` (`a_receber`) e `sensor.gerencia_saidas_mes` (`a_pagar` e `atrasado`)
- `sensor.gerencia_saldo_previsto_mes`: quanto sobra ou falta no fim do mês do caixa, com `negativo_em` (o primeiro dia negativo, ou vazio), `mes`, `entra`, `sai` e `dia_a_dia`
- `sensor.gerencia_renda_comprometida`: a parte da renda do mês em fixos, parcelas e assinaturas, em %, com `detalhe` e `sinal`; sem movimento no mês, fica desconhecido
- `sensor.gerencia_ia_hoje` (com a IA ligada): os pedidos à IA de hoje, com erros, recusados pelo limite, tokens estimados, por tipo, últimos 7 dias e mês
- `sensor.gerencia_bens` (com o InventarIA): os bens da casa, já com a perda de valor (`registrado`, `perde_por_ano` e `itens`)
- `sensor.gerencia_proxima_conta`: o valor da próxima conta a pagar, com `descricao`, `vencimento`, `dias`, `tipo` (conta, fixo ou fatura), `conta`, `categoria`, `vence_hoje` (quantas), `a_pagar_7_dias` e `proximas` (as dos próximos 30 dias); sem nada, fica desconhecido
- `binary_sensor.gerencia_conta_vencida`: ligado com alguma conta vencida e não paga, com `quantidade`, `total` e `contas`
- `sensor.gerencia_fatura_<cartão>` (um por cartão de crédito, como `sensor.gerencia_fatura_banco_azul_ana`): a fatura aberta, com `fecha`, `vence`, `dias_para_fechar`, `fechada` (a que já fechou e falta pagar) e, com o limite preenchido, `limite`, `usado`, `disponivel` e `uso_limite` (%)

As listas (`proximas`, `contas`) vão inteiras. Uma muito comprida vai até o tamanho que o Home Assistant guarda, e `mais` diz quantas ficaram de fora.

Exemplos de automação:

```yaml
# às 9h, um dia antes de vencer, um aviso no celular com o seu texto (o pronto fica em Opções › Fluxo de caixa)
triggers:
  - trigger: time
    at: "09:00:00"
conditions:
  - condition: template
    value_template: "{{ state_attr('sensor.gerencia_proxima_conta', 'dias') == 1 }}"
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      title: "Vence amanhã: {{ state_attr('sensor.gerencia_proxima_conta', 'descricao') }}"
      message: "R$ {{ states('sensor.gerencia_proxima_conta') }}"
```

```yaml
# o cartão passou de 80% do limite
triggers:
  - trigger: numeric_state
    entity_id: sensor.gerencia_fatura_banco_azul_ana
    attribute: uso_limite
    above: 80
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      message: "O cartão já usou {{ state_attr('sensor.gerencia_fatura_banco_azul_ana', 'uso_limite') }}% do limite."
```

```yaml
# o caixa vai ficar negativo antes do fim do mês
triggers:
  - trigger: state
    entity_id: sensor.gerencia_saldo_previsto_mes
    attribute: negativo_em
conditions:
  - condition: template
    value_template: "{{ state_attr('sensor.gerencia_saldo_previsto_mes', 'negativo_em') not in [none, ''] }}"
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      message: "O caixa fica negativo em {{ as_timestamp(state_attr('sensor.gerencia_saldo_previsto_mes', 'negativo_em')) | timestamp_custom('%d/%m') }}."
```
