## <img src="../../../apps/inventaria/docs/icons/spray-can.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Consumíveis

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/tipos.webp" width="260" alt="A chave Usar consumíveis, no cartão Inventário"></p>

O que se gasta e se compra de novo, como sabão em pó, filtro de café e pilhas. Ligue **Usar consumíveis** em **Mais › Configurações › Opções › Inventário**: eles ganham uma aba na barra de baixo, e os itens da casa vão para **Mais › Itens**. Sem a aba, ficam em **Mais › Consumíveis**.

Um consumível não tem quantidade nem valor: tem a duração. Ele não conta no patrimônio nem vai para o ResolvIA, o CronologIA e o GerencIA. No cadastro:

- **O que é e para que serve**: é por esse texto que a busca, a Conversa e o CorrerIA acham pelo uso («o que temos para barbear?»). Com uma foto, a IA preenche.
- **Duração estimada**: os atalhos ou **Outra**, até 10 anos. A ficha mostra **Dura até**, contado do dia em que você informou.
- **Validade**: a data da embalagem. Entre o Dura até e a Validade, vale a que vem antes.
- **Ler código de barras**: aponte a câmera ou escreva os números. O nome, a categoria e a foto vêm do código, quando o produto está nas bases abertas. O QR Code de algumas embalagens traz também a validade e o **Lote**: confira antes de salvar. O código de um que você já tem abre o Editar dele.
- **Cômodos onde é usado**, com **Consumíveis por cômodo** ligado (em **Mais › Configurações › Opções › Inventário**, desligado de início). O CorrerIA usa na Ronda da casa.

### A lista

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/consumiveis.webp" width="260" alt="Os Consumíveis"></p>

- **Agrupar por**: **Categoria**, **Vencimento** (de **Já acabou** a **Depois** e **Sem duração**) ou, se ligado, Cômodo.
- **Filtros**: **Vence esta semana**, **Vence este mês**, **Vence mês que vem** ou **Outro período**, com o **De** e o **Até**; também **Amados** e **Odiados**. O que não tem duração só aparece em **Todos**.
- As cores: vermelho, já acabou; amarelo, acaba esta semana; azul, este mês.
- **−** e **+** tiram ou põem um dia na duração. O **⋯** ou a data abrem a janela, com **Como ajustar** (Total, Ainda dura ou Data final).
- **Comprei hoje**: a duração conta de hoje, e a validade e o lote da embalagem antiga saem. Com **Desfazer**.
- **O carrinho**: põe na lista de compras do EconomIA; o mesmo toque tira.
- **Selecionar**: **Alterar** muda a categoria, os cômodos ou a **Duração estimada** de vários (−30, −15, −7, +7, +15, +30 dias ou **Outro**). **Arquivar** leva para os **Arquivados**.

### Substituir e Arquivar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/consumivel.webp" width="260" alt="A ficha de um consumível"></p>

Na ficha, em **Trocar de produto**:

- **Substituir**: quando você comprou outra marca. Escreva o nome do novo ou escolha um arquivado, e a duração. Com a IA ligada, **Trazer de mensagem ou foto** preenche por você. O antigo vai para os arquivados, e o Dura até do novo conta de hoje.
- **Arquivar**: tira de uso sem outro no lugar. O arquivado não é apagado: fica em **Arquivados (N)**, no fim da lista, e na busca. **Voltar a usar** traz de volta.

### Amei e Odiei

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/gostos.webp" width="260" alt="Por que vocês amam?"></p>

O coração na linha marca o que vocês amam. Na ficha, em **Vocês gostaram?**, o **Amei** e o **Odiei** perguntam o porquê. **Mais › Gostos** mostra todos, também os arquivados.

Lá ficam também as **Marcas** e os **Produtos** que não estão no inventário: o **+** abre o **Amar marca ou produto** ou o **Odiar marca ou produto**. O lápis muda tudo, também o gosto, e a lixeira tira.

O EconomIA mostra o coração e o porquê na lista de compras, e nunca sugere uma oferta do que vocês odeiam. O que você marca no **Escolher a marca** de lá vale aqui também.

### Com o EconomIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/compras-economia.webp" width="260" alt="As Compras no EconomIA, na ficha"></p>

Ligue lá os **Consumíveis do InventarIA**, nas Opções, em Reposição. A ficha daqui mostra se o consumível está na lista de compras, a última compra e a Reposição, com **Pôr na lista** e **Repor a cada**. Vale o nome igual ou parecido, e a ficha mostra qual achou.

- O **Comprei hoje** de lá faz o Dura até daqui contar do dia da compra. A duração que você escolher lá vira a Duração estimada. Desfeita no mesmo dia, tudo volta.
- Com o InventarIA fechado na hora, a compra chega depois e conta do dia em que foi feita. Uma compra mais nova anotada aqui vale mais.
- **Já tem em casa**: o EconomIA diz, na lista, quantos você já tem e em que cômodo. A chave fica nas Opções de lá, em Lista de compras. Daqui vão o nome, o cômodo e a quantidade.
