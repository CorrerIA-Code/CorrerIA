## <img src="../../../apps/economia/docs/icons/store.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Lojas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/lojas.webp" width="260" alt="As Lojas"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/loja-acoes.webp" width="260" alt="As ações de uma loja"></p>

Em **Mais › Lojas**, em abas: **Farmácias**, **Mercados**, **Pet shops** e **Online**. Cada loja é uma linha, com a distância, se vocês são do clube e se ela tem preço. Um toque abre o horário, o endereço, os links, de onde vem o preço (**Como foi testado**) e os botões. No computador, as lojas ficam numa tabela, e o **clube** e o **desconto** mudam ali mesmo, na linha de cada uma.

As lojas de que o EconomIA não achou o preço ficam no alto, com **Pôr site** em cada uma.

- **Quais aparecem**: todas as que o mapa mostra dentro da distância que você escolheu, uma por rede, a mais perto.
- **Testar agora** testa de novo só aquela loja. Quando o site barra programas, o EconomIA não força a entrada: o preço vem da busca da IA.
- **Muitas lojas ou uma lista comprida**: uma busca abre poucas páginas de cada site, para não pesar nele. O que não coube fica com o preço de antes e vai primeiro na busca seguinte. O aviso no fim da busca diz quantos itens e lojas ficaram.
- **O folheto fica para a próxima busca** aparece quando um site de folhetos ou a IA não respondeu. Não quer dizer que a loja está sem folheto: a próxima busca pergunta de novo.
- **Sem resposta desde** aparece quando a loja não respondeu em duas buscas seguidas. Os preços de antes continuam, com o dia.
- **Inativas**: desmarque a que não quer acompanhar. Ela sai das ofertas e do roteiro, e o EconomIA para de ler o site, o folheto e o Instagram dela. Dá para marcar de novo.
- **O mesmo nome escrito de outro jeito** («Mar Supermercados» e «Supermercado Mar») é a mesma loja: a marca de inativa, o desconto, o clube e os cupons continuam nela.
- **Está aberta?** Cada loja diz «Aberta, fecha às 20h» ou «Fechada, abre às 8h». O horário vem do mapa, que às vezes está velho: por isso vem com «(confira)». Muita loja não tem horário lá.
- **Telefone e horário**, na loja aberta: corrija ou escreva os dois, e o que você escrever vale no lugar do mapa. O telefone vira o **Ligar** e o **WhatsApp** da loja. Serve também para a loja que você pôs à mão.
- **Loja que não apareceu**: no fim da lista, escreva o nome, o tipo e, se quiser, o CEP, o endereço e o site. Sem endereço, ela fica em Online.
- **Manter as lojas em dia**, em **Configurações › Opções › Lojas** (ligado de início): uma vez por mês, o EconomIA procura as lojas novas de perto, testa as que não deram preço e confere os benefícios dos clubes, até 20 lojas por dia. Um aviso só conta o que mudou. De quantos em quantos dias cada coisa roda fica em **Mais opções**.

### Mudou de casa?

Troque o CEP em **Mais › Configurações › Casa** e confira o lugar da casa, no Home Assistant ou em **Administrar o site**. As lojas, os preços, as ofertas e os folhetos da casa antiga param de valer na hora: toque em **Encontrar lojas** e em **Buscar ofertas**. O que você escreveu fica: a lista, o histórico, o que pagou, as lojas que pôs à mão, os descontos, os clubes e os cupons.

### O que eu tenho aqui

A linha **O que eu tenho aqui** junta o que a casa tem numa loja: «Clube, 5% (cartão da loja), 2 cupons». O toque abre tudo numa janela só, para ligar, mudar e mostrar no caixa. Na loja em que a casa não tem nada, ela fica nas **Ações**. A janela tem:

- **Clube**: o **Sou do clube**, explicado abaixo.
- **Carteirinha**: o número do cartão do clube, escrito ou lido com a câmera. Na parada do **Roteiro**, **Carteirinha** mostra o código bem grande, para o caixa ler, também sem internet. O número fica na sua casa e à vista de quem abre o EconomIA; a IA não o vê. Ele não ativa as ofertas no aplicativo da loja.
- **Desconto**, **Cupons** e **Benefícios**, explicados abaixo.
- **Aceita o meu vale**: marque os vales da casa que passam ali, cada um com o nome dele. Não há uma lista confiável de quem aceita qual vale, e por isso é você quem marca, uma vez por loja. No Roteiro, **Só onde passa o vale** fica só nessas lojas.

### Clubes e cupons

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/cupons.webp" width="260" alt="Os cupons e clubes"></p>

- **Sou do clube**, em **O que eu tenho aqui**: marque nas lojas em que você é cadastrado. O preço de clube passa a valer na lista, no roteiro e nas ofertas. Nas online, marca a assinatura com frete grátis (Prime, Meli+, Clube iFood). Clube só de pontos não muda o preço. O preço de clube chega pela IA.
- **Benefícios** (com a IA): o que o clube dá, quanto custa e como entrar, com a fonte. **Benefícios de todas** procura em todas, menos as vistas nos últimos 60 dias.
- **Desconto**, em **O que eu tenho aqui**: o que vale sempre naquela loja, como o do cartão ou um cashback, de 0,5% a 50%. Nas online, vale no produto, não no frete.
- **Aqui eu não compro**, na loja aberta: a carne, o hortifrúti, a padaria, o remédio ou o que você escrever. Esses itens passam para a próxima loja, e a linha deles diz por quê. O que o EconomIA não sabe de que parte é continua valendo ali.
- **Cupons**, em **Ofertas › Cupons e clubes**: em **Novo cupom**, escreva a loja, o que ele dá, o código, até quando vale e para qual produto. Ou tire ou escolha prints da carteira de cupons da loja e toque em **Digitalizar com IA**: os campos já vêm preenchidos. Eles aparecem ali como **Seu cupom**, e o **Apagar** fica nas **Ações** de cada um. O EconomIA não entra na sua conta das lojas.
- **O cupom entra na conta**: «20% em protetor solar» muda o preço do protetor da lista («com o seu cupom») e a loja mais barata. No que tem valor mínimo, a parada do Roteiro diz se a compra alcança ou quanto falta. O que não dá para calcular («leve 3 pague 2») só é lembrado na parada. Usou? Toque em **Já usei**, e ele sai da conta.

### Mercadinhos e encartes

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/encarte.webp" width="260" alt="Os mercados"></p>

Muitos mercados do bairro publicam as ofertas como imagem. O EconomIA acha o encarte no site, e a IA de fotos lê. Quantos encartes por busca, você escolhe em **Encartes lidos por busca**.

- Loja **Sem preços**: toque em **Adicionar site** e cole o endereço da página do encarte, como `mercado-exemplo.com.br/ofertas`. Ele passa a ser lido sempre.
- Mercado sem site: nas Ofertas, em **Encarte ou print de preços**, escolha as fotos, diga de qual loja é e toque em **Ler com IA**. Uma loja que você já tem entra no tipo dela, com qualquer aba aberta. Encarte vencido não entra: a janela diz quando ele venceu. Muitas fotos são lidas em partes: se a IA parar no meio, as que faltaram ficam para o próximo toque.
- **Folhetos**: as lojas sem preço no site têm o folheto da semana procurado sozinho nos sites que juntam folhetos. Quais são, a tabela **Sites de folhetos** diz, e ela muda sem atualizar o módulo. A IA lê cada um uma vez, e as ofertas valem até ele vencer.
- **Procurar os preços sozinho, a cada**, em **Mais › Configurações › Opções** (3 dias, de início; **Nunca**, 1, 7 ou **Outro**): de madrugada, o EconomIA procura o preço da lista nos sites das lojas. Não usa a IA nem o que tem limite no mês, como o SerpApi: isso fica para quando você toca em **Buscar ofertas**.
- **Quanto a IA lê em cada busca**, em **Mais › Configurações › Opções**: **Nada**, só o preço dos sites e dos catálogos; **Pouco**, até 3 folhetos e 2 encartes do site das lojas; **Normal**, o mesmo, e procura de novo o que ficou sem preço; **Tudo**, todos, com todas as páginas. Mais leitura gasta mais pedidos à IA. Num folheto maior que o limite, **Mais › Lojas** diz quantas páginas foram lidas; se você aumentar, a IA lê só as que faltavam. A página que não baixou é lida na próxima busca.

### Compras online

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/online.webp" width="260" alt="A aba Online"></p>

A aba **Online** compara iFood, Rappi, Mercado Livre, Amazon e os outros que você marcar. As lojas e o endereço de cada uma vêm da tabela **Lojas da internet**: uma nova aparece aqui sem atualizar o módulo. Ela aparece com **Online** marcado em **Mais › Configurações › Casa**. Vale o preço **mais o frete** para o seu CEP; quando ele só aparece no carrinho, vem «+ frete».

- **iFood e Rappi** trazem os preços das lojas do bairro no app, que podem ser maiores que no balcão.
- Cada item diz se **compensa pedir** ou **comprar na loja**. Se o pedido chegaria depois de acabar, o EconomIA sugere a loja.
- Só entram lojas oficiais ou vendedores bem avaliados. Importados ficam marcados, e remédio de receita fica só nas farmácias.
- **De quando é o preço**: o de outro dia diz «visto em 21/12». O que a IA achou na internet diz «Da internet»: confira na loja.
- **Mercados da região que entregam**, no alto da aba: os de fora do raio que entregam no seu CEP, até 10, 15 (de início), 20, 30, 50 km ou **Outro**. Cada um diz **Entrega no seu CEP**, **Não sei se entrega** ou **Não entrega**. **Entrega aqui** confirma à mão.

### Site novo e Reclame Aqui

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/site-novo.webp" width="260" alt="A etiqueta Site novo, no Comparar preço"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/reclame-aqui.webp" width="260" alt="A loja no Reclame Aqui"></p>

Loja falsa costuma ter site novo. O EconomIA vê desde quando existe o site de cada loja da internet, no registro público do endereço (no .br, o Registro.br). Só o endereço da loja vai para lá. Alguns finais, como o .io, não têm esse registro: aí não dá para saber, e nada aparece.

- Com **menos de 6 meses**, a oferta ganha a etiqueta **Site novo**, em vermelho, e não conta como o menor preço.
- No **Comparar preço**, toque numa loja da internet: a janela mostra o preço, a idade do site e, com a chave do SerpApi, **a loja no Reclame Aqui**: a nota, a reputação, as reclamações e **Ver reclamações**. Na dúvida, o EconomIA diz que não achou.
- Quando não dá para saber (o Google Shopping sem o site, uma loja dentro de uma plataforma, outro final de endereço), a janela diz. Um site antigo não é garantia.

### Primeiro o que não gasta IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/busca-precos.webp" width="260" alt="O cartão Busca de preços"></p>

A busca só chama a IA para o que faltar. A ordem:

1. As lojas perto de casa, pelo OpenStreetMap e, com a chave, pelo Google. Uma vez por semana. Quando o mapa não responde, o EconomIA avisa, e as lojas que você já tem ficam.
2. O site das lojas que vieram sem ele, pelo Brave Search ou pela IA. Uma vez por mês.
3. O preço no site da loja, na busca dela, nas páginas de produto ou na página de ofertas. Nenhuma loja vem pronta: o EconomIA testa o site das que o mapa mostra perto de casa e das que você cadastrou. A página que só mostra o preço num navegador é lida pelo **Leitor de página** do CorrerIA, com ele ligado.
4. A Amazon, o Google Shopping, o Mercado Livre, a Shopee e o AliExpress, com as chaves.
5. O folheto da semana e o Instagram.
6. A IA: as ofertas, os cupons, os marketplaces e o que ainda falta. Dos itens sem preço, ela procura até 8 por busca, e os que ficaram de fora vão na frente na seguinte.

O cartão **Como o EconomIA busca os preços**, no fim de **Mais › Lojas**, traz para cá.

O EconomIA respeita o robots.txt de cada site e não dribla bloqueio. Um endereço que leva à rede da casa não abre.
