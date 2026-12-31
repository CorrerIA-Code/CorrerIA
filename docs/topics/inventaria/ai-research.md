## <img src="../../../apps/inventaria/docs/icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Pesquisas da IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/pesquisas.webp" width="260" alt="As Pesquisas da IA"></p>

**Mais › Pesquisas da IA** junta o que a IA procura na internet: **Novidades**, **Recursos**, **Pareceres**, **Preços de mercado**, **Recalls** e **Manuais**. O **Procurar** do alto olha todas as abas. Em cada uma, **Os que faltam** busca só o que não tem, **Todos** busca de novo, **Parar** guarda o que já veio, e **Apagar pesquisas** limpa.

Tudo usa a IA **Para pesquisar na internet**, com a busca na web ligada. No Home Assistant:

- **Anthropic** e **OpenAI**: nas opções da tarefa de IA, ligue **Enable web search** (na OpenAI, precisa do gpt-4o ou de um modelo mais novo).
- **Google Gemini**: a Pesquisa Google só funciona num assistente de conversa. Ligue **Enable Google Search tool** nele e escolha esse assistente.

### Fotos da internet

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/fotos-busca.webp" width="260" alt="As fotos achadas na internet"></p>

Num item sem foto, **Buscar na internet** procura o produto no site do fabricante e em lojas e mostra as fotos. A escolhida entra como **foto ilustrativa**, com o site de onde veio. Para o seguro, uma foto sua continua valendo mais.

A IA traz também o nome, os detalhes, a categoria e um valor, em **Preencher também**. Só preenche o que está vazio. **Usar só os dados, sem foto** serve quando a busca não acha fotos. A IA recebe só o nome, o começo dos detalhes e a quantidade. O InventarIA baixa fotos apenas de endereços públicos e guarda só a que você escolher. A página que só abre num navegador é lida pelo **Leitor de página** do CorrerIA, com ele ligado. A busca na web da IA pode ter custo à parte.

### Parecer da IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/parecer.webp" width="260" alt="O Parecer da IA"></p>

Na ficha de um consumível, **Avaliar com IA** pesquisa as avaliações de quem comprou, os testes e a página do fabricante. Traz a nota de 1 a 5, um resumo, o preço de hoje, os pontos fortes e fracos, dicas e até 3 outras opções, com as fontes. O parecer fica guardado até o consumível mudar de nome ou de detalhes. Todos ficam em **Mais › Pesquisas da IA › Pareceres**, e **Avaliar consumíveis** avalia vários de uma vez.

### Recursos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/recursos.webp" width="260" alt="Os Recursos"></p>

Na ficha de um eletrônico, de uma utilidade ou de um veículo, **Ver recursos** diz o que o equipamento tem: funções, modos, conexões e ajustes, com a fonte. O mesmo equipamento em outro cômodo ganha os mesmos, sem perguntar de novo. Todos ficam em **Mais › Pesquisas da IA › Recursos**.

### Novidades do produto

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/novidades-item.webp" width="260" alt="As Novidades na ficha de uma TV"></p>

Na ficha de um eletrônico, **Buscar novidades** traz as 3 mais recentes dos últimos 12 meses e o que já foi anunciado: atualizações, modelo novo, recalls e fim de suporte. Cada uma com o tipo, a data e a fonte; sem fonte, não entra. Rumor aparece como **Boato**, e recall fica em destaque, só quando o produto é chamado de volta.

- Quanto mais o nome tiver marca e modelo, melhor a busca. Se não achar, cole o endereço da página de suporte nos **Detalhes**: a IA abre essa página primeiro.
- **Mais › Pesquisas da IA › Novidades** confere os Eletrônicos de uma vez. O que foi conferido nos últimos 7 dias fica para a próxima. O que não estava lá antes vem marcado **Nova** até você abrir. Os que a IA deixou de fora ficam no fim e dá para conferir um por um. O mesmo equipamento em vários cômodos é uma linha só.
- **Apagar** tira as novidades de um equipamento: elas não voltam, e o que sair de novo aparece. **Apagar pesquisas › Apagar novidades** apaga tudo, e elas podem voltar.

Em **Mais › Configurações › Opções › Novidades**:

- **Usar novidades** liga e desliga tudo. Numa instalação nova, começam desligadas.
- **Conferir sozinho**: no **Horário** escolhido (10:00 de início) e **A cada** 7, 15 ou 30 dias, ou **Outro**, de 1 a 365. Quando dá erro, como a cota da IA esgotada, o InventarIA tenta de novo em 6 horas.
- **Avisar no celular**: um aviso quando essa conferência acha algo novo, para quem está em **Quem recebe**. **Testar no meu celular** manda um na hora. Os celulares são os ligados a cada pessoa no Home Assistant, em **Configurações > Pessoas**; um antigo ou um relógio também contam, até você tirar de lá.

### Apps do celular

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/apps-celular.webp" width="260" alt="O cartão Apps do celular"></p>

Ligue em **Mais › Configurações › Opções › Novidades** (desligado de início): as Novidades acompanham também os apps que vocês usam no Android.

1. No app Home Assistant de cada celular, abra **Configurações > Aplicativo complementar > Gerenciar sensores** e ligue **Último app usado**. Sem o Home Assistant, use o aplicativo CorrerIA: **A sua conta › Este celular › Escolher o que os módulos usam**, e ligue **Aplicativos usados**.
2. Abra um app no celular. Nas opções, embaixo da chave, o celular aparece como **Sugestão**, com o app aberto agora: ligue a chave dele. Quem já usava encontra os seus já ligados.
3. Os apps aparecem em **Apps detectados (n)**. Na primeira vez, vêm os dos últimos 10 dias.
4. A chave de cada app diz se ele entra na pesquisa. A sua escolha vale sobre a da IA. Os desligados ficam em **Inativos (n)**.

- **Ver novidades** busca na hora. **Renomear** troca o nome; vazio, volta ao de antes. **Apagar** tira o app, que volta se for usado de novo.
- **Encontrar com IA** adiciona sem esperar o sensor: escolha prints da lista de apps ou cole os nomes, e marque quais entram.
- A IA busca recursos novos, mudanças, planos, preços e fim de recurso. Fica de fora o que é só de outro país, só de teste fechado e o texto genérico da loja.
- **Deixar de fora** tira um app da conferência, e **Acompanhar** traz de volta.

### Apps do computador

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/apps-computador.webp" width="260" alt="O cartão Apps do computador"></p>

Ligue **Usar os apps do computador** no mesmo lugar (desligado de início). **Novo app** adiciona pelo nome, e **Encontrar com IA** lê prints ou nomes colados. Eles ficam em **Seus apps (n)**, com as mesmas regras dos apps do celular. O CorrerIA também lista, adiciona, renomeia, apaga e confere.

### Manual e recall

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/manual-recall.webp" width="260" alt="O cartão Manual e recall"></p>

Num item da casa ou bem com **Marca e modelo** no Editar, **Manual e recall** procura o manual oficial e os recalls no Brasil (a Senacon, os Procons, o fabricante), com as fontes. **Guardar o link do manual** grava o link na ficha, só com esse toque. Trocar a marca ou o modelo tira o link.

Ligue **Usar a busca com fonte** em **Mais › Configurações › Integrações › Manual e recall**. Quem busca é o CorrerIA: precisa do **Usar com o CorrerIA** aqui e, lá, de uma chave com **Dividir com os outros módulos**. Vale a IA de **Para pesquisar na internet**, se ela for uma do CorrerIA; senão, o Gemini de lá.

- **O que sai do InventarIA**: só a marca, o modelo e a categoria. Nunca o nome do item, a observação, o número de série, o IMEI, o cômodo, o valor, as fotos ou quem cadastrou.
- A resposta de cada marca e modelo vale 30 dias. **Buscar de novo** pergunta outra vez.
- Nas abas **Recalls** e **Manuais**, os que têm vêm primeiro. A mesma busca acha os dois, então o **Apagar** de um item vale para os dois.
- **Conferir recalls sozinho** (desligado de início): o **Horário**, o **A cada** (7, 15, 30 dias ou **Outro**, de 1 a 365) e os **Itens por mês** (5, 10, 20, 50 ou **Outro**, até 100). Com o **Avisar no celular**, um recall novo chega a quem está em **Quem recebe**, uma vez só.

### O que ele usa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/o-que-usa.webp" width="260" alt="O que ele usa"></p>

As peças que se trocam num item da casa: o filtro, o refil, o saco, a lâmpada. Ligue em **Mais › Configurações › Opções › O que ele usa**. Cabem 12 por item.

- **Procurar**: a IA pesquisa pela marca e pelo modelo e mostra cada peça com o código, de quanto em quanto tempo se troca e a página de onde saiu. Compare o código com o da peça velha e toque em **Guardar**. Precisa do **Manual e recall** ligado. A resposta vale 30 dias.
- **Nova peça**: escreva à mão o que é, o código e **Trocar a cada**. O lápis corrige ou apaga. Corrigir o código tira a página de origem.
- **O carrinho** põe a peça na lista de compras do EconomIA, com o código no nome. O mesmo botão tira.
- A busca do InventarIA acha o item pelo nome ou pelo código da peça. Um item que vira consumível perde as peças.

### Google Cloud Vision e SerpApi

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/precos.webp" width="260" alt="Os Preços de mercado"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/fotos-internet.webp" width="260" alt="O cartão SerpApi"></p>

Duas chaves opcionais, com cota grátis, em **Mais › Configurações › Integrações**. Funcionam também com **Usar IA** desligado. Só quem administra põe, troca e apaga as chaves; elas ficam só no Home Assistant. O quadro no topo mostra quanto da cota do mês foi usado.

- **Google Cloud Vision** (com fotos grátis todo mês): o **Identificar pela foto** da ficha consulta o Vision primeiro, só com a foto do item. O InventarIA para antes do fim das grátis e volta no dia 1º; em **Mais opções**, escolha quanto usar. O quadro no topo mostra o limite.
- **SerpApi** (com buscas grátis todo mês; o cartão mostra quantas faltam): **Fotos da internet**, pelo Google Imagens, e **Preço de mercado**, com anúncios no Google Shopping e no Mercado Livre.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/tabelas.webp" width="260" alt="O cartão Tabelas"></p>

**O limite do Vision.** O número vem da tabela **Limites do Google**, que o InventarIA busca todo dia. Em **Mais › Configurações › Dados › Tabelas** ficam o dia em que ela foi conferida e a fonte, e **Atualizar agora** busca na hora. Em **Limite de fotos por mês**, escreva o seu, menor ou maior. Sem um número, vale o da tabela. Acima do grátis, o que passar vai para o seu cartão.

O Google não para sozinho no mês: a [cota dele](https://docs.cloud.google.com/vision/quotas) é por minuto, e o alerta de orçamento, em **Faturamento › Orçamentos e alertas**, só avisa por e-mail. Quem segura o gasto é o limite do InventarIA. Se outro programa usa a mesma chave, o que ele gasta não aparece no InventarIA.

**Preço de mercado**: é o preço do meio dos anúncios usados. Com menos de 2 usados, é 70% do preço de um novo, e o texto diz que é uma estimativa. Com menos de 2 anúncios, o InventarIA olha também a Amazon. Ficam de fora os acessórios, os aparelhos com defeito, as peças soltas e o usado que custa menos de um quinto de um novo. Embaixo ficam os **Anúncios**. Cada item usa de 2 a 4 buscas. Uma vez por mês, mais uma pergunta ao Mercado Livre como separar os usados dos novos. Se ele não disser, os anúncios dele ficam de fora, e o texto do preço avisa. Vale na ficha, no **Pôr à venda** e em **Mais › Pesquisas da IA › Preços de mercado**.
