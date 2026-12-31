/* Gravar itens pela tela, um ou vários de uma vez, sempre com o Desfazer. */
import { API } from "../api/server.js";
import { refreshAll } from "../core/render.js";
import { D, derive, setRev, upsertItem } from "../core/state.js";
import { $, $$, ic, icTxt } from "../helpers/format.js";
import { SEL, setSEL } from "../screens/search.js";
import { attrs, html, live, nothing } from "../shared/lit.js";
import { storeFields, openDialog, requestClose } from "./dialog.js";
import { dlgT } from "./item-row.js";
import { fail, toast } from "./toast.js";

export async function putItems(items) {
  const res = await API.post("api/items/bulk", { items });
  setRev(res.rev); res.items.forEach(upsertItem); derive();
  return res.items;
}
export const restoreItems = async (before) => { try { await putItems(before); refreshAll(); } catch (e) { fail(e); } };
export const withUndo = (notice, before) => toast(notice, { action: "Desfazer", onAction: () => restoreItems(before) });
// feita a mudança, os itens ficam desmarcados
export const unmarksAll = () => { if (SEL) setSEL(new Set()); };
// um item: muda, com o aviso; o Desfazer grava o volta por cima do que ele for então
const GOING = new Map();
export function changeItem(it, change, back, notice) {
  // O segundo toque, antes da resposta, é o mesmo pedido: outro iria com a data de antes da mudança, e a resposta era a de outro aparelho
  const key = `${it.id}|${JSON.stringify(change)}`;
  if (!GOING.has(key)) GOING.set(key, writeItem(it, change, back, notice).finally(() => GOING.delete(key)));
  return GOING.get(key);
}
async function writeItem(it, change, back, notice) {
  const writes = async (o, base) => {
    const res = await API.put(`api/items/${encodeURIComponent(it.id)}`, { ...o, _base: base });
    setRev(res.rev); upsertItem(res.item); derive(); refreshAll();
  };
  try {
    await writes(change, it.updatedAt);
    toast(notice, { action: "Desfazer", onAction: async () => { try { await writes(back, D.itemById.get(it.id)?.updatedAt); } catch (e) { fail(e); } } });
  } catch (e) { fail(e); }
}

/* A janela Alterar N itens (também bens, consumíveis e vendas): cada campo começa em Manter (nada muda até escolher outra coisa),
   como no ResolvIA; com o Desfazer e o «Salvar as mudanças?». n: o que se altera, por extenso; campos: o HTML; marca: o data- do
   formulário */
export const KEEP = "__manter__", OTHER = "__outra__";
/** a escolha de um campo; mais: { cor (a da categoria ou do cômodo), fala (o que o leitor de tela diz) } */
export const batchChip = (name, value, label, on = false, iconName = "", { cor: color = "", fala: speech = "" } = {}) => html`<label class="chip${color ? " pk-acc" : ""}" data-accent=${color || nothing}><input aria-label=${speech || nothing} type="radio" name="${name}" value="${value}" .checked=${live(!!on)}>${iconName ? icTxt(iconName, label) : label}</label>`;
export const keepChip = (name) => batchChip(name, KEEP, "Manter", true, "check");
export function batchDialog(n, fields, brand = "bk") {
  const entry = openDialog({
    cls: "modal narrow", label: `Alterar ${n}`,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("edit", `Alterar ${n}`)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" ${attrs({ [`data-${brand}`]: '' })}><div class="form">${fields}</div></form>
        <div class="dlg-f"><button class="btn primary" data-ok disabled>${ic("check")}Aplicar</button></div></div>`,
  });
  const dlg = entry.dlg;
  return { entry, dlg, ok: $("[data-ok]", dlg), val: (name) => { const r = $(`input[name="${name}"]:checked`, dlg); return r ? r.value : KEEP; } };
}
// o Aplicar: muda(i) → o que muda em cada item (vazio: nada); antes(i, mudou) → o que o Desfazer grava; aviso(quantos)
export function applyBatch({ entry, dlg, ok }, its, { muda: change, antes: before, aviso: notice }) {
  let busy = false;
  const go = async () => {
    if (busy || ok.disabled) return;
    busy = true;
    try {
      const todo = its.map((i) => ({ id: i.id, ...change(i) })).filter((x) => Object.keys(x).length > 1);
      if (!todo.length) { requestClose(entry, { force: true }); toast("Nada mudou."); return; }
      const back = todo.map((t) => ({ id: t.id, ...before(D.itemById.get(t.id), t) }));
      const done = await putItems(todo);
      unmarksAll();
      requestClose(entry, { force: true }); refreshAll();
      withUndo(notice(done.length), back);
    } catch (e) { fail(e); }
    finally { busy = false; }
  };
  $("form", dlg).addEventListener("submit", (e) => { e.preventDefault(); go(); });
  storeFields(entry); // «Salvar as mudanças?»
  dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry); if (e.target.closest("[data-ok]")) go(); });
}
// o atalho marcado ou o número escrito ao lado: escrever desmarca os atalhos; apagar volta ao Manter
export function shortcutOrNumber({ dlg, val }, name, other, le, sync) {
  dlg.addEventListener("change", (e) => { if (e.target.name === name && other) other.value = ""; sync(); });
  if (other) other.addEventListener("input", () => {
    $$(`input[name="${name}"]`, dlg).forEach((r) => (r.checked = false));
    if (!other.value.trim()) $(`input[name="${name}"]`, dlg).checked = true; // vazio: Manter
    sync();
  });
  return () => (val(name) !== KEEP ? +val(name) : other && other.value.trim() ? le(other.value) : KEEP);
}
