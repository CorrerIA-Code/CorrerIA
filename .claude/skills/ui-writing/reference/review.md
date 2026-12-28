# A revisão dos textos e as fontes

## Como montar uma revisão

- Um arquivo fora do repositório, uma tabela por cartão: «Onde | Texto de hoje | Proposta | Por quê», do pior para o melhor.
- Gravidade: **A** confunde ou não serve para a família; **M** repete ou usa jargão; **B** acabamento.
- Cada item com um código (CO1, T3…), para o dono aprovar pelo código. Nada muda no app antes do sim dele.
- O que o código não diz vira «[a confirmar: …]», uma pergunta ao dono.
- Aponte a tela e a função, não só a linha: outras sessões mudam o código ao mesmo tempo.
- Para uma segunda opinião, rode também o `/ux-copy` do plugin Design (e o `/design-critique` para a tela toda).
  Quando eles discordarem destas regras, valem estas: o português e as reclamações do dono vêm primeiro.


## Fontes

- O `texts.md` (**Textos**, **Como escrever**).
- Lei 15.263/2025, a Política Nacional de Linguagem Simples (art. 4: a pessoa acha, entende e usa a informação; art. 5:
  frases curtas em ordem direta, uma ideia por parágrafo, palavras comuns, sem jargão nem estrangeirismo) e a ABNT NBR
  ISO 24495-1.
- O Padrão Digital de Governo do gov.br, Microcopy (`gov.br/ds/padroes/writing/microcopy`): o erro diz o que falhou e o
  próximo passo; o link diz aonde vai; os termos são sempre os mesmos.
- A skill `ux-copy` do plugin Design da Anthropic (`anthropics/knowledge-work-plugins`) e a `content-designer/ux-writing-skill`
  (o texto tem propósito, é conciso, conversa e é claro). Onde ela discordou do dono (manter «O que vai fica nos servidores do Google», tirar os
  tokens do Uso da IA), valeu a skill.
- As skills de português sem «voz de IA» (`stop-slop-ptbr`, `pt-br`, `portugues-tecnico-controlado`): só as ideias
  (cortar enchimento, nada de estrutura retórica, uma leitura só). Da `portugues-tecnico-controlado` (Kayque Rotondo,
  licença MIT) vieram, reescritas, a regra 11 e o «Não invente» do **Antes de mexer**.
