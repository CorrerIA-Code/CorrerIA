/* Os Bens. */
import { garAte } from "../components/fields.js";
import { itemRow } from "../components/item-row.js";
import { campoBusca } from "../components/search-box.js";
import { linhaConta, selBarra, selDaTela } from "../components/selection.js";
import { BENS_GAR, BENS_GROUPS, BENS_NEW, D, bensGar, bensGroup, garOn, vl } from "../core/state.js";
import { LS, altoFechado, ic, moneyR, plural } from "../helpers/format.js";
import { classes, html, live, nothing } from "../shared/lit.js";
import { BENS_FRASE, emptyMark } from "./home.js";

// -- Bens (Mais > Bens): Imóveis, Veículos e Outros, cada grupo com o total
export function viewBens() { // com bens, adicionar é o + de baixo (ou o Adicionar do alto, no computador): sem botão repetido
  const rid = D.bens ? D.bens.id : BENS_NEW;
  const add = html`<button type="button" class="btn nova" data-act="item-new" data-room="${rid}">${ic("plus")}Adicionar bem</button>`;
  if (!D.bensItems.length) {
    return html`<div class="mscreen"><div class="empty">${emptyMark()}<h2>Nenhum bem ainda</h2>
        <p>${BENS_FRASE}</p><div class="acts">${add}</div></div></div>`;
  }
  // O Agrupar por, com o Tipo (de início), a Garantia (com a garantia ligada) e o Nenhum por último
  const opcoes = [["tipo", "Tipo", "layers"], ...(garOn() ? [["garantia", "Garantia", "calendar"]] : []), ["", "Nenhum", "sort"]];
  const pedido = LS.get("bens-agrupar", "tipo"), como = opcoes.some(([k]) => k === pedido) ? pedido : "tipo";
  const porValor = (a, b) => vl(b) - vl(a);
  const porGar = (a, b) => (garAte(a) || "9").localeCompare(garAte(b) || "9") || porValor(a, b);
  const groups = como === "garantia"
    ? BENS_GAR.map(([k, name]) => [name, D.bensItems.filter((it) => bensGar(it) === k).sort(k === "sem" ? porValor : porGar), k === "acabou" ? "acabou" : ""])
    : BENS_GROUPS.map(([k, name]) => [name, D.bensItems.filter((it) => bensGroup(it) === k).sort(porValor)]);
  const cheios = groups.filter(([, its]) => its.length);
  const linhas = (its) => html`<ul class="ilist">${its.map((it) => itemRow(it, { mode: it.cat === "imoveis" || it.cat === "veiculos" ? "room" : "bens", ...(sel ? { pick: sel.has(it.id) } : { acoes: true }) }))}</ul>`;
  // A linha da contagem (quantos e a soma), com o Fechar tudo e o Selecionar, como nos Consumíveis; marcados, o Alterar muda o Tipo e a Garantia até
  // (o selEditBens)
  const sel = selDaTela("bens", D.bensItems);
  const n = sel ? sel.size : 0;
  const topo = linhaConta(sel, sel && sel.size === D.bensItems.length, html`<span class="ssum-n">${plural(D.bensItems.length, "bem", "bens")} · <b>${moneyR(D.bensTotal)}</b></span>`);
  return html`<div class="mscreen bens">
      ${campoBusca("bens", "Procurar bem", dobrarGrupos(".mscreen.bens"))}
      ${agruparHtml("bens-agrupar", opcoes, como, "bens-agrupar")}
      ${topo}
      ${como ? cheios.map(([name, its, cls]) => grupoHtml("bens-fechados", name, name, como === "garantia" ? "calendar" : { "Imóveis": "home", "Veículos": "car" }[name] || "gem",
      html`${plural(its.length, "bem", "bens")}<b>${moneyR(its.reduce((t, i) => t + vl(i), 0))}</b>`, linhas(its), cls || ""))
      : grupoHtml("bens-fechados", "-", "Bens", "home", html`${plural(D.bensItems.length, "bem", "bens")}<b>${moneyR(D.bensItems.reduce((t, i) => t + vl(i), 0))}</b>`, linhas(D.bensItems.toSorted(porValor)))}
      ${sel ? selBarra(n, plural(n, "bem", "bens")) : ""}
    </div>`;
}
// O padrão da família: o Agrupar por num bloco dele, que fecha pelo título (fechado, o escolhido ao lado; o aparelho lembra), com as escolhas do
// mesmo tamanho numa linha; e cada grupo com o ícone, o nome, a contagem e a seta, que fecha pelo título (o aparelho lembra). O bloco vem dentro do
// cartão `.alto-lista`; no Buscar (`solto`), o cartão é um só para o Filtros e o Agrupar por
export function agruparHtml(key, opcoes, atual, act, solto = false) {
  if (opcoes.length < 2) return "";  // só com duas escolhas ou mais (com uma só, os grupos dela ficam)
  const shut = altoFechado(key);
  const nome = (opcoes.find(([k]) => k === atual) || opcoes.find(([k]) => k === "") || opcoes[0])[1];
  const dentro = html`<div class="agrupar${shut ? " fechado" : ""}">
      <button type="button" class="agrupar-l" id="${key}-l" tabindex="-1" data-act="agrupar-dobra" data-k="${key}" aria-expanded="${!shut}">${ic("layers", "sm")}<span>Agrupar por</span>${shut ? html`<span class="agrupar-val">· ${nome}</span>` : ""}${ic("chev", "sm seta")}</button>
      <div class="seg agrupar-seg" role="group" aria-labelledby="${key}-l" style="--n:${opcoes.length}" ?hidden=${shut}>${opcoes.map(([k, v, i]) => html`<button type="button" data-act="${act}" data-v="${k}" aria-pressed="${atual === k}">${ic(i, "sm")}<span>${v}</span></button>`)}</div></div>`;
  return solto ? dentro : html`<div class="alto-lista">${dentro}</div>`;
}
// O Abrir tudo e o Fechar tudo dos grupos de uma lista (o grupoHtml), ao lado da busca; com um grupo, já aparece (data-min="1")
export const dobrarGrupos = (escopo) => html`<button type="button" class="dobrar-tudo" data-cabecas="section.zone > .zone-h" data-escopo="${escopo}" data-min="1" hidden></button>`;
export function grupoHtml(ls, key, name, icone, conta, corpo, cls = "", cor = "") { // cor: a da categoria do grupo
  const shut = new Set(LS.get(ls, [])).has(key);
  return html`<section class="zone dobra-z${cls ? ` ${cls}` : ""}" ${classes({ fechada: shut })} data-zk="${key}" data-ls="${ls}" data-resultados>
        <button type="button" class="zone-h" tabindex="-1" data-act="grupo-dobra" aria-expanded=${live(String(!shut))}><h3><span class="zone-ic" data-accent=${cor || nothing} aria-hidden="true">${ic(icone)}</span>${name}</h3><span class="zs">${conta}</span>${ic("chev", "sm seta")}</button>
        ${corpo}</section>`;
}
// --: Mais › Vendas. O que está à venda (agrupado, com o preço pedido) e, no fim, recolhidos, os Vendidos (com o Desfazer, o recebimento no GerencIA
// e o Apagar).
export const aVenda = () => D.items.concat(D.bensItems || []).filter((it, i, a) => it.sale && a.findIndex((x) => x.id === it.id) === i);
