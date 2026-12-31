## <img src="../../../apps/inventaria/docs/icons/package.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Itens e cômodos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/adicionar.webp" width="260" alt="O Adicionar"></p>

### Adicionar item

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/novo-item.webp" width="260" alt="O Novo item"></p>

O **Nome** vem primeiro. Os outros campos fecham num toque no título e mostram ao lado o que está escrito. O valor é o que você quiser registrar, somando todas as unidades.

- **Fotos**: **Tirar foto**, **Escolher fotos**, uma das **Fotos do cômodo**, arrastar ou colar com Ctrl+V. A primeira é a capa.
- **Colar mensagem** e **Digitalizar com IA** (num item novo): veja **Trazer de mensagem ou foto**.
- **Garantia até** e **Comprei pela internet** (com **Controlar garantia** ligado): veja **Garantia**.
- **Emprestado para** e **O que ele usa**: ao editar um item que já existe.
- **Adicionar e abrir outro** deixa a janela aberta, limpa, no mesmo cômodo, zona e categoria. Vale também no Novo cômodo, na Nova categoria, no Catalogar e na janela que o CorrerIA abre.

### Catalogar itens com IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/catalogar.webp" width="260" alt="Catalogar itens com IA"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/ia.png" width="260" alt="Itens de uma foto"></p>

Tire uma foto de uma prateleira ou de um canto e toque em **Catalogar**: a IA lista os objetos com nome, categoria, quantidade e uma sugestão de valor. Se algum ficar de fora, a tela pede outra foto, mais de perto. Você confere, ajusta e escolhe o que entra. O que parece já cadastrado e o que a IA não tem certeza vêm marcados.

Dentro de um cômodo, os itens vão para ele. Fora, a IA reconhece o cômodo da foto; se não souber, você escolhe. **Guardar esta foto**, em **Opções**, põe a foto nas do cômodo.

### Ficha do item

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/ficha.webp" width="260" alt="A ficha de um item"></p>

Tocar num item mostra as fotos, o valor (e o de cada unidade), os detalhes, a origem, quem cadastrou e quando. Embaixo ficam **Editar**, **Duplicar**, **Mover** e **Apagar**. Em outro cômodo, o item ganha um código novo. Mover e Apagar têm **Desfazer**; o apagado também fica 30 dias nos **Apagados**.

### Cômodos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/comodos.webp" width="260" alt="Os cômodos"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/comodo.png" width="260" alt="Um cômodo"></p>

Em **Mais › Cômodos**, todos com foto, número de itens e valor. Segure a alça e arraste para mudar a ordem, que vale para o InventarIA todo. O lápis edita o nome, o código, a **Cor** e as fotos. A cor aparece ao lado do nome do cômodo, também nos outros módulos. Se o cômodo mudou em outro aparelho, o InventarIA avisa ao salvar: **Carregar a versão atual** ou **Salvar a minha mesmo assim**.

Dentro de um cômodo:

- **Agrupar por**: **Zona**, **Categoria** ou **Nenhum**, cada grupo com o subtotal. O aparelho lembra.
- **Selecionar**: marque vários e toque em **Alterar** (o cômodo, a categoria, a zona ou o **À venda**) ou em **Pôr à venda**.
- Toque numa foto do cômodo para ver os itens dela, mudar a legenda, usar como capa, adicionar um item com ela, catalogar ou tirar.

### Conferir um cômodo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/conferir.webp" width="260" alt="Conferir"></p>

**Conferir**, no alto do cômodo, serve para ver se cada item continua no lugar. Em cada linha, toque em **Está aqui** ou em **Não achei**. As marcas ficam guardadas: dá para parar no celular e continuar no computador, e duas pessoas podem conferir ao mesmo tempo. Sem conexão, elas esperam no aparelho. Os emprestados ficam fora da conta.

Se sobrar item sem marca, o **Terminar** pergunta o que vale para eles. No fim, o cômodo mostra **Conferido em** e a data, e cada item não achado tem **Achei**, **Mudar de lugar**, **Vendido** e **Apagar**.

### Imprimir etiqueta

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/etiqueta.webp" width="260" alt="Imprimir etiqueta"></p>

Embaixo do nome do cômodo: um PDF com etiquetas para a porta, a estante ou a caixa do depósito, com o nome, o código e um QR Code. A câmera do celular abre o InventarIA com a lista do que há ali.

- Com as zonas ligadas, escolha **O cômodo todo**, uma zona ou várias. O **Tamanho** é **Pequena** (6 × 4 cm, 21 por folha), **Média** (10 × 7 cm, 8 por folha) ou **Grande** (20 × 14 cm, 2 por folha). **Quantas** diz quantas de cada. Ao imprimir, escolha o tamanho real (100%).
- **O endereço no QR Code** é o do Home Assistant (**Configurações > Sistema > Rede**) ou o de por onde você abriu o InventarIA. A janela diz se ele abre em casa e fora ou só no Wi-Fi de casa. O QR Code não abre nada para quem é de fora: a pessoa precisa entrar no seu Home Assistant.
- Mudou o nome da zona, imprima de novo: a etiqueta antiga passa a abrir o cômodo todo.

### Etiqueta de encostar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/etiqueta-de-encostar.webp" width="260" alt="Etiqueta de encostar"></p>

Uma etiqueta NFC na porta, na estante ou na caixa abre a lista do que há ali: basta encostar o celular, sem abrir a câmera. Serve qualquer etiqueta NFC em branco, como a NTAG213. Precisa do CorrerIA sem o Home Assistant e do aplicativo dele no Android; num navegador, a janela diz isso.

1. No aplicativo, abra o cômodo e toque em **Etiqueta de encostar**, embaixo do nome dele.
2. Com as zonas ligadas, escolha **O cômodo todo** ou uma zona.
3. Toque em **Ler agora**, encoste o celular na etiqueta e segure um instante. A etiqueta em branco já sai gravada.
4. Daí em diante, encoste o celular desbloqueado na etiqueta. O aplicativo pode estar fechado: ele abre na lista daquele lugar.

- **Etiqueta com outra coisa gravada**: o InventarIA pergunta antes. O **Gravar por cima** apaga o que está nela.
- **NFC desligado no celular**: o **Ligar o NFC** leva ao ajuste do Android. Na volta, é só encostar.
- Cada etiqueta é de um lugar: lida em outro, ela passa para ele. O **Tirar** desliga.
- A etiqueta que marcava uma rotina ou um remédio no CronologIA, lida aqui, passa a ser só do lugar.
- Mudou o nome da zona? A etiqueta passa a abrir o cômodo todo, até você ler de novo.
- Na etiqueta fica só um código sorteado. Ela não abre nada para quem não entrou no site ou não abre o InventarIA.

### Buscar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/buscar.webp" width="260" alt="A Buscar"></p>

Por nome, marca, detalhe, código ou por quem está com o item, sem se preocupar com acentos. O aparelho lembra as escolhas.

- **Filtros**: o **Tipo**, o cômodo e a categoria. Na tela **Itens**, o **Falta** acha os **Sem foto**, **Sem valor** e **Sem nota**. O Sem nota mostra os que não vieram de uma nota lida pelo InventarIA nem têm a nota nos anexos.
- **Agrupar por**: **Cômodo**, **Categoria**, **Tipo** ou **Nenhum**. **Ordenar por**: **Mais relevantes**, **Maior valor**, **Menor valor**, **Nome, de A a Z**, **Mais recentes** ou **Código**.
- Com um cômodo ou uma categoria escolhidos, o **+** já abre o item novo com eles.
- **Selecionar › Alterar** muda o **Cômodo**, a **Categoria** e a **Zona** de vários de uma vez, cada um começando em **Manter**. Em outro cômodo, cada item ganha um código novo. Os bens ficam de fora.

### Juntar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/juntar.webp" width="260" alt="Juntar"></p>

Com dois ou mais itens do mesmo tipo marcados no **Selecionar**, para o que foi cadastrado duas vezes e para unidades iguais. Em **Qual fica?**, o que tem mais informação já vem marcado. Ele recebe as fotos, os anexos e o que tinha vazio. Em **Quantidade**:

- **Somar**: a quantidade e o valor somam (duas cadeiras iguais).
- **É o mesmo item**: ficam a quantidade e o valor do que fica.

O que fica passa a responder pelos nomes dos outros: na busca, na **Nota fiscal**, nas compras do EconomIA, nas tarefas do ResolvIA e nas anotações do MemorIA. O **Desfazer** devolve tudo. Depois, os outros ficam nos **Apagados**; trazer um de volta não tira do que ficou o que ele já recebeu.

### Categorias

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/categorias.webp" width="260" alt="As Categorias"></p>

Em **Mais › Categorias**: toque numa para mudar o **Nome** e a **Cor** ou apagar. Os itens de uma categoria apagada vão para Outros, que não pode ser apagada. **Eletrônicos**, **Utilidades** e **Veículos** são fixas, porque as pesquisas da IA usam: só a cor muda. Os consumíveis têm as categorias deles.
