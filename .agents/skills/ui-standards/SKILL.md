---
name: ui-standards
description: Use antes de criar ou mudar qualquer tela, janela, cartão, botão, campo, escolha, filtro, lista, aba, menu, Configurações, aba Dados, relatório, PDF, gráfico, CSS, tamanho de letra ou espaçamento de um app CorrerIA; e quando pedirem uma tela igual à dos outros apps, no padrão ou para todos, ou mandarem uma captura dela. São os padrões de tela dos 8 apps, com as medidas exatas de cada papel e a conferência antes de terminar.
---

# Padrões de tela

Vale para os 8 apps. Aqui estão as **medidas** de cada papel, o que é **proibido** e a **conferência** antes de terminar.
As regras de cada assunto estão em `reference/` (o quadro do fim diz qual ler). As classes e os tokens de cada app, a
referência de cada papel e a régua para o teste de tela estão em `reference/measures.md`: leia antes de escrever CSS.

**Primeiro, procure em `shared/web` e `shared/lit`**: o botão, a caixa de seleção, a busca ou o cartão que você ia escrever
quase sempre já existe. Botões lado a lado têm o mesmo tamanho e ficam alinhados; nada torto.

Quase todo erro de tela é o mesmo papel com duas medidas. A regra de ouro: **todo elemento novo tem um papel
da tabela e usa a classe que o app já tem para esse papel.** Nada de CSS novo, tamanho novo ou vão novo para um papel que
já existe.

## As medidas (iguais nos 8 apps)

Cor secundária, cinza, cor do app e borda forte: o token de cada app está em `reference/measures.md`.

| Papel | Medida |
|---|---|
| Título da tela | 700 34px/1.02, fonte condensada, cor do texto, ícone num quadrado; linha de 6 px 14 px abaixo; 18 px até o 1º bloco |
| Título do cartão | quadrado de 38 px (cantos 11, fundo da cor do app clarinha, ícone 20–21 px) + 700 23px/1.1 condensada; 12 px entre os dois; 12–14 px até o conteúdo |
| Título de um grupo da lista | quadrado de 36 px + 600 20px/1.2 condensada; quantos em 14 px cinza; a seta |
| Título de uma janela | o ícone num quadrado de 32 px + 600 22px/1.2 condensada; o X à direita |
| Nome do app | no alto, 600 21px/1 condensada; na barra lateral, 700 23px/1; no fim do Mais, 600 19px/1.3 condensada; o IA na cor do app |
| Linha do Mais | 76 px; o ícone num quadrado; o nome em 600 17px, a letra comum; embaixo, uma linha cinza do que é; a seta |
| **Título de campo ou de grupo dentro do cartão** («Período do caixa», «Vários de uma vez», o título de um campo da janela) | ícone 18 px na cor do app + **500 14px/1.3 na cor secundária**, frase normal (só a 1ª maiúscula), 8 px entre ícone e nome; **7–8 px até os botões ou o campo** |
| Linha que dobra (Filtros, Agrupar por, Ordenar por) | 40 px; ícone 18 px na cor do app; 500 15px/1.2 na cor do texto; «· o escolhido» em cinza, numa linha, com «…»; a seta de 18 px, cinza, à direita; aberta, 8 px até a linha seguinte |
| Opção das Configurações, linha do Exportar, das Tabelas e da Memória da IA, estado de uma integração («Pronto para ouvir») | o nome em **600 16px**, cor do texto, ícone 18 px; a frase de baixo em **400 14px/1.4**, cinza, 2 px abaixo, alinhada ao nome (26 px com ícone); a chave no fim da linha |
| Frase do alto do cartão, passos («No app do Home Assistant: …») | 400 14px/1.5, cinza; os passos, na cor secundária, com o que se toca em 600 na cor do texto |
| Dica embaixo de um campo (quando há) | 400 13px/1.45, cinza, ícone 17 px |
| **Botão de escolha** | **50 px**; borda **1.5 px** na cor da borda forte; cantos 12; **500 14px/1.2** na cor secundária; ícone **17 px ao lado** do texto, na cor dele, 6 px de vão; grade de colunas iguais, 8 px entre eles, até a borda do campo. Marcado: fundo e borda na cor do app, texto `on-accent`, 600. Com cor própria (categoria, lista, banco, cômodo): o pontinho de 10 px no lugar do ícone e, marcado, o fundo com 18% da cor e a borda na cor |
| Botão de ação (contorno) | 50 px; borda 1.5 px; cantos 12; 500 15px/1.2 na cor do texto; ícone 18 px ao lado, 8–9 px de vão; laterais 18 px. Celular: largura do cartão (dois dividem a linha). Computador: 280 px, à direita |
| Botão principal | o mesmo, cheio de verde `#1a7f37` (`--action`), texto branco, 600; um só por cartão ou janela |
| Nova / Adicionar da tela | o mesmo, cheio de laranja `#c83c0a` (`--new`), texto branco, 600 |
| Apagar | contorno: borda 1.5 px no vermelho a 55%, texto vermelho, a lixeira |
| **Campo** (texto, número, busca, caixa de seleção fechada) | **50 px**; borda 1.5 px na cor da borda do campo (3 de contraste com o cartão e o fundo); cantos 12; 12px 14px por dentro; **400 16px/1.4** (menos de 16 o iPhone dá zoom; o que só se copia, 14); fundo o da página (`--bg`), mais escuro que o cartão no tema escuro. O campo de busca é um tom acima do cartão (`--card-2`). Seta da caixa à direita |
| Sim ou não | a chave das Configurações do app (`.sw` ou `.switch`): 50×30, a bolinha branca de 24 px, no fim da linha, o nome à esquerda |
| Marcar itens de uma lista | o círculo de 26 px (borda 2 px) na ponta esquerda da linha |
| Cartão | borda 1 px na cor das linhas; cantos 20; 18 px dos lados; **o respiro de cima até o conteúdo é igual ao de baixo** (20 px nos de cabeçalho); 18 px até o cartão seguinte |
| Cartão fechado | **78 px por dentro em todos os apps** (20 + o quadrado de 38 + 20), o título no meio, também com a linha de baixo do título; a regra fica no `.fold.folded` de cada app, nunca um respiro por cartão |
| Dentro do cartão | os vãos da tabela de baixo; nenhuma linha entre as opções |
| Ícones | do conjunto dos oito (`shared/icons/icon-set.js`), de traço 2; 18 px nos títulos de campo, nas linhas que dobram e nas opções; 17–18 px dentro dos botões (todos iguais na fileira); 22 px soltos |

**Os vãos** (de cima para baixo, e do lado). O que está junto é de uma coisa só; o que é outra coisa fica a 18 px:

| De | Até | Vão |
|---|---|---|
| Título de campo ou de grupo | o campo ou os botões dele | 7–8 px |
| Campo ou botões | o próximo título, campo ou botão: também o Salvar, o Adicionar e o Procurar | **18 px** |
| Botão | o do lado e o de baixo, na mesma escolha ou na mesma dupla (Salvar e Testar) | 8 px |
| Campo | a dica dele, ou o botão que só mexe nele (Copiar, Adicionar na lista) | 8 px |
| Frase do alto do cartão | o primeiro título, campo ou botão | 14 px |
| Nome da opção | a frase dela | 2 px |
| Cartão | o cartão de baixo | 18 px |
| Beirada do cartão | o conteúdo, dos dois lados | 18 px |

**A escala das letras** (cada uma tem o seu papel): 34 título da tela · 23 título do cartão · 22 título da janela ·
21 nome do app no alto · 20 título de grupo · 19 nome ou valor em destaque de uma linha com figura, nome do app no fim do
Mais · 17 nome de uma linha do Mais · 16 texto no campo, corpo, nome da opção · 15 botão de ação, linha que dobra, linha
da lista, contagem · 14 título de campo, botão de escolha, frase do alto do cartão e de baixo do nome da opção · 13.5 linha cinza dentro de uma lista · 13 dica de campo, o «3/5» do
anel · 12 o «OLÁ, NOME» do alto, a barra de baixo e a marca do Sobre e do Relatório; nada menor (só o número de três
algarismos dentro de um anel). Peso: 400 corpo e campo, 500 títulos de campo e botões, 600 marcado e nome de opção, 700 títulos de tela e
cartão.
O número de destaque (o custo do mês, o placar, o tempo, sempre com `font-variant-numeric: tabular-nums`) sai da escala. O
resto que sai de propósito (a Tela cheia, a letra à mão, a folha impressa) está em `DE_PROPOSITO`, no `tools/style.py`, com o porquê.

## Proibido

1. **Título de grupo em MAIÚSCULAS espaçadas, pequeno e cinza** (`text-transform: uppercase` + `letter-spacing`). O título de grupo é o da tabela. Maiúsculas só no «· OLÁ, NOME» do alto e
   nas marcas do relatório e do Sobre.
2. **Ícone em cima do texto** num botão de escolha, com a letra menor, ao lado de botões com o ícone ao lado. Sem lugar, quem
   resolve é o `no-clipping.js`: o texto quebra entre as palavras, a letra da fileira desce até 80% (nunca a menos de 12 px), e só
   então a fileira toda perde os ícones (e a letra volta ao maior tamanho que cabe).
3. **Tamanho de letra avulso**: meio pixel, `em`, `rem`, `clamp` num texto comum, um tamanho fora
   da escala ou o mesmo papel com dois tamanhos na mesma tela.
4. **`style="…px"` na marcação** (margem, padding, gap, fonte): o vão vem da classe do papel.
5. **`<input type="number">`** (as setas do navegador): o campo é de texto, `inputmode="numeric"`, o que não é número sai ao
   digitar, com a classe dos outros campos.
6. **A caixinha quadrada do navegador** (`type="checkbox"` sem a chave do app): sim ou não é a chave das Configurações; marcar
   itens é o círculo à esquerda.
7. **Poucas opções numa lista ou numa caixa de seleção**: são botões de escolha.
8. **Escolha fora do desenho**: sem borda, a barra cinza com a escolhida em branco (só nas Abas), pílula (cantos 999), a
   marcada clarinha num lugar e cheia em outro, ou pintada na cor do texto.
9. **Botões de tamanhos diferentes** na mesma fileira ou na mesma tela, na altura, na letra ou na largura.
10. **Vão errado**: o título colado nos botões, um botão colado no campo de baixo, vão sobrando entre botões, o fim do cartão colado na borda ou diferente do topo.
11. **Filtro sem os ícones**: cada grupo com o ícone e o nome; cada botão com o ícone da opção ou o pontinho da cor. O mesmo assunto tem o mesmo ícone no campo, no filtro e no Agrupar por, e a
    mesma coisa, o mesmo ícone nos 8 apps: a tabela do **O mesmo ícone para a mesma coisa**, em `reference/sections-and-icons.md`.
12. **A cor de uma lista, categoria, agenda ou cômodo pintando a tela ou a janela**: a tela fica na cor do app; a cor da coisa
    vai só no botão dela e na etiqueta.
13. **O link na cor do navegador**: o botão que é um link (`<a class="btn">`) leva a cor dos outros botões; sem ela, sai azul, e roxo depois de aberto uma vez.
14. **Uma classe nova para um papel que já tem classe** (um `.meu-titulo` com 13px…). Use a do app; se ela não serve, conserte
    a dela em todos os lugares.

## Conferir antes de terminar (toda mudança de tela)

1. Cada elemento novo tem um papel da tabela e a classe desse papel no app (`reference/measures.md` › As classes de cada papel).
2. `python3 tools/check.py` (o GitHub roda e reprova): letra fora da escala, maiúsculas num título, campo de número com as
   setas, os cantos de um botão fora dos 12 px, a caixinha do navegador e `style="…px"` novos. Ele diz o arquivo, a linha e o conserto. Corrija o caso: a
   base dos antigos está vazia. O que é de propósito num papel vira uma regra de `DE_PROPOSITO`, com o porquê. O que ele não vê, procure no diff:
   `git diff -U0 -- apps/<app> | grep -n -E '^\+.*(letter-spacing|flex-direction: *column)'`
3. **A régua dos oito módulos**: `python3 tools/measures.py <pasta da demonstração> [módulo]` abre as telas e mede o que o navegador desenhou: altura, cantos, borda, letra e ícone dos botões e dos
   campos, a chave, os cartões, os vãos, a fileira de botões, o alinhamento à esquerda, o texto cortado e o link na cor do navegador (azul, e roxo depois de aberto). Com `--where <palavra>`, diz a
   aba, o cartão e o texto. Com `--same`, compara **o mesmo cartão nos oito**: a letra, a cor, o ícone, o traço, os cantos e o fundo que mudam de um módulo para outro; o que sobra de propósito está em `reference/measures.md`, **O que a régua mostra de propósito**. É ela que acha as duas regras certas que dão uma tela errada, o que o CSS sozinho não mostra. Medida nova na tabela daqui entra no `STANDARD` dela.
   Ela só abre as Configurações e o Sobre. Para as outras telas e as janelas, `python3 tools/measures_every.py <pasta> [módulo]` (1 a 3 minutos por módulo) toca em tudo a 1280, 390 e 320 px e diz a
   letra fora da escala, o ícone com medida quebrada, os cantos, o nome cortado com «…», os botões diferentes na mesma fileira e o botão que não ocupa a largura no celular.
4. **Opção nova, ou coisa nova que depende de uma opção**: `python3 tools/options_off.py <pasta da demonstração> <módulo> --option <nome da chave>` (menos de 1 minuto; a primeira de um módulo, até 2) liga tudo, desliga essa opção, anda pelas telas e janelas e diz o que é dela e ficou
   (`sections-and-icons.md`, **Opção desligada some de tudo**). Sem o `--option`, todas as do módulo, em segundo plano. Ela acusa e você olha: nem todo achado é erro, e o que fica de propósito entra no `EXCEPTIONS` dela, com o motivo.
5. No teste de tela do app (o arquivo da tela, nunca a bateria inteira), a **régua** de `reference/measures.md`: o
   elemento novo contra a referência do mesmo papel (letra, peso, altura, padding, borda, cantos, vão, ícone) devolve `[]`.
6. O respiro de cima do cartão é igual ao de baixo (±2 px), medido no mesmo teste.
7. Com 390 px e com 320 px: nada passa da largura, nenhum texto de botão corta nem encosta na borda (a **largura** de
   `reference/measures.md`) e o nome de cada linha sai inteiro, na linha de baixo quando não cabe (nunca «…»). Com 1000 px, o
   notebook com a barra lateral à vista: a grade numa linha só quando cabe, nenhuma fileira
   espremida e os Filtros abertos sem empurrar a lista para fora da tela.
8. Janela nova: entra na lista do teste do pé de cada app (o `window_footer.py`, a skill `testing`), que mede em 390, 320 e 1280 px se o **Salvar** fica
   à vista e se nada fica por baixo dele.
9. Para o leitor de tela: a janela com título, o botão só com ícone com `aria-label`, o gráfico com os números (`keyboard.md`, `reports.md`); a régua e o pé conferem.
10. No claro e no escuro. Ao lado da tela de referência, com os olhos: se parece diferente, está diferente.
11. Regra nova para todos: entra no arquivo do assunto em `reference/`, é feita nos 8 apps e, se é uma medida,
   na tabela daqui.

## Qual arquivo ler

Um comentário no código que diz «PADROES.md, **Abas**» fala de uma regra com esse nome aqui. Ache pelo nome e leia só o item:
`grep -rn -F "**Abas" .agents/skills`. Para fazer igual a outro app, abra o código dele e siga o mesmo jeito.

| Vai mexer em | Leia em `reference/` |
|---|---|
| Barra de baixo, barra lateral, o alto da tela, Mais, Sobre, Adicionar do alto, número do Agora, Voltar do celular, ir para o começo, lista de apps no site | `navigation.md` |
| Tab, setas, Enter, Esc, a tecla /, o contorno do foco, o teclado do celular, o leitor de tela | `keyboard.md` |
| Configurações, Integrações, Aparência, tema e cor; a aba Dados (exportar, backup, importar, versões, começar do zero) | `settings.md` |
| Cartão, cabeçalho, ícone, espaço, faixa de alerta, abas, inativos, números do resumo, Vamos começar, opção desligada | `sections-and-icons.md` |
| Botão, cor do botão, texto cortado, Apagar, campo, foto, cor de categoria, cômodo ou pessoa | `buttons-and-fields.md` |
| Botões de escolha, o Outro do tempo, sim ou não, caixa de seleção | `choices.md` |
| Janela que cria ou edita: campo que fecha, Opções, campo obrigatório, Salvar à vista, mudanças sem salvar, Adicionar e abrir outro | `dialogs.md` |
| Lista: busca, Filtros, Agrupar por, Abrir tudo, Selecionar, ordem dos cartões, Nova coisa no fim | `lists.md` |
| Relatório, PDF, gráfico, Período | `reports.md` |
| CSS: os tokens, as classes, a referência de cada papel e a régua | `measures.md` |
| O que o navegador do celular aceita (`@supports`, `<dialog>`, Enter com o teclado compondo) | `browsers.md` |

O texto da tela: a skill `ui-writing`. A IA, a Conversa e o CorrerIA: `ai-standards`. O que é só de um app:
`apps/<app>/docs/rules/ui.md`. As regras curtas carregam sozinhas (`.agents/rules/ui.md`). Ao terminar: `testing` e `release`.
