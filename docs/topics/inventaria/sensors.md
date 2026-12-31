- `sensor.inventaria_consumiveis_acabaram` (com **Usar consumíveis**): quantos já passaram do **Dura até** ou da **Validade**. Atributos: `itens` (o que acabou há mais tempo primeiro; cada um com `nome`, `comodo`, `desde` e, no vencido, `venceu`), `esta_semana` (os nomes dos que acabam até domingo), `proximo` e `proximo_em`;
- `sensor.inventaria_garantias_30_dias` (com **Controlar garantia**): quantas garantias acabam de hoje a 30 dias. Atributo: `itens` (cada um com `nome`, `comodo`, `ate` e `dias`);
- `binary_sensor.inventaria_recall` (com o **Usar IA** e as **Novidades**): ligado quando as Novidades acharam um **recall** (os boatos ficam de fora), com `quantidade` e `itens` (o item, o cômodo, o título, a data e a fonte);
- `sensor.inventaria_ia_hoje` (com o **Usar IA**): as chamadas à IA de hoje, com `erros`, `cota_excedida`, `tokens_texto_estimados`, `imagens`, `por_tipo`, `ultimos_7_dias`, `este_mes` e `ultima_chamada`.

O Home Assistant guarda o histórico longo dos dois primeiros. Uma lista muito comprida vai até o tamanho que ele guarda, e `mais` diz quantos ficaram de fora. Um exemplo: quando Ana chega ao mercado, o celular dela lista os consumíveis que acabaram.

```yaml
triggers:
  - trigger: zone
    entity_id: person.ana
    zone: zone.mercado
    event: enter
conditions:
  - condition: numeric_state
    entity_id: sensor.inventaria_consumiveis_acabaram
    above: 0
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      title: "InventarIA · Acabaram"
      message: "{{ state_attr('sensor.inventaria_consumiveis_acabaram', 'itens') | map(attribute='nome') | join(', ') }}"
```

E outro, para o recall:

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.inventaria_recall
    to: "on"
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      title: "Recall: {{ state_attr('binary_sensor.inventaria_recall', 'itens')[0].item }}"
      message: "{{ state_attr('binary_sensor.inventaria_recall', 'itens')[0].titulo }}"
```
