## <img src="../../../apps/economia/docs/icons/database.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Mais fontes de preço (opcional)

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/fontes.webp" width="260" alt="As Mais fontes de preço"></p>

O EconomIA já procura os preços sem nada disto. Quem quer mais liga um destes serviços em **Mais › Configurações › Integrações › Mais fontes de preço**, cada um com uma chave sua. Cada linha diz **Ligado**, **Desligado** ou **Com erro** (a chave foi recusada ou falta autorizar). Só quem administra troca as chaves, que ficam só no EconomIA; as outras pessoas veem, testam e mudam as opções.

### SerpApi

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/serpapi.webp" width="260" alt="A chave do SerpApi"></p>

Os preços da Amazon, do Google Shopping e do Mercado Livre e a nota do Reclame Aqui, sem IA. Crie a chave no [SerpApi](https://serpapi.com/users/sign_up?plan=free): o plano grátis dá buscas todo mês, e o cartão mostra quantas faltam. Cada item que falta comprar gasta uma busca na Amazon, uma no Google Shopping e uma no Mercado Livre, nos que estiverem ligados; o já comprado fica com o preço de antes. O preço fica guardado por 12 horas. A nota de cada loja gasta uma ou duas e vale 30 dias. Desmarcar a Amazon ou o Mercado Livre em **Mais › Lojas**, na aba Online, para de procurar. No Mercado Livre, só produtos novos: uma vez por mês, mais uma busca pergunta a ele como separar os novos dos usados. Se ele não disser, os preços dele ficam de fora, e o cartão avisa.

### Shopee

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/shopee.webp" width="260" alt="As chaves da Shopee"></p>

O App ID e a senha da Open API, em affiliate.shopee.com.br, Open API. Os preços vêm direto da Shopee, sem IA, com «+ frete».

### AliExpress

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/aliexpress.webp" width="260" alt="As chaves do AliExpress"></p>

O **App Key** e o **App Secret** da API de afiliados. Crie a conta em portals.aliexpress.com, entre em openservice.aliexpress.com com ela, cadastre-se como desenvolvedor afiliado e crie um app. É grátis; a aprovação pode levar alguns dias. Entram só os produtos com 90% ou mais de avaliação positiva.

### Brave Search

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/brave.webp" width="260" alt="A chave do Brave Search"></p>

Acha o site das lojas que o mapa trouxe sem ele, sem IA. Crie a chave em api-dashboard.search.brave.com, no plano **Search**. O Brave pede um cartão e dá um crédito por mês. Cada loja sem site gasta uma, e a resposta fica guardada por 30 dias. O EconomIA conta as buscas que fez no mês; quanto é o crédito e quanto resta, o site do Brave mostra.

### Instagram

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/instagram.webp" width="260" alt="A chave de acesso do Instagram"></p>

Muito mercado do bairro posta o encarte só no Instagram. O EconomIA olha os posts de oferta dos últimos 8 dias das lojas que você acompanha, pela API oficial, e a IA de fotos lê cada um uma vez. O encarte vale até o dia que está escrito nele. Precisa da IA e dos **Folhetos** ligados. Uma vez só:

1. **Conta profissional no Instagram**: no app, perfil > ☰ > Tipo de conta e ferramentas > Mudar para conta profissional.
2. **Página no Facebook ligada a ela**: crie uma página, que pode ser vazia, e conecte a conta em Contas vinculadas > Instagram.
3. **App da Meta**: em developers.facebook.com, Meus apps > Criar app, escolha «Outro» e «Empresa». Ele fica em modo de desenvolvimento, só para você.
4. **Chave de acesso**: em developers.facebook.com/tools/explorer, peça um token de usuário com `pages_show_list`, `pages_read_engagement`, `instagram_basic`, `instagram_manage_insights` e `business_management`, e marque a página e a conta.
5. **Chave que dura**: em developers.facebook.com/tools/debug/accesstoken, «Estender token de acesso» dá uma que vale mais tempo: o teste do cartão diz até quando. Para uma que não vence, crie um usuário do sistema em business.facebook.com, dê a ele a página e a conta e gere a chave com validade «Nunca» e as mesmas permissões, mais `ads_read`.
6. No cartão, abra o **Instagram**, cole a chave e toque em **Salvar e testar**. O teste diz até quando ela vale, e a busca avisa quando ela para de valer. Com a chave nova, a busca seguinte já lê as lojas.

O @ de cada loja vem do mapa ou de você, em **Adicionar site**, na loja. Só contas comerciais ou de criador podem ser lidas.

### Mercado Livre: categorias

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/mercado-livre.webp" width="260" alt="O Mercado Livre conectado, para quem já tem a chave"></p>

Só para quem já tem a chave de desenvolvedor: o Mercado Livre recusa os cadastros novos, e sem ela a linha não aparece. O EconomIA pergunta em que categoria ele poria cada nome, para conferir o produto. Não lê nada da sua conta.

1. No DevCenter, `https://developers.mercadolivre.com.br/devcenter`, abra a sua aplicação.
2. Em **URIs de redirect**, ponha `https://www.google.com`. Em **Fluxos OAuth**, deixe o **Authorization Code** e marque o **Refresh Token**; o PKCE, não.
3. Em **Negócios**, marque **Mercado Livre**. Nas **Permissões**, **Leitura** em Usuários e **Sem acesso** nas outras. Os avisos, desmarcados.
4. No cartão, abra o **Mercado Livre**, cole o App ID e a Chave secreta, com a mesma URL de retorno, e toque em **Salvar**.
5. Toque em **Autorizar no Mercado Livre** e aceite. Copie o endereço inteiro da página que abrir (tem `code=TG-…`), cole e toque em **Conectar**. O código vale só alguns minutos.

## <img src="../../../apps/economia/docs/icons/map.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Mapas e trânsito (opcional)

O tempo de carro no Roteiro, a hora de sair do CronologIA e as lojas pequenas do bairro. Ficam num cartão só deles, em **Mais › Configurações › Integrações › Mapas e trânsito**, cada um com uma chave sua.

### TomTom

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/tomtom.webp" width="260" alt="O TomTom nas Mais fontes de preço"></p>

O tempo de carro com o trânsito de agora, sem o Google e sem cartão. Serve para a **Hora de sair do CronologIA** e para a melhor ordem do Roteiro.

1. Crie uma conta grátis em [developer.tomtom.com](https://developer.tomtom.com/).
2. No painel da conta, copie a chave.
3. Em **Mais › Configurações › Integrações › Mapas e trânsito › TomTom**, cole e toque em **Salvar e testar**.
4. Para o aviso do CronologIA, ligue ali mesmo **Hora de sair do CronologIA**, desligada de início.

- O plano grátis dá consultas todo mês, umas de endereço e outras de caminho. O EconomIA conta as suas. Quando um dos tipos se aproxima do fim, ele para de usar esse tipo até o dia 1º. O cartão mostra quantas faltam. Em **Mudar os limites do mês**, só para quem administra, escolha quanto usar do que é de graça ou ponha o seu número. Sem um número, vale o da tabela **Limites do TomTom**.
- O TomTom procura endereços. Escreva o **Local** com a rua, o número e a cidade; só o nome do lugar pode não ser achado. Com a chave do Google também posta, o Google procura o que o TomTom não achou.
- Os termos do TomTom não deixam guardar as respostas: o EconomIA pergunta de novo a cada vez.
- Para fora vão só o texto do **Local**, onde fica a casa e, no Roteiro, onde ficam as lojas. Os dados são © TomTom.

### Google Places

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/docs/google-places.webp" width="260" alt="Os limites do mês, no Google Places"></p>

Acha as lojas pequenas do bairro e o site delas. Crie uma chave da **Places API (New)** em console.cloud.google.com, em APIs e serviços. O Google pede cartão cadastrado e dá uma cota grátis por mês. O EconomIA para antes de ele cobrar.

- **De carro, pelo Routes**: ative também a **Routes API** e inclua na restrição da chave. O Roteiro mostra os km, o tempo e a melhor ordem. A casa vai só como o ponto de partida.
- **Hora de sair do CronologIA** (desligada de início): a mesma do TomTom, com o trânsito do Google. O EconomIA manda ao Google só o **Local** e o endereço da casa.

**Os limites do mês.** O Google conta cada tipo de pedido à parte, e o cartão mostra quanto você já usou de cada um. O EconomIA para antes do fim do que é grátis e volta no dia 1º. Quanto usar, você escolhe em **Mudar os limites do mês**: se nenhum outro programa usa a chave, pode ir até 100%.

- **Procurar lojas**, com o site delas.
- **Achar endereços**, para a Hora de sair.
- **Caminho de carro**: a melhor ordem e a Hora de sair.
- **Distância até as lojas**: cada loja conta uma.

Quando um para, e como mudar:

- Parou o **Procurar lojas**: o OpenStreetMap continua achando, e as lojas que você já tem ficam.
- Os números vêm da tabela **Limites do Google**, que o EconomIA busca todo dia. Veja o dia dela em **Tabelas**.
- Em **Mudar os limites do mês**, escreva o seu, menor ou maior. Sem um número, vale o da tabela. Acima do grátis, o que passar vai para o seu cartão.
- Se outro programa usa a mesma chave, o que ele gasta não aparece aqui.

**Como travar dentro do Google**, que é o que protege o cartão também dos outros programas:

1. No [console do Google Cloud](https://console.cloud.google.com/iam-admin/quotas), abra **IAM e administrador › Cotas** e escolha o projeto da chave.
2. Ache a **Places API (New)** e a **Routes API** e baixe a cota **por dia** de cada pedido. Divida por 31 o grátis do mês, que está na fonte dos **Limites do Google**, em **Tabelas**.
3. Passou da cota do dia, o Google recusa os pedidos até o outro dia. Uma busca de lojas grande pode parar no meio.

O **alerta de orçamento**, em **Faturamento › Orçamentos e alertas**, só avisa por e-mail: ele não para nada. O orçamento que trava o gasto não vale para o Maps.
