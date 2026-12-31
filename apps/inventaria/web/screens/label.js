/* A etiqueta com o código QR. */
import { API, didNotCome } from "../api/server.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { fieldValues } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { D, zonesOf, zonesOn } from "../core/state.js";
import { $, COARSE, LS, ic, icTxt, int, plural } from "../helpers/format.js";
import { attrs, draw, html, live, chunks } from "../shared/lit.js";

// ------------------------------------------------------------------ Imprimir etiqueta o nome grande, o código e o QR Code que abre a lista do
// cômodo ou da zona no Home Assistant (o endereço do Atalho no celular), em folhas A4 (o room_label.py). Com as zonas ligadas, uma etiqueta de cada
// uma das marcadas
const ETQ = [["pequena", "Pequena", "6 × 4 cm", 21], ["media", "Média", "10 × 7 cm", 8], ["grande", "Grande", "20 × 14 cm", 2]], ETQ_MAX = 5000;
const noProtocol = (u) => u.replace(/^https?:\/\//, "");
export function openTag(id, zone = "") {
  const r = D.roomById.get(id);
  if (!r) return;
  const zoneList = zonesOn() || zone ? zonesOf(id) : [], kept = LS.get("etiqueta", {});
  const F = { de: new Set([zone]), tam: ETQ.some(([k]) => k === kept.tam) ? kept.tam : "media", n: "1", ends: null, base: "", erro: null };
  const chip = (name, v, labelText, on, iconName) => html`<label class="chip"><input type="radio" name="${name}" value="${v}" .checked=${live(!!on)}>${icTxt(iconName, labelText)}</label>`;
  const entry = openDialog({
    cls: "modal narrow", label: "Imprimir etiqueta",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("printer", "Imprimir etiqueta")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-etq><div class="form">
          ${zoneList.length ? html`<div class="field"><span class="lbl" id="label-l-from">${oti("tag")}Etiqueta de</span><div class="pick-grid" role="group" aria-labelledby="label-l-from" data-etq-de></div></div>` : ""}
          <div class="field"><span class="lbl" id="label-l-size">${oti("image")}Tamanho</span>
            <div class="chips grid durs" role="radiogroup" aria-labelledby="label-l-size">${ETQ.map(([k, t, m]) => html`<label class="chip label-size"><input type="radio" name="etq-tam" value="${k}" .checked=${live(k === F.tam)}>${icTxt("tag", html`${t}<small>${m}</small>`)}</label>`)}</div></div>
          <div class="field"><span class="lbl" id="label-l-n">${oti("layers")}Quantas</span>
            <div class="chips grid label-n" role="radiogroup" aria-labelledby="label-l-n">${["1", "2", "4"].map((n) => chip("etq-n", n, n, n === F.n, "tag"))}${chip("etq-n", "outra", "Outro", false, "edit")}</div>
            <div class="sale-price-other" data-etq-outro hidden><input id="label-n-n" class="input" inputmode="numeric" maxlength="4" autocomplete="off" enterkeyhint="done" placeholder="Ex.: 6" aria-label="Quantas etiquetas"></div>
            <p class="help" data-etq-conta></p></div>
          <div class="field foldable" data-etq-campo><span class="lbl" id="label-l-end">${oti("external")}Endereço no QR Code</span><div class="label-f" data-etq-end></div></div>
        </div></form>
        <div class="dlg-f" data-etq-f></div></div>`,
  });
  const dlg = entry.dlg, otherN = $("#label-n-n", dlg), src = $("[data-etq-de]", dlg);
  const renderOf = () => {
    if (!src) return;
    const bt = (v, name, on, p) => html`<button type="button" class="pk${on ? " on" : ""}${p.cls}" data-etq-z="${v}" aria-pressed="${on}" ${attrs(p.attr)}>${p.ico}<span>${name}</span></button>`;
    const src1 = (iconName) => ({ cls: "", attr: null, ico: ic(iconName, "sm") });
    draw(chunks([bt("", "O cômodo todo", F.de.has(""), src1("rooms")), zoneList.map((z) => bt(z, z, F.de.has(z), src1("pin"))), zoneList.length > 1 ? bt("*", "Todas", F.de.size === zoneList.length + 1, src1("checks")) : ""]), src);
  };
  const each = () => (F.n === "outra" ? (/^\d{1,4}$/.test(otherN.value.trim()) ? +otherN.value : 0) : +F.n);
  const total = () => each() * F.de.size;
  const href = () => {
    const cs = [...F.de].filter(Boolean), q = new URLSearchParams({ comodo: id, tamanho: F.tam, quantas: String(each()), endereco: F.base });
    for (const z of cs) q.append("zona", z);
    if (cs.length && F.de.has("")) q.set("inteiro", "1");
    return `api/etiqueta.pdf?${q}`;
  };
  const endHtml = () => {
    if (F.erro) return didNotCome(F.erro, { 'data-etq-de-novo': '' });
    if (!F.ends) return html`<p class="help" role="status">Procurando o endereço do Home Assistant…</p>`;
    if (!F.ends.length) return html`<p>Falta o endereço do Home Assistant, que o QR Code abre.</p>
        <p class="help" style="margin:0">No Home Assistant, preencha a URL em <b>Configurações › Sistema › Rede</b> e abra esta janela de novo.</p>`;
    const one = F.ends.find((e) => e.url === F.base), hint = one.casa ? "O QR Code só abre no Wi-Fi de casa." : "O QR Code abre em casa e fora.";
    return F.ends.length === 1 ? html`<p class="label-end">${noProtocol(one.url)}</p><p class="help">${hint}</p>`
      : html`<div class="chips grid label-ends" role="radiogroup" aria-labelledby="label-l-end">${F.ends.map((e) => chip("etq-end", e.url, noProtocol(e.url), e.url === F.base, e.casa ? "home" : "external"))}</div><p class="help">${hint}</p>`;
  };
  // sem o endereço não há QR Code: no lugar das escolhas, só o que fazer
  const noAddr = () => !!F.ends && !F.ends.length;
  const renderEnd = () => {
    if (noAddr()) { draw(endHtml(), $(".form", dlg)); return; }
    const field = $("[data-etq-campo]", dlg);
    draw(endHtml(), $("[data-etq-end]", dlg));
    field.dataset.valFixo = F.base ? noProtocol(F.base) : "";
    if (F.erro) { field.classList.remove("shut"); $(".lbl", field).setAttribute("aria-expanded", "true"); } // fechado, o erro e o Tentar de novo não apareceriam
  };
  const paint = () => {
    if (noAddr()) { draw(html`<button type="button" class="btn primary" data-x>${ic("check")}Entendi</button>`, $("[data-etq-f]", dlg)); return; }
    const n = total(), bySheet = ETQ.find(([k]) => k === F.tam)[3], ok = n >= 1 && n <= ETQ_MAX, free = F.n === "outra";
    $("[data-etq-outro]", dlg).hidden = !free;
    if (free && otherN.value.trim() && !ok && F.de.size) otherN.setAttribute("aria-invalid", "true"); else otherN.removeAttribute("aria-invalid");
    $("[data-etq-conta]", dlg).textContent = ok ? `${plural(n, "etiqueta", "etiquetas")} em ${plural(Math.ceil(n / bySheet), "folha A4", "folhas A4")}.${F.de.size > 1 && each() > 1 ? ` São ${int(each())} de cada.` : ""}`
      : !F.de.size ? "Marque de onde é a etiqueta." : n > ETQ_MAX ? `No máximo ${ETQ_MAX} etiquetas por vez.` : "Quantas etiquetas?";
    draw(ok && F.base ? html`<a class="btn primary" data-act="rep-pdf" data-etq-ok href="${href()}" download="etiqueta.pdf">${ic("download")}Baixar PDF</a>`
      : html`<button type="button" class="btn primary" disabled>${ic("download")}Baixar PDF</button>`, $("[data-etq-f]", dlg));
    fieldValues(dlg);
  };
  const search = async () => {
    F.erro = F.ends = null; renderEnd(); paint();
    try {
      const res = await API.get(`api/etiqueta?aqui=${encodeURIComponent(location.origin)}`);
      F.ends = res.enderecos || [];
      F.base = ((F.ends.find((e) => e.url === kept.base) || F.ends[0]) || {}).url || "";
    } catch (e) { F.erro = e; }
    if (!dlg.isConnected) return;
    renderEnd(); paint();
  };
  dlg.addEventListener("change", (e) => {
    const t = e.target;
    if (t.name === "etq-tam") F.tam = t.value;
    else if (t.name === "etq-n") { F.n = t.value; if (F.n === "outra") { paint(); if (!COARSE) otherN.focus(); } } // no celular, o teclado só abre no toque no campo
    else if (t.name === "etq-end") { F.base = t.value; renderEnd(); $("input[name='etq-end']:checked", dlg)?.focus({ preventScroll: true }); }
    paint();
  });
  dlg.addEventListener("input", (e) => { if (e.target === otherN) paint(); });
  $("[data-etq]", dlg).addEventListener("submit", (e) => { e.preventDefault(); $("[data-etq-ok]", dlg)?.click(); });
  dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    if (e.target.closest("[data-etq-de-novo]")) { search(); return; }
    const z = e.target.closest("[data-etq-z]");
    if (z) {
      const v = z.dataset.etqZ, everything = ["", ...zoneList];
      if (v === "*") F.de = new Set(F.de.size === everything.length ? [zone] : everything);
      else if (!F.de.delete(v)) F.de.add(v);
      renderOf(); paint();
      $(`[data-etq-z="${CSS.escape(v)}"]`, dlg)?.focus({ preventScroll: true });
      return;
    }
    if (e.target.closest("[data-etq-ok]")) { LS.set("etiqueta", { tam: F.tam, base: F.base }); setTimeout(() => requestClose(entry, { force: true }), 0); } // o toque no link baixa (o rep-pdf)
  });
  renderOf(); search();
}
