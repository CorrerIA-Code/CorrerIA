/* As escolhas em botões e mudar um item de lugar. */
import { API } from "../api/server.js";
import { refreshAll } from "../core/render.js";
import { BENS_NEW, CONS_NEW, D, derive, realRoom, roomOptions, setRev, upsertItem, zonesOf, zonesOn } from "../core/state.js";
import { corCat, corRoom, pontoCat, pontoRoom } from "../helpers/colors.js";
import { $, ic } from "../helpers/format.js";
import { attrs, desenhar, html, pedacos, renderInto, valorVivo } from "../shared/lit.js";
import { openDialog, requestClose } from "./dialog.js";
import { valoresCampos } from "./fields.js";
import { dlgT, oti } from "./item-row.js";
import { fail, toast } from "./toast.js";

// O Cômodo e a Categoria de uma janela são um botão por opção, em duas colunas. A caixa de seleção continua no formulário (quem guarda o valor é
// ela), fora da vista. Também no Mover e no Identificar com IA.
export const campoEscolha = (id, name, rot, ops, grade = "pick-grid") => html`<div class="field"><span class="lbl" id="${id}-l">${rot}</span><select id="${id}" class="select fora" name="${name}" tabindex="-1" aria-hidden="true" aria-labelledby="${id}-l">${ops}</select><div class="${grade}" id="${id}-g" role="group" aria-labelledby="${id}-l"></div></div>`;
const escolhas = (sel, qual) => pedacos([...sel.options].filter((o) => o.value).map((o) => {
  const area = o.value === BENS_NEW || (D.bens && o.value === D.bens.id) ? "home" : o.value === CONS_NEW || (D.cons && o.value === D.cons.id) ? "drop" : "";
  // O cômodo também, com a cor dele (corRoom); a área Bens e a Consumíveis, com o ícone
  const cor = qual === "cat" ? corCat(o.value) : area ? "" : corRoom(o.value), icone = cor ? "" : area || "rooms";
  const on = o.value === sel.value;
  // A categoria marcada no fundo da cor dela (data-accent no botão dá o --a da categoria), como as listas do ResolvIA; o resto da tela, na cor do
  // app
  const acc = icone ? null : { 'data-accent': cor };
  return html`<button type="button" class="pk${on ? " on" : ""}${icone ? "" : " pk-acc"}" data-escolha="${qual}" data-v="${o.value}" aria-pressed="${on}" ${attrs(acc)}>${icone ? ic(icone, "sm") : qual === "cat" ? pontoCat(o.value) : pontoRoom(o.value)}<span>${o.textContent}</span></button>`;
}));
// o Tipo de um bem: três botões numa fileira, com o ícone de cada um
export const botaoTipo = (k, on, attr) => html`<button type="button" ${attrs(attr)} data-v="${k}" aria-pressed="${on}">${ic({ imoveis: "home", veiculos: "car" }[k] || "gem", "sm")}${{ imoveis: "Imóvel", veiculos: "Veículo" }[k] || "Outro"}</button>`;
export const pintaEscolhas = (form) => {
  for (const q of ["room", "cat"]) {
    const sel = form[q], g = sel && $(`#${sel.id}-g`, form);
    if (g) desenhar(g.matches(".tipo") ? pedacos([...sel.options].map((o) => botaoTipo(o.value, o.value === sel.value, { 'data-escolha': q }))) : escolhas(sel, q), g);
  }
};
// o toque num botão muda a caixa de seleção (e avisa, como se ela tivesse mudado); a caixa que muda pinta os botões
export function ligarEscolhas(raiz) {
  raiz.addEventListener("click", (e) => {
    const p = e.target.closest("[data-escolha]");
    if (!p) return;
    const sel = p.closest("form")[p.dataset.escolha];
    if (sel.value !== p.dataset.v) { sel.value = p.dataset.v; for (const ev of ["input", "change"]) sel.dispatchEvent(new Event(ev, { bubbles: true })); }
  });
  raiz.addEventListener("change", (e) => { if (e.target.matches("select.fora")) pintaEscolhas(e.target.form); });
}
export function moveItem(it) {
  const zones = zonesOn();
  const zonesFor = (rid) => pedacos(zonesOf(rid).map((z) => html`<option value="${z}">`));
  const entry = openDialog({
    cls: "modal narrow", label: "Mover item",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("move", `Mover item`)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-mv><div class="form">
          <p class="muted" style="margin:0">${it.name}</p>
          ${campoEscolha("mv-room", "room", html`${oti("rooms")}Para o cômodo`, roomOptions(it.room))}
          ${zones ? html`<div class="field"><label for="mv-zone">Zona</label><input id="mv-zone" class="input" name="zone" data-sug="mv-zones" .value=${valorVivo(it.zone || "")} autocomplete="off"><datalist id="mv-zones" ${renderInto(zonesFor(it.room))}></datalist></div>` : ""}
          <p class="help">Em outro cômodo, o item ganha um código novo.</p>
        </div></form>
        <div class="dlg-f"><button class="btn primary" data-ok>${ic("move")}Mover</button></div></div>`,
  });
  const form = $("[data-mv]", entry.dlg);
  ligarEscolhas(form); pintaEscolhas(form); valoresCampos(entry.dlg);
  if (zones) form.room.addEventListener("change", () => { desenhar(zonesFor(form.room.value), $("#mv-zones", entry.dlg)); if (form.room.value !== it.room) form.zone.value = ""; });
  const go = async () => {
    const moved = form.room.value !== it.room;
    if (!zones && !moved) { requestClose(entry, { force: true }); toast(`O item já está em ${D.roomById.get(it.room)?.name || "este cômodo"}.`); return; }
    // sem zonas, a zona do cômodo antigo não vai junto (ela não faria sentido no cômodo novo)
    const zone = zones ? form.zone.value : "";
    try {
      const res = await API.put(`api/items/${encodeURIComponent(it.id)}`, { room: await realRoom(form.room.value), zone, _base: it.updatedAt });
      setRev(res.rev); upsertItem(res.item); derive(); requestClose(entry, { force: true }); refreshAll();
      const before = { room: it.room, zone: it.zone || "", seq: it.seq };
      toast(res.item.room !== it.room ? `Movido para ${D.roomById.get(res.item.room)?.name}` : "Zona atualizada", { action: "Desfazer", onAction: async () => {
        try {
          const back = await API.put(`api/items/${encodeURIComponent(it.id)}`, { ...before, _base: res.item.updatedAt });
          setRev(back.rev); upsertItem(back.item); derive(); refreshAll();
        } catch (er) { fail(er); }
      } });
    } catch (e) { fail(e); }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  entry.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry, { force: true }); if (e.target.closest("[data-ok]")) go(); });
}
