/* O campo de busca e a busca dentro das Configurações. */
import { renderView } from "../core/render.js";
import { $, $$, LS, ic } from "../helpers/format.js";
import { attrs, html, live, valorVivo } from "../shared/lit.js";
import { foldKey } from "./folds.js";
import { cfgPairs } from "./mosaic.js";
import { everyRow } from "../screens/search.js";

/* O campo fica sempre no alto da lista e filtra enquanto se escreve, sem acento nem maiúscula; o X limpa. BUSCA: o que está escrito em cada busca. */
export const SEARCH = {};
export const fold = (t) => String(t == null ? "" : t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();
// As palavras em qualquer ordem («chave casa» acha «Chave da casa»), como nos outros apps; txt e q já dobrados
export const hasAll = (txt, q) => q.split(" ").every((p) => txt.includes(p));
export const hasSearch = (k) => !!fold(SEARCH[k]);
/* Um desenho só para a busca de toda tela e janela (a lupa dentro, só «Procurar» escrito e o X, com algo no campo) e uma frase só quando nada casa,
   com o Limpar embaixo. O X e o Limpar (o search-x) esvaziam o campo como quem apaga: o input dele refaz a lista */
export const SEARCH_NOTHING = "Nada com esse nome. Tente outra palavra.";
export const searchFor = (field, labelText, v = "") => html`<div class="search-quick">${ic("search", "sm")}<input class="input" type="search" ${attrs(field)} autocomplete="off" enterkeyhint="search" placeholder="Procurar" aria-label="${labelText}" .value=${valorVivo(v)}><kbd aria-hidden="true">/</kbd>
      <button type="button" class="search-x" data-act="busca-x" aria-label="Limpar a busca" ?hidden=${live(!v)}>${ic("close", "sm")}</button></div>`;
export const nothingSearch = (field, attr = null, more = "") => html`<div class="search-nothing" role="status" ${attrs(attr)}><p>${SEARCH_NOTHING}</p><button type="button" class="btn" data-act="busca-x" data-campo="${field}">${ic("close")}Limpar</button>${more}</div>`;
/** Lado, o que vai na mesma linha, à direita do campo */
export function searchField(k, ph, side = "") {
  const field = searchFor({ id: `search-${k}`, 'data-input': `busca-${k}`, 'data-busca': k }, ph, SEARCH[k]);
  return html`${side ? html`<div class="search-line">${field}${side}</div>` : field}
      ${nothingSearch(`busca-${k}`, { 'data-busca-nada': k, hidden: true })}`;
}
/** Esconde o que não casa (sem desenhar de novo: o teclado não fecha). Configurações: os cartões; Memória: as frases. */
export function applySearches() {
  const fields = $$("#view input[data-busca]");
  // a lista ficou curta e o campo saiu: o que ele escondia volta
  if (!fields.length) $$("#view :is(.ilist, .nlist) > li[hidden], #view .zone.fold-z[hidden]").forEach((x) => { x.hidden = false; });
  for (const inp of fields) {
    const k = inp.dataset.busca, q = fold(SEARCH[k]);
    // Em Categorias, as linhas das duas listas; procurando, a lista fechada abre e a que não tem nenhuma some (o campo vazio volta como estava)
    if (k === "cats") {
      const shut = new Set(LS.get("fechadas", []));
      let someOne = false;
      for (const sec of $$("#p-cats, #p-cats-cons")) {
        let n = 0;
        for (const r of $$(".catrow", sec)) { const v = !q || hasAll(fold(r.textContent), q); r.hidden = !v; n += v ? 1 : 0; }
        const newOne = $(".new-end", sec);
        if (newOne) newOne.hidden = !!q;
        sec.hidden = !!q && !n;
        sec.classList.toggle("folded", !q && shut.has(foldKey(sec)));
        if (n) someOne = true;
      }
      const nothingVal = $('#view [data-busca-nada="cats"]');
      if (nothingVal) nothingVal.hidden = !q || someOne;
      continue;
    }
    // Bens, Consumíveis e Vendas, as linhas dos itens; procurando, o grupo fechado abre, o que não tem nenhum some e os Vendidos abrem com
    // o que casa (o campo vazio volta como estava). Mais › Cômodos, pelo nome e pelo código; procurando, a alça some (arrastar com a lista
    // filtrada confunde)
    if (k === "comodos") {
      let someOne = false;
      for (const li of $$("#view .ilist.rooms > li")) { const v = !q || hasAll(fold(li.dataset.busca || ""), q); li.hidden = !v; if (v) someOne = true; }
      const ul = $("#view .ilist.rooms");
      if (ul) ul.classList.toggle("searching", !!q);
      const nothingVal = $('#view [data-busca-nada="comodos"]');
      if (nothingVal) nothingVal.hidden = !q || someOne;
      continue;
    }
    if (k === "bens" || k === "cons" || k === "vendas" || k === "amados" || k === "conf") {
      let someOne = false;
      if (k === "vendas" && q) everyRow();
      for (const li of $$("#view .mscreen .ilist > li, #view .mscreen .sold-l > li")) { const v = !q || hasAll(fold(li.dataset.busca || li.textContent), q); li.hidden = !v; if (v) someOne = true; }
      for (const z of $$("#view .mscreen .zone.fold-z")) {
        const n = $$(".ilist > li:not([hidden])", z).length;
        z.hidden = !!q && !n;
        z.classList.toggle("folded", !q && new Set(LS.get(z.dataset.ls, [])).has(z.dataset.zk));
      }
      const vend = $("#view .sold");
      if (vend) { const n = $$(".sold-l > li:not([hidden])", vend).length; vend.hidden = !!q && !n; if (q && n) vend.open = true; }
      const ssum = $("#view .mscreen .ssum:not(.sel)"), nothing0 = $("#view .sales-nothing");
      if (ssum) ssum.hidden = !!q;
      if (nothing0) nothing0.hidden = !!q;
      const nothingVal = $(`#view [data-busca-nada="${k}"]`);
      if (nothingVal) nothingVal.hidden = !q || someOne;
      continue;
    }
    // As Pesquisas da IA, as linhas das listas de todas as abas; a lista sem nenhuma some, a que ainda carrega fica, e os Deixados de fora abrem com
    // o que casa
    if (k === "pesq") {
      let someOne = false;
      for (const sec of $$("#view #pp.research-everything > section.panel")) {
        const lis = $$(".nlist > li[data-busca]", sec);
        let n = 0;
        for (const li of lis) { const v = !q || hasAll(fold(li.dataset.busca || ""), q); li.hidden = !v; n += v ? 1 : 0; }
        const out = $(".news-out", sec);
        if (out && q && $$(".nlist > li[data-busca]:not([hidden])", out).length) out.open = true;
        const isLoading = !lis.length && /Carregando/.test(sec.textContent);
        sec.hidden = !!q && !n && !isLoading;
        if (n || isLoading) someOne = true;
      }
      const nothingVal = $('#view [data-busca-nada="pesq"]');
      if (nothingVal) nothingVal.hidden = !q || someOne;
      continue;
    }
    const targets = k === "config" ? $$("#mp > section.panel, #mp > .more-panel > section.panel") : k === "mem" ? $$('#view [data-slot="memoria-ia"] .mem-list > li') : [];
    let someOne = false;
    for (const a of targets) {
      const v = !q || hasAll(fold(a.textContent), q);
      a.hidden = !v;
      if (v) someOne = true;
    }
    const nothingVal = $(`#view [data-busca-nada="${k}"]`);
    if (nothingVal) nothingVal.hidden = !q || someOne;
  }
  cfgPairs(); // O cartão que a busca deixou sozinho, na largura toda
}
document.addEventListener("input", (e) => {
  const inp = e.target.closest && e.target.closest("#view input[data-busca]");
  if (!inp) return;
  const k = inp.dataset.busca, before = hasSearch(k);
  SEARCH[k] = inp.value;
  // nas Configurações, o primeiro caractere (e o campo vazio de novo) troca a aba pelos cartões de todas: a tela é desenhada
  // de novo e o cursor volta para o campo (o captureFocus pelo data-input)
  if ((k === "config" || k === "pesq") && before !== hasSearch(k)) { renderView(false); return; }
  applySearches();
});
