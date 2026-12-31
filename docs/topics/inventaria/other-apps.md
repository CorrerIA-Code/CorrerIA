## <img src="../../../apps/inventaria/docs/icons/door-open.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Cômodos e itens nos outros módulos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/tarefas-resolvia.webp" width="260" alt="As Tarefas no ResolvIA e os Consertos, na ficha"></p>

A ligação é automática: os outros módulos só leem os cômodos e os itens (nome, cômodo, zona, categoria, valor e a data do valor). O que eles recebem segue os tipos ligados em **Mais › Configurações › Opções**.

- **ResolvIA** e **CronologIA**: uma tarefa ou uma rotina pode dizer o cômodo e o equipamento. Ligue no ResolvIA.
- **Tarefas no ResolvIA**, na ficha de cada item: as tarefas abertas ligadas a ele, com o ✓ para concluir. **Nova tarefa** abre a janela do ResolvIA, já com o item escolhido. Tocar numa tarefa abre o Editar dela. Se a lista já tem uma aberta com o mesmo nome, o InventarIA liga este item a ela: assim uma tarefa vale para vários equipamentos. Precisa dos equipamentos ligados lá; com o ResolvIA fechado na hora, a ligação vai quando ele volta.
- **Consertos**, na ficha: quem consertou, quando, quanto cobrou, a garantia do serviço e o **WhatsApp**. Vem do **Quem consertou** do ResolvIA; para mudar, é lá.
- **MemorIA**: ligue **Mais › Configurações › Integrações › MemorIA › Anotações na ficha** e, lá, os equipamentos. A ficha mostra os blocos ligados ao item e a última folha de cada um. **Ler tudo** abre o resto, **Ver todas** mostra os que não couberam, um toque abre o bloco, e **Nova folha** abre a janela de lá. Nada fica guardado aqui.
- **GerencIA**: soma os itens e os bens no patrimônio, com a perda de valor por categoria (os imóveis não perdem; os veículos, 15% ao ano, e dá para mudar lá). Desliga nas Integrações de lá.

### Valor de hoje (GerencIA)

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/garantia-cartao.webp" width="260" alt="O cartão GerencIA"></p>

Em **Mais › Configurações › Integrações › GerencIA**, o **Valor de hoje** (vem desligado) usa as taxas de lá. Se o GerencIA não compartilha a depreciação, o cartão diz o que ligar.

- Cada valor perde, por ano, a taxa da categoria dele, desde a data em que mudou aqui. Uma taxa negativa valoriza, como um imóvel. Uma categoria que o GerencIA não tem perde 10%.
- O Agora mostra **Patrimônio hoje**, e os cômodos, a busca, os gráficos e o relatório usam o valor de hoje. A ficha mostra os dois: «R$ 1.800 em 02/10/2026, −20% ao ano».
- O valor gravado não muda, e os outros módulos continuam recebendo ele. Desligar volta tudo.

### Aparelhos do Home Assistant

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/aparelhos.webp" width="260" alt="Os Aparelhos do Home Assistant"></p>

As TVs, as lâmpadas e os sensores que o Home Assistant já conhece podem entrar no inventário. Nada entra sozinho.

1. Em **Mais › Configurações › Integrações › Aparelhos do Home Assistant**, ligue **Usar aparelhos do Home Assistant** (vem desligado).
2. Toque em **Escolher aparelhos**. A lista vem separada pelos cômodos do Home Assistant.
3. Marque os que quer trazer e toque em **Adicionar**. Cada um vira um item, com o nome, a marca e o modelo.

- **Em qual cômodo?**: quando o cômodo não existe aqui, o InventarIA pergunta onde pôr ou cria um com o mesmo nome.
- **Associar** liga o aparelho a um item que já existe; um item pode ter vários. **Desassociar** solta, e o item continua.
- O número de série e o endereço do aparelho na rede não vêm.
- **Pilha**: no **Editar** do item, escolha o tipo e quantas usa. Se um sensor do aparelho diz o tipo no Home Assistant, como os do **Battery Notes**, ele vem de lá.
- Desligando a chave, os itens ficam. A pilha e a associação voltam ao ligar de novo.

**Gasto de luz** (vem desligado; no mesmo cartão): quanto cada item gasta por mês, na ficha e nos Gráficos.

- Só entra o que tem medidor: uma tomada que mede ou um aparelho que informa a energia. O InventarIA não estima o resto. Para usar outro medidor, escolha em **Medidor de luz**, no Editar. Cada medidor é de um item só.
- A conta é a média dos últimos 30 dias inteiros. Com menos de 7 dias, a ficha diz «Medindo há 3 dias».
- O preço do kWh vem da **Conta de luz** do GerencIA. Sem ele, aparecem os kWh.
- Com mais de um medidor, vale o maior. O que produz energia, como a placa solar, não entra.
