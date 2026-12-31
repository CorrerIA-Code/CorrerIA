- `sensor.odisseia_quero_ver`: quantos em Quero ver, por tipo;
- `sensor.odisseia_em_andamento`: as séries em andamento e onde cada uma parou;
- `sensor.odisseia_proximo_episodio`: a data do próximo episódio de uma série da lista, também das que estão em Concluídos, com a série e o episódio;
- `sensor.odisseia_proximo_jogo`: a data do próximo jogo em Quero jogar;
- `sensor.odisseia_concluidos_no_mes`: quantos foram vistos ou jogados neste mês;
- `sensor.odisseia_sai_hoje`: quantos episódios, filmes e jogos da lista saem hoje; no atributo `itens`, cada um com `titulo`, `episodio` e `tipo` (`serie`, `filme` ou `jogo`);
- `binary_sensor.odisseia_promocao` (com o **Menor preço** ligado): liga quando um jogo de Quero jogar ou da lista de desejos da Steam está em promoção, os mesmos do aviso; atributos `quantidade` e `itens`, o maior desconto primeiro, cada um com `nome`, `loja`, `preco`, `moeda` e `desconto`.

Uma lista muito comprida vai até o tamanho que o Home Assistant guarda, e `mais` diz quantos ficaram de fora. Um exemplo: às 19:00, se sai alguma coisa hoje, o celular de Ana avisa.

```yaml
triggers:
  - trigger: time
    at: "19:00:00"
conditions:
  - condition: numeric_state
    entity_id: sensor.odisseia_sai_hoje
    above: 0
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      title: "OdisseIA · Sai hoje"
      message: "{{ state_attr('sensor.odisseia_sai_hoje', 'itens') | map(attribute='titulo') | join(', ') }}"
```
