## <img src="../../../apps/correria/docs/icons/message-circle.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Conversa com a IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/conversa.png" width="260" alt="A Conversa"></p>

Pergunte, peça uma mudança ou mande uma foto ou um PDF. Dá para mandar várias fotos na mesma mensagem: a IA lê todas, em partes quando são muitas, e a resposta diz de quais é cada parte. Embaixo de cada resposta aparece qual módulo foi usado. **Enter** envia, e **Shift+Enter** quebra a linha.

- **Criar uma coisa nova** pedindo com todas as letras («coloca pão na lista do mercado») é na hora, com o **Desfazer**. **Esperam o Sim**: mudar ou apagar o que já existe, lançar dinheiro no GerencIA, o que vem de uma foto, de um PDF ou da internet, o pedido em forma de pergunta ou com dúvida e o nome ou o valor que você não disse.
- Os botões **Sim** e **Não** aparecem embaixo da mensagem. Escrever «sim», «pode» ou «ok» também vale. O pedido espera até 30 minutos. Se você já pediu outra coisa, o CorrerIA avisa e mostra a de agora.
- **Desfazer** aparece embaixo de um «Feito!», por 10 minutos: a IA propõe o contrário, e você confirma. O que foi editado só volta se a conversa mostra como era antes.
- **Recados**: «avisa o Beto que cheguei» vai para o celular dele, depois do Sim.

### As conversas guardadas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/conversas.webp" width="260" alt="As conversas"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/conversas-ajustes.webp" width="260" alt="O cartão Conversas"></p>

As conversas são de quem está usando a tela. **Nova conversa** começa outra. **Conversas** abre a lista, com a mais recente primeiro; a lixeira apaga, com **Desfazer**, e **Apagar todas** pergunta antes. Na conversa, arrastar o dedo para o lado passa para as outras. A lista e a conversa abrem com o mais recente: o resto da lista vem quando você chega ao fim dela, e **Ver as anteriores**, no alto da conversa, traz as mensagens de antes.

- Um número em vermelho diz quantas respostas você não leu: o Resumo do dia ou uma que chegou com você em outra tela.
- Em **Configurações › Opções › Conversas**, escolha por quanto tempo sem uso uma conversa fica: **7**, **30** (de início) ou **90 dias**, **Sempre** ou **Outro**, de 1 a 3650 dias. Vale também para as mensagens do WhatsApp e do Telegram guardadas aqui e para as **Últimas mensagens**. Antes de apagar todas, o CorrerIA guarda uma cópia em **Configurações › Dados › Versões anteriores**.

### A casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/casa.webp" width="260" alt="O cartão Casa"></p>

«Liga a luz da entrada» e «põe o ar em 23 graus» vão para o Assist do Home Assistant. Dá também para perguntar «o que ficou ligado?» ou «qual a temperatura da sala?». A IA só vê e só mexe no que está exposto ao Assist, em **Configurações > Assistentes de voz > Expor**, lá.

- Ligar, desligar e ajustar é na hora, com **Desfazer**. Abrir ou destrancar uma porta, o portão ou a garagem e mexer no alarme esperam o **Sim**.
- A previsão do tempo, as atualizações pendentes e o último backup valem para todos.
- O **histórico da casa**: o que aconteceu num dia com uma luz, uma porta, um sensor ou o consumo de energia, até 30 dias atrás. Com o **Preço do kWh** no GerencIA, o consumo vem também em reais.
- Liga e desliga em **Configurações › Integrações › Casa** (vem ligada).

### Uma pergunta, vários módulos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/decisao.webp" width="260" alt="A resposta a uma pergunta de decisão"></p>

Numa pergunta de decisão («posso comprar uma TV nova?», «dá para viajar em janeiro?»), a IA lê os módulos que têm a ver: o saldo e as contas, se você já tem um igual, o preço de hoje, a agenda. A resposta traz a conclusão primeiro, depois os números, cada um com o módulo de onde veio. Precisa de pelo menos dois módulos ligados.

### Análise da casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/analise.webp" width="260" alt="A Análise da casa na Conversa"></p>

Peça «faz uma análise da casa», «como estamos?» ou «o que piorou?». A IA lê os números e os gráficos de cada módulo, diz o que está bom, o que está ruim e em qual módulo agir. Fica de fora o que está desligado no módulo e o módulo com o **Usar IA** desligado. Só vão números e nomes que já estão nos módulos.

### É golpe?

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/golpe.webp" width="260" alt="A resposta do É golpe?"></p>

Cole a mensagem ou o print e pergunte «é golpe?». No WhatsApp ou no Telegram, encaminhe ao contato do CorrerIA: com um sinal de golpe, a resposta vem sem você perguntar. O print leva a pergunta na legenda, ou vai logo depois, por até 10 minutos. A resposta mostra o que foi conferido:

- **O site**: desde quando existe, se imita uma marca e se é um link encurtado ou uma página que qualquer um cria. A idade vem do registro público do endereço. Alguns finais, como o **.io**, não têm esse registro, e aí não dá para saber. A lista dos sites oficiais das marcas e a dos encurtadores se atualizam sozinhas, em **Mais › Configurações › Dados › Tabelas**.
- **O Pix**: o tipo da chave e o valor do copia e cola. O nome escrito no código não prova nada: o verdadeiro aparece no banco, antes de pagar.
- **O texto**: pressa, prêmio, pedido de senha, de código ou de dinheiro, número novo, programa para instalar.

O CorrerIA nunca abre o link: só o nome do site sai da casa. Com o **Google Safe Browsing** ligado, a resposta diz também se o link está na lista de sites suspeitos do Google. Se o Google mudar o endereço da lista, a resposta e o cartão dizem que essa conferência está parada, e o resto continua. **Sem sinal nenhum, isso não prova que é verdade.** A mensagem suspeita não entra nas próximas perguntas à IA.

### O que vai para a IA em cada pergunta

Vão as ferramentas dos módulos que a pergunta cita, as da resposta anterior quando ela continua o assunto («e no mês passado?»), a Memória da IA e o básico. Se faltar um módulo, a IA pede. As últimas mensagens da conversa vão junto, inteiras.

Em **Mais › Configurações › Integrações › IA**, abra **Mais opções**:

- **Capricho da resposta**: **Rápido**, **Médio** ou **Caprichado**. Quanto mais capricho, mais a IA pensa antes: demora e gasta mais. Vale para o Claude, o Gemini, o ChatGPT e o OpenRouter, também nos outros módulos.
- **Quantas mensagens a IA lembra**: numa conversa comprida, um número maior evita que ela esqueça o começo.
- **A conversa recomeça depois de**: no WhatsApp e no Telegram, depois desse tempo sem falar.
