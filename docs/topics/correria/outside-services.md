## Serviços grátis de fora

Cada um vem desligado e tem um cartão em **Mais › Configurações › Integrações**. Só quem administra põe, troca e apaga uma chave.

### Qualidade do ar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/air-quality.webp" width="260" alt="O cartão Qualidade do ar"></p>

Ligue **Mostrar a qualidade do ar** em **Mais › Configurações › Integrações › Qualidade do ar**. O índice e a palavra aparecem no quadro **Tempo**, nos Gráficos e na Tela cheia. Quando o ar está ruim, uma linha diz o que evitar. Na Conversa, pergunte «como está o ar?» ou «dá para correr lá fora?».

| Índice | O ar |
|---|---|
| até 50 | Boa |
| de 51 a 100 | Moderada |
| de 101 a 150 | Ruim para quem é sensível |
| de 151 a 200 | Ruim |
| de 201 a 300 | Muito ruim |
| mais de 300 | Péssima |

- O número é o índice americano (US AQI), que conta as últimas horas de cada poluente. Ele vem de um modelo para a sua região, não de um medidor na sua rua, e pode ser diferente do índice do seu estado.
- Vem da [Open-Meteo](https://open-meteo.com/en/docs/air-quality-api), sem chave e grátis para uso pessoal, até 10.000 consultas por dia. O CorrerIA faz uma por hora. Os dados são do [CAMS](https://atmosphere.copernicus.eu/), com a licença [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Para fora vai só a posição da casa, arredondada para perto de 1 km. Se o serviço parar, a última leitura vale por 3 horas.

### Google Safe Browsing

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/safe-browsing.webp" width="260" alt="O cartão Google Safe Browsing"></p>

O **É golpe?** da Conversa e do WhatsApp confere cada link da mensagem na lista de sites suspeitos do Google. Não tem custo, e é só para uso não comercial:

1. No [Google Cloud](https://console.cloud.google.com/projectcreate), crie um projeto ou escolha um que você já tem.
2. Ative a [Safe Browsing API](https://console.cloud.google.com/apis/library/safebrowsing.googleapis.com) nele.
3. Em [Credenciais](https://console.cloud.google.com/apis/credentials), toque em **Criar credenciais > Chave de API**.
4. Em **Mais › Configurações › Integrações › Google Safe Browsing**, cole e toque em **Salvar e testar**.

- O link está na lista: a resposta conta como um sinal de golpe e diz do que o Google suspeita.
- O link não está na lista: isso não prova que é seguro. A lista não é perfeita: pode faltar um site ruim e pode aparecer um bom.
- O endereço não sai da casa. Vai só o começo de um código feito dele, que serve para muitos endereços; quem compara o código inteiro é o CorrerIA.
- São até 5 links por mensagem. Se o Google não responder, os outros sinais continuam.

### Tavily

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/tavily.webp" width="260" alt="O cartão Tavily"></p>

A Conversa pesquisa na internet pelo [Tavily](https://www.tavily.com/), em vez da busca paga do Claude, do Gemini ou do ChatGPT. O plano grátis dá 1.000 créditos por mês, sem cartão, e cada pesquisa gasta 1:

1. Crie uma conta grátis em [app.tavily.com](https://app.tavily.com/) e copie a chave, que começa com `tvly-`.
2. Em **Mais › Configurações › Integrações › Tavily**, cole e toque em **Salvar e testar**. O teste não gasta crédito.

- O cartão mostra quantos créditos já foram neste mês. **Pesquisar pelo Tavily** desliga sem apagar a chave.
- Quando os créditos acabam, ou o Tavily não responde, quem pesquisa é a IA escolhida em **Para pesquisar na internet**. Ele volta sozinho quando os créditos voltam.
- Para fora vai só o texto da pesquisa, sem telefone nem número de série. A conversa não vai.
- Vale para a Conversa do CorrerIA. As pesquisas que os outros módulos fazem pelo CorrerIA continuam pela IA escolhida em cada um.
