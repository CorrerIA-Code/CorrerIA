/* As categorias. */
import { API, loadData } from "../api/server.js";
import { confirmBox, storeFields, openDialog, requestClose } from "../components/dialog.js";
import { fieldValues } from "../components/fields.js";
import { dlgT, sectionIcon } from "../components/item-row.js";
import { searchField } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { CAT, CATS, CCAT, CCATS, applyCats } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { JAN, dialogAdded } from "../core/add-window.js";
import { D, assetsOn, consOn, derive, goodsNoun, itemsOn, setRev } from "../core/state.js";
import { colorField, catColor, freeColor } from "../helpers/colors.js";
import { $, $$, cursorNo, ic, plural } from "../helpers/format.js";
import { asText, html, nothing, chunks, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { FIXED_CATS } from "./item-parts.js";
import { NAME } from "../shared/text-sizes.js";

// -- Categorias: uma tela própria, no menu Mais. Uma linha por categoria, com o ícone na cor dela e quantos itens; o toque abre a janela com o nome
// e a cor; no fim, Nova categoria
export function viewCats() {
  // A Nova categoria só na lista em que o + da barra não cria (o openAddMenu: a da casa; só com os consumíveis, a deles), ou numa lista vazia: a
  // Nova categoria fica só no alto (o + da barra, o Adicionar do computador e o F2), que pergunta de qual lista (openCatName); no fim, só numa lista
  // vazia. Desfaz a 1.122.8 (a Nova categoria no fim das duas listas)
  const [one, many] = goodsNoun(), house = itemsOn() || assetsOn();
  const rows = (pairs, cons) => chunks([pairs.map(([k, v]) => {
    const n = D.catTotals.get(k)?.count || 0;
    return html`<button type="button" class="catrow" data-resultado data-act="cat-open" data-cat="${k}"><span class="cat-tile" data-accent="${catColor(k)}">${ic("tag")}</span>
        <span class="mb"><b>${v}</b><span>${n ? plural(n, cons ? "consumível" : one, cons ? "consumíveis" : many) : `Nenhum ${cons ? "consumível" : one}`}</span></span>${ic("chev", "sm")}</button>`;
  }), !pairs.length ? html`<div class="new-end"><button type="button" class="btn new-button new-cat" data-act="cat-new" data-kind=${cons ? 'consumiveis' : nothing}>${ic("plus")}Nova categoria</button></div>` : ""]);
  // Ao lado da busca; com um cartão só (sem os consumíveis), aparece também (data-min="1")
  const fold = html`<button type="button" class="fold-all-button" data-cabecas="section.panel > h2 > .fold-btn" data-escopo=".mscreen.cats" data-min="1" hidden></button>`;
  return html`${searchField("cats", "Procurar categoria", fold)}
    ${house ? html`<section class="panel" id="p-cats">
      <h2>${sectionIcon("tag")}${itemsOn() ? "Categorias de itens" : "Categorias dos bens"} <span class="cnt">${CATS.length}</span></h2>
      <div class="catlist" data-results>${rows(CATS, false)}</div>
    </section>` : ""}
    ${consOn() ? html`<section class="panel" id="p-cats-cons">
      <h2>${sectionIcon("drop")}Categorias dos consumíveis <span class="cnt">${CCATS.length}</span></h2>
      <div class="catlist">${rows(CCATS, true)}</div>
    </section>` : ""}`;
}
// a janela de uma categoria (nova, ou a que foi tocada): o nome e a cor; Apagar fica embaixo, à esquerda. As fixas (Eletrônicos,
// Utilidades e Veículos: as novidades e os recursos) mudam só a cor; Outros não se apaga. kind "consumiveis": uma dos consumíveis
export function openCatName(id = null, kind = "") {
  let cons = kind === "consumiveis" || !!(id && CCAT[id]);
  const old = id ? CAT[id] || CCAT[id] : "", pinned = !!id && FIXED_CATS.includes(id), otherItems = id === "outros" || id === "c-outros";
  const color0 = id ? catColor(id) : freeColor(cons);
  // A nova, com os itens (ou os bens) e os consumíveis em uso, escolhe a lista (o Tipo); de início, a do kind
  const chooses = !id && consOn() && (itemsOn() || assetsOn());
  const kindBtns = () => chunks([["", "tag", itemsOn() ? "Itens" : "Bens"], ["consumiveis", "drop", "Consumíveis"]].map(([k, i, t]) =>
    html`<button type="button" data-cn-tipo="${k}" aria-pressed="${(k === "consumiveis") === cons}">${ic(i, "sm")}<span>${t}</span></button>`));
  const entry = openDialog({
    cls: "modal narrow", label: id ? "Editar categoria" : "Nova categoria",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("tag", id ? "Editar categoria" : "Nova categoria")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-cn><div class="fold-all-line dt-window"><button type="button" class="fold-all-button" data-cabecas=".field.foldable > [aria-expanded]" data-escopo="^.dlg-b" data-min="1" tabindex="-1" hidden></button></div><div class="form">
          ${pinned ? html`<div><p class="news-of">${old}</p><p class="help">As novidades e os recursos usam esta categoria: o nome não muda.</p></div>`
          : html`<div class="field"><label for="cn-name">Nome</label><textarea id="cn-name" class="input grow" rows="1" name="name" aria-required="true" maxlength="${NAME}" placeholder="${cons ? "Ex.: Piscina" : "Ex.: Ferramentas"}" autocomplete="off" .value=${valorVivo(old)}></textarea></div>`}
          ${chooses ? html`<div class="field"><span class="lbl" id="cn-kind-l">Tipo</span><div class="seg cn-kind" role="group" aria-labelledby="cn-kind-l">${kindBtns()}</div></div>` : ""}
          ${colorField("cn-cor", color0)}
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f">${id && !pinned && !otherItems ? html`<button class="btn danger only-ic" data-del aria-label="Apagar" title="Apagar">${ic("trash")}</button>` : ""}${id ? "" : html`<button type="button" class="btn other" data-outro>${ic("plus")}Adicionar e abrir outro</button>`}<button class="btn primary" data-ok>${ic(id ? "check" : "plus")}${id ? "Salvar" : "Adicionar"}</button></div></div>`,
  });
  const form = $("[data-cn]", entry.dlg), err = $("[data-err]", entry.dlg);
  if (!pinned) cursorNo(form.name, !id);
  // Na nova, o outro grava e deixa a janela limpa, com a próxima cor livre
  const go = async (other = false) => {
    const name = pinned ? old : form.name.value.trim(), color = (form.querySelector("input[name=cor]:checked") || {}).value || color0;
    if (!name) { err.hidden = false; err.textContent = "Dê um nome à categoria."; refuse(form.name); return; }
    if (id && name === old && color === color0) { requestClose(entry, { force: true }); return; }
    try {
      const body = pinned ? { cor: color } : { name, cor: color };
      const res = id ? await API.put(`api/cats/${encodeURIComponent(id)}`, body) : await API.post("api/cats", { ...body, ...(cons ? { kind: "consumiveis" } : {}) });
      setRev(res.rev); applyCats(res.cats, res.consCats || null); derive();
      if (other && !id) {
        refreshAll();
        form.name.value = ""; err.hidden = true;
        const free = form.querySelector(`input[name=cor][value="${freeColor(cons)}"]`);
        if (free) free.checked = true;
        storeFields(entry); // a janela limpa, com a cor nova, é o começo da próxima
        dialogAdded(res.cat.name);
        toast("Adicionado. Pode adicionar o próximo.");
        return;
      }
      if (!id) JAN.salvo = res.cat.name; // O Adicionar do CorrerIA diz «Salvo no InventarIA»
      finalizeThen(entry, () => { refreshAll(); toast(!id ? `${res.cat.name} criada` : name !== old ? "Categoria renomeada" : "Categoria salva"); });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  storeFields(entry); // «Salvar as mudanças?»
  // Trocar o Tipo muda o exemplo do nome e, se a cor não foi escolhida, a cor (a menos usada daquela lista)
  let colorTouched = false;
  form.addEventListener("change", (e) => { if (e.target.name === "cor") colorTouched = true; });
  entry.dlg.addEventListener("click", (e) => {
    const tb = e.target.closest("[data-cn-tipo]");
    if (tb) {
      cons = tb.dataset.cnTipo === "consumiveis";
      $$("[data-cn-tipo]", entry.dlg).forEach((b) => b.setAttribute("aria-pressed", String(b === tb)));
      form.name.placeholder = cons ? "Ex.: Piscina" : "Ex.: Ferramentas";
      if (!colorTouched) { const r = form.querySelector(`input[name=cor][value="${freeColor(cons)}"]`); if (r) r.checked = true; }
      fieldValues(entry.dlg);
    }
    if (e.target.closest("[data-x]")) requestClose(entry);
    if (e.target.closest("[data-ok]")) go();
    if (e.target.closest("[data-outro]")) go(true);
    if (e.target.closest("[data-del]")) finalizeThen(entry, () => deleteCat(id));
  });
}
async function deleteCat(id) {
  const name = CAT[id] || CCAT[id], n = D.catTotals.get(id)?.count || 0;
  if (!name) return;
  const ok = await confirmBox({ title: `Apagar ${name}?`, body: n ? `${plural(n, `${CCAT[id] ? "consumível" : goodsNoun()[0]} vai`, `${CCAT[id] ? "consumíveis" : goodsNoun()[1]} vão`)} para ${asText((CCAT[id] ? CCAT["c-outros"] : CAT.outros) || "Outros")}.` : "", ok: "Apagar categoria", danger: true });
  if (!ok) return;
  try {
    await API.del(`api/cats/${encodeURIComponent(id)}`);
    await loadData(); refreshAll();
    toast(`${name} apagada`);
  } catch (e) { fail(e); }
}
