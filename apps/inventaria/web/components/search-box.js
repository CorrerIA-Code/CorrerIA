/* O campo de busca e a busca dentro das Configurações. */
import { renderView } from "../core/render.js";
import { $, $$, LS, ic } from "../helpers/format.js";
import { attrs, html, live, valorVivo } from "../shared/lit.js";
import { foldKey } from "./folds.js";
import { cfgPares } from "./mosaic.js";

/* O campo fica sempre no alto da lista e filtra enquanto se escreve, sem acento nem maiúscula; o X limpa. BUSCA: o que está escrito em cada busca. */
export const BUSCA = {};
export const dobra = (t) => String(t == null ? "" : t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();
// As palavras em qualquer ordem («chave casa» acha «Chave da casa»), como nos outros apps; txt e q já dobrados
export const temTudo = (txt, q) => q.split(" ").every((p) => txt.includes(p));
export const temBusca = (k) => !!dobra(BUSCA[k]);
/* Um desenho só para a busca de toda tela e janela (a lupa dentro, só «Procurar» escrito e o X, com algo no campo) e uma frase só quando nada casa,
   com o Limpar embaixo. O X e o Limpar (o busca-x) esvaziam o campo como quem apaga: o input dele refaz a lista */
export const BUSCA_NADA = "Nada com esse nome. Tente outra palavra.";
export const procurar = (campo, rot, v = "") => html`<div class="busca-rapida">${ic("search", "sm")}<input class="input" type="search" ${attrs(campo)} autocomplete="off" enterkeyhint="search" placeholder="Procurar" aria-label="${rot}" .value=${valorVivo(v)}><kbd aria-hidden="true">/</kbd>
      <button type="button" class="busca-x" data-act="busca-x" aria-label="Limpar a busca" ?hidden=${live(!v)}>${ic("close", "sm")}</button></div>`;
export const buscaNada = (campo, attr = null, mais = "") => html`<div class="busca-nada" role="status" ${attrs(attr)}><p>${BUSCA_NADA}</p><button type="button" class="btn" data-act="busca-x" data-campo="${campo}">${ic("close")}Limpar</button>${mais}</div>`;
/** Lado, o que vai na mesma linha, à direita do campo */
export function campoBusca(k, ph, lado = "") {
  const campo = procurar({ id: `busca-${k}`, 'data-input': `busca-${k}`, 'data-busca': k }, ph, BUSCA[k]);
  return html`${lado ? html`<div class="busca-linha">${campo}${lado}</div>` : campo}
      ${buscaNada(`busca-${k}`, { 'data-busca-nada': k, hidden: true })}`;
}
/** Esconde o que não casa (sem desenhar de novo: o teclado não fecha). Configurações: os cartões; Memória: as frases. */
export function aplicarBuscas() {
  const campos = $$("#view input[data-busca]");
  // a lista ficou curta e o campo saiu: o que ele escondia volta
  if (!campos.length) $$("#view :is(.ilist, .nlist) > li[hidden], #view .zone.dobra-z[hidden]").forEach((x) => { x.hidden = false; });
  for (const inp of campos) {
    const k = inp.dataset.busca, q = dobra(BUSCA[k]);
    // Em Categorias, as linhas das duas listas; procurando, a lista fechada abre e a que não tem nenhuma some (o campo vazio volta como estava)
    if (k === "cats") {
      const shut = new Set(LS.get("fechadas", []));
      let algum = false;
      for (const sec of $$("#p-cats, #p-cats-cons")) {
        let n = 0;
        for (const r of $$(".catrow", sec)) { const v = !q || temTudo(dobra(r.textContent), q); r.hidden = !v; n += v ? 1 : 0; }
        const nova = $(".nova-fim", sec);
        if (nova) nova.hidden = !!q;
        sec.hidden = !!q && !n;
        sec.classList.toggle("fechada", !q && shut.has(foldKey(sec)));
        if (n) algum = true;
      }
      const nada = $('#view [data-busca-nada="cats"]');
      if (nada) nada.hidden = !q || algum;
      continue;
    }
    // Bens, Consumíveis e Vendas, as linhas dos itens; procurando, o grupo fechado abre, o que não tem nenhum some e os Vendidos abrem com
    // o que casa (o campo vazio volta como estava). Mais › Cômodos, pelo nome e pelo código; procurando, a alça some (arrastar com a lista
    // filtrada confunde)
    if (k === "comodos") {
      let algum = false;
      for (const li of $$("#view .ilist.rooms > li")) { const v = !q || temTudo(dobra(li.dataset.busca || ""), q); li.hidden = !v; if (v) algum = true; }
      const ul = $("#view .ilist.rooms");
      if (ul) ul.classList.toggle("buscando", !!q);
      const nada = $('#view [data-busca-nada="comodos"]');
      if (nada) nada.hidden = !q || algum;
      continue;
    }
    if (k === "bens" || k === "cons" || k === "vendas" || k === "amados" || k === "conf") {
      let algum = false;
      for (const li of $$("#view .mscreen .ilist > li, #view .mscreen .vend-l > li")) { const v = !q || temTudo(dobra(li.dataset.busca || li.textContent), q); li.hidden = !v; if (v) algum = true; }
      for (const z of $$("#view .mscreen .zone.dobra-z")) {
        const n = $$(".ilist > li:not([hidden])", z).length;
        z.hidden = !!q && !n;
        z.classList.toggle("fechada", !q && new Set(LS.get(z.dataset.ls, [])).has(z.dataset.zk));
      }
      const vend = $("#view .vendidos");
      if (vend) { const n = $$(".vend-l > li:not([hidden])", vend).length; vend.hidden = !!q && !n; if (q && n) vend.open = true; }
      const ssum = $("#view .mscreen .ssum:not(.sel)"), nada0 = $("#view .vendas-nada");
      if (ssum) ssum.hidden = !!q;
      if (nada0) nada0.hidden = !!q;
      const nada = $(`#view [data-busca-nada="${k}"]`);
      if (nada) nada.hidden = !q || algum;
      continue;
    }
    // As Pesquisas da IA, as linhas das listas de todas as abas; a lista sem nenhuma some, a que ainda carrega fica, e os Deixados de fora abrem com
    // o que casa
    if (k === "pesq") {
      let algum = false;
      for (const sec of $$("#view #pp.pesq-tudo > section.panel")) {
        const lis = $$(".nlist > li[data-busca]", sec);
        let n = 0;
        for (const li of lis) { const v = !q || temTudo(dobra(li.dataset.busca || ""), q); li.hidden = !v; n += v ? 1 : 0; }
        const out = $(".news-out", sec);
        if (out && q && $$(".nlist > li[data-busca]:not([hidden])", out).length) out.open = true;
        const carregando = !lis.length && /Carregando/.test(sec.textContent);
        sec.hidden = !!q && !n && !carregando;
        if (n || carregando) algum = true;
      }
      const nada = $('#view [data-busca-nada="pesq"]');
      if (nada) nada.hidden = !q || algum;
      continue;
    }
    const alvos = k === "config" ? $$("#mp > section.panel, #mp > .more-panel > section.panel") : k === "mem" ? $$('#view [data-slot="memoria-ia"] .mem-lista > li') : [];
    let algum = false;
    for (const a of alvos) {
      const v = !q || temTudo(dobra(a.textContent), q);
      a.hidden = !v;
      if (v) algum = true;
    }
    const nada = $(`#view [data-busca-nada="${k}"]`);
    if (nada) nada.hidden = !q || algum;
  }
  cfgPares(); // O cartão que a busca deixou sozinho, na largura toda
}
document.addEventListener("input", (e) => {
  const inp = e.target.closest && e.target.closest("#view input[data-busca]");
  if (!inp) return;
  const k = inp.dataset.busca, antes = temBusca(k);
  BUSCA[k] = inp.value;
  // nas Configurações, o primeiro caractere (e o campo vazio de novo) troca a aba pelos cartões de todas: a tela é desenhada
  // de novo e o cursor volta para o campo (o captureFocus pelo data-input)
  if ((k === "config" || k === "pesq") && antes !== temBusca(k)) { renderView(false); return; }
  aplicarBuscas();
});
