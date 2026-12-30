O CorrerIA cria só os do que está ligado:

- `sensor.correria_certificado` (com o WhatsApp ou o conector MCP): quantos dias faltam para o certificado de `/ssl` vencer, com `vence`, `dominio` e `arquivo`. Um certificado vencido derruba o WhatsApp e o conector.
- `sensor.correria_hoje_nos_apps` (com algum módulo ligado): quantos itens vencem hoje ou estão atrasados, com `atrasadas`, `por_app`, `itens` (até 20) e `sem_resposta`.
- `sensor.correria_saude_da_casa` (com algum módulo ligado): a nota de 0 a 100, com `frase`, `piores`, `por_app` e `sem_resposta`.
- `sensor.correria_rondas_atrasadas` (com as Rondas): quantas passaram do prazo, com `itens`.
- `sensor.correria_resumo_do_dia` (com o resumo do dia e a IA): quando saiu o último, com o `texto`.
- `binary_sensor.correria_whatsapp` (com o WhatsApp e a IA): ligado com a conta conferida na Meta, a cada 30 minutos, com `nome`, `respondendo`, `erro`, `conferido_em` e `ultima_mensagem`.

Exemplos de automação:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.correria_certificado
    below: 15
  - trigger: state
    entity_id: binary_sensor.correria_whatsapp
    to: "off"
    for: "01:00:00"
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      title: CorrerIA
      message: >-
        {% if is_state('binary_sensor.correria_whatsapp', 'off') %}O WhatsApp desconectou: {{ state_attr('binary_sensor.correria_whatsapp', 'erro') }}
        {% else %}O certificado vence em {{ states('sensor.correria_certificado') }} dias.{% endif %}
```

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.correria_rondas_atrasadas
    above: 0
  - trigger: time
    at: "08:00:00"
conditions:
  - condition: numeric_state
    entity_id: sensor.correria_hoje_nos_apps
    above: 0
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      title: Hoje nos módulos
      message: "{{ states('sensor.correria_hoje_nos_apps') }} para hoje, {{ state_attr('sensor.correria_hoje_nos_apps', 'atrasadas') }} atrasados."
```
