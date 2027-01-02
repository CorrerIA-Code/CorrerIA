## <img src="../../../apps/economia/docs/icons/shopping-cart.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A lista de compras

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/lista.png" width="260" alt="A lista"></p>

No **Agora**, o **cupom** diz quanto a lista dá: cada loja do **Roteiro**, com o valor dela, o total, de quando são os preços e quantos itens estão sem preço. Um toque nele abre o **Roteiro**. Logo depois vem a lista, e as **Oportunidades** ficam embaixo: **Melhor tamanho** e **Itens acabando** mostram só esses itens, já abertos, e **Ver todos** volta. No computador, a lista fica larga, à esquerda, e o resto ao lado dela.

No computador, o campo no alto da lista recebe um item atrás do outro, só com o **Enter**: «detergente, 2 esponjas» põe os dois, com a quantidade.

O **+** abre a janela **Novo item**. Escreva o **Item** e toque em **Adicionar**, ou em **Adicionar e abrir outro**. Embaixo ficam os outros jeitos: **Escolher fotos**, **Colar mensagem**, **Falar**, **Histórico** e **Código de barras**.

Ao lado do nome, a **quantidade**: um número ou uma medida, como «1,5 kg» e «2 dúzias». Escrever «2 detergente» já põe o 2 ali. No que é vendido por quilo, o preço é o do peso; no que vem embalado, o de quantas embalagens dão para ele. Cada um dos outros campos é uma linha que abre no toque:

- **Onde comprar**: mercado, farmácia, pet shop ou **Feira**. O da feira não procura preço e fica num grupo só dele, que sobe para o alto nos **Dias de feira** (**Mais › Configurações › Casa**).
- **Recado**: «o da tampa azul», «bem maduro». Aparece na lista, no **Comprar agora** e no **Mandar a lista**.
- **Quando comprar**: já, **Sem pressa**, **Num certo dia** ou **Todo ano**, num mês.
- **É surpresa até**: os outros veem só «Surpresa de Ana», sem o nome, a foto e o preço, até o dia escolhido. Quem administra consegue ver no banco de dados.

No item que já está na lista, os mesmos campos estão em **Mais ações › Recado e quando**.

**Colar mensagem** separa os itens e mostra a lista para conferir: «traz 2 leites, detergente e pão» vira três itens, com a quantidade. Sem a IA, o EconomIA separa por linha, vírgula e «e». Colar várias linhas no campo **Item** faz o mesmo.

Quando o nome se parece com um da lista, o EconomIA pergunta: «Já há **Leite integral 1 L**. É o mesmo?». **É o mesmo** fica com o que já estava, e **São dois** põe o outro também. Ele nunca junta sozinho. A pergunta vem também nos itens lidos de uma foto ou mensagem, e a IA pergunta na conversa. O que chega da lista do Home Assistant ou de outro módulo entra, e a pergunta aparece em cima da lista. A Vitamina C e a Vitamina D são itens diferentes, e ele não pergunta.

Em cada item da lista:

- **O preço**: toque nele para abrir o produto na loja; sem link, **Procurar** abre a busca da loja. A «economia de» é contra a segunda loja mais barata. O dia dos preços fica embaixo dos similares.
- **O ✓** ao lado de uma loja ou de um tamanho fixa **Sua escolha**, que vale também no Roteiro, no Quanto pagou?, na Conversa e no CorrerIA.
- **O pacote que compensa** aparece embaixo do preço, com quanto a mais sai agora e quanto a menos por litro, quilo ou unidade. **Levar** fica com ele; sem tocar, vale o que você pediu.
- **− e +** escolhem quantas unidades (de 1 a 99). O total, a economia e o Roteiro contam a quantidade. Online, o frete é um só para todas, e a loja mais barata pode mudar com a quantidade.
- **Comprei hoje**: com **Desfazer** e **Quanto pagou?**. Comprou antes? **Foi outro dia**, em **Mais ações**, no **Selecionar** e no fim do **Comprar agora**, pergunta o dia, e o gasto e a conta de quando acaba contam dele.
- **Sou do clube**, quando uma loja cobra menos do sócio: um toque, e o preço do item já muda.
- **Da última vez**: quanto se pagou pelo item, onde e em que dia. Aparece também no **Comprar agora**.
- **Compras**: as que já foram feitas, com o dia, a loja e o preço. Toque em uma para corrigir o dia, o preço, quantos vieram ou a loja, ou para apagar a que não houve. O gasto do mês e a **Reposição** são refeitos, e o aviso tem o **Desfazer**.
- **Achar o preço**, no que ficou sem preço, ou **Buscar de novo**. Dá para tocar em vários: o que não começa na hora fica **Na fila**. No **Buscar ofertas**, a IA procura 8 dos itens sem preço, e o aviso do fim diz quantos ficaram de fora.
- **Tirar da lista** põe o item no **Histórico**, com as compras; um toque ali traz de volta. **Limpar lista**, no fim, tira todos, com **Desfazer**. O item que volta fica **Sem preço** até uma busca nova. O **X** ao lado do preço limpa os preços daquele item em todas as lojas, e o **X** de um item do **Histórico** apaga as compras dele: os dois com **Desfazer**. Nada sai do **Histórico** sozinho: para achar um item antigo, escreva o nome em **Item**.

**Quanto pagou?** vem com a loja e o preço que a lista mostra e as lojas em botões. Com 2 ou mais, o preço é o de cada um. Ele vai para o **Histórico de preços** e para os gastos. A loja pode ficar em branco. Sem conexão, ele espera no aparelho e conta uma vez só, mesmo que a resposta se perca no caminho. O mesmo item em duas lojas no mesmo dia são duas compras.

### Ver como, Agrupar por e Selecionar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/ver-como.webp" width="260" alt="Os itens da lista"></p>

O aparelho lembra:

- **Ver como**: **Completa** (o cartão inteiro) ou **Resumida** (uma linha por item; um toque abre). Embaixo do nome, a loja e, quando é o caso, «Acaba amanhã». No computador há também **Por loja**: cada loja numa coluna, o mais barato de cada item marcado e, no alto, quanto sai tudo em cada uma.
- **Em casa**: o que foi comprado sai da frente, do total e do Roteiro. Volta sozinho quando está para acabar, pelo ritmo das compras ou pela Reposição; antes disso, toque em **Acabou**. O que só foi comprado uma vez ainda não tem ritmo: espera a Reposição, ou alguém dizer **Acabou**.
- **Para mais tarde** e **Sem pressa**: esperam no fim da lista. **Entrar já** e **Quero agora** põem para comprar.
- **Pedidos**: em **Mais › Configurações › Opções › Lista de compras › Quem só pede**, escolha quem pede em vez de pôr. O que essa pessoa puser espera **Pôr** ou **Agora não**, e ela recebe a resposta no celular. O que vem da Alexa entra direto: ela não diz quem falou.
- **Quem pôs**: em **Mais ações**, «Posto por Aurora na terça, pela Conversa».
- **De onde veio o preço**: «Clube» (só para sócio), «Encarte até 24/11», «Encarte vencido» ou «Da internet» (a IA achou: confira na loja). Sem nada, veio do site da loja. Com a última busca há mais de 7 dias, uma faixa diz de quando são os preços, e **Buscar** procura os de hoje.
- **Agrupar por**: **Onde comprar**, **Loja**, **Corredor** ou **Nenhum**.
- **Selecionar**, ou segurar o dedo num item, marca vários. No computador, um clique no primeiro e outro no último com o **Shift** apertado marcam todos entre os dois, e o **Esc** sai. **Comprei hoje** anota em todos. **Alterar** muda o **Onde comprar** e a lista, ou tira da lista. Com **Desfazer**.

### Repetir uma compra

Em **Novo item › Histórico › Compras por dia**, cada compra da casa aparece com o dia, a loja, quantos itens vieram e o total. Toque em uma e em **Pôr tudo na lista**: o que já está na lista vem desmarcado. Nas compras antigas, a loja só aparece se alguém disse quanto pagou.

### Código de barras

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/codigo-barras.webp" width="260" alt="O código de barras"></p>

No Novo item, toque em **Código de barras** e em **Tirar foto**: a câmera lê sozinha. Dá também para digitar os números. A câmera precisa de https ou do app do celular. No Android, vale também o QR Code e o DataMatrix das embalagens novas; no iPhone, use o código de barras.

O EconomIA procura o produto nas lojas, no InventarIA e, depois, nas quatro bases abertas: comida ([Open Food Facts](https://world.openfoodfacts.org)), cosmético ([Open Beauty Facts](https://world.openbeautyfacts.org)), ração ([Open Pet Food Facts](https://world.openpetfoodfacts.org)) e o resto ([Open Products Facts](https://world.openproductsfacts.org)). Os dados delas são de quem colabora, com a licença [ODbL](https://opendatacommons.org/licenses/odbl/1-0/), e só o código sai da casa. O código ajuda a achar exatamente o mesmo produto em outra loja. O código de balança ou da própria loja (os que começam com 2) só vale naquela loja.

### Sugestões ao digitar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/novo-item.webp" width="260" alt="O Novo item"></p>

A partir de 2 letras: primeiro o que já esteve na sua lista, depois os nomes que as lojas usam e uma lista pronta com mais de 6.000 itens. A marca também vale: «vanish» sugere *Tira manchas Vanish*. «Sem» e «zero» são o mesmo.

**Quis dizer…?** aparece quando uma palavra não existe nas lojas: «Álcool de lompeza» vira *Álcool de limpeza*. Toque no nome para trocar. Sem trocar, a busca tenta o corrigido sozinha.

### Listas prontas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/listas.webp" width="260" alt="As listas prontas"></p>

No alto do Agora, **Nova lista** cria quantas você quiser: por exemplo, **Compra semanal** e **Compra mensal**. Com a primeira criada, aparece ali uma barra com cada lista, e os itens que já estavam ali vão para a lista **Compras**. A tela segue a lista aberta, que fica no aparelho. Um item pode estar em mais de uma.

- A lista serve para toda compra: **Comprei hoje** leva o item para **Em casa**. **Acabou** devolve um, e **Começar de novo**, todos.
- Todo item fica numa lista. **Tirar desta lista** tira só dela; sem outra lista, o item vai para o Histórico.
- **Mover itens** leva os marcados para outra lista. **Editar** troca o nome e o ícone. A **Lista padrão** recebe os itens quando ninguém diz a lista. **Apagar lista** não apaga os itens.
- No **Roteiro**, em **Lista**, escolha quais entram. Dá para marcar mais de uma.

**Mandar a lista** monta um texto com o que falta, separado por loja, com os preços e o total. No celular, abre o compartilhar; no computador, copia. **Imprimir**, ao lado, baixa uma folha de letra grande para riscar, com um quadradinho em cada item, por loja, em duas colunas.

### Lista por voz

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/lista-voz.webp" width="260" alt="A Lista do Home Assistant"></p>

Em **Mais › Configurações › Integrações › Lista do Home Assistant**, escolha a lista de tarefas que o EconomIA acompanha, como a **Lista de compras**:

- O que você pedir ao Assist aparece no Agora em até um minuto. O que você adiciona aqui, ou pelo CorrerIA, vai para lá, e os itens que estão acabando entram sozinhos (dá para desligar as duas coisas).
- Concluir lá conta como **Comprei hoje**, e o contrário também. Marcou por engano? Reabra no mesmo dia, e tudo volta.
- Apagar ou trocar o nome de um lado vale no outro. Quem apaga quase tudo lá de uma vez espera uns 3 minutos para sair daqui: pode ser só o Home Assistant reiniciando.
- **Com a Alexa**: a integração **Alexa Devices** do Home Assistant (2026.7 ou mais novo) traz a lista de compras dela. O **Como usar a lista da Alexa**, no mesmo cartão, tem os passos. O EconomIA acompanha uma lista por vez.
- O **Google Tasks** também serve, pela integração do Home Assistant, que a atualiza sozinho.

### Já tem em casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/lista-opcoes.webp" width="260" alt="As opções da lista"></p>

Liga sozinho quando o InventarIA está ligado ao EconomIA, e desliga em **Mais › Configurações › Opções › Lista de compras**. O item que já existe no InventarIA diz quantos há e em que cômodo («Tem 2, no Escritório»), com o **Tirar da lista** ao lado. O nome tem de começar pela mesma palavra: «Café» não acha o «Moedor de café». Dos consumíveis, contam os que duram mais de uma semana. Se acabou e ninguém tirou do InventarIA, a linha aparece do mesmo jeito.

### O que cada um não pode comer

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/alergias.webp" width="260" alt="O aviso de alergia, no item"></p>

Em **Mais › Configurações › Casa › O que cada um não pode comer**, diga, por pessoa, o que ela **Não pode** e o que só **Evita**: leite, glúten, amendoim, carne, açúcar, sal e outros. **Outras** aceita qualquer palavra. Sem um nome, vale para a casa toda.

- A lista, as Ofertas e o **Escolher a marca** avisam: «Tem leite: Beto não pode». O que a casa toda não pode some das Ofertas e não entra na busca. O que é só de uma pessoa avisa e continua à vista.
- Em vermelho, «Tem leite: Beto não pode»: o nome já diz, ou o produto do código de barras tem. «Pode ter traços de amendoim»: é o que a embalagem declara. «Costuma ter leite e glúten»: varia de uma marca para outra. «Leia o rótulo por causa de Beto»: a base não sabe.
- O açúcar, o sal e a gordura vêm da tabela da embalagem, só nos itens com código de barras: «Tem muito sal: Carla evita».
- Com o CronologIA, as **Alergias** de cada pessoa aparecem aqui sozinhas e se mudam lá.
- Os avisos ligam sozinhos quando alguém tem algo marcado. Para não ver, desligue **Avisar o que alguém não pode comer**, em **Mais › Configurações › Opções › Lista de compras**.
- Quem diz o que há no produto é o nome do item e o [Open Food Facts](https://world.openfoodfacts.org), uma base aberta feita por voluntários. Para a internet vai só o número do código. Sem a informação, o aviso é «Leia o rótulo». Não é conselho de saúde: sem aviso não quer dizer que pode.

## <img src="../../../apps/economia/docs/icons/camera.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Foto do que vocês compram

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/foto-compra.webp" width="260" alt="A foto da última compra, em cada item"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/foto-grande.webp" width="260" alt="A foto aberta, com o preço, a loja e o dia"></p>

Ligue em **Mais › Configurações › Opções › Lista de compras** (desligado de início). Cada item mostra uma foto pequena do que foi comprado da última vez. Um toque abre grande, com o preço pago, a loja e o dia.

- Ela vem do consumível no InventarIA: o item «Xampu» acha o «Xampu Lume 400 ml» de lá.
- **Preciso hoje**, em **Mais ações**: para o que não pode esperar. Mostra as lojas da rua que têm o preço do item ou vendem aquele tipo de coisa, da mais perto para a mais longe, com o horário, o **Ligar** e o **Mapa**. As fechadas ficam no fim. Não é a mais barata: essa está no próprio item. Na Conversa, escreva «preciso de dipirona agora».
- **Mudar o nome**, em **Mais ações**, corrige o nome do item. As compras, o que se pagou e a conta de quando acaba continuam com ele.
- **A sua foto**: em **Foto**, no Novo item, ou em **Pôr foto**, em **Mais ações**. Ela vale no lugar da outra. **Tirar a foto** tira. Ela entra no **Criar backup**, mas não no **Exportar**. Depois de um **Começar do zero**, **Restaurar uma versão** traz os itens com a foto.

## <img src="../../../apps/economia/docs/icons/heart.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Amados e odiados

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/amados.webp" width="260" alt="O que vocês amam, com a conta contra o mais barato"></p>

O EconomIA lê o que vocês marcaram no InventarIA com **Amei** e **Odiei**. Ligue **Consumíveis do InventarIA** em **Mais › Configurações › Opções › Reposição**.

- **Amados**: o item parecido ganha o coração, o porquê e a conta contra o mais barato: «O que vocês amam sai R$ 5,49 (Mercado Solaris), 17% a mais que o mais barato: R$ 4,69.»
- **Odiados**, um produto ou uma marca: nunca são sugeridos, e o preço do item é o do próximo mais barato. Só há o odiado? O item diz. Se o item da lista já diz a marca odiada, ele continua: foi você que pediu.
- No **Novo item**, o EconomIA mostra o que vocês amam que bate com o nome e avisa de um odiado.
- Com o InventarIA fechado, vale a última leitura, por até 7 dias.
