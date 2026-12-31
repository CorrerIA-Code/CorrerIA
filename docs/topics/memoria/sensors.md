- `sensor.memoria_agora`: o nome do bloco do momento (ou `Nenhum`), entre os blocos não arquivados de qualquer pessoa. Atributos: `periodo`, `desde`, `bloco_id`, `pagina_id`, `titulo` (a primeira linha da folha), `texto` e `proximo` (como `07:00 Treino`);
- `sensor.memoria_proximo`: a data e a hora em que abre o próximo bloco ou folha com horário. Atributos: `bloco`, `titulo` e `periodo`. Com um horário só, é a próxima vez dele, hoje ou amanhã; sem nada com horário, fica desconhecido;
- `sensor.memoria_dias_sem_escrever`: quantos dias desde a última folha escrita ou mudada, com o histórico longo do Home Assistant. Atributo: `ultima` (AAAA-MM-DD);
- `sensor.memoria_ia_hoje`: os pedidos à IA do dia (os erros, os tokens estimados e os tipos nos atributos), só com o **Usar IA** ligado.

Um exemplo, num cartão Markdown:

```yaml
type: markdown
content: >
  ## {{ states('sensor.memoria_agora') }}

  {{ state_attr('sensor.memoria_agora', 'texto') }}
```

Outro, de automação: às 21:00, se Ana passou 3 dias ou mais sem escrever, o celular dela lembra.

```yaml
triggers:
  - trigger: time
    at: "21:00:00"
conditions:
  - condition: numeric_state
    entity_id: sensor.memoria_dias_sem_escrever
    above: 2
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      message: "{{ states('sensor.memoria_dias_sem_escrever') }} dias sem escrever no MemorIA."
```
