> Este arquivo monta o manual de vários módulos. O trecho com o nome de um módulo em cima só entra no manual dele.

## <img src="../../icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/{{app}}/docs/ia-ajustes.webp" width="260" alt="O cartão IA"></p>

O {{nome}} não tem IA própria e não guarda chave de API. Ele usa a IA que você configurou no Home Assistant ou, pelo CorrerIA, o Claude, o Gemini e o ChatGPT. Dá para trocar quando quiser.

Em **Mais › Configurações › Integrações › IA**, a chave **Usar IA** liga e desliga tudo o que usa IA, em todos os aparelhos.
###### Só: ResolvIA
Começa ligada. Desligada, somem o **Colar mensagem**, o **Escolher fotos ou PDF**, o **Digitalizar com IA**, o **Falar**, a **Conversa**, o **Sugerir com IA** e o **Uso da IA**.
###### Só: CronologIA
Começa ligada. Desligada, somem o **Falar**, a **Conversa** e, no **Adicionar**, o **Colar mensagem**, o **Escolher fotos ou PDF** e o **Digitalizar com IA**. O **arquivo .ics** continua em **Mais › Configurações › Dados**.
###### Só: MemorIA
Desligada, somem a leitura por IA (o **Organizar**, as fotos e o **Digitalizar com IA**), o **Falar** e a **Conversa**. O **Colar mensagem** continua e cria a folha do jeito que está.
###### Só: GerencIA
Desligada, somem o **Ler com IA**, o **Ler recibo**, o **Falar**, a **Conversa**, o **Atualizar saldos** e as dicas de plano anual, porque o preço delas é conferido pela IA. As dicas de categoria acima da média e o **Trazer o extrato** continuam: não usam IA.
###### Só: InventarIA
Desligada, os botões de IA e o **Falar** somem.
###### Só: EconomIA
Desligada, somem a leitura de fotos e mensagens, os cupons e encartes por print, o **Falar** e a **Conversa**. O **Buscar** continua, só com o que não gasta IA.
###### Só: OdisseIA
Desligada, somem a **Conversa**, o **Falar** e, no **Adicionar**, o **Colar mensagem** e o **Ler com IA**.
###### Em todos

### Uma IA para cada uso

###### Só: ResolvIA
- **Para conversar**: a Conversa, o Falar, as mensagens coladas e as sugestões.
- **Para ler fotos e PDFs**: o Escolher fotos ou PDF, o Digitalizar com IA e a Conversa com um arquivo. Começa **Igual à de conversar**.
###### Só: CronologIA, MemorIA
- **Para conversar**: a Conversa, o Falar e as mensagens coladas.
- **Para ler fotos e PDFs**: o Escolher fotos ou PDF, o Digitalizar com IA e a Conversa com um arquivo. Começa **Igual à de conversar**.
###### Só: GerencIA
- **Para conversar**: a Conversa, o Colar mensagem, o Falar e as páginas que o {{nome}} abre (preços, ofertas, benefícios).
- **Para ler fotos e PDFs**: faturas, prints, fotos e PDFs, no Ler com IA, na Conversa e pelo WhatsApp ou pelo Telegram. Começa **Igual à de conversar**.
- **Para pesquisar na internet**: a busca na web das assinaturas em promoção. Começa **Igual à de conversar**. Pelo Home Assistant, a IA precisa da busca na web ligada lá.
###### Só: InventarIA
- **Para conversar**: a Conversa, o Falar e as mensagens coladas.
- **Para ler fotos e PDFs**: ler fotos, catalogar e a Conversa com um arquivo. Começa **Igual à de conversar**.
- **Para pesquisar na internet**: as Novidades, os recursos e os pareceres. Começa **Igual à de conversar**. Pelo Home Assistant, a IA precisa da busca na web ligada lá.
###### Só: EconomIA
- **Para conversar**: a Conversa.
- **Para ler fotos e PDFs**: as fotos, os prints, as mensagens coladas e os itens falados. Começa **Igual à de conversar**.
- **Para pesquisar na internet**: a busca das ofertas. Começa **Igual à de conversar**. Pelo Home Assistant, a IA precisa da busca na web ligada lá (veja abaixo).
- **Para reconhecer o mesmo produto nas lojas e ofertas**: **Gemini pelo CorrerIA** ou **Nenhuma** (veja **Reconhecer o mesmo produto nas lojas e ofertas**).
###### Só: OdisseIA
- **Para conversar**: a Conversa e as mensagens coladas.
- **Para ler fotos**: o Ler com IA e a Conversa com fotos. Vazia, é a de conversar.
- **Para pesquisar na internet**: o que a lista não tem. Vazia, é a de conversar. Pelo Home Assistant, a IA precisa da busca na web ligada lá.
###### Em todos

«Padrão do Home Assistant» usa a IA preferida de lá, em **Configurações > Sistema > Geral**. Assim uma IA mais barata, como o Claude Haiku ou o Gemini Flash-Lite, conversa, e uma mais caprichada, como o Claude Sonnet, lê as fotos. **Verificar de novo** confere se a IA está pronta.

### Claude, Gemini e ChatGPT pelo CorrerIA

1. No CorrerIA, ponha a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter e ligue **Dividir com os outros módulos**, em **Chaves para os módulos**.
2. Aqui, em **Mais › Configurações › Integrações › CorrerIA**, ligue **Usar com o CorrerIA**.
3. Nas caixas da IA, escolha **Claude pelo CorrerIA**, **Gemini pelo CorrerIA**, **ChatGPT pelo CorrerIA** ou **OpenRouter pelo CorrerIA**.

- A chave fica só no CorrerIA. As fotos e os PDFs vão por ele. Se passarem do tamanho que cabe num pedido, a tela diz.
- O **OpenRouter pelo CorrerIA** tem modelos grátis, com limite por dia. Ele não lê PDF nem pesquisa na internet, e alguns modelos dele não leem foto.
###### Só: GerencIA, InventarIA, EconomIA, OdisseIA
- Em **Para pesquisar na internet**, o Claude e o ChatGPT usam a busca na web deles, e o Gemini, a Busca do Google. Não precisa ligar nada no Home Assistant. Com **Igual à de conversar**, a de conversar pelo CorrerIA também pesquisa.
- Um CorrerIA desatualizado não pesquisa, e os três não aparecem nessa caixa. Atualize o CorrerIA ou escolha uma IA do Home Assistant.
###### Só: GerencIA
- Vai pela IA escolhida tudo o que usa IA: o Ler com IA, o Ler recibo, o Falar, a Conversa, as dicas, os benefícios, as milhas, as ofertas e as faturas por e-mail.
###### Em todos
- Cada módulo tem um limite de pedidos por dia, de início 200. Ele fica no CorrerIA, em **Chaves para os módulos**.
- Se a chave sair do CorrerIA ou você desligar a ligação aqui, a IA escolhida continua na caixa, só com o nome, e o alto do cartão diz por quê. O {{nome}} fica sem IA até você escolher outra: ele nunca troca sozinho.
- No limite, o {{nome}} diz «O limite do dia no CorrerIA acabou. Tente de novo em …». Se o CorrerIA recusa, «O CorrerIA não deixou: confira Chaves para os módulos no CorrerIA». Sem resposta, «O Claude pelo CorrerIA não respondeu. Tente de novo.», com o nome da IA escolhida.

### Configurar uma IA no Home Assistant

1. Em **Configurações > Dispositivos e serviços > Adicionar integração**, escolha a integração e siga os passos.
2. Na página da integração, adicione uma **tarefa de IA** (AI Task). Para ler fotos, escolha um modelo que entenda imagens.
3. No {{nome}}, abra **Mais › Configurações › Integrações › IA** e escolha essa IA.

| Integração | Observação |
|---|---|
| Anthropic (Claude) | Precisa de chave da API da Anthropic. Lê fotos. |
| OpenAI | Precisa de chave da API da OpenAI. Lê fotos. |
| Google Gemini | Costuma ter uma cota gratuita. Lê fotos. |
| Ollama | Roda na sua rede, sem custo e sem mandar nada para fora. Para fotos, use um modelo que entenda imagens, como `qwen2.5vl` ou `gemma3`. |

###### Menos: EconomIA
Para a IA do Home Assistant ler uma foto, o {{nome}} copia a foto por alguns segundos para `media/{{id}}/ia-temp` e apaga a cópia em seguida. Pelo CorrerIA, a foto vai direto.
###### Só: OdisseIA
Se o {{nome}} não consegue gravar lá, o erro pede para conferir o espaço livre e reiniciar o OdisseIA.
###### Só: InventarIA
A IA não recebe número de série, IMEI nem dados pessoais: as instruções pedem só a descrição do objeto.
###### Só: CronologIA
A IA recebe a data e o fuso de hoje, para entender «amanhã» ou «quinta». Nas **Informações médicas** de um remédio, ela recebe também o perfil e a idade de quem toma, sem o nome nem a data de nascimento.
###### Só: GerencIA
A IA precisa aceitar anexos para ler imagem e PDF. Se ela não aceitar o PDF, o {{nome}} manda só o texto do arquivo. Sem nenhuma IA, o cartão mostra **Como configurar**.
###### Só: EconomIA
Para a **busca na web** da IA de pesquisar:

- **Anthropic**: marque **Enable web search** na engrenagem da tarefa de IA escolhida (a do assistente de conversa não vale para ela). O **Maximum web searches** é o limite de buscas por resposta. Quando acaba no meio, a IA traz o que já achou, e o resto vem na próxima busca. Se a IA disser que não buscou, o EconomIA testa como no **Verificar de novo**. Com a busca na web funcionando, ele pergunta mais uma vez e, sem resposta, segue com as outras lojas: aquele grupo fica com o resultado anterior. Sem a busca na web, ele para e avisa.
- **Google Gemini**: a Pesquisa Google só funciona num **assistente de conversa**. Nas opções do Google Generative AI, crie ou ajuste um assistente com «Controlar o Home Assistant» em nenhum e **Enable Google Search tool** ligado, e escolha esse assistente.
- **Para ler fotos e PDFs**, escolha uma tarefa de IA que aceite imagens (Google AI Task e Anthropic aceitam).

###### Só: ResolvIA
Sem IA configurada, a mensagem colada é separada por linhas, vírgulas e «e». Só a leitura de fotos fica desligada.
###### Só: CronologIA
Sem IA configurada, todo o resto funciona, inclusive importar arquivos .ics.
###### Só: MemorIA
Sem IA configurada, todo o resto funciona. A mensagem colada vira uma folha do jeito que está.
###### Só: InventarIA
Sem IA configurada, todo o resto funciona.
