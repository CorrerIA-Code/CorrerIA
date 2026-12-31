/* A tela Agora. */
import { API } from "../api/server.js";
import { missingTickets, warDays, dueDateOf } from "../components/fields.js";
import { foldSecs } from "../components/folds.js";
import { itemRow, roomRow, sectionIcon } from "../components/item-row.js";
import { searchFor } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { stillMissing, finalDate } from "../core/constants.js";
import { captureFocus, paintScreen, refreshAll, renderView, restoreFocus } from "../core/render.js";
import { base, sheet } from "../core/router.js";
import { houseNumber, D, S, KIND, aiOn, apOn, appsOn, assetsId, assetsOn, purchasesPart, consId, consOn, deprecOn, warOn, itemsOn, electricityOn, newsOn, pcOn, pillTxt, kindsOn, vl } from "../core/state.js";
import { $, MULTI_PICK, PREVIEW, ago, ic, int, money, moneyR, numTxt, parseDate, pct, pctFmt, plural, shortDateTime } from "../helpers/format.js";
import { cardsChart, chartsSortOrder } from "../shared/card-order.js";
import { manages } from "../shared/home-assistant.js";
import { buildElement, asText, html, live, nothing, chunks, repeat } from "../shared/lit.js";
import { DIALOG } from "../shared/window-mode.js";
import { NOW_CARDS, NOW_IDS, NOW_WATCHED, chartsToShow, setNOWWATCHED } from "./charts.js";
import { durTaps } from "./consumable-duration.js";
import { openAppNews, openNews } from "./item-research.js";
import { LIST_AT, IN_LIST, markPurchase } from "./item-shopping.js";

// O arquivo dos dados estragou. O app volta sozinho à versão mais nova que abre (o cartão fica no alto do Agora até alguém da casa tocar em Entendi)
// ou, sem nenhuma, não grava nada por cima até restaurar, importar ou começar do zero: as telas dos dados mostram só o cartão, e nada abre para
// cadastrar o que não ficaria guardado
export const didNotOpen = () => `Não consegui abrir os dados guardados. Nada foi apagado. ${manages() ? "Restaure um backup ou importe um arquivo." : "Quem administra pode restaurar uma versão."}`;
export function dataNotice() {
  if (!S.naoAbriu && !S.voltou) return "";
  const owner = manages();
  return html`<section class="sec" id="home-dados">
      <div class="sec-h"><h2>${sectionIcon("alert")}Os dados não abriram</h2></div>
      <p class="lead">${S.naoAbriu ? didNotOpen() : `O arquivo dos dados estragou. Voltei à versão de ${asText(shortDateTime(S.voltou).replace(" às", ","))}. O que mudou depois dela se perdeu.`}</p>
      ${S.naoAbriu ? (owner ? html`<div class="sec-action"><button type="button" class="btn" data-act="backups">${ic("archive-restore")}Ver backups</button></div>` : "")
      : html`<div class="sec-action${owner ? " two-cols" : ""}">${owner ? html`<button type="button" class="btn" data-act="versions">${ic("archive-restore")}Ver versões</button>` : ""}
        <button type="button" class="btn" data-act="dados-entendi">${ic("check")}Entendi</button></div>`}
    </section>`;
}
export async function understoodData() {
  try { await API.post("api/dados/entendi"); S.voltou = ""; renderView(false); }
  catch (e) { fail(e); }
}
// o fio da etiqueta: vai do alto até o furo (a metade da altura dela), seja qual for a altura
const THREAD = html`<svg class="string" viewBox="0 0 120 132" preserveAspectRatio="none" aria-hidden="true"><path d="M36 132 C 35 104, 28 50, 25 0"/></svg>`;
export function viewHome() {
  if (itemsOn() && !D.rooms.length) {
    const owner = manages(); // Importar um backup é de quem administra
    return html`${dataNotice()}<section class="hero welcome">
        <div class="tagwrap">
          <div class="tagswing">
            ${THREAD}
            <div class="tag" role="img" aria-label="Bem-vindo ao InventarIA">
              <div class="tag-body"><p class="tag-label">Bem-vindo ao</p><p class="tag-value">InventarIA</p><p class="tag-sub">Cômodos, itens, fotos e valores</p></div>
            </div>
          </div>
        </div>
        <section class="panel intro welcome-text" id="comeco">
          <h2>${sectionIcon("flag")}Vamos começar</h2>
          <p>Crie o primeiro cômodo.${owner ? " Se você já tem um backup, importe." : ""}</p>
          <div class="intro-acts" data-choice-grid><button type="button" class="btn new-button" data-act="room-new">${ic("plus")}Criar o primeiro cômodo</button>${owner ? html`
            <button type="button" class="btn" data-act="import-file">${ic("upload")}Importar backup</button>` : ""}</div>
          ${"" /* A frase das partes aparece com o toque no Importar (quem começa não tem um backup) */}<p class="muted bk-tip" ?hidden=${live(true)}>${MULTI_PICK ? "Backup em partes: escolha todas de uma vez." : "Backup em partes: uma de cada vez, começando pela parte 1."}</p>
        </section>
      </section>`;
  }
  const n = D.items.length;
  const byValue = D.pat.toSorted((a, b) => vl(b) - vl(a)); // o patrimônio: sem os consumíveis
  const recent = D.items.toSorted((a, b) => parseDate(b.createdAt) - parseDate(a.createdAt)).slice(0, 6);
  const maxRoom = Math.max(0, ...D.rooms.map((r) => D.roomTotals.get(r.id) || 0));
  const bigRoom = D.rooms.find((r) => (D.roomTotals.get(r.id) || 0) === maxRoom);
  const top = byValue[0], last = recent[0];
  // o que conta no patrimônio, numa linha: os itens da casa e os bens (os consumíveis ficam de fora)
  const account = [itemsOn() && `${plural(D.houseCount, "item", "itens")} em ${plural(D.rooms.length, "cômodo", "cômodos")}`,
    D.bensItems.length && plural(D.bensItems.length, "bem", "bens")].filter(Boolean).join(" e ") || "Nada com valor ainda";
  // Com mais de um tipo ligado, um quadro para cada (itens da casa, bens, consumíveis), lado a lado: a contagem, o total e um toque para abrir
  const tile = (k, n1, n2, sub) => html`<a class="kind" href="${KIND[k][0]}" data-tipo="${k}"><span class="sec-ic" aria-hidden="true">${ic(KIND[k][1])}</span>
      <b>${k === "itens" ? "Itens da casa" : KIND[k][2]}</b><span class="tn">${n1}</span><span class="ts">${n2}</span>${sub ? html`<span class="tv">${sub}</span>` : ""}</a>`;
  // (só com os consumíveis ligados ou com mais de um tipo em uso: quem só tem os itens da casa fica como antes)
  const inUse = [itemsOn() && D.houseCount, D.bensItems.length, D.consItems.length].filter(Boolean).length;
  const tiles = kindsOn() > 1 && (consOn() || inUse > 1) ? html`<nav class="kinds n${kindsOn()}" aria-label="O que o inventário guarda">
      ${itemsOn() ? tile("itens", int(D.houseCount), D.houseCount === 1 ? "item" : "itens", moneyR(D.houseTotal)) : ""}
      ${assetsOn() ? tile("bens", int(D.bensItems.length), D.bensItems.length === 1 ? "bem" : "bens", moneyR(D.bensTotal)) : ""}
      ${consOn() ? tile("cons", int(D.consItems.length), D.consItems.length === 1 ? "consumível" : "consumíveis", "") : ""}</nav>` : "";
  return html`${dataNotice()}
    <section class="hero">
      <div class="tagwrap">
        <div class="tagswing">
          ${THREAD}
          <div class="tag" role="img" aria-label="Patrimônio: ${money(D.total)} em ${plural(D.pat.length, "item", "itens")}">
            <div class="tag-body">
              <p class="tag-label">${deprecOn() ? "Patrimônio hoje" : "Patrimônio"}</p>
              <p class="tag-value" style="--n:${numTxt(Math.round(D.total)).length}"><span class="cur">R$</span>${numTxt(Math.round(D.total))}</p>
              <p class="tag-sub">${account}</p>
            </div>
          </div>
        </div>
      </div>
      ${/* A busca com o Abrir tudo e o Fechar tudo à direita, e os números de cima (Mais valioso…) com os quadros dos tipos num cartão só, o Resumo, que
   fecha pelo título. No computador, a busca numa linha inteira em cima; embaixo, a etiqueta e o Resumo lado a lado, com a mesma altura (no celular,
   a etiqueta, a busca e o Resumo, como antes) */ ""}
      <div class="search-line home-search">
      <form data-form="homesearch" role="search">${searchFor({ name: 'q', 'data-input': 'home-q' }, `Procurar entre ${plural(n, "item", "itens")}`)}</form>
      <button type="button" class="fold-all-button" data-cabecas="section.sec[id] > .sec-h .fold-btn" data-escopo="#view" data-min="1" hidden></button>
      </div>
      ${n ? "" : (() => { const c = firstItem(); return html`<section class="sec home-first"><div class="sec-h"><h2>${sectionIcon(c.icone)}Cadastre o primeiro ${c.nome}</h2></div>
        <p class="muted">${c.frase}</p><div class="acts">${c.acts}</div></section>`; })()}
      ${n ? html`<section class="sec home-summary" id="home-resumo">
      <div class="sec-h"><h2>${sectionIcon("pie")}Resumo</h2></div>
      <dl class="facts">
        ${top && vl(top) > 0 ? html`<div><dt>${sectionIcon("gem")}Mais valioso</dt><dd><a href="#/i/${encodeURIComponent(top.id)}">${top.name}</a></dd><dd class="fv">${money(vl(top))}</dd></div>` : ""}
        ${bigRoom && maxRoom > 0 ? html`<div><dt>${sectionIcon("pie")}Maior cômodo</dt><dd><a href="#/c/${encodeURIComponent(bigRoom.id)}">${bigRoom.name}</a></dd><dd class="fv">${pctFmt(pct(maxRoom, D.houseTotal))}</dd></div>` : ""}
        ${last ? html`<div><dt>${sectionIcon("clock")}Último cadastro</dt><dd><a href="#/i/${encodeURIComponent(last.id)}">${last.name}</a></dd><dd class="fv muted">${ago(last.createdAt)}</dd></div>` : ""}
        <div><dt>${sectionIcon("images")}Fotos</dt><dd>${plural(D.photoCount, "foto guardada", "fotos guardadas")}</dd><dd class="fv"></dd></div>
      </dl>
      ${tiles}
      </section>` : ""}
    </section>
    ${cardsNow({ cons: runningOutCard(), pilhas: batteriesCard(), notas: invoicesCard(), novas: newsCard(), bilhetes: ticketsCard(), devolver: returnCard(), garantias: warrantiesCard(), comodos: itemsOn() ? html`<section class="sec" id="home-comodos">
      <div class="sec-h"><h2>${sectionIcon("rooms")}Cômodos</h2></div>
      <ul class="rows">${D.rooms.map((r) => roomRow(r, maxRoom))}</ul>
      ${D.rooms.length ? "" : html`<div class="new-end"><button type="button" class="btn new-button room-new" data-act="room-new">${ic("plus")}Novo cômodo</button></div>`}
    </section>` : "",
  bens: D.bensItems.length ? html`<section class="sec" id="home-bens">
      <div class="sec-h"><h2>${sectionIcon("car")}Bens</h2><a class="aside" href="#/bens">Ver todos</a></div>
      <ul class="ilist">${D.bensItems.toSorted((a, b) => vl(b) - vl(a)).slice(0, 5).map((it) => itemRow(it, { mode: "bens" }))}</ul>
    </section>` : "",
  recentes: recent.length ? html`<section class="sec" id="home-recentes">
      <div class="sec-h"><h2>${sectionIcon("clock")}Últimos cadastros</h2><a class="aside" href="#/buscar?ord=new">Ver todos</a></div>
      <ul class="ilist">${recent.map((it) => itemRow(it))}</ul>
    </section>` : "" })}`;
}
/* O que pede ação no Agora, em três cartões antes dos Cômodos, e o número vermelho ao lado do nome. Cada linha conta 1: o número é a
   soma das contagens dos títulos. Consumíveis acabando: os que já acabaram e os que acabam em até ENDS_SOON dias, do que acabou há mais
   tempo ao que acaba depois (sem data ou arquivado não entra; Também pela validade, se vem antes do Dura até). O que já está na lista de
   compras do EconomIA sai. A linha é a da tela Consumíveis, com os mesmos botões; enquanto a pessoa toca no − ou no +, ela fica onde
   estava. Pendentes de lançamento: as notas fiscais lidas e não lançadas, as da janela da Nota fiscal; o toque abre a revisão daquela, o
   X dispensa. Novidades para ler: as que ninguém abriu ainda (o novas do servidor), uma linha por equipamento ou app, os recalls
   primeiro. */
const ENDS_SOON = 5;
const runOutBy = (days) => D.consItems.map((it) => [stillMissing(finalDate({ ...it, ...(durTaps.get(it.id) || {}).antes })), it]).filter(([n]) => n !== null && n <= days)
  .sort((a, b) => a[0] - b[0] || a[1].name.localeCompare(b[1].name, "pt-BR")).map((x) => x[1]);
const runningOut = () => runOutBy(ENDS_SOON).filter((it) => !(S.economia && IN_LIST.has(it.id)));
const newsToRead = () => (newsOn() ? (S.novas || []).filter((n) => (n.tipo === "app" ? (n.pc ? pcOn() : appsOn()) : D.itemById.has(n.id))) : []);
export const invoicesToPost = () => (itemsOn() || consOn() ? S.notas || [] : []);
/* Pilhas fracas: os itens associados a um aparelho com 20% de bateria ou menos, com a pilha que cada um usa; como nos consumíveis, a
   pilha que já está na lista de compras sai */
const lowBatteries = () => (apOn() ? (S.pilhas || []).filter((p) => D.itemById.has(p.id) && !(S.economia && IN_LIST.has(p.compra.id))) : []);
const NOW_ACTION = { cons: runningOut, pilhas: lowBatteries, notas: invoicesToPost, novas: newsToRead, bilhetes: () => missingTickets() }; // as linhas de cada cartão do que pede ação
function actionCard(id, n, itemList, view = "") {
  const [, iconName, name] = NOW_CARDS.find((x) => x[0] === id);
  return n ? html`<section class="sec" id="home-${id}">
      <div class="sec-h"><h2>${sectionIcon(iconName)}<span>${name}&nbsp;<span class="cnt">${int(n)}</span></span></h2>${view}</div>
      ${itemList}
    </section>` : "";
}
function runningOutCard() {
  const its = runningOut();
  return actionCard("cons", its.length, html`<ul class="ilist">${its.map((it) => itemRow(it, { mode: "cons", acoes: true }))}</ul>`,
    html`<a class="aside" href="#/consumiveis">Ver todos</a>`);
}
function batteriesCard() {
  const ps = lowBatteries();
  return actionCard("pilhas", ps.length, html`<ul class="ilist">${ps.map((p) => itemRow(D.itemById.get(p.id), { pilha: p }))}</ul>`);
}
export const invoiceQty = (p) => plural(p.qtd_itens, "item", "itens");
export const expenseNote = (p) => (p.gasto_duvida ? "Confira o gasto no GerencIA" : "Falta o gasto no GerencIA"); // O gasto pode ter entrado lá
function invoicesCard() {
  const ns = invoicesToPost();
  return actionCard("notas", ns.length, html`<ul class="nlist">${ns.map((p) => html`<li><button type="button" class="nrow" data-act="nota-ver" data-id="${p.chave}"><span class="nb"><b>${p.emitente}</b>
        <span class="nm">${[p.data, invoiceQty(p)].filter(Boolean).join(" · ")}</span>${p.falta_gasto ? html`<span class="nm nt ruim">${expenseNote(p)}</span>` : ""}</span><span class="val">${money(p.total)}</span></button>
        <button type="button" class="btn ghost icon nfce-pending-x" data-act="nota-dispensar" data-id="${p.chave}" tabindex="-1" aria-label="Dispensar ${p.emitente}" title="Dispensar">${ic("close", "sm")}</button></li>`)}</ul>`);
}
function newsCard() {
  const ns = newsToRead();
  return actionCard("novas", ns.length, html`<ul class="nlist">${ns.map((n) => html`<li><button type="button" class="nrow" data-act="nova-ver" data-id="${n.id}"><span class="nb"><b>${n.nome}</b>
        <span class="nm">${n.onde}</span><span class="nm nt${n.recall ? " ruim" : ""}">${n.titulo}</span></span>${ic("chev", "sm")}</button></li>`)}</ul>`,
    html`<a class="aside" href="#/pesquisas/novidades">Ver todas</a>`);
}
// o que foi comprado num cartão com garantia a mais e falta emitir o bilhete, enquanto a do fabricante vale
function ticketsCard() {
  const its = missingTickets();
  return actionCard("bilhetes", its.length, html`<ul class="ilist">${its.map((it) => itemRow(it, { mode: "bilhete" }))}</ul>`);
}
/* as garantias que acabam nos dias de antecedência do aviso (Opções › Garantia), a que acaba primeiro antes; o toque abre a ficha. Só informa: sem
   a contagem no título e fora do número vermelho. */
function warrantiesCard() {
  const its = warOn() ? D.pat.map((it) => [warDays(it), it]).filter(([n]) => n !== null && n >= 0 && n <= houseNumber("garantia_dias"))
    .sort((a, b) => a[0] - b[0] || a[1].name.localeCompare(b[1].name, "pt-BR")).map((x) => x[1]) : [];
  return its.length ? html`<section class="sec" id="home-garantias">
      <div class="sec-h"><h2>${sectionIcon("calendar")}Garantias vencendo</h2></div>
      <ul class="ilist">${its.map((it) => itemRow(it, { mode: "garantia" }))}</ul>
    </section>` : "";
}
/* o que veio pela internet e dá para devolver, o prazo que acaba primeiro antes. Só informa, como as garantias */
function returnCard() {
  const its = D.pat.map((it) => [dueDateOf(it), it]).filter(([p]) => p && p.tipo === "devolver")
    .sort((a, b) => a[0].n - b[0].n || a[1].name.localeCompare(b[1].name, "pt-BR")).map((x) => x[1]);
  return its.length ? html`<section class="sec" id="home-devolver">
      <div class="sec-h"><h2>${sectionIcon("package")}Dá para devolver</h2></div>
      <ul class="ilist">${its.map((it) => itemRow(it, { mode: "devolver" }))}</ul>
    </section>` : "";
}
/* o número, na barra lateral e na aba do celular (o .side-badge e o .badge do ResolvIA), com a frase do CronologIA para quem
   usa o leitor de tela. Um cartão escondido na Ordem dos cartões não conta, nem com o Agora no Vamos começar (sem cartões);
   zero, sem número */
export let dayCount = "";
export function renderAccount() {
  const oc = cardsChart(S.settings.agora_ocultos, NOW_IDS);
  const n = S.naoAbriu || (itemsOn() && !D.rooms.length) ? 0 : Object.keys(NOW_ACTION).reduce((s, id) => s + (oc.includes(id) ? 0 : NOW_ACTION[id]().length), 0);
  const txt = `Agora: ${plural(n, "item precisa", "itens precisam")} de atenção`;
  dayCount = new Date().toDateString();
  for (const [sel, cls] of [['#side .nav a[href="#/"]', "side-badge"], ['#tabbar [data-tab="home"]', "badge"]]) {
    const a = $(sel);
    if (!a) continue;
    a.querySelector(`.${cls}`)?.remove();
    if (n) { a.setAttribute("aria-label", txt); a.append(buildElement(html`<span class="${cls}" title="${txt}">${n > 99 ? "99+" : n}</span>`)); }
    else a.removeAttribute("aria-label");
  }
}
// os cartões e o número mudam no lugar: a resposta do EconomIA chega depois da tela, e quem já escreve no Procurar não perde nada
export function renderNow() {
  renderAccount();
  if (base.name !== "home" || !$("#view > .hero")) return;
  const focus = captureFocus();
  paintScreen();
  foldSecs();
  restoreFocus(focus); // a linha que saiu passa o foco à seguinte
}
/* Quem já está na lista de compras: o servidor pergunta ao EconomIA (e lembra por alguns minutos). A tela pede depois de desenhar, quando os
   consumíveis mudam e, aberta, a cada LIST_VALID_FOR. Sem resposta, ninguém some e nada aparece na tela. De todos, e não só dos que acabam: o carrinho
   dizia Pôr do que já estava na lista, e o toque tirava. */
const LIST_VALID_FOR = 180000;
export let listOf = "", listAt = 0, requestedList = false;
export function setListOf(v) { return (listOf = v); }
export function checkList() {
  const src = DIALOG ? "" : [...(S.economia ? [...D.consItems, ...purchasesBattery()] : []), ...(S.lista ? purchasesPart() : [])].map((it) => `${it.id} ${it.name}`).join("\n");
  if (!src || requestedList || (src === listOf && Date.now() - listAt < LIST_VALID_FOR)) return;
  requestedList = true; listOf = src; listAt = Date.now();
  API.get("api/economia/na-lista").then((r) => { if (usesList(r.na_lista, listAt, r.na_lista_todos)) renderNow(); })
    .catch(() => { /* fica como está; pergunta de novo depois */ }).finally(() => { requestedList = false; checkList(); }); // A pilha que chegou durante a pergunta
}
/* As baterias fracas, que o servidor lê do Home Assistant: depois de desenhar, quando um item associado muda e, aberta, a cada LIST_VALID_FOR. Sem
   resposta, o cartão fica como estava */
let batteriesOf = "", batteriesIn = 0;
export const purchasesBattery = () => [...new Map((apOn() ? S.pilhas || [] : []).map((p) => [p.compra.id, p.compra])).values()];
export function checkBatteries() {
  const src = apOn() && !DIALOG ? D.pat.filter((it) => (it.ha || []).length).map((it) => `${it.id} ${it.ha} ${pillTxt(it.pilha)}`).join("\n") : "";
  if (!src) { S.pilhas = []; batteriesOf = ""; return; }
  if (src === batteriesOf && Date.now() - batteriesIn < LIST_VALID_FOR) return;
  batteriesOf = src; batteriesIn = Date.now();
  API.get("api/pilhas").then((r) => {
    if (src !== batteriesOf || !Array.isArray(r.pilhas)) return;
    const changed = JSON.stringify(r.pilhas) !== JSON.stringify(S.pilhas || []);
    S.pilhas = r.pilhas;
    if (changed) { renderNow(); checkList(); }
  }).catch(() => { /* fica como está; pergunta de novo depois */ });
}
// os medidores que um item pode ter: os de ninguém e o dele (também o que o Home Assistant não mostrou agora). Os cartões do Comprei no
// cartão: os do GerencIA e o que o item já tem, que pode ter saído de lá
export const cardsOf = (it) => { const cs = S.cartoes || [], c = it && it.card; return [...cs, ...(c && !cs.some((x) => x.id === c.id) ? [c] : [])]; };
export const monthsTxt = (n) => (n % 12 ? plural(n, "mês", "meses") : plural(n / 12, "ano", "anos"));
export function metersOf(F) {
  if (!electricityOn()) return [];
  const ms = (S.luz && S.luz.medidores) || [], otherItems = new Set(D.pat.filter((x) => x.id !== F.id).map((x) => x.medidor));
  return [...ms.filter((m) => !otherItems.has(m.id)), ...(F.medidor && !ms.some((m) => m.id === F.medidor) ? [{ id: F.medidor, nome: F.medidor }] : [])];
}
/* o gasto de luz, que o servidor lê do Home Assistant (as estatísticas de 30 dias): depois de desenhar, quando a chave liga ou um item
   ganha ou perde um medidor e, aberta, a cada LIST_VALID_FOR. Sem resposta, fica o que estava */
let requestedLight = "", lightAt = 0;
export function checkElectricity() {
  const src = electricityOn() && !DIALOG && !PREVIEW ? `on\n${D.pat.filter((it) => it.medidor || (it.ha || []).length).map((it) => `${it.id} ${it.ha || ""} ${it.medidor || ""}`).join("\n")}` : "";
  if (!src) { S.luz = null; requestedLight = ""; return; }
  if (src === requestedLight && Date.now() - lightAt < LIST_VALID_FOR) return;
  requestedLight = src; lightAt = Date.now();
  API.get("api/luz").then((r) => {
    if (src !== requestedLight || !Array.isArray(r.gastos) || (r.erro && S.luz)) return;
    const changed = JSON.stringify(r) !== JSON.stringify(S.luz);
    S.luz = r;
    if (changed && (["item", "charts"].includes(base.name) || sheet || $("#view #power-st"))) refreshAll();
  }).catch(() => { /* fica como está; pergunta de novo depois */ });
}
// a frase da chave Gasto de luz: o que ela faz (desligada) ou o que o app achou
export function lightState() {
  const r = S.luz, n = r ? r.gastos.length : 0;
  if (!electricityOn()) return ["Cada item com um medidor mostra quanto gasta por mês."];
  if (!r) return ["Lendo os medidores…"];
  if (r.erro) return [r.erro, 1];
  if (!r.medidores.length) return ["O Home Assistant não tem nenhum medidor de energia.", 1];
  if (!n) return ["Nenhum item tem medidor. Escolha o Medidor de luz no Editar do item.", 1];
  return r.preco ? [`${plural(n, "item", "itens")} com medidor, com o kWh a ${money(r.preco)}.`] : ["Falta o preço do kWh. Escreva no GerencIA, em Integrações › Conta de luz.", 1];
}
// marca os consumíveis com o que o servidor disse (todos ou, com um EconomIA de antes, os que acabam); um toque no carrinho depois
// da pergunta (desde) vale mais. true: mudou quem aparece no Agora
export function usesList(ids, since, allItems = false) {
  const na = new Set(Array.isArray(ids) ? ids : []), whichOnes = () => [...runningOut(), ...lowBatteries()].map((it) => it.id).join(), before = whichOnes();
  for (const it of [...(allItems ? [...D.consItems, ...purchasesPart()] : runOutBy(ENDS_SOON)), ...purchasesBattery()]) if ((LIST_AT.get(it.id) || 0) < since && IN_LIST.has(it.id) !== na.has(it.id)) markPurchase(it.id, na.has(it.id), false);
  return whichOnes() !== before;
}
// as novidades por ler (novas) e as notas por lançar (notas) que o servidor mandou; a resposta de um pedido de antes da última
// mudança daqui (desde) não traz de volta o que saiu. true: mudou
const PEND_IN = { novas: 0, notas: 0 };
export function usesPend(k, itemList, since = Date.now()) {
  if (!Array.isArray(itemList) || since < PEND_IN[k]) return false;
  const changed = JSON.stringify(itemList) !== JSON.stringify(S[k] || []);
  S[k] = itemList;
  return changed;
}
// as notas mudaram: no Agora e, aberta, na janela da Nota fiscal (o notasJanela dela)
export let invoicesDialog = null;
export function setNotesDialog(v) { return (invoicesDialog = v); }
export function putNotes(itemList, since) {
  if (!usesPend("notas", itemList, since)) return;
  PEND_IN.notas = Date.now();
  renderNow();
  if (invoicesDialog) invoicesDialog();
}
// o X da linha, no Agora e na janela: a nota sai das Pendentes de lançamento; o Desfazer a põe de volta
export async function dismissNote(key, back = false) {
  const n = (S.notas || []).find((x) => x.chave === key);
  try {
    putNotes((await API.post("api/nfce/dispensar", { chave: key, dispensada: !back })).pendentes);
    if (!back) toast(n ? `Nota dispensada: ${n.emitente}` : "Nota dispensada", { action: "Desfazer", onAction: () => dismissNote(key, true) });
  } catch (e) { fail(e); }
}
// alguém abriu as novidades daquele equipamento ou app (seenNews): a linha sai
export function newRead({ item, pacote: package_ }) {
  const stays = (S.novas || []).filter((n) => (item ? !(n.itens || []).includes(item) : n.id !== package_));
  PEND_IN.novas = Date.now();
  if (stays.length === (S.novas || []).length) return;
  S.novas = stays;
  renderNow();
}
// a linha abre a mesma janela da tela Pesquisas da IA, com o que está guardado no servidor
export function openNew(id) {
  const n = newsToRead().find((x) => x.id === id);
  if (n && n.tipo === "app") openAppNews({ pacote: n.id, nome: n.nome, pc: n.pc === true }, true);
  else if (n) openNews(D.itemById.get(n.id), true);
}
// Os cartões do Agora na Ordem dos cartões, sem os escondidos, e no fim o botão dela (o mesmo dos Gráficos)
function cardsNow(C) {
  const st = S.settings || {};
  setNOWWATCHED(NOW_CARDS.filter(([id]) => C[id]));
  setNOWWATCHED(chartsSortOrder(st.agora_ordem, NOW_IDS).map((id) => NOW_WATCHED.find((x) => x[0] === id)).filter(Boolean));
  const ids = chartsToShow(st, NOW_IDS, "agora").filter((id) => C[id]);
  return chunks([ids.length ? repeat(ids, (id) => id, (id) => C[id]) : (NOW_WATCHED.length ? html`<p class="muted order-empty">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>` : ""), NOW_WATCHED.length ? html`<button type="button" class="order-end" data-act="agora-ordem">${ic("sliders-horizontal")}Ordem dos cartões</button>` : ""]);
}
export const emptyMark = () => html`<svg class="empty-mark" viewBox="0 0 74 50" aria-hidden="true"><path d="M18 2h52a2 2 0 0 1 2 2v42a2 2 0 0 1-2 2H18L2 33V17z" fill="none" stroke="currentColor" stroke-width="2.5"/><circle cx="17" cy="25" r="5" fill="none" stroke="currentColor" stroke-width="2.5"/></svg>`;

/* O convite para o primeiro, o mesmo no Agora, nos Itens, no Buscar e nos Gráficos: o que cadastrar, e os botões (os itens moram num cômodo: sem
   nenhum, ele vem antes) */
export const catalogBtn = (rid = "") => (aiOn() ? html`<button type="button" class="btn" data-act="catalog" data-room=${rid || nothing}>${ic("scan")}Catalogar itens com IA</button>` : "");
export const newBtn = (labelText, rid = "") => html`<button type="button" class="btn new-button" data-act="item-new" data-room=${rid || nothing}>${ic("plus")}Adicionar ${labelText}</button>`;
export const NAME_ONLY = "Basta o nome: a foto e o valor podem ficar para depois.";
export function firstItem() {
  if (itemsOn() && !D.rooms.length) return { nome: "item", icone: "package", frase: "Os itens ficam dentro dos cômodos. Comece por um.",
    acts: html`<button type="button" class="btn new-button" data-act="room-new">${ic("plus")}Criar o primeiro cômodo</button>` };
  if (itemsOn()) return { nome: "item", icone: "package", frase: `Sofá, geladeira, furadeira: o que fica dentro de casa. ${NAME_ONLY}`, acts: chunks([newBtn("item"), catalogBtn()]) };
  if (assetsOn()) return { nome: "bem", icone: "home", frase: ASSETS_SENTENCE, acts: newBtn("bem", assetsId()) };
  return { nome: "consumível", icone: "drop", frase: CONS_SENTENCE, acts: newBtn("consumível", consId()) };
}
export const ASSETS_SENTENCE = "Casa, apartamento, terreno, carro, moto: o que tem valor e fica fora de casa.";
export const CONS_SENTENCE = "Sabão, filtro de café, pilhas: o que se gasta e se compra de novo.";
export function nothingYet() {
  const c = firstItem();
  return html`<div class="mscreen"><div class="empty">${emptyMark()}<h2>Nenhum ${c.nome} ainda</h2><p>${c.frase}</p><div class="acts">${c.acts}</div></div></div>`;
}
