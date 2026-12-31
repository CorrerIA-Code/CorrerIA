## <img src="../../../apps/inventaria/docs/icons/receipt.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Nota fiscal

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/nota-fiscal.webp" width="260" alt="A Nota fiscal"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/nota-revisar.webp" width="260" alt="A nota aberta, para conferir antes de adicionar"></p>

Em **Adicionar**, a **Nota fiscal** lê a nota da compra pelo QR Code, pela chave de 44 caracteres ou pelo XML, e os itens entram no inventário. A chave de uma empresa nova pode ter letras. O endereço da consulta de cada estado vem de uma tabela, que se põe em dia sozinha: veja **Mais › Configurações › Dados › Tabelas**. Cada item mostra **Consumível** e **Item** lado a lado; **Todos consumíveis** e **Todos itens** trocam todos. Tocar no círculo desmarca.

- **Você já tem: renovar**: o que você já tem não entra repetido. O **Adicionar** faz nele o mesmo que o **Comprei hoje**. Desligue para criar outro.
- **Quando repor**, em cada consumível: vira a **Duração estimada**, de 1 dia a 10 anos.
- **Já entrou**: a nota repetida avisa o dia em que entrou, e os itens vêm desmarcados.
- A foto do produto vem do código de barras, quando ele está nas bases abertas ou na SI5 Global. As abertas são quatro: comida ([Open Food Facts](https://world.openfoodfacts.org)), cosmético ([Open Beauty Facts](https://world.openbeautyfacts.org)), ração ([Open Pet Food Facts](https://world.openpetfoodfacts.org)) e o resto ([Open Products Facts](https://world.openproductsfacts.org)).
- Os dados das bases abertas são de quem colabora, com a licença [ODbL](https://opendatacommons.org/licenses/odbl/1-0/), e as fotos, com a [CC BY-SA](https://creativecommons.org/licenses/by-sa/3.0/). Elas aceitam poucas perguntas por minuto: numa nota grande, o InventarIA diz quantos códigos faltam, para você tentar de novo em um minuto. Só o código sai da casa.
- Se a câmera ler o código de barras de um produto, em vez do QR Code da nota, o InventarIA abre o consumível dele.

### Nunca controlar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/nunca-controlar.webp" width="260" alt="O cartão Nota fiscal"></p>

Em **Mais › Configurações › Opções › Nota fiscal**: o que você nunca vai controlar, como alface ou pão. Escreva um pedaço do nome, o código de barras inteiro (de 12 a 14 números) ou o NCM, de 2 a 8 números. O NCM é o código do tipo de produto, igual em todas as marcas. O que casar vem desmarcado no grupo **Ignorados**, no fim da nota.

Na nota, o **Ignorar** ao lado do item faz o mesmo: **Só este produto** ou **Todo o NCM**. Marcar um ignorado como Consumível ou Item tira da lista o que o pegou; se foi o NCM, voltam todos dele. No XML, o NCM vem em todos os itens; pelo QR Code, ele vem da SI5 Global. Sem ele, valem o nome e o código de barras.

### Lançar gasto no GerencIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/gasto-gerencia.webp" width="260" alt="O gasto separado por categoria"></p>

Com o GerencIA ligado, e para quem abre o GerencIA, a janela pede a forma de pagamento: **À vista / PIX / Débito**, com as contas que aceitam débito, ou **Cartão de crédito**, com as **Parcelas** (até 120). Ela já vem marcada conforme a nota, e o nome da forma e da bandeira do cartão vem da tabela **Formas de pagamento da nota**, em **Mais › Configurações › Dados › Tabelas**. Um código que o InventarIA não conhece aparece como **Outra forma**.

**Separar por categoria** (em **Mais › Configurações › Integrações › GerencIA**, vem desligada) troca a Categoria pelas **Categorias** da nota, com o total de cada uma:

- A sugestão vem do que você escolheu antes para o produto ou do código fiscal da nota, pela tabela **Códigos fiscais dos produtos**. Não usa IA. O dia e a fonte da tabela ficam em **Mais › Configurações › Dados › Tabelas**.
- **Trocar todos** muda a categoria inteira; tocar num produto muda só ele. O InventarIA guarda para a próxima nota.
- Contam todos os produtos, também os desmarcados e os do Nunca controlar: eles foram pagos. O desconto, o acréscimo e os centavos ficam na maior categoria.
- No GerencIA, cada categoria vira um lançamento da mesma compra. **Desfazer o gasto** tira todos. O GerencIA recebe só os totais; os nomes dos produtos ficam aqui.

A nota que você leu e ainda não lançou fica em **Pendentes de lançamento**. Se os itens entraram e o gasto não, ela diz **Falta o gasto no GerencIA**, e o toque lança só o gasto. Se diz **Confira o gasto no GerencIA**, ou se ele demorou a responder, veja lá se o gasto entrou antes de lançar outra vez.

### A lista de compras do EconomIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/lista-comprada.webp" width="260" alt="Os itens da lista que estão na nota"></p>

Depois do **Adicionar**, a janela mostra os itens da lista que estão na nota, todos marcados. Quando o nome abreviado deixa dúvida, ela pergunta **Qual item da lista é este?**. **Marcar como comprados** tira os itens da lista, guarda lá o que foi pago, com a loja e o dia, e recomeça a Reposição. O **Desfazer** volta tudo.

O EconomIA recebe o nome, a quantidade e o valor de cada item, a loja, o dia e o total; nem o CPF nem a chave da nota vão. Precisa dos **Consumíveis do InventarIA** ligados lá e do **Usar consumíveis** aqui.
