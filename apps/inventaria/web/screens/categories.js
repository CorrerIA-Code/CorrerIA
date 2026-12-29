/* As categorias. */
import { API, loadData } from "../api/server.js";
import { confirmBox, guardaCampos, openDialog, requestClose } from "../components/dialog.js";
import { valoresCampos } from "../components/fields.js";
import { dlgT, secIc } from "../components/item-row.js";
import { campoBusca } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { CAT, CATS, CCAT, CCATS, applyCats } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { JAN, janelaAdicionou } from "../core/add-window.js";
import { D, bensOn, consOn, derive, itensOn, setRev } from "../core/state.js";
import { campoCor, corCat, corLivre } from "../helpers/colors.js";
import { $, $$, cursorNo, ic, plural } from "../helpers/format.js";
import { emTexto, html, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { FIXED_CATS } from "./item-parts.js";

// -- Categorias: uma tela própria, no menu Mais. Uma linha por categoria, com o ícone na cor dela e quantos itens; o toque abre a janela com o nome
// e a cor; no fim, Nova categoria
export function viewCats() {
  // A Nova categoria só na lista em que o + da barra não cria (o openAddMenu: a da casa; só com os consumíveis, a deles), ou numa lista vazia: a
  // Nova categoria fica só no alto (o + da barra, o Adicionar do computador e o F2), que pergunta de qual lista (openCatName); no fim, só numa lista
  // vazia. Desfaz a 1.122.8 (a Nova categoria no fim das duas listas)
  const linhas = (pares, cons) => pedacos([pares.map(([k, v]) => {
    const n = D.catTotals.get(k)?.count || 0;
    return html`<button type="button" class="catrow" data-resultado data-act="cat-open" data-cat="${k}"><span class="cat-tile" data-accent="${corCat(k)}">${ic("tag")}</span>
        <span class="mb"><b>${v}</b><span>${n ? plural(n, cons ? "consumível" : "item", cons ? "consumíveis" : "itens") : cons ? "Nenhum consumível" : "Nenhum item"}</span></span>${ic("chev", "sm")}</button>`;
  }), !pares.length ? html`<div class="nova-fim"><button type="button" class="btn nova nova-cat" data-act="cat-new" data-kind=${cons ? 'consumiveis' : nothing}>${ic("plus")}Nova categoria</button></div>` : ""]);
  // Ao lado da busca; com um cartão só (sem os consumíveis), aparece também (data-min="1")
  const dobrar = html`<button type="button" class="dobrar-tudo" data-cabecas="section.panel > h2 > .fold-btn" data-escopo=".mscreen.cats" data-min="1" hidden></button>`;
  return html`${campoBusca("cats", "Procurar categoria", dobrar)}
    <section class="panel" id="p-cats">
      <h2>${secIc("tag")}Categorias de itens <span class="cnt">${CATS.length}</span></h2>
      <div class="catlist" data-resultados>${linhas(CATS, false)}</div>
    </section>
    ${consOn() ? html`<section class="panel" id="p-cats-cons">
      <h2>${secIc("drop")}Categorias dos consumíveis <span class="cnt">${CCATS.length}</span></h2>
      <div class="catlist">${linhas(CCATS, true)}</div>
    </section>` : ""}`;
}
// a janela de uma categoria (nova, ou a que foi tocada): o nome e a cor; Apagar fica embaixo, à esquerda. As fixas (Eletrônicos,
// Utilidades e Veículos: as novidades e os recursos) mudam só a cor; Outros não se apaga. kind "consumiveis": uma dos consumíveis
export function openCatName(id = null, kind = "") {
  let cons = kind === "consumiveis" || !!(id && CCAT[id]);
  const old = id ? CAT[id] || CCAT[id] : "", fixa = !!id && FIXED_CATS.includes(id), outros = id === "outros" || id === "c-outros";
  const cor0 = id ? corCat(id) : corLivre(cons);
  // A nova, com os itens (ou os bens) e os consumíveis em uso, escolhe a lista (o Tipo); de início, a do kind
  const escolhe = !id && consOn() && (itensOn() || bensOn());
  const tipoBtns = () => pedacos([["", "tag", "Itens"], ["consumiveis", "drop", "Consumíveis"]].map(([k, i, t]) =>
    html`<button type="button" data-cn-tipo="${k}" aria-pressed="${(k === "consumiveis") === cons}">${ic(i, "sm")}<span>${t}</span></button>`));
  const entry = openDialog({
    cls: "modal narrow", label: id ? "Editar categoria" : "Nova categoria",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("tag", id ? "Editar categoria" : "Nova categoria")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-cn><div class="dobrar-linha dt-janela"><button type="button" class="dobrar-tudo" data-cabecas=".field.dobravel > [aria-expanded]" data-escopo="^.dlg-b" data-min="1" tabindex="-1" hidden></button></div><div class="form">
          ${fixa ? html`<div><p class="news-of">${old}</p><p class="help">As novidades e os recursos usam esta categoria: o nome não muda.</p></div>`
          : html`<div class="field"><label for="cn-name">Nome</label><textarea id="cn-name" class="input grow" rows="1" name="name" aria-required="true" maxlength="60" placeholder="${cons ? "Ex.: Piscina" : "Ex.: Ferramentas"}" autocomplete="off" .value=${valorVivo(old)}></textarea></div>`}
          ${escolhe ? html`<div class="field"><span class="lbl" id="cn-tipo-l">Tipo</span><div class="seg cn-tipo" role="group" aria-labelledby="cn-tipo-l">${tipoBtns()}</div></div>` : ""}
          ${campoCor("cn-cor", cor0)}
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f">${id && !fixa && !outros ? html`<button class="btn danger so-ic" data-del aria-label="Apagar" title="Apagar">${ic("trash")}</button>` : ""}${id ? "" : html`<button type="button" class="btn outro" data-outro>${ic("plus")}Adicionar e abrir outro</button>`}<button class="btn primary" data-ok>${ic(id ? "check" : "plus")}${id ? "Salvar" : "Adicionar"}</button></div></div>`,
  });
  const form = $("[data-cn]", entry.dlg), err = $("[data-err]", entry.dlg);
  if (!fixa) cursorNo(form.name, !id);
  // Na nova, o outro grava e deixa a janela limpa, com a próxima cor livre
  const go = async (outro = false) => {
    const name = fixa ? old : form.name.value.trim(), cor = (form.querySelector("input[name=cor]:checked") || {}).value || cor0;
    if (!name) { err.hidden = false; err.textContent = "Dê um nome à categoria."; recusar(form.name); return; }
    if (id && name === old && cor === cor0) { requestClose(entry, { force: true }); return; }
    try {
      const corpo = fixa ? { cor } : { name, cor };
      const res = id ? await API.put(`api/cats/${encodeURIComponent(id)}`, corpo) : await API.post("api/cats", { ...corpo, ...(cons ? { kind: "consumiveis" } : {}) });
      setRev(res.rev); applyCats(res.cats, res.consCats || null); derive();
      if (outro && !id) {
        refreshAll();
        form.name.value = ""; err.hidden = true;
        const livre = form.querySelector(`input[name=cor][value="${corLivre(cons)}"]`);
        if (livre) livre.checked = true;
        janelaAdicionou(res.cat.name);
        toast("Adicionado. Pode adicionar o próximo.");
        return;
      }
      if (!id) JAN.salvo = res.cat.name; // O Adicionar do CorrerIA diz «Salvo no InventarIA»
      finalizeThen(entry, () => { refreshAll(); toast(!id ? `${res.cat.name} criada` : name !== old ? "Categoria renomeada" : "Categoria salva"); });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  guardaCampos(entry); // «Salvar as mudanças?»
  // Trocar o Tipo muda o exemplo do nome e, se a cor não foi escolhida, a cor (a menos usada daquela lista)
  let corMexida = false;
  form.addEventListener("change", (e) => { if (e.target.name === "cor") corMexida = true; });
  entry.dlg.addEventListener("click", (e) => {
    const tb = e.target.closest("[data-cn-tipo]");
    if (tb) {
      cons = tb.dataset.cnTipo === "consumiveis";
      $$("[data-cn-tipo]", entry.dlg).forEach((b) => b.setAttribute("aria-pressed", String(b === tb)));
      form.name.placeholder = cons ? "Ex.: Piscina" : "Ex.: Ferramentas";
      if (!corMexida) { const r = form.querySelector(`input[name=cor][value="${corLivre(cons)}"]`); if (r) r.checked = true; }
      valoresCampos(entry.dlg);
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
  const ok = await confirmBox({ title: `Apagar ${name}?`, body: n ? `${plural(n, "item vai", "itens vão")} para ${emTexto((CCAT[id] ? CCAT["c-outros"] : CAT.outros) || "Outros")}.` : "", ok: "Apagar categoria", danger: true });
  if (!ok) return;
  try {
    await API.del(`api/cats/${encodeURIComponent(id)}`);
    await loadData(); refreshAll();
    toast(`${name} apagada`);
  } catch (e) { fail(e); }
}
