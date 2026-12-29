/* A etiqueta com o código QR. */
import { API, naoVeio } from "../api/server.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { valoresCampos } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { D, zonesOf, zonesOn } from "../core/state.js";
import { $, COARSE, LS, ic, icTxt, int, plural } from "../helpers/format.js";
import { attrs, desenhar, html, live, pedacos } from "../shared/lit.js";

// ------------------------------------------------------------------ Imprimir etiqueta o nome grande, o código e o QR Code que abre a lista do
// cômodo ou da zona no Home Assistant (o endereço do Atalho no celular), em folhas A4 (o room_label.py). Com as zonas ligadas, uma etiqueta de cada
// uma das marcadas
const ETQ = [["pequena", "Pequena", "6 × 4 cm", 21], ["media", "Média", "10 × 7 cm", 8], ["grande", "Grande", "20 × 14 cm", 2]], ETQ_MAX = 200;
const semProtocolo = (u) => u.replace(/^https?:\/\//, "");
export function openEtiqueta(id, zona = "") {
  const r = D.roomById.get(id);
  if (!r) return;
  const zonas = zonesOn() || zona ? zonesOf(id) : [], guardado = LS.get("etiqueta", {});
  const F = { de: new Set([zona]), tam: ETQ.some(([k]) => k === guardado.tam) ? guardado.tam : "media", n: "1", ends: null, base: "", erro: null };
  const chip = (name, v, rot, on, icone) => html`<label class="chip"><input type="radio" name="${name}" value="${v}" .checked=${live(!!on)}>${icTxt(icone, rot)}</label>`;
  const entry = openDialog({
    cls: "modal narrow", label: "Imprimir etiqueta",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("printer", "Imprimir etiqueta")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-etq><div class="form">
          ${zonas.length ? html`<div class="field"><span class="lbl" id="etq-l-de">${oti("tag")}Etiqueta de</span><div class="pick-grid" role="group" aria-labelledby="etq-l-de" data-etq-de></div></div>` : ""}
          <div class="field"><span class="lbl" id="etq-l-tam">${oti("image")}Tamanho</span>
            <div class="chips grid durs" role="radiogroup" aria-labelledby="etq-l-tam">${ETQ.map(([k, t, m]) => html`<label class="chip etq-tam"><input type="radio" name="etq-tam" value="${k}" .checked=${live(k === F.tam)}>${icTxt("tag", html`${t}<small>${m}</small>`)}</label>`)}</div></div>
          <div class="field"><span class="lbl" id="etq-l-n">${oti("layers")}Quantas</span>
            <div class="chips grid etq-n" role="radiogroup" aria-labelledby="etq-l-n">${["1", "2", "4"].map((n) => chip("etq-n", n, n, n === F.n, "tag"))}${chip("etq-n", "outra", "Outro", false, "edit")}</div>
            <div class="vp-outro" data-etq-outro hidden><input id="etq-n-n" class="input" inputmode="numeric" maxlength="3" autocomplete="off" enterkeyhint="done" placeholder="Ex.: 6" aria-label="Quantas etiquetas"></div>
            <p class="help" data-etq-conta></p></div>
          <div class="field dobravel" data-etq-campo><span class="lbl" id="etq-l-end">${oti("external")}Endereço no QR Code</span><div class="etq-f" data-etq-end></div></div>
        </div></form>
        <div class="dlg-f" data-etq-f></div></div>`,
  });
  const dlg = entry.dlg, outroN = $("#etq-n-n", dlg), de = $("[data-etq-de]", dlg);
  const pintaDe = () => {
    if (!de) return;
    const bt = (v, nome, on, p) => html`<button type="button" class="pk${on ? " on" : ""}${p.cls}" data-etq-z="${v}" aria-pressed="${on}" ${attrs(p.attr)}>${p.ico}<span>${nome}</span></button>`;
    const de1 = (icone) => ({ cls: "", attr: null, ico: ic(icone, "sm") });
    desenhar(pedacos([bt("", "O cômodo todo", F.de.has(""), de1("rooms")), zonas.map((z) => bt(z, z, F.de.has(z), de1("pin"))), zonas.length > 1 ? bt("*", "Todas", F.de.size === zonas.length + 1, de1("checks")) : ""]), de);
  };
  const cada = () => (F.n === "outra" ? (/^\d{1,3}$/.test(outroN.value.trim()) ? +outroN.value : 0) : +F.n);
  const total = () => cada() * F.de.size;
  const href = () => {
    const cs = [...F.de].filter(Boolean), q = new URLSearchParams({ comodo: id, tamanho: F.tam, quantas: String(cada()), endereco: F.base });
    for (const z of cs) q.append("zona", z);
    if (cs.length && F.de.has("")) q.set("inteiro", "1");
    return `api/etiqueta.pdf?${q}`;
  };
  const endHtml = () => {
    if (F.erro) return naoVeio(F.erro, { 'data-etq-de-novo': '' });
    if (!F.ends) return html`<p class="help" role="status">Procurando o endereço do Home Assistant…</p>`;
    if (!F.ends.length) return html`<p>Falta o endereço do Home Assistant, que o QR Code abre.</p>
        <p class="help" style="margin:0">No Home Assistant, preencha a URL em <b>Configurações › Sistema › Rede</b> e abra esta janela de novo.</p>`;
    const um = F.ends.find((e) => e.url === F.base), dica = um.casa ? "O QR Code só abre no Wi-Fi de casa." : "O QR Code abre em casa e fora.";
    return F.ends.length === 1 ? html`<p class="etq-end">${semProtocolo(um.url)}</p><p class="help">${dica}</p>`
      : html`<div class="chips grid etq-ends" role="radiogroup" aria-labelledby="etq-l-end">${F.ends.map((e) => chip("etq-end", e.url, semProtocolo(e.url), e.url === F.base, e.casa ? "home" : "external"))}</div><p class="help">${dica}</p>`;
  };
  // sem o endereço não há QR Code: no lugar das escolhas, só o que fazer
  const semEnd = () => !!F.ends && !F.ends.length;
  const pintaEnd = () => {
    if (semEnd()) { desenhar(endHtml(), $(".form", dlg)); return; }
    const campo = $("[data-etq-campo]", dlg);
    desenhar(endHtml(), $("[data-etq-end]", dlg));
    campo.dataset.valFixo = F.base ? semProtocolo(F.base) : "";
    if (F.erro) { campo.classList.remove("shut"); $(".lbl", campo).setAttribute("aria-expanded", "true"); } // fechado, o erro e o Tentar de novo não apareceriam
  };
  const pinta = () => {
    if (semEnd()) { desenhar(html`<button type="button" class="btn primary" data-x>${ic("check")}Entendi</button>`, $("[data-etq-f]", dlg)); return; }
    const n = total(), porFolha = ETQ.find(([k]) => k === F.tam)[3], ok = n >= 1 && n <= ETQ_MAX, livre = F.n === "outra";
    $("[data-etq-outro]", dlg).hidden = !livre;
    if (livre && outroN.value.trim() && !ok && F.de.size) outroN.setAttribute("aria-invalid", "true"); else outroN.removeAttribute("aria-invalid");
    $("[data-etq-conta]", dlg).textContent = ok ? `${plural(n, "etiqueta", "etiquetas")} em ${plural(Math.ceil(n / porFolha), "folha A4", "folhas A4")}.${F.de.size > 1 && cada() > 1 ? ` São ${int(cada())} de cada.` : ""}`
      : !F.de.size ? "Marque de onde é a etiqueta." : n > ETQ_MAX ? `No máximo ${ETQ_MAX} etiquetas por vez.` : "Quantas etiquetas?";
    desenhar(ok && F.base ? html`<a class="btn primary" data-act="rep-pdf" data-etq-ok href="${href()}" download="etiqueta.pdf">${ic("download")}Baixar PDF</a>`
      : html`<button type="button" class="btn primary" disabled>${ic("download")}Baixar PDF</button>`, $("[data-etq-f]", dlg));
    valoresCampos(dlg);
  };
  const busca = async () => {
    F.erro = F.ends = null; pintaEnd(); pinta();
    try {
      const res = await API.get(`api/etiqueta?aqui=${encodeURIComponent(location.origin)}`);
      F.ends = res.enderecos || [];
      F.base = ((F.ends.find((e) => e.url === guardado.base) || F.ends[0]) || {}).url || "";
    } catch (e) { F.erro = e; }
    if (!dlg.isConnected) return;
    pintaEnd(); pinta();
  };
  dlg.addEventListener("change", (e) => {
    const t = e.target;
    if (t.name === "etq-tam") F.tam = t.value;
    else if (t.name === "etq-n") { F.n = t.value; if (F.n === "outra") { pinta(); if (!COARSE) outroN.focus(); } } // no celular, o teclado só abre no toque no campo
    else if (t.name === "etq-end") { F.base = t.value; pintaEnd(); $("input[name='etq-end']:checked", dlg)?.focus({ preventScroll: true }); }
    pinta();
  });
  dlg.addEventListener("input", (e) => { if (e.target === outroN) pinta(); });
  $("[data-etq]", dlg).addEventListener("submit", (e) => { e.preventDefault(); $("[data-etq-ok]", dlg)?.click(); });
  dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    if (e.target.closest("[data-etq-de-novo]")) { busca(); return; }
    const z = e.target.closest("[data-etq-z]");
    if (z) {
      const v = z.dataset.etqZ, tudo = ["", ...zonas];
      if (v === "*") F.de = new Set(F.de.size === tudo.length ? [zona] : tudo);
      else if (!F.de.delete(v)) F.de.add(v);
      pintaDe(); pinta();
      $(`[data-etq-z="${CSS.escape(v)}"]`, dlg)?.focus({ preventScroll: true });
      return;
    }
    if (e.target.closest("[data-etq-ok]")) { LS.set("etiqueta", { tam: F.tam, base: F.base }); setTimeout(() => requestClose(entry, { force: true }), 0); } // o toque no link baixa (o rep-pdf)
  });
  pintaDe(); busca();
}
