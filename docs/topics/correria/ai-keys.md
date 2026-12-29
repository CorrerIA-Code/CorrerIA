## Claude API, Gemini API e ChatGPT API

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/gemini.webp" width="260" alt="O cartão Gemini"></p>

Em **Configurações › Integrações**, os cartões **Gemini**, **Claude** e **ChatGPT**: a chave de cada um fica só no CorrerIA e serve também para os outros módulos. Dá para usar um, dois ou os três. Só quem administra põe, troca e apaga as chaves e entra nas contas.

- **Gemini**: crie a chave no [Google AI Studio](https://aistudio.google.com/apikey) (**Criar chave de API**). Para a pesquisa na internet funcionar e o Google não usar os textos, ligue o faturamento do projeto.
- **Claude**: crie a chave no [Claude Console](https://platform.claude.com/settings/keys) (**API Keys > Create Key**). A conta é separada da do claude.ai.
- **ChatGPT**: crie a chave na [OpenAI Platform](https://platform.openai.com/settings/organization/api-keys) (**API keys > Create new secret key**). O uso é pago por créditos, em **Billing**, à parte da assinatura. Os planos Pro e Business incluem créditos por mês, que o dono da conta ativa nas configurações de cobrança.

Cole e toque em **Salvar e testar**. Só o fim da chave aparece depois. **Apagar** tira.

### A IA de cada uso

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/ia-ajustes.webp" width="260" alt="O cartão IA"></p>

No cartão **IA**:

- **Para conversar**: uma IA do Home Assistant (de início, a padrão de lá), o **Claude API**, o **Gemini API** ou o **ChatGPT API**. Vale para a Conversa, o WhatsApp e o Resumo. Se a escolhida não responder, a Conversa diz isso; outra não entra no lugar. Sem a chave do Claude, volta para a do Home Assistant.
- **Para ler fotos e PDFs**: começa **Igual à de conversar**. Lê o arquivo que não é de nenhum módulo («o que diz este papel?»). A do Home Assistant precisa ler foto; as outras aparecem como «só texto».
- **Para pesquisar na internet**: começa **Igual à de conversar**. Pelo Home Assistant, a IA precisa da busca na web ligada. As fontes aparecem em links. No WhatsApp, a IA não pesquisa: é a regra do WhatsApp.
- **Entender de qual módulo é cada pergunta** (com a chave do Gemini e uma IA do Home Assistant para conversar): o Gemini acha as ações mais perto do assunto. Cada pergunta também vai para o Google. De início, vem ligada só se a IA que conversa já é do Google. Sem resposta em 3 segundos, a pergunta vai sem essa ajuda.

**Verificar de novo** relê as IAs. Cada pesquisa na internet custa US$ 10 por mil buscas no Claude (até 3 por mensagem) e no ChatGPT, e US$ 14 no Gemini, depois das 5.000 grátis do mês, só com o faturamento.

### Chaves para os módulos

**Dividir com os outros módulos** (ligada de início): eles usam o Claude, o Gemini e o ChatGPT daqui, sem você colar a chave em cada um. Serve para conversar, ler fotos, pesquisar, passar a fala para texto, reconhecer o mesmo produto (o EconomIA) e escrever uma conversa gravada (o MemorIA; cada 6 minutos e meio contam uma fala). Em cada módulo, elas aparecem como **Claude pelo CorrerIA**, **Gemini pelo CorrerIA** e **ChatGPT pelo CorrerIA**.

**Limite de cada módulo**: **Perguntas por dia** 200, **Pesquisas por dia** 30, **Falas por dia** 100 e **Comparações de produto por minuto** 600. **Quem usou** mostra cada módulo, o quê e quantas vezes hoje. Desligada, os módulos voltam às IAs do Home Assistant.

### Modelo

A lista vem de cada empresa e se atualiza ao ligar, a cada 12 horas e no **Salvar e testar**. Do Claude e do ChatGPT aparece o mais novo de cada linha; do Gemini, o mais novo de cada família, sem as prévias. Uma chave nova começa no **Gemini Helium**, no **Claude Opus 5.6** ou no **GPT-6.2 Sol**.

- Ao escolher outro, o CorrerIA testa antes de trocar. Os outros módulos usam o modelo escolhido aqui.
- **O mais novo**, no alto da lista, troca sozinho por um novo do mesmo tipo, depois do teste. Escolher um modelo desliga.
- Quando o escolhido sai do ar, entra o mais novo da mesma linha, e a frase embaixo do campo diz qual.
- **Melhor custo-benefício** marca o Claude Sonnet 5.6, o GPT-6.1 Terra e o Gemini 3.8 Flash até o fim de 2026. Em 1º de janeiro de 2027, o 3.8 Flash passa a custar o mesmo que o Helium, e a etiqueta vai para o Helium.
- Quando sai um modelo, uma linha na Conversa e nos Gráficos diz o nome. Se O mais novo trocou e o preço mudou, ela mostra os dois.

Os preços em dezembro de 2026, em US$ por milhão de tokens de entrada e de saída:

| IA | Modelos |
|---|---|
| Gemini | Helium 1,50 e 7,50; 4 Neon 3 e 15 (só com o faturamento); 4 Carbon 4 e 20; 3.8 Flash 0,75 e 3,75; 3.5 Flash-Lite 0,30 e 2,50 |
| Claude | Fable 5.2 8 e 40; Opus 5.6 4 e 20; Sonnet 5.6 2 e 10; Haiku 5.5 0,10 e 0,50 (0,50 e 2,50 num pedido com mais de 100 mil tokens) |
| ChatGPT | GPT-6.3 Astra 8 e 40; GPT-6.2 Sol 2 e 10; GPT-6.1 Terra 1 e 5; GPT-6 Luna 0,10 e 0,50 (o dobro, e uma vez e meia na saída, num pedido com mais de 272 mil) |

O IMEI, o número de série e o telefone saem de todo texto antes de ir para o Google, a Anthropic ou a OpenAI. O CorrerIA pede para a OpenAI não guardar a conversa.
