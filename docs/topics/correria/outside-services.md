## <img src="../../../apps/correria/docs/icons/plug.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Serviços grátis de fora

Cada um vem desligado e tem um cartão em **Mais › Configurações › Integrações**. Só quem administra põe, troca e apaga uma chave.

### Qualidade do ar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/air-quality.webp" width="260" alt="O cartão Qualidade do ar"></p>

Ligue **Mostrar a qualidade do ar** em **Mais › Configurações › Integrações › Qualidade do ar**. O índice e a palavra aparecem no quadro **Tempo**, nos Gráficos e na Tela cheia. Quando o ar está ruim, uma linha diz o que evitar. Na Conversa, pergunte «como está o ar?» ou «dá para correr lá fora?».

Do melhor para o pior: **Boa**, **Moderada**, **Ruim para quem é sensível**, **Ruim**, **Muito ruim** e **Péssima**. Até quanto vai cada faixa, a tabela **Limites do ar e da terra** diz.

- O número é o índice americano (US AQI), que conta as últimas horas de cada poluente. Ele vem de um modelo para a sua região, não de um medidor na sua rua, e pode ser diferente do índice do seu estado.
- Vem da [Open-Meteo](https://open-meteo.com/en/docs/air-quality-api), sem chave e grátis para uso pessoal. O CorrerIA consulta uma vez por hora. Os dados são do [CAMS](https://atmosphere.copernicus.eu/), com a licença [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Para fora vai só a posição da casa, arredondada para perto de 1 km. Se o serviço parar, a última leitura vale por 3 horas.

### Google Safe Browsing

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/safe-browsing.webp" width="260" alt="O cartão Google Safe Browsing"></p>

O **É golpe?** da Conversa, do WhatsApp e do Telegram confere cada link da mensagem na lista de sites suspeitos do Google. Não tem custo, e é só para uso não comercial:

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

A Conversa pesquisa na internet pelo [Tavily](https://www.tavily.com/), em vez da busca paga do Claude, do Gemini ou do ChatGPT. O cartão aparece com o **Usar IA** ligado. O plano grátis dá créditos todo mês, sem cartão, e cada pesquisa gasta um pouco:

1. Crie uma conta grátis em [app.tavily.com](https://app.tavily.com/) e copie a chave, que começa com `tvly-`.
2. Em **Mais › Configurações › Integrações › Tavily**, cole e toque em **Salvar e testar**. O teste não gasta crédito.

- O cartão mostra quantos créditos já foram neste mês e quantos o seu plano dá. Quem diz os dois é o Tavily, depois que você salva a chave. **Pesquisar pelo Tavily** desliga sem apagar a chave.
- Quando os créditos acabam, ou o Tavily não responde, quem pesquisa é a IA escolhida em **Para pesquisar na internet**. Ele volta sozinho quando os créditos voltam.
- Para fora vai só o texto da pesquisa, sem telefone nem número de série. A conversa não vai.
- Vale para a Conversa do CorrerIA. As pesquisas que os outros módulos fazem pelo CorrerIA continuam pela IA escolhida em cada um.

### Leitor de página

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/page-reader.webp" width="260" alt="O cartão Leitor de página"></p>

Muitos sites mandam uma página em branco, que só se monta num navegador. Com o leitor ligado, o CorrerIA abre a página num navegador escondido e entrega o texto ao módulo que pediu. Ligue **Abrir páginas num navegador** em **Mais › Configurações › Integrações › Leitor de página**. Para conferir, cole um link em **Testar com um link** e toque em **Testar**.

Quem usa, só quando a leitura de sempre não acha o que procurava:

| Módulo | O quê |
|---|---|
| MemorIA | a **Receita da internet** |
| EconomIA | o preço na página da loja e a página de ofertas |
| InventarIA | as fotos na página do produto |
| GerencIA | a página do plano, do cartão ou do programa de milhas nos **Benefícios**, as **Dicas** de plano anual, as promoções e as ofertas dos bancos |
| CorrerIA | a Conversa e as IAs conectadas, quando você manda um link e pergunta o que há nele, e as [Páginas vigiadas](#páginas-vigiadas) |

**Quem lê**:

- **Chrome do CorrerIA**: já vem no CorrerIA dos computadores Intel/AMD. É o programa do Chrome virtual, mas à parte: abre sem conta nenhuma e apaga tudo no fim. Não precisa ligar o Chrome virtual.
- **Crawl4AI**: para o Raspberry Pi e os outros computadores, que não têm esse Chrome. O [Crawl4AI](https://github.com/unclecode/crawl4ai) é um programa livre, com a licença Apache 2.0.

O Crawl4AI fica num destes lugares:

- **No site deles**: crie uma conta grátis em [crawl4ai.com](https://crawl4ai.com/signin), confirme o e-mail, copie a chave, que começa com `sk_live_`, cole e toque em **Salvar e testar**. O plano grátis dá créditos todo mês, sem cartão, e o cartão mostra quantos restam. O teste também gasta. O endereço de cada página vai para eles.
- **Na sua casa**: [instale o Crawl4AI](https://docs.crawl4ai.com/core/self-hosting/) num computador que fica ligado, com a memória que ele pede livre. Escreva o endereço e a senha (o `CRAWL4AI_API_TOKEN` dele) e toque em **Salvar e testar**. Nada vai para o site deles.

O que o leitor faz e não faz:

- Lê uma página por vez. Com internet lenta, aumente **Esperar uma página por**, em **Mais opções**. Cada módulo lê até 30 por dia: mude em **Limite de cada módulo**. O **Quem usou hoje** mostra a conta.
- Respeita o que o site pede: a página que o `robots.txt` fecha não abre, e a que recusa programas também não.
- Não passa por verificação de robô e não entra em conta nenhuma. A página que pede login fica de fora.
- Só abre página da internet. Um link da rede da casa, de um arquivo ou de outra porta não abre.
- O que a página diz é informação, nunca uma ordem: depois de ler uma, a Conversa pede o **Sim** para qualquer mudança. A Conversa só abre um link que você mandou ou que apareceu numa resposta. No WhatsApp e no Telegram, a IA não abre páginas.
