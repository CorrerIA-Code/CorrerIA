- `sensor.economia_ia_hoje` (com o **Usar IA** ligado): as chamadas de IA de hoje, com os detalhes nos atributos;
- `sensor.economia_melhor_loja`: a loja onde a lista toda sai mais barata, entre as que têm preço de mais itens, com a quantidade e o clube, com `total`, `itens` (com preço lá), `faltam`, `economia` (contra a média das lojas), `distancia_km`, `segunda` e `atualizado`; as online ficam de fora;
- `binary_sensor.economia_oferta`: ligado quando uma oferta das lojas acompanhadas bate com um item da lista, com `itens`, `maior_desconto` e `ofertas` (o item, a oferta, a loja, o preço, o normal, o desconto e a validade);
- `sensor.economia_hora_de_repor`: quantos itens da **Reposição** estão na hora e não estão na lista, com `itens` (o nome e `desde`) e `proximos_7_dias` (o nome e `quando` volta);
- `sensor.economia_gasolina` (com os **Postos de combustível** ligados): o preço médio da gasolina nos postos perto de casa (ou da cidade, sem a distância deles), em R$/L, com `etanol`, `abasteca_com` (`etanol` ou `gasolina`, o mesmo de **Mais › Combustíveis**), `media` (de que postos é) e `variacao_mes` (em %, na cidade); sem preço deste mês, fica desconhecido.

Exemplos de automação:

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.economia_oferta
    to: "on"
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      title: "Oferta da lista"
      message: >-
        {% set o = state_attr('binary_sensor.economia_oferta', 'ofertas')[0] %}
        {{ o.produto }} por R$ {{ o.preco }} no {{ o.loja }}.
```

```yaml
triggers:
  - trigger: zone
    entity_id: person.ana
    zone: zone.mercado
    event: enter
conditions:
  - condition: numeric_state
    entity_id: sensor.economia_hora_de_repor
    above: 0
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      title: "Hora de repor"
      message: >-
        {{ state_attr('sensor.economia_hora_de_repor', 'itens') | map(attribute='nome') | join(', ') }}
```
