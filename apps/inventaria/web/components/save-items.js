/* Gravar itens pela tela, um ou vários de uma vez, sempre com o Desfazer. */
import { API } from "../api/server.js";
import { refreshAll } from "../core/render.js";
import { D, derive, setRev, upsertItem } from "../core/state.js";
import { $, $$, ic, icTxt } from "../helpers/format.js";
import { SEL, setSEL } from "../screens/search.js";
import { attrs, html, live, nothing } from "../shared/lit.js";
import { guardaCampos, openDialog, requestClose } from "./dialog.js";
import { dlgT } from "./item-row.js";
import { fail, toast } from "./toast.js";

export async function poeItens(items) {
  const res = await API.post("api/items/bulk", { items });
  setRev(res.rev); res.items.forEach(upsertItem); derive();
  return res.items;
}
export const voltaItens = async (antes) => { try { await poeItens(antes); refreshAll(); } catch (e) { fail(e); } };
export const comDesfazer = (aviso, antes) => toast(aviso, { action: "Desfazer", onAction: () => voltaItens(antes) });
// feita a mudança, os itens ficam desmarcados
export const desmarcaTodos = () => { if (SEL) setSEL(new Set()); };
// um item: muda, com o aviso; o Desfazer grava o volta por cima do que ele for então
export async function mudaItem(it, muda, volta, aviso) {
  const grava = async (o, base) => {
    const res = await API.put(`api/items/${encodeURIComponent(it.id)}`, { ...o, _base: base });
    setRev(res.rev); upsertItem(res.item); derive(); refreshAll();
  };
  try {
    await grava(muda, it.updatedAt);
    toast(aviso, { action: "Desfazer", onAction: async () => { try { await grava(volta, D.itemById.get(it.id)?.updatedAt); } catch (e) { fail(e); } } });
  } catch (e) { fail(e); }
}

/* A janela Alterar N itens (também bens, consumíveis e vendas): cada campo começa em Manter (nada muda até escolher outra coisa),
   como no ResolvIA; com o Desfazer e o «Salvar as mudanças?». n: o que se altera, por extenso; campos: o HTML; marca: o data- do
   formulário */
export const KEEP = "__manter__", OTHER = "__outra__";
/** a escolha de um campo; mais: { cor (a da categoria ou do cômodo), fala (o que o leitor de tela diz) } */
export const chipLote = (name, value, label, on = false, icone = "", { cor = "", fala = "" } = {}) => html`<label class="chip${cor ? " pk-acc" : ""}" data-accent=${cor || nothing}><input aria-label=${fala || nothing} type="radio" name="${name}" value="${value}" .checked=${live(!!on)}>${icone ? icTxt(icone, label) : label}</label>`;
export const chipManter = (name) => chipLote(name, KEEP, "Manter", true, "check");
export function janelaLote(n, campos, marca = "bk") {
  const entry = openDialog({
    cls: "modal narrow", label: `Alterar ${n}`,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("edit", `Alterar ${n}`)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" ${attrs({ [`data-${marca}`]: '' })}><div class="form">${campos}</div></form>
        <div class="dlg-f"><button class="btn primary" data-ok disabled>${ic("check")}Aplicar</button></div></div>`,
  });
  const dlg = entry.dlg;
  return { entry, dlg, ok: $("[data-ok]", dlg), val: (name) => { const r = $(`input[name="${name}"]:checked`, dlg); return r ? r.value : KEEP; } };
}
// o Aplicar: muda(i) → o que muda em cada item (vazio: nada); antes(i, mudou) → o que o Desfazer grava; aviso(quantos)
export function aplicaLote({ entry, dlg, ok }, its, { muda, antes, aviso }) {
  let busy = false;
  const go = async () => {
    if (busy || ok.disabled) return;
    busy = true;
    try {
      const todo = its.map((i) => ({ id: i.id, ...muda(i) })).filter((x) => Object.keys(x).length > 1);
      if (!todo.length) { requestClose(entry, { force: true }); toast("Nada mudou."); return; }
      const volta = todo.map((t) => ({ id: t.id, ...antes(D.itemById.get(t.id), t) }));
      const feitos = await poeItens(todo);
      desmarcaTodos();
      requestClose(entry, { force: true }); refreshAll();
      comDesfazer(aviso(feitos.length), volta);
    } catch (e) { fail(e); }
    finally { busy = false; }
  };
  $("form", dlg).addEventListener("submit", (e) => { e.preventDefault(); go(); });
  guardaCampos(entry); // «Salvar as mudanças?»
  dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry); if (e.target.closest("[data-ok]")) go(); });
}
// o atalho marcado ou o número escrito ao lado: escrever desmarca os atalhos; apagar volta ao Manter
export function atalhoOuNumero({ dlg, val }, name, outro, le, sync) {
  dlg.addEventListener("change", (e) => { if (e.target.name === name && outro) outro.value = ""; sync(); });
  if (outro) outro.addEventListener("input", () => {
    $$(`input[name="${name}"]`, dlg).forEach((r) => (r.checked = false));
    if (!outro.value.trim()) $(`input[name="${name}"]`, dlg).checked = true; // vazio: Manter
    sync();
  });
  return () => (val(name) !== KEEP ? +val(name) : outro && outro.value.trim() ? le(outro.value) : KEEP);
}
