- `sensor.resolvia_atrasados`: quantas tarefas estão atrasadas, com cada uma (a tarefa, a lista e o prazo) nos atributos. Com **De quem é** ligado, cada tarefa diz de quem é a lista (`quem`; vazio numa lista de todos), e `por_pessoa` diz quantas cada pessoa tem, como `{"Ana": 2, "Beto": 1}`.
- `sensor.resolvia_vence_hoje`: quantas vencem hoje, com o horário de cada uma (e o `quem`).
- `sensor.resolvia_paradas`: quantas estão na lista há mais dias do que o **Parada depois de** das Opções, com a tarefa, a lista e desde quando (`desde`), da mais velha para a mais nova.
- `binary_sensor.resolvia_compras`: ligado quando uma lista de compras (a de ícone de carrinho, ou com compra, mercado ou feira no nome) tem algo para comprar, com os itens nos atributos.
- `sensor.resolvia_ia_hoje`: os pedidos à IA de hoje, com os erros, o limite e os tokens estimados. Só com o **Usar IA** ligado.

Uma lista muito comprida vai até o tamanho que o Home Assistant guarda, e `mais` diz quantos ficaram de fora.

Valem as listas que aparecem. Com **Controlar prazos** desligado, os dois sensores de prazo saem. O Home Assistant guarda o histórico longo dos três que contam tarefas e desenha o gráfico de estatística.

Exemplos: ao chegar em casa, se `sensor.resolvia_atrasados` for maior que 0, a Alexa diz quantos são. Ao entrar na zona do mercado, com `binary_sensor.resolvia_compras` ligado, o celular recebe os itens (`{{ state_attr('binary_sensor.resolvia_compras', 'itens') | map(attribute='item') | join(', ') }}`). Quando Beto chega em casa com tarefas atrasadas nas listas dele, só o celular dele avisa:

```yaml
triggers:
  - trigger: state
    entity_id: person.beto
    to: home
conditions:
  - condition: template
    value_template: "{{ (state_attr('sensor.resolvia_atrasados', 'por_pessoa') or {}).get('Beto', 0) > 0 }}"
actions:
  - action: notify.mobile_app_celular_do_beto
    data:
      message: "{{ state_attr('sensor.resolvia_atrasados', 'por_pessoa')['Beto'] }} tarefas atrasadas nas suas listas do ResolvIA."
```
