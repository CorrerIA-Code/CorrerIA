/* A ficha do item: as peças. */
import { API } from "../api/server.js";
import { whenShort } from "../components/ai-usage.js";
import { guardaCampos, openDialog, requestClose } from "../components/dialog.js";
import { valoresCampos } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { durNum, durPartes, durText } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { sheet } from "../core/router.js";
import { D, S, aiOn, compraPeca, derive, pecasDe, setRev, upsertItem } from "../core/state.js";
import { $, LS, cursorNo, esc, ic, icTxt, norm, plural } from "../helpers/format.js";
import { recusar } from "../shared/refuse-field.js";
import { conferirLista } from "./home.js";
import { buscaOn, linkFora } from "./item-research.js";
import { NA_LISTA } from "./item-shopping.js";
import { BUSCA_POR } from "./settings.js";

/* IN-V02: O que ele usa: o filtro, o refil, o saco de um item da casa, com o código, de quanto em quanto tempo se troca e a página de onde saiu. A
   pesquisa (a busca com fonte) só mostra; cada peça fica guardada com um toque. O campo dobra, e o aparelho lembra */
export const IUSA = { id: null, st: null, gen: 0 }; // st: {busy} | {error} | {r: {achadas}, em, ia, cache}
const cadaTxt = (n) => (durNum(n) ? `troca a cada ${durText(n)}` : "");
const pecaIgual = (a, b) => { const l = (v) => norm(v || "").replace(/[^a-z0-9]/g, ""), [x, y] = [l(a.codigo), l(b.codigo)]; return x && y ? x === y : !x && !y && l(a.nome) === l(b.nome); };
const pecaTx = (p) => `<span class="ttx"><b>${esc(p.nome)}</b>${p.codigo || cadaTxt(p.cada) ? `<span>${esc([p.codigo, cadaTxt(p.cada)].filter(Boolean).join(" · "))}</span>` : ""}${p.url ? `<span>${linkFora(p.url, p.site)}</span>` : ""}</span>`;
export function usaHtml(it) {
  const ps = pecasDe(it), aberto = LS.get("usa-aberto", false) === true, id = esc(it.id);
  const head = `<h3 class="inews-h usa-h"><button type="button" data-act="usa-dobra" aria-expanded="${aberto}">${ic("swap")}<span>O que ele usa</span><small>${ps.length ? plural(ps.length, "peça", "peças") : "Nada guardado"}</small>${ic("chev", "sm seta")}</button></h3>`;
  if (!aberto) return head;
  const st = IUSA.id === it.id ? IUSA.st : null, cart = (p) => {
    if (!S.lista) return "";
    const c = compraPeca(it, p), on = NA_LISTA.has(c.id), t = on ? "Tirar da lista de compras" : "Pôr na lista de compras";
    return `<button type="button" class="ia-b ia-compra so-ic${on ? " na-lista" : ""}" data-act="linha-compra" data-id="${esc(c.id)}" aria-pressed="${on}" aria-label="${t}" title="${t}">${ic("cart")}<span class="ia-t">${t}</span></button>`;
  };
  const lista = ps.length ? `<ul class="tlist usa-l">${ps.map((p) => `<li>${pecaTx(p)}<span class="iacts">${cart(p)}<button type="button" class="ia-b so-ic" data-act="usa-editar" data-id="${id}" data-p="${esc(p.id)}" aria-label="${esc(`Editar ${p.nome}`)}" title="Editar">${ic("edit")}</button></span></li>`).join("")}</ul>`
    : st ? "" : `<p class="muted">O filtro, o refil ou o saco que este item troca de tempos em tempos.</p>`;
  const nova = `<button type="button" class="btn" data-act="usa-nova" data-id="${id}">${ic("plus")}Nova peça</button>`;
  const falta = [!it.brand && "a marca", !it.model && "o modelo"].filter(Boolean);
  if (!buscaOn()) return `${head}${lista}<div class="inews-acts">${nova}</div>`;
  if (falta.length) return `${head}${lista}<p class="muted">Para procurar, falta${falta.length > 1 ? "m" : ""} ${falta.join(" e ")}.</p><div class="inews-acts"><button type="button" class="btn" data-act="usa-marca" data-id="${id}">${ic("tag")}Marca e modelo</button>${nova}</div>`;
  if (st && st.busy) return `${head}${lista}<div class="wbusy"><span class="spin"></span><p><b>Procurando as peças…</b><span>Pode levar até um minuto.</span></p></div>`;
  const ach = st && st.r ? st.r.achadas || [] : null;
  const veio = !st ? "" : st.error ? `<p class="formerr">${esc(st.error)}</p>`
    : !ach.length ? `<p class="muted usa-nada">Nenhuma peça deste modelo na internet.</p>`
    : `<div class="usa-ach"><p class="sub-tit">${oti("search")}Na internet</p><p class="help">A internet erra. Compare o código com o da peça velha antes de guardar.</p>
        <ul class="tlist usa-l">${ach.map((p) => `<li>${pecaTx(p)}${ps.some((x) => pecaIgual(x, p)) ? `<span class="pill">Guardada</span>`
        : `<button type="button" class="btn sm" data-act="usa-guardar" data-id="${id}" data-p="${esc(p.id)}">${ic("check", "sm")}Guardar</button>`}</li>`).join("")}</ul>
        <p class="muted news-foot">${BUSCA_POR[st.ia] || "Pelo Gemini com a busca do Google"}, ${esc(whenShort(st.em))}${st.cache ? " (guardado)" : ""}.</p></div>`;
  return `${head}${lista}${veio}<div class="inews-acts"><button type="button" class="btn" data-act="usa-procurar"${st ? ' data-novo="1"' : ""} data-id="${id}">${ic(st ? "refresh" : "search")}${st ? "Procurar de novo" : "Procurar"}</button>${nova}</div>`;
}
export function paintUsa() {
  const slot = sheet && $('[data-slot="item-usa"]', sheet.dlg), it = slot && D.itemById.get(sheet.itemId);
  if (!it) return;
  const f = document.activeElement, foco = slot.contains(f) && f.dataset.act ? `[data-act="${f.dataset.act}"]${f.dataset.p ? `[data-p="${CSS.escape(f.dataset.p)}"]` : ""}` : "";
  slot.innerHTML = usaHtml(it);
  if (foco) ($(foco, slot) || $('[data-act="usa-dobra"]', slot)).focus({ preventScroll: true });
}
export async function procurarPecas(it, novo) {
  const my = ++IUSA.gen;
  Object.assign(IUSA, { id: it.id, st: { busy: true } });
  paintUsa();
  let st;
  try { st = await API.post(`api/items/${encodeURIComponent(it.id)}/pecas/procurar`, { de_novo: !!novo }); }
  catch (e) { st = { error: e.message }; }
  if (my !== IUSA.gen) return;
  IUSA.st = st;
  paintUsa();
}
// depois de guardar, corrigir ou apagar uma peça: a ficha nova e o Desfazer, que devolve a lista de antes
function pecaMudou(res, antes, txt) {
  const vale = (r) => { setRev(r.rev); upsertItem(r.item); derive(); refreshAll(); conferirLista(); };
  vale(res);
  toast(txt, { action: "Desfazer", onAction: async () => {
    try { vale(await API.put(`api/items/${encodeURIComponent(res.item.id)}`, { pecas: antes, _base: res.item.updatedAt })); } catch (e) { fail(e); }
  } });
}
export async function guardarAchada(it, b) {
  const antes = it.pecas || [];
  b.disabled = true;
  try { const r = await API.post(`api/items/${encodeURIComponent(it.id)}/pecas`, { achada: b.dataset.p }); pecaMudou(r, antes, `${r.peca.nome}: guardada na ficha`); }
  catch (e) { b.disabled = false; fail(e); }
}
const PECA_CADA = [["", "Não sei", "close"], [30, "1 mês", "calendar"], [90, "3 meses", "calendar"], [180, "6 meses", "calendar"], [365, "1 ano", "calendar"], ["outro", "Outro", "edit"]];
export function openPeca(it, ed = null) {
  const titulo = ed ? "Editar peça" : "Nova peça", url = `api/items/${encodeURIComponent(it.id)}/pecas`;
  let cada = ed ? durNum(ed.cada) : 0, outro = !!cada && !PECA_CADA.some(([k]) => k === cada);
  const chips = () => PECA_CADA.map(([k, t, i]) => `<label class="chip"><input type="radio" name="cada" value="${k}"${(outro ? k === "outro" : (k || 0) === cada) ? " checked" : ""}>${icTxt(i, t)}</label>`).join("");
  const [n0, u0] = outro ? durPartes(cada) : ["", 30];
  const entry = openDialog({
    cls: "modal narrow", label: titulo,
    html: `<div class="dlg"><div class="dlg-h"><h2>${dlgT("swap", titulo)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-peca novalidate autocomplete="off"><div class="form">
          <div class="field" data-sem-dobra><label for="pc-nome">O que é</label><input id="pc-nome" class="input" name="nome" maxlength="60" aria-required="true" placeholder="Ex.: Filtro de água" value="${esc(ed ? ed.nome : "")}"></div>
          <div class="field" data-sem-dobra><label for="pc-cod">Código</label><input id="pc-cod" class="input" name="codigo" maxlength="40" placeholder="Ex.: F123" value="${esc(ed ? ed.codigo : "")}"></div>
          <div class="field" data-f="cada"><span class="lbl" id="pc-cada-l">Trocar a cada</span>
            <div class="chips grid durs" role="radiogroup" aria-labelledby="pc-cada-l" data-pc-cada>${chips()}</div>
            <div class="sub-box dur-outra" data-pc-outro${outro ? "" : " hidden"}><div class="row2">
              <div class="field"><label for="pc-n">Quanto</label><input id="pc-n" class="input" name="cadaN" inputmode="numeric" maxlength="4" placeholder="Ex.: 45" value="${esc(String(n0))}"></div>
              <div class="field"><label for="pc-u">Unidade</label><select id="pc-u" class="select" name="cadaU">${[[1, "dias"], [7, "semanas"], [30, "meses"], [365, "anos"]].map(([k, t]) => `<option value="${k}"${k === u0 ? " selected" : ""}>${t}</option>`).join("")}</select></div></div></div></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        ${ed ? `<div class="dlg-f"><button type="button" class="btn danger so-ic" data-tirar aria-label="Apagar" title="Apagar">${ic("trash")}</button><button type="button" class="btn primary" data-ok>${ic("check")}Salvar</button></div>`
        : `<div class="dlg-f"><button type="button" class="btn outro" data-outro>${ic("plus")}Adicionar e abrir outro</button><button type="button" class="btn primary" data-ok>${ic("plus")}Adicionar</button></div>`}</div>`,
  });
  const form = $("[data-peca]", entry.dlg), err = $("[data-err]", entry.dlg), sub = $("[data-pc-outro]", entry.dlg);
  cursorNo(form.nome);
  guardaCampos(entry);
  const erro = (msg, campo) => { err.hidden = false; err.textContent = msg; recusar(campo); };
  const go = async (mais = false) => {
    const nome = form.nome.value.trim(), codigo = form.codigo.value.trim(), livre = form.cada.value === "outro";
    const dias = livre ? (/^\d+$/.test(form.cadaN.value.trim()) ? +form.cadaN.value * +form.cadaU.value : 0) : +form.cada.value || 0;
    if (!nome) { erro("Escreva o que é a peça.", form.nome); return; }
    if (livre && !durNum(dias)) { erro("Trocar a cada: até 10 anos.", form.cadaN); return; }
    const atual = D.itemById.get(it.id), antes = (atual && atual.pecas) || [];
    try {
      const r = await API.post(url, { nome, codigo, cada: dias, ...(ed ? { id: ed.id } : {}) });
      if (mais) {
        pecaMudou(r, antes, `${r.peca.nome}: guardada na ficha`);
        form.reset(); sub.hidden = true; err.hidden = true;
        valoresCampos(entry.dlg); guardaCampos(entry); form.nome.focus();
        return;
      }
      finalizeThen(entry, () => pecaMudou(r, antes, ed ? "Peça salva" : `${r.peca.nome}: guardada na ficha`));
    } catch (e) { erro(e.message, null); }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  form.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches("input[type=text], input:not([type])") && !e.isComposing) { e.preventDefault(); go(); } });
  form.addEventListener("change", (e) => {
    if (e.target.name === "cada") { sub.hidden = form.cada.value !== "outro"; if (!sub.hidden) form.cadaN.focus(); }
    valoresCampos(entry.dlg);
  });
  form.addEventListener("input", () => { err.hidden = true; });
  entry.dlg.addEventListener("click", async (e) => {
    if (e.target.closest("[data-x]")) requestClose(entry);
    else if (e.target.closest("[data-ok]")) go();
    else if (e.target.closest("[data-outro]")) go(true);
    else if (e.target.closest("[data-tirar]")) {
      const antes = (D.itemById.get(it.id) || it).pecas || [];
      try { const r = await API.del(`${url}/${encodeURIComponent(ed.id)}`); finalizeThen(entry, () => pecaMudou(r, antes, `${ed.nome}: apagada da ficha`)); }
      catch (x) { erro(x.message, null); }
    }
  });
}
const REC_CATS = "eletronicos utilidades veiculos".split(" ");
export const FIXED_CATS = REC_CATS;
export const recOn = (it) => aiOn() && REC_CATS.includes(it.cat);
