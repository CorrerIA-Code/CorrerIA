## <img src="../../../apps/inventaria/docs/icons/tag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Vendas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/vendas.webp" width="260" alt="As Vendas"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/vender.webp" width="260" alt="Pôr à venda"></p>

Na ficha ou na linha de um item da casa ou de um bem, **Pôr à venda** pede o **Preço de venda** e uma **Observação**, os dois opcionais. O item ganha a etiqueta **À venda** e aparece em **Mais › Vendas**, com a soma dos preços. Um consumível não vai à venda.

- O preço já vem com o valor do item. O **Percentual sobre o valor** (−30% a +30%, ou outro) calcula a partir dele. O **Preço de mercado**, com o **SerpApi** ou a **IA**, tem **Buscar preço de mercado** e **Usar este preço**.
- Para vários de uma vez: **Selecionar**, em Buscar, num cômodo ou nas Vendas. **Alterar** muda o preço de todos pelo percentual, e **Como vão ficar** mostra cada um antes. **Tirar da venda** tira, com **Desfazer**.

**Vendido** pede o valor e o dia. O item sai do inventário, do patrimônio e dos outros módulos e vai para **Vendidos**, no fim das Vendas, e fica lá até você apagar. Ali, **Desfazer** traz de volta ao cômodo, e **Apagar** tira de vez. Com o GerencIA, a janela pergunta **Lançar o recebimento no GerencIA?**: o valor entra lá no dia da venda. Com **Não lançar**, o botão continua na linha. Desfazer a venda não apaga o recebimento.

### Vendeu? O resto vai junto

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/ligar-correria.webp" width="260" alt="O cartão CorrerIA"></p>

Ligue em **Mais › Configurações › Integrações › CorrerIA** (começa desligado). A janela **Vendido** mostra também o que era do item nos outros módulos, para você escolher o que parar:

- no **CronologIA**, a manutenção, a rotina e a conta com o nome do item, que param da próxima vez em diante, e o carro da lista dos quilômetros;
- no **GerencIA**, os fixos do item (de um veículo, também o seguro, o IPVA, a garagem e o estacionamento), que ficam até o fim deste mês;
- no **ResolvIA**, as tarefas abertas ligadas ao item, que vão para os apagados de lá.

Nada vem marcado. O **Desfazer** da venda traz tudo de volta, por até 30 dias. Se um módulo não responder, a janela diz qual, e a venda segue sem ele. **Parar o resto**, em **Vendidos**, mostra a lista de novo. A janela lembra ainda de comunicar a venda de um veículo no Detran e de sair das contas de um eletrônico.

## <img src="../../../apps/inventaria/docs/icons/hand.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Emprestado

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/emprestado.webp" width="260" alt="Emprestado para"></p>

Na ficha de um item da casa ou de um bem, toque em **Editar** e abra **Emprestado para**: escreva o nome, ou toque num dos últimos usados, e escolha **Desde**. Não escreva telefone: ele não fica guardado.

- Na lista, a linha ganha a etiqueta **com Beto**. Na ficha, **Com Beto desde 20/12** e o botão **Devolvido**, com **Desfazer**.
- No **Filtros** da tela **Itens**, o **Mostrar › Emprestados** aparece quando algum item está emprestado.
- A busca acha pelo nome da pessoa, e a Conversa e o CorrerIA também sabem: «o que está com o vizinho?».
