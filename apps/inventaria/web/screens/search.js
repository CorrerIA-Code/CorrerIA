/* A tela Buscar. */
import { SS_IC, itemRow, oti } from "../components/item-row.js";
import { nothingSearch, searchFor } from "../components/search-box.js";
import { selBar, selRender } from "../components/selection.js";
import { CAT, CATS, CCAT, CCATS, tasteOf } from "../core/constants.js";
import { base, hashOf, scrollMemo, setRendered } from "../core/router.js";
import { D, assetsGroup, consRoomOn, isArea, isAssets, isCons, itemsOn, previousNames, sparePartsOf, tagOf, tokens, usedAt, vl, zonesOn } from "../core/state.js";
import { catColor, roomColor, catPoint, roomPoint } from "../helpers/colors.js";
import { $, $$, LS, ORDERS, closedTop, ic, moneyR, norm, parseDate, plural } from "../helpers/format.js";
import { classes, draw, html, live, nothing, chunks, renderInto } from "../shared/lit.js";
import { groupByHtml, foldGroups, groupMarkup } from "./goods.js";
import { emptyMark, nothingYet } from "./home.js";

export function matches(it, toks) {
  const room = D.roomById.get(it.room);
  const hay = norm(`${it.name} ${it.details} ${it.brand || ""} ${it.model || ""} ${zonesOn() ? it.zone : ""} ${room?.name || ""} ${tagOf(it)} ${(isCons(it.room) ? CCAT[it.cat] : CAT[it.cat]) || ""} ${(tasteOf(it) || {}).por || ""} ${it.lentTo || ""} ${previousNames(it).join(" ")} ${it.lote || ""} ${sparePartsOf(it).map((p) => `${p.nome} ${p.codigo} ${p.codigo.replace(/[^a-z0-9]/gi, "")}`).join(" ")}`); // E o porquê do Amei; Com quem está e os nomes de antes do Juntar; E o lote
  return toks.every((t) => hay.includes(t));
}

// -- busca o tipo, na busca (só quando há bens): os itens da casa ou um grupo de Mais > Bens; num tipo de bem, sem cômodo e categoria. Só
// os tipos que há (os itens da casa, os grupos dos bens e os consumíveis); com um só, sem o filtro
export const kinds = () => { const t = [itemsOn() && ["casa", "Itens da casa"], ...(D.bensItems.length ? [["imoveis", "Imóveis"], ["veiculos", "Veículos"], ["outros", "Outros bens"]] : []),
  D.consItems.length && ["consumiveis", "Consumíveis"], D.arqItems.length && ["arquivados", "Consumíveis arquivados"]].filter(Boolean); return t.length > 1 ? [["", "Todos os tipos"], ...t] : []; };
export const assetsKind = (t) => t === "imoveis" || t === "veiculos" || t === "outros";
// O tipo Consumíveis arquivados, com os filtros dos consumíveis; nos outros tipos, os arquivados não aparecem
export const consumableKind = (t) => t === "consumiveis" || t === "arquivados";
const areaKind = (t) => assetsKind(t) || consumableKind(t); // fora dos cômodos
// Cada tipo tem as suas categorias. Os itens da casa usam as da casa sem Imóveis e Veículos (que são o tipo de um bem; só se um item da casa já
// usa); os consumíveis, as deles; os bens e Todos os tipos, nenhuma. Com um tipo só, o filtro do tipo não aparece e vale o que há.
const ASSET_CATS = new Set(["imoveis", "veiculos"]);
export const homeCats = (...keep) => CATS.filter(([k]) => !ASSET_CATS.has(k) || keep.includes(k));
export function searchKind(q) {
  const T = kinds();
  if (!T.length) return itemsOn() || !D.consItems.length ? "casa" : "consumiveis";
  if (q.tipo && T.some(([k]) => k === q.tipo)) return q.tipo;
  if (q.cat && ASSET_CATS.has(q.cat) && !D.items.some((i) => !isArea(i.room) && i.cat === q.cat) && T.some(([k]) => k === q.cat)) return q.cat; // um link antigo de um bem
  if (q.cat && CAT[q.cat] && T.some(([k]) => k === "casa")) return "casa"; // o link de uma categoria (os Gráficos, a ficha)
  if (q.cat && CCAT[q.cat] && T.some(([k]) => k === "consumiveis")) return "consumiveis";
  return "";
}
// o que cada tipo filtra: o cômodo (o do item; num consumível, onde é usado, com Consumíveis por cômodo) e as categorias
export function filtersOf(kind) {
  const room = consumableKind(kind) ? consRoomOn() : !areaKind(kind) && itemsOn();
  const cats = kind === "casa" ? homeCats(...D.items.filter((i) => !isArea(i.room)).map((i) => i.cat)) : consumableKind(kind) ? CCATS : [];
  // o Mostrar › Emprestados, só com algum
  return { room, cats, falta: base.name === "itens", emp: base.name === "itens" && D.items.some((i) => i.lentTo && !isArea(i.room)) };
}
/* IN-R03, o que falta preencher: o Falta dos Filtros da tela Itens. Pode marcar mais de um, e aparece quem tem qualquer uma das faltas marcadas (o
   endereço guarda: falta=foto,nota). O app não guarda o que é cada anexo: a nota se conhece pelo nome do arquivo, e um nome que não diz nada vale
   como nota (a mesma conta do tem_nota do definitions.py) */
const MISSING = [["foto", "Sem foto", "image"], ["valor", "Sem valor", "wallet"], ["nota", "Sem nota", "receipt"]];
const D_INVOICE = "\\b(?:nota fiscal|cupom fiscal|nfc?-?e)\\b"; // nos detalhes: o que a leitura de uma nota escreve (e o que escrevia antes)
const WITH_NOTE = new RegExp(D_INVOICE), NO_NOTE = new RegExp(`sem (?:a |o )?${D_INVOICE}`, "g");
const IS_INVOICE = /\b(nota[a-z]*|nf[ce]{0,2}\d*|danfe\d*|cupo[mn]s?|recibos?|faturas?|comprovantes?|invoice)\b/;
const IS_OTHER = /\b(garantia|manual|manuais|certificado|seguro|apolice|etiqueta|contrato|escritura|laudo|guia)\b/;
export const notesOf = (it) => (it.anexos || []).filter((x) => { const n = x && norm(x.nome).replace(/[^a-z0-9]+/g, " "); return x && (IS_INVOICE.test(n) || !IS_OTHER.test(n)); });
export const hasNote = (it) => WITH_NOTE.test(norm(it.details).replace(NO_NOTE, "")) || notesOf(it).length > 0;
export const MISSING_IN = { foto: (it) => !(it.photos || []).length, valor: (it) => !(+it.value > 0), nota: (it) => !hasNote(it) };
export const shortagesOf = (q) => { const v = String(q.falta || "").split(","); return MISSING.filter(([k]) => v.includes(k)); };
function missingGroup(q) { // de marcar mais de um: sem a caixa do sfGroup, que guarda uma escolha só
  const on = shortagesOf(q).map(([k]) => k);
  return html`<div class="field sf-group"><span class="lbl sf-t" id="sf-missing-l">${oti("alert")}Falta</span>
      <div class="pick-grid sf-pick" role="group" aria-labelledby="sf-missing-l">${MISSING.map(([k, v, iconName]) => html`<button type="button" class="pk" ${classes({ on: on.includes(k) })} data-act="search-falta" data-v="${k}" aria-pressed=${live(String(on.includes(k)))}>${ic(iconName, "sm")}<span>${v}</span></button>`)}</div></div>`;
}
const inTheRoom = (it, rid) => it.room === rid || (isCons(it.room) && usedAt(it).some((r) => r.id === rid));
// Buscar › Agrupar por (o padrão dos Consumíveis, fora dos Filtros): Nenhum, Cômodo (os itens da casa pelo cômodo, os consumíveis pelos cômodos onde
// são usados, os bens e os outros consumíveis à parte), Categoria (com um tipo que as tem) e, em Todos os tipos, Tipo. As escolhas seguem os filtros
// do tipo; a de antes que não vale mais vira Nenhum.
function searchOptions(q) {
  const kind = searchKind(q), F = filtersOf(kind);
  // o Nenhum (de início) por último
  return [...(F.room ? [["comodo", "Cômodo", "rooms"]] : []), ...(F.cats.length ? [["cat", "Categoria", "grid"]] : []),
    ...(kind === "" && kinds().length ? [["tipo", "Tipo", "layers"]] : []), ["", "Nenhum", "sort"]];
}
const searchAs = (q) => { const k = LS.get("busca-agrupar", ""); return searchOptions(q).some(([o]) => o === k) ? k : ""; };
const groupSearch = (q) => (searchOptions(q).length > 1 ? groupByHtml("busca-agrupar", searchOptions(q), searchAs(q), "busca-agrupar", true) : "");
function searchGroups(q, list) {
  const how = searchAs(q), kind = searchKind(q);
  let order;
  if (how === "comodo") order = [...D.rooms.map((r) => [`r:${r.id}`, r.name, "rooms"]), ["a:bens", "Bens", "car"], ["a:cons", "Consumíveis", "drop"], ["r:", "Sem cômodo", "rooms"]];
  else if (how === "cat") order = consumableKind(kind) ? CCATS.map(([k, v]) => [k, v, "drop"]) : CATS.map(([k, v]) => [k, v, "grid"]);
  else order = kinds().filter(([k]) => k).map(([k, v]) => [k, v, { casa: "package", imoveis: "home", veiculos: "car", outros: "gem", consumiveis: "drop" }[k] || "tag"]);
  const by = new Map(order.map(([k]) => [k, []]));
  const byKey = (it) => {
    if (how === "cat") return [isCons(it.room) ? (CCAT[it.cat] ? it.cat : "c-outros") : CAT[it.cat] ? it.cat : "outros"];
    if (how === "tipo") return [isAssets(it.room) ? assetsGroup(it) || "outros" : isCons(it.room) ? "consumiveis" : "casa"];
    if (isAssets(it.room)) return ["a:bens"];
    if (isCons(it.room)) { const us = usedAt(it); return us.length ? us.map((r) => `r:${r.id}`) : [consumableKind(kind) ? "r:" : "a:cons"]; }
    return [`r:${it.room}`];
  };
  for (const it of list) for (const k of byKey(it)) if (by.has(k)) by.get(k).push(it);
  return order.map(([k, name, iconName]) => ({ k, nome: name, icone: iconName, cor: how === "cat" ? catColor(k) : how === "comodo" && k.startsWith("r:") ? roomColor(k.slice(2)) : "", its: by.get(k) })).filter((g) => g.its.length);
}
export function viewSearch(q, items = false) { // itens: a tela Itens, sem o filtro do tipo
  if (items ? !D.houseCount : !D.items.length && !(D.arqItems || []).length) return nothingYet(); // Sem nada para achar, sem a busca e os filtros
  const ord = q.ord || (q.q ? "rel" : "val");
  const filtersShut = closedTop("busca-filtros");
  const KINDS = items ? [] : kinds(), kind = searchKind(q), F = filtersOf(kind);
  const n = (KINDS.length ? 1 : 0) + (F.room ? 1 : 0) + (F.cats.length ? 1 : 0) + (F.falta ? 1 : 0) + (F.emp ? 1 : 0);  // Sem a Ordem (o Ordenar por)
  return html`
    <section class="sbar">
      <div class="search-line">
      <form data-form="search" role="search">${searchFor({ name: 'q', 'data-input': 'search-q' }, zonesOn() ? "Procurar por nome, marca, detalhe ou zona" : "Procurar por nome, marca ou detalhe", q.q)}</form>
      ${foldGroups("#results")}
      </div>
      <div class="upper-list">
      ${n ? html`<button type="button" class="filters-h" id="filters-h" tabindex="-1" data-act="search-filtros" aria-expanded=${live(String(!filtersShut))}>${ic("sliders", "sm")}<span ${renderInto(html`Filtros${filtersShut ? filtersVal(q, KINDS, kind, F) : ""}`)}></span>${ic("chev", "sm arrow")}</button>
      <div class="sfilters n${n}" role="group" aria-labelledby="filters-h" ?hidden=${live(filtersShut)}>
        ${KINDS.length ? sfGroup("search-tipo", "Tipo", KINDS, kind) : ""}
        ${F.room ? sfGroup("search-room", "Cômodo", [["", "Todos os cômodos"], ...D.rooms.map((r) => [r.id, r.name])], q.room || "", "", "room") : ""}
        ${F.cats.length ? sfGroup("search-cat", "Categoria", [["", "Todas as categorias"], ...F.cats], q.cat || "", "", true) : ""}
        ${F.falta ? missingGroup(q) : ""}
        ${F.emp ? sfGroup("search-emp", "Mostrar", [["", "Todos os itens"], ["1", "Emprestados"]], q.emp ? "1" : "") : ""}
      </div>` : ""}
      ${groupSearch(q)}
      ${sortHtml(ord)}
      </div>
    </section>
    <div id="results" data-results ${renderInto(resultsHtml(q, items))}></div>`;
}
/* Cada filtro é um grupo de botões (o pick-grid do Cômodo), não uma caixa de seleção. A caixa fica fora da vista e guarda o valor: o botão muda ela
   e avisa (o change de sempre), como no campo Cômodo. */
/* Cada opção com o ícone dela (o tipo, o cômodo, a ordem; o «Todos» com o de todos) e cada categoria com o pontinho na cor dela e, marcada, o fundo
   e a borda na cor dela (como no Cadastro); o resto na cor do app */
const SF_OP_IC = {
  "search-tipo": { "": "layers", casa: "package", imoveis: "home", veiculos: "car", outros: "gem", consumiveis: "drop", arquivados: "archive" },
  "search-room": { "": "layers" },
  "search-cat": { "": "layers" },
  "search-emp": { "": "layers", 1: "user" },
};
/* A Ordem sai dos Filtros e vira o Ordenar por, logo embaixo do Agrupar por e feito como ele (o groupByHtml): fecha pelo título (fechado, a
   escolhida ao lado; o aparelho lembra, em busca-ordem-fechado) e as escolhas são as de antes, com os mesmos ícones. A escolhida continua no
   endereço (o ord); digitar passa para Mais relevantes, como antes (o updateSearch marca). */
const ORD_IC = { rel: "star", val: "down", valasc: "up", az: "sort", new: "clock", code: "tag" };
const sortName = (ord) => (ORDERS.find(([k]) => k === ord) || ORDERS[1])[1];
function sortHtml(ord) {
  const key = "busca-ordem", shut = closedTop(key);
  return html`<div class="grouping sort${shut ? " is-closed" : ""}">
      <button type="button" class="grouping-l" id="${key}-l" tabindex="-1" data-act="agrupar-dobra" data-k="${key}" aria-expanded="${!shut}">${ic("sort", "sm")}<span>Ordenar por</span>${shut ? html`<span class="grouping-val" .textContent=${live(`· ${sortName(ord)}`)}></span>` : ""}${ic("chev", "sm arrow")}</button>
      <div class="seg grouping-seg" role="group" aria-labelledby="${key}-l" style="--n:3" ?hidden=${shut}>${ORDERS.map(([k, v]) => html`<button type="button" data-act="busca-ordem" data-v="${k}" aria-pressed=${live(String(ord === k))}>${ic(ORD_IC[k], "sm")}<span>${v}</span></button>`)}</div></div>`;
}
const sfIcon = (input, k) => (SF_OP_IC[input] || {})[k] || (input === "search-room" ? "rooms" : "tag");
function sfGroup(input, labelText, ops, sel, cls = "", colors = false) { // cores: true (a cor da categoria) ou "room" (a do cômodo)
  const id = `sf-${input}`;
  const bt = (k, v) => {
    const color = !colors || !k ? "" : colors === "room" ? roomColor(k) : catColor(k);
    return html`<button type="button" class="pk${color ? " pk-acc" : ""}" ${classes({ on: k === sel })} data-sf="${k}" aria-pressed=${live(String(k === sel))} data-accent=${color || nothing}>${color ? (colors === "room" ? roomPoint(k) : catPoint(k)) : ic(sfIcon(input, k), "sm")}<span>${v}</span></button>`;
  };
  return html`<div class="field sf-group"><span class="lbl sf-t" id="${id}-l">${oti(SS_IC[input] || "sliders")}${labelText}</span>
      <select class="select outside${cls ? ` ${cls}` : ""}" data-input="${input}" tabindex="-1" aria-hidden="true" aria-label="${labelText}">${ops.map(([k, v]) => html`<option value="${k}" .selected=${live(k === sel)}>${v}</option>`)}</select>
      <div class="pick-grid sf-pick" role="group" aria-labelledby="${id}-l">${ops.map(([k, v]) => bt(k, v))}</div></div>`;
}
function sfMark(group, v) {
  $$("[data-sf]", group).forEach((x) => { const on = x.dataset.sf === v; x.classList.toggle("on", on); x.setAttribute("aria-pressed", String(on)); });
}
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("[data-sf]");
  if (!b) return;
  const group = b.closest(".sf-group"), sel = group && $("select", group);
  if (!sel || sel.value === b.dataset.sf) return;
  sel.value = b.dataset.sf;
  sfMark(group, b.dataset.sf);
  sel.dispatchEvent(new Event("change", { bubbles: true }));
});
/** o Filtros fechado diz o que está escolhido (o tipo, o cômodo, a categoria e o que falta; a ordem não). */
export function filtersVal(q, KINDS, kind, F) {
  const v = [];
  // o tipo sempre (também o «Todos os tipos» do começo); o cômodo e a categoria quando escolhidos
  if (KINDS.length) v.push((KINDS.find(([k]) => k === kind) || KINDS[0])[1]);
  if (F.room && q.room) v.push((D.rooms.find((r) => r.id === q.room) || {}).name || "");
  if (F.cats.length && q.cat) v.push((F.cats.find(([k]) => k === q.cat) || [, ""])[1]);
  if (F.falta) v.push(...shortagesOf(q).map(([, name]) => name));
  if (F.emp && q.emp) v.push("Emprestados");
  const t = v.filter(Boolean);
  return html`<span class="filters-val"> · ${t.length ? t.join(", ") : "Todos os itens"}</span>`;
}
export function searchItems(q) {
  const toks = tokens(q.q || "");
  let list = D.items;
  const kind = searchKind(q), F = filtersOf(kind);
  if (kind === "casa") list = list.filter((i) => !isArea(i.room));
  else if (assetsKind(kind)) list = list.filter((i) => isAssets(i.room) && (assetsGroup(i) || "outros") === kind);
  else if (kind === "consumiveis") list = list.filter((i) => isCons(i.room));
  else if (kind === "arquivados") list = D.arqItems;
  if (F.room && q.room && D.rooms.some((r) => r.id === q.room)) list = list.filter((i) => inTheRoom(i, q.room)); // cômodo de um link antigo: vale Todos, como diz a seleção
  if (q.cat && F.cats.some(([k]) => k === q.cat)) {
    list = consumableKind(kind) ? list.filter((i) => (CCAT[i.cat] ? i.cat : "c-outros") === q.cat)
      : list.filter((i) => !isArea(i.room) && (CAT[i.cat] ? i.cat : "outros") === q.cat);
  }
  const shortages = F.falta ? shortagesOf(q) : [];
  if (shortages.length) list = list.filter((i) => shortages.some(([k]) => MISSING_IN[k](i)));
  if (F.emp && q.emp) list = list.filter((i) => i.lentTo);
  if (toks.length) list = list.filter((i) => matches(i, toks));
  const ord = q.ord || (toks.length ? "rel" : "val");
  const score = (it) => {
    const n = norm(it.name);
    let s = 0;
    for (const t of toks) { if (n.startsWith(t) || n.includes(" " + t)) s += 3; else if (n.includes(t)) s += 2; else s += 0.5; }
    return s;
  };
  const cmp = {
    rel: (a, b) => score(b) - score(a) || vl(b) - vl(a),
    val: (a, b) => vl(b) - vl(a),
    valasc: (a, b) => vl(a) - vl(b),
    az: (a, b) => a.name.localeCompare(b.name, "pt-BR"),
    new: (a, b) => parseDate(b.createdAt) - parseDate(a.createdAt),
    code: (a, b) => (D.roomById.get(a.room)?.order ?? 99) - (D.roomById.get(b.room)?.order ?? 99) || (a.seq || 0) - (b.seq || 0),
  }[ord] || ((a, b) => vl(b) - vl(a));
  return { list: list.toSorted(cmp), toks };
}
/* Até 300 itens, todas as linhas de uma vez. Acima disso, as primeiras 60 na hora e o resto conforme a pessoa rola, sempre antes de a lista acabar e
   sem botão nenhum. A folga cobre até onde a tela está rolada (o Voltar, o marcar lá embaixo); um grupo fechado ganha as linhas ao abrir. */
const EVERYTHING = 300, FIRST_ONES = 60, BATCH_SIZE = 40, NEAR = 2400; // PERTO: os px que faltam para o fim da lista, para pôr mais
let REST = [], leeway = 0, restT = 0;
function rowsHtml(its, row, closed = false, cls = "ilist") {
  const n = closed && leeway < Infinity ? 0 : Math.min(its.length, leeway), rows = its.slice(0, n).map(row), rest = n < its.length;
  leeway -= n;
  if (rest) REST.push({ its, row, linhas: rows, k: REST.length });
  return html`<ul class="${cls}" data-resto=${live(rest ? REST.length - 1 : nothing)} ${renderInto(rows)}></ul>`;
}
export function moreRows() {
  restT = 0;
  for (const r of REST) {
    const ul = $(`#view [data-resto="${r.k}"]`);
    while (ul && ul.offsetParent && r.linhas.length < r.its.length && ul.getBoundingClientRect().bottom < window.innerHeight + NEAR) {
      r.linhas.push(...r.its.slice(r.linhas.length, r.linhas.length + BATCH_SIZE).map(r.row));
      draw(r.linhas, ul);
    }
    if (ul && r.linhas.length >= r.its.length) ul.removeAttribute("data-resto");
  }
  REST = REST.filter((r) => $(`#view [data-resto="${r.k}"]`));
}
const checkRest = () => { if (REST.length && !restT) restT = requestAnimationFrame(moreRows); };
window.addEventListener("scroll", checkRest, { passive: true });
window.addEventListener("resize", checkRest);
document.addEventListener("toggle", checkRest, true); // a lista que estava num bloco fechado
const roomFor = (its) => its.length > EVERYTHING ? FIRST_ONES + Math.ceil(Math.max(window.scrollY, scrollMemo.get(hashOf(base)) || 0) / 25) : Infinity;
/** A lista comprida de outra tela (os Vendidos), que cresce do mesmo jeito. */
export function longList(its, row, cls) {
  REST = [];
  leeway = roomFor(its);
  setTimeout(checkRest, 0);
  return rowsHtml(its, row, false, cls);
}
/** Todas as linhas já: o Procurar da tela olha as que estão nela. */
export function everyRow() {
  for (const r of REST) {
    const ul = $(`#view [data-resto="${r.k}"]`);
    if (!ul) continue;
    r.linhas.push(...r.its.slice(r.linhas.length).map(r.row));
    draw(r.linhas, ul);
  }
}
// Na tela Itens (`itens`), as linhas com os botões da venda, como nos Bens e no cômodo (o `acoes` do itemRow); o Buscar continua só com os links
export function resultsHtml(q, items = false) {
  const { list, toks } = searchItems(q);
  const sum = list.reduce((s, i) => s + vl(i), 0);
  if (!list.length) {
    const noFilters = q.room || q.cat || (items ? shortagesOf(q).length || q.emp : q.tipo) ? html`<button type="button" class="btn" data-act="search-reset">${ic("close")}Limpar filtros</button>` : "";
    return q.q ? nothingSearch("search-q", null, noFilters) : html`<div class="empty">${emptyMark()}<h2>Nenhum item com esses filtros</h2>${noFilters ? html`<div class="acts">${noFilters}</div>` : ""}</div>`;
  }
  const shown = list; // Tudo, sem botão
  REST = [];
  leeway = roomFor(list);
  setTimeout(checkRest, 0);
  // os bens não têm cômodo: ficam de fora. Os consumíveis entram (a categoria e o cômodo onde são usados), mas uma seleção é de um lado só: marcado
  // um consumível, os itens da casa ficam de fora, e o contrário
  const theyCan = list.filter((i) => !isArea(i.room) || isCons(i.room));
  if (SEL) { const ok = new Set(theyCan.map((i) => i.id)); for (const id of [...SEL]) if (!ok.has(id)) SEL.delete(id); } // só o que está na lista
  const side = SEL && SEL.size ? isCons(D.itemById.get([...SEL][0]).room) : theyCan.length ? isCons(theyCan[0].room) : false;
  const pickable = SEL && (SEL.size || !theyCan.some((i) => isCons(i.room) !== side)) ? theyCan.filter((i) => isCons(i.room) === side) : theyCan;
  const consumablesOnly = list.every((i) => isCons(i.room)); // só consumíveis: sem a soma (eles não têm valor)
  // Com o Agrupar por, um grupo por cômodo, categoria ou tipo, cada um com a contagem (e a soma) e que fecha
  const itemList = (row) => {
    const gs = searchAs(q) ? searchGroups(q, shown) : null, closed = new Set(LS.get("busca-fechados", []));
    // Com o Agrupar por Nenhum, um grupo só, que fecha, com o Abrir tudo (sem o Agrupar por, a lista solta)
    if (!gs) return searchOptions(q).length > 1 ? groupMarkup("busca-fechados", "-", items ? "Itens" : "Resultados", items ? "package" : "search",
      shown.every((i) => isCons(i.room)) ? plural(shown.length, "consumível", "consumíveis") : html`${plural(shown.length, "item", "itens")}<b>${moneyR(shown.reduce((t, i) => t + vl(i), 0))}</b>`, rowsHtml(shown, row, closed.has("-")), "search-g") : rowsHtml(shown, row);
    return chunks(gs.map((g) => groupMarkup("busca-fechados", g.k, g.nome, g.icone,
      g.its.every((i) => isCons(i.room)) ? plural(g.its.length, "consumível", "consumíveis") : html`${plural(g.its.length, "item", "itens")}<b>${moneyR(g.its.reduce((t, i) => t + vl(i), 0))}</b>`,
      rowsHtml(g.its, row, closed.has(g.k)), "search-g", g.cor)));
  };
  if (!SEL) {
    // A contagem e a soma à esquerda, o Selecionar à direita, como nos outros apps: o Abrir tudo e o Fechar tudo dos grupos ficam ao lado do
    // Procurar, no alto (saíram da linha da contagem)
    return html`<div class="ssum"><span class="ssum-n">${plural(list.length, "item", "itens")}${consumablesOnly ? "" : html` · <b>${moneyR(sum)}</b>`}</span>${pickable.length ? html`<button type="button" class="sel-go" data-act="sel-start">${ic("checks", "sm")}Selecionar</button>` : ""}</div>
      ${itemList((it) => itemRow(it, { toks, acoes: items, editar: true }))}`;
  }
  const n = SEL.size, all = n > 0 && n === theyCan.filter((i) => isCons(i.room) === side).length, brand = new Set(pickable);
  const selSum = pickable.reduce((s, i) => s + (SEL.has(i.id) ? vl(i) : 0), 0);
  return html`<div class="ssum sel"><button type="button" class="btn ghost icon sm" data-act="sel-end" aria-label="Cancelar seleção">${ic("close")}</button>
        <span class="sel-n">${n ? plural(n, "selecionado", "selecionados") : "Selecionar"}</span>${n && !side ? html`<b>${moneyR(selSum)}</b>` : ""}
        <button type="button" class="btn ghost sm" data-act="sel-all">${ic("checks", "sm")}${all ? "Nenhum" : "Todos"}</button></div>
      ${itemList((it) => itemRow(it, { toks, pick: brand.has(it) ? !!SEL && SEL.has(it.id) : "off" }))}
      ${side ? selBar(n, plural(n, "consumível", "consumíveis")) : selBar(n, plural(n, "item", "itens"), "sel-venda", "tag", "Pôr à venda")}`;
}
// Buscar › Selecionar: marcar vários itens e alterar de uma vez o cômodo, a categoria e a zona (com Desfazer), como no
// ResolvIA. A seleção vale só para o que está na lista (mudou o filtro, sai o que sumiu); o Voltar do celular sai.
export let SEL = null, SEL_SCREEN = "", SEL_ROOM = "";
export function setSELROOM(v) { return (SEL_ROOM = v); }
export function setSELSCREEN(v) { return (SEL_SCREEN = v); }
export function setSEL(v) { return (SEL = v); } // SEL_ROOM: o cômodo da seleção

export function updateSearch(patch) {
  base.q = { ...base.q, ...patch };
  if (!base.q.q && base.q.ord === "rel") delete base.q.ord;
  try { history.replaceState(history.state, "", hashOf(base)); } catch { /* sem histórico */ }
  setRendered(hashOf(base));
  selRender();
  // digitar passa para Mais relevantes: o Ordenar por diz o mesmo (fora dos Filtros)
  const ord = base.q.ord || (base.q.q ? "rel" : "val");
  $$('#view [data-act="busca-ordem"]').forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.v === ord)));
  const ordVal = $("#view .sort .grouping-val");
  if (ordVal) ordVal.textContent = `· ${sortName(ord)}`;
}
