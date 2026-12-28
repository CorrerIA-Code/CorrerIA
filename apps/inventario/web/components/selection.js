/* Selecionar vários e mudar de uma vez. */
import { API, loadData } from "../api/server.js";
import { CCATS, durNum, durText } from "../core/constants.js";
import { refreshAll, renderView } from "../core/render.js";
import { base } from "../core/router.js";
import { D, bensGroup, consComodoOn, eBusca, garOn, isArea, isBens, isCons, tagOf, usadoIds, zonesOf, zonesOn } from "../core/state.js";
import { $, $$, chipRoom, corCat, esc, ic, int, money, plural, pontoCat, src } from "../helpers/format.js";
import { GARANTIAS } from "../screens/item-shopping.js";
import { zonesHtml } from "../screens/room.js";
import { SEL, SEL_ROOM, SEL_TELA, catsCasa, resultsHtml, setSEL, setSEL_ROOM, setSEL_TELA } from "../screens/search.js";
import { selEditVenda } from "../screens/sold.js";
import { calendario, emMeses } from "./calendar.js";
import { openDialog, requestClose } from "./dialog.js";
import { garBr, stack } from "./fields.js";
import { dlgT, oti } from "./item-row.js";
import { KEEP, OTHER, aplicaLote, atalhoOuNumero, chipLote, chipManter, janelaLote } from "./save-items.js";
import { fail, toast } from "./toast.js";
import { finalizeThen } from "./viewer.js";

export function selRender() {
  if (base.name === "room") { const z = $("#zones"); if (z) z.innerHTML = zonesHtml(base.id); return; }
  if (base.name === "cons" || base.name === "bens" || base.name === "vendas") { renderView(false); return; } // O Selecionar dos Consumíveis; E dos Bens; E de Vendas
  const el = $("#results");
  if (el && eBusca(base.name)) el.innerHTML = resultsHtml(base.q, base.name === "itens");
}
export function selStart(first = null) {
  setSEL(new Set(first ? [first] : []));
  setSEL_TELA(base.name);
  setSEL_ROOM(base.name === "room" ? base.id : "");
  try { history.pushState({ ...(history.state || {}), invSel: 1 }, ""); } catch { /* sem histórico */ }
  selRender();
}
// segurar o dedo num item do Buscar começa o Selecionar com ele marcado, como no ResolvIA (no celular, segurar é o
// contextmenu; o menu do link não abre)
document.addEventListener("contextmenu", (e) => {
  if (!eBusca(base.name) && base.name !== "cons" && base.name !== "bens" && base.name !== "vendas" && base.name !== "room") return;
  const row = e.target.closest && e.target.closest("#results .irow, #view .mscreen.cons .irow, #view .mscreen.bens .irow, #view .mscreen.vendas .irow, #zones .irow");
  if (!row) return;
  const id = row.dataset.id || decodeURIComponent((row.getAttribute("href") || "").split("/").pop());
  const it = D.itemById.get(id);
  if (!it || (isArea(it.room) && !isCons(it.room) && base.name !== "bens" && base.name !== "vendas")) return; // os bens, só na tela deles (e em Vendas, os à venda)
  e.preventDefault();
  try { navigator.vibrate && navigator.vibrate(12); } catch { /* sem vibração */ }
  if (!SEL) selStart(id); // já selecionando, o toque marca e desmarca
});
// Os marcados que dá para juntar: de 2 a 6 do mesmo tipo (da casa, bens ou consumíveis)
const JUNTA_MAX = 6;
export function juntaveis() {
  const its = SEL && SEL.size >= 2 && SEL.size <= JUNTA_MAX ? [...SEL].map((id) => D.itemById.get(id)).filter(Boolean) : [];
  const tipo = (i) => (isCons(i.room) ? "c" : isBens(i.room) ? "b" : "");
  return its.length >= 2 && its.every((i) => tipo(i) === tipo(its[0])) ? its : [];
}
// a barra do Selecionar, a mesma nas cinco telas: o botão da tela (Pôr à venda, Arquivar), o Juntar, só quando dá, e o Alterar
export function selBarra(n, nome, act = "", icone = "", txt = "") {
  const bts = [act ? `<button type="button" class="btn" data-act="${act}"${n ? "" : " disabled"}>${ic(icone)}${txt}</button>` : "",
    juntaveis().length ? `<button type="button" class="btn" data-act="sel-juntar">${ic("merge")}Juntar</button>` : ""].filter(Boolean);
  return `<div class="selbar${["", " dois", " tres"][bts.length]}">${bts.join("")}<button type="button" class="btn primary" data-act="sel-change"${n ? "" : " disabled"}>${ic("edit")}${n ? `Alterar ${nome}` : "Alterar"}</button></div>`;
}
export function selEnd() {
  if (history.state && history.state.invSel) { history.back(); return; } // o popstate abaixo sai
  setSEL(null); selRender();
}
window.addEventListener("popstate", () => { if (SEL && !(history.state && history.state.invSel) && !stack.length) { setSEL(null); selRender(); } });
// os marcados desta tela (os que saíram da lista desmarcam), ou null fora do Selecionar
export function selDaTela(tela, lista, sala = null) {
  if (!SEL || SEL_TELA !== tela || (sala && SEL_ROOM !== sala)) return null;
  const ok = new Set(lista.map((i) => i.id));
  for (const id of [...SEL]) if (!ok.has(id)) SEL.delete(id);
  return SEL;
}
// a linha da contagem: quantos há e o Selecionar; no Selecionar, quantos marcados e o Todos (todos: já estão todos)
export const linhaConta = (sel, todos, conta, pode = true) => (sel
  ? `<div class="ssum sel"><button type="button" class="btn ghost icon sm" data-act="sel-end" aria-label="Cancelar seleção">${ic("close")}</button>
        <span class="sel-n">${sel.size ? plural(sel.size, "selecionado", "selecionados") : "Selecionar"}</span>
        <button type="button" class="btn ghost sm" data-act="sel-all">${ic("checks", "sm")}${sel.size && todos ? "Nenhum" : "Todos"}</button></div>`
  : `<div class="ssum">${conta}${pode ? `<button type="button" class="sel-go" data-act="sel-start">${ic("checks", "sm")}Selecionar</button>` : ""}</div>`);
// Alterar N itens: cada campo começa em Manter (nada muda até escolher outra coisa), como no ResolvIA; dá para mudar o
// cômodo, a categoria e a zona juntos. Em outro cômodo, o item ganha um código novo e fica sem zona (ou na zona escolhida).
export function selEdit() {
  const todos = [...SEL].map((id) => D.itemById.get(id)).filter(Boolean);
  if (SEL_TELA === "vendas") return todos.length ? selEditVenda(todos) : undefined;
  if (todos.length && todos.every((i) => isCons(i.room))) return selEditCons(todos);
  if (todos.length && todos.every((i) => isBens(i.room))) return selEditBens(todos);
  const its = todos.filter((i) => i && !isArea(i.room));
  if (!its.length) return;
  const n = plural(its.length, "item", "itens"), zOn = zonesOn();
  const zoneChips = (rid) => {
    const zl = (rid ? zonesOf(rid) : [...new Set(its.flatMap((i) => zonesOf(i.room)))]).sort((a, b) => a.localeCompare(b, "pt-BR"));
    return chipManter("bk-zone") + chipLote("bk-zone", "", "Sem zona", false, "close") + zl.map((z) => chipLote("bk-zone", z, esc(z), false, "pin")).join("") + chipLote("bk-zone", OTHER, "Outra", false, "edit");
  };
  const lote = janelaLote(n, `
          <div class="field" data-f="room"><span class="lbl" id="bk-l-room">Cômodo</span>
            <div class="chips colunas" role="radiogroup" aria-labelledby="bk-l-room">${chipManter("bk-room")}${D.rooms.map((r) => chipRoom(chipLote, "bk-room", r)).join("")}</div>
            <p class="help" id="bk-help" hidden>Em outro cômodo, o item ganha um código novo${zOn ? " e fica sem zona, se não escolher uma" : ""}.</p></div>
          <div class="field" data-f="cat"><span class="lbl" id="bk-l-cat">Categoria</span>
            <div class="chips colunas" role="radiogroup" aria-labelledby="bk-l-cat">${chipManter("bk-cat")}${catsCasa(...its.map((i) => i.cat)).map(([k, v]) => chipLote("bk-cat", k, pontoCat(k) + esc(v)).replace('<label class="chip">', `<label class="chip pk-acc" data-accent="${esc(corCat(k))}">`)).join("")}</div></div>
          ${zOn ? `<div class="field" data-f="zone"><span class="lbl" id="bk-l-zone">Zona</span>
            <div class="chips colunas" id="bk-zones" role="radiogroup" aria-labelledby="bk-l-zone">${zoneChips("")}</div>
            <input id="bk-zone-new" class="input" placeholder="Nome da zona" maxlength="120" autocomplete="off" aria-label="Nome da zona" hidden></div>` : ""}
          <div class="field" data-f="venda"><span class="lbl" id="bk-l-venda">À venda</span>
            <div class="chips colunas" role="radiogroup" aria-labelledby="bk-l-venda">${chipManter("bk-venda")}${chipLote("bk-venda", "sim", "Sim", false, "tag")}${chipLote("bk-venda", "nao", "Não", false, "close")}</div></div>`), { dlg, ok, val } = lote;
  const zoneOf = () => { const z = zOn ? val("bk-zone") : KEEP; return z === OTHER ? $("#bk-zone-new", dlg).value.trim() : z; };
  const sync = () => {
    const room = val("bk-room"), z = zOn ? val("bk-zone") : KEEP;
    $("#bk-help", dlg).hidden = room === KEEP;
    if (zOn) $("#bk-zone-new", dlg).hidden = z !== OTHER;
    ok.disabled = (room === KEEP && val("bk-cat") === KEEP && z === KEEP && val("bk-venda") === KEEP) || (z === OTHER && !zoneOf());
  };
  dlg.addEventListener("change", (e) => {
    if (zOn && e.target.name === "bk-room") $("#bk-zones", dlg).innerHTML = zoneChips(e.target.value === KEEP ? "" : e.target.value); // as zonas do cômodo novo
    if (e.target.value === OTHER) setTimeout(() => $("#bk-zone-new", dlg).focus(), 0);
    sync();
  });
  dlg.addEventListener("input", sync);
  aplicaLote(lote, its, {
    muda(i) {
      const c = {}, room = val("bk-room"), cat = val("bk-cat"), zone = zoneOf(), venda = val("bk-venda");
      if (room !== KEEP && room !== i.room) { c.room = room; c.zone = zone !== KEEP ? zone : ""; }
      else if (zone !== KEEP && zone !== (i.zone || "")) c.zone = zone;
      if (cat !== KEEP && cat !== i.cat) c.cat = cat;
      if (venda !== KEEP && (venda === "sim") !== !!i.sale) c.sale = venda === "sim"; // Pôr ou tirar da venda
      return c;
    },
    antes: (i, t) => ({ room: i.room, seq: i.seq, zone: i.zone || "", cat: i.cat, ...("sale" in t ? { sale: i.sale || false } : {}) }),
    aviso: (n) => plural(n, "item alterado", "itens alterados"),
  });
}

// Juntar N itens, os cadastrados mais de uma vez: a pessoa diz qual fica (o mais completo já vem marcado) e a janela mostra o que vem dos outros. O
// servidor junta tudo (juntar.py) e guarda o que o Desfazer precisa; os outros vão para os Apagados. A Quantidade: Somar (duas cadeiras iguais) ou É
// o mesmo item (cadastrado duas vezes: a quantidade e o valor do que fica)
export async function openJuntar(its, bt) {
  const cons = isCons(its[0].room), dois = its.length === 2;
  const titulo = `Juntar ${plural(its.length, ...(cons ? ["consumível", "consumíveis"] : isBens(its[0].room) ? ["bem", "bens"] : ["item", "itens"]))}`;
  const era = bt.innerHTML;
  bt.disabled = true; bt.innerHTML = `<span class="spin"></span>Juntar`;
  let p;
  try { p = await API.get(`api/items/juntar?ids=${its.map((i) => encodeURIComponent(i.id)).join(",")}`); }
  catch (e) { fail(e); return; }
  finally { bt.disabled = false; bt.innerHTML = era; }
  if (!SEL || its.some((i) => !SEL.has(i.id))) return; // saiu do Selecionar enquanto a conta vinha
  let fica = p.fica, soma = true;
  const nf = (i) => (i.photos || []).length;
  const resumo = (i) => [tagOf(i), isArea(i.room) ? "" : (D.roomById.get(i.room) || {}).name, cons ? durText(i.dur) : "", nf(i) ? plural(nf(i), "foto", "fotos") : ""].filter(Boolean).join(" · ");
  const entry = openDialog({
    cls: "modal narrow curta", label: titulo,
    html: `<div class="dlg"><div class="dlg-h"><h2>${dlgT("merge", titulo)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><div class="form">
          <div class="field" data-f="jt"><span class="lbl" id="jt-l">${oti("check")}Qual fica?</span>
            <div class="pick-grid jt" role="radiogroup" aria-labelledby="jt-l">${its.map((i) => `<button type="button" class="pk" role="radio" data-jt="${esc(i.id)}">
              ${nf(i) ? `<img class="thumb" src="${esc(src(i.photos[0]))}" alt="" decoding="async" width="48" height="48">` : `<span class="thumb">${ic("tag")}</span>`}
              <span class="jt-t"><b>${esc(i.name)}</b><span>${esc(resumo(i))}</span></span></button>`).join("")}</div></div>
          ${cons ? "" : `<div class="field" data-f="jq"><span class="lbl" id="jq-l">${oti("layers")}Quantidade</span>
            <div class="pick-grid jq" role="radiogroup" aria-labelledby="jq-l"><button type="button" class="pk" role="radio" data-jq="soma">${ic("plus", "sm")}Somar</button>
              <button type="button" class="pk" role="radio" data-jq="mesmo">${ic("tag", "sm")}É o mesmo item</button></div></div>`}
          <div class="jt-r" data-slot="jt" aria-live="polite"></div>
        </div></div>
        <div class="dlg-f"><button type="button" class="btn primary" data-ok>${ic("merge")}Juntar</button></div></div>`,
  });
  const dlg = entry.dlg, ok = $("[data-ok]", dlg);
  const pinta = () => {
    const marca = (b, on) => { b.classList.toggle("on", on); b.setAttribute("aria-checked", String(on)); };
    $$("[data-jt]", dlg).forEach((b) => marca(b, b.dataset.jt === fica));
    $$("[data-jq]", dlg).forEach((b) => marca(b, (b.dataset.jq === "soma") === soma));
    $('[data-f="jt"]', dlg).dataset.valFixo = its.find((i) => i.id === fica).name;
    const o = p.opcoes[fica], conta = soma ? o : o.mesmo, linha = (t, v) => (v ? `<li><span class="vp-n">${t}</span><span class="vp-v">${esc(v)}</span></li>` : "");
    const linhas = linha(dois ? "Vem do outro" : "Vem dos outros", o.vem) + linha("Quantidade", conta.qtd) + linha("Valor total", conta.valor ? money(conta.valor) : "");
    $('[data-slot="jt"]', dlg).innerHTML = `${linhas ? `<ul class="vp-lista">${linhas}</ul>` : ""}
        <p class="help">${o.fora ? `${esc(o.fora)} ` : ""}${dois ? "O outro vai" : "Os outros vão"} para Configurações › Dados › Apagados, por 30 dias.</p>`;
  };
  pinta();
  const go = async () => {
    if (ok.disabled) return;
    ok.disabled = true; ok.innerHTML = `<span class="spin"></span>Juntando`;
    try {
      const r = await API.post("api/items/juntar", { fica, ids: its.map((i) => i.id), mesmo: !soma });
      if (SEL) setSEL(new Set()); // feita a mudança, os itens ficam desmarcados (como no Alterar)
      await loadData();
      finalizeThen(entry, () => {
        refreshAll();
        toast(`Juntados em ${r.item.name}`, { action: "Desfazer", onAction: async () => {
          try { await API.post("api/items/juntar/desfazer", { codigo: r.codigo }); await loadData(); refreshAll(); } catch (er) { fail(er); }
        } });
      });
    } catch (e) { fail(e); ok.disabled = false; ok.innerHTML = `${ic("merge")}Juntar`; }
  };
  dlg.addEventListener("click", (e) => {
    const b = e.target.closest("[data-jt]"), q = e.target.closest("[data-jq]");
    if (b) { fica = b.dataset.jt; pinta(); }
    else if (q) { soma = q.dataset.jq === "soma"; pinta(); }
    else if (e.target.closest("[data-x]")) requestClose(entry);
    else if (e.target.closest("[data-ok]")) go();
  });
}

// Alterar N bens: o Tipo (Imóvel, Veículo, Outro: a categoria, como no cadastro do bem; um Outro continua com a categoria dele) e, com a Garantia
// ligada, a Garantia até (Sem garantia, Em 1 ano, Em 2 anos, a partir de hoje, ou a Outra data, que abre o mês, como no cadastro); cada campo começa
// em Manter, com o Desfazer
function selEditBens(its) {
  const n = plural(its.length, "bem", "bens"), gar = garOn();
  const TIPOS = [["imoveis", "Imóvel", "home"], ["veiculos", "Veículo", "car"], ["outro", "Outro", "gem"]];
  const lote = janelaLote(n, `
          <div class="field" data-f="tipo"><span class="lbl" id="bk-l-tipo">Tipo</span>
            <div class="chips grid" role="radiogroup" aria-labelledby="bk-l-tipo">${chipManter("bk-tipo")}${TIPOS.map(([k, t, i]) => chipLote("bk-tipo", k, `${ic(i, "sm")}<span>${t}</span>`)).join("")}</div></div>
          ${gar ? `<div class="field" data-f="gar"><span class="lbl" id="bk-l-gar">Garantia até</span>
            <div class="chips grid" role="radiogroup" aria-labelledby="bk-l-gar">${chipManter("bk-gar")}${GARANTIAS.map(([v, t, i]) => chipLote("bk-gar", v, `${ic(i, "sm")}<span${v === "outra" ? " data-gar-l" : ""}>${t}</span>`)).join("")}</div>
            <div data-gar-cal hidden></div></div>` : ""}`), { dlg, ok, val } = lote;
  let outra = ""; // a Outra data escolhida no mês (AAAA-MM-DD)
  const garVal = () => { const g = val("bk-gar"); return g === KEEP ? KEEP : g === "outra" ? outra : g ? emMeses(+g) : ""; };
  const sync = () => { ok.disabled = (val("bk-tipo") === KEEP && val("bk-gar") === KEEP) || (val("bk-gar") === "outra" && !outra); };
  const cal = gar ? calendario($("[data-gar-cal]", dlg), { aoEscolher: (d) => { outra = d; $("[data-gar-l]", dlg).textContent = garBr(d); sync(); } }) : null;
  dlg.addEventListener("change", (e) => {
    if (e.target.name === "bk-gar" && cal) { if (e.target.value === "outra") cal.abrir(); else cal.fechar(); }
    sync();
  });
  aplicaLote(lote, its, {
    muda(i) {
      const c = {}, tipo = val("bk-tipo"), g = garVal();
      if (tipo !== KEEP) { const novo = tipo === "outro" ? (bensGroup(i) ? "outros" : i.cat) : tipo; if (novo !== i.cat) c.cat = novo; }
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
const DIAS_LOTE = [-30, -15, -7, 7, 15, 30];
const diasDe = (t) => {
  const m = /^\s*([+\-−–]?)\s*(\d{1,4})\s*$/.exec(String(t || ""));
  const n = m ? +m[2] * (m[1] && m[1] !== "+" ? -1 : 1) : 0;
  return n && n >= -3650 && n <= 3650 ? n : null;
};
const diasRotulo = (n) => `${Math.abs(n)} dias`; // O sinal é o ícone
function selEditCons(its) {
  const n = plural(its.length, "consumível", "consumíveis"), porComodo = consComodoOn();
  const semDur = its.filter((i) => !durNum(i.dur)).length;
  const lote = janelaLote(n, `
          <div class="field" data-f="cat"><span class="lbl" id="bk-l-cat">Categoria</span>
            <div class="chips colunas" role="radiogroup" aria-labelledby="bk-l-cat">${chipManter("bk-cat")}${CCATS.map(([k, v]) => chipLote("bk-cat", k, pontoCat(k) + esc(v)).replace('<label class="chip">', `<label class="chip pk-acc" data-accent="${esc(corCat(k))}">`)).join("")}</div></div>
          ${porComodo ? `<div class="field" data-f="usado"><span class="lbl" id="bk-l-usado">Cômodo onde é usado</span>
            <div class="chips colunas" role="radiogroup" aria-labelledby="bk-l-usado">${chipManter("bk-usado")}${chipLote("bk-usado", "", "Nenhum", false, "close")}${D.rooms.map((r) => chipRoom(chipLote, "bk-usado", r)).join("")}</div></div>` : ""}
          ${semDur < its.length ? `<div class="field" data-f="dur"><span class="lbl" id="bk-l-dur">Duração estimada</span>
            <p class="help">Soma ou tira dias da duração de cada um. A data em que acaba muda junto.${semDur ? ` ${semDur === 1 ? "Um sem duração fica como está." : `${int(semDur)} sem duração ficam como estão.`}` : ""}</p>
            <div class="chips passos" role="radiogroup" aria-labelledby="bk-l-dur">${chipManter("bk-dur")}${DIAS_LOTE.map((d) => chipLote("bk-dur", d, diasRotulo(d), false, d > 0 ? "plus" : "minus").replace("<input ", `<input aria-label="${diasRotulo(d)} a ${d > 0 ? "mais" : "menos"}" `)).join("")}</div>
            <div class="vp-outro"><input id="bk-dur-n" class="input" name="dur" inputmode="text" placeholder="Outro: -10 ou 10" autocomplete="off" aria-label="Outro número de dias"><span aria-hidden="true">dias</span></div></div>` : ""}`), { dlg, ok, val } = lote;
  const outro = $("#bk-dur-n", dlg);
  const sync = () => {
    const d = dias();
    if (outro) { if (d === null) outro.setAttribute("aria-invalid", "true"); else outro.removeAttribute("aria-invalid"); }
    ok.disabled = d === null || (val("bk-cat") === KEEP && val("bk-usado") === KEEP && d === KEEP);
  };
  const dias = atalhoOuNumero(lote, "bk-dur", outro, diasDe, sync);
  aplicaLote(lote, its, {
    muda(i) {
      const c = {}, cat = val("bk-cat"), usado = val("bk-usado"), d = dias();
      if (cat !== KEEP && cat !== i.cat) c.cat = cat;
      if (usado !== KEEP && usadoIds(i).join("|") !== usado) c.usedIn = usado ? [usado] : [];
      if (d !== KEEP && durNum(i.dur) && Math.min(3650, Math.max(1, durNum(i.dur) + d)) !== durNum(i.dur)) c.durMais = d;
      return c;
    },
    // o Desfazer volta a duração e o dia de onde ela conta ("" num de antes: conta do cadastro)
    antes: (i, t) => ({ cat: i.cat, usedIn: usadoIds(i), ...("durMais" in t ? { dur: durNum(i.dur), durAt: i.durAt || "" } : {}) }),
    aviso: (n) => plural(n, "consumível alterado", "consumíveis alterados"),
  });
}
