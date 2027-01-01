# Mudanças

## 2.213.8

- **Repetição**: sem o dia marcado, o **Salvar** pede o dia, em vez de salvar sem repetir.
- **Opções › Repetição**: o **X** pergunta antes de parar de repetir.
- **Ao ligar**: se o Home Assistant demora a responder, as listas aparecem sozinhas.
- **Consertos**: um conserto corrigido depois de um **Salvar** sem resposta não entra mais em dobro, nem o gasto no GerencIA.
- **Revisar a lista**: o equipamento fica na linha certa quando você apaga outra.
- **Linha comprida**: o que passa de 255 letras vai para as **Observações**, em vez de se perder.
- **IA**: diz quantas tarefas a mais cabem no seu tempo e quantos consertos antigos ficaram de fora da resposta.
- **Placar**: a pessoa de nome comprido também aparece.
- **Link com uma janela aberta**: pergunta **Salvar as mudanças?** antes. Se você continuar editando, ele é esquecido; se chegar durante um **Salvar**, abre quando ele termina.
- **Janela de outro módulo**: com a pergunta aberta, o segundo toque fora não descarta mais o que você escreveu.
- **Conversa**: recarregar a página com uma ação da IA no meio não deixa mais o cartão em "…". O botão volta.
- **Memória da IA**: quando não carrega, o cartão diz por quê, com o **Tentar de novo**.
- **Sem conexão**: duas opções mudadas em seguida voltam as duas ao que eram, com o aviso. Antes, uma parecia guardada sem estar.
- **Colar do Excel**: as células copiadas de uma planilha entram na **Conversa** como texto, não como imagem.

## 2.213.7

- **Tarefa concluída**: levada para outra lista, chega concluída, sem contar os pontos de novo.
- **Apagados**: de duas tarefas com o mesmo nome, volta só a que você tocou, e a outra continua lá.
- **Avisar o que vence hoje**: se uma lista não responder, o aviso espera por ela até meia hora e diz qual faltou. Uma lista que você não usa mais não segura o aviso se estiver escondida.
- **Backup**: se uma lista não responder, como a da Alexa, o aviso diz qual ficou de fora, e o automático espera por ela até um dia. Restaurar com uma lista sem resposta não põe mais as tarefas dela em dobro.
- **Consertos**: o gasto que vai para o GerencIA mantém o nome de quem consertou.
- **Computador**: a caixa de escolhas abre no meio da janela, com o menu aberto ou recolhido.

## 2.213.6

- **Tarefa que se repete**: volta a mesma depois de o módulo ficar desligado à noite. Antes, nascia outra igual. A de dia útil, feita atrasada no fim de semana, não pula mais o mês.
- **Aviso do que vence hoje**: sai também se o Home Assistant reiniciar bem na hora, e restaurar um backup não o manda de novo.
- **Prazos nas listas da Alexa e de compras**: a tarefa nova não nasce com o prazo de uma apagada de mesmo nome, e a que fica não perde o dela.
- **Pela IA**: a tarefa fica com a pessoa certa quando duas têm o mesmo primeiro nome, e concluir diz o dia útil em que ela volta.
- **Alterar ou mover várias tarefas**: quando não dá certo, a janela fica aberta e diz o motivo.
- **Sensores**: trazem a lista inteira. Antes, só 30 itens, e quem recebia a lista na porta do mercado ficava sem o resto.
- **Restaurar um backup**: as opções que vêm nele valem na hora, sem reiniciar.
- **Opções da casa escolhidas no CorrerIA**, como o **Não avisar entre**: valem aqui também no Home Assistant.

## 2.213.5

- **Tarefa criada sem conexão**: guarda também quanto tempo leva, de quem é e a folha de como se faz.
- **Consertos**: salvar de novo um que ficou sem resposta não lança o gasto em dobro.
- **Personalizar uma lista**: não desfaz o que outra pessoa mudou nela.
- **Lista colada**: «1,5 kg de carne» continua inteiro, também sem a IA.
- **Quem faz**: o nome comprido fica inteiro.
- **Cartões da Conversa**: não põem a tarefa em dobro nem dizem que concluíram quando não deu.
- **Como se faz**: a folha que você acabou de escrever no MemorIA já aparece para escolher.
- **Conversa**: a **Nova conversa** espera a resposta que está vindo. Falar não apaga o que você escreveu, e a foto que ainda abria fica para a próxima mensagem.
- **Ler o resto**: cancelar não faz mais sumir o que a IA ainda não leu.
- **Aviso comprido**: aparece inteiro e não cobre os botões da janela.
- **Ler fotos e PDFs**: a tela diz quando leu só um dos arquivos, e a foto que está só na nuvem não deixa mais a leitura parada.
- **Ver backups**: mostra todos os que estão guardados. Antes, só os 10 mais novos.
- **Câmera**: desliga sempre ao fechar, também quando você fecha antes de ela abrir.
- **Sobre**: nas novidades, o R$ fica sempre junto do número.

## 2.213.4

- **Repetições**: reiniciar o Home Assistant não apaga mais as repetições de uma lista.
- **Tela aberta**: volta a se atualizar sozinha depois que o Home Assistant reinicia.
- **Conversa**: põe na lista todos os itens que você pedir, e não só os 10 primeiros. Também sabe de quem é cada tarefa dividida e conclui a de nome comprido.
- **Pela IA**: com duas listas ou dois cômodos do mesmo nome, ela pergunta qual. Liga à tarefa todos os cômodos e equipamentos pedidos.
- **Prazo dito sem o ano**: perto da virada, cai no ano certo. Em dezembro, 05/01 é o mês que vem.
- **Consertos pela IA**: o valor não se perde mais.
- **Usar bens**: a IA liga essa opção sozinha, como a tela.
- **Nomes compridos**: o de uma lista e o de uma tarefa no Extrato ficam inteiros.
- **Ler com IA**: um nome com anos, como «Material escolar 2026/2027», fica como está.
- **Conversa**: sabe que filmes, séries, jogos e livros são com o OdisseIA.
- **Relatório em PDF**: o ícone do calendário sai com o desenho certo.
- **Respostas compridas da IA**: chegam inteiras. Antes, paravam no meio.
- **Nome com acento**: quem se chama José não vê mais «JosÃ©» na tela.
- **Versões anteriores**: a cópia feita antes de uma mudança não some mais quando outra é feita no mesmo segundo.

## 2.213.3

- **Avisos no celular**: o **vence hoje**, o lembrete de chegar num lugar e o adiado com **Mais tarde** saem de novo se nenhum celular recebeu, como quando o Home Assistant está reiniciando. Antes, eles se perdiam.
- **Tarefas**: quando é o **De quem é** que esconde as tarefas, a tela diz e deixa limpar.
- **Duas pessoas com o mesmo primeiro nome**: pedir algo à IA para uma delas pergunta qual é. Antes, ela pegava a primeira.
- **Criar uma lista pela IA**: segue a mesma regra da tela.
- **Conversa**: tocar numa pergunta pronta não apaga o que você estava escrevendo. Se o envio com um arquivo falhar, a pergunta volta para a caixa.

## 2.213.2

- **Tarefas com o mesmo nome**: mudar o nome de uma, ou levá-la para outra lista, não tira mais os pontos, o cômodo, os passos e os anexos da outra.
- **Dividir as tarefas**: quem não faz uma tarefa continua marcado quando ela muda de nome ou de lista, ou volta dos Apagados.
- **Apagados**: o anexo da tarefa que volta continua com o nome e o dia dele.
- **Restaurar e Importar**: sem espaço para guardar a cópia de antes, nada é trocado, e a tela diz o motivo. Antes, os dados eram trocados sem ter como voltar.
- **Backup sozinho e Versões anteriores**: voltam a funcionar depois que um relógio adiantado é acertado. Antes, paravam até a data errada chegar.

## 2.213.1

- Nada muda na tela: por dentro, o endereço dos feriados passa por uma lista só, a mesma dos outros módulos.

## 2.213.0

- **Cópia nas Planilhas do Google**: uma lista com mais de 500 tarefas entra inteira, com o CorrerIA 1.243.0.
- **Backup na pasta share**: em **Mais opções**, escolha de quantos em quantos dias o backup sozinho é criado, quantos ficam e quanto espaço deixar livre. As **Versões anteriores** também têm o quantas guardar.
- **Apagados**: ficam o tempo que você escolher, de 7 dias a **Sempre**, com as fotos e os anexos.
- **Histórico dos gráficos**: agora fica para sempre. Para apagar o mais velho, escolha o prazo em **Onde ficam os dados › Mais opções**. Ali você também escolhe por quanto tempo guardar o Uso da IA.
- **Memória da IA**: cabem quantas frases você quiser. Antes, paravam em 60. O cartão diz quanto elas gastam em cada pergunta.
- **Fotos e PDFs pelo CorrerIA**: vão quantos couberem no tamanho de um pedido. Antes, eram no máximo 5.
- **Conversa**: mande quantas fotos e PDFs quiser. Uma mensagem comprida vai inteira para a IA, e todas as perguntas prontas aparecem para escolher. A câmera também não para mais na sexta foto.
- **ResolvIA e CronologIA**: os recados entre os dois esperam os 7 dias, sejam quantos forem. Antes, do 301º em diante, o mais velho sumia.
- **Falar**: em **Falar › Mais opções**, escolha por quanto tempo o microfone ouve de uma vez, de 1 a 5 minutos. De início, 2.
- **Fotos novas**: em **Onde ficam os dados › Mais opções**, escolha guardar menor (1.200 pixels), normal (1.600) ou maior (2.400), para ler a letra miúda.
- **Conversa**: a IA lembra da conversa inteira, e não só das últimas mensagens. Numa muito comprida, saem as mais velhas.

## 2.212.1

- **Conversa**: ao recarregar a tela, voltam todas as mensagens, e não só as 30 últimas. Se o espaço do aparelho acabar, as mais antigas saem, e uma frase diz isso no lugar delas.

## 2.212.0

- **Sem limite** de anexos e passos em cada tarefa, de equipamentos, cômodos e lugares, e de quem não faz uma tarefa. Os anexos dizem quanto ocupam quando passam de 10 MB.
- **Pela conversa do CorrerIA**: criar, mudar, apagar e dividir muitas tarefas de uma vez vale para todas. Antes, de uma mensagem com mais de 50 linhas, as outras sumiam sem dizer.
- **Apagados**: todas as tarefas dos últimos 30 dias, e não só as 300 últimas.
- **Quem consertou**: o botão do WhatsApp usa o código do país da casa, o do Home Assistant ou o do site. Um telefone de outro país, escrito com o **+**, abre o número certo. Cabem mais letras no nome e no que foi feito.
- **Digitalizar com IA**: todas as fotos são lidas, também quando são mais de 6. Se a IA parar no meio, o **Ler o resto** continua com as que faltaram.
- **Nomes**: cabem mais letras no serviço externo e nos passos.

## 2.211.5

- **Quando avisar** e **Parada depois de**: o texto dos botões fica no meio, como nos outros.

## 2.211.4

- **Medidas acertadas**: a etiqueta comprida de uma tarefa cresce até caber.

## 2.211.3

- **Por dentro**: o visual e os ícones que se repetiam nos módulos têm um código só. Nada muda na tela nem no que está guardado.

## 2.211.2

- **Por dentro**: o arquivo das ferramentas do CorrerIA foi dividido por assunto. Nada muda no que elas fazem nem no que está guardado.

## 2.211.1

- **Equipamentos do InventarIA**: numa casa com mais de 2.000 itens, todos aparecem. Precisa do InventarIA 1.264.13.

## 2.211.0

- **Parada depois de**: em **Mais › Configurações › Opções › No Agora**, escolha com quantos dias na lista uma tarefa conta como parada. Vale para o **Ainda vale?**, os **Gráficos**, o **Relatório**, o sensor e o CorrerIA. Quem não mexer continua com 30 dias.
- **Avisar o que vence hoje**: se faltou luz no horário, o aviso sai quando o ResolvIA volta, no mesmo dia, e diz isso. Antes, duas horas depois ele não saía mais.
- **Consertos e observações**: nada some mais. Antes, com 500 consertos, o mais velho saía, com o telefone de quem fez. Numa lista com 2.000 observações ou prazos, a nova não entrava, e nada avisava.
- **Colar mensagem e fotos**: uma lista comprida é lida até o fim. Antes, a partir do item 150, o resto ficava de fora sem dizer. Se a IA parar no meio, aparece o **Ler o resto**.
- **Sugerir com IA**: olha todas as tarefas pendentes, e não só 150.

## 2.210.17

- **IA desligada**: o **Comece por aqui** pela Conversa é o mesmo da tela, e não a última escolha da IA. O palpite dela para o tempo de cada tarefa some do **Quanto tempo você tem?** e volta com ela.
- **Quem consertou**: o campo do equipamento diz só para buscar. Antes, pedia para escolher um cômodo que a janela não tem.
- **Recompensas desligadas**: o resumo da janela da tarefa não mostra mais os pontos.
- **Observações desligadas**: pela Conversa, a IA também não escreve observações e diz qual opção ligar. As que já existem continuam à vista e não se perdem.
- **Cartão IA**: só cita o Claude, o Gemini e o ChatGPT do CorrerIA com o **Usar com o CorrerIA** ligado.
- **Repetir tarefas**: desligar agora só pausa as repetições, e elas voltam quando você liga de novo. Antes, desligar apagava todas. Para tirar todas, há o botão **Apagar** embaixo da chave.

## 2.210.16

- **Por dentro**: os nomes das classes e das medidas das telas passaram para o inglês. Nada muda na tela nem no que está guardado.

## 2.210.15

- **Por dentro**: o Voltar do celular, as abas, o arrastar para o lado e o teclado têm um código só com os outros módulos. Nada muda na tela nem no que está guardado.

## 2.210.14

- **Um nome só**: o que há para fazer se chama **tarefa** nos botões, nas janelas, nos avisos, nos gráficos e no manual. **Item** é o da lista de compras: nela, a janela se chama **Novo item**. Antes, a mesma coisa aparecia dos dois jeitos.
- **Relatório e Gráficos**: a chave **Mostrar itens** agora se chama **Mostrar o que falta**, e o gráfico **Idade dos itens pendentes**, **Há quanto tempo estão pendentes**.
- Quem procura por «item» nas Configurações, ou pergunta por ele na Conversa, acha também o que diz «tarefa».

## 2.210.13

- **Somente dias úteis**: se o serviço dos feriados mudar só a versão do endereço dele, o ResolvIA segue sem esperar uma versão nova.

## 2.210.12

- **Nome repetido**: o aviso explica que, com o mesmo nome, mudar o prazo de um muda também o outro.
- **Falar**: a escolha de quem escreve o que você fala agora se chama **Passar a fala para texto**.

## 2.210.11

- **Por dentro**: o que este módulo fazia igual aos outros passou a ter um código só. Nada muda na tela nem no que está guardado.

## 2.210.10

- **Somente dias úteis**: se a lista dos feriados mudar de endereço, o ResolvIA segue sem esperar uma versão nova.
- **IA que demora**: quando ela passa do tempo, a tela diz «A IA não respondeu. Tente de novo.» Antes, dizia que a IA tinha recusado o pedido.

## 2.210.9

- **Erros da IA**: com **Usar IA** ligado, o ResolvIA busca todo dia as palavras que dizem por que a IA recusou.
- **Atualizar agora**, em **Tabelas**: o aviso de tabela nova só cita as que aparecem no cartão.

## 2.210.8

- **Serviços externos**: com eles desligados em **Mais › Configurações › Opções › Quem faz**, a etapa deles some das rondas do CorrerIA.
- **Textos**: muitas frases ficaram mais curtas e dizem o que fazer. **Baixar banco** virou **Baixar banco de dados**.
- **Gráficos**: o CorrerIA conta os gráficos do ResolvIA com os nomes que aparecem aqui na tela.

## 2.210.7

- **Por dentro**: os nomes do código passaram para o inglês. Nada muda na tela nem no que está guardado.

## 2.210.6

- **Telas**: os cartões que aparecem em mais de um módulo, como **IA**, **Falar** e **Exportar**, ficaram com a mesma letra, os mesmos campos e a mesma cor de fundo nos oito.
- **Ícones**: a mesma coisa tem o mesmo desenho em todos os módulos. O lápis é editar, o sino é o aviso no celular e a porta é o cômodo.

## 2.210.5

- **Como faço para…?**: a parte comum aos módulos foi atualizada. Nada muda na tela.

## 2.210.4

- **Telas**: os espaços entre campos e botões e o tamanho dos ícones ficaram iguais nos oito módulos.

## 2.210.3

- **Sensores no Home Assistant**: um nome comprido quebra no traço, e não no meio da palavra.

## 2.210.2

- **Relatar problema**: o formulário do GitHub abre com o módulo, a versão, o aparelho e como o CorrerIA está instalado.
- **Relatar problema**: o botão fica na cor dos outros, também depois de aberto uma vez.

## 2.210.1

- **IA**: quando ela recusa um pedido e o ResolvIA não sabe explicar por quê, aparece a resposta dela entre aspas, do jeito que veio, muitas vezes em inglês.
- **Manual**: imagens novas do Quando chegar em, do Como se faz, do que espera a conexão e da casa nova.

## 2.210.0

- **IA**: quando ela recusa um pedido, a mensagem diz o motivo: o limite, o crédito que acabou, um pedido grande demais ou ela fora do ar. Sem um motivo conhecido, aparece o que a própria IA disse.

## 2.209.1

- **Gráficos**: a linha e as barras do que vai bem têm o mesmo verde da frase de cima delas.

## 2.209.0

- **Falar**: embaixo do Gemini, a frase diz também o que o Google faz com o áudio no nível pago.

## 2.208.0

- **Garantia do serviço**: os 90 dias que a lei dá para reclamar vêm de uma tabela. Se a lei mudar, o prazo novo chega sem versão nova. O dia e a fonte ficam em **Mais › Configurações › Dados › Tabelas**, com o **Quem consertou** ligado.

## 2.207.0

- **As mesmas cores em todos os módulos**: o texto, o cinza, o vermelho do que venceu e o verde do que está funcionando agora são iguais nos oito, no claro e no escuro. Os títulos e os números também têm o mesmo tamanho.

## 2.206.1

- **Tabelas**, em **Mais › Configurações › Dados**: a versão nova chega em um dia, e não em uma semana.
- **Agora**, no computador: o nome comprido de um feriado quebra a linha em vez de cortar.
- **Computador lento**: a tela espera o campo ficar pronto antes de pôr o cursor nele.

## 2.206.0

- **Tabelas**, em **Mais › Configurações › Dados**: as datas dos feriados para quando falta internet. Um feriado novo por lei chega sem versão nova. Aparece com alguma repetição em **Somente dias úteis**.

## 2.205.0

- **No computador, é só digitar**: cada tela já abre com o cursor no **Procurar**, e cada janela, no primeiro campo. No celular, o teclado continua abrindo só quando você toca num campo.
- **Navegador antigo**: a tela volta a abrir nele.

## 2.204.1

- **OpenRouter pelo CorrerIA**: as IAs grátis do OpenRouter entram na lista de IAs quando a chave está no CorrerIA.

## 2.204.0

- **Módulos**: as telas, os avisos, a IA e o manual dizem «módulos» no lugar de «apps», e o nome do módulo no lugar de «o app».
- **Nomes que mudaram**: **Cor do módulo**, **Quem abre este módulo** e, no **Sobre**, **Os módulos**.
- **Campos**: a borda ficou mais forte, no tema claro e no escuro, para ver onde se escreve.

## 2.203.2

- **Janelas pelo teclado**: numa janela aberta, o teclado não vai mais parar na tela de trás.
- **Sobre**: o link do InventarIA leva ao endereço novo dele no GitHub.

## 2.203.1

- **Rotina que acabou de chegar da agenda**: concluída nos primeiros segundos, já dá os pontos dela.

## 2.203.0

- **Relatar problema**, em **Mais › Sobre**: abre o formulário no GitHub já com o módulo e a versão.
- **Mudar a ordem pelo teclado**: numa linha que se arrasta, **Alt** com as setas leva a linha para cima ou para baixo. **Alt+Delete** toca na lixeira dela.
- **Leitor de tela**: as janelas dizem o nome e recebem o foco ao abrir, e as escolhas dizem qual está marcada.
- **Relatório em PDF**: o leitor de tela lê os títulos, as listas, as tabelas e os números dos gráficos.
- **Nomes dos botões**: não ficam mais cortados quando a letra do app demora a chegar.
- **No celular**, o que você escreve não se perde mais depois de tocar num botão da janela.
- **Menos movimento**: com essa opção ligada no aparelho, a tela rola na hora.

## 2.202.0

- **Endereço novo**: o ResolvIA agora vem do repositório **CorrerIA**, junto com os outros módulos. As próximas versões saem por ele.
- **Os seus dados vêm junto**: ao ligar pela primeira vez, o ResolvIA recebe o que o app antigo guardou: os dados, as fotos, as chaves e as contas ligadas. Se algo não chegar, o sino do Home Assistant avisa, e nada se perde.
- **Fotos e PDFs**: um PDF com mais de 15 MB avisa o limite, em vez de ficar parado em «Preparando as fotos…».
- **IA e Falar**: quando a escolha não é guardada, o aviso diz isso; antes dizia «atualizada».

## 2.201.7

- **Segurança**: os programas que vêm junto do app foram atualizados, com as correções mais novas.

## 2.201.6

- **O manual e a página do ResolvIA no GitHub** agora dizem como usar com o Home Assistant e sem ele, no site da casa.

## 2.201.5

- **A atualização pelo Home Assistant** volta a funcionar. O endereço dos apps na internet mudou, e a versão nova já baixa do endereço certo.

## 2.201.4

- **Selecionar um texto numa janela** e soltar o dedo ou o mouse fora dela não fecha mais a janela, nos navegadores mais antigos.

## 2.201.3

- **Agora › Atrasados**: em janeiro, o prazo que venceu em dezembro aparece inteiro ao lado do Adiar («30 dez»), sem o ano.

## 2.201.2

- **No site próprio**, os avisos de falta de conexão, de microfone bloqueado e de disco cheio, e a aba Dados, falam do site e do computador dele.

## 2.201.1

- **No site próprio, quem não recebe os avisos** lê como ligar: em **A sua conta**, no próprio aparelho.
- **Sem permissão para a câmera**, o site diz para liberar no navegador.

## 2.201.0

- **Os dados agora ficam num banco de dados** (SQLite). Na primeira vez que o app abre, ele passa tudo sozinho, confere e guarda os arquivos de antes. Se algo não bater, ele continua com os arquivos de antes e avisa na aba **Dados**. Os itens das listas continuam no Home Assistant.
- **Baixar banco**, em **Configurações › Dados › Exportar**: uma cópia para consultar num programa de banco de dados. Só para quem administra.
- **Para voltar a uma versão anterior do app**: antes, toque em **Criar backup**. Depois, na versão antiga, abra **Ver backups** e toque em **Restaurar**.

## 2.200.0

- **ChatGPT pelo CorrerIA**: escolha o ChatGPT em **Configurações › Integrações** para conversar, ler fotos e PDFs e passar a fala para texto. A chave da OpenAI fica só no CorrerIA, com **Dividir com os outros apps** ligada lá.

## 2.199.0

- **O site sem o Home Assistant**: as Configurações mostram só o que funciona nele, com os passos para ligar a IA e a fala.
- **Quem acabou de ser cadastrado** abre o app na hora.

## 2.198.1

- **Listas muito compridas**: a tela só confere os botões que estão perto do que você vê, e uma lista com milhares de linhas não trava mais.

## 2.198.0

- **Lista de apps no site próprio**: quem abre a casa pelo site do CorrerIA troca de app no pé da barra lateral ou, no celular, tocando no nome do app no alto da
  tela. Dentro do Home Assistant, nada muda.

## 2.197.0

- **«Como faço para…?»**: na **Conversa**, pergunte do seu jeito, como «como faço para receber aviso do que vence hoje?». A resposta vem curta, tirada do manual do ResolvIA, com o botão **Abrir**, que leva à tela certa e mostra o lugar.
- Se a função está desligada, a resposta diz onde se liga. Se o manual não fala disso, ela diz que não achou.
- Precisa do **Usar IA** ligado. Vale também na Conversa do CorrerIA 1.190.0.

## 2.196.0

- **Quem abre este app**: em **Mais › Configurações › Opções**, quem administra o Home Assistant escolhe quem da casa abre o ResolvIA: **Todos da casa** ou **Só alguns**.
- Quem não pode abrir vê só um aviso, sem nenhum dado. Quem administra sempre abre.
- Nada muda até você escolher: a casa toda continua abrindo o ResolvIA.
- O Procurar do CorrerIA 1.187.0 abre uma tarefa direto aqui.

## 2.195.0

- **Como se faz**: escolha, na tarefa, a folha do MemorIA que explica o passo a passo. Na hora de fazer, toque em **Como se faz** e a
  folha abre, com as fotos. Serve para os filhos, a babá e quem ajuda na casa.
- Começa desligado. Ligue em **Mais › Configurações › Integrações › MemorIA**. Precisa do MemorIA 1.140.0.
- **Pelo CorrerIA**: peça «traga de volta a tarefa que apaguei» ou «quais tarefas são da geladeira?».

## 2.194.0

- **Dividir as tarefas**: sábado de faxina? Em **Tarefas › Selecionar**, marque as tarefas e toque em **Dividir**. O app reparte entre quem
  está em casa, por quantidade, pelos pontos ou pelo tempo, e mostra a parte de cada pessoa antes de valer.
- **Trocar com um toque**: toque numa tarefa para passar para outra pessoa, ou diga que alguém não faz aquilo. O app lembra na próxima.
- **A parte de cada um no celular**: quem tem o celular ligado no Home Assistant recebe a sua lista.
- **De quem é**: a tarefa dividida mostra o nome da pessoa e entra nos **Filtros** e no **Agrupar por** dela.
- Começa desligado. Ligue em **Mais › Configurações › Opções › Quem faz**.

## 2.193.0

- **Quanto tempo você tem?**: um cartão no Agora. Toque em 10 min, 20 min, 1 hora ou Outro e veja até três tarefas que cabem nesse tempo.
- **Quanto tempo leva**: cada tarefa ganha esse campo no Editar item. Com a IA ligada, ela dá um palpite para as que não têm, e você corrige.
- **Ainda vale?**: uma vez por mês, o Agora oferece rever o que está parado há mais de 30 dias, uma tarefa por vez: **Fazer nesta semana**,
  **Deixar para depois** ou **Não preciso mais**.
- Os dois começam desligados. Ligue em **Mais › Configurações › Opções › No Agora**.

## 2.192.0

- **Quem consertou**: ao concluir um serviço externo, o app pergunta quem fez, o telefone, quanto cobrou e a garantia do serviço, que já
  vem com os 90 dias da lei. Ligue em **Mais › Configurações › Opções › Quem faz**.
- **O gasto no GerencIA**: na mesma janela, **Lançar no GerencIA** põe o valor lá, como despesa paga.
- **Quem chamar de novo**: na próxima tarefa do mesmo aparelho, aparece quem consertou da outra vez, até quando vai a garantia e um botão
  para chamar no WhatsApp.
- **Mais › Consertos**: todos os consertos, do mais novo para o mais antigo. Dá para pôr os antigos também.

## 2.191.0

- **Do MemorIA para as tarefas**: na conversa gravada no MemorIA 1.136.0, **Virar tarefa** abre o Novo item daqui, com o nome e o prazo já
  escritos. Você confere e salva.
- **Atrasados**: a data de um prazo que caiu num feriado não aparece mais cortada no celular.

## 2.190.1

- **Outra data**: no calendário, toque no mês e depois no ano para escolher o ano numa lista, em vez de avançar de um em um.
