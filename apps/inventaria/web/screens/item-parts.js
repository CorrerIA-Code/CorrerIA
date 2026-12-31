/* A ficha do item: as peças. */
import { cartButton } from "./item-shopping.js";
import { API } from "../api/server.js";
import { whenShort } from "../components/ai-usage.js";
import { storeFields, openDialog, requestClose } from "../components/dialog.js";
import { fieldValues } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { durNum, durParts, durText } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { sheet } from "../core/router.js";
import { D, S, aiOn, purchasePart, derive, sparePartsOf, setRev, upsertItem } from "../core/state.js";
import { $, LS, cursorNo, ic, icTxt, norm, plural } from "../helpers/format.js";
import { draw, html, live, nothing, chunks, travar, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { checkList } from "./home.js";
import { searchOn, externalLink } from "./item-research.js";
import { SEARCH_BY } from "./settings.js";
import { NAME } from "../shared/text-sizes.js";

/* O que ele usa: o filtro, o refil, o saco de um item da casa, com o código, de quanto em quanto tempo se troca e a página de onde saiu.
   A pesquisa (a busca com fonte) só mostra; cada peça fica guardada com um toque. O campo dobra, e o aparelho lembra */
export const IUSA = { id: null, st: null, gen: 0 }; // st: {busy} | {error} | {r: {achadas}, em, ia, cache}
const everyTxt = (n) => (durNum(n) ? `troca a cada ${durText(n)}` : "");
const samePart = (a, b) => { const l = (v) => norm(v || "").replace(/[^a-z0-9]/g, ""), [x, y] = [l(a.codigo), l(b.codigo)]; return x && y ? x === y : !x && !y && l(a.nome) === l(b.nome); };
const partTx = (p) => html`<span class="ttx"><b>${p.nome}</b>${p.codigo || everyTxt(p.cada) ? html`<span>${[p.codigo, everyTxt(p.cada)].filter(Boolean).join(" · ")}</span>` : ""}${p.url ? html`<span>${externalLink(p.url, p.site)}</span>` : ""}</span>`;
export function usesHtml(it) {
  const ps = sparePartsOf(it), isOpen = LS.get("usa-aberto", false) === true, id = it.id;
  const head = html`<h3 class="inews-h uses-h"><button type="button" data-act="usa-dobra" aria-expanded="${isOpen}">${ic("swap")}<span>O que ele usa</span><small>${ps.length ? plural(ps.length, "peça", "peças") : "Nada guardado"}</small>${ic("chev", "sm arrow")}</button></h3>`;
  if (!isOpen) return head;
  const st = IUSA.id === it.id ? IUSA.st : null, cart = (p) => (S.lista ? cartButton(purchasePart(it, p).id) : "");
  const itemList = ps.length ? html`<ul class="tlist uses-l">${ps.map((p) => html`<li>${partTx(p)}<span class="iacts">${cart(p)}<button type="button" class="ai-b only-ic" data-act="usa-editar" data-id="${id}" data-p="${p.id}" aria-label="${`Editar ${p.nome}`}" title="Editar">${ic("edit")}</button></span></li>`)}</ul>`
    : st ? "" : html`<p class="muted">O filtro, o refil ou o saco que este item troca de tempos em tempos.</p>`;
  const newOne = html`<button type="button" class="btn" data-act="usa-nova" data-id="${id}">${ic("plus")}Nova peça</button>`;
  const missing = [!it.brand && "a marca", !it.model && "o modelo"].filter(Boolean);
  if (!searchOn()) return html`${head}${itemList}<div class="inews-acts">${newOne}</div>`;
  if (missing.length) return html`${head}${itemList}<p class="muted">Para procurar, falta${missing.length > 1 ? "m" : ""} ${missing.join(" e ")}.</p><div class="inews-acts"><button type="button" class="btn" data-act="usa-marca" data-id="${id}">${ic("tag")}Marca e modelo</button>${newOne}</div>`;
  if (st && st.busy) return html`${head}${itemList}<div class="wbusy"><span class="spin"></span><p><b>Procurando as peças…</b><span>Pode levar até um minuto.</span></p></div>`;
  const ach = st && st.r ? st.r.achadas || [] : null;
  const came = !st ? "" : st.error ? html`<p class="formerr">${st.error}</p>`
    : !ach.length ? html`<p class="muted uses-nothing">Nenhuma peça deste modelo na internet.</p>`
    : html`<div class="uses-finding"><p class="sub-heading">${oti("search")}Na internet</p><p class="help">A internet erra. Compare o código com o da peça velha antes de guardar.</p>
        <ul class="tlist uses-l">${ach.map((p) => html`<li>${partTx(p)}${ps.some((x) => samePart(x, p)) ? html`<span class="pill">Guardada</span>`
        : html`<button type="button" class="btn sm" data-act="usa-guardar" data-id="${id}" data-p="${p.id}">${ic("check", "sm")}Guardar</button>`}</li>`)}</ul>
        <p class="muted news-foot">${SEARCH_BY[st.ia] || "Pelo Gemini com a busca do Google"}, ${whenShort(st.em)}${st.cache ? " (guardado)" : ""}.</p></div>`;
  return html`${head}${itemList}${came}<div class="inews-acts"><button type="button" class="btn" data-act="usa-procurar" data-novo=${st ? '1' : nothing} data-id="${id}">${ic(st ? "refresh" : "search")}${st ? "Procurar de novo" : "Procurar"}</button>${newOne}</div>`;
}
export function paintUses() {
  const slot = sheet && $('[data-slot="item-usa"]', sheet.dlg), it = slot && D.itemById.get(sheet.itemId);
  if (!it) return;
  const f = document.activeElement, focus = slot.contains(f) && f.dataset.act ? `[data-act="${f.dataset.act}"]${f.dataset.p ? `[data-p="${CSS.escape(f.dataset.p)}"]` : ""}` : "";
  draw(usesHtml(it), slot);
  if (focus) ($(focus, slot) || $('[data-act="usa-dobra"]', slot)).focus({ preventScroll: true });
}
export async function searchParts(it, newItem) {
  const my = ++IUSA.gen;
  Object.assign(IUSA, { id: it.id, st: { busy: true } });
  paintUses();
  let st;
  try { st = await API.post(`api/items/${encodeURIComponent(it.id)}/pecas/procurar`, { de_novo: !!newItem }); }
  catch (e) { st = { error: e.message }; }
  if (my !== IUSA.gen) return;
  IUSA.st = st;
  paintUses();
}
// depois de guardar, corrigir ou apagar uma peça: a ficha nova e o Desfazer, que devolve a lista de antes
function partChanged(res, before, txt) {
  const isValid = (r) => { setRev(r.rev); upsertItem(r.item); derive(); refreshAll(); checkList(); };
  isValid(res);
  toast(txt, { action: "Desfazer", onAction: async () => {
    try { isValid(await API.put(`api/items/${encodeURIComponent(res.item.id)}`, { pecas: before, _base: res.item.updatedAt })); } catch (e) { fail(e); }
  } });
}
export async function storeFound(it, b) {
  const before = it.pecas || [];
  travar(b);
  try { const r = await API.post(`api/items/${encodeURIComponent(it.id)}/pecas`, { achada: b.dataset.p }); partChanged(r, before, `${r.peca.nome}: guardada na ficha`); }
  catch (e) { b.disabled = false; fail(e); }
}
const PART_EVERY = [["", "Não sei", "close"], [30, "1 mês", "calendar"], [90, "3 meses", "calendar"], [180, "6 meses", "calendar"], [365, "1 ano", "calendar"], ["outro", "Outro", "edit"]];
export function openPart(it, ed = null) {
  const title = ed ? "Editar peça" : "Nova peça", url = `api/items/${encodeURIComponent(it.id)}/pecas`;
  let each = ed ? durNum(ed.cada) : 0, other = !!each && !PART_EVERY.some(([k]) => k === each);
  const chips = () => chunks(PART_EVERY.map(([k, t, i]) => html`<label class="chip"><input type="radio" name="cada" value="${k}" .checked=${live(!!(other ? k === "outro" : (k || 0) === each))}>${icTxt(i, t)}</label>`));
  const [n0, u0] = other ? durParts(each) : ["", 30];
  const entry = openDialog({
    cls: "modal narrow", label: title,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("swap", title)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-peca novalidate autocomplete="off"><div class="form">
          <div class="field" data-no-fold><label for="part-name">O que é</label><input id="part-name" class="input" name="nome" maxlength="${NAME}" aria-required="true" placeholder="Ex.: Filtro de água" .value=${valorVivo(ed ? ed.nome : "")}></div>
          <div class="field" data-no-fold><label for="part-code">Código</label><input id="part-code" class="input" name="codigo" maxlength="${NAME}" placeholder="Ex.: F123" .value=${valorVivo(ed ? ed.codigo : "")}></div>
          <div class="field" data-f="cada"><span class="lbl" id="part-every-l">Trocar a cada</span>
            <div class="chips grid durs" role="radiogroup" aria-labelledby="part-every-l" data-pc-cada>${chips()}</div>
            <div class="sub-box duration-other" data-pc-outro ?hidden=${!other}><div class="row2">
              <div class="field"><label for="part-n">Quanto</label><input id="part-n" class="input" name="cadaN" inputmode="numeric" maxlength="4" placeholder="Ex.: 45" .value=${valorVivo(String(n0))}></div>
              <div class="field"><label for="part-u">Unidade</label><select id="part-u" class="select" name="cadaU">${[[1, "dias"], [7, "semanas"], [30, "meses"], [365, "anos"]].map(([k, t]) => html`<option value="${k}" .selected=${live(k === u0)}>${t}</option>`)}</select></div></div></div></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        ${ed ? html`<div class="dlg-f"><button type="button" class="btn danger only-ic" data-tirar aria-label="Apagar" title="Apagar">${ic("trash")}</button><button type="button" class="btn primary" data-ok>${ic("check")}Salvar</button></div>`
        : html`<div class="dlg-f"><button type="button" class="btn other" data-outro>${ic("plus")}Adicionar e abrir outro</button><button type="button" class="btn primary" data-ok>${ic("plus")}Adicionar</button></div>`}</div>`,
  });
  const form = $("[data-peca]", entry.dlg), err = $("[data-err]", entry.dlg), sub = $("[data-pc-outro]", entry.dlg);
  cursorNo(form.nome);
  storeFields(entry);
  const error = (msg, field) => { err.hidden = false; err.textContent = msg; refuse(field); };
  const go = async (more = false) => {
    const name = form.nome.value.trim(), code = form.codigo.value.trim(), free = form.cada.value === "outro";
    const days = free ? (/^\d+$/.test(form.cadaN.value.trim()) ? +form.cadaN.value * +form.cadaU.value : 0) : +form.cada.value || 0;
    if (!name) { error("Escreva o que é a peça.", form.nome); return; }
    if (free && !durNum(days)) { error("Trocar a cada: até 10 anos.", form.cadaN); return; }
    const current = D.itemById.get(it.id), before = (current && current.pecas) || [];
    try {
      const r = await API.post(url, { nome: name, codigo: code, cada: days, ...(ed ? { id: ed.id } : {}) });
      if (more) {
        partChanged(r, before, `${r.peca.nome}: guardada na ficha`);
        form.reset(); $("[name=cada]", form).checked = true; form.cadaU.value = "30"; sub.hidden = true; err.hidden = true;
        fieldValues(entry.dlg); storeFields(entry); form.nome.focus();
        return;
      }
      finalizeThen(entry, () => partChanged(r, before, ed ? "Peça salva" : `${r.peca.nome}: guardada na ficha`));
    } catch (e) { error(e.message, null); }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  form.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches("input[type=text], input:not([type])") && !e.isComposing) { e.preventDefault(); go(); } });
  form.addEventListener("change", (e) => {
    if (e.target.name === "cada") { sub.hidden = form.cada.value !== "outro"; if (!sub.hidden) form.cadaN.focus(); }
    fieldValues(entry.dlg);
  });
  form.addEventListener("input", () => { err.hidden = true; });
  entry.dlg.addEventListener("click", async (e) => {
    if (e.target.closest("[data-x]")) requestClose(entry);
    else if (e.target.closest("[data-ok]")) go();
    else if (e.target.closest("[data-outro]")) go(true);
    else if (e.target.closest("[data-tirar]")) {
      const before = (D.itemById.get(it.id) || it).pecas || [];
      try { const r = await API.del(`${url}/${encodeURIComponent(ed.id)}`); finalizeThen(entry, () => partChanged(r, before, `${ed.nome}: apagada da ficha`)); }
      catch (x) { error(x.message, null); }
    }
  });
}
const REC_CATS = "eletronicos utilidades veiculos".split(" ");
export const FIXED_CATS = REC_CATS;
export const recOn = (it) => aiOn() && REC_CATS.includes(it.cat);
