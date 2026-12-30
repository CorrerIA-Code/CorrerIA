/* Os Bens. */
import { warUntil } from "../components/fields.js";
import { itemRow } from "../components/item-row.js";
import { searchField } from "../components/search-box.js";
import { accountRow, selBar, screenSel } from "../components/selection.js";
import { ASSETS_WARRANTY, ASSETS_GROUPS, ASSETS_NEW, D, assetsWarranty, assetsGroup, warOn, vl } from "../core/state.js";
import { LS, closedTop, ic, moneyR, plural } from "../helpers/format.js";
import { classes, html, live, nothing } from "../shared/lit.js";
import { ASSETS_SENTENCE, emptyMark } from "./home.js";

// -- Bens (Mais > Bens): Imóveis, Veículos e Outros, cada grupo com o total
export function viewAssets() { // com bens, adicionar é o + de baixo (ou o Adicionar do alto, no computador): sem botão repetido
  const rid = D.bens ? D.bens.id : ASSETS_NEW;
  const add = html`<button type="button" class="btn new-button" data-act="item-new" data-room="${rid}">${ic("plus")}Adicionar bem</button>`;
  if (!D.bensItems.length) {
    return html`<div class="mscreen"><div class="empty">${emptyMark()}<h2>Nenhum bem ainda</h2>
        <p>${ASSETS_SENTENCE}</p><div class="acts">${add}</div></div></div>`;
  }
  // O Agrupar por, com o Tipo (de início), a Garantia (com a garantia ligada) e o Nenhum por último
  const options = [["tipo", "Tipo", "layers"], ...(warOn() ? [["garantia", "Garantia", "calendar"]] : []), ["", "Nenhum", "sort"]];
  const request = LS.get("bens-agrupar", "tipo"), how = options.some(([k]) => k === request) ? request : "tipo";
  const byValue = (a, b) => vl(b) - vl(a);
  const byWarranty = (a, b) => (warUntil(a) || "9").localeCompare(warUntil(b) || "9") || byValue(a, b);
  const groups = how === "garantia"
    ? ASSETS_WARRANTY.map(([k, name]) => [name, D.bensItems.filter((it) => assetsWarranty(it) === k).sort(k === "sem" ? byValue : byWarranty), k === "acabou" ? "ended" : ""])
    : ASSETS_GROUPS.map(([k, name]) => [name, D.bensItems.filter((it) => assetsGroup(it) === k).sort(byValue)]);
  const fullItems = groups.filter(([, its]) => its.length);
  const rows = (its) => html`<ul class="ilist">${its.map((it) => itemRow(it, { mode: it.cat === "imoveis" || it.cat === "veiculos" ? "room" : "bens", ...(sel ? { pick: sel.has(it.id) } : { acoes: true }) }))}</ul>`;
  // A linha da contagem (quantos e a soma), com o Fechar tudo e o Selecionar, como nos Consumíveis; marcados, o Alterar muda o Tipo e a Garantia até
  // (o selEditAssets)
  const sel = screenSel("bens", D.bensItems);
  const n = sel ? sel.size : 0;
  const top = accountRow(sel, sel && sel.size === D.bensItems.length, html`<span class="ssum-n">${plural(D.bensItems.length, "bem", "bens")} · <b>${moneyR(D.bensTotal)}</b></span>`);
  return html`<div class="mscreen bens">
      ${searchField("bens", "Procurar bem", foldGroups(".mscreen.bens"))}
      ${groupByHtml("bens-agrupar", options, how, "bens-agrupar")}
      ${top}
      ${how ? fullItems.map(([name, its, cls]) => groupMarkup("bens-fechados", name, name, how === "garantia" ? "calendar" : { "Imóveis": "home", "Veículos": "car" }[name] || "gem",
      html`${plural(its.length, "bem", "bens")}<b>${moneyR(its.reduce((t, i) => t + vl(i), 0))}</b>`, rows(its), cls || ""))
      : groupMarkup("bens-fechados", "-", "Bens", "car", html`${plural(D.bensItems.length, "bem", "bens")}<b>${moneyR(D.bensItems.reduce((t, i) => t + vl(i), 0))}</b>`, rows(D.bensItems.toSorted(byValue)))}
      ${sel ? selBar(n, plural(n, "bem", "bens")) : ""}
    </div>`;
}
// O padrão da família: o Agrupar por num bloco dele, que fecha pelo título (fechado, o escolhido ao lado; o aparelho lembra), com as escolhas do
// mesmo tamanho numa linha; e cada grupo com o ícone, o nome, a contagem e a seta, que fecha pelo título (o aparelho lembra). O bloco vem dentro do
// cartão `.upper-list`; no Buscar (`solto`), o cartão é um só para o Filtros e o Agrupar por
export function groupByHtml(key, options, current, act, loose = false) {
  if (options.length < 2) return "";  // só com duas escolhas ou mais (com uma só, os grupos dela ficam)
  const shut = closedTop(key);
  const name = (options.find(([k]) => k === current) || options.find(([k]) => k === "") || options[0])[1];
  const inside = html`<div class="grouping${shut ? " is-closed" : ""}">
      <button type="button" class="grouping-l" id="${key}-l" tabindex="-1" data-act="agrupar-dobra" data-k="${key}" aria-expanded="${!shut}">${ic("layers", "sm")}<span>Agrupar por</span>${shut ? html`<span class="grouping-val">· ${name}</span>` : ""}${ic("chev", "sm arrow")}</button>
      <div class="seg grouping-seg" role="group" aria-labelledby="${key}-l" style="--n:${options.length}" ?hidden=${shut}>${options.map(([k, v, i]) => html`<button type="button" data-act="${act}" data-v="${k}" aria-pressed="${current === k}">${ic(i, "sm")}<span>${v}</span></button>`)}</div></div>`;
  return loose ? inside : html`<div class="upper-list">${inside}</div>`;
}
// O Abrir tudo e o Fechar tudo dos grupos de uma lista (o groupMarkup), ao lado da busca; com um grupo, já aparece (data-min="1")
export const foldGroups = (scope) => html`<button type="button" class="fold-all-button" data-cabecas="section.zone > .zone-h" data-escopo="${scope}" data-min="1" hidden></button>`;
export function groupMarkup(ls, key, name, iconName, account, body, cls = "", color = "") { // cor: a da categoria do grupo
  const shut = new Set(LS.get(ls, [])).has(key);
  return html`<section class="zone fold-z${cls ? ` ${cls}` : ""}" ${classes({ folded: shut })} data-zk="${key}" data-ls="${ls}" data-results>
        <button type="button" class="zone-h" tabindex="-1" data-act="grupo-dobra" aria-expanded=${live(String(!shut))}><h3><span class="zone-ic" data-accent=${color || nothing} aria-hidden="true">${ic(iconName)}</span>${name}</h3><span class="zs">${account}</span>${ic("chev", "sm arrow")}</button>
        ${body}</section>`;
}
// --: Mais › Vendas. O que está à venda (agrupado, com o preço pedido) e, no fim, recolhidos, os Vendidos (com o Desfazer, o recebimento no GerencIA
// e o Apagar).
export const onSale = () => D.items.concat(D.bensItems || []).filter((it, i, a) => it.sale && a.findIndex((x) => x.id === it.id) === i);
