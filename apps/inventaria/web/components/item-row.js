/* A linha de um item nas listas. */
import { cartButton } from "../screens/item-shopping.js";
import { API } from "../api/server.js";
import { CAT, CCAT, TASTE_NAME, durUntil, durDate, durEnd, durNum, durText, stillMissing, tasteOf, dateGroup, byExpiry, valData } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { D, S, attOn, derive, hl, isCons, setRev, snippet, tagOf, upsertItem, usedAt, usedNames, vl, zonesOn } from "../core/state.js";
import { catPoint, roomPoint } from "../helpers/colors.js";
import { ic, int, money, moneyR, pct, pctFmt, plural, qtyClean, qtyShort, src } from "../helpers/format.js";
import { durTaps } from "../screens/consumable-duration.js";
import { html, intercalar, keyed, nothing, chunks, renderToText, svg } from "../shared/lit.js";
import { attUrl } from "./attachments.js";
import { cardOf, daysUntil, warUntil, warBr, warDays, dueDateOf } from "./fields.js";
import { fail, toast } from "./toast.js";

// -- linhas reutilizáveis a data final de um consumível em destaque (negrito) e a duração embaixo
export const durIv = (it) => {
  if (!durNum(it.dur)) return "";
  const until = durUntil(it);
  if (!until) return html`<span class="iv cons"><span class="val">${durText(it.dur)}</span></span>`;
  return html`<span class="iv cons"><span class="val ate${durTone(it) ? ` ${durTone(it)}` : ""}">${durEnd(it) ? "acabou em" : "até"} ${shortUntil(it)}</span><span class="qty">${durText(it.dur)}</span></span>`;
};
// A cor da data: fim (já acabou), semana (até o domingo, o Esta semana do Agrupar por) ou mes (até o fim do mês)
export const dateTone = (d, today = new Date()) => {
  const g = dateGroup(d, today);
  if (g === "acabou") return "at-end";
  if (g === "semana") return "week";
  return d && d.getFullYear() === today.getFullYear() && d.getMonth() === today.getMonth() ? "month" : "";
};
export const durTone = (it, today) => dateTone(durDate(it), today);
// sem o ano, neste ano e a até 90 dias de hoje: em dezembro, «até 02/01» não deixa dúvida e o nome do item tem lugar
export const noYear = (br) => {
  const [d, m, y] = br.split("/").map(Number), now = new Date();
  return y === now.getFullYear() || Math.abs(new Date(y, m - 1, d) - now) < 90 * 864e5 ? br.slice(0, 5) : br;
};
export const shortUntil = (it) => noYear(durUntil(it));
// a validade, no desenho das Garantias vencendo: o dia em destaque («vence em 30/12», «venceu em 20/12») e quanto falta embaixo, nos
// últimos 60 dias, como a garantia na ficha
export const valTxt = (it) => `${stillMissing(valData(it)) < 0 ? "venceu em" : "vence em"} ${noYear(warBr(it.validade))}`;
export const valMissing = (it) => { const n = stillMissing(valData(it)); return n === null || n < 0 || n > 60 ? "" : n === 0 ? "é hoje" : n === 1 ? "falta 1 dia" : `faltam ${n} dias`; };
// o que vem antes na linha: o Dura até, com a duração embaixo, ou a validade
const endIv = (it) => {
  if (!byExpiry(it)) return durIv(it);
  const hue = dateTone(valData(it)), missing = valMissing(it);
  return html`<span class="iv cons"><span class="val ate${hue ? ` ${hue}` : ""}">${valTxt(it)}</span>${missing ? html`<span class="qty">${missing}</span>` : ""}</span>`;
};
// Até quando vale a garantia e quantos dias faltam, no lugar do valor (as Garantias vencendo do Agora)
const warIv = (it, p) => { // P, o prazo de devolver (o Dá para devolver do Agora)
  const n = p ? p.n : warDays(it);
  return html`<span class="iv cons"><span class="val ate">até ${noYear(warBr(p ? p.ate : warUntil(it)))}</span><span class="qty">${n === 0 ? "acaba hoje" : n === 1 ? "falta 1 dia" : `faltam ${n} dias`}</span></span>`;
};
// Emprestado: com quem está, na linha («com Beto») e na ficha («Com Beto desde 20/12»)
const lentTag = (it) => (it.lentTo && !isCons(it.room) ? html`<span class="lent-tag">${ic("user", "sm")}<span>com ${it.lentTo}</span></span>` : "");
export function lentHtml(it) {
  return html`<h3 class="inews-h">${ic("user")}Emprestado</h3>
      <p class="sale-l" data-slot="emp-l"><b>Com ${it.lentTo}</b> desde ${noYear(warBr(it.lentAt))}</p>
      <div class="sale-b"><button type="button" class="btn primary" data-act="item-devolvido" data-id="${it.id}">${ic("check")}Devolvido</button></div>`;
}
// na ficha, até quando vai com a do cartão, o bilhete (Já emiti o bilhete) e, com os Anexos, onde guardar o bilhete, a nota e a fatura
// juntos: o que já está nos Anexos baixa, o que falta pede o arquivo
export const DOCS_CARD = [["Bilhete", /bilhete/i, "Bilhete do cartão"], ["Nota", /nota|danfe|cupom|nf-?c?e/i, "Nota fiscal"], ["Fatura", /fatura/i, "Fatura do cartão"]];
export function cardHtml(it) {
  const c = cardOf(it), id = it.id;
  if (!c || daysUntil(c.ate) < 0) return "";
  const isValid = daysUntil(it.warranty) >= 0;
  const doc = ([name, re]) => {
    const a = (it.anexos || []).find((x) => re.test(x.nome || ""));
    return a ? html`<a class="btn sm" data-act="anexo-baixar" href="${attUrl(it.id, a)}" download="${a.nome}" aria-label="Baixar: ${a.nome}" title="Baixar">${ic("check", "sm")}${name}</a>`
      : html`<button type="button" class="btn sm" data-act="cartao-doc" data-id="${id}" data-v="${name}" aria-label="Guardar: ${name}" title="Guardar">${ic("plus", "sm")}${name}</button>`;
  };
  return html`<h3 class="inews-h">${ic("seguro")}Garantia do cartão</h3>
      <p class="sale-l" data-slot="cartao-ate">${c.bilhete || isValid ? html`<b>Garantia até ${warBr(c.ate)}</b>, com a do cartão` : html`A garantia do fabricante acabou em ${warBr(it.warranty)}. A do cartão vai até <b>${warBr(c.ate)}</b>, se o bilhete foi emitido antes.`}</p>
      <p class="help">${c.nome}. Quem confirma é o banco.</p>
      ${c.bilhete ? html`<p class="car-bil ok" data-slot="bilhete">${ic("check", "sm")}<span>Bilhete emitido</span></p>`
      : isValid ? html`<p class="car-bil" data-slot="bilhete">${ic("alert", "sm")}<span>Emita o bilhete antes que dê defeito: sem ele, a garantia do cartão não vale.</span></p>` : ""}
      ${attOn() ? html`<div class="car-docs" data-choice-grid role="group" aria-label="Guardar juntos">${DOCS_CARD.map(doc)}</div>` : ""}
      <div class="sale-b"><button type="button" class="btn${c.bilhete ? "" : " primary"}" data-act="bilhete" data-id="${id}">${c.bilhete ? html`${ic("close")}Desmarcar o bilhete` : html`${ic("check")}Já emiti o bilhete`}</button></div>`;
}
export async function markTicket(it) {
  const was = (it.card || {}).bilhete || "", id = (it.card || {}).id;
  const writes = async (v) => { const r = await API.put(`api/items/${encodeURIComponent(it.id)}`, { card: { id, bilhete: v }, _base: D.itemById.get(it.id)?.updatedAt }); setRev(r.rev); upsertItem(r.item); derive(); refreshAll(); };
  try {
    await writes(!was);
    toast(was ? "Bilhete desmarcado" : "Bilhete emitido", { action: "Desfazer", onAction: () => writes(was).catch(fail) });
  } catch (e) { fail(e); }
}
export async function returned(it) {
  const url = `api/items/${encodeURIComponent(it.id)}`, before = { lentTo: it.lentTo, lentAt: it.lentAt };
  const writes = async (body) => { const r = await API.put(url, { ...body, _base: D.itemById.get(it.id)?.updatedAt }); setRev(r.rev); upsertItem(r.item); derive(); refreshAll(); };
  try {
    await writes({ lentTo: "" });
    toast("Devolvido", { action: "Desfazer", onAction: () => writes(before).catch(fail) });
  } catch (e) { fail(e); }
}
export function itemRow(it, { toks = [], mode = "global", pick = null, acoes: actions = false, editar: edit = actions, pe: foot = "", pilha: battery = null } = {}) { // pe: Os botões do Conferir; pilha: A linha das Pilhas fracas
  const ph = it.photos && it.photos[0];
  const room = D.roomById.get(it.room);
  let where;
  if (mode === "room") where = intercalar([usedAt(it).length ? html`<b class="used">${usedNames(it)}</b>` : "", it.details ? hl(snippet(it.details), toks) : ""].filter(Boolean), " · "); // O cômodo onde o consumível é usado
  // a categoria com o pontinho na cor dela
  else if (mode === "cons" || (mode === "bens" && isCons(it.room))) where = chunks([catPoint(CCAT[it.cat] ? it.cat : "c-outros"), [CCAT[it.cat] || "Outros", usedNames(it)].filter(Boolean).join(" · ")]);
  else if (mode === "bens") where = chunks([catPoint(CAT[it.cat] ? it.cat : "outros"), CAT[it.cat] || "Outros"]);
  else if (mode === "venda") where = chunks([roomPoint(it.room), [room?.name, (it.sale || {}).note].filter(Boolean).join(" · ")]);
  else if (mode === "gosto") where = ""; // Mais › Amados: o porquê numa linha dele, embaixo (no celular, o .z some)
  else where = chunks([roomPoint(it.room), hl([room?.name, zonesOn() ? it.zone : ""].filter(Boolean).join(", "), toks)]); // O pontinho na cor do cômodo
  const qty = qtyClean(it.qty);
  // A etiqueta do Odiei; a do Amei, onde a linha não tem o coração (os arquivados, a busca)
  const g = isCons(it.room) && mode !== "gosto" ? tasteOf(it) : null;
  const gTag = chunks([g && !(actions && g.v === "amei" && pick === null) ? html`<span class="taste-tag ${g.v}">${ic(g.v === "amei" ? "heart" : "thumbs-down", "sm")}${TASTE_NAME[g.v]}</span>` : "", mode === "gosto" && it.archived ? html`<span class="file-tag">Arquivado</span>` : ""]);
  const byL = mode === "gosto" && (tasteOf(it) || {}).por ? html`<span class="taste-why-l">${tasteOf(it).por}</span>` : "";
  // a foto com o nome dela: numa lista que muda, a linha de outro item não mostra a de antes enquanto a nova carrega
  const thumb = ph ? keyed(ph, html`<img class="thumb" src="${src(ph)}" alt="" loading="lazy" decoding="async" width="56" height="56">`) : html`<span class="thumb">${ic("tag")}</span>`;
  const head = html`${pick === null ? "" : html`<span class="pk" aria-hidden="true">${ic("check", "sm")}</span>`}${thumb}
      <span class="ib"><span class="nm">${hl(it.name, toks)}</span>
        <span class="meta"><span class="mt soft">${tagOf(it)}</span>${it.sale && mode !== "venda" ? html`<span class="sale-tag">À venda</span>` : ""}${lentTag(it)}${gTag}${where ? html`<span class="z">${where}</span>` : ""}</span>${byL}</span>`;
  if (foot) return html`<li class="confirm-li" data-busca="${[it.name, tagOf(it), it.zone, it.details, it.brand, it.model].filter(Boolean).join(" ")}"><a class="irow" href="#/i/${encodeURIComponent(it.id)}">${head}</a>${foot}</li>`;
  if (battery) return html`<li class="ai-li"><a class="irow" href="#/i/${encodeURIComponent(it.id)}">${head}<span class="iv"><span class="val">${battery.pilha}</span><span class="qty">bateria ${battery.valor}</span></span></a>${S.economia
    ? html`<div class="iacts">${cartButton(battery.compra.id)}</div>` : ""}</li>`;
  const cons = isCons(it.room);
  // Em Mais › Amados e odiados, sem o estado (acabou em, a duração) e com a lixeira das marcas, que tira o Amei ou o Odiei (como na ficha), com o
  // Desfazer; o toque no nome continua abrindo a ficha: o lápis à esquerda da lixeira; o gosto de um consumível mora na ficha: abre nela, já no
  // Vocês gostaram?
  if (mode === "gosto") {
    const itemList = (tasteOf(it) || {}).v === "odiei" ? "odiados" : "amados";
    return html`<li class="ai-li taste-li"><a class="irow" href="#/i/${encodeURIComponent(it.id)}">${head}</a><div class="iacts">
        <button type="button" class="btn icon" data-act="gosto-editar" data-id="${it.id}" aria-label="Editar ${it.name}" title="Editar">${ic("edit")}</button>
        <button type="button" class="btn icon hated-remove" data-act="gosto-tirar" data-id="${it.id}" tabindex="-1" aria-label="Tirar ${it.name} dos ${itemList}" title="Tirar dos ${itemList}">${ic("trash")}</button></div></li>`;
  }
  const iv = cons ? endIv(it) // Um consumível: quanto dura (estimado); sem quantidade e sem valor
    : mode === "garantia" ? warIv(it)
    : mode === "devolver" ? warIv(it, dueDateOf(it))
    : mode === "bilhete" ? warIv(it, { n: daysUntil(it.warranty), ate: it.warranty }) // Até quando dá para emitir
    : mode === "venda" // Em Vendas, o preço pedido (sem ele, o valor gravado)
      ? html`<span class="iv"><span class="val">${money((it.sale || {}).price || vl(it))}</span><span class="qty">${(it.sale || {}).price ? "preço de venda" : "valor"}</span></span>`
      : html`<span class="iv"><span class="val">${money(vl(it))}</span>${qty !== "1" ? html`<span class="qty">${qtyShort(it.qty)}</span>` : ""}</span>`;
  if (pick !== null) return html`<li><button type="button" class="irow selr" data-act="sel-toggle" data-id="${it.id}" aria-pressed="${pick === true}" ?disabled=${pick === "off"}>${head}${iv}</button></li>`;
  const href = `#/i/${encodeURIComponent(it.id)}`;
  const bt = (act, iconName, txt, cls = "", pressed = null) => html`<button aria-pressed=${pressed === null ? nothing : pressed} type="button" class="ai-b${cls}" data-act="${act}" data-id="${it.id}" aria-label="${txt}" title="${txt}">${ic(iconName)}<span class="ai-t">${txt}</span></button>`;
  // O lápis no fim da linha abre o Editar do item
  const pencil = edit ? bt("item-edit", "edit", `Editar ${it.name}`, " ai-edit only-ic") : "";
  // O carrinho diz se está na lista (e o toque tira)
  const cart = !cons || !S.economia ? "" : cartButton(it.id);
  if (!actions) return pencil ? html`<li class="ai-li"><a class="irow" href="${href}">${head}${iv}</a><div class="iacts">${pencil}</div></li>` : html`<li><a class="irow" href="${href}">${head}${iv}</a></li>`;
  // os botões da linha, fora do link (o toque no nome continua abrindo a ficha): num consumível com duração, o Dura até e, à direita dele, o − e o +
  // de um dia, lado a lado; num item da casa ou num bem, o Pôr à venda e, à venda, o Vendido, o Alterar venda e o Tirar da venda (no celular, os
  // três num menu: o ⋯ da linha); por último, o lápis
  if (cons) {
    const subst = bt("item-substituir", "swap", "Substituir", " ia-subst only-ic");
    const purchase = chunks([cart, bt("linha-amei", "heart", g && g.v === "amei" ? "Tirar o Amei" : "Amei", ` ai-loved only-ic${g && g.v === "amei" ? " on" : ""}`, !!(g && g.v === "amei"))]);
    if (!iv) return html`<li class="ai-li"><a class="irow" href="${href}">${head}</a><div class="iacts durs no-dur">${subst}${purchase}${pencil}</div></li>`;
    // o toque muda a data que está à vista: a duração ou a validade
    const ivBtn = byExpiry(it) ? html`<button type="button" class="iv-btn" data-act="linha-val" data-id="${it.id}" aria-label="Alterar validade de ${it.name}" title="Alterar validade">${iv}</button>`
      : html`<button type="button" class="iv-btn" data-act="linha-dur" data-id="${it.id}" aria-label="Alterar duração de ${it.name}" title="Alterar duração">${iv}</button>`;
    // o − e o + são da duração: na linha da validade não há (menos durante os toques, para o botão não sumir debaixo do dedo)
    const steps = durNum(it.dur) && (!byExpiry(it) || durTaps.has(it.id)) ? chunks([bt("dur-menos", "minus", "Um dia a menos", " only-ic"), bt("dur-mais", "plus", "Um dia a mais", " only-ic")]) : "";
    // O .iv-btn sai dos botões e fica ao lado do link, na grade da linha (.duration-li): a data na linha do nome e o quanto dura na linha do
    // código. O Comprei hoje, a duração contada de hoje outra vez, sem abrir a ficha
    return html`<li class="ai-li duration-li"><a class="irow" href="${href}">${head}</a>${ivBtn}<div class="iacts durs">${steps}${bt("linha-comprei", "comprei", "Comprei hoje", " ai-bought only-ic")}${subst}${purchase}${bt("linha-dur", "more", "Duração", " ai-dmenu only-ic")}${pencil}</div></li>`;
  }
  const acts = it.sale
    // Sem o ⋯; no celular, os três embaixo do item
    ? chunks([bt("venda-vendido", "check", "Vendido", " ai-lg"), bt("venda-por", "tag", "Alterar venda", " ai-lg"), bt("venda-tirar", "close", "Tirar da venda", " ai-lg")])
    : bt("venda-por", "tag", "Pôr à venda", " ai-sale");
  return html`<li class="ai-li"><a class="irow" href="${href}">${head}${iv}</a><div class="iacts${it.sale ? " vacts" : ""}">${acts}${pencil}</div></li>`;
}
export function roomRow(r, max) {
  const v = D.roomTotals.get(r.id) || 0;
  const n = (D.byRoom.get(r.id) || []).length;
  return html`<li><a class="rrow" href="#/c/${encodeURIComponent(r.id)}">
      <span class="mt">${r.code}</span>
      <span class="rn">${roomPoint(r.id)}${r.name}<small>${plural(n, "item", "itens")}</small></span>
      <span class="rv">${moneyR(v)}</span>
      <span class="bar"><i style="width:${max > 0 ? ((v / max) * 100).toFixed(2) : 0}%"></i></span>
      <span class="pct">${pctFmt(pct(v, D.houseTotal))}</span></a></li>`;
}

// -- início
export const sectionIcon = (name) => html`<span class="sec-ic" aria-hidden="true">${ic(name)}</span>`;
// O cartão de um número do resumo, com o ícone ao lado do nome
export const kpiN = (...values) => `--n:${Math.max(7, ...values.map((v) => [...String(v)].length))}`; // As letras do número mais comprido do quadro
export const kpiCard = (iconName, name, value, sub = "", cls = "", runs = "") => html`<div class="kpi${cls ? ` ${cls}` : ""}${runs ? " with-ring" : ""}"><span class="kpi-ic" aria-hidden="true">${ic(iconName)}</span><span class="kpi-t">${name}</span><b>${value}</b>${runs}${sub ? html`<small>${sub}</small>` : ""}</div>`;
// O anel dos Remédios de hoje, com «feitos/total» no meio (verde com todos)
export const ring = (done, total, hue = "") => {
  const c = 2 * Math.PI * 15, v = total ? Math.min(1, done / total) : 1, labelText = `${int(done)}/${int(total)}`;
  return html`<span class="progress-ring${hue ? ` ${hue}` : v >= 1 ? " ok" : ""}${labelText.length > 5 ? " long" : ""}" role="img" aria-label="${int(done)} de ${int(total)}"><svg viewBox="0 0 36 36" aria-hidden="true"><circle class="a-bg" cx="18" cy="18" r="15"/>${v > 0 ? svg`<circle class="a-fg" cx="18" cy="18" r="15" stroke-dasharray="${(v * c).toFixed(2)} ${c.toFixed(2)}"/>` : ""}</svg><b>${labelText}</b></span>`;
};
// A janela de uma caixa de seleção (select-sheet.js) abre com o ícone do que se escolhe, como as seções
export const SS_IC = { "search-tipo": "layers", "search-room": "rooms", "search-cat": "grid", "search-emp": "eye", "ai-entity": "camera", "ai-search": "search", "ai-chat": "chat",
  "voice-stt": "mic", room: "rooms", cat: "grid", "news-hora": "clock", "recall-hora": "clock" };
if (window.__selectSheet) window.__selectSheet.icon = (sel) => {
  const k = SS_IC[sel.dataset.input] || SS_IC[sel.dataset.rf] || SS_IC[sel.dataset.ctIn] || SS_IC[sel.name];
  return k ? renderToText(ic(k)) : null;
};
// O título de toda janela com o ícone, como as seções (Novo cômodo, Novo item, Mover item…)
export const dlgT = (iconName, title) => html`<span class="dlg-ic" aria-hidden="true">${ic(iconName)}</span><span class="dlg-tt">${title}</span>`;
// O ícone pequeno antes do título de cada linha de Mais e de Configurações (padrão da família)
export const oti = (name) => html`<span class="ot-ic" aria-hidden="true">${ic(name)}</span>`;
