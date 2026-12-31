> Este arquivo monta o manual de vários módulos. O trecho com o nome de um módulo em cima só entra no manual dele.

## <img src="../../icons/mic.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Falar

###### Menos: ResolvIA
<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/{{app}}/docs/falar.webp" width="260" alt="O Falar"></p>
###### Em todos

O **microfone** fica no alto da tela, à direita. Toque, fale e toque em **Pronto**. São 2 minutos de cada vez, de início; em **Configurações › Integrações › Falar › Mais opções**, escolha de 1 a 5. O que você falou vira texto, e você confere antes de guardar.

###### Só: ResolvIA
Fale o que precisa: «comprar pilhas, trocar a lâmpada da sala e ligar para o encanador». A IA separa cada coisa e sugere a lista dela; dá para trocar uma por uma. Dentro de uma lista, na dúvida, fica nela. Sem IA, o {{nome}} separa pelas vírgulas e pelo «e».
###### Só: CronologIA
Fale o compromisso: «dentista quinta às 15h na Clínica Sorriso», «aniversário da Ana sábado, o dia todo». A IA encontra os compromissos, como numa mensagem colada.
###### Só: MemorIA
Fale a anotação: «reunião de sexta: levar o orçamento e confirmar o horário com a Ana». A IA organiza o texto, e você revisa antes de criar a folha. Fica também em **Adicionar › Falar**.
###### Só: GerencIA
Fale os gastos: «gastei 45 no mercado hoje no cartão do Banco Lua e recebi 300 do Beto pelo Pix». A IA separa os gastos, os recebimentos, as contas a pagar e a receber e os investimentos, como numa mensagem colada.
###### Só: InventarIA
Fale os itens: «sofá cinza de três lugares, 2 mil reais; televisão preta de 55 polegadas, 3 mil». Fica também em **Adicionar › Falar os itens**. A IA separa o nome, a categoria, a quantidade e o valor. O valor que você falar vale mais que a estimativa dela.

- A IA põe cada item no cômodo dele, pelo que você falou («na sala», «e na cozinha a batedeira») ou pelo objeto. O que ela não souber fica com **Qual cômodo?** para você escolher. O **Cômodo** do alto muda todos de uma vez. Dentro de um cômodo, o que você não disser onde fica vai para ele.
- Sem uma IA que responda, o {{nome}} separa pelas vírgulas e pelo «e». O valor («2.000 reais», «R$ 500», «dois mil reais») vai para o item anterior.
###### Só: EconomIA
Fale os itens: «leite integral, 2 pacotes de café 500 g e detergente». A IA de **Para ler fotos e PDFs** separa os itens, que aparecem na janela **Novo item**. O botão **Falar** está também nessa janela.
###### Só: OdisseIA
Fale o nome do filme, da série, do jogo ou do livro. O que você falou abre no **Adicionar**, na busca.
###### Só: CorrerIA
Na Conversa, o microfone é o botão redondo, com a caixa vazia. O que você disse vai como a pergunta.

**Resposta em voz alta**: quem pergunta falando ouve a resposta, na voz do próprio aparelho. Embaixo da última resposta, o **Ouvir** lê de novo e o **Parar** para na hora. Para desligar neste aparelho: **Configurações › Integrações › Falar › Responder em voz alta**.

###### Menos: CorrerIA
O X fecha sem mandar nada.
###### Em todos

### Quem transforma a fala em texto

###### Menos: ResolvIA
<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/{{app}}/docs/falar-ajustes.webp" width="260" alt="O cartão Falar"></p>
###### Em todos

São duas peças: a **fala para texto** só escreve o que ouviu; quem entende é a IA. Em **Mais › Configurações › Integrações › Falar**, o cartão diz se está pronto e com quem. Em **Passar a fala para texto**, escolha:

###### Menos: CorrerIA, OdisseIA
- **Automático**: a do assistente de voz preferido do Home Assistant (**Configurações > Assistentes de voz**). Com o Home Assistant Cloud ela já vem pronta, em português.
###### Só: CorrerIA, OdisseIA
- **Automático**: a do Home Assistant Cloud, que já vem pronta. Sem ele, a primeira que entende o microfone.
###### Em todos
- **Outra do Home Assistant**, como Whisper ou Google AI. O assistente de voz de lá não muda. Se a escolhida sumir, o {{nome}} volta para a automática.
###### Menos: CorrerIA
- **Gemini pelo CorrerIA** e **ChatGPT pelo CorrerIA**: aparecem com o **CorrerIA** ligado aqui e a chave de cada um lá. O áudio sai da casa: embaixo da escolha, o cartão diz para onde ele vai e o que a empresa faz com ele.
###### Só: CorrerIA
- **Gemini API** e **ChatGPT API**: aparecem com a chave de cada um. Valem também para os áudios do WhatsApp e do Telegram. O áudio sai da casa: embaixo da escolha, o cartão diz para onde ele vai e o que a empresa faz com ele. O ChatGPT cobra por minuto, e o **Uso da IA** mostra quanto.
###### Em todos

**Verificar de novo** procura as falas para texto na hora. Sem nenhuma, **Como configurar** mostra os passos: com o Home Assistant Cloud, já vem pronta; sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer.

### Se o microfone não aparece ou não abre

###### Menos: CorrerIA
- Ele só aparece com uma fala para texto pronta e a **Usar IA** ligada.
###### Só: CorrerIA
- Ele só aparece com uma fala para texto pronta. O cartão **Falar** diz o que falta.
###### Em todos
- Ele precisa do Home Assistant num endereço com https, como o do Home Assistant Cloud, ou do app do celular. Num endereço http, o navegador não deixa usar.
- Na primeira vez, o navegador ou o app do celular pede permissão. Bloqueado, libere no cadeado ao lado do endereço ou nas permissões do app.
- O áudio não fica guardado no {{nome}}.
###### Só: InventarIA
- Para não usar nada do Google, escolha uma fala para texto que não seja a do Google AI nem o Gemini pelo CorrerIA.
