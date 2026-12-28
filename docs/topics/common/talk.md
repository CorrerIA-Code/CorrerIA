## Falar

O **microfone** fica no alto da tela, à direita. Toque, fale e toque em **Pronto**. São até 2 minutos de cada vez. O que você falou vira texto, e você confere antes de guardar.

<!-- only: resolvia -->
Fale os itens: «comprar pilhas, trocar a lâmpada da sala e ligar para o encanador». A IA separa os itens e sugere a lista de cada um; dá para trocar um por um. Dentro de uma lista, na dúvida, o item fica nela. Sem IA, o app separa pelas vírgulas e pelo «e».
<!-- end -->
<!-- only: cronologia -->
Fale o compromisso: «dentista quinta às 15h na Clínica Sorriso», «aniversário da Ana sábado, o dia todo». A IA encontra os eventos, como numa mensagem colada.
<!-- end -->
<!-- only: memoria -->
Fale a anotação: «reunião de sexta: levar o orçamento e confirmar o horário com a Ana». A IA organiza o texto, e você revisa antes de criar a folha. Fica também em **Adicionar › Falar**.
<!-- end -->
<!-- only: gerencia -->
Fale os gastos: «gastei 45 no mercado hoje no cartão do Banco Lua e recebi 300 do Beto pelo Pix». A IA separa os gastos, os recebimentos, as contas a pagar e a receber e os investimentos, como numa mensagem colada.
<!-- end -->
<!-- only: inventario -->
Fale os itens: «sofá cinza de três lugares, 2 mil reais; televisão Samsung de 55 polegadas, 3 mil». Fica também em **Adicionar › Falar os itens**. A IA separa o nome, a categoria, a quantidade e o valor. O valor que você falar vale mais que a estimativa dela.

- A IA põe cada item no cômodo dele, pelo que você falou («na sala», «e na cozinha a batedeira») ou pelo objeto. O que ela não souber fica com **Qual cômodo?** para você escolher. O **Cômodo** do alto muda todos de uma vez. Dentro de um cômodo, o que você não disser onde fica vai para ele.
- Sem uma IA que responda, o app separa pelas vírgulas e pelo «e». O valor («2.000 reais», «R$ 500», «dois mil reais») vai para o item anterior.
<!-- end -->
<!-- only: economia -->
Fale os itens: «leite integral, 2 pacotes de café 500 g e detergente». A IA de **Para ler fotos e PDFs** separa os itens, que aparecem na janela **Novo item**. O botão **Falar** está também nessa janela.
<!-- end -->
<!-- only: odisseia -->
Fale o nome do filme, da série, do jogo ou do livro. O que você falou abre no **Adicionar**, na busca.
<!-- end -->
<!-- only: correria -->
Na Conversa, o microfone é o botão redondo, com a caixa vazia. O que você disse vai como a pergunta.

**Resposta em voz alta**: quem pergunta falando ouve a resposta, na voz do próprio aparelho. Embaixo da última resposta, o **Ouvir** lê de novo e o **Parar** para na hora. Para desligar neste aparelho: **Configurações › Integrações › Falar › Responder em voz alta**.
<!-- end -->

<!-- except: correria -->
O X fecha sem mandar nada.
<!-- end -->

### Quem transforma a fala em texto

São duas peças: a **fala para texto** só escreve o que ouviu; quem entende é a IA. Em **Mais › Configurações › Integrações › Falar**, o cartão diz se está pronto e com quem. Em **Fala para texto**, escolha:

<!-- except: correria, odisseia -->
- **Automático**: a do assistente de voz preferido do Home Assistant (**Configurações > Assistentes de voz**). Com o Home Assistant Cloud ela já vem pronta, em português.
<!-- end -->
<!-- only: correria, odisseia -->
- **Automático**: a do Home Assistant Cloud, que já vem pronta. Sem ele, a primeira que entende o microfone.
<!-- end -->
- **Outra do Home Assistant**, como Whisper ou Google AI. O assistente de voz de lá não muda. Se a escolhida sumir, o app volta para a automática.
<!-- except: correria -->
- **Gemini pelo CorrerIA** e **ChatGPT pelo CorrerIA**: aparecem com o **CorrerIA** ligado aqui e a chave de cada um lá. Com o Gemini, o áudio vai para o Google; no nível grátis, o Google usa o áudio para melhorar os produtos dele. Com o ChatGPT, o áudio vai para a OpenAI.
<!-- end -->
<!-- only: correria -->
- **Gemini API** e **ChatGPT API**: aparecem com a chave de cada um. Valem também para os áudios do WhatsApp. Com o Gemini, o áudio vai para o Google; no nível grátis, o Google usa o áudio para melhorar os produtos dele. Com o ChatGPT, o áudio vai para a OpenAI e custa US$ 0,0045 por minuto.
<!-- end -->

**Verificar de novo** procura as falas para texto na hora. Sem nenhuma, **Como configurar** mostra os passos: com o Home Assistant Cloud, já vem pronta; sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer.

### Se o microfone não aparece ou não abre

<!-- except: correria -->
- Ele só aparece com uma fala para texto pronta e a **Usar IA** ligada.
<!-- end -->
<!-- only: correria -->
- Ele só aparece com uma fala para texto pronta. O cartão **Falar** diz o que falta.
<!-- end -->
- Ele precisa do Home Assistant num endereço com https, como o do Home Assistant Cloud, ou do app do celular. Num endereço http, o navegador não deixa usar.
- Na primeira vez, o navegador ou o app do celular pede permissão. Bloqueado, libere no cadeado ao lado do endereço ou nas permissões do app.
- O áudio não fica guardado no app.
<!-- only: inventario -->
- Para não usar nada do Google, escolha uma fala para texto que não seja a do Google AI nem o Gemini pelo CorrerIA.
<!-- end -->
