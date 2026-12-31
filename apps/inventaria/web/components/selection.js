/* Selecionar vários e mudar de uma vez. */
import { API, loadData } from "../api/server.js";
import { CCATS, durNum, durText } from "../core/constants.js";
import { refreshAll, renderView } from "../core/render.js";
import { base } from "../core/router.js";
import { houseNumber, D, assetsGroup, consRoomOn, isSearch, warOn, isArea, isAssets, isCons, tagOf, usedIds, zonesOf, zonesOn } from "../core/state.js";
import { chipRoom, catColor, catPoint } from "../helpers/colors.js";
import { $, $$, ic, int, money, plural, src } from "../helpers/format.js";
import { WARRANTIES } from "../screens/item-shopping.js";
import { zonesHtml } from "../screens/room.js";
import { SEL, SEL_ROOM, SEL_SCREEN, homeCats, resultsHtml, setSEL, setSELROOM, setSELSCREEN } from "../screens/search.js";
import { selEditSale } from "../screens/sold.js";
import { clearBusy, draw, html, markBusy, chunks, renderInto } from "../shared/lit.js";
import { calendarCal, inMonths } from "./calendar.js";
import { openDialog, requestClose } from "./dialog.js";
import { warBr, stack } from "./fields.js";
import { dlgT, oti } from "./item-row.js";
import { KEEP, OTHER, applyBatch, shortcutOrNumber, batchChip, keepChip, batchDialog } from "./save-items.js";
import { fail, toast } from "./toast.js";
import { finalizeThen } from "./viewer.js";
import { keptFor } from "../shared/number-field.js";
import { NAME } from "../shared/text-sizes.js";

export function selRender() {
  if (base.name === "room") { const z = $("#zones"); if (z) draw(zonesHtml(base.id), z); return; }
  if (base.name === "cons" || base.name === "bens" || base.name === "vendas") { renderView(false); return; } // O Selecionar dos Consumíveis; E dos Bens; E de Vendas
  const el = $("#results");
  if (el && isSearch(base.name)) draw(resultsHtml(base.q, base.name === "itens"), el);
}
export function selStart(first = null) {
  setSEL(new Set(first ? [first] : []));
  setSELSCREEN(base.name);
  setSELROOM(base.name === "room" ? base.id : "");
  try { history.pushState({ ...(history.state || {}), invSel: 1 }, ""); } catch { /* sem histórico */ }
  selRender();
}
// segurar o dedo num item do Buscar começa o Selecionar com ele marcado, como no ResolvIA (no celular, segurar é o
// contextmenu; o menu do link não abre)
document.addEventListener("contextmenu", (e) => {
  if (!isSearch(base.name) && base.name !== "cons" && base.name !== "bens" && base.name !== "vendas" && base.name !== "room") return;
  const row = e.target.closest && e.target.closest("#results .irow, #view .mscreen.cons .irow, #view .mscreen.bens .irow, #view .mscreen.vendas .irow, #zones .irow");
  if (!row) return;
  const id = row.dataset.id || decodeURIComponent((row.getAttribute("href") || "").split("/").pop());
  const it = D.itemById.get(id);
  if (!it || (isArea(it.room) && !isCons(it.room) && base.name !== "bens" && base.name !== "vendas")) return; // os bens, só na tela deles (e em Vendas, os à venda)
  e.preventDefault();
  try { navigator.vibrate && navigator.vibrate(12); } catch { /* sem vibração */ }
  if (!SEL) selStart(id); // já selecionando, o toque marca e desmarca
});
// Os marcados que dá para juntar: dois ou mais do mesmo tipo (da casa, bens ou consumíveis)
export function mergeables() {
  const its = SEL && SEL.size >= 2 ? [...SEL].map((id) => D.itemById.get(id)).filter(Boolean) : [];
  const kind = (i) => (isCons(i.room) ? "c" : isAssets(i.room) ? "b" : "");
  return its.length >= 2 && its.every((i) => kind(i) === kind(its[0])) ? its : [];
}
// a barra do Selecionar, a mesma nas cinco telas: o botão da tela (Pôr à venda, Arquivar), o Juntar, só quando dá, e o Alterar
export function selBar(n, name, act = "", iconName = "", txt = "") {
  const bts = [act ? html`<button type="button" class="btn" data-act="${act}" ?disabled=${!n}>${ic(iconName)}${txt}</button>` : "",
    mergeables().length ? html`<button type="button" class="btn" data-act="sel-juntar">${ic("merge")}Juntar</button>` : ""].filter(Boolean);
  return html`<div class="selbar${["", " two-cols", " three-cols"][bts.length]}">${bts}<button type="button" class="btn primary" data-act="sel-change" ?disabled=${!n}>${ic("edit")}${n ? `Alterar ${name}` : "Alterar"}</button></div>`;
}
export function selEnd() {
  if (history.state && history.state.invSel) { history.back(); return; } // o popstate abaixo sai
  setSEL(null); selRender();
}
window.addEventListener("popstate", () => { if (SEL && !(history.state && history.state.invSel) && !stack.length) { setSEL(null); selRender(); } });
// os marcados desta tela (os que saíram da lista desmarcam), ou null fora do Selecionar
export function screenSel(screen, itemList, livingRoom = null) {
  if (!SEL || SEL_SCREEN !== screen || (livingRoom && SEL_ROOM !== livingRoom)) return null;
  const ok = new Set(itemList.map((i) => i.id));
  for (const id of [...SEL]) if (!ok.has(id)) SEL.delete(id);
  return SEL;
}
// a linha da contagem: quantos há e o Selecionar; no Selecionar, quantos marcados e o Todos (todos: já estão todos)
export const accountRow = (sel, allItems, account, can = true) => (sel
  ? html`<div class="ssum sel"><button type="button" class="btn ghost icon sm" data-act="sel-end" aria-label="Cancelar seleção">${ic("close")}</button>
        <span class="sel-n">${sel.size ? plural(sel.size, "selecionado", "selecionados") : "Selecionar"}</span>
        <button type="button" class="btn ghost sm" data-act="sel-all">${ic("checks", "sm")}${sel.size && allItems ? "Nenhum" : "Todos"}</button></div>`
  : html`<div class="ssum">${account}${can ? html`<button type="button" class="sel-go" data-act="sel-start">${ic("checks", "sm")}Selecionar</button>` : ""}</div>`);
// Alterar N itens: cada campo começa em Manter (nada muda até escolher outra coisa), como no ResolvIA; dá para mudar o
// cômodo, a categoria e a zona juntos. Em outro cômodo, o item ganha um código novo e fica sem zona (ou na zona escolhida).
export function selEdit() {
  const allItems = [...SEL].map((id) => D.itemById.get(id)).filter(Boolean);
  if (SEL_SCREEN === "vendas") return allItems.length ? selEditSale(allItems) : undefined;
  if (allItems.length && allItems.every((i) => isCons(i.room))) return selEditConsumables(allItems);
  if (allItems.length && allItems.every((i) => isAssets(i.room))) return selEditAssets(allItems);
  const its = allItems.filter((i) => i && !isArea(i.room));
  if (!its.length) return;
  const n = plural(its.length, "item", "itens"), zOn = zonesOn();
  const zoneChips = (rid) => {
    const zl = (rid ? zonesOf(rid) : [...new Set(its.flatMap((i) => zonesOf(i.room)))]).sort((a, b) => a.localeCompare(b, "pt-BR"));
    return chunks([keepChip("bk-zone"), batchChip("bk-zone", "", "Sem zona", false, "close"), zl.map((z) => batchChip("bk-zone", z, z, false, "pin")), batchChip("bk-zone", OTHER, "Outra", false, "edit")]);
  };
  const batch = batchDialog(n, html`
          <div class="field" data-f="room"><span class="lbl" id="bk-l-room">Cômodo</span>
            <div class="chips columns" role="radiogroup" aria-labelledby="bk-l-room">${keepChip("bk-room")}${D.rooms.map((r) => chipRoom(batchChip, "bk-room", r))}</div>
            <p class="help" id="bk-help" hidden>Em outro cômodo, o item ganha um código novo${zOn ? " e fica sem zona, se não escolher uma" : ""}.</p></div>
          <div class="field" data-f="cat"><span class="lbl" id="bk-l-cat">Categoria</span>
            <div class="chips columns" role="radiogroup" aria-labelledby="bk-l-cat">${keepChip("bk-cat")}${homeCats(...its.map((i) => i.cat)).map(([k, v]) => batchChip("bk-cat", k, chunks([catPoint(k), v]), false, "", { cor: catColor(k) }))}</div></div>
          ${zOn ? html`<div class="field" data-f="zone"><span class="lbl" id="bk-l-zone">Zona</span>
            <div class="chips columns" id="bk-zones" role="radiogroup" aria-labelledby="bk-l-zone" ${renderInto(zoneChips(""))}></div>
            <input id="bk-zone-new" class="input" placeholder="Nome da zona" maxlength="${NAME}" autocomplete="off" aria-label="Nome da zona" hidden></div>` : ""}
          <div class="field" data-f="venda"><span class="lbl" id="bk-l-sale">À venda</span>
            <div class="chips columns" role="radiogroup" aria-labelledby="bk-l-sale">${keepChip("bk-venda")}${batchChip("bk-venda", "sim", "Sim", false, "tag")}${batchChip("bk-venda", "nao", "Não", false, "close")}</div></div>`), { dlg, ok, val } = batch;
  const zoneOf = () => { const z = zOn ? val("bk-zone") : KEEP; return z === OTHER ? $("#bk-zone-new", dlg).value.trim() : z; };
  const sync = () => {
    const room = val("bk-room"), z = zOn ? val("bk-zone") : KEEP;
    $("#bk-help", dlg).hidden = room === KEEP;
    if (zOn) $("#bk-zone-new", dlg).hidden = z !== OTHER;
    ok.disabled = (room === KEEP && val("bk-cat") === KEEP && z === KEEP && val("bk-venda") === KEEP) || (z === OTHER && !zoneOf());
  };
  dlg.addEventListener("change", (e) => {
    if (zOn && e.target.name === "bk-room") draw(zoneChips(e.target.value === KEEP ? "" : e.target.value), $("#bk-zones", dlg)); // as zonas do cômodo novo
    if (e.target.value === OTHER) setTimeout(() => $("#bk-zone-new", dlg).focus(), 0);
    sync();
  });
  dlg.addEventListener("input", sync);
  applyBatch(batch, its, {
    muda(i) {
      const c = {}, room = val("bk-room"), cat = val("bk-cat"), zone = zoneOf(), sale = val("bk-venda");
      if (room !== KEEP && room !== i.room) { c.room = room; c.zone = zone !== KEEP ? zone : ""; }
      else if (zone !== KEEP && zone !== (i.zone || "")) c.zone = zone;
      if (cat !== KEEP && cat !== i.cat) c.cat = cat;
      if (sale !== KEEP && (sale === "sim") !== !!i.sale) c.sale = sale === "sim"; // Pôr ou tirar da venda
      return c;
    },
    antes: (i, t) => ({ room: i.room, seq: i.seq, zone: i.zone || "", cat: i.cat, ...("sale" in t ? { sale: i.sale || false } : {}) }),
    aviso: (n) => plural(n, "item alterado", "itens alterados"),
  });
}

// Juntar N itens, os cadastrados mais de uma vez: a pessoa diz qual fica (o mais completo já vem marcado) e a janela mostra o que vem dos outros. O
// servidor junta tudo (merge_rules.py) e guarda o que o Desfazer precisa; os outros vão para os Apagados. A Quantidade: Somar (duas cadeiras iguais) ou É
// o mesmo item (cadastrado duas vezes: a quantidade e o valor do que fica)
export async function openMerge(its, bt) {
  const cons = isCons(its[0].room), two = its.length === 2;
  const title = `Juntar ${plural(its.length, ...(cons ? ["consumível", "consumíveis"] : isAssets(its[0].room) ? ["bem", "bens"] : ["item", "itens"]))}`;
  markBusy(bt, html`<span class="spin"></span>Juntar`);
  let p;
  try { p = await API.get(`api/items/juntar?ids=${its.map((i) => encodeURIComponent(i.id)).join(",")}`); }
  catch (e) { fail(e); return; }
  finally { clearBusy(bt); }
  if (!SEL || its.some((i) => !SEL.has(i.id))) return; // saiu do Selecionar enquanto a conta vinha
  let stays = p.fica, total = true;
  const nf = (i) => (i.photos || []).length;
  const summary = (i) => [tagOf(i), isArea(i.room) ? "" : (D.roomById.get(i.room) || {}).name, cons ? durText(i.dur) : "", nf(i) ? plural(nf(i), "foto", "fotos") : ""].filter(Boolean).join(" · ");
  const entry = openDialog({
    cls: "modal narrow short", label: title,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("merge", title)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><div class="form">
          <div class="field" data-f="jt"><span class="lbl" id="jt-l">${oti("check")}Qual fica?</span>
            <div class="pick-grid jt" role="radiogroup" aria-labelledby="jt-l">${its.map((i) => html`<button type="button" class="pk" role="radio" data-jt="${i.id}">
              ${nf(i) ? html`<img class="thumb" src="${src(i.photos[0])}" alt="" decoding="async" width="48" height="48">` : html`<span class="thumb">${ic("tag")}</span>`}
              <span class="jt-t"><b>${i.name}</b><span>${summary(i)}</span></span></button>`)}</div></div>
          ${cons ? "" : html`<div class="field" data-f="jq"><span class="lbl" id="jq-l">${oti("layers")}Quantidade</span>
            <div class="pick-grid jq" role="radiogroup" aria-labelledby="jq-l"><button type="button" class="pk" role="radio" data-jq="soma">${ic("plus", "sm")}Somar</button>
              <button type="button" class="pk" role="radio" data-jq="mesmo">${ic("tag", "sm")}É o mesmo item</button></div></div>`}
          <div class="jt-r" data-slot="jt" aria-live="polite"></div>
        </div></div>
        <div class="dlg-f"><button type="button" class="btn primary" data-ok>${ic("merge")}Juntar</button></div></div>`,
  });
  const dlg = entry.dlg, ok = $("[data-ok]", dlg);
  const paint = () => {
    const brand = (b, on) => { b.classList.toggle("on", on); b.setAttribute("aria-checked", String(on)); };
    $$("[data-jt]", dlg).forEach((b) => brand(b, b.dataset.jt === stays));
    $$("[data-jq]", dlg).forEach((b) => brand(b, (b.dataset.jq === "soma") === total));
    $('[data-f="jt"]', dlg).dataset.valFixo = its.find((i) => i.id === stays).name;
    const o = p.opcoes[stays], account = total ? o : o.mesmo, row = (t, v) => (v ? html`<li><span class="sale-price-n">${t}</span><span class="sale-price-v">${v}</span></li>` : "");
    const rows = chunks([row(two ? "Vem do outro" : "Vem dos outros", o.vem), row("Quantidade", account.qtd), row("Valor total", account.valor ? money(account.valor) : "")]);
    draw(html`${rows ? html`<ul class="sale-price-list">${rows}</ul>` : ""}
        <p class="help">${two ? "O outro vai" : "Os outros vão"} para Configurações › Dados › Apagados, ${keptFor(houseNumber("apagados_dias"))}.</p>`, $('[data-slot="jt"]', dlg));
  };
  paint();
  const go = async () => {
    if (ok.disabled) return;
    markBusy(ok, html`<span class="spin"></span>Juntando`);
    try {
      const r = await API.post("api/items/juntar", { fica: stays, ids: its.map((i) => i.id), mesmo: !total });
      if (SEL) setSEL(new Set()); // feita a mudança, os itens ficam desmarcados (como no Alterar)
      await loadData();
      finalizeThen(entry, () => {
        refreshAll();
        toast(`Juntados em ${r.item.name}`, { action: "Desfazer", onAction: async () => {
          try { await API.post("api/items/juntar/desfazer", { codigo: r.codigo }); await loadData(); refreshAll(); } catch (er) { fail(er); }
        } });
      });
    } catch (e) { fail(e); clearBusy(ok); }
  };
  dlg.addEventListener("click", (e) => {
    const b = e.target.closest("[data-jt]"), q = e.target.closest("[data-jq]");
    if (b) { stays = b.dataset.jt; paint(); }
    else if (q) { total = q.dataset.jq === "soma"; paint(); }
    else if (e.target.closest("[data-x]")) requestClose(entry);
    else if (e.target.closest("[data-ok]")) go();
  });
}

// Alterar N bens: o Tipo (Imóvel, Veículo, Outro: a categoria, como no cadastro do bem; um Outro continua com a categoria dele) e, com a Garantia
// ligada, a Garantia até (Sem garantia, Em 1 ano, Em 2 anos, a partir de hoje, ou a Outra data, que abre o mês, como no cadastro); cada campo começa
// em Manter, com o Desfazer
function selEditAssets(its) {
  const n = plural(its.length, "bem", "bens"), war = warOn();
  const KINDS = [["imoveis", "Imóvel", "home"], ["veiculos", "Veículo", "car"], ["outro", "Outro", "gem"]];
  const batch = batchDialog(n, html`
          <div class="field" data-f="tipo"><span class="lbl" id="bk-l-kind">Tipo</span>
            <div class="chips grid" role="radiogroup" aria-labelledby="bk-l-kind">${keepChip("bk-tipo")}${KINDS.map(([k, t, i]) => batchChip("bk-tipo", k, html`${ic(i, "sm")}<span>${t}</span>`))}</div></div>
          ${war ? html`<div class="field" data-f="gar"><span class="lbl" id="bk-l-warranty">Garantia até</span>
            <div class="chips grid" role="radiogroup" aria-labelledby="bk-l-warranty">${keepChip("bk-gar")}${WARRANTIES.map(([v, t, i]) => batchChip("bk-gar", v, html`${ic(i, "sm")}<span ?data-gar-l=${v === "outra"}>${t}</span>`))}</div>
            <div data-gar-cal hidden></div></div>` : ""}`), { dlg, ok, val } = batch;
  let another = ""; // a Outra data escolhida no mês (AAAA-MM-DD)
  const warVal = () => { const g = val("bk-gar"); return g === KEEP ? KEEP : g === "outra" ? another : g ? inMonths(+g) : ""; };
  const sync = () => { ok.disabled = (val("bk-tipo") === KEEP && val("bk-gar") === KEEP) || (val("bk-gar") === "outra" && !another); };
  const cal = war ? calendarCal($("[data-gar-cal]", dlg), { aoEscolher: (d) => { another = d; $("[data-gar-l]", dlg).textContent = warBr(d); sync(); } }) : null;
  dlg.addEventListener("change", (e) => {
    if (e.target.name === "bk-gar" && cal) { if (e.target.value === "outra") cal.abrir(); else cal.fechar(); }
    sync();
  });
  applyBatch(batch, its, {
    muda(i) {
      const c = {}, kind = val("bk-tipo"), g = warVal();
      if (kind !== KEEP) { const newItem = kind === "outro" ? (assetsGroup(i) ? "outros" : i.cat) : kind; if (newItem !== i.cat) c.cat = newItem; }
      if (g !== KEEP && g !== (i.warranty || "")) c.warranty = g;
      return c;
    },
    antes: (i, t) => ({ ...("cat" in t ? { cat: i.cat } : {}), ...("warranty" in t ? { warranty: i.warranty || "" } : {}) }),
    aviso: (n) => plural(n, "bem alterado", "bens alterados"),
  });
}

// Alterar N consumíveis: a categoria (as dos consumíveis) e, com Consumíveis por cômodo ligado, o cômodo onde são usados; cada campo começa em
// Manter, com o Desfazer, como nos itens da casa: a Duração estimada, dias a mais ou a menos na de cada um (o durMais do POST api/items/bulk: o Dura
// até anda junto), pelos atalhos ou pelo número escrito
const BATCH_DAYS = [-30, -15, -7, 7, 15, 30];
const daysOf = (t) => {
  const m = /^\s*([+\-−–]?)\s*(\d{1,4})\s*$/.exec(String(t || ""));
  const n = m ? +m[2] * (m[1] && m[1] !== "+" ? -1 : 1) : 0;
  return n && n >= -3650 && n <= 3650 ? n : null;
};
const daysLabel = (n) => `${Math.abs(n)} dias`; // O sinal é o ícone
function selEditConsumables(its) {
  const n = plural(its.length, "consumível", "consumíveis"), byRoom = consRoomOn();
  const noDur = its.filter((i) => !durNum(i.dur)).length;
  const batch = batchDialog(n, html`
          <div class="field" data-f="cat"><span class="lbl" id="bk-l-cat">Categoria</span>
            <div class="chips columns" role="radiogroup" aria-labelledby="bk-l-cat">${keepChip("bk-cat")}${CCATS.map(([k, v]) => batchChip("bk-cat", k, chunks([catPoint(k), v]), false, "", { cor: catColor(k) }))}</div></div>
          ${byRoom ? html`<div class="field" data-f="usado"><span class="lbl" id="bk-l-used">Cômodo onde é usado</span>
            <div class="chips columns" role="radiogroup" aria-labelledby="bk-l-used">${keepChip("bk-usado")}${batchChip("bk-usado", "", "Nenhum", false, "close")}${D.rooms.map((r) => chipRoom(batchChip, "bk-usado", r))}</div></div>` : ""}
          ${noDur < its.length ? html`<div class="field" data-f="dur"><span class="lbl" id="bk-l-dur">Duração estimada</span>
            <p class="help">Soma ou tira dias da duração de cada um. A data em que acaba muda junto.${noDur ? ` ${noDur === 1 ? "Um sem duração fica como está." : `${int(noDur)} sem duração ficam como estão.`}` : ""}</p>
            <div class="chips instructions" role="radiogroup" aria-labelledby="bk-l-dur">${keepChip("bk-dur")}${BATCH_DAYS.map((d) => batchChip("bk-dur", d, daysLabel(d), false, d > 0 ? "plus" : "minus", { fala: `${daysLabel(d)} a ${d > 0 ? "mais" : "menos"}` }))}</div>
            <div class="sale-price-other"><input id="bk-dur-n" class="input" name="dur" inputmode="text" placeholder="Outro: -10 ou 10" autocomplete="off" aria-label="Outro número de dias"><span aria-hidden="true">dias</span></div></div>` : ""}`), { dlg, ok, val } = batch;
  const other = $("#bk-dur-n", dlg);
  const sync = () => {
    const d = days();
    if (other) { if (d === null) other.setAttribute("aria-invalid", "true"); else other.removeAttribute("aria-invalid"); }
    ok.disabled = d === null || (val("bk-cat") === KEEP && val("bk-usado") === KEEP && d === KEEP);
  };
  const days = shortcutOrNumber(batch, "bk-dur", other, daysOf, sync);
  applyBatch(batch, its, {
    muda(i) {
      const c = {}, cat = val("bk-cat"), used = val("bk-usado"), d = days();
      if (cat !== KEEP && cat !== i.cat) c.cat = cat;
      if (used !== KEEP && usedIds(i).join("|") !== used) c.usedIn = used ? [used] : [];
      if (d !== KEEP && durNum(i.dur) && Math.min(3650, Math.max(1, durNum(i.dur) + d)) !== durNum(i.dur)) c.durMais = d;
      return c;
    },
    // o Desfazer volta a duração e o dia de onde ela conta ("" num de antes: conta do cadastro)
    antes: (i, t) => ({ cat: i.cat, usedIn: usedIds(i), ...("durMais" in t ? { dur: durNum(i.dur), durAt: i.durAt || "" } : {}) }),
    aviso: (n) => plural(n, "consumível alterado", "consumíveis alterados"),
  });
}
