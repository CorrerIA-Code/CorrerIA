# Mudanças

## 1.267.8

- **Colar do Excel**: as células copiadas de uma planilha entram na **Conversa** como texto, não como imagem.
- **Nova foto**: com o teclado num campo, as células copiadas vão para ele. Uma foto colada continua entrando como foto.

## 1.267.7

- **Conversa**: num computador lento, o teclado não volta mais para a caixa de escrever depois que você já tocou em outro lugar.

## 1.267.6

- **Nomes compridos**: aparecem inteiros nas barras dos Gráficos e do Relatório e em **Quem recebe**.

## 1.267.5

- **Gráficos**: o módulo guarda os números de todos os meses. Antes, o mais velho saía depois de 3 anos.
- **Nomes compridos**: o do item vendido, o do que vai à venda e o da nota pendente aparecem inteiros.
- **Tarefa do ResolvIA**: aceita mais de 10 itens.
- **Relatório impresso**: com o tema escuro, sai com a letra preta.
- **Editar perguntas**: dá para ver onde o teclado está.
- **Opções da casa escolhidas no CorrerIA**, como o **Não avisar entre**: valem aqui também no Home Assistant.

## 1.267.4

- **Falar sem a IA**: «2 mil e 500 reais» vira dois mil e quinhentos. Antes, virava 500.
- **Ficha do item**: trocou o modelo, somem o manual e o recall do modelo de antes.
- **Configurações**: o que você escreve não some quando outro aparelho muda o inventário.
- **Dois toques seguidos**: em **Quem recebe** e em **Nunca controlar**, valem os dois.
- **Fotos do cômodo**: a legenda e a capa mudadas em seguida valem as duas.
- **Gráficos**: uma casa ainda sem valores não mostra mais uma frase sem sentido.
- **Conversa**: a **Nova conversa** espera a resposta que está vindo. Falar não apaga o que você escreveu, e a foto que ainda abria fica para a próxima mensagem.
- **Microfone da Conversa**: desliga ao fechar.
- **Ver backups**: mostra todos os que estão guardados. Antes, só os 10 mais novos.
- **Quem abre este módulo**: a escolha aparece no toque.
- **Sobre**: nas novidades, o R$ fica sempre junto do número.

## 1.267.3

- **Preço sem os centavos**: um preço como «1.250» é lido como mil duzentos e cinquenta reais, na foto do item e na pesquisa do preço de usado.
- **Recall e novidades**: o aviso sai de novo se nenhum celular recebeu.
- **Nota do e-mail**: sugere o valor de todas as unidades do item.
- **Nota com mais de 40 produtos**: diz quantos códigos ainda faltam.
- **Apps detectados**: entram também os usados enquanto o Home Assistant não respondia.
- **Nomes compridos**: o consumível aparece como já na lista de compras, e o produto odiado é reconhecido.
- **Consumíveis pela IA**: ela acha os da categoria Outros.
- **SerpApi**: a conta de buscas recomeça no dia em que o plano renova.
- **Conversa**: sabe que filmes, séries, jogos e livros são com o OdisseIA.
- **Respostas compridas da IA**: chegam inteiras. Antes, paravam no meio.
- **Versões anteriores**: a cópia feita antes de uma mudança não some mais quando outra é feita no mesmo segundo.

## 1.267.2

- **Dois toques seguidos**: em **Adicionar**, criam um cômodo só. Em **Mover** e **Tirar da venda**, não mostram mais um erro que não existiu.
- **Nova categoria**: só pergunta se quer salvar quando há algo escrito.
- **Duas pessoas com o mesmo primeiro nome**: pedir algo à IA para uma delas pergunta qual é. Antes, ela pegava a primeira.
- **Lançar no GerencIA por aqui**: segue a mesma regra de quem abre o GerencIA.
- **Conversa**: tocar numa pergunta pronta não apaga o que você estava escrevendo.

## 1.267.1

- **Backup e Exportar**: levam também as fotos dos itens vendidos.
- **Duplicar pela Conversa**: a cópia do item vai com a marca e o modelo.
- **Backup sozinho e Versões anteriores**: voltam a funcionar depois que um relógio adiantado é acertado. Antes, paravam até a data errada chegar.

## 1.267.0

- **Fotos da internet**, com o **SerpApi**: vêm do Google do país da casa, o **País** do Home Assistant ou do site. Sem ele, é o Brasil. O **Preço de mercado** continua do Brasil, em reais.
- **Segurança das chaves**: cada chave e cada login só saem para o endereço do próprio serviço. Se alguém tentar mandar o pedido para outro lugar, nada vai junto.

## 1.266.0

- **Tabela FIPE sem o código**: num veículo, toque em **Escolher marca e modelo** e escolha a marca, o modelo e o ano. Vale para carros, motos e caminhões, e a IA também acha pelo nome.
- **Fotos e anexos**: cada item guarda quantos você quiser. Antes, paravam em 12 fotos e 6 anexos, e o que vinha a mais pelo CorrerIA sumia sem aviso.
- **Juntar**: vale para dois ou mais itens, e as fotos e os anexos de todos ficam. Antes, eram de 2 a 6, e o que não cabia ficava de fora.
- **Novidades**: aparecem todas as que a pesquisa achou, e um **recall** não fica mais atrás de três atualizações. As dispensadas também ficam lembradas.
- **Apps do celular e do computador**: entram quantos você tiver, e a leitura por foto vai em partes, com quantos prints quiser. Se uma parte não for lida, a tela diz.
- **Notas fiscais**: a IA completa e separa por categoria todas as linhas, e uma nota já lançada nunca é esquecida.
- **Etiquetas, peças de reposição, apps escolhidos e nomes de quem pegou emprestado**: ficam todos.
- **Conversa**: pode mandar quantas fotos e PDFs quiser. A IA cadastra e muda de cômodo quantos itens você pedir.
- **Nomes e textos**: nomes de até 200 letras e textos de até 4.000 em todos os campos.
- **Sensores**: a lista vai inteira até o tamanho que o Home Assistant guarda. O que não couber aparece contado em **mais**.
- **Google Cloud Vision**: em **Mais opções**, escolha quanto usar das fotos grátis do mês, de 10% a 100%. De início, 90%.
- **Falar**: em **Falar › Mais opções**, escolha por quanto tempo o microfone ouve de uma vez, de 1 a 5 minutos. De início, 2.
- **Fotos novas**: em **Onde ficam os dados › Mais opções**, escolha guardar menor (1.200 pixels), normal (1.600) ou maior (2.400), para ler a letra miúda.
- **Conversa**: a IA lembra da conversa inteira, e não só das últimas mensagens. Numa muito comprida, saem as mais velhas.
- **A IA e as listas compridas**: a busca de itens, as novidades e os vendidos dizem quantos há e trazem o resto, uma parte de cada vez.
- **Anotações do MemorIA**: a folha comprida aparece inteira na ficha do item.
- **Escrever logo que a janela abre**: numa categoria nova, as primeiras letras não somem mais.
- **Garantia**: escolha quantos dias antes avisar a garantia que vence e o prazo de devolver, em **Opções › Garantia**. As **Garantias vencendo** do Agora e do CorrerIA usam o mesmo prazo. O gráfico tem o dele, até 2 anos à frente.
- **Itens valiosos**: escolha em **Opções** a partir de quanto um item entra nos **Valiosos sem foto**, nos Gráficos, no PDF e no CorrerIA.
- **Foto e fala**: a foto da estante com 40 coisas traz as 40, e a fala também. Antes, vinham 25, sem dizer que faltou. Se a IA deixar algo de fora, a tela avisa e pede outra foto.
- **Backup na pasta share**: em **Mais opções**, escolha de quantos em quantos dias o backup sozinho é criado, quantos ficam e quanto espaço deixar livre. As **Versões anteriores** também têm o quantas guardar.
- **Apagados**: ficam o tempo que você escolher, de 7 dias a **Sempre**, com as fotos e os anexos. E ficam todos: antes, eram só os 300 mais novos, e quem apagava uma lista grande perdia os primeiros sem aviso.
- **Uso da IA**: pode ficar guardado por mais tempo, até **Sempre**, em **Onde ficam os dados › Mais opções**.
- **Memória da IA**: cabem quantas frases você quiser. Antes, paravam em 60. O cartão diz quanto elas gastam em cada pergunta.
- **Fotos e PDFs pelo CorrerIA**: vão quantos couberem no tamanho de um pedido. Antes, eram no máximo 5.
- Os números de início são os de sempre: quem não mexer não nota diferença.

## 1.264.18

- **Consertos**: o botão do WhatsApp de quem consertou usa o código do país da casa. Precisa do ResolvIA 2.212.0. O nome e o que foi feito vêm inteiros.

## 1.264.17

- **Relatório e Gráficos**: o número dos quadrinhos no mesmo tamanho dos outros módulos.

## 1.264.16

- **Pilhas fracas**: seguem o número escolhido no CorrerIA, em **Configurações › Opções › Avisos › Avisar a bateria com**. Sem o CorrerIA, continua em 20%. Precisa do CorrerIA 1.241.0.
- **Por dentro**: o endereço por onde o Google manda as páginas da pesquisa vem de uma tabela, que muda sem atualizar o módulo.

## 1.264.15

- **Medidas acertadas** no Sobre, nas opções e no **Fechar tudo** da busca.

## 1.264.14

- **Por dentro**: o visual e os ícones que se repetiam nos módulos têm um código só. Nada muda na tela nem no que está guardado.

## 1.264.13

- **Vendidos**: ficam todos, com o valor, o dia e as fotos. Antes, na 501ª venda, a mais velha saía. Pela Conversa, a IA acha também uma venda antiga.
- **Nota fiscal**: entram todas as linhas da nota. Antes, só as 120 primeiras. O **Completar nomes** também vai até o fim, em partes.
- **Nota que falta lançar**: ela espera por você, mesmo com muitas outras lidas depois.
- **Casa grande**: os outros módulos recebem todos os itens e todos os consumíveis. Antes, o EconomIA não via do 501º consumível em diante.

## 1.264.12

- **Anotações no MemorIA**, na ficha de um item: com muitas, aparecem as 10 mais novas e o **Ver todas**. Antes, as que passavam de 30 não apareciam. Precisa do MemorIA 1.155.0.

## 1.264.11

- **Opções**: o que é de uma opção desligada agora some das telas e das respostas. Nada é apagado: ligou de novo, volta como estava.
- **Itens da casa desligados**: as perguntas prontas da Conversa não falam mais de cômodos nem de itens. No lugar, aparecem as dos bens e dos consumíveis. A linha do Relatório, no Mais, também não fala de cômodos. As **Categorias** e as **Vendas** falam de bens. O **Relatório** e o PDF não mostram mais «0 itens em 0 cômodos». Sem os bens também, as **Vendas** saem do Mais.
- **IA desligada**: o **Odiar marca ou produto** não fala mais de IA, e o CorrerIA não mostra mais o parecer da IA sobre um consumível.
- **Novidades desligadas**: a Conversa não usa mais as novidades conferidas antes.
- **Cartão IA**: só cita o Claude, o Gemini e o ChatGPT do CorrerIA com o **Usar com o CorrerIA** ligado.
- **Manual e recall**: sem o **Usar com o CorrerIA**, o cartão não aparece mais nas Integrações. Antes, só servia para mandar ligá-lo.

## 1.264.10

- **Por dentro**: os nomes das classes e das medidas das telas passaram para o inglês. Nada muda na tela nem no que está guardado.

## 1.264.9

- **Por dentro**: o que este módulo fazia igual em mais de um lugar passou a ter um código só. Nada muda na tela nem no que está guardado.

## 1.264.8

- **Por dentro**: a lista das versões dos serviços de fora, que o InventarIA divide com os outros módulos, cresceu. Nada muda na tela nem no que está guardado.

## 1.264.7

- **Google Vision**: o texto do limite diz que quem segura o gasto é o limite daqui.
- **Integrações**: quando falta atualizar outro módulo, o aviso diz só qual, sem o número da versão.
- **Falar**: a escolha de quem escreve o que você fala agora se chama **Passar a fala para texto**.

## 1.264.6

- **Por dentro**: o que este módulo fazia igual aos outros passou a ter um código só. Nada muda na tela nem no que está guardado.

## 1.264.5

- **Identificar pela foto**: se o Google mudar a versão do Vision, o InventarIA segue sem esperar uma versão nova.
- **IA**: quando ela recusa um pedido, entre aspas aparece só o que ela disse, sem o número do erro na frente. Se ela demorou demais, a tela diz que a IA não respondeu.
- **Preços de mercado** e **Novidades**: com a IA fora do ar ou recusando os pedidos, a pesquisa de vários itens para, em vez de tentar um por um.
- **Integrações**: no celular mais estreito, **Padrão do Home Assistant** aparece inteiro na caixa **Para conversar**.

## 1.264.4

- **Como faço para…?**: o prazo de devolver e o de reclamar de um defeito são os que a ficha mostra, da tabela **Prazos do Código do Consumidor**.

## 1.264.3

- **Textos**: muitas frases ficaram mais curtas e dizem o que fazer. O cartão **Cotas das integrações** agora se chama **Limites das integrações**, e **Baixar banco** virou **Baixar banco de dados**.
- **Anotações no MemorIA**: o aviso de que falta ligar mostra o nome certo da chave, **Equipamentos do InventarIA**.

## 1.264.2

- **Por dentro**: os nomes do código passaram para o inglês. Nada muda na tela nem no que está guardado.

## 1.264.1

- **Telas**: os cartões que aparecem em mais de um módulo, como **IA**, **Falar** e **Exportar**, ficaram com a mesma letra, os mesmos campos e a mesma cor de fundo nos oito.
- **Ícones**: a mesma coisa tem o mesmo desenho em todos os módulos. O lápis é editar, o sino é o aviso no celular e a porta é o cômodo.

## 1.264.0

- **Apps do celular**: você escolhe de quais celulares vêm os apps, em **Configurações › Opções › Apps do celular**. O celular que diz qual app está aberto aparece como sugestão.
- **Quem já usava**: os seus celulares já vêm ligados.
- **Pilha dos aparelhos**: o tipo da pilha vem de qualquer sensor que o diga, e não só do Battery Notes.
- **Pelo CorrerIA**: «usa também o celular do Beto nas novidades dos apps».

## 1.263.0

- **Separar por categoria**: os códigos fiscais que dizem se um produto é de pets, limpeza ou casa vêm de uma tabela, que se atualiza sozinha. O que você já escolheu para um produto continua valendo mais.
- **Tabelas**: a nova **Códigos fiscais dos produtos** aparece em **Mais › Configurações › Dados › Tabelas**, com o dia e a fonte.

## 1.262.4

- **IA**: quando a IA recusa um pedido, por limite, falta de crédito ou queda, o aviso com o motivo volta a aparecer. Desde a 1.260.0, vinha só um erro.
- **Código de barras**: quando o endereço ou o limite das bases de produtos muda, o InventarIA acompanha sozinho, sem esperar uma versão nova.

## 1.262.3

- **Nota fiscal**: a janela mostra o nome de todas as formas de pagamento e de todas as bandeiras de cartão. Um código que o InventarIA não conhece aparece como **Outra forma**.
- **Crédito em loja**: uma nota paga assim não vem mais marcada como cartão de crédito.

## 1.262.2

- **Preço de mercado**: quais anúncios do Mercado Livre são usados, é ele que diz. Se um dia não disser, eles ficam de fora, e o texto do preço avisa.

## 1.262.1

- **Telas**: os espaços entre campos e botões e o tamanho dos ícones ficaram iguais nos oito módulos.

## 1.262.0

- **Quanto dura cada tipo**: em **Mais › Configurações › Opções**, ponha quantos anos dura cada categoria. O **Consertar ou trocar?** usa o seu número na hora.

## 1.261.1

- **Relatar problema**: o formulário do GitHub abre com o módulo, a versão, o aparelho e como o CorrerIA está instalado.

## 1.261.0

- **Tabela FIPE**: quando a BrasilAPI não responde, o valor vem de uma segunda fonte. Se nenhuma responde, a ficha mostra o último valor com o dia em que foi lido.
- **SI5 Global**: o limite de consultas do dia é o que ela informa, também num plano pago. Um código de barras que ela não conhece não gasta mais consulta.
- **IA**: quando ela recusa um pedido e o InventarIA não sabe explicar por quê, aparece a resposta dela entre aspas, do jeito que veio, muitas vezes em inglês.
- **Manual**: imagens novas da nota fiscal passo a passo, das novidades de um item e do que os outros módulos mostram nele.

## 1.260.0

- **IA**: quando ela recusa um pedido, a mensagem diz o motivo: o limite, o crédito que acabou, um pedido grande demais ou ela fora do ar. Sem um motivo conhecido, aparece o que a própria IA disse.

## 1.259.0

- **Nota fiscal**: onde cada estado mostra a nota pela chave vem de uma tabela, da lista das secretarias da Fazenda, e se põe em dia sem versão nova. O Amapá entra na lista, e Goiás, Rio Grande do Norte, Roraima e Tocantins, que mudaram de endereço, já estão com o de hoje. O dia e a fonte ficam em **Mais › Configurações › Dados › Tabelas**.

## 1.258.0

- **Falar**: embaixo do Gemini, a frase diz também o que o Google faz com o áudio no nível pago.

## 1.257.0

- **Devolver**: os dias para devolver e para reclamar de defeito vêm de uma tabela. Se a lei mudar, o prazo novo chega sem versão nova.
- **Tabelas**, em **Mais › Configurações › Dados**: agora também com os prazos do Código do Consumidor, o dia e a fonte.

## 1.256.0

- **As mesmas cores em todos os módulos**: o texto, o cinza, o vermelho do que venceu e o verde do que está funcionando agora são iguais nos oito, no claro e no escuro. Os títulos e os números também têm o mesmo tamanho.

## 1.255.0

- **A Memória da IA volta**: nas versões de 29/12/2026, ela aparecia vazia. Nada foi apagado: volta sozinho ao atualizar, junto com o que você escreveu depois.
- **Google Cloud Vision**: para antes de cobrar, com um limite que você pode mudar.
- **Tabelas**, em **Mais › Configurações › Dados**: o dia e a fonte do que muda por decisão de fora.

## 1.254.0

- **Fotos da internet**: acha fotos também na página que só aparece num navegador, com o **Leitor de página** ligado no CorrerIA.
- **Computador lento**: a tela espera o campo ficar pronto antes de pôr o cursor nele.

## 1.253.0

- **No computador, é só digitar**: cada tela já abre com o cursor no **Procurar**, e cada janela, no primeiro campo. No celular, o teclado continua abrindo só quando você toca num campo.
- **Navegador antigo**: a tela volta a abrir nele.

## 1.252.0

- **Nota fiscal grande**: o InventarIA diz quantos códigos de barras faltam procurar, para você tentar de novo em um minuto.

## 1.251.1

- **OpenRouter pelo CorrerIA**: as IAs grátis do OpenRouter entram na lista de IAs quando a chave está no CorrerIA.

## 1.251.0

- **Nota fiscal**: entra também a de empresa nova, com letras no CNPJ, pela chave, pelo leitor de código de barras e pelo link. Uma nota já lida não entra duas vezes.

## 1.250.0

- **Colar mensagem**, no Novo item: cole «chegou a cafeteira, 350 reais, na cozinha», e a IA preenche o nome, os detalhes, a categoria, o valor, o cômodo e o dia em que chegou. Você confere antes de adicionar, e o **Desfazer** volta tudo.
- **Módulos**: as telas, os avisos, a IA e o manual dizem «módulos» no lugar de «apps», e o nome do módulo no lugar de «o app».
- **Nomes que mudaram**: **Cor do módulo**, **Quem abre este módulo** e, no **Sobre**, **Os módulos**. **Apps do celular** e **Apps do computador** continuam com o mesmo nome.
- **Campos**: a borda ficou mais forte, no tema claro e no escuro, para ver onde se escreve.

## 1.249.0

- **Gráficos**: o leitor de tela lê o valor de cada mês.
- **Mudar a ordem pelo teclado**: numa linha que se arrasta, **Alt** com as setas leva a linha para cima ou para baixo. **Alt+Delete** toca na lixeira dela.
- **Leitor de tela**: as janelas dizem o nome e recebem o foco ao abrir, e as escolhas dizem qual está marcada.
- **Datas**: perto da virada do ano, a data aparece sem o ano e o nome do item não fica apertado.

## 1.248.0

- **Etiqueta de encostar (NFC)**: no cômodo e na zona, com o aplicativo do Android. Encoste o celular, e a lista daquele lugar abre.
- **Relatório em PDF**: o leitor de tela lê os títulos, as listas, as tabelas e os números dos gráficos.
- **Nomes dos botões**: não ficam mais cortados quando a letra do app demora a chegar.

## 1.247.1

- **Relatar problema**, em **Mais › Sobre**: abre o formulário no GitHub já com o módulo e a versão.
- **O que você está escrevendo fica no lugar**: quando a tela se atualiza, o cursor continua no campo e a lista continua onde estava.
- **Segurança**: a tela é montada de um jeito mais protegido.

## 1.247.0

- **Endereço novo**: o InventarIA agora vem do repositório **CorrerIA**, junto com os outros módulos. As próximas versões saem por ele.
- **Os seus dados vêm junto**: ao ligar pela primeira vez, o InventarIA recebe o que o app antigo guardou: os dados, as fotos, as chaves e as contas ligadas. Se algo não chegar, o sino do Home Assistant avisa, e nada se perde.

## 1.246.0

- **Chaves e contas da casa**: só quem administra troca, conecta ou apaga. As outras pessoas continuam vendo o que está ligado e usando.
- **Segurança**: os programas que vêm junto do app foram atualizados, com as correções mais novas.

## 1.245.5

- **O manual e a página do InventarIA no GitHub** agora dizem como usar com o Home Assistant e sem ele, no site da casa.
- **Conversa**: a IA não diz mais que o app fica dentro do Home Assistant, porque ele também funciona sem.

## 1.245.4

- **A atualização pelo Home Assistant** volta a funcionar. O endereço dos apps na internet mudou, e a versão nova já baixa do endereço certo.

## 1.245.3

- **Preço com ponto e sem vírgula**: «1.234» vale mil duzentos e trinta e quatro no preço de mercado e no gasto que vai ao GerencIA. Virava R$ 1,23.
- **Nota fiscal**: a chave de uma nota não passa mais para a seguinte. Fechar a janela enquanto o Chrome virtual abria também não deixa mais a nota aberta nele.
- **Link de um aviso, de uma etiqueta ou da Conversa**: com o app demorando a abrir, o link espera e abre o lugar certo.
- **Nova tarefa e compromisso**: quando o ResolvIA ou o CronologIA não responde, a janela daqui abre e fica aberta.
- **Pôr à venda**: se a busca do preço de mercado cai, o **Buscar preço de mercado** volta para você tentar de novo.
- **Editar cômodo**: apagar uma foto não troca mais a foto da capa.
- **Selecionar um texto numa janela** e soltar o dedo ou o mouse fora dela não fecha mais a janela, nos navegadores mais antigos.

## 1.245.2

- **Apps do celular no site próprio, sem o Home Assistant**: quem conta os apps usados é o aplicativo CorrerIA do Android. A tela diz como ligar.
- **Segurança**: um pedido montado para enganar o app não passa mais no nome de outra pessoa.
- **No site próprio**, os avisos de falta de conexão, de microfone bloqueado e de disco cheio, e a aba Dados, falam do site e do computador dele.

## 1.245.1

- **No site próprio, quem não recebe os avisos** lê como ligar: em **A sua conta**, no próprio aparelho.
- **Sem permissão para a câmera**, o site diz para liberar no navegador.

## 1.245.0

- **Os dados agora ficam num banco de dados** (SQLite). Na primeira vez que o app abre, ele passa tudo sozinho, confere e guarda os arquivos de antes. Se algo não bater, ele continua com os arquivos de antes e avisa na aba **Dados**.
- **Baixar banco**, em **Configurações › Dados › Exportar**: uma cópia para consultar num programa de banco de dados, com os itens, os bens, os consumíveis, os vendidos e os cômodos. As fotos e as chaves não vão junto. Só para quem administra.
- **Para voltar a uma versão anterior do app**: antes, toque em **Baixar ZIP**. Depois, na versão antiga, use o **Importar** com esse arquivo.

## 1.244.0

- **ChatGPT pelo CorrerIA**: escolha o ChatGPT em **Configurações › Integrações** para conversar, ler fotos e PDFs, pesquisar na internet, achar o manual e o recall e passar a fala para texto. A chave da OpenAI fica só no CorrerIA, com **Dividir com os outros apps** ligada lá.
- **Custo por IA** nos Gráficos: a parte de cada uma no custo do mês, agora com o ChatGPT.

## 1.243.0

- **O site sem o Home Assistant**: as Configurações mostram só o que funciona nele, com os passos para ligar a IA e a fala.
- **Quem acabou de ser cadastrado** abre o app na hora.

## 1.242.0

- **Lista de apps no site próprio**: quem abre a casa pelo site do CorrerIA troca de app no pé da barra lateral ou, no celular, tocando no nome do app no alto da
  tela. Dentro do Home Assistant, nada muda.
- Na **Conversa**, em telas bem estreitas, o título aparece inteiro ao lado do Nova conversa.
- **Listas muito compridas**: a tela só confere os botões que estão perto do que você vê, e uma lista com milhares de linhas não trava mais.

## 1.241.0

- **«Como faço para…?»**: na **Conversa**, pergunte do seu jeito, como «como faço para dividir um cômodo em zonas?». A resposta vem curta, tirada do manual do InventarIA, com o botão **Abrir**, que leva à tela certa e mostra o lugar.
- Se a função está desligada, a resposta diz onde se liga. Se o manual não fala disso, ela diz que não achou.
- Precisa do **Usar IA** ligado. Vale também na Conversa do CorrerIA 1.190.0.

## 1.240.0

- **Separar por categoria**: ao lançar o gasto de uma nota fiscal no GerencIA, os produtos vêm juntos por categoria, com o total de cada uma:
  Mercado, Pets, Casa. Cada categoria vira um lançamento, todos da mesma compra.
- Toque numa categoria para ver os produtos. Dá para trocar um produto ou todos de uma vez. Na próxima nota, o app lembra o que você escolheu.
- O desconto e os centavos ficam na maior: a soma é sempre o que você pagou.
- **Desfazer o gasto**, no fim, tira do GerencIA todas as partes.
- Se o GerencIA não responder, lance de novo: o gasto não entra repetido.
- Começa desligado: ligue em **Mais › Configurações › Integrações › GerencIA › Separar por categoria**. Precisa do GerencIA 1.223.0.
- Em **O que ele usa**, o Apagar da janela **Editar peça** ficou vermelho e pequeno, à esquerda do Salvar, como nas outras janelas.

## 1.239.0

- **O que ele usa**: na ficha de um item da casa, guarde o filtro, o refil ou o saco que ele troca, com o código e de quanto em quanto tempo.
- **Procurar** acha as peças pela marca e pelo modelo, com a página de onde cada uma saiu. Compare o código com o da peça velha e guarde só a certa.
- O carrinho de cada peça põe na lista de compras do EconomIA, com o código no nome. O mesmo botão tira.
- Também dá para escrever à mão, em **Nova peça**, sem IA. A busca do app acha o item pelo código da peça.
- Pelo CorrerIA, peça «qual é o filtro da geladeira?» ou «põe o saco do aspirador na lista».
- Começa desligado: ligue em **Mais › Configurações › Opções › O que ele usa**. Para procurar na internet, precisa do **Manual e recall** ligado.

## 1.238.0

- **Quem abre este app**: em **Mais › Configurações › Opções**, quem administra o Home Assistant escolhe quem da casa abre o InventarIA:
  **Todos da casa** ou **Só alguns**.
- Quem não pode abrir vê só um aviso, sem nenhum dado. Quem administra sempre abre.
- Nada muda até você escolher: o InventarIA continua só para quem administra.
- Quando você libera alguém, o nome InventarIA aparece no menu do Home Assistant da casa toda.
- Um botão que leva ao MemorIA, ao CronologIA ou ao ResolvIA só aparece para quem abre esse app.

## 1.237.0

- **A nota no e-mail**: num item sem nota, o botão **Procurar no e-mail**, nos **Anexos** da ficha, acha a nota no seu Gmail. Toque no e-mail da
  compra: o PDF vai para os Anexos, e você confere o valor, a data e a loja antes de gravar.
- Achou pouco? Troque o que procurar, pela loja ou pela marca. Sem a nota em arquivo, ficam o valor, a data e a loja que o e-mail diz.
- Pelo CorrerIA, peça «ache a nota da geladeira no meu e-mail».
- Começa desligado: ligue em **Mais › Configurações › Integrações › CorrerIA**. Precisa dos Anexos ligados e do Gmail ligado no CorrerIA 1.186.0.

## 1.236.0

- **Vendeu? O resto vai junto**: ao marcar um item como **Vendido**, a janela mostra o que era dele nos outros apps: a manutenção e o carro
  do CronologIA, o seguro e os outros fixos do GerencIA, as tarefas do ResolvIA. Escolha o que parar; nada vem marcado.
- O **Desfazer** da venda traz tudo de volta nos outros apps também.
- A janela lembra o que fazer antes de entregar: comunicar a venda do carro no Detran, sair das contas do aparelho.
- Em **Vendas › Vendidos**, **Parar o resto** faz o mesmo depois, até 30 dias da venda.
- Começa desligado: ligue em **Mais › Configurações › Integrações › CorrerIA**. Precisa do CorrerIA 1.185.0.

## 1.235.0

- **Garantia do cartão**: alguns cartões de crédito aumentam a garantia do que você compra neles. A ficha mostra, por exemplo, «Garantia até 10/03/2028, com a do cartão».
- Essa garantia só vale com o **bilhete** emitido antes do defeito. O **Agora** lembra dos que faltam; depois de emitir, toque em **Já emiti o bilhete**.
- Os botões **Bilhete**, **Nota** e **Fatura** guardam os três arquivos juntos, nos **Anexos** do item.
- Para usar: no GerencIA 1.218.0, cadastre o benefício **Garantia estendida** do cartão. Aqui, ligue a **Garantia do cartão** em Mais › Configurações › Integrações › GerencIA e escolha o cartão no **Editar** do item. A nota fiscal paga nesse cartão já preenche.
- A regra muda com o banco e o tipo de cartão: quem confirma é o banco.

## 1.234.0

- **Consertar ou trocar?** na ficha do item: digite o preço do conserto e veja, lado a lado, quanto o item vale usado, quanto custa um novo, a idade, a garantia e o que já foi gasto em consertos. O app dá um palpite, com o motivo.
- O preço de um novo vem da pesquisa do **Preço de mercado**, só quando você toca em **Pesquisar o preço de um novo**.
- **O carro na ficha**: com o CronologIA 1.251.0, a ficha do carro mostra os quilômetros e as próximas manutenções. O nome do carro tem de ser o mesmo nos dois apps.

## 1.233.0

- **Consertos** na ficha do item: quem consertou, quando, quanto cobrou e até quando vai a garantia do serviço, com um botão para chamar no WhatsApp.
- Vem do ResolvIA 2.192.0: ligue **Quem consertou** lá, em Mais › Configurações › Opções › Quem faz.

## 1.232.0

- **Gasto de luz**: a ficha mostra quanto o item gasta por mês, como «R$ 61 por mês · 57 kWh». Serve para o que tem um medidor no Home Assistant, como uma tomada que mede o consumo.
- O gráfico **Gasto de luz**, em Mais › Gráficos, põe os itens em ordem, do que mais gasta para o que menos.
- Se o medidor é de outro aparelho, escolha em **Medidor de luz**, no Editar do item.
- Para ligar: Mais › Configurações › Integrações › Aparelhos do Home Assistant › **Gasto de luz**. O preço do kWh vem do GerencIA; sem ele, aparecem só os kWh.
