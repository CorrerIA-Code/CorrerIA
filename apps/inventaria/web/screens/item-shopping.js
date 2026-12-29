/* A ficha do item: as compras. */
import { API, naoVeio } from "../api/server.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { dlgT, oti } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { durNum, durText } from "../core/constants.js";
import { sheet } from "../core/router.js";
import { D, S } from "../core/state.js";
import { $, $$, ic, icTxt, int } from "../helpers/format.js";
import { classes, desenhar, html, live, pedacos, renderInto, travar } from "../shared/lit.js";
import { pintaAgora } from "./home.js";

// -- Compras no EconomIA (com Consumíveis do InventarIA ligado lá): na ficha de um consumível, se ele está na lista de compras, as últimas compras e
// a Reposição, e os botões Pôr na lista e Repor (a cada duração dele).
export const COMPRAS = { id: null, st: null }; // st: {c} | {erro} | null (carregando)
// O carrinho da linha liga e desliga; a tela lembra os que estão na lista (o que o EconomIA disse por último) e pinta o botão de cada um
export const NA_LISTA = new Set(), LISTA_EM = new Map(); // LISTA_EM: quando a tela soube de cada um por último
/** o carrinho de uma linha (um consumível, uma pilha, uma peça): põe na lista de compras e tira dela */
export const cartButton = (id) => {
  const on = NA_LISTA.has(id), txt = on ? "Tirar da lista de compras" : "Pôr na lista de compras";
  return html`<button type="button" class="ia-b ia-compra so-ic" ${classes({ "na-lista": on })} data-act="linha-compra" data-id="${id}" aria-pressed=${live(String(on))} aria-label=${live(txt)} title=${live(txt)}>${ic("cart")}<span class="ia-t" .textContent=${live(txt)}></span></button>`;
};
export function marcaCompra(id, on, pinta = true) {
  const mudou = NA_LISTA.has(id) !== on;
  LISTA_EM.set(id, Date.now());
  if (on) NA_LISTA.add(id); else NA_LISTA.delete(id);
  const txt = on ? "Tirar da lista de compras" : "Pôr na lista de compras";
  for (const x of $$(`[data-act="linha-compra"][data-id="${CSS.escape(id)}"]`)) {
    x.classList.toggle("na-lista", on);
    x.setAttribute("aria-pressed", String(on));
    x.setAttribute("aria-label", txt);
    x.title = txt;
    const t = x.querySelector(".ia-t");
    if (t) t.textContent = txt;
  }
  if (mudou && pinta) pintaAgora(); // Sai do cartão e do número do Agora, ou volta
}
const diaBr = (d) => (/^\d{4}-\d{2}-\d{2}$/.test(d || "") ? `${d.slice(8)}/${d.slice(5, 7)}/${d.slice(0, 4)}` : "");
// O Em qual lista? como um campo (o título a 7 px das escolhas) e as listas em botões do padrão (a borda, 50 px, o raio e a cor dos outros botões da
// ficha), duas por linha
export function comprasHtml(it) {
  const st = COMPRAS.id === it.id ? COMPRAS.st : null;
  if (!st) return html`<p class="muted">Carregando…</p>`;
  if (st.erro) return naoVeio(st.erro, { 'data-act': 'de-novo', 'data-de': 'compras' });
  const c = st.c, rep = c.reposicao;
  // O item de lá que casou pelo nome parecido aparece com o nome dele ("Creme de mãos Lume 50 g")
  const outro = c.item && c.item.trim().toLowerCase() !== it.name.trim().toLowerCase() ? ` · ${c.item}` : "";
  const linhas = [
    ["Lista de compras", c.na_lista ? `Está na lista${outro}` : `Fora da lista${c.vezes ? outro : ""}`],
    ["Última compra", c.ultima ? `${diaBr(c.ultima)}${c.vezes > 1 ? ` · ${int(c.vezes)} compras` : ""}` : "Nenhuma"],
    ["Reposição", rep ? `${rep.texto}${rep.na_hora ? " · na hora de repor" : rep.proxima ? ` · volta em ${diaBr(rep.proxima)}` : ""}` : "Não"],
  ];
  return html`<ul class="tlist clist">${linhas.map(([t, v]) => html`<li><b>${t}</b><span>${v}</span></li>`)}</ul>
      <div class="cbtns">${c.na_lista
      ? html`<button type="button" class="btn" data-act="compra-fazer" data-acao="tirar_lista" data-id="${it.id}">${ic("close")}Tirar da lista</button>`
      : html`<button type="button" class="btn" data-act="compra-fazer" data-acao="lista" data-id="${it.id}">${ic("plus")}Pôr na lista</button>`}
        ${rep
        ? html`<button type="button" class="btn" data-act="compra-fazer" data-acao="tirar_repor" data-id="${it.id}">${ic("close")}Tirar reposição</button>`
        : durNum(it.dur) ? html`<button type="button" class="btn" data-act="compra-fazer" data-acao="repor" data-id="${it.id}">${ic("clock")}Repor a cada ${durText(it.dur)}</button>` : ""}</div>
      ${st.escolher && c.na_lista && (c.listas || []).length > 1 ? html`<div class="sub-box clistas"><div class="field"><span class="lbl" id="clistas-t">${oti("checks")}Em qual lista?</span>
        <div class="clistas-b" role="group" aria-labelledby="clistas-t">${c.listas.map((n) => { const on = !!(st.nas && st.nas.has(n)); return html`<button type="button" class="btn${on ? " on" : ""}" aria-pressed="${on}" data-act="compra-fazer" data-acao="lista" data-lista="${n}" data-id="${it.id}">${ic(on ? "check" : "cart")}${n}</button>`; })}</div></div></div>` : ""}`;
}
function paintCompras(it) {
  const el = sheet && sheet.itemId === it.id ? $('[data-slot="compras-lista"]', sheet.dlg) : null;
  if (el) desenhar(comprasHtml(it), el);
}
export function loadCompras(it) {
  if (COMPRAS.id === it.id && COMPRAS.st && COMPRAS.nome === it.name) { paintCompras(it); return; }
  Object.assign(COMPRAS, { id: it.id, nome: it.name, st: null });
  paintCompras(it);
  API.get(`api/economia/compras?item=${encodeURIComponent(it.id)}`)
    .then((r) => { marcaCompra(it.id, !!(r.compras && r.compras.na_lista)); if (COMPRAS.id === it.id) { COMPRAS.st = { c: r.compras }; paintCompras(it); } })
    .catch((e) => { if (COMPRAS.id === it.id) { COMPRAS.st = { erro: e }; paintCompras(it); } });
}
export async function compraFazer(b) {
  const it = D.itemById.get(b.dataset.id), { acao, lista: qual } = b.dataset; // antes da pintura, que pode fazer deste botão outro
  if (!it || b.disabled) return;
  const st = COMPRAS.id === it.id ? COMPRAS.st : null;
  // Com várias listas prontas no EconomIA, o Pôr na lista pergunta em qual (os nomes vêm de lá). Já põe na lista padrão do EconomIA e abre o Em qual
  // lista com ela marcada; outra lista põe lá também
  const varias = !!(st && st.c && (st.c.listas || []).length > 1);
  if (varias && st.nas && qual && st.nas.has(qual)) return;  // já está nessa
  const lista = qual || (acao === "lista" && varias ? st.c.lista_padrao || "" : "");
  travar(b);
  try {
    const r = await API.post("api/economia/compras", { item: it.id, acao, ...(lista ? { lista } : {}) });
    const nas = acao === "lista" && varias ? new Set([...(qual && st.nas ? st.nas : []), ...(lista ? [lista] : [])]) : null;
    Object.assign(COMPRAS, { id: it.id, nome: it.name, st: { c: r.compras, ...(nas && r.compras.na_lista ? { escolher: true, nas } : {}) } });
    paintCompras(it);
    marcaCompra(it.id, !!r.compras.na_lista);
    const texto = r.compras.texto || ({ lista: "Na lista de compras do EconomIA.", repor: "Na Reposição do EconomIA.", tirar_lista: "Tirado da lista de compras.", tirar_repor: "Tirado da Reposição." }[acao] || "Atualizado no EconomIA.");
    toast(texto, acao !== "tirar_lista" ? {} : { action: "Desfazer", onAction: async () => { // Como no carrinho da linha
      try {
        const v = await API.post("api/economia/compras", { item: it.id, acao: "lista", desfazer: true });
        Object.assign(COMPRAS, { id: it.id, nome: it.name, st: { c: v.compras } });
        paintCompras(it);
        marcaCompra(it.id, !!v.compras.na_lista);
        toast(v.compras.texto || "Na lista de compras do EconomIA.");
      } catch (err) { fail(err); }
    } });
  } catch (e) { b.disabled = false; fail(e); }
}
// Atalho direto na linha do consumível
export async function linhaCompra(it, b) {
  if (!it || !(it.id.startsWith("peca:") ? S.lista : S.economia) || (b && b.disabled)) return;
  // O botão desligado perde o foco do teclado; a resposta o devolve antes de pintar (no Agora, a linha sai e o foco passa para a seguinte)
  const noFoco = b && document.activeElement === b;
  const solta = () => { if (b && b.disabled && document.contains(b)) { b.disabled = false; if (noFoco && document.activeElement === document.body) b.focus({ preventScroll: true }); } };
  if (b) travar(b);
  // Com a janela das listas aberta, sem o aviso (a lista marcada já diz); com uma lista só, o aviso com o Desfazer, como antes
  const ficou = (c) => { Object.assign(COMPRAS, { id: it.id, nome: it.name, st: { c } }); paintCompras(it); solta(); marcaCompra(it.id, !!c.na_lista); return c; };
  const fazer = async (mais) => ficou((await API.post("api/economia/compras", { item: it.id, ...mais })).compras);
  const naLista = (texto) => toast(texto || "Na lista de compras do EconomIA.", {
    action: "Desfazer",
    onAction: async () => { try { await fazer({ acao: "tirar_lista" }); toast("Tirado da lista de compras."); } catch (err) { fail(err); } },
  });
  const por = async (lista = "", aviso = true) => {
    const c = await fazer({ acao: "lista", ...(lista ? { lista } : {}) });
    if (aviso) naLista(c.texto);
  };
  try {
    const r = await API.get(`api/economia/compras?item=${encodeURIComponent(it.id)}`);
    const c = r.compras || {};
    // O botão dizia Pôr e alguém já tinha posto: fica na lista
    if (c.na_lista && !NA_LISTA.has(it.id)) { ficou(c); naLista(); return; }
    // E o contrário: o botão dizia Tirar, e já tinham comprado ou tirado lá (o toque punha de volta)
    if (!c.na_lista && NA_LISTA.has(it.id)) { ficou(c); toast(`${it.name} já não estava na lista de compras.`); return; }
    Object.assign(COMPRAS, { id: it.id, nome: it.name, st: { c } });
    // Já na lista, o mesmo botão tira. O Desfazer devolve como era (a quantidade, o setor e as listas)
    if (c.na_lista) {
      await fazer({ acao: "tirar_lista" });
      toast(`${it.name} saiu da lista de compras.`, {
        action: "Desfazer",
        onAction: async () => { try { toast((await fazer({ acao: "lista", desfazer: true })).texto || "Na lista de compras do EconomIA."); } catch (err) { fail(err); } },
      });
      return;
    }
    if ((c.listas || []).length > 1) {
      // Já na lista padrão; a janela continua para pôr também em outra
      const padrao = c.listas.includes(c.lista_padrao) ? c.lista_padrao : "";
      await por(padrao, false);
      const nas = new Set(padrao ? [padrao] : []);
      const chip = (n) => html`<button type="button" class="chip${nas.has(n) ? " on" : ""}" aria-pressed="${nas.has(n)}" data-lc-lista="${n}">${icTxt(nas.has(n) ? "check" : "cart", n)}</button>`;
      const entry = openDialog({
        cls: "modal narrow", label: "Pôr na lista de compras",
        html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("cart", "Pôr na lista de compras")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
            <div class="dlg-b"><p class="muted dlg-intro">${it.name} — em qual lista?</p>
              <div class="chips grid" data-lc-chips ${renderInto(c.listas.map(chip))}></div></div></div>`,
      });
      let indo = false;
      entry.dlg.addEventListener("click", async (e) => {
        if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
        const ch = e.target.closest("[data-lc-lista]");
        if (!ch || indo || nas.has(ch.dataset.lcLista)) return;
        indo = true;
        try {
          await por(ch.dataset.lcLista, false);
          nas.add(ch.dataset.lcLista);
          desenhar(pedacos(c.listas.map(chip)), $("[data-lc-chips]", entry.dlg));
        } catch (err) { fail(err); }
        indo = false;
      });
      return;
    }
    await por("");
  } catch (e) { fail(e); } finally { solta(); }
}
export const PRAZOS = [["", "Sem prazo"], [0, "Hoje"], [1, "Amanhã"], [7, "Em 7 dias"], [30, "Em 30 dias"], ["outra", "Outra data"]];
// A Garantia até (o valor: os meses a partir de hoje)
export const CHEGOU = [["", "Não", "close"], ["hoje", "Chegou hoje", "sun"], ["ontem", "Chegou ontem", "history"], ["outra", "Outro dia", "calendar"]];
export const GARANTIAS = [["", "Sem garantia", "close"], ["12", "Em 1 ano", "calendar"], ["24", "Em 2 anos", "calendar"], ["outra", "Outra data", "calendar"]];
// a Validade de um consumível (o valor: os meses a partir de hoje)
export const VALIDADES = [["", "Sem validade", "close"], ["1", "Em 1 mês", "calendar"], ["6", "Em 6 meses", "calendar"], ["12", "Em 1 ano", "calendar"],
  ["24", "Em 2 anos", "calendar"], ["outra", "Outra data", "calendar"]];
export const PRAZO_IC = { "": "close", 0: "sun", 1: "clock", 7: "calendar", 30: "calendar" };
