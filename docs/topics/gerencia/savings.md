## <img src="../../../apps/gerencia/docs/icons/piggy-bank.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Dicas de economia

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/dicas.webp" width="260" alt="As Dicas de economia"></p>

O GerencIA acha as assinaturas nos seus fixos e nas faturas e confere se o plano anual sai mais barato. Hoje ele reconhece Home Assistant Cloud, Claude, Spotify, Microsoft 365 e Deezer. Também avisa quando uma categoria fica bem acima da média dos 3 meses anteriores.

- O preço vem da página oficial, lida pela IA (a que só abre num navegador, pelo **Leitor de página** do CorrerIA), e só vale se estiver escrito lá e bater com o que você paga. Em dólar, há uma folga para o IOF e o câmbio.
- A dica mostra a **economia real** por ano: o desconto menos o que o dinheiro renderia investido. Se empatar, ela não aparece.
- **Mudar para anual**, depois de trocar no site do serviço, troca o fixo. **Agora não** esconde; **Mostrar dispensadas**, em Mais › Índices e oportunidades, traz de volta.
- **Conferir sozinho**, em **Mais › Configurações › Opções › Dicas de economia** (ligado de início): toda semana, a cada 15 dias, todo mês (de início) ou **Outro**, de 1 a 365 dias, sempre a partir das 8h. Uma assinatura nova é conferida logo. **Conferir agora**, em **Mais › Índices e oportunidades › Dicas de economia**, diz também por que uma assinatura não virou dica.
- **Avisar no celular** (desligado de início): só as dicas de R$ 10 por ano ou mais, uma vez cada.
- Com o **Usar IA** desligado, o GerencIA não abre as páginas de preço, e o cartão sai de **Mais › Índices e oportunidades**. No Agora ficam as dicas de categoria. Os planos que a IA já achou voltam quando você liga a IA de novo.

## <img src="../../../apps/gerencia/docs/icons/trending-up.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Oportunidades de investimento

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/oportunidades.webp" width="260" alt="As Oportunidades"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/tesouro-parado.webp" width="260" alt="O aviso de que as taxas do Tesouro pararam de chegar"></p>

Em **Mais › Índices e oportunidades › Oportunidades**, as taxas de hoje do **Tesouro Direto** e dos seus bancos, em três famílias: **Pós-fixado**, **Prefixado** e **IPCA+**. **Buscar as oportunidades**, em **Mais › Configurações › Opções › Oportunidades**, liga tudo (numa instalação nova, desligado). Desligado, a tela se chama só **Índices**, e a **Página de ofertas** sai da janela do banco, sem apagar o endereço.

- Em cada família aparecem as 3 melhores; **Ver mais** mostra todas.
- **Alvo**: a taxa que você quer, como 120% do CDI, 15% ao ano ou IPCA + 7,5%. O que chega fica verde, com **No alvo**. Sem alvo, vale o que rende mais que o melhor dos seus na família.
- **Como um CDB**: LCI e LCA pagam menos imposto, então aparecem como o CDB que renderia o mesmo, que é sempre um pouco maior. O alvo compara com esse valor.
- **Quanto rende**: o valor de **Simular com** (R$ 10 mil de início) em 1 ano, já sem o IR, e a diferença para o seu melhor.
- **Ofertas dos seus bancos** (com a IA): o GerencIA lê a página de ofertas de cada um. **Mercado Pago**, **Nubank**, **PagBank** e **Inter** já têm, e o endereço de cada uma chega sozinho quando muda; para outro, ponha a **Página de ofertas** no banco. Entram CDB, RDB, LC, LCI, LCA e as caixinhas, com a condição de cada taxa. Fundos, debêntures, CRI e CRA, não.
- **Busca na internet** (com a IA): para os bancos sem página, as ofertas publicadas nos últimos 15 dias, uma vez por dia.
- **Conferir agora** busca tudo de novo. As taxas do Tesouro valem uma hora. Sem elas, entram as do dia útil anterior, dos dados abertos do governo. Com vários dias úteis sem taxa nova, o cartão avisa de que dia são as que ele mostra. Renda+ e Educa+ ficam de fora.
- **Avisar no celular** (vem desligado): no **Horário** (10:00 de início), todo dia ou **a cada** até 30 dias. Cada oportunidade avisa uma vez; de novo, só se a taxa subir (0,10 no prefixado e no IPCA+, 1 ponto no % do CDI) ou se ela sair e voltar ao alvo.

### Assinaturas em promoção

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/promocoes.webp" width="260" alt="As Assinaturas em promoção"></p>

Com a IA ligada, as Oportunidades começam pelas assinaturas com preço promocional: Netflix, Prime Video, Disney+, HBO Max, Globoplay, Paramount+, Apple TV, YouTube Premium, Crunchyroll, Rakuten Viki, MUBI, Spotify, Deezer, Apple Music, Amazon Music, Xbox Game Pass, PlayStation Plus, Nintendo Switch Online, GeForce NOW, Boosteroid, Blacknut, EA Play, Ubisoft+, Apple Arcade e Google Play Pass. A lista e a página de cada uma vêm da tabela **Assinaturas**, em **Mais › Configurações › Dados › Tabelas**: uma nova chega sem atualizar o módulo.

O GerencIA confere no **Horário** e **a cada** quantos dias você escolher em **Mais › Configurações › Opções › Oportunidades**, ou no **Conferir agora**.

- **Nos seus aparelhos**: com o InventarIA, ficam só as que funcionam na TV, no videogame ou no celular.
- Vale o preço em reais por tempo limitado e mais barato que o de sempre, escrito na página. O GerencIA abre a página oficial, também a que só mostra o preço num navegador, com o **Leitor de página** do CorrerIA ligado. Quando ela não mostra o preço, a IA **Para pesquisar na internet** procura, de 3 em 3 dias, e a linha diz **pela busca da IA** e onde foi visto.
- **Promoções de parceiros**: as mesmas regras, em lojas, bancos e operadoras. O plano anual só entra com o desconto escrito na página.
- Cada promoção diz por quantos meses, para quem vale e até quando, e quanto você paga hoje. **Sem como conferir** mostra as que não deram, com o motivo.
- A nova aparece nos **Avisos** por 7 dias. As promoções costumam valer para quem assina pela primeira vez ou volta: confira antes.
