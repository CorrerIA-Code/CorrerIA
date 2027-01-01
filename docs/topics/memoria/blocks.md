## <img src="../../../apps/memoria/docs/icons/notebook-text.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Blocos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/memoria/docs/blocos.png" width="260" alt="Os blocos"></p>

A tela **Blocos** é a estante. O **+** da barra de baixo cria um bloco, e o lápis de cada um abre os ajustes: o nome, a categoria, de quem é, a cor da capa, a folha (pautada, quadriculada, pontilhada ou lisa), quando abrir sozinho, as **Opções** e apagar. Apagar leva as folhas junto, e o **Desfazer** traz tudo de volta. Cada campo fecha num toque no título, e o aparelho lembra.

- **Filtros**: **De quem é** e **Categoria**. Começa fechado no celular e aberto no computador. Se nenhum bloco passa, a tela tem o **Limpar filtros**.
- **Agrupar por**: **Categoria** (de início, com categorias), **De quem é**, **Horário** (o bloco que abre em mais de um período aparece em cada um) ou **Nenhum**.
- **Ver como**: **Capas** ou **Lista**, com uma linha por bloco: a cor, o nome, as folhas, de quem é e quando abre.
- **Selecionar**, na **Lista** (ou segure o dedo num bloco), marca vários. **Alterar** muda a **Categoria** e o **De quem é** de todos, cada um começando em **Manter**, com **Desfazer**. Se a conexão cair no meio, o aviso diz quantos mudaram, e o **Desfazer** devolve esses. O **X** ou o Voltar saem.
- **Seu dia**, no fim, traz os horários de hoje dos blocos da tela, com o de agora marcado. Toque num deles para abrir.

O aparelho lembra todas as escolhas.

### Abrir sozinho: períodos e horários

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/memoria/docs/abrir-sozinho.webp" width="260" alt="Quando abrir sozinho"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/memoria/docs/periodos.webp" width="260" alt="Os Períodos do dia"></p>

Nos ajustes do bloco, em **Quando abrir sozinho**:

- **Períodos**: Manhã, Tarde e Noite. O começo de cada um fica em **Mais › Configurações › Opções** (de início, 05:00, 12:00 e 18:00).
- **Horários exatos**, como Treino às 07:00 e Diário às 22:00. Escolha a hora e os minutos, de 5 em 5. Para um horário qualquer, como 07:12, toque em **Digitar o horário**, no começo da lista das horas, escreva só os números e toque no ✓.
- **Fica no Agora**: por quanto tempo o horário vale. **Até o próximo** (de início), 1, 2, 3, 4, 6 ou 8 horas ou **Outro tempo**, de 5 minutos a 24 horas. Passado esse tempo, o Agora mostra **Nada agora** até o próximo.

Uma folha também pode ter horário: no **⋯** dela, **Mostrar esta folha às…**. Às 10:00, por exemplo, o Agora abre direto na pauta da reunião.

### O Agora

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/memoria/docs/seu-dia.webp" width="260" alt="O Seu dia"></p>

A tela **Agora** mostra o que vale no momento: o último horário que já começou, até chegar o próximo. No alto ficam o de agora e os dois próximos. Um toque espia outro horário, e **Voltar para agora** volta.

- Quando dois coincidem, a folha com horário vem antes do horário do bloco, que vem antes do período. A folha com horário abre o bloco dela, mesmo que ele não tenha horário.
- Quando nada seu nem de **Todos** tem horário, o Agora diz **Nada com horário** e de quem são os blocos com horário de outras pessoas.
- Se você estiver escrevendo quando chega a hora de outro bloco, a troca espera você terminar.

### De quem é

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/memoria/docs/de-quem.webp" width="260" alt="De quem é"></p>

Nos ajustes do bloco, **De quem é**: **Todos** (de início) ou uma pessoa. O bloco de uma pessoa só abre sozinho no **Agora** dela e só aparece no **Seu dia** dela. Com o CronologIA, cada pessoa aparece na cor escolhida lá, em **Mais › Família**.

Numa instalação nova, isso começa desligado: ligue **Controle por pessoa** em **Mais › Configurações › Opções**. Desligado, some o **De quem é**, também para a IA do CorrerIA, e todo bloco abre no Agora de todos. Ligado de novo, cada bloco volta a ser de quem era.

- O MemorIA sabe quem está usando pelo login do Home Assistant. Um login que não é de uma pessoa cadastrada, como o do tablet na parede, vê todos os blocos no Agora.
- No **Filtros**, **De quem é** começa em você: os seus blocos e os de **Todos**. Dá para escolher outra pessoa ou **Todos**.
- Se o Home Assistant não responder, dá para escrever o nome da pessoa.

**Só eu vejo**, embaixo do **De quem é**, esconde o bloco das outras pessoas:

- Só o seu login do Home Assistant vê o bloco: em Blocos, Folhas, Agora, Tela cheia, Relatório, Gráficos, Exportar e **Apagados**. Ele fica com a marca «só eu vejo».
- O CorrerIA, o CronologIA, o InventarIA, os sensores e o Gemini Notebook não leem o bloco, nem quando é você quem pergunta. A Conversa do MemorIA, no seu login, lê.
- Dá para ligar também pela Conversa do CorrerIA. A partir daí o CorrerIA não vê mais o bloco, e quem desliga é você, aqui.
- Ligar escolhe você no **De quem é**. Escolher outra pessoa, ou **Todos**, desliga.
- O backup e as versões anteriores guardam tudo. Quem administra o Home Assistant alcança esses arquivos.
- Quem importa um arquivo ou restaura um backup não apaga nem abre os blocos **Só eu vejo** das outras pessoas. O **Começar do zero** apaga todos.
- A chave aparece com o **Controle por pessoa** ligado e o MemorIA aberto pelo Home Assistant.

### Arquivar um bloco

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/memoria/docs/arquivar.webp" width="260" alt="Arquivar"></p>

Para um bloco que não se usa mais, mas que vale guardar: nos ajustes dele, em **Opções**, ligue **Arquivar** e toque em **Salvar**. Nada é apagado. O bloco sai da estante, do **Agora**, do **Adicionar** e de **Folhas** (o **Incluir arquivados** mostra as folhas dele). Na Conversa, a IA lê, mas não escreve.

Os arquivados ficam em **Arquivados**, fechado no fim da tela **Blocos**. Abra um e toque em **Desarquivar** para devolver o bloco com tudo como era, inclusive os horários.

### Categorias

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/memoria/docs/categorias.webp" width="260" alt="As Categorias"></p>

Em **Mais › Categorias**, crie categorias para agrupar os blocos, como Trabalho, Casa e Estudos. Toque numa para mudar o nome ou a cor, ou para apagar. Não dá para ter duas com o mesmo nome. Para não usar, desligue **Mais › Configurações › Opções › Usar categorias**.

- Uma categoria que algum bloco usa não sai de vez: fica **inativa**. Ela sai da escolha dos blocos novos, na tela e quando você pede à IA, e os blocos que já a tinham continuam com ela. As inativas ficam no cartão **Inativas**, e a chave **Inativa**, nas **Opções** de cada uma, liga e desliga.
- Escrever no bloco uma Nova com o nome de uma inativa traz ela de volta.
- Um bloco novo criado com uma categoria escolhida no **Filtros** já entra nela, se ela não está inativa.
