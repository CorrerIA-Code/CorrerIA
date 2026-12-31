/* Escolher marca e modelo: a janela que acha o código da Tabela FIPE de um veículo, aberta do editor. */
import { API, didNotCome } from "../api/server.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { dlgT } from "../components/item-row.js";
import { fold, hasAll, nothingSearch, searchFor } from "../components/search-box.js";
import { $, $$, ic, money } from "../helpers/format.js";
import { draw, html } from "../shared/lit.js";

const KINDS = [["carros", "Carro", "car"], ["motos", "Moto", "motorbike"], ["caminhoes", "Caminhão", "truck"]];
// o que se escolhe em cada passo: o nome no pedido, o da busca e o que a janela pede
const STEPS = [["marca", "Procurar marca", "Escolha a marca."], ["modelo", "Procurar modelo", "Escolha o modelo."], ["ano", "Procurar ano", "Escolha o ano-modelo, que está no documento do veículo."]];

/** Abre a janela. onDone recebe {codigo, ano, valor, marca, modelo, mes} do veículo escolhido. */
export function chooseVehicle(onDone) {
  let kind = KINDS[0][0], list = null, occasion = 0;
  const chosen = []; // [{id, nome}]: a marca, o modelo e o ano
  const entry = openDialog({
    cls: "modal", label: "Escolher marca e modelo",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("car", "Escolher marca e modelo")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><div class="pick-grid" role="group" aria-label="Tipo de veículo" data-kinds></div><p class="help" data-step></p>
          <div data-search></div>${nothingSearch("fipe-q", { "data-none": "", hidden: true })}<div data-slot="fipe-l" aria-live="polite"></div></div>
        <div class="dlg-f"><button type="button" class="btn" data-back hidden>${ic("back")}Voltar</button></div></div>`,
  });
  const dlg = entry.dlg, slot = $('[data-slot="fipe-l"]', dlg), none = $("[data-none]", dlg);
  const field = () => $("[data-fipe-q]", dlg);
  const filter = () => {
    const q = fold(field() ? field().value : "");
    let someOne = !list;
    $$("li", slot).forEach((li) => { const v = !q || hasAll(li.dataset.t, q); li.hidden = !v; someOne ||= v; });
    none.hidden = someOne;
  };
  const paint = () => {
    const step = STEPS[Math.min(chosen.length, 2)], kinds = $("[data-kinds]", dlg);
    kinds.hidden = chosen.length > 0;
    draw(KINDS.map(([id, name, icon]) => html`<button type="button" class="pk${id === kind ? " on" : ""}" data-kind="${id}" aria-pressed="${id === kind}">${ic(icon, "sm")}<span>${name}</span></button>`), kinds);
    draw(chosen.length ? html`<b>${chosen.map((x) => x.nome).join(" · ")}</b><br>${step[2]}` : step[2], $("[data-step]", dlg));
    $("[data-back]", dlg).hidden = $(".dlg-f", dlg).hidden = !chosen.length;
    draw(list && list.length > 6 ? searchFor({ "data-fipe-q": "", "data-input": "fipe-q" }, step[1]) : "", $("[data-search]", dlg));
    if (list) draw(html`<ul class="nlist sale-choice">${list.map((x) => html`<li data-t="${fold(x.nome)}"><button type="button" class="nrow" data-pick="${x.id}"><span class="nb"><b>${x.nome}</b></span>${ic("chev", "sm")}</button></li>`)}</ul>`, slot);
    filter();
  };
  const ask = async () => {
    const me = ++occasion, params = new URLSearchParams({ tipo: kind });
    chosen.forEach((x, i) => params.set(STEPS[i][0], x.id));
    list = null;
    paint();
    draw(html`<p class="muted attachment-reading"><span class="spin"></span>Procurando na Tabela FIPE…</p>`, slot);
    try {
      const r = await API.get(`api/fipe/escolher?${params}`);
      if (me !== occasion || !document.contains(slot)) return;
      if (chosen.length === 3) { occasion++; onDone(r); requestClose(entry, { force: true }); return; }
      list = r.itens;
      if (list.length) paint();
      else draw(html`<p class="muted">Este modelo só tem o preço do zero quilômetro. Volte e escolha outro.</p>`, slot);
    } catch (e) {
      if (me === occasion) draw(html`${didNotCome(e, { "data-again": "" })}<p class="help">Se você tem o código, feche esta janela e escreva no campo Tabela FIPE.</p>`, slot);
    }
  };
  dlg.addEventListener("input", (e) => { if (e.target.closest("[data-fipe-q]")) filter(); });
  dlg.addEventListener("click", (e) => {
    const k = e.target.closest("[data-kind]"), p = e.target.closest("[data-pick]");
    if (e.target.closest("[data-x]")) { occasion++; requestClose(entry, { force: true }); }
    else if (k) { kind = k.dataset.kind; ask(); }
    else if (p) { chosen.push(list.find((x) => x.id === p.dataset.pick)); ask(); }
    else if (e.target.closest("[data-back]")) { if (chosen.length === 3) chosen.pop(); chosen.pop(); ask(); }
    else if (e.target.closest("[data-again]")) ask();
  });
  ask();
}

/** «Marca Modelo, 2014: R$ 32.326,00 em dezembro de 2026.» */
export const vehicleText = (v) => `${v.marca} ${v.modelo}, ${v.ano}: ${money(v.valor)} em ${v.mes}.`;
