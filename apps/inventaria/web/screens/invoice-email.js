/* A nota que chegou por e-mail. */
import { API, naoVeio } from "../api/server.js";
import { anexosHtml, anxDe, anxGuardar, anxUrl } from "../components/attachments.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { circulo, notaOn } from "../components/fields.js";
import { dlgT } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { refreshAll } from "../core/render.js";
import { D, S, dataCurta, derive, garOn, setRev, upsertItem } from "../core/state.js";
import { $, $$, ic, money, norm } from "../helpers/format.js";
import { desenhar, html, travar } from "../shared/lit.js";

// a lista das sugestões, com o círculo de marcar (vazia: "")
export function sugLista(it0, sug) {
  const atual = (k) => (k === "comprado_em" ? (+it0.value ? `o valor é de ${dataCurta(it0.valueAt || it0.createdAt)}` : "")
    : k === "valor" ? (+it0.value ? `agora ${money(+it0.value)}` : "agora sem valor")
    : k === "garantia_ate" ? (it0.warranty ? `agora ${dataCurta(it0.warranty)}` : "agora sem garantia") : "vai para os Detalhes");
  const mostra = (k, v) => (k === "valor" ? money(v) : k === "loja" ? v : dataCurta(v));
  const NOMES = [["comprado_em", "Comprado em"], ["valor", "Valor"], ["loja", "Loja"], ...(garOn() ? [["garantia_ate", "Garantia até"]] : [])];
  const ks = NOMES.filter(([k]) => sug[k] !== undefined && sug[k] !== "");
  return ks.length ? html`<ul class="nlist anx-sug">${ks.map(([k, t]) => html`<li><label class="nrow">${circulo({ value: k, checked: true })}
            <span class="anx-sug-t"><b>${t}</b><span>${mostra(k, sug[k])}</span><small>${atual(k)}</small></span></label></li>`)}</ul>` : "";
}
// o Usar os marcados: grava só o que a pessoa deixou marcado e fecha a janela (com o Desfazer)
export async function sugUsar(entry, okB, id, it0, sug) {
  const marcados = $$("input.fcheck:checked", entry.dlg).map((x) => x.value);
  if (!marcados.length) { requestClose(entry, { force: true }); return; }
  const it = D.itemById.get(id) || it0, body = { _base: it.updatedAt }, antes = { value: +it.value || 0, valueAt: it.valueAt || it.createdAt, warranty: it.warranty || "", details: it.details || "" };
  if (marcados.includes("valor")) body.value = sug.valor;
  if (marcados.includes("comprado_em")) body.valueAt = sug.comprado_em;
  if (marcados.includes("garantia_ate")) body.warranty = sug.garantia_ate;
  if (marcados.includes("loja")) body.details = [antes.details, `Loja: ${sug.loja}`].filter(Boolean).join("\n");
  travar(okB);
  try {
    const res = await API.put(`api/items/${encodeURIComponent(id)}`, body);
    setRev(res.rev); upsertItem(res.item); derive(); refreshAll();
    requestClose(entry, { force: true });
    toast("Item atualizado com o anexo", { action: "Desfazer", onAction: async () => {
      const volta = { _base: res.item.updatedAt, value: antes.value, details: antes.details, ...(garOn() ? { warranty: antes.warranty } : {}) };
      if (marcados.includes("comprado_em") || marcados.includes("valor")) volta.valueAt = antes.valueAt;
      try { const r2 = await API.put(`api/items/${encodeURIComponent(id)}`, volta); setRev(r2.rev); upsertItem(r2.item); derive(); refreshAll(); toast("Desfeito"); }
      catch (er) { fail(er); }
    } });
  } catch (er) { okB.disabled = false; fail(er); }
}
// a nota que falta, procurada no Gmail de quem está na tela (o CorrerIA procura). A pessoa toca no e-mail da compra: o PDF vai para os
// Anexos, e o valor, a data e a loja ela confere na mesma janela
export function openNotaEmail(id) {
  const it0 = D.itemById.get(id);
  if (!it0 || !notaOn()) return;
  const quer = it0.brand && !norm(it0.name).includes(norm(it0.brand)) ? `${it0.name} ${it0.brand}` : it0.name;
  const entry = openDialog({
    cls: "modal", label: "Procurar no e-mail",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("mail", "Procurar no e-mail")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-nm><div class="form"><div class="field" data-nm-c><label for="nm-q">O que procurar</label><input id="nm-q" class="input" name="q" maxlength="120" autocomplete="off" value="${quer}"></div>
          <div data-slot="nota" aria-live="polite"></div></div></form>
        <div class="dlg-f"><button type="button" class="btn" data-volta hidden>${ic("back")}Voltar</button><button type="button" class="btn primary" data-ok>${ic("search")}Procurar</button></div></div>`,
  });
  const dlg = entry.dlg, form = $("[data-nm]", dlg), slot = $('[data-slot="nota"]', dlg), okB = $("[data-ok]", dlg), volta = $("[data-volta]", dlg);
  let r = null, sug = null, vez = 0;
  const espera = (txt) => { desenhar(html`<p class="muted anx-lendo"><span class="spin"></span>${txt}</p>`, slot); };
  const linha = (m) => html`<li><button type="button" class="irow" data-email="${m.id}">${ic("mail")}<span class="ib"><span class="nm">${m.assunto || "Sem assunto"}</span>
      <span class="meta"><span class="z">${[m.de, m.dia && dataCurta(m.dia)].filter(Boolean).join(" · ")}</span>${m.arquivos.length ? html`<span class="z">${m.arquivos.join(", ")}</span>` : ""}</span></span></button></li>`;
  const pe = () => { // o pé diz o que dá para fazer agora: procurar ou usar o que a nota diz
    volta.hidden = !sug; $("[data-nm-c]", dlg).hidden = !!sug;
    desenhar(sug ? html`${ic("check")}Usar os marcados` : html`${ic("search")}Procurar`, okB);
    okB.disabled = !!sug && !$("input.fcheck", slot);
  };
  const pintaLista = () => {
    sug = null;
    desenhar(!r ? "" : r.emails.length ? html`<p class="help">Toque no e-mail da compra.</p><ul class="ilist nota-l">${r.emails.map(linha)}</ul>`
      : html`<p class="muted">Nada achado no seu e-mail. Procure pela loja ou pela marca.</p>`, slot);
    pe();
  };
  const procurar = async () => {
    const q = form.q.value.trim(), eu = ++vez;
    if (!q) { form.q.focus(); return; }
    travar(okB); espera("Procurando no seu e-mail…");
    try {
      const res = await API.post(`api/items/${encodeURIComponent(id)}/nota`, { procurar: q });
      if (eu === vez) { r = res; pintaLista(); }
    } catch (e) { if (eu === vez) { okB.disabled = false; desenhar(naoVeio(e, { 'data-nm-denovo': '' }), slot); } }
  };
  const pegar = async (email) => {
    const eu = ++vez;
    travar(okB); espera("Lendo o e-mail…");
    try {
      const res = await API.post(`api/items/${encodeURIComponent(id)}/nota/pegar`, { email });
      const achado = { ...res.sugestoes };
      if (res.guardado) {
        anxGuardar(res.item, res.rev);
        toast("Nota guardada nos anexos", { action: "Desfazer", onAction: async () => {
          const a = anxDe(id, res.guardado);
          if (!a) return;
          try { const r2 = await API.del(anxUrl(id, a)); anxGuardar(r2.item, r2.rev); toast("Desfeito"); } catch (e) { fail(e); }
        } });
      }
      let erro = "";
      if (res.ler) try { Object.assign(achado, (await API.post(`api/items/${encodeURIComponent(id)}/anexos/${res.ler}/ler`)).sugestoes); } catch (e) { erro = e.message; }
      if (eu !== vez || !document.contains(slot)) return;
      sug = achado;
      const lista = sugLista(it0, sug);
      desenhar(html`${res.guardado ? "" : html`<p class="muted">O e-mail não traz a nota em arquivo.</p>`}${erro ? html`<p class="formerr">${erro}</p>` : ""}
          ${lista ? html`<p class="help">Marque o que está certo e toque em Usar os marcados.</p>${lista}` : ""}`, slot);
      pe();
    } catch (e) { if (eu === vez) { pintaLista(); fail(e); } }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); if (!sug) procurar(); });
  dlg.addEventListener("click", (e) => {
    const m = e.target.closest("[data-email]");
    if (e.target.closest("[data-x]")) { vez++; requestClose(entry, { force: true }); }
    else if (m) pegar(m.dataset.email);
    else if (e.target.closest("[data-nm-denovo]")) procurar();
    else if (e.target.closest("[data-volta]")) pintaLista();
    else if (e.target.closest("[data-ok]")) { if (sug) sugUsar(entry, okB, id, it0, sug); else procurar(); }
  });
  procurar();
}
// os vendidos: o recibo da venda numa janela (a linha não tem ficha)
export function openAnexosVendido(id) {
  const v = (S.sold || []).find((x) => x.id === id);
  if (!v) return;
  const entry = openDialog({
    cls: "modal", label: `Anexos de ${v.name}`,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("clip", v.name)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><div class="inews anx-vend">${anexosHtml(v, { vendido: true })}</div></div></div>`,
  });
  entry.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry, { force: true }); });
}
