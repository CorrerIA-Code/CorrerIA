- `sensor.cronologia_remedios_hoje`: quantas doses faltam hoje, com `tomados`, `pulados`, `total`, `atrasados`, `proximo` e `pendentes`;
- `binary_sensor.cronologia_remedio_atrasado`: ligado quando alguma dose passou do tempo;
- `sensor.cronologia_proximo_remedio`: a hora da próxima dose de hoje, com `remedio`, `dose`, `quem` e `minutos` (quanto falta); sem outra dose hoje, fica desconhecido;
- `sensor.cronologia_rotinas_pendentes`: quantas rotinas da casa faltam hoje, com `feitas`, `total`, quantas faltam de `manha`, `tarde` e `noite`, e `pendentes`;
- `sensor.cronologia_rotinas_atrasadas`: quantas estão atrasadas agora, com `itens` (a `rotina`, `quem` faz e o `periodo`);
- `sensor.cronologia_manutencoes_vencidas`: quantas manutenções venceram, com `vencidas` e `proximas`; nas férias, zero;
- `sensor.cronologia_proxima_manutencao`: o dia da próxima que ainda não venceu, com `titulo` e `dias`;
- `sensor.cronologia_proximo`: quando começa o próximo compromisso com horário dos calendários que aparecem (nos próximos 2 dias, sem os remédios e os já marcados como feitos), com `titulo`, `fim`, `local`, `calendario`, `minutos` e `agora` (o que está acontecendo); sem nada pela frente, fica desconhecido;
- `binary_sensor.cronologia_ferias`: ligado no modo férias, com `de` e `ate`;
- `sensor.cronologia_placar` (com o placar ligado): quem está na frente, com `pontos` de cada um, `premio`, `periodo` e `termina`;
- `sensor.cronologia_ia_hoje`: os pedidos à IA de hoje, com erros, limite e tokens estimados.

O Home Assistant guarda o histórico longo dos que contam doses, rotinas e manutenções e desenha o gráfico de estatística. Exemplos de automação:

```yaml
# na hora do remédio, a Alexa do quarto lembra (com offset: "-00:10:00", 10 minutos antes)
triggers:
  - trigger: time
    at:
      entity_id: sensor.cronologia_proximo_remedio
actions:
  - action: notify.alexa_media_quarto
    data:
      message: "{{ state_attr('sensor.cronologia_proximo_remedio', 'quem') or 'Pessoal' }}, hora de tomar {{ state_attr('sensor.cronologia_proximo_remedio', 'remedio') }}."
```

```yaml
# de férias: a casa em modo ausente
triggers:
  - trigger: state
    entity_id: binary_sensor.cronologia_ferias
    to: "on"
actions:
  - action: alarm_control_panel.alarm_arm_away
    target:
      entity_id: alarm_control_panel.casa
```

```yaml
# às 20h, se ainda falta rotina, a Alexa lembra
triggers:
  - trigger: time
    at: "20:00:00"
conditions:
  - condition: numeric_state
    entity_id: sensor.cronologia_rotinas_pendentes
    above: 0
actions:
  - action: notify.alexa_media_sala
    data:
      message: "Ainda faltam {{ states('sensor.cronologia_rotinas_pendentes') }} rotinas hoje."
```

### Marcar de fora do CronologIA

Estes dois eventos do Home Assistant funcionam com os sensores ligados ou não.

`cronologia_feito` marca como feita a manutenção, a rotina ou o remédio de hoje com esse nome. Com `quem: Ana`, os pontos vão para ela e, se houver dois itens com o mesmo nome, vale o dela. Para uma etiqueta NFC, use a **Etiqueta de encostar**.

```yaml
action: event.fire
data:
  event_type: cronologia_feito
  event_data:
    nome: Trocar o filtro de água
```

`cronologia_demerito` marca um **demérito**, com o nome dele e de quem foi. Nas férias, não vale.

```yaml
action: event.fire
data:
  event_type: cronologia_demerito
  event_data:
    nome: Toalha molhada na cama
    quem: Beto
```
