---
name: ui-writing
description: Use sempre que escrever, mudar ou revisar um texto que a pessoa vê num app CorrerIA - o nome de um botão ou de uma chave, a frase embaixo da chave, o texto de cima de um cartão, uma dica, um aviso (toast), um erro, uma lista vazia, uma confirmação, os passos de uma configuração, a linha do Mais, a mensagem no celular ou a linha do CHANGELOG para quem usa; e quando o dono disser que um texto está confuso, óbvio ou inútil. Diz como os textos são, do jeito que o dono quer.
---

# Textos da interface

As regras de sempre (**Textos**, **Como escrever**, os nomes iguais, as frases de vazio, espera e erro) estão em
`reference/texts.md`. As da frase da chave e do texto de cima (**Embaixo de uma chave**, **O texto de cima diz para que
serve**) estão no `buttons-and-fields.md` da skill `ui-standards`. Aqui estão as regras que mais voltam nas reclamações do dono, da mais
pedida para a menos, cada uma com um caso destes apps. A base é a Linguagem Simples: a pessoa acha, entende e usa o
texto. Na família: textos curtos, cada coisa dita uma vez, nada óbvio.

## As regras

1. **Diga para que serve e o que a pessoa ganha, não como funciona por dentro.** Nada de etapas, ordem de busca,
   intervalo, cota, «pelo sentido», «o pedido vai a ele». O que a pessoa precisa saber do funcionamento vai para a
   Documentação.
   - CorrerIA 1.135.0: «Escolher as ferramentas pelo sentido (a
     pergunta vai ao Google)» → **Usar o Gemini para achar o app certo**, com «A IA acerta mais qual app usar em cada
     pedido. Cada pergunta também vai para o Google.»
   - CorrerIA: «…o Claude ou o Gemini daqui, sem receber as chaves.» → «Os
     outros apps usam o Claude e o Gemini sem você colar a chave em cada um.»
   - MemorIA 1.83.1: a linha das Categorias no Mais listava os nomes
     delas → «Para agrupar os blocos, cada uma com a sua cor.»

2. **O que a tela já mostra não se escreve.** Nada que o nome do campo, o botão, a chave ou a lista já dizem; nada dito
   duas vezes no mesmo cartão nem no cartão do lado (o texto de cima e a frase da chave contam juntos); nada de contagem ou
   data que ninguém usa.
   - CronologIA 1.185.3: saíram «Feito hoje, volta em…» e «Este item se repete».
   - CronologIA 1.178.0: a dica embaixo do Quem cuida saiu.
   - CronologIA 1.182.1.
   - CorrerIA (revisão de 2026-12-15): o texto de cima do Gemini e do Claude dizia «Os outros apps também o usam por
     aqui», que é o assunto do cartão de baixo, **Chaves para os apps** → «Com a chave, o Gemini pode responder na
     Conversa.»

3. **Tire o que não serve no dia a dia.** De onde o dado veio, nome interno, caminho de arquivo, regra de cobrança, de
   plano ou de privacidade de outro serviço que o app não resolve. Na dúvida, tire.
   - CorrerIA 1.135.0: «A API do Claude é cobrada à parte da assinatura do claude.ai.
     Ponha um limite de gasto no Console.» → saiu. E «O que vai fica nos servidores do
     Google.» → saiu na 1.137.0.
   - EconomIA 1.103.0: o selo do Home Assistant no item saiu.
   - O rodapé do Mais: só a versão e a linha do Sobre.
   - Nota sobre o que não acontece também sai: «Não muda o assistente de voz», «(o site é em inglês)» (CorrerIA, revisão
     de 2026-12-15). Ninguém sente falta quando some.

4. **Palavras de casa, não de código.** Sem nome de função, de campo ou de API, sem inglês, sem sigla solta («HA»,
   «OAuth»). «Tokens» só no Uso da IA. O nome do provedor (Claude, Gemini, Google) só quando a pessoa escolhe ou precisa
   saber para onde vai o que ela escreve. Nome de tela como a tela se chama: «no Agora», «em Mais › Configurações».
   - CorrerIA 1.135.0: «gerar / buscar / embeddings» → «perguntas à IA / pesquisa na internet / achar parecidos».
   - ResolvIA 2.110.3: saiu o nome da lista como veio do Home Assistant.
   - Exceção, CorrerIA 1.137.0: **Claude API** e **Gemini API** são os
     nomes da tela para o Claude e o Gemini com a chave colada aqui, no lugar de «Claude direto» e «Gemini direto».
   - O Uso da IA (vira «pedido» e «cota» vira «limite»): «2 pedidos, 1 recusado pelo limite».

5. **O mesmo nome para a mesma coisa**, no título, no botão, no texto, no aviso, no erro do servidor e em todos os apps
   (a lista **Palavras** do `reference/texts.md`; um nome novo que vale em mais de um app entra lá).
   - GerencIA 1.142.0: o título é sempre **Novo benefício** ou **Editar benefício**.
   -: **Criar backup** em todos.
   - A revisão da primeira versão: o texto livre de uma coisa é **Observações** (numa linha só, **Observação**), e a repetição
     é **Repete** (Não, Todo dia, Toda semana, Todo mês, Todo ano, Outro). O ResolvIA dizia Notas e Repetir para o que o
     CronologIA, que edita o mesmo item, chamava de Observações e Repete.
   - CorrerIA (revisão de 2026-12-15): o erro do servidor dizia «A central está desligada», e o cartão se chama **Chaves
     para os apps**; o texto de cima de Conversas diz «apaga as conversas paradas», e o aviso, «saem sozinhas».
   - CorrerIA 1.134.0: a chave **Usar o Gemini para achar o app certo** avisava «Gemini ligado para achar o app», outro
     nome para a mesma chave. O aviso de uma chave diz o nome dela, sem o «Usar»: «IA ligada», «Tela cheia desligada».

6. **Lista vazia, espera e erro dizem o que houve e o que fazer.** Nunca uma pergunta solta nem um vazio mudo; o erro
   diz o próximo passo, com o caminho da tela.
   - CorrerIA 1.35.1: «Falta
     alguma rotina?» sozinha → «Nenhuma rotina encontrada.» em cima da pergunta.
   - A explicação fica na tela. O motivo de um botão desligado, de um selo ou de um ícone vai numa dica embaixo, nunca só
     no `title`, que no celular não aparece. O **Testar no meu celular** desligado dizia «Você não é uma pessoa da casa no
     Home Assistant.» só no `title` (CorrerIA, GerencIA, EconomIA e ResolvIA): no celular, o botão ficava cinza sem
     explicação, e a frase soava como «você não é da família».
   - O aviso depois de um botão diz o que aconteceu: o **Verificar de novo** avisa «Pronta para conversar» ou o erro,
     não «Verificado» (CorrerIA, IA e Falar).
   - A mensagem do programa vai para o registro; a tela diz o que fazer. «Não consegui falar com o Home Assistant
     ({e}).» → «Não consegui falar com o Home Assistant. Toque em Verificar de novo.» (CorrerIA e OdisseIA, `fala.py`).

7. **A chave e o botão dizem a ação.** O nome da chave é o que ela liga; a frase embaixo diz o que acontece ao ligar,
   nunca «Ligado», «Desligado» nem o que para quando desliga. O botão começa pelo verbo e diz o que vai acontecer.
   - **Embaixo de uma chave**.
   - CorrerIA 1.57.3: a ronda feita hoje diz **Fazer
     de novo**, e embaixo «feita hoje», «feita há 3 dias» ou «nunca feita».

8. **Uma ideia por frase**, em ordem direta e voz ativa, até 20 palavras, sem parêntese dentro da frase. Passos de
   configuração numa lista numerada, um passo por linha. O aviso de um erro aparece uma vez, no passo em que ele pode
   acontecer (no Gemini Notebook do CorrerIA, o redirect_uri_mismatch aparecia três vezes). Sem os vícios de texto de IA do **Como escrever**.
   - **Como escrever**: «O app guarda uma cópia», não «Uma cópia é guardada pelo app».

9. **Nada de futuro, de bastidor de outro serviço nem de recado para quem programa.** Diga o que acontece hoje: nada
   de «quando o Google deixar», «ainda não», «por enquanto». Recado ao dono e diagnóstico vão para o registro.
   - CorrerIA `notebook.py` (revisão de 2026-12-15): «O Google liberou coisas novas no Gemini Notebook: peça para ligar a
     leitura.» A família não tem a quem pedir, e é promessa de futuro.
   - MemorIA: «Uma vez por semana, se o texto mudou. Cada envio é uma cópia nova
     no notebook: o Google ainda não deixa trocar a de antes. Quando deixar, a cópia antiga é trocada.» → «Toda semana,
     se o bloco mudou, manda o texto de novo. Cada envio entra no notebook como uma cópia nova; as antigas ficam lá até
     você apagar.»

10. **O CHANGELOG fala com quem usa**: o que a pessoa vê e faz de diferente, com os nomes da tela, sem nome de função,
    de arquivo ou de programa por dentro.
    - CorrerIA 1.136.0 escreveu «A barra do neko no alto saiu»; para quem usa: «A barra de cima do Chrome virtual saiu».

11. **Uma leitura só.** Ninguém pode ter de perguntar «quem?», «o quê?» ou «qual?».
    - Nada de «ele», «ela», «nele» nem «o mesmo» apontando para a frase de antes: repita o nome, se for curto; se pesar,
      reescreva a frase.
    - Quem faz aparece quando há dúvida («o CorrerIA avisa», «Ligue o prazo»). No estado do cartão, no nome da chave, no
      título e no aviso curto, não: o título já diz quem.
    - A condição abre a frase, e nada fica entre o verbo e o que ele pega. Um pedaço solto no fim gruda na palavra errada.
    - Se o texto já tem o número, ele entra no lugar de «umas», «uns» e «alguma».
    - CorrerIA (revisão de 2026-12-15): «Essa chave parece incompleta. Ela começa com sk-ant-.» (o «Ela» parece a chave
      colada) → «… A chave do Claude começa com sk-ant-.»; «O prazo de cada ronda liga em Mais › Rondas.» → «Ligue o
      prazo de cada ronda em Mais › Rondas.»; «Manda o resumo do mês e o que você pedir para um notebook seu» (o «para um
      notebook» gruda em «pedir») → «Um notebook seu recebe o resumo do mês e o que você pedir.»

## O que fica como está

As duas revisões de 2026-12-15 confirmaram o jeito da família; nenhuma regra acima muda isto:

- Botão no infinitivo, começando pelo verbo: **Salvar e testar**, **Verificar de novo**, **Entrar com o Google**.
- Erro na primeira pessoa do app: «Não consegui gravar a memória…».
- Título, nome de chave, estado do cartão e aviso curto são rótulos, não frases: sem sujeito («Chave ••••1234 ·
  funcionando», «IA ligada»).
- Espera no gerúndio, com reticências: «Montando o resumo…».
- Datas 15/12/2026 e horas 07:00, iguais em todos os apps.
- Três ações curtas cabem numa frase («Copie a chave, cole aqui e toque em Salvar e testar.»); a lista numerada é para
  os passos que levam a outro lugar.

## Antes de mexer

- Ache o texto em todos os lugares: `grep -rn "o texto de hoje"` na fonte da tela (CorrerIA, OdisseIA,
  GerencIA, InventarIA e EconomIA `apps/<app>/web/`, em partes por assunto; CronologIA, MemorIA e ResolvIA `apps/<app>/frontend/src/*.js`), em `shared/`, no servidor, no
  `DOCS.md` e nos `tests/`: os testes da tela conferem muitos textos.
- Memória da IA, Falar, Uso da IA, Sensores, o cartão do CorrerIA, Dados (Versões anteriores, Começar do zero) e Atalho
  no celular dizem a mesma coisa nos 8 apps. Mudou num, mude nos outros, como pede **Os mesmos nomes em todos os apps**.
- Exemplos e textos de teste com dados inventados (Ana, Beto), nunca o que veio num print do dono.
- O texto vale com e sem o Home Assistant: não o cite quando a frase serve nos dois casos (a skill `self-hosted`).
- Não invente: o que o código não diz (quem faz, quanto, quando) vira pergunta ao dono. Ao encurtar, conte antes e
  depois os passos, as condições («se», «quando»), os números e os «não»: todos continuam lá.

## Revisão de cada texto novo

1. A pessoa entende o que ganha sem saber como o app funciona por dentro?
2. Alguma parte já está na tela (o nome do campo, o botão, a chave, o texto de cima)? Tire.
3. Serve para alguma decisão de quem usa, hoje? Se não, tire.
4. Tem nome interno, inglês, sigla, caminho de arquivo ou provedor que não precisa? Troque pela palavra de casa.
5. Uma ideia por frase, até 20 palavras, ordem direta, sem «além disso», sem travessão de efeito?
6. Uma leitura só: algum «ele», «ela», «nele» ou «o mesmo» aponta para a frase de antes? Alguém perguntaria «quem?»?
7. É o mesmo nome do resto da tela, do aviso, do erro e dos outros apps?
8. Vazio, erro ou aviso: diz o que houve e o próximo passo, na tela e não só no `title`?
9. Chave: o nome é a ação e a frase diz o que acontece ao ligar?
10. Nada de «ainda», «por enquanto», «quando … deixar»?
11. Lido em voz alta, alguém da casa falaria assim? Se não, reescreva mais curto.

Uma revisão de todos os textos de um app, para o dono aprovar, e as fontes destas regras: `reference/review.md`.
A tela: a skill `ui-standards`. Ao terminar: a skill `release`.
