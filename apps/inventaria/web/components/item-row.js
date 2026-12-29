/* A linha de um item nas listas. */
import { cartButton } from "../screens/item-shopping.js";
import { API } from "../api/server.js";
import { CAT, CCAT, GOSTO_NOME, durAte, durData, durFim, durNum, durText, faltam, gostoDe, grupoDaData, pelaValidade, valData } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { D, S, anxOn, derive, hl, isCons, setRev, snippet, tagOf, upsertItem, usadoEm, usadoNomes, vl, zonesOn } from "../core/state.js";
import { pontoCat, pontoRoom } from "../helpers/colors.js";
import { ic, iconText, int, money, moneyR, pct, pctFmt, plural, qtyClean, qtyShort, src } from "../helpers/format.js";
import { durToques } from "../screens/consumable-duration.js";
import { html, intercalar, keyed, nothing, pedacos, svg } from "../shared/lit.js";
import { anxUrl } from "./attachments.js";
import { cartaoDe, diasAte, garAte, garBr, garDias, prazoDe } from "./fields.js";
import { fail, toast } from "./toast.js";

// -- linhas reutilizáveis a data final de um consumível em destaque (negrito) e a duração embaixo
export const durIv = (it) => {
  if (!durNum(it.dur)) return "";
  const ate = durAte(it);
  if (!ate) return html`<span class="iv cons"><span class="val">${durText(it.dur)}</span></span>`;
  return html`<span class="iv cons"><span class="val ate${durTom(it) ? ` ${durTom(it)}` : ""}">${durFim(it) ? "acabou em" : "até"} ${ateCurto(it)}</span><span class="qty">${durText(it.dur)}</span></span>`;
};
// A cor da data: fim (já acabou), semana (até o domingo, o Esta semana do Agrupar por) ou mes (até o fim do mês)
export const tomDaData = (d, hoje = new Date()) => {
  const g = grupoDaData(d, hoje);
  if (g === "acabou") return "fim";
  if (g === "semana") return "semana";
  return d && d.getFullYear() === hoje.getFullYear() && d.getMonth() === hoje.getMonth() ? "mes" : "";
};
export const durTom = (it, hoje) => tomDaData(durData(it), hoje);
// sem o ano, neste ano e a até 90 dias de hoje: em dezembro, «até 02/01» não deixa dúvida e o nome do item tem lugar
export const semAno = (br) => {
  const [d, m, y] = br.split("/").map(Number), now = new Date();
  return y === now.getFullYear() || Math.abs(new Date(y, m - 1, d) - now) < 90 * 864e5 ? br.slice(0, 5) : br;
};
export const ateCurto = (it) => semAno(durAte(it));
// a validade, no desenho das Garantias vencendo: o dia em destaque («vence em 30/12», «venceu em 20/12») e quanto falta embaixo, nos
// últimos 60 dias, como a garantia na ficha
export const valTxt = (it) => `${faltam(valData(it)) < 0 ? "venceu em" : "vence em"} ${semAno(garBr(it.validade))}`;
export const valFalta = (it) => { const n = faltam(valData(it)); return n === null || n < 0 || n > 60 ? "" : n === 0 ? "é hoje" : n === 1 ? "falta 1 dia" : `faltam ${n} dias`; };
// o que vem antes na linha: o Dura até, com a duração embaixo, ou a validade
const fimIv = (it) => {
  if (!pelaValidade(it)) return durIv(it);
  const tom = tomDaData(valData(it)), falta = valFalta(it);
  return html`<span class="iv cons"><span class="val ate${tom ? ` ${tom}` : ""}">${valTxt(it)}</span>${falta ? html`<span class="qty">${falta}</span>` : ""}</span>`;
};
// Até quando vale a garantia e quantos dias faltam, no lugar do valor (as Garantias vencendo do Agora)
const garIv = (it, p) => { // P, o prazo de devolver (o Dá para devolver do Agora)
  const n = p ? p.n : garDias(it);
  return html`<span class="iv cons"><span class="val ate">até ${semAno(garBr(p ? p.ate : garAte(it)))}</span><span class="qty">${n === 0 ? "acaba hoje" : n === 1 ? "falta 1 dia" : `faltam ${n} dias`}</span></span>`;
};
// Emprestado: com quem está, na linha («com Beto») e na ficha («Com Beto desde 20/12»)
const empTag = (it) => (it.lentTo && !isCons(it.room) ? html`<span class="emp-tag">${ic("user", "sm")}<span>com ${it.lentTo}</span></span>` : "");
export function emprestadoHtml(it) {
  return html`<h3 class="inews-h">${ic("user")}Emprestado</h3>
      <p class="venda-l" data-slot="emp-l"><b>Com ${it.lentTo}</b> desde ${semAno(garBr(it.lentAt))}</p>
      <div class="venda-b"><button type="button" class="btn primary" data-act="item-devolvido" data-id="${it.id}">${ic("check")}Devolvido</button></div>`;
}
// na ficha, até quando vai com a do cartão, o bilhete (Já emiti o bilhete) e, com os Anexos, onde guardar o bilhete, a nota e a fatura
// juntos: o que já está nos Anexos baixa, o que falta pede o arquivo
export const CARTAO_DOCS = [["Bilhete", /bilhete/i, "Bilhete do cartão"], ["Nota", /nota|danfe|cupom|nf-?c?e/i, "Nota fiscal"], ["Fatura", /fatura/i, "Fatura do cartão"]];
export function cartaoHtml(it) {
  const c = cartaoDe(it), id = it.id;
  if (!c || diasAte(c.ate) < 0) return "";
  const vale = diasAte(it.warranty) >= 0;
  const doc = ([nome, re]) => {
    const a = (it.anexos || []).find((x) => re.test(x.nome || ""));
    return a ? html`<a class="btn sm" data-act="anexo-baixar" href="${anxUrl(it.id, a)}" download="${a.nome}" aria-label="Baixar: ${a.nome}" title="Baixar">${ic("check", "sm")}${nome}</a>`
      : html`<button type="button" class="btn sm" data-act="cartao-doc" data-id="${id}" data-v="${nome}" aria-label="Guardar: ${nome}" title="Guardar">${ic("plus", "sm")}${nome}</button>`;
  };
  return html`<h3 class="inews-h">${ic("seguro")}Garantia do cartão</h3>
      <p class="venda-l" data-slot="cartao-ate">${c.bilhete || vale ? html`<b>Garantia até ${garBr(c.ate)}</b>, com a do cartão` : html`A garantia do fabricante acabou em ${garBr(it.warranty)}. A do cartão vai até <b>${garBr(c.ate)}</b>, se o bilhete foi emitido antes.`}</p>
      <p class="help">${c.nome}. Quem confirma é o banco.</p>
      ${c.bilhete ? html`<p class="car-bil ok" data-slot="bilhete">${ic("check", "sm")}<span>Bilhete emitido</span></p>`
      : vale ? html`<p class="car-bil" data-slot="bilhete">${ic("alert", "sm")}<span>Emita o bilhete antes que dê defeito: sem ele, a do cartão não vale.</span></p>` : ""}
      ${anxOn() ? html`<div class="car-docs" data-sc-grade role="group" aria-label="Guardar juntos">${CARTAO_DOCS.map(doc)}</div>` : ""}
      <div class="venda-b"><button type="button" class="btn${c.bilhete ? "" : " primary"}" data-act="bilhete" data-id="${id}">${c.bilhete ? html`${ic("close")}Desmarcar o bilhete` : html`${ic("check")}Já emiti o bilhete`}</button></div>`;
}
export async function marcarBilhete(it) {
  const era = (it.card || {}).bilhete || "", id = (it.card || {}).id;
  const grava = async (v) => { const r = await API.put(`api/items/${encodeURIComponent(it.id)}`, { card: { id, bilhete: v }, _base: D.itemById.get(it.id)?.updatedAt }); setRev(r.rev); upsertItem(r.item); derive(); refreshAll(); };
  try {
    await grava(!era);
    toast(era ? "Bilhete desmarcado" : "Bilhete emitido", { action: "Desfazer", onAction: () => grava(era).catch(fail) });
  } catch (e) { fail(e); }
}
export async function devolvido(it) {
  const url = `api/items/${encodeURIComponent(it.id)}`, antes = { lentTo: it.lentTo, lentAt: it.lentAt };
  const grava = async (corpo) => { const r = await API.put(url, { ...corpo, _base: D.itemById.get(it.id)?.updatedAt }); setRev(r.rev); upsertItem(r.item); derive(); refreshAll(); };
  try {
    await grava({ lentTo: "" });
    toast("Devolvido", { action: "Desfazer", onAction: () => grava(antes).catch(fail) });
  } catch (e) { fail(e); }
}
export function itemRow(it, { toks = [], mode = "global", pick = null, acoes = false, editar = acoes, pe = "", pilha = null } = {}) { // pe: Os botões do Conferir; pilha: A linha das Pilhas fracas
  const ph = it.photos && it.photos[0];
  const room = D.roomById.get(it.room);
  let where;
  if (mode === "room") where = intercalar([usadoEm(it).length ? html`<b class="usado">${usadoNomes(it)}</b>` : "", it.details ? hl(snippet(it.details), toks) : ""].filter(Boolean), " · "); // O cômodo onde o consumível é usado
  // a categoria com o pontinho na cor dela
  else if (mode === "cons" || (mode === "bens" && isCons(it.room))) where = pedacos([pontoCat(CCAT[it.cat] ? it.cat : "c-outros"), [CCAT[it.cat] || "Outros", usadoNomes(it)].filter(Boolean).join(" · ")]);
  else if (mode === "bens") where = pedacos([pontoCat(CAT[it.cat] ? it.cat : "outros"), CAT[it.cat] || "Outros"]);
  else if (mode === "venda") where = pedacos([pontoRoom(it.room), [room?.name, (it.sale || {}).note].filter(Boolean).join(" · ")]);
  else if (mode === "gosto") where = ""; // Mais › Amados: o porquê numa linha dele, embaixo (no celular, o .z some)
  else where = pedacos([pontoRoom(it.room), hl([room?.name, zonesOn() ? it.zone : ""].filter(Boolean).join(", "), toks)]); // O pontinho na cor do cômodo
  const qty = qtyClean(it.qty);
  // A etiqueta do Odiei; a do Amei, onde a linha não tem o coração (os arquivados, a busca)
  const g = isCons(it.room) && mode !== "gosto" ? gostoDe(it) : null;
  const gTag = pedacos([g && !(acoes && g.v === "amei" && pick === null) ? html`<span class="gosto-tag ${g.v}">${ic(g.v === "amei" ? "heart" : "thumbs-down", "sm")}${GOSTO_NOME[g.v]}</span>` : "", mode === "gosto" && it.archived ? html`<span class="arq-tag">Arquivado</span>` : ""]);
  const porL = mode === "gosto" && (gostoDe(it) || {}).por ? html`<span class="gosto-por-l">${gostoDe(it).por}</span>` : "";
  // a foto com o nome dela: numa lista que muda, a linha de outro item não mostra a de antes enquanto a nova carrega
  const thumb = ph ? keyed(ph, html`<img class="thumb" src="${src(ph)}" alt="" loading="lazy" decoding="async" width="56" height="56">`) : html`<span class="thumb">${ic("tag")}</span>`;
  const head = html`${pick === null ? "" : html`<span class="pk" aria-hidden="true">${ic("check", "sm")}</span>`}${thumb}
      <span class="ib"><span class="nm">${hl(it.name, toks)}</span>
        <span class="meta"><span class="mt soft">${tagOf(it)}</span>${it.sale && mode !== "venda" ? html`<span class="venda-tag">À venda</span>` : ""}${empTag(it)}${gTag}${where ? html`<span class="z">${where}</span>` : ""}</span>${porL}</span>`;
  if (pe) return html`<li class="conf-li" data-busca="${[it.name, tagOf(it), it.zone, it.details, it.brand, it.model].filter(Boolean).join(" ")}"><a class="irow" href="#/i/${encodeURIComponent(it.id)}">${head}</a>${pe}</li>`;
  if (pilha) return html`<li class="ia-li"><a class="irow" href="#/i/${encodeURIComponent(it.id)}">${head}<span class="iv"><span class="val">${pilha.pilha}</span><span class="qty">bateria ${pilha.valor}</span></span></a>${S.economia
    ? html`<div class="iacts">${cartButton(pilha.compra.id)}</div>` : ""}</li>`;
  const cons = isCons(it.room);
  // Em Mais › Amados e odiados, sem o estado (acabou em, a duração) e com a lixeira das marcas, que tira o Amei ou o Odiei (como na ficha), com o
  // Desfazer; o toque no nome continua abrindo a ficha: o lápis à esquerda da lixeira; o gosto de um consumível mora na ficha: abre nela, já no
  // Vocês gostaram?
  if (mode === "gosto") {
    const lista = (gostoDe(it) || {}).v === "odiei" ? "odiados" : "amados";
    return html`<li class="ia-li gosto-li"><a class="irow" href="#/i/${encodeURIComponent(it.id)}">${head}</a><div class="iacts">
        <button type="button" class="btn icon" data-act="gosto-editar" data-id="${it.id}" aria-label="Editar ${it.name}" title="Editar">${ic("edit")}</button>
        <button type="button" class="btn icon od-tirar" data-act="gosto-tirar" data-id="${it.id}" tabindex="-1" aria-label="Tirar ${it.name} dos ${lista}" title="Tirar dos ${lista}">${ic("trash")}</button></div></li>`;
  }
  const iv = cons ? fimIv(it) // Um consumível: quanto dura (estimado); sem quantidade e sem valor
    : mode === "garantia" ? garIv(it)
    : mode === "devolver" ? garIv(it, prazoDe(it))
    : mode === "bilhete" ? garIv(it, { n: diasAte(it.warranty), ate: it.warranty }) // Até quando dá para emitir
    : mode === "venda" // Em Vendas, o preço pedido (sem ele, o valor gravado)
      ? html`<span class="iv"><span class="val">${money((it.sale || {}).price || vl(it))}</span><span class="qty">${(it.sale || {}).price ? "preço de venda" : "valor"}</span></span>`
      : html`<span class="iv"><span class="val">${money(vl(it))}</span>${qty !== "1" ? html`<span class="qty">${qtyShort(it.qty)}</span>` : ""}</span>`;
  if (pick !== null) return html`<li><button type="button" class="irow selr" data-act="sel-toggle" data-id="${it.id}" aria-pressed="${pick === true}" ?disabled=${pick === "off"}>${head}${iv}</button></li>`;
  const href = `#/i/${encodeURIComponent(it.id)}`;
  const bt = (act, icone, txt, cls = "", pressed = null) => html`<button aria-pressed=${pressed === null ? nothing : pressed} type="button" class="ia-b${cls}" data-act="${act}" data-id="${it.id}" aria-label="${txt}" title="${txt}">${ic(icone)}<span class="ia-t">${txt}</span></button>`;
  // O lápis no fim da linha abre o Editar do item
  const lapis = editar ? bt("item-edit", "edit", `Editar ${it.name}`, " ia-edit so-ic") : "";
  // O carrinho diz se está na lista (e o toque tira)
  const cart = !cons || !S.economia ? "" : cartButton(it.id);
  if (!acoes) return lapis ? html`<li class="ia-li"><a class="irow" href="${href}">${head}${iv}</a><div class="iacts">${lapis}</div></li>` : html`<li><a class="irow" href="${href}">${head}${iv}</a></li>`;
  // os botões da linha, fora do link (o toque no nome continua abrindo a ficha): num consumível com duração, o Dura até e, à direita dele, o − e o +
  // de um dia, lado a lado; num item da casa ou num bem, o Pôr à venda e, à venda, o Vendido, o Alterar venda e o Tirar da venda (no celular, os
  // três num menu: o ⋯ da linha); por último, o lápis
  if (cons) {
    const subst = bt("item-substituir", "swap", "Substituir", " ia-subst so-ic");
    const compra = pedacos([cart, bt("linha-amei", "heart", g && g.v === "amei" ? "Tirar o Amei" : "Amei", ` ia-amei so-ic${g && g.v === "amei" ? " on" : ""}`, !!(g && g.v === "amei"))]);
    if (!iv) return html`<li class="ia-li"><a class="irow" href="${href}">${head}</a><div class="iacts durs sem-dur">${subst}${compra}${lapis}</div></li>`;
    // o toque muda a data que está à vista: a duração ou a validade
    const ivBtn = pelaValidade(it) ? html`<button type="button" class="iv-btn" data-act="linha-val" data-id="${it.id}" aria-label="Alterar validade de ${it.name}" title="Alterar validade">${iv}</button>`
      : html`<button type="button" class="iv-btn" data-act="linha-dur" data-id="${it.id}" aria-label="Alterar duração de ${it.name}" title="Alterar duração">${iv}</button>`;
    // o − e o + são da duração: na linha da validade não há (menos durante os toques, para o botão não sumir debaixo do dedo)
    const passos = durNum(it.dur) && (!pelaValidade(it) || durToques.has(it.id)) ? pedacos([bt("dur-menos", "minus", "Um dia a menos", " so-ic"), bt("dur-mais", "plus", "Um dia a mais", " so-ic")]) : "";
    // O .iv-btn sai dos botões e fica ao lado do link, na grade da linha (.dur-li): a data na linha do nome e o quanto dura na linha do
    // código. O Comprei hoje, a duração contada de hoje outra vez, sem abrir a ficha
    return html`<li class="ia-li dur-li"><a class="irow" href="${href}">${head}</a>${ivBtn}<div class="iacts durs">${passos}${bt("linha-comprei", "comprei", "Comprei hoje", " ia-comprei so-ic")}${subst}${compra}${bt("linha-dur", "more", "Duração", " ia-dmenu so-ic")}${lapis}</div></li>`;
  }
  const acts = it.sale
    // Sem o ⋯; no celular, os três embaixo do item
    ? pedacos([bt("venda-vendido", "check", "Vendido", " ia-lg"), bt("venda-por", "tag", "Alterar venda", " ia-lg"), bt("venda-tirar", "close", "Tirar da venda", " ia-lg")])
    : bt("venda-por", "tag", "Pôr à venda", " ia-venda");
  return html`<li class="ia-li"><a class="irow" href="${href}">${head}${iv}</a><div class="iacts${it.sale ? " vacts" : ""}">${acts}${lapis}</div></li>`;
}
export function roomRow(r, max) {
  const v = D.roomTotals.get(r.id) || 0;
  const n = (D.byRoom.get(r.id) || []).length;
  return html`<li><a class="rrow" href="#/c/${encodeURIComponent(r.id)}">
      <span class="mt">${r.code}</span>
      <span class="rn">${pontoRoom(r.id)}${r.name}<small>${plural(n, "item", "itens")}</small></span>
      <span class="rv">${moneyR(v)}</span>
      <span class="bar"><i style="width:${max > 0 ? ((v / max) * 100).toFixed(2) : 0}%"></i></span>
      <span class="pct">${pctFmt(pct(v, D.houseTotal))}</span></a></li>`;
}

// -- início
export const secIc = (name) => html`<span class="sec-ic" aria-hidden="true">${ic(name)}</span>`;
// O cartão de um número do resumo, com o ícone ao lado do nome
export const kpiN = (...valores) => `--n:${Math.max(7, ...valores.map((v) => [...String(v)].length))}`; // As letras do número mais comprido do quadro
export const kpiCard = (icone, nome, valor, sub = "", cls = "", roda = "") => html`<div class="kpi${cls ? ` ${cls}` : ""}${roda ? " com-anel" : ""}"><span class="kpi-ic" aria-hidden="true">${ic(icone)}</span><span class="kpi-t">${nome}</span><b>${valor}</b>${roda}${sub ? html`<small>${sub}</small>` : ""}</div>`;
// O anel dos Remédios de hoje, com «feitos/total» no meio (verde com todos)
export const anel = (feitos, total, tom = "") => {
  const c = 2 * Math.PI * 15, v = total ? Math.min(1, feitos / total) : 1, rot = `${int(feitos)}/${int(total)}`;
  return html`<span class="anel${tom ? ` ${tom}` : v >= 1 ? " ok" : ""}${rot.length > 5 ? " longo" : ""}" role="img" aria-label="${int(feitos)} de ${int(total)}"><svg viewBox="0 0 36 36" aria-hidden="true"><circle class="a-bg" cx="18" cy="18" r="15"/>${v > 0 ? svg`<circle class="a-fg" cx="18" cy="18" r="15" stroke-dasharray="${(v * c).toFixed(2)} ${c.toFixed(2)}"/>` : ""}</svg><b>${rot}</b></span>`;
};
// A janela de uma caixa de seleção (selectsheet.js) abre com o ícone do que se escolhe, como as seções
export const SS_IC = { "search-tipo": "layers", "search-room": "rooms", "search-cat": "grid", "search-emp": "eye", "ai-entity": "camera", "ai-search": "search", "ai-chat": "chat",
  "voice-stt": "mic", room: "rooms", cat: "grid", "news-hora": "clock", "recall-hora": "clock" };
if (window.__selectSheet) window.__selectSheet.icon = (sel) => {
  const k = SS_IC[sel.dataset.input] || SS_IC[sel.dataset.rf] || SS_IC[sel.dataset.ctIn] || SS_IC[sel.name];
  return k ? iconText(k) : null; // o selectsheet.js é comum e em texto
};
// O título de toda janela com o ícone, como as seções (Novo cômodo, Novo item, Mover item…)
export const dlgT = (icone, titulo) => html`<span class="dlg-ic" aria-hidden="true">${ic(icone)}</span><span class="dlg-tt">${titulo}</span>`;
// O ícone pequeno antes do título de cada linha de Mais e de Configurações (padrão da família)
export const oti = (name) => html`<span class="ot-ic" aria-hidden="true">${ic(name)}</span>`;
