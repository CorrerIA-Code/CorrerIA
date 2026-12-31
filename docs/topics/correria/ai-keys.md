## <img src="../../../apps/correria/docs/icons/key.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Claude API, Gemini API e ChatGPT API

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/gemini.webp" width="260" alt="O cartão Gemini"></p>

Em **Configurações › Integrações**, os cartões **Gemini**, **Claude** e **ChatGPT**: a chave de cada um fica só no CorrerIA e serve também para os outros módulos. Dá para usar um, dois ou os três. As IAs grátis ficam no cartão **OpenRouter**, explicado mais abaixo. Só quem administra põe, troca e apaga as chaves e entra nas contas.

- **Gemini**: crie a chave no [Google AI Studio](https://aistudio.google.com/apikey) (**Criar chave de API**). Para a pesquisa na internet funcionar e o Google não usar os textos, ligue o faturamento do projeto.
- **Claude**: crie a chave no [Claude Console](https://platform.claude.com/settings/keys) (**API Keys > Create Key**). A conta é separada da do claude.ai.
- **ChatGPT**: crie a chave na [OpenAI Platform](https://platform.openai.com/settings/organization/api-keys) (**API keys > Create new secret key**). O uso é pago por créditos, em **Billing**, à parte da assinatura. Os planos Pro e Business incluem créditos por mês, que o dono da conta ativa nas configurações de cobrança.

Cole e toque em **Salvar e testar**. Só o fim da chave aparece depois. **Apagar** tira.

### A IA de cada uso

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/ia-ajustes.webp" width="260" alt="O cartão IA"></p>

No cartão **IA**:

- **Para conversar**: uma IA do Home Assistant (de início, a padrão de lá), o **Claude API**, o **Gemini API**, o **ChatGPT API** ou o **OpenRouter API**. Vale para a Conversa, o WhatsApp, o Telegram e o Resumo. Se a escolhida não responder, a Conversa diz isso; outra não entra no lugar. Sem a chave do Claude, volta para a do Home Assistant.
- **Para ler fotos e PDFs**: começa **Igual à de conversar**. Lê o arquivo que não é de nenhum módulo («o que diz este papel?»). A do Home Assistant precisa ler foto; as outras aparecem como «só texto».
- **Para pesquisar na internet**: começa **Igual à de conversar**. Com o **Tavily** ligado, ela só entra quando os créditos dele acabam. Pelo Home Assistant, a IA precisa da busca na web ligada. As fontes aparecem em links. No WhatsApp, a IA não pesquisa: é a regra do WhatsApp. No Telegram também não.
- **Mais opções › Esperar a IA por até**: de início, cada pedido tem o tempo dele, e uma foto ou um PDF espera mais que uma pergunta. Se a sua IA roda em casa ou a internet é lenta, escolha até 15 minutos. Vale para todos os módulos.
- **Entender de qual módulo é cada pergunta** (com a chave do Gemini e uma IA do Home Assistant para conversar): o Gemini acha as ações mais perto do assunto. Cada pergunta também vai para o Google. De início, vem ligada só se a IA que conversa já é do Google. Sem resposta em 3 segundos, a pergunta vai sem essa ajuda.

**Verificar de novo** relê as IAs. Cada pesquisa na internet também custa: o **Uso da IA** soma o valor e mostra quantas buscas foram. Com o faturamento, o Gemini dá algumas grátis por mês: quantas, a [página de preços do Google](https://ai.google.dev/gemini-api/docs/pricing) diz.

### Chaves para os módulos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/chaves.webp" width="260" alt="O cartão Chaves para os módulos"></p>

**Dividir com os outros módulos** (ligada de início): eles usam o Claude, o Gemini, o ChatGPT e o OpenRouter daqui, sem você colar a chave em cada um. Serve para conversar, ler fotos, pesquisar, passar a fala para texto, reconhecer o mesmo produto (o EconomIA) e escrever uma conversa gravada (o MemorIA; cada 6 minutos e meio contam uma fala). Em cada módulo, elas aparecem como **Claude pelo CorrerIA**, **Gemini pelo CorrerIA**, **ChatGPT pelo CorrerIA** e **OpenRouter pelo CorrerIA**.

**Limite de cada módulo**: **Perguntas por dia** 200, **Pesquisas por dia** 30, **Falas por dia** 100 e **Comparações de produto por minuto** 600. **Quem usou** mostra cada módulo, o quê e quantas vezes hoje. Desligada, os módulos voltam às IAs do Home Assistant.

### Modelo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/modelo.webp" width="260" alt="O campo Modelo, com o aviso de que ele vai sair do ar"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/lista-modelos.webp" width="260" alt="A lista de modelos do Gemini, com o preço de cada um"></p>

A lista vem de cada empresa e se atualiza ao ligar, a cada 12 horas e no **Salvar e testar**. Do Claude e do ChatGPT aparece o mais novo de cada linha; do Gemini, o mais novo de cada família, sem as prévias. Uma chave nova começa no **Helium**, do Gemini, no **Opus**, do Claude, ou no **Sol**, do ChatGPT: o mais novo da linha que não tem dia para sair do ar.

- Ao escolher outro, o CorrerIA testa antes de trocar. Os outros módulos usam o modelo escolhido aqui.
- **O mais novo**, no alto da lista, troca sozinho por um novo do mesmo tipo, depois do teste. Escolher um modelo desliga.
- Trinta dias antes de o escolhido sair do ar, a frase embaixo do campo, a Conversa e os Gráficos dizem o dia e quem entra no lugar. Quando ele sai, a troca é sozinha: entra o que a empresa manda usar ou, sem ele, o mais novo da mesma linha.
- Os modelos que passam a fala para texto e que reconhecem o mesmo produto trocam sozinhos do mesmo jeito.
- **Melhor custo-benefício** marca, em cada empresa, o modelo que mais entrega pelo preço.
- Quando sai um modelo, uma linha na Conversa e nos Gráficos diz o nome. Se O mais novo trocou e o preço mudou, ela mostra os dois.

**O preço de cada modelo** aparece na lista e embaixo do campo **Modelo**, em US$ por milhão de tokens de entrada e de saída. Um pedido muito grande custa mais em alguns modelos. O **Uso da IA** diz a data da última leitura.

### Tabelas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/tabelas.webp" width="260" alt="O cartão Tabelas"></p>

Os preços vêm das páginas da Anthropic, do Google e da OpenAI, numa tabela que o CorrerIA busca todo dia, sem você atualizar o módulo. Um preço com dia marcado para mudar troca sozinho no dia certo.

Em **Mais › Configurações › Dados › Tabelas**, cada linha diz quando a tabela foi conferida e abre a fonte. **Atualizar agora** busca na hora. O modelo que a tabela não tem usa o preço do [models.dev](https://models.dev/), e todos usam se ela ficar mais de 7 dias sem leitura nova.

O mesmo cartão tem outras, que o CorrerIA também busca uma vez por dia:

- **Cidades dos aeroportos**: a cidade que aparece no quadro **Próximo voo**, da lista pública do [OurAirports](https://ourairports.com/data/).
- **Limites do ar e da terra**: os números dos quadros **Ar da casa** e **Plantas**.
- **Sites oficiais, para o É golpe?**: os sites das marcas que os golpes mais imitam, e os encurtadores de link. Um site novo entra sozinho quando o Wikidata ou o Banco Central o indicam e o dono dele no [registro.br](https://registro.br/tecnologia/ferramentas/whois/) é a própria empresa.
- **Preço do WhatsApp**: quantas respostas a Meta dá de graça por mês e quanto custa cada uma depois.
- **Entrada na Amazon, para a Alexa**: a versão do aplicativo com que o CorrerIA entra na sua conta.
- **Consulta da nota em cada estado**: onde a nota fiscal abre pela chave, da lista das secretarias da Fazenda.
- **Formas de pagamento da nota**: o nome de cada forma de pagamento e de cada bandeira de cartão da nota fiscal, das tabelas do [Portal da NF-e](https://www.nfe.fazenda.gov.br/).
- **Limites do OpenRouter**: quantos pedidos grátis ele dá, para antes de a sua conta responder.
- **Limites do Google**: quantas buscas por dia a chave do YouTube dá.
- **Fim dos modelos de IA**: o dia em que cada modelo sai do ar e o que usar no lugar, das páginas da Anthropic, do Google e da OpenAI.

Nos pedidos dos outros módulos, o CorrerIA tira do texto o IMEI, o número de série e o telefone antes de mandar para a IA. Na Conversa, no WhatsApp, no Telegram e na leitura dos e-mails, não: o que você escreve e o que os módulos respondem vão inteiros. As fotos e os PDFs também vão como estão. O CorrerIA pede para a OpenAI não guardar a conversa.
