/* A nota que chegou por e-mail. */
import { API, didNotCome } from "../api/server.js";
import { attachmentsHtml, attOf, attStore, attUrl } from "../components/attachments.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { circleShape, invoiceOn } from "../components/fields.js";
import { dlgT } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { refreshAll } from "../core/render.js";
import { D, S, shortDate, derive, warOn, setRev, upsertItem } from "../core/state.js";
import { $, $$, ic, money, norm } from "../helpers/format.js";
import { draw, html, travar } from "../shared/lit.js";
import { NAME } from "../shared/text-sizes.js";

// a lista das sugestões, com o círculo de marcar (vazia: "")
export function sugList(it0, sug) {
  const current = (k) => (k === "comprado_em" ? (+it0.value ? `o valor é de ${shortDate(it0.valueAt || it0.createdAt)}` : "")
    : k === "valor" ? (+it0.value ? `agora ${money(+it0.value)}` : "agora sem valor")
    : k === "garantia_ate" ? (it0.warranty ? `agora ${shortDate(it0.warranty)}` : "agora sem garantia") : "vai para os Detalhes");
  const shows = (k, v) => (k === "valor" ? money(v) : k === "loja" ? v : shortDate(v));
  const NAMES = [["comprado_em", "Comprado em"], ["valor", "Valor"], ["loja", "Loja"], ...(warOn() ? [["garantia_ate", "Garantia até"]] : [])];
  const ks = NAMES.filter(([k]) => sug[k] !== undefined && sug[k] !== "");
  return ks.length ? html`<ul class="nlist attachment-sug">${ks.map(([k, t]) => html`<li><label class="nrow">${circleShape({ value: k, checked: true })}
            <span class="attachment-sug-t"><b>${t}</b><span>${shows(k, sug[k])}</span><small>${current(k)}</small></span></label></li>`)}</ul>` : "";
}
// o Usar os marcados: grava só o que a pessoa deixou marcado e fecha a janela (com o Desfazer)
export async function sugUse(entry, okB, id, it0, sug) {
  const markedItems = $$("input.fcheck:checked", entry.dlg).map((x) => x.value);
  if (!markedItems.length) { requestClose(entry, { force: true }); return; }
  const it = D.itemById.get(id) || it0, body = { _base: it.updatedAt }, before = { value: +it.value || 0, valueAt: it.valueAt || it.createdAt, warranty: it.warranty || "", details: it.details || "" };
  if (markedItems.includes("valor")) body.value = sug.valor;
  if (markedItems.includes("comprado_em")) body.valueAt = sug.comprado_em;
  if (markedItems.includes("garantia_ate")) body.warranty = sug.garantia_ate;
  if (markedItems.includes("loja")) body.details = [before.details, `Loja: ${sug.loja}`].filter(Boolean).join("\n");
  travar(okB);
  try {
    const res = await API.put(`api/items/${encodeURIComponent(id)}`, body);
    setRev(res.rev); upsertItem(res.item); derive(); refreshAll();
    requestClose(entry, { force: true });
    toast("Item atualizado com o anexo", { action: "Desfazer", onAction: async () => {
      const back = { _base: res.item.updatedAt, value: before.value, details: before.details, ...(warOn() ? { warranty: before.warranty } : {}) };
      if (markedItems.includes("comprado_em") || markedItems.includes("valor")) back.valueAt = before.valueAt;
      try { const r2 = await API.put(`api/items/${encodeURIComponent(id)}`, back); setRev(r2.rev); upsertItem(r2.item); derive(); refreshAll(); toast("Desfeito"); }
      catch (er) { fail(er); }
    } });
  } catch (er) { okB.disabled = false; fail(er); }
}
// a nota que falta, procurada no Gmail de quem está na tela (o CorrerIA procura). A pessoa toca no e-mail da compra: o PDF vai para os
// Anexos, e o valor, a data e a loja ela confere na mesma janela
export function openEmailInvoice(id) {
  const it0 = D.itemById.get(id);
  if (!it0 || !invoiceOn()) return;
  const wants = it0.brand && !norm(it0.name).includes(norm(it0.brand)) ? `${it0.name} ${it0.brand}` : it0.name;
  const entry = openDialog({
    cls: "modal", label: "Procurar no e-mail",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("mail", "Procurar no e-mail")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-nm><div class="form"><div class="field" data-nm-c><label for="nm-q">O que procurar</label><input id="nm-q" class="input" name="q" maxlength="${NAME}" autocomplete="off" value="${wants}"></div>
          <div data-slot="nota" aria-live="polite"></div></div></form>
        <div class="dlg-f"><button type="button" class="btn" data-volta hidden>${ic("back")}Voltar</button><button type="button" class="btn primary" data-ok>${ic("search")}Procurar</button></div></div>`,
  });
  const dlg = entry.dlg, form = $("[data-nm]", dlg), slot = $('[data-slot="nota"]', dlg), okB = $("[data-ok]", dlg), back = $("[data-volta]", dlg);
  let r = null, sug = null, occasion = 0;
  const waits = (txt) => { draw(html`<p class="muted attachment-reading"><span class="spin"></span>${txt}</p>`, slot); };
  const row = (m) => html`<li><button type="button" class="irow" data-email="${m.id}">${ic("mail")}<span class="ib"><span class="nm">${m.assunto || "Sem assunto"}</span>
      <span class="meta"><span class="z">${[m.de, m.dia && shortDate(m.dia)].filter(Boolean).join(" · ")}</span>${m.arquivos.length ? html`<span class="z">${m.arquivos.join(", ")}</span>` : ""}</span></span></button></li>`;
  const foot = () => { // o pé diz o que dá para fazer agora: procurar ou usar o que a nota diz
    back.hidden = !sug; $("[data-nm-c]", dlg).hidden = !!sug;
    draw(sug ? html`${ic("check")}Usar os marcados` : html`${ic("search")}Procurar`, okB);
    okB.disabled = !!sug && !$("input.fcheck", slot);
  };
  const renderList = () => {
    sug = null;
    draw(!r ? "" : r.emails.length ? html`<p class="help">Toque no e-mail da compra.</p><ul class="ilist note-l">${r.emails.map(row)}</ul>`
      : html`<p class="muted">Nada achado no seu e-mail. Procure pela loja ou pela marca.</p>`, slot);
    foot();
  };
  const searchFor = async () => {
    const q = form.q.value.trim(), me = ++occasion;
    if (!q) { form.q.focus(); return; }
    travar(okB); waits("Procurando no seu e-mail…");
    try {
      const res = await API.post(`api/items/${encodeURIComponent(id)}/nota`, { procurar: q });
      if (me === occasion) { r = res; renderList(); }
    } catch (e) { if (me === occasion) { okB.disabled = false; draw(didNotCome(e, { 'data-nm-denovo': '' }), slot); } }
  };
  const getItem = async (email) => {
    const me = ++occasion;
    travar(okB); waits("Lendo o e-mail…");
    try {
      const res = await API.post(`api/items/${encodeURIComponent(id)}/nota/pegar`, { email });
      const found = { ...res.sugestoes };
      if (res.guardado) {
        attStore(res.item, res.rev);
        toast("Nota guardada nos anexos", { action: "Desfazer", onAction: async () => {
          const a = attOf(id, res.guardado);
          if (!a) return;
          try { const r2 = await API.del(attUrl(id, a)); attStore(r2.item, r2.rev); toast("Desfeito"); } catch (e) { fail(e); }
        } });
      }
      let error = "";
      if (res.ler) try { Object.assign(found, (await API.post(`api/items/${encodeURIComponent(id)}/anexos/${res.ler}/ler`)).sugestoes); } catch (e) { error = e.message; }
      if (me !== occasion || !document.contains(slot)) return;
      sug = found;
      const itemList = sugList(it0, sug);
      draw(html`${res.guardado ? "" : html`<p class="muted">O e-mail não traz a nota em arquivo.</p>`}${error ? html`<p class="formerr">${error}</p>` : ""}
          ${itemList ? html`<p class="help">Marque o que está certo e toque em Usar os marcados.</p>${itemList}` : ""}`, slot);
      foot();
    } catch (e) { if (me === occasion) { renderList(); fail(e); } }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); if (!sug) searchFor(); });
  dlg.addEventListener("click", (e) => {
    const m = e.target.closest("[data-email]");
    if (e.target.closest("[data-x]")) { occasion++; requestClose(entry, { force: true }); }
    else if (m) getItem(m.dataset.email);
    else if (e.target.closest("[data-nm-denovo]")) searchFor();
    else if (e.target.closest("[data-volta]")) renderList();
    else if (e.target.closest("[data-ok]")) { if (sug) sugUse(entry, okB, id, it0, sug); else searchFor(); }
  });
  searchFor();
}
// os vendidos: o recibo da venda numa janela (a linha não tem ficha)
export function openSoldAttachments(id) {
  const v = (S.sold || []).find((x) => x.id === id);
  if (!v) return;
  const entry = openDialog({
    cls: "modal", label: `Anexos de ${v.name}`,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("clip", v.name)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><div class="inews attachment-sale">${attachmentsHtml(v, { vendido: true })}</div></div></div>`,
  });
  entry.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry, { force: true }); });
}
