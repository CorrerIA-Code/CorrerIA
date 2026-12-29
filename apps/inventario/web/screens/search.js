/* A tela Buscar. */
import { SS_IC, itemRow, oti } from "../components/item-row.js";
import { buscaNada, procurar } from "../components/search-box.js";
import { selBarra, selRender } from "../components/selection.js";
import { CAT, CATS, CCAT, CCATS, gostoDe } from "../core/constants.js";
import { base, hashOf, scrollMemo, setRendered } from "../core/router.js";
import { D, bensGroup, consComodoOn, isArea, isBens, isCons, itensOn, nomesDeAntes, pecasDe, tagOf, tokens, usadoEm, vl, zonesOn } from "../core/state.js";
import { corCat, corRoom, pontoCat, pontoRoom } from "../helpers/colors.js";
import { $, $$, LS, ORDERS, altoFechado, ic, moneyR, norm, parseDate, plural } from "../helpers/format.js";
import { classes, desenhar, html, live, nothing, pedacos, renderInto } from "../shared/lit.js";
import { agruparHtml, dobrarGrupos, grupoHtml } from "./goods.js";
import { emptyMark, nadaAinda } from "./home.js";

export function matches(it, toks) {
  const room = D.roomById.get(it.room);
  const hay = norm(`${it.name} ${it.details} ${it.brand || ""} ${it.model || ""} ${zonesOn() ? it.zone : ""} ${room?.name || ""} ${tagOf(it)} ${(isCons(it.room) ? CCAT[it.cat] : CAT[it.cat]) || ""} ${(gostoDe(it) || {}).por || ""} ${it.lentTo || ""} ${nomesDeAntes(it).join(" ")} ${it.lote || ""} ${pecasDe(it).map((p) => `${p.nome} ${p.codigo} ${p.codigo.replace(/[^a-z0-9]/gi, "")}`).join(" ")}`); // E o porquê do Amei; Com quem está e os nomes de antes do Juntar; E o lote
  return toks.every((t) => hay.includes(t));
}

// -- busca o tipo, na busca (só quando há bens): os itens da casa ou um grupo de Mais > Bens; num tipo de bem, sem cômodo e categoria. Só
// os tipos que há (os itens da casa, os grupos dos bens e os consumíveis); com um só, sem o filtro
export const tipos = () => { const t = [itensOn() && ["casa", "Itens da casa"], ...(D.bensItems.length ? [["imoveis", "Imóveis"], ["veiculos", "Veículos"], ["outros", "Outros bens"]] : []),
  D.consItems.length && ["consumiveis", "Consumíveis"], D.arqItems.length && ["arquivados", "Consumíveis arquivados"]].filter(Boolean); return t.length > 1 ? [["", "Todos os tipos"], ...t] : []; };
export const tipoBens = (t) => t === "imoveis" || t === "veiculos" || t === "outros";
// O tipo Consumíveis arquivados, com os filtros dos consumíveis; nos outros tipos, os arquivados não aparecem
export const tipoCons = (t) => t === "consumiveis" || t === "arquivados";
const tipoArea = (t) => tipoBens(t) || tipoCons(t); // fora dos cômodos
// Cada tipo tem as suas categorias. Os itens da casa usam as da casa sem Imóveis e Veículos (que são o tipo de um bem; só se um item da casa já
// usa); os consumíveis, as deles; os bens e Todos os tipos, nenhuma. Com um tipo só, o filtro do tipo não aparece e vale o que há.
const BENS_CATS = new Set(["imoveis", "veiculos"]);
export const catsCasa = (...manter) => CATS.filter(([k]) => !BENS_CATS.has(k) || manter.includes(k));
export function tipoDaBusca(q) {
  const T = tipos();
  if (!T.length) return itensOn() || !D.consItems.length ? "casa" : "consumiveis";
  if (q.tipo && T.some(([k]) => k === q.tipo)) return q.tipo;
  if (q.cat && BENS_CATS.has(q.cat) && !D.items.some((i) => !isArea(i.room) && i.cat === q.cat) && T.some(([k]) => k === q.cat)) return q.cat; // um link antigo de um bem
  if (q.cat && CAT[q.cat] && T.some(([k]) => k === "casa")) return "casa"; // o link de uma categoria (os Gráficos, a ficha)
  if (q.cat && CCAT[q.cat] && T.some(([k]) => k === "consumiveis")) return "consumiveis";
  return "";
}
// o que cada tipo filtra: o cômodo (o do item; num consumível, onde é usado, com Consumíveis por cômodo) e as categorias
export function filtrosDe(tipo) {
  const room = tipoCons(tipo) ? consComodoOn() : !tipoArea(tipo) && itensOn();
  const cats = tipo === "casa" ? catsCasa(...D.items.filter((i) => !isArea(i.room)).map((i) => i.cat)) : tipoCons(tipo) ? CCATS : [];
  // o Mostrar › Emprestados, só com algum
  return { room, cats, falta: base.name === "itens", emp: base.name === "itens" && D.items.some((i) => i.lentTo && !isArea(i.room)) };
}
/* IN-R03, o que falta preencher: o Falta dos Filtros da tela Itens. Pode marcar mais de um, e aparece quem tem qualquer uma das faltas marcadas (o
   endereço guarda: falta=foto,nota). O app não guarda o que é cada anexo: a nota se conhece pelo nome do arquivo, e um nome que não diz nada vale
   como nota (a mesma conta do tem_nota do definitions.py) */
const FALTA = [["foto", "Sem foto", "image"], ["valor", "Sem valor", "wallet"], ["nota", "Sem nota", "receipt"]];
const D_NOTA = "\\b(?:nota fiscal|cupom fiscal|nfc?-?e)\\b"; // nos detalhes: o que a leitura de uma nota escreve (e o que escrevia antes)
const COM_NOTA = new RegExp(D_NOTA), SEM_NOTA = new RegExp(`sem (?:a |o )?${D_NOTA}`, "g");
const E_NOTA = /\b(nota[a-z]*|nf[ce]{0,2}\d*|danfe\d*|cupo[mn]s?|recibos?|faturas?|comprovantes?|invoice)\b/;
const E_OUTRO = /\b(garantia|manual|manuais|certificado|seguro|apolice|etiqueta|contrato|escritura|laudo|guia)\b/;
export const notasDe = (it) => (it.anexos || []).filter((x) => { const n = x && norm(x.nome).replace(/[^a-z0-9]+/g, " "); return x && (E_NOTA.test(n) || !E_OUTRO.test(n)); });
export const temNota = (it) => COM_NOTA.test(norm(it.details).replace(SEM_NOTA, "")) || notasDe(it).length > 0;
export const FALTA_NO = { foto: (it) => !(it.photos || []).length, valor: (it) => !(+it.value > 0), nota: (it) => !temNota(it) };
export const faltasDe = (q) => { const v = String(q.falta || "").split(","); return FALTA.filter(([k]) => v.includes(k)); };
function faltaGrupo(q) { // de marcar mais de um: sem a caixa do sfGrupo, que guarda uma escolha só
  const on = faltasDe(q).map(([k]) => k);
  return html`<div class="field sf-grupo"><span class="lbl sf-t" id="sf-falta-l">${oti("alert")}Falta</span>
      <div class="pick-grid sf-pick" role="group" aria-labelledby="sf-falta-l">${FALTA.map(([k, v, icone]) => html`<button type="button" class="pk" ${classes({ on: on.includes(k) })} data-act="search-falta" data-v="${k}" aria-pressed=${live(String(on.includes(k)))}>${ic(icone, "sm")}<span>${v}</span></button>`)}</div></div>`;
}
const noComodo = (it, rid) => it.room === rid || (isCons(it.room) && usadoEm(it).some((r) => r.id === rid));
// Buscar › Agrupar por (o padrão dos Consumíveis, fora dos Filtros): Nenhum, Cômodo (os itens da casa pelo cômodo, os consumíveis pelos cômodos onde
// são usados, os bens e os outros consumíveis à parte), Categoria (com um tipo que as tem) e, em Todos os tipos, Tipo. As escolhas seguem os filtros
// do tipo; a de antes que não vale mais vira Nenhum.
function buscaOpcoes(q) {
  const tipo = tipoDaBusca(q), F = filtrosDe(tipo);
  // o Nenhum (de início) por último
  return [...(F.room ? [["comodo", "Cômodo", "rooms"]] : []), ...(F.cats.length ? [["cat", "Categoria", "grid"]] : []),
    ...(tipo === "" && tipos().length ? [["tipo", "Tipo", "layers"]] : []), ["", "Nenhum", "sort"]];
}
const buscaComo = (q) => { const k = LS.get("busca-agrupar", ""); return buscaOpcoes(q).some(([o]) => o === k) ? k : ""; };
const buscaAgrupar = (q) => (buscaOpcoes(q).length > 1 ? agruparHtml("busca-agrupar", buscaOpcoes(q), buscaComo(q), "busca-agrupar", true) : "");
function gruposDaBusca(q, list) {
  const como = buscaComo(q), tipo = tipoDaBusca(q);
  let ordem;
  if (como === "comodo") ordem = [...D.rooms.map((r) => [`r:${r.id}`, r.name, "rooms"]), ["a:bens", "Bens", "home"], ["a:cons", "Consumíveis", "drop"], ["r:", "Sem cômodo", "rooms"]];
  else if (como === "cat") ordem = tipoCons(tipo) ? CCATS.map(([k, v]) => [k, v, "drop"]) : CATS.map(([k, v]) => [k, v, "grid"]);
  else ordem = tipos().filter(([k]) => k).map(([k, v]) => [k, v, { casa: "package", imoveis: "home", veiculos: "car", outros: "gem", consumiveis: "drop" }[k] || "tag"]);
  const by = new Map(ordem.map(([k]) => [k, []]));
  const por = (it) => {
    if (como === "cat") return [isCons(it.room) ? (CCAT[it.cat] ? it.cat : "c-outros") : CAT[it.cat] ? it.cat : "outros"];
    if (como === "tipo") return [isBens(it.room) ? bensGroup(it) || "outros" : isCons(it.room) ? "consumiveis" : "casa"];
    if (isBens(it.room)) return ["a:bens"];
    if (isCons(it.room)) { const us = usadoEm(it); return us.length ? us.map((r) => `r:${r.id}`) : [tipoCons(tipo) ? "r:" : "a:cons"]; }
    return [`r:${it.room}`];
  };
  for (const it of list) for (const k of por(it)) if (by.has(k)) by.get(k).push(it);
  return ordem.map(([k, nome, icone]) => ({ k, nome, icone, cor: como === "cat" ? corCat(k) : como === "comodo" && k.startsWith("r:") ? corRoom(k.slice(2)) : "", its: by.get(k) })).filter((g) => g.its.length);
}
export function viewSearch(q, itens = false) { // itens: a tela Itens, sem o filtro do tipo
  if (itens ? !D.houseCount : !D.items.length && !(D.arqItems || []).length) return nadaAinda(); // Sem nada para achar, sem a busca e os filtros
  const ord = q.ord || (q.q ? "rel" : "val");
  const filtrosShut = altoFechado("busca-filtros");
  const TIPOS = itens ? [] : tipos(), tipo = tipoDaBusca(q), F = filtrosDe(tipo);
  const n = (TIPOS.length ? 1 : 0) + (F.room ? 1 : 0) + (F.cats.length ? 1 : 0) + (F.falta ? 1 : 0) + (F.emp ? 1 : 0);  // Sem a Ordem (o Ordenar por)
  return html`
    <section class="sbar">
      <div class="busca-linha">
      <form data-form="search" role="search">${procurar({ name: 'q', 'data-input': 'search-q' }, zonesOn() ? "Procurar por nome, marca, detalhe ou zona" : "Procurar por nome, marca ou detalhe", q.q)}</form>
      ${dobrarGrupos("#results")}
      </div>
      <div class="alto-lista">
      ${n ? html`<button type="button" class="filtros-h" id="filtros-h" tabindex="-1" data-act="search-filtros" aria-expanded=${live(String(!filtrosShut))}>${ic("sliders", "sm")}<span ${renderInto(html`Filtros${filtrosShut ? filtrosVal(q, TIPOS, tipo, F) : ""}`)}></span>${ic("chev", "sm seta")}</button>
      <div class="sfilters n${n}" role="group" aria-labelledby="filtros-h" ?hidden=${live(filtrosShut)}>
        ${TIPOS.length ? sfGrupo("search-tipo", "Tipo", TIPOS, tipo) : ""}
        ${F.room ? sfGrupo("search-room", "Cômodo", [["", "Todos os cômodos"], ...D.rooms.map((r) => [r.id, r.name])], q.room || "", "", "room") : ""}
        ${F.cats.length ? sfGrupo("search-cat", "Categoria", [["", "Todas as categorias"], ...F.cats], q.cat || "", "", true) : ""}
        ${F.falta ? faltaGrupo(q) : ""}
        ${F.emp ? sfGrupo("search-emp", "Mostrar", [["", "Todos os itens"], ["1", "Emprestados"]], q.emp ? "1" : "") : ""}
      </div>` : ""}
      ${buscaAgrupar(q)}
      ${ordenarHtml(ord)}
      </div>
    </section>
    <div id="results" data-resultados ${renderInto(resultsHtml(q, itens))}></div>`;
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
/* A Ordem sai dos Filtros e vira o Ordenar por, logo embaixo do Agrupar por e feito como ele (o agruparHtml): fecha pelo título (fechado, a
   escolhida ao lado; o aparelho lembra, em busca-ordem-fechado) e as escolhas são as de antes, com os mesmos ícones. A escolhida continua no
   endereço (o ord); digitar passa para Mais relevantes, como antes (o updateSearch marca). */
const ORD_IC = { rel: "star", val: "down", valasc: "up", az: "sort", new: "clock", code: "tag" };
const ordNome = (ord) => (ORDERS.find(([k]) => k === ord) || ORDERS[1])[1];
function ordenarHtml(ord) {
  const key = "busca-ordem", shut = altoFechado(key);
  return html`<div class="agrupar ordenar${shut ? " fechado" : ""}">
      <button type="button" class="agrupar-l" id="${key}-l" tabindex="-1" data-act="agrupar-dobra" data-k="${key}" aria-expanded="${!shut}">${ic("sort", "sm")}<span>Ordenar por</span>${shut ? html`<span class="agrupar-val" .textContent=${live(`· ${ordNome(ord)}`)}></span>` : ""}${ic("chev", "sm seta")}</button>
      <div class="seg agrupar-seg" role="group" aria-labelledby="${key}-l" style="--n:3" ?hidden=${shut}>${ORDERS.map(([k, v]) => html`<button type="button" data-act="busca-ordem" data-v="${k}" aria-pressed=${live(String(ord === k))}>${ic(ORD_IC[k], "sm")}<span>${v}</span></button>`)}</div></div>`;
}
const sfIcone = (input, k) => (SF_OP_IC[input] || {})[k] || (input === "search-room" ? "rooms" : "tag");
function sfGrupo(input, rot, ops, sel, cls = "", cores = false) { // cores: true (a cor da categoria) ou "room" (a do cômodo)
  const id = `sf-${input}`;
  const bt = (k, v) => {
    const cor = !cores || !k ? "" : cores === "room" ? corRoom(k) : corCat(k);
    return html`<button type="button" class="pk${cor ? " pk-acc" : ""}" ${classes({ on: k === sel })} data-sf="${k}" aria-pressed=${live(String(k === sel))} data-accent=${cor || nothing}>${cor ? (cores === "room" ? pontoRoom(k) : pontoCat(k)) : ic(sfIcone(input, k), "sm")}<span>${v}</span></button>`;
  };
  return html`<div class="field sf-grupo"><span class="lbl sf-t" id="${id}-l">${oti(SS_IC[input] || "sliders")}${rot}</span>
      <select class="select fora${cls ? ` ${cls}` : ""}" data-input="${input}" tabindex="-1" aria-hidden="true" aria-label="${rot}">${ops.map(([k, v]) => html`<option value="${k}" .selected=${live(k === sel)}>${v}</option>`)}</select>
      <div class="pick-grid sf-pick" role="group" aria-labelledby="${id}-l">${ops.map(([k, v]) => bt(k, v))}</div></div>`;
}
function sfMarcar(grupo, v) {
  $$("[data-sf]", grupo).forEach((x) => { const on = x.dataset.sf === v; x.classList.toggle("on", on); x.setAttribute("aria-pressed", String(on)); });
}
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("[data-sf]");
  if (!b) return;
  const grupo = b.closest(".sf-grupo"), sel = grupo && $("select", grupo);
  if (!sel || sel.value === b.dataset.sf) return;
  sel.value = b.dataset.sf;
  sfMarcar(grupo, b.dataset.sf);
  sel.dispatchEvent(new Event("change", { bubbles: true }));
});
/** o Filtros fechado diz o que está escolhido (o tipo, o cômodo, a categoria e o que falta; a ordem não). */
export function filtrosVal(q, TIPOS, tipo, F) {
  const v = [];
  // o tipo sempre (também o «Todos os tipos» do começo); o cômodo e a categoria quando escolhidos
  if (TIPOS.length) v.push((TIPOS.find(([k]) => k === tipo) || TIPOS[0])[1]);
  if (F.room && q.room) v.push((D.rooms.find((r) => r.id === q.room) || {}).name || "");
  if (F.cats.length && q.cat) v.push((F.cats.find(([k]) => k === q.cat) || [, ""])[1]);
  if (F.falta) v.push(...faltasDe(q).map(([, nome]) => nome));
  if (F.emp && q.emp) v.push("Emprestados");
  const t = v.filter(Boolean);
  return html`<span class="filtros-val"> · ${t.length ? t.join(", ") : "Todos os itens"}</span>`;
}
export function searchItems(q) {
  const toks = tokens(q.q || "");
  let list = D.items;
  const tipo = tipoDaBusca(q), F = filtrosDe(tipo);
  if (tipo === "casa") list = list.filter((i) => !isArea(i.room));
  else if (tipoBens(tipo)) list = list.filter((i) => isBens(i.room) && (bensGroup(i) || "outros") === tipo);
  else if (tipo === "consumiveis") list = list.filter((i) => isCons(i.room));
  else if (tipo === "arquivados") list = D.arqItems;
  if (F.room && q.room && D.rooms.some((r) => r.id === q.room)) list = list.filter((i) => noComodo(i, q.room)); // cômodo de um link antigo: vale Todos, como diz a seleção
  if (q.cat && F.cats.some(([k]) => k === q.cat)) {
    list = tipoCons(tipo) ? list.filter((i) => (CCAT[i.cat] ? i.cat : "c-outros") === q.cat)
      : list.filter((i) => !isArea(i.room) && (CAT[i.cat] ? i.cat : "outros") === q.cat);
  }
  const faltas = F.falta ? faltasDe(q) : [];
  if (faltas.length) list = list.filter((i) => faltas.some(([k]) => FALTA_NO[k](i)));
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
const TUDO = 300, PRIMEIRAS = 60, LEVA = 40, PERTO = 2400; // PERTO: os px que faltam para o fim da lista, para pôr mais
let RESTO = [], folga = 0, restoT = 0;
function linhasHtml(its, row, fechado = false) {
  const n = fechado && folga < Infinity ? 0 : Math.min(its.length, folga), linhas = its.slice(0, n).map(row), resto = n < its.length;
  folga -= n;
  if (resto) RESTO.push({ its, row, linhas, k: RESTO.length });
  return html`<ul class="ilist" data-resto=${live(resto ? RESTO.length - 1 : nothing)} ${renderInto(linhas)}></ul>`;
}
export function maisLinhas() {
  restoT = 0;
  for (const r of RESTO) {
    const ul = $(`#results [data-resto="${r.k}"]`);
    while (ul && ul.offsetParent && r.linhas.length < r.its.length && ul.getBoundingClientRect().bottom < window.innerHeight + PERTO) {
      r.linhas.push(...r.its.slice(r.linhas.length, r.linhas.length + LEVA).map(r.row));
      desenhar(r.linhas, ul);
    }
    if (ul && r.linhas.length >= r.its.length) ul.removeAttribute("data-resto");
  }
  RESTO = RESTO.filter((r) => $(`#results [data-resto="${r.k}"]`));
}
const conferirResto = () => { if (RESTO.length && !restoT) restoT = requestAnimationFrame(maisLinhas); };
window.addEventListener("scroll", conferirResto, { passive: true });
window.addEventListener("resize", conferirResto);
// Na tela Itens (`itens`), as linhas com os botões da venda, como nos Bens e no cômodo (o `acoes` do itemRow); o Buscar continua só com os links
export function resultsHtml(q, itens = false) {
  const { list, toks } = searchItems(q);
  const sum = list.reduce((s, i) => s + vl(i), 0);
  if (!list.length) {
    const semFiltros = q.room || q.cat || (itens ? faltasDe(q).length || q.emp : q.tipo) ? html`<button type="button" class="btn" data-act="search-reset">${ic("sliders")}Limpar filtros</button>` : "";
    return q.q ? buscaNada("search-q", null, semFiltros) : html`<div class="empty">${emptyMark()}<h2>Nenhum item com esses filtros</h2>${semFiltros ? html`<div class="acts">${semFiltros}</div>` : ""}</div>`;
  }
  const shown = list; // Tudo, sem botão
  RESTO = [];
  folga = list.length > TUDO ? PRIMEIRAS + Math.ceil(Math.max(window.scrollY, scrollMemo.get(hashOf(base)) || 0) / 25) : Infinity;
  setTimeout(conferirResto, 0);
  // os bens não têm cômodo: ficam de fora. Os consumíveis entram (a categoria e o cômodo onde são usados), mas uma seleção é de um lado só: marcado
  // um consumível, os itens da casa ficam de fora, e o contrário
  const podem = list.filter((i) => !isArea(i.room) || isCons(i.room));
  if (SEL) { const ok = new Set(podem.map((i) => i.id)); for (const id of [...SEL]) if (!ok.has(id)) SEL.delete(id); } // só o que está na lista
  const lado = SEL && SEL.size ? isCons(D.itemById.get([...SEL][0]).room) : podem.length ? isCons(podem[0].room) : false;
  const pickable = SEL && (SEL.size || !podem.some((i) => isCons(i.room) !== lado)) ? podem.filter((i) => isCons(i.room) === lado) : podem;
  const soCons = list.every((i) => isCons(i.room)); // só consumíveis: sem a soma (eles não têm valor)
  // Com o Agrupar por, um grupo por cômodo, categoria ou tipo, cada um com a contagem (e a soma) e que fecha
  const lista = (row) => {
    const gs = buscaComo(q) ? gruposDaBusca(q, shown) : null, fechados = new Set(LS.get("busca-fechados", []));
    // Com o Agrupar por Nenhum, um grupo só, que fecha, com o Abrir tudo (sem o Agrupar por, a lista solta)
    if (!gs) return buscaOpcoes(q).length > 1 ? grupoHtml("busca-fechados", "-", itens ? "Itens" : "Resultados", itens ? "package" : "search",
      shown.every((i) => isCons(i.room)) ? plural(shown.length, "consumível", "consumíveis") : html`${plural(shown.length, "item", "itens")}<b>${moneyR(shown.reduce((t, i) => t + vl(i), 0))}</b>`, linhasHtml(shown, row, fechados.has("-")), "busca-g") : linhasHtml(shown, row);
    return pedacos(gs.map((g) => grupoHtml("busca-fechados", g.k, g.nome, g.icone,
      g.its.every((i) => isCons(i.room)) ? plural(g.its.length, "consumível", "consumíveis") : html`${plural(g.its.length, "item", "itens")}<b>${moneyR(g.its.reduce((t, i) => t + vl(i), 0))}</b>`,
      linhasHtml(g.its, row, fechados.has(g.k)), "busca-g", g.cor)));
  };
  if (!SEL) {
    // A contagem e a soma à esquerda, o Selecionar à direita, como nos outros apps: o Abrir tudo e o Fechar tudo dos grupos ficam ao lado do
    // Procurar, no alto (saíram da linha da contagem)
    return html`<div class="ssum"><span class="ssum-n">${plural(list.length, "item", "itens")}${soCons ? "" : html` · <b>${moneyR(sum)}</b>`}</span>${pickable.length ? html`<button type="button" class="sel-go" data-act="sel-start">${ic("checks", "sm")}Selecionar</button>` : ""}</div>
      ${lista((it) => itemRow(it, { toks, acoes: itens, editar: true }))}`;
  }
  const n = SEL.size, all = n > 0 && n === podem.filter((i) => isCons(i.room) === lado).length, marca = new Set(pickable);
  const selSum = pickable.reduce((s, i) => s + (SEL.has(i.id) ? vl(i) : 0), 0);
  return html`<div class="ssum sel"><button type="button" class="btn ghost icon sm" data-act="sel-end" aria-label="Cancelar seleção">${ic("close")}</button>
        <span class="sel-n">${n ? plural(n, "selecionado", "selecionados") : "Selecionar"}</span>${n && !lado ? html`<b>${moneyR(selSum)}</b>` : ""}
        <button type="button" class="btn ghost sm" data-act="sel-all">${ic("checks", "sm")}${all ? "Nenhum" : "Todos"}</button></div>
      ${lista((it) => itemRow(it, { toks, pick: marca.has(it) ? !!SEL && SEL.has(it.id) : "off" }))}
      ${lado ? selBarra(n, plural(n, "consumível", "consumíveis")) : selBarra(n, plural(n, "item", "itens"), "sel-venda", "tag", "Pôr à venda")}`;
}
// Buscar › Selecionar: marcar vários itens e alterar de uma vez o cômodo, a categoria e a zona (com Desfazer), como no
// ResolvIA. A seleção vale só para o que está na lista (mudou o filtro, sai o que sumiu); o Voltar do celular sai.
export let SEL = null, SEL_TELA = "", SEL_ROOM = "";
export function setSEL_ROOM(v) { return (SEL_ROOM = v); }
export function setSEL_TELA(v) { return (SEL_TELA = v); }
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
  const ordVal = $("#view .ordenar .agrupar-val");
  if (ordVal) ordVal.textContent = `· ${ordNome(ord)}`;
}
