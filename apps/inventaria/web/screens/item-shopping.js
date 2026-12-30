/* A ficha do item: as compras. */
import { API, didNotCome } from "../api/server.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { dlgT, oti } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { durNum, durText } from "../core/constants.js";
import { sheet } from "../core/router.js";
import { D, S } from "../core/state.js";
import { $, $$, ic, icTxt, int } from "../helpers/format.js";
import { classes, draw, html, live, chunks, renderInto, travar } from "../shared/lit.js";
import { renderNow } from "./home.js";

// -- Compras no EconomIA (com Consumíveis do InventarIA ligado lá): na ficha de um consumível, se ele está na lista de compras, as últimas compras e
// a Reposição, e os botões Pôr na lista e Repor (a cada duração dele).
export const SHOPPING = { id: null, st: null }; // st: {c} | {erro} | null (carregando)
// O carrinho da linha liga e desliga; a tela lembra os que estão na lista (o que o EconomIA disse por último) e pinta o botão de cada um
export const IN_LIST = new Set(), LIST_AT = new Map(); // LIST_AT: quando a tela soube de cada um por último
/** o carrinho de uma linha (um consumível, uma pilha, uma peça): põe na lista de compras e tira dela */
export const cartButton = (id) => {
  const on = IN_LIST.has(id), txt = on ? "Tirar da lista de compras" : "Pôr na lista de compras";
  return html`<button type="button" class="ai-b ai-purchase only-ic" ${classes({ "in-list": on })} data-act="linha-compra" data-id="${id}" aria-pressed=${live(String(on))} aria-label=${live(txt)} title=${live(txt)}>${ic("cart")}<span class="ai-t" .textContent=${live(txt)}></span></button>`;
};
export function markPurchase(id, on, paint = true) {
  const changed = IN_LIST.has(id) !== on;
  LIST_AT.set(id, Date.now());
  if (on) IN_LIST.add(id); else IN_LIST.delete(id);
  const txt = on ? "Tirar da lista de compras" : "Pôr na lista de compras";
  for (const x of $$(`[data-act="linha-compra"][data-id="${CSS.escape(id)}"]`)) {
    x.classList.toggle("in-list", on);
    x.setAttribute("aria-pressed", String(on));
    x.setAttribute("aria-label", txt);
    x.title = txt;
    const t = x.querySelector(".ai-t");
    if (t) t.textContent = txt;
  }
  if (changed && paint) renderNow(); // Sai do cartão e do número do Agora, ou volta
}
const dayBr = (d) => (/^\d{4}-\d{2}-\d{2}$/.test(d || "") ? `${d.slice(8)}/${d.slice(5, 7)}/${d.slice(0, 4)}` : "");
// O Em qual lista? como um campo (o título a 7 px das escolhas) e as listas em botões do padrão (a borda, 50 px, o raio e a cor dos outros botões da
// ficha), duas por linha
export function purchasesHtml(it) {
  const st = SHOPPING.id === it.id ? SHOPPING.st : null;
  if (!st) return html`<p class="muted">Carregando…</p>`;
  if (st.erro) return didNotCome(st.erro, { 'data-act': 'de-novo', 'data-de': 'compras' });
  const c = st.c, rep = c.reposicao;
  // O item de lá que casou pelo nome parecido aparece com o nome dele ("Creme de mãos Lume 50 g")
  const other = c.item && c.item.trim().toLowerCase() !== it.name.trim().toLowerCase() ? ` · ${c.item}` : "";
  const rows = [
    ["Lista de compras", c.na_lista ? `Está na lista${other}` : `Fora da lista${c.vezes ? other : ""}`],
    ["Última compra", c.ultima ? `${dayBr(c.ultima)}${c.vezes > 1 ? ` · ${int(c.vezes)} compras` : ""}` : "Nenhuma"],
    ["Reposição", rep ? `${rep.texto}${rep.na_hora ? " · na hora de repor" : rep.proxima ? ` · volta em ${dayBr(rep.proxima)}` : ""}` : "Não"],
  ];
  return html`<ul class="tlist clist">${rows.map(([t, v]) => html`<li><b>${t}</b><span>${v}</span></li>`)}</ul>
      <div class="cbtns">${c.na_lista
      ? html`<button type="button" class="btn" data-act="compra-fazer" data-acao="tirar_lista" data-id="${it.id}">${ic("close")}Tirar da lista</button>`
      : html`<button type="button" class="btn" data-act="compra-fazer" data-acao="lista" data-id="${it.id}">${ic("plus")}Pôr na lista</button>`}
        ${rep
        ? html`<button type="button" class="btn" data-act="compra-fazer" data-acao="tirar_repor" data-id="${it.id}">${ic("close")}Tirar reposição</button>`
        : durNum(it.dur) ? html`<button type="button" class="btn" data-act="compra-fazer" data-acao="repor" data-id="${it.id}">${ic("clock")}Repor a cada ${durText(it.dur)}</button>` : ""}</div>
      ${st.escolher && c.na_lista && (c.listas || []).length > 1 ? html`<div class="sub-box clistas"><div class="field"><span class="lbl" id="clistas-t">${oti("checks")}Em qual lista?</span>
        <div class="clistas-b" role="group" aria-labelledby="clistas-t">${c.listas.map((n) => { const on = !!(st.nas && st.nas.has(n)); return html`<button type="button" class="btn${on ? " on" : ""}" aria-pressed="${on}" data-act="compra-fazer" data-acao="lista" data-in-list="${n}" data-id="${it.id}">${ic(on ? "check" : "cart")}${n}</button>`; })}</div></div></div>` : ""}`;
}
function paintShopping(it) {
  const el = sheet && sheet.itemId === it.id ? $('[data-slot="compras-lista"]', sheet.dlg) : null;
  if (el) draw(purchasesHtml(it), el);
}
export function loadPurchases(it) {
  if (SHOPPING.id === it.id && SHOPPING.st && SHOPPING.nome === it.name) { paintShopping(it); return; }
  Object.assign(SHOPPING, { id: it.id, nome: it.name, st: null });
  paintShopping(it);
  API.get(`api/economia/compras?item=${encodeURIComponent(it.id)}`)
    .then((r) => { markPurchase(it.id, !!(r.compras && r.compras.na_lista)); if (SHOPPING.id === it.id) { SHOPPING.st = { c: r.compras }; paintShopping(it); } })
    .catch((e) => { if (SHOPPING.id === it.id) { SHOPPING.st = { erro: e }; paintShopping(it); } });
}
export async function purchaseDo(b) {
  const it = D.itemById.get(b.dataset.id), { acao: action, inList: which } = b.dataset; // antes da pintura, que pode fazer deste botão outro
  if (!it || b.disabled) return;
  const st = SHOPPING.id === it.id ? SHOPPING.st : null;
  // Com várias listas prontas no EconomIA, o Pôr na lista pergunta em qual (os nomes vêm de lá). Já põe na lista padrão do EconomIA e abre o Em qual
  // lista com ela marcada; outra lista põe lá também
  const several = !!(st && st.c && (st.c.listas || []).length > 1);
  if (several && st.nas && which && st.nas.has(which)) return;  // já está nessa
  const itemList = which || (action === "lista" && several ? st.c.lista_padrao || "" : "");
  travar(b);
  try {
    const r = await API.post("api/economia/compras", { item: it.id, acao: action, ...(itemList ? { lista: itemList } : {}) });
    const nas = action === "lista" && several ? new Set([...(which && st.nas ? st.nas : []), ...(itemList ? [itemList] : [])]) : null;
    Object.assign(SHOPPING, { id: it.id, nome: it.name, st: { c: r.compras, ...(nas && r.compras.na_lista ? { escolher: true, nas } : {}) } });
    paintShopping(it);
    markPurchase(it.id, !!r.compras.na_lista);
    const text = r.compras.texto || ({ lista: "Na lista de compras do EconomIA.", repor: "Na Reposição do EconomIA.", tirar_lista: "Tirado da lista de compras.", tirar_repor: "Tirado da Reposição." }[action] || "Atualizado no EconomIA.");
    toast(text, action !== "tirar_lista" ? {} : { action: "Desfazer", onAction: async () => { // Como no carrinho da linha
      try {
        const v = await API.post("api/economia/compras", { item: it.id, acao: "lista", desfazer: true });
        Object.assign(SHOPPING, { id: it.id, nome: it.name, st: { c: v.compras } });
        paintShopping(it);
        markPurchase(it.id, !!v.compras.na_lista);
        toast(v.compras.texto || "Na lista de compras do EconomIA.");
      } catch (err) { fail(err); }
    } });
  } catch (e) { b.disabled = false; fail(e); }
}
// Atalho direto na linha do consumível
export async function purchaseRow(it, b) {
  if (!it || !(it.id.startsWith("peca:") ? S.lista : S.economia) || (b && b.disabled)) return;
  // O botão desligado perde o foco do teclado; a resposta o devolve antes de pintar (no Agora, a linha sai e o foco passa para a seguinte)
  const inFocus = b && document.activeElement === b;
  const release = () => { if (b && b.disabled && document.contains(b)) { b.disabled = false; if (inFocus && document.activeElement === document.body) b.focus({ preventScroll: true }); } };
  if (b) travar(b);
  // Com a janela das listas aberta, sem o aviso (a lista marcada já diz); com uma lista só, o aviso com o Desfazer, como antes
  const stayed = (c) => { Object.assign(SHOPPING, { id: it.id, nome: it.name, st: { c } }); paintShopping(it); release(); markPurchase(it.id, !!c.na_lista); return c; };
  const make = async (more) => stayed((await API.post("api/economia/compras", { item: it.id, ...more })).compras);
  const inList = (text) => toast(text || "Na lista de compras do EconomIA.", {
    action: "Desfazer",
    onAction: async () => { try { await make({ acao: "tirar_lista" }); toast("Tirado da lista de compras."); } catch (err) { fail(err); } },
  });
  const by = async (itemList = "", notice = true) => {
    const c = await make({ acao: "lista", ...(itemList ? { lista: itemList } : {}) });
    if (notice) inList(c.texto);
  };
  try {
    const r = await API.get(`api/economia/compras?item=${encodeURIComponent(it.id)}`);
    const c = r.compras || {};
    // O botão dizia Pôr e alguém já tinha posto: fica na lista
    if (c.na_lista && !IN_LIST.has(it.id)) { stayed(c); inList(); return; }
    // E o contrário: o botão dizia Tirar, e já tinham comprado ou tirado lá (o toque punha de volta)
    if (!c.na_lista && IN_LIST.has(it.id)) { stayed(c); toast(`${it.name} já não estava na lista de compras.`); return; }
    Object.assign(SHOPPING, { id: it.id, nome: it.name, st: { c } });
    // Já na lista, o mesmo botão tira. O Desfazer devolve como era (a quantidade, o setor e as listas)
    if (c.na_lista) {
      await make({ acao: "tirar_lista" });
      toast(`${it.name} saiu da lista de compras.`, {
        action: "Desfazer",
        onAction: async () => { try { toast((await make({ acao: "lista", desfazer: true })).texto || "Na lista de compras do EconomIA."); } catch (err) { fail(err); } },
      });
      return;
    }
    if ((c.listas || []).length > 1) {
      // Já na lista padrão; a janela continua para pôr também em outra
      const defaultValue = c.listas.includes(c.lista_padrao) ? c.lista_padrao : "";
      await by(defaultValue, false);
      const nas = new Set(defaultValue ? [defaultValue] : []);
      const chip = (n) => html`<button type="button" class="chip${nas.has(n) ? " on" : ""}" aria-pressed="${nas.has(n)}" data-lc-lista="${n}">${icTxt(nas.has(n) ? "check" : "cart", n)}</button>`;
      const entry = openDialog({
        cls: "modal narrow", label: "Pôr na lista de compras",
        html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("cart", "Pôr na lista de compras")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
            <div class="dlg-b"><p class="muted dlg-intro">${it.name} — em qual lista?</p>
              <div class="chips grid" data-lc-chips ${renderInto(c.listas.map(chip))}></div></div></div>`,
      });
      let isGoing = false;
      entry.dlg.addEventListener("click", async (e) => {
        if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
        const ch = e.target.closest("[data-lc-lista]");
        if (!ch || isGoing || nas.has(ch.dataset.lcLista)) return;
        isGoing = true;
        try {
          await by(ch.dataset.lcLista, false);
          nas.add(ch.dataset.lcLista);
          draw(chunks(c.listas.map(chip)), $("[data-lc-chips]", entry.dlg));
        } catch (err) { fail(err); }
        isGoing = false;
      });
      return;
    }
    await by("");
  } catch (e) { fail(e); } finally { release(); }
}
export const DUE_DATES = [["", "Sem prazo"], [0, "Hoje"], [1, "Amanhã"], [7, "Em 7 dias"], [30, "Em 30 dias"], ["outra", "Outra data"]];
// A Garantia até (o valor: os meses a partir de hoje)
export const ARRIVED = [["", "Não", "close"], ["hoje", "Chegou hoje", "sun"], ["ontem", "Chegou ontem", "history"], ["outra", "Outro dia", "calendar"]];
export const WARRANTIES = [["", "Sem garantia", "close"], ["12", "Em 1 ano", "calendar"], ["24", "Em 2 anos", "calendar"], ["outra", "Outra data", "calendar"]];
// a Validade de um consumível (o valor: os meses a partir de hoje)
export const VALIDITIES = [["", "Sem validade", "close"], ["1", "Em 1 mês", "calendar"], ["6", "Em 6 meses", "calendar"], ["12", "Em 1 ano", "calendar"],
  ["24", "Em 2 anos", "calendar"], ["outra", "Outra data", "calendar"]];
export const DUE_DATE_IC = { "": "close", 0: "sun", 1: "clock", 7: "calendar", 30: "calendar" };
