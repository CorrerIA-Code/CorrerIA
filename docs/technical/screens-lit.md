# A tela em Lit nos apps em Python

O OdisseIA, o InventarIA e o EconomIA já são assim; o CorrerIA e o GerencIA passam um por vez. As funções devolvem `` html`…` `` e o `desenhar(marca, elemento)`
muda só o que mudou. No DOM comum, com as mesmas classes, ids e `data-*`: o CSS e os testes de tela não mudam.

| Arquivo | O que é |
|---|---|
| `web/main.js` | a entrada: a ordem do que roda ao abrir. Com todas as partes nele (o EconomIA), elas rodam exatamente nessa ordem, mesmo com umas importando as outras em círculo |
| `web/shared/lit.js` | o Lit e as ajudas: `desenhar`, `renderInto`, `renderAfter`, `juntar`, `pedacos`, `attrs`, `valorVivo`, `travar`, `markBusy`, `classes`, `trechos`, `buildElement` |
| `web/core/shared-html.js` | o único lugar em que o texto das partes comuns vira marcação |
| `web/core/for-shared.js` | o que as partes comuns recebem em texto (o `ic`) |
| `tools/build_web.mjs` | junta tudo com o esbuild; o app entra no `LIT` do `tools/build.py` e sai do `web/order.json` (que fica só com o CSS) |

## Como escrever

- `${x}` já escapa: o `esc()` só fica no que vai em texto para uma parte comum. `pronto()` é só para texto nosso, nunca de pessoa ou de fora.
- Atributo que liga e desliga: `?disabled=${x}`. Que pode faltar: `title=${x || nothing}`. Um grupo: `${attrs({ title, 'aria-pressed': on })}`.
- Campo: `.value=${valorVivo(x)}`, também no `<textarea>`; põe também o valor de início (o `defaultValue`, para onde o `reset()` volta). `<option>`: `.selected=${live(x)}`. `<details>`: `?open=${live(x)}`.
- Montar aos poucos: `` h = juntar(h, html`…`) ``. A peça que pode faltar guarda o lugar: `juntar(h, x ? y : '')`; sem isso, o campo que vem depois
  nasce de novo, e o teclado do celular fecha.
- Lista vazia é verdadeira num `if`: `pedacos(lista)` devolve `''`.
- O lugar com miolo que depois é desenhado sozinho: `` <div data-slot="x" ${renderInto(miolo())}></div> `` e, quando só ele muda, `desenhar(miolo(), el)`. Com o
  `${miolo()}` direto dentro do `<div>`, os dois mexem no mesmo lugar, e um deles quebra.
- A tela e a janela com `keyed(nome, …)`: outra tela nasce de novo; a mesma só se atualiza. Lista que muda de ordem ou perde linhas: cada
  linha com `keyedRow(id, marca)` e a lista com `keyedRows(linhas)`; senão, a caixa marcada passa a ser a da linha que tomou o lugar.

## O que quebra

Só no que é pintado de novo: a janela desenhada uma vez e mexida à mão até fechar continua como está.

1. **O elemento é o mesmo depois da pintura.** O que se mudou à mão fica: `el.disabled = true` antes do pedido vira `travar(el)`; `hidden`, `open` e atributo que
   o código também muda levam `live()` ou `attrs()`, que conferem o elemento. O botão que diz «Criando…» no meio do pedido: `markBusy(el, marca)`, e a pintura
   dali (ou o `clearBusy(el)`) devolve o que havia. E o botão tocado pode já ser outro: leia o `el.dataset` antes do `await`.
2. **`textContent = …` num elemento com `${x}` dentro** apaga as marcas do Lit, e a pintura seguinte dá erro: `<p .textContent=${live(x)}></p>`. No
   elemento que o `desenhar` recebe, pode: ele percebe e começa de novo.
3. **`replaceWith`, `insertAdjacentHTML`, `replaceChildren`** no que o Lit desenha: guarde no estado e desenhe de novo (a capa que não abre). Para esvaziar,
   `desenhar(nothing, el)`; para pôr algo no fim de um elemento, `acrescentar(marca, el)`; ao lado dele, `renderAfter(marca, el)`; solto, à mão,
   `el.prepend(buildElement(marca))`. E `.remove()` num pedaço do Lit só com o estado dizendo o mesmo: se o template continua igual, o pedaço não volta.
4. **`firstChild` e `childNodes`** acham os comentários do Lit, no código e nos testes: use `children`, `querySelector` ou o nó de texto (`nodeType === 3`).
5. **Marcação não é texto**: `.replace()`, `.includes()`, `===` e guardar o último HTML para comparar não funcionam. Compare os dados.
6. **Etiqueta aberta num pedaço e fechada noutro** não existe: o que vem no meio vira uma variável, e o template é um só.
7. **Ciclo de import**: ao carregar, um arquivo só usa o que já foi avaliado. Os ícones, o estado e o que lê o aparelho não importam telas; quem ouve a página
   entra no `main.js`, na ordem de antes. O que é usado antes da hora é `function`, não `const`. E `{ a: deOutroArquivo }` guardado ao carregar pode guardar
   `undefined`, sem erro nenhum: `{ a: () => deOutroArquivo() }`.
8. **Os testes que leem o código** leem as partes (`apoio.fonte_da_tela()`; no InventarIA, `support.screen_source()`; no EconomIA, `apoio.read_screen()`), não o `app.js`: o esbuild troca as aspas e os nomes.
   E o teste que chama uma função de dentro da tela recebe marcação: no InventarIA, `toMarkup(T.x())` dá o texto e `fromMarkup('<b>…</b>')` faz o contrário.
9. **`addEventListener` depois de pintar** soma um ouvinte a cada pintura, porque o elemento é o mesmo: use o clique delegado (`data-*`) ou `@click=${…}`.
10. **O botão que se apaga com o foco** (a seta do último mês) larga o foco no `desenhar`; quem desenhou põe o foco noutro lugar. O que só espera
    o pedido (`travar`, `markBusy`) fica com ele.
11. **O que ficava zerado por nascer de novo** agora continua: a rolagem de uma barra, a classe posta à mão (`${classes({ on })}`), o escrito de um botão depois do erro, a
    altura que o `semcorte.js` deu. Onde a tela contava com o zero, zere.
12. **`form.reset()`** volta ao `checked` e ao `selected` do HTML, que o Lit não escreve: marque o de início à mão. O `valorVivo` já cuida do texto.
13. **O que muda a tela depois de pintada** (o ícone que o app põe pelo texto do botão) tem de acompanhar: o Lit troca só o texto, no mesmo botão.
14. **`typeof x === 'string'`** para saber se é marcação, e `outro.innerHTML` para copiar um desenho: compare os dados e copie com `cloneNode`.
15. **A janela que recebe um pedaço da página** (um formulário que vai e volta): o elemento vai dentro do template, `${el}`, e sai antes de a janela
    esvaziar.
16. **O aviso igual ao de antes** não muda nada na página, e o leitor de tela não o lê: `desenhar(keyed({}, marca), toast)`.
17. **A `transition` do CSS** agora aparece, porque o elemento é o mesmo; o teste que mede a cor espera o `getAnimations()` acabar.
18. **O conversor se engana** com uma variável que tem o nome de uma que é marcação (`pathname + search` virou lista): depois dele, veja no diff o que mudou
    fora de um `` html`…` ``.

## Como passar um app

As ferramentas de uma vez só (`para_lit.mjs`, `ordem_modulos.mjs` e `compara_tela.py`) não estão no repositório: a tarefa de passar o app diz onde.

1. Guarde a tela montada: `cp -r apps/<app>/app/www <pasta>/www_antes`.
2. No `shared/manifest.json`: o app em `web/parts › lit.js` e em `vendor` (a pasta `web/vendor` e o `lit-all.min.js`). Rode `python3 tools/sync_shared.py`.
3. `node para_lit.mjs <app> --seco` mostra o que falta à mão, com arquivo:linha; sem o `--seco`, grava. Rode uma vez, e um commit só dele.
4. `node ordem_modulos.mjs <app>` diz o que roda ao abrir, na ordem: escreva o `web/main.js` e o `core/for-shared.js` por ele. Tire o JavaScript do `order.json` e
   ponha o app no `LIT` do `tools/build.py`. Se as telas se importam em círculo, ponha todas as partes no `main.js`, na ordem de antes, e nada muda ao
   abrir. O EconomIA é uma página só: a saída é `page/app.js` (fora do git), e o `script` do `order.json` é `["../page/app.js"]`.
5. Acerte a lista à mão, começando por quem desenha (o `render`, as janelas, a barra do lado).
6. Um pedaço que ainda não dá para acertar: `desenhar(keyed({}, marca), el)` nasce de novo a cada pintura, como no `innerHTML`.

## Como conferir

- `npx eslint apps/<app>/web shared/web` e `python3 tools/check.py`.
- `python compara_tela.py <app> --antes <pasta>/www_antes --memoria m.json`, até dizer «Fim», em 1280 e em 390 px: clica em tudo nas duas versões e compara a página.
  Alturas diferentes com o mesmo HTML podem ser o `content-visibility: auto` das listas: ponha `visible` nas duas cópias e meça de novo.
- Os testes de tela do app, e escrever em cada busca: o campo tem de continuar o mesmo.

## Quando os cinco tiverem passado

As partes de `shared/web/parts` passam para `` html`…` `` (o mesmo `para_lit.mjs`), com os imports de verdade; saem o `core/shared-html.js`, o `core/for-shared.js`, o
`icTexto` (no InventarIA, `iconText`), o `esc`, o `pronto` e a metade de JavaScript do `tools/join_web.py`.
