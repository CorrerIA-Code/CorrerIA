# <img src="../../apps/correria/docs/icons/monitor.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;A tela em Lit nos apps em Python

As funções devolvem `` html`…` `` e o `draw(marca, elemento)`
muda só o que mudou. No DOM comum, com as mesmas classes, ids e `data-*`: o CSS e os testes de tela não mudam.

| Arquivo | O que é |
|---|---|
| `web/main.js` | a entrada: a ordem do que roda ao abrir. Com todas as partes nele (o CorrerIA, o GerencIA e o EconomIA), elas rodam exatamente nessa ordem, mesmo com umas importando as outras em círculo |
| `web/shared/lit.js` | o Lit e as ajudas: `draw`, `renderInto`, `renderAtEnd`, `renderAfter`, `doMerge`, `chunks`, `attrs`, `valorVivo`, `travar`, `markBusy`, `classes`, `keyedRows`, `excerpts`, `buildElement`, `renderToText` |
| `web/shared/*.js` | as partes comuns (`shared/web/parts`): também devolvem `` html`…` `` e recebem de cada app o ícone em `` html`…` `` e os atributos num objeto (`{ 'data-a': 'x' }`) |
| `web/shared/icon-set.js` | os ícones dos oito módulos (`shared/icons`): `import * as icons` e `icons.TRASH`; na tela, `` svg`…` `` pelo `desenhoSvg`. Só os citados entram no arquivo montado |
| `tools/build_web.mjs` | junta tudo com o esbuild; o app entra no `LIT` do `tools/build.py` e sai do `web/order.json` (que fica só com o CSS) |

## <img src="../../apps/correria/docs/icons/type.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Como escrever

- `${x}` já escapa: não há `esc()`. `isReady()` é só para o que já vem pronto do nosso servidor (um gráfico, o relatório), nunca de pessoa ou de fora.
- O arquivo solto, sem o Lit (`select-sheet.js`), recebe texto: `renderToText(ic(k))`. Um `` html`…` `` ali vira `[object Object]`.
- Atributo que liga e desliga: `?disabled=${x}`. Que pode faltar: `title=${x || nothing}`. Um grupo: `${attrs({ title, 'aria-pressed': on })}`.
- Campo: `.value=${valorVivo(x)}`, também no `<textarea>`; põe também o valor de início (o `defaultValue`, para onde o `reset()` volta). `<option>`: `.selected=${live(x)}`. `<details>`: `?open=${live(x)}`.
- Montar aos poucos: `` h = doMerge(h, html`…`) ``. A peça que pode faltar guarda o lugar: `doMerge(h, x ? y : '')`; sem isso, o campo que vem depois
  nasce de novo, e o teclado do celular fecha.
- Lista vazia é verdadeira num `if`: `chunks(lista)` devolve `''`.
- O lugar com miolo que depois é desenhado sozinho: `` <div data-slot="x" ${renderInto(miolo())}></div> `` e, quando só ele muda, `draw(miolo(), el)`. Com o
  `${miolo()}` direto dentro do `<div>`, os dois mexem no mesmo lugar, e um deles quebra.
- A tela e a janela com `keyed(nome, …)`: outra tela nasce de novo; a mesma só se atualiza. Lista que muda de ordem ou perde linhas: cada
  linha com `keyedRow(id, marca)` e a lista com `keyedRows(linhas)`; senão, a caixa marcada passa a ser a da linha que tomou o lugar.

## <img src="../../apps/correria/docs/icons/ban.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O que quebra

Só no que é pintado de novo: a janela desenhada uma vez e mexida à mão até fechar continua como está.

1. **O elemento é o mesmo depois da pintura.** O que se mudou à mão fica: `el.disabled = true` antes do pedido vira `travar(el)`; `hidden`, `open` e atributo que
   o código também muda levam `live()` ou `attrs()`, que conferem o elemento. O botão que diz «Criando…» no meio do pedido: `markBusy(el, marca)`, e a pintura
   dali (ou o `clearBusy(el)`) devolve o que havia. E o botão tocado pode já ser outro: leia o `el.dataset` antes do `await`.
2. **`textContent = …` num elemento com `${x}` dentro** apaga as marcas do Lit, e a pintura seguinte dá erro: `<p .textContent=${live(x)}></p>`. No
   elemento que o `draw` recebe, pode: ele percebe e começa de novo.
3. **`replaceWith`, `insertAdjacentHTML`, `replaceChildren`** no que o Lit desenha: guarde no estado e desenhe de novo (a capa que não abre). Para esvaziar,
   `draw(nothing, el)`; para pôr algo no fim de um elemento, `append(marca, el)`; ao lado dele, `renderAfter(marca, el)`; solto, à mão,
   `el.prepend(buildElement(marca))`. E `.remove()` num pedaço do Lit só com o estado dizendo o mesmo: se o template continua igual, o pedaço não volta.
4. **`firstChild` e `childNodes`** acham os comentários do Lit, no código e nos testes: use `children`, `querySelector` ou o nó de texto (`nodeType === 3`).
5. **Marcação não é texto**: `.replace()`, `.includes()`, `===` e guardar o último HTML para comparar não funcionam. Compare os dados.
6. **Etiqueta aberta num pedaço e fechada noutro** não existe: o que vem no meio vira uma variável, e o template é um só.
7. **Ciclo de import**: ao carregar, um arquivo só usa o que já foi avaliado. Os ícones, o estado e o que lê o aparelho não importam telas; quem ouve a página
   entra no `main.js`, na ordem de antes. O que é usado antes da hora é `function`, não `const`. E `{ a: deOutroArquivo }` guardado ao carregar pode guardar
   `undefined`, sem erro nenhum: `{ a: () => deOutroArquivo() }`.
8. **Os testes que leem o código** leem as partes (no OdisseIA, `support.fonte_da_tela()`; no CorrerIA e no GerencIA, `base.screen_source()`; no InventarIA, `support.screen_source()`; no EconomIA, `support.read_screen()`), não o `app.js`: o esbuild troca as aspas e os nomes.
   E o teste que chama uma função de dentro da tela recebe marcação: no InventarIA, `toMarkup(T.x())` dá o texto e `fromMarkup('<b>…</b>')` faz o contrário.
9. **`addEventListener` depois de pintar** soma um ouvinte a cada pintura, porque o elemento é o mesmo: use o clique delegado (`data-*`) ou `@click=${…}`.
10. **O botão que se apaga com o foco** (a seta do último mês) larga o foco no `draw`; quem desenhou põe o foco noutro lugar. O que só espera
    o pedido (`travar`, `markBusy`) fica com ele. O que sai com a tela inteira larga o foco antes (`blur()`): senão o navegador mede a
    página pela metade, e a rolagem guardada para o Voltar muda.
11. **O que ficava zerado por nascer de novo** agora continua: a rolagem de uma barra, a classe posta à mão (`${classes({ on })}`), o escrito de um botão depois do erro, a
    altura que o `no-clipping.js` deu. Onde a tela contava com o zero, zere.
12. **`form.reset()`** volta ao `checked` e ao `selected` do HTML, que o Lit não escreve: marque o de início à mão. O `valorVivo` já cuida do texto.
13. **O que muda a tela depois de pintada** (o ícone que o app põe pelo texto do botão, o título que fecha o campo) roda de novo no mesmo elemento: tem de atualizar o
    que pôs (`append`) e tirar quando não vale mais. O Lit troca só o texto, no mesmo botão.
14. **`typeof x === 'string'`** para saber se é marcação, e `outro.innerHTML` para copiar um desenho: compare os dados e copie com `cloneNode`.
15. **A janela que recebe um pedaço da página** (um formulário que vai e volta): o elemento vai dentro do template, `${el}`, e sai antes de a janela
    esvaziar.
16. **O aviso igual ao de antes** não muda nada na página, e o leitor de tela não o lê: `draw(keyed({}, marca), toast)`.
17. **A `transition` do CSS** agora aparece, porque o elemento é o mesmo; o teste que mede a cor espera o `getAnimations()` acabar.
18. **O conversor se engana** com uma variável que tem o nome de uma que é marcação (`pathname + search` virou lista): depois dele, veja no diff o que mudou
    fora de um `` html`…` ``.
19. **Devolver o foco** só a quem o perdeu: pelo id ou pelo lugar, ele iria para outra linha.
20. **O campo sem `value`** (a chave que se cola) nascia vazio a cada pintura: `.value=${valorVivo('')}`. **`attrs({ 'data-x': true })`** escreve `data-x="true"`: o
    atributo sem valor é `''`.
21. **`out.join('')` e `` `…${marca}` ``** (sem o `html`) dão `[object Object]`, e nem tudo o conversor vê: procure isso no texto da página em cada teste de tela.

## <img src="../../apps/correria/docs/icons/circle-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Como conferir

- `npx eslint apps/<app>/web shared/web` e `python3 tools/check.py`.
- Os testes de tela do app, e escrever em cada busca: o campo tem de continuar o mesmo.
