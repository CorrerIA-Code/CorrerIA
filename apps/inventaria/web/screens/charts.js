/* Os Gráficos. */
import { API } from "../api/server.js";
import { usageName } from "../components/ai-usage.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { warUntil, warDays } from "../components/fields.js";
import { ring, dlgT, kpiCard, kpiN, sectionIcon } from "../components/item-row.js";
import { fail } from "../components/toast.js";
import { CAT, DUE, finalDate, byExpiry, dueGroup } from "../core/constants.js";
import { refreshAll, renderView } from "../core/render.js";
import { base } from "../core/router.js";
import { houseNumber, ASSETS_GROUPS, D, S, aiOn, attOn, assetsGroup, assetsOn, consOn, deprecOn, localDay, warOn, isAssets, electricityKwh, electricityOn, electricityBrl, todayValue, vl, isoDay } from "../core/state.js";
import { catColor, roomColor } from "../helpers/colors.js";
import { numTxt, $, $$, PREVIEW, RS, ic, int, moneyR, nf1, pct, plural } from "../helpers/format.js";
import { aiUsageChart } from "../shared/ai-usage-by-kind.js";
import { cardsChart, moveChart, chartsSortOrder } from "../shared/card-order.js";
import { draw, asText, html, keyed, live, nothing, chunks, repeat, svg } from "../shared/lit.js";
import { quotasChartHtml } from "./external-apis.js";
import { emptyMark, firstItem } from "./home.js";
import { handle } from "./room-forms.js";
import { extInteg } from "./settings.js";

// -- Gráficos: os que levam a uma ação (o newCharts) e onde está o valor da casa. Barras de uma cor só (a do app), da
// maior para a menor, com o valor escrito (o gráfico não depende do toque), e o patrimônio mês a mês.
const MONTH_C = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
export const moneyK = (v) => { // eixo e colunas: R$ 900, R$ 12 mil, R$ 1,2 mi
  v = Math.round(+v || 0);
  if (v >= 1e6) return `${RS}${nf1.format(v / 1e6)} mi`;
  if (v >= 1e4) return `${RS}${int(Math.round(v / 1000))} mil`;
  if (v >= 1000) return `${RS}${nf1.format(v / 1000)} mil`;
  return RS + int(v);
};
export const pctTxt = (v, t) => { const p = pct(v, t); return `${p >= 10 || p === 0 ? int(Math.round(p)) : nf1.format(p)}%`; };
// os gráficos da casa (cômodos, categorias, mais valiosos) são só dos itens da casa; os bens (fora de casa) têm o deles.
// O patrimônio (o número do alto e o mês a mês) soma tudo.
export function chartData() {
  const total = D.houseTotal;
  const house = D.pat.filter((i) => !isAssets(i.room)); // o patrimônio: sem os consumíveis
  const rooms = D.rooms.map((r) => ({ r, v: D.roomTotals.get(r.id) || 0, n: (D.byRoom.get(r.id) || []).length })).filter((x) => x.n).sort((a, b) => b.v - a.v || b.n - a.n);
  const ct = new Map();
  for (const i of house) { const k = CAT[i.cat] ? i.cat : "outros", t = ct.get(k) || { value: 0, count: 0 }; t.value += vl(i); t.count++; ct.set(k, t); }
  const cats = [...ct].map(([k, t]) => ({ k, name: CAT[k] || "Outros", v: t.value, n: t.count })).sort((a, b) => b.v - a.v || b.n - a.n);
  const items = house.toSorted((a, b) => vl(b) - vl(a));
  const valued = items.filter((i) => vl(i) > 0);
  const top10 = items.slice(0, 10).reduce((s, i) => s + vl(i), 0);
  let acc = 0, half = 0; // quantos cômodos somam metade
  for (const x of rooms) { if (acc * 2 >= total) break; acc += x.v; half++; }
  // patrimônio mês a mês, pela data de cadastro, do primeiro mês até hoje
  const ym = (d) => String(d || "").slice(0, 7);
  const months = [...new Set(D.pat.map((i) => ym(i.createdAt)).filter(Boolean))].sort();
  let seriesList = [];
  if (months.length >= 2) {
    const now = new Date(), last = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
    const add = new Map();
    for (const i of D.pat) { const m = ym(i.createdAt) || months[0]; add.set(m, (add.get(m) || 0) + vl(i)); }
    let [y, mo] = months[0].split("-").map(Number), sum = 0;
    for (let k = 0; k < 120; k++) { // até 10 anos
      const key = `${y}-${String(mo).padStart(2, "0")}`;
      sum += add.get(key) || 0;
      seriesList.push({ key, label: `${MONTH_C[mo - 1]}/${String(y).slice(2)}`, v: sum, add: add.get(key) || 0 });
      if (key >= last && key >= months[months.length - 1]) break;
      mo++; if (mo > 12) { mo = 1; y++; }
    }
  }
  const assets = D.bensItems.toSorted((a, b) => vl(b) - vl(a));
  const groups = ASSETS_GROUPS.map(([k, name]) => ({ k, name, v: assets.filter((i) => assetsGroup(i) === k).reduce((s, i) => s + vl(i), 0) })).filter((g) => g.v > 0).sort((a, b) => b.v - a.v);
  return { total, rooms, cats, items, valued, top10, half, series: seriesList, bens: assets, groups, photos: house.filter((i) => (i.photos || []).length).length };
}
// Nenhuma linha abre outra tela. x.vt: o texto no lugar do valor (a data de uma garantia); max: a escala; itens: uma linha por item, com o nome
// comprido (na barra estreita, o nome em cima e o valor embaixo)
function hbars(rows, account = false, max = Math.max(...rows.map((x) => x.v), 1), items = false) { // barras de uma cor, da maior para a menor (conta: quantos, não reais)
  const fmt = account ? int : moneyR;
  // x.cor: a cor da categoria
  return html`<ul class="hbars${items ? " itens" : ""}">${rows.map((x) => html`<li><div class="hbar" data-accent=${x.cor || nothing}>
        <span class="hb-t"><span class="hb-n">${x.cor ? html`<span class="cat-dot" aria-hidden="true"></span>` : ""}${x.tag || ""}<b>${x.name}</b></span><span class="hb-s">${x.sub}</span></span>
        <span class="hb-v"><b>${x.vt != null ? x.vt : fmt(x.v)}</b><span>${x.share}</span></span>
        <span class="hb-bar" aria-hidden="true"><i style="width:${Math.max(0.6, (x.v / max) * 100).toFixed(2)}%"></i></span></div></li>`)}</ul>`;
}
// Os números de uma linha, mês a mês, para quem não vê o desenho (como no PDF)
const seriesNumbers = (seriesList) => seriesList.map((x) => `${x.label}, ${moneyR(x.v)}${x.prev ? " (previsão)" : ""}`).join("; ");
// Os gráficos que levam a uma ação, cada um com a frase que diz se a notícia é boa ou ruim (na cor do sinal). As mesmas contas do graficos.py (o PDF
// e a ferramenta indicadores do CorrerIA; o e2e_action_charts confere as frases). O Categorias dos consumíveis saiu: só contava.
const cmpTxt = (a, b) => (a < b ? -1 : a > b ? 1 : 0); // a ordem do Python (pelos códigos), não a do idioma
const dm = (d) => `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}`;
// O que acaba e quando: os consumíveis pelo Dura até ou pela validade, o que vem antes, nos grupos do Vencimento
function expiryDate() {
  if (!consOn()) return null;
  const its = D.consItems || [];
  const with_ = its.filter((it) => finalDate(it)).map((it) => [it, isoDay(finalDate(it))]).sort((a, b) => cmpTxt(a[1], b[1]) || cmpTxt(a[0].name || "", b[0].name || ""));
  if (!with_.length) return null;
  const today = new Date(), h = isoDay(today);
  const groups = DUE.filter(([k]) => k !== "sem").map(([k, name]) => { const items = with_.filter(([it]) => dueGroup(it, today) === k).map(([it]) => it); return { k, nome: name, itens: items, n: items.length }; });
  const ranOut = groups[0].n, week = groups[1].n, nxt = with_.find(([, f]) => f >= h);
  const [passed, arrives] = groups.map((g) => g.itens.some(byExpiry)); // Algum pela validade
  const [sentence, signal] = ranOut ? [`${plural(ranOut, `consumível já acabou${passed ? " ou venceu" : ""}`, `consumíveis já acabaram${passed ? " ou venceram" : ""}`)}: hora de comprar de novo.`, "ruim"]
    : week ? [`${plural(week, `consumível acaba${arrives ? " ou vence" : ""}`, `consumíveis acabam${arrives ? " ou vencem" : ""}`)} esta semana.`, "ruim"]
      : nxt ? [`Nada acaba esta semana: o próximo, ${nxt[0].name || ""}, ${byExpiry(nxt[0]) ? "vence em" : "dura até"} ${dm(finalDate(nxt[0]))}.`, "bom"] : ["Nada acaba esta semana.", "bom"];
  return { grupos: groups, total: with_.length, sem: its.length - with_.length, frase: sentence, sinal: signal };
}
// Garantias vencendo: as que acabam nos próximos dias (90 de início), a mais perto primeiro, com o anexo do item (o Baixar)
function warrantiesData() {
  if (!warOn()) return null;
  const with_ = D.pat.map((it) => [it, warDays(it)]).filter(([, n]) => n != null);
  if (!with_.length) return null;
  const window = houseNumber("garantia_grafico");
  const rows = with_.filter(([, n]) => n >= 0 && n <= window).sort((a, b) => a[1] - b[1] || cmpTxt(a[0].name || "", b[0].name || ""))
    .map(([it, n]) => ({ it, n, anexo: (attOn() && (it.anexos || [])[0]) || null }));
  const p = rows[0], one = rows.length === 1;
  const [sentence, signal] = p ? [`${plural(rows.length, "garantia acaba", "garantias acabam")} nos próximos ${window} dias${one ? ": " : "; a primeira, "}${p.it.name || ""}, ${p.n === 0 ? "hoje" : `em ${dm(localDay(warUntil(p.it)))}`}.`, "ruim"]
    : [`Nenhuma garantia acaba nos próximos ${window} dias.`, "bom"];
  return { linhas: rows, total: with_.length, frase: sentence, sinal: signal };
}
// Os itens da casa de R$ 1 mil ou mais, ou do valor que a casa escolheu (o valor de hoje, como nos outros gráficos; os bens e os consumíveis não entram) sem foto ou, com os Anexos,
// sem nenhum anexo (a nota fiscal), o mais caro primeiro; cada linha abre o item. A mesma conta do graficos.valiosos (o PDF e a ferramenta
// indicadores do CorrerIA). Só a foto conta.
const from = (v) => RS + (v < 1e6 && v % 1000 === 0 ? `${v / 1000} mil` : numTxt(v));
function valuablesData() {
  const minimum = houseNumber("valioso_reais"), least = from(minimum);
  const expensive = D.pat.filter((it) => !isAssets(it.room)).map((it) => [it, vl(it)]).filter(([, v]) => v >= minimum)
    .sort((a, b) => b[1] - a[1] || cmpTxt(a[0].name || "", b[0].name || ""));
  if (!expensive.length) return null;
  const rows = expensive.filter(([it]) => !(it.photos || []).length).map(([it, v]) => ({ it, v })), p = rows[0];
  const total = rows.reduce((s, x) => s + Math.round(x.v * 100) / 100, 0);
  const [sentence, signal] = rows.length === 1 ? [`${p.it.name || ""}, de ${moneyR(p.v)}, está sem foto.`, "ruim"]
    : rows.length ? [`${plural(rows.length, "item", "itens")} de ${least} ou mais estão sem foto, ${moneyR(total)} ao todo; o mais caro, ${p.it.name || ""}.`, "ruim"]
      : [expensive.length === 1 ? `O item de ${least} ou mais tem foto.` : `Os ${plural(expensive.length, "item", "itens")} de ${least} ou mais têm foto.`, "bom"];
  return { linhas: rows, total: expensive.length, frase: sentence, sinal: signal };
}
// Valor dos bens daqui a um ano (a Depreciação dos bens; com o Valor de hoje): o valor dos bens de 11 meses atrás a daqui a 12 (o 12º ponto é hoje); um bem
// conta do dia do valor dele
function deprecData() {
  if (!deprecOn() || !assetsOn()) return null;
  const with_ = (D.bensItems || []).filter((it) => +it.value > 0 && localDay(it.valueAt || it.createdAt));
  if (!with_.length) return null;
  const h = new Date(), series = [];
  for (let k = -11; k <= 12; k++) {
    const d = new Date(h.getFullYear(), h.getMonth() + k, 1);
    d.setDate(Math.min(h.getDate(), new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()));
    const v = with_.reduce((s, it) => (d >= localDay(it.valueAt || it.createdAt) ? s + todayValue(it, d) : s), 0);
    series.push({ label: `${MONTH_C[d.getMonth()]}/${String(d.getFullYear()).slice(2)}`, v: Math.round(v * 100) / 100, prev: k > 0 });
  }
  const now = series[11].v, year = series[23].v, diff = year - now;
  const [sentence, signal] = Math.round(diff) < 0 ? [`Os bens perdem ${moneyR(-diff)} (${pctTxt(-diff, now)}) nos próximos 12 meses: de ${moneyR(now)} para ${moneyR(year)}.`, "ruim"]
    : Math.round(diff) > 0 ? [`Os bens ganham ${moneyR(diff)} (${pctTxt(diff, now)}) nos próximos 12 meses: de ${moneyR(now)} para ${moneyR(year)}.`, "bom"]
      : ["Os bens não perdem valor nos próximos 12 meses.", "neutro"];
  return { serie: series, frase: sentence, sinal: signal };
}
// os gráficos novos, na ordem: o que acaba, as garantias, os valiosos sem foto e a depreciação (o Amados × odiados saiu na 1.190.0: «popde tirar
// fora esse nos gráfricos e relatório»). A tela Gráficos e o Relatório usam os mesmos
export function newCharts() {
  const out = [], cap = (t) => html`<p class="muted bands-cap">${t}</p>`;
  const a = expiryDate();
  if (a) out.push({ id: "acaba", icon: "hourglass", title: "O que acaba e quando", d: a,
    body: chunks([hbars(a.grupos.filter((g) => g.n).map((g) => ({ name: g.nome, sub: g.itens.slice(0, 2).map((it) => it.name).join(", ") + (g.n > 2 ? "…" : ""), v: g.n, share: pctTxt(g.n, a.total) })), true), a.sem ? cap(`${plural(a.sem, "consumível está", "consumíveis estão")} sem duração.`) : ""]) });
  const g = warrantiesData();
  if (g) out.push({ id: "garantias", icon: "calendar", title: "Garantias vencendo", d: g,
    body: g.linhas.length ? chunks([hbars(g.linhas.slice(0, 10).map(({ it, n, anexo: attachment }) => ({ name: it.name, sub: attachment ? attachment.nome : "",
      v: n, vt: dm(localDay(warUntil(it))), share: n === 0 ? "hoje" : plural(n, "dia", "dias") })), true, houseNumber("garantia_grafico"), true), g.linhas.length > 10 ? cap(`E mais ${plural(g.linhas.length - 10, "garantia", "garantias")}.`) : ""]) : "" });
  const v = valuablesData();
  if (v) out.push({ id: "valiosos", icon: "image", title: "Valiosos sem foto", d: v,
    body: v.linhas.length ? chunks([hbars(v.linhas.slice(0, 10).map(({ it, v: val }) => ({ name: it.name,
      sub: D.roomById.get(it.room)?.name || "", v: val, share: "" })), false, undefined, true), v.linhas.length > 10 ? cap(`E mais ${plural(v.linhas.length - 10, "item", "itens")}.`) : ""]) : "" });
  const dp = deprecData();
  if (dp) out.push({ id: "deprec", icon: "clock", title: "Valor dos bens daqui a um ano", d: dp,
    body: html`<div class="area" data-slot="area" data-serie="deprec" role="img" aria-label="Valor dos bens mês a mês: ${seriesNumbers(dp.serie)}"></div>` });
  return out;
}
export const leadSign = (g) => html`<p class="lead ${g.d.sinal}">${g.d.frase}</p>`;
const newPanel = (g) => html`<section class="panel" id="g-${g.id}"><h2>${sectionIcon(g.icon)}${g.title}</h2>${leadSign(g)}${g.body}</section>`;
/* Os gráficos que só repartem o valor (os cômodos, as categorias, os mais valiosos e os bens) não dizem se a notícia é boa ou ruim nem levam a uma
   ação: ficam juntos em «Onde está o valor», no fim, fechado de início nos Gráficos (data-recolhida; o Relatório e o PDF mostram aberto). As Faixas
   de valor saíram. pre: o começo dos ids (g nos Gráficos, rg no Relatório); leads: a frase de cada um (só nos Gráficos, como antes). */
export function whereAmount(c, pre, leads) {
  const T = c.total, nb = c.bens.length, of = nb ? "do que há em casa" : "do patrimônio";
  const lead = (t) => (leads && T > 0 ? html`<p class="lead">${t}</p>` : "");  // Sem nenhum valor na casa, não há o que repartir
  const part = (id, icon, title, body) => html`<div class="value-part" id="${pre}-${id}"><h3>${sectionIcon(icon)}${title}</h3>${body}</div>`;
  const top = c.valued.slice(0, 10);
  return chunks([
    c.rooms.length ? part("rooms", "rooms", "Cômodos", chunks([c.rooms.length > 1 ? lead(c.half === 1 ? `${asText(c.rooms[0].r.name)} tem ${pctTxt(c.rooms[0].v, T)} ${of}.` : `${int(c.half)} cômodos somam metade ${of}.`) : "", hbars(c.rooms.map((x) => ({ tag: html`<span class="mt soft">${x.r.code}</span>`, cor: roomColor(x.r.id), name: x.r.name, sub: plural(x.n, "item", "itens"), v: x.v, share: pctTxt(x.v, T) })))])) : "",
    c.cats.length ? part("cats", "grid", "Categorias", chunks([c.cats.length > 1 ? lead(`${asText(c.cats[0].name)} vale ${pctTxt(c.cats[0].v, T)} do total.`) : "", hbars(c.cats.map((x) => ({ cor: catColor(x.k), name: x.name, sub: plural(x.n, "item", "itens"), v: x.v, share: pctTxt(x.v, T) })))])) : "",
    top.length ? part("top", "gem", "Itens mais valiosos", chunks([c.items.length >= 10 ? lead(`Os 10 itens mais caros somam ${pctTxt(c.top10, T)} ${of}.`) : "", hbars(top.map((i) => ({ name: i.name, sub: D.roomById.get(i.room)?.name || "", v: vl(i), share: pctTxt(vl(i), T) })), false, undefined, true)])) : "",
    nb ? part("bens", "car", "Bens", chunks([lead(c.groups.length > 1 ? `${asText(c.groups[0].name)} são ${pctTxt(c.groups[0].v, D.bensTotal)} dos bens.` : `${plural(nb, "bem", "bens")} fora de casa, ${moneyR(D.bensTotal)}.`), hbars(c.bens.slice(0, 10).map((i) => ({ name: i.name, sub: { imoveis: "Imóvel", veiculos: "Veículo" }[i.cat] || CAT[i.cat] || "Outro", v: vl(i), share: pctTxt(vl(i), D.bensTotal) })), false, undefined, true)])) : "",
  ]);
}
export function viewCharts() {
  // Um cartão por id (a Ordem dos cartões); nomes: o título de cada um que muda (o dos valiosos), para a janela
  const C = {}, names = {};
  for (const g of newCharts()) { C[g.id] = newPanel(g); names[g.id] = g.title; }
  const usageH = aiUsageCardG(usageChart);  // O Uso da IA, só com custo neste mês (com ou sem patrimônio)
  if (usageH) C.uso_ia = usageH;
  const fold = html`<div class="fold-all-line"><button type="button" class="fold-all-button" data-cabecas="section.panel > h2 > .fold-btn" data-escopo=".mscreen.charts" hidden></button></div>`;
  if (!D.pat.length) {
    delete C.deprec; // sem patrimônio, só os gráficos que levam a uma ação (como antes)
    if (!Object.keys(C).length) return html`<div class="empty">${emptyMark()}<h2>Nada para mostrar ainda</h2><p>Cadastre itens com valor para ver os gráficos.</p><div class="acts">${firstItem().acts}</div></div>`;
    return html`<div class="mscreen charts">${fold}${chartCards(C, names)}</div>`;
  }
  const c = chartData(), T = c.total, nb = c.bens.length;
  const lead = (t) => html`<p class="lead">${t}</p>`;
  C.kpis = html`<section class="panel" id="g-kpis">
      <h2>${sectionIcon("gauge")}Resumo</h2>
      <div class="kpis" style="${kpiN(moneyR(D.total))}">
      ${kpiCard("wallet", "Patrimônio", moneyR(D.total), nb ? `${moneyR(D.bensTotal)} em bens` : "")}
      ${kpiCard("package", "Itens", int(c.items.length), plural(D.rooms.length, "cômodo", "cômodos"))}
      ${kpiCard("tag", "Valor médio", moneyR(c.valued.length ? T / c.valued.length : 0), "por item com valor")}
      ${kpiCard("image", "Com foto", pctTxt(c.photos, c.items.length), "", "", ring(c.photos, c.items.length))}
      </div>
    </section>`;
  if (c.series.length >= 2) {
    C.time = html`<section class="panel" id="g-time">
      <h2>${sectionIcon("history")}Patrimônio mês a mês</h2>
      ${lead(`Pela data de cadastro: ${moneyR(c.series[c.series.length - 1].v)} em ${asText(c.series[c.series.length - 1].label)}.`)}
      <div class="area" data-slot="area" role="img" aria-label="Patrimônio cadastrado mês a mês: ${seriesNumbers(c.series)}"></div>
    </section>`;
  }
  const lightH = electricityCard();
  if (lightH) C.luz = lightH;
  C.valor = html`<section class="panel value" id="g-valor" data-recolhida>
      <h2>${sectionIcon("wallet")}Onde está o valor</h2>
      <div class="value-parts mosaic">${whereAmount(c, "g", true)}</div>
    </section>`;
  const quotasH = quotasChartHtml(extInteg);
  if (quotasH) C.cotas = quotasH;
  return html`<div class="mscreen charts">
    ${fold}
    ${chartCards(C, names)}
    </div>`;
}
// os itens com medidor, do que mais gasta de luz para o que menos (um medidor novo, sem o mês, espera)
function electricityCard() {
  const gs = electricityOn() && S.luz ? S.luz.gastos.filter((g) => g.kwh != null && D.itemById.has(g.id)) : [];
  if (!gs.length) return "";
  const r = gs.every((g) => g.reais != null), total = (k) => gs.reduce((s, g) => s + g[k], 0);
  const rows = gs.map((g) => { const it = D.itemById.get(g.id); return { name: it.name, sub: (D.roomById.get(it.room) || {}).name || "", v: g.kwh, vt: r ? electricityBrl(g.reais) : electricityKwh(g.kwh), share: r ? electricityKwh(g.kwh) : "" }; });
  return html`<section class="panel" id="g-luz">
      <h2>${sectionIcon("bulb")}Gasto de luz</h2>
      <p class="lead">${gs.length > 1 ? `Juntos, ${plural(gs.length, "item", "itens")} gastam ${r ? electricityBrl(total("reais")) : electricityKwh(total("kwh"))} por mês.` : "Por mês, pela média dos últimos 30 dias."}</p>
      ${hbars(rows, false, Math.max(...rows.map((x) => x.v), 0.01), true)}
    </section>`;
}
// O Uso da IA dos Gráficos. Os números vêm do /api/ai/usage (o mesmo do Uso da IA), lido ao abrir os Gráficos (loadUsageChart)
let usageChart = null, usageChartAt = 0, usageChartRequest = false;
function aiUsageCardG(u) {
  const iconName = { custo: "wallet", ia: "spark", tokens: "bars" };
  const h = aiOn() ? aiUsageChart(u, usageName, (part, title, body, cls = "") => html`<div class="ai-chart-b field${cls}"><div class="lbl"><span class="ot-ic" aria-hidden="true">${ic(iconName[part])}</span>${title}</div>${body}</div>`) : "";
  return h && html`<section class="panel usage-ai-g" id="g-uso-ia">
      <h2>${sectionIcon("spark")}Uso da IA</h2>
      ${h}
    </section>`;
}
// lê o uso ao abrir os Gráficos (de novo depois de 30 s); o cartão que mudou desenha a tela de novo, no mesmo lugar
export function loadUsageChart() {
  if (PREVIEW || !aiOn() || usageChartRequest || Date.now() - usageChartAt < 30000) return;
  usageChartRequest = true;
  API.get("api/ai/usage").then((u) => {
    const changed = JSON.stringify(u) !== JSON.stringify(usageChart);
    usageChart = u;
    if (base.name === "charts" && changed) renderView(false);
  }).catch(() => { /* sem os números, sem o cartão */ }).finally(() => { usageChartRequest = false; usageChartAt = Date.now(); });
}
const CARD_GRAPHS = [["kpis", "gauge", "Resumo"], ["acaba", "hourglass", "O que acaba e quando"], ["garantias", "calendar", "Garantias vencendo"],
  ["valiosos", "image", "Valiosos sem foto"], ["luz", "bulb", "Gasto de luz"], ["deprec", "clock", "Valor dos bens daqui a um ano"],
  ["time", "history", "Patrimônio mês a mês"], ["valor", "wallet", "Onde está o valor"],
  ["cotas", "gauge", "Limites das integrações"], ["uso_ia", "spark", "Uso da IA"]];
export const GRAPH_IDS = CARD_GRAPHS.map((x) => x[0]);
// Os cartões do Agora que mudam de ordem (o alto, com o Procurar e o Resumo, fica em cima); NOW_WATCHED: os que a tela tem agora,
// escondidos também (as linhas da janela). Primeiro os três que pedem ação (NOW_ACTION); Depois deles, as Garantias vencendo (só informam)
export const NOW_CARDS = [["cons", "drop", "Consumíveis acabando"], ["pilhas", "battery", "Pilhas fracas"], ["notas", "receipt", "Pendentes de lançamento"], ["novas", "spark", "Novidades para ler"], ["bilhetes", "seguro", "Bilhetes para emitir"],
  ["devolver", "package", "Dá para devolver"], ["garantias", "calendar", "Garantias vencendo"], ["comodos", "rooms", "Cômodos"], ["bens", "car", "Bens"], ["recentes", "clock", "Últimos cadastros"]];
export const NOW_IDS = NOW_CARDS.map((x) => x[0]);
export let NOW_WATCHED = [];
export function setNOWWATCHED(v) { return (NOW_WATCHED = v); }
// Os do Relatório: os números, cada gráfico, o Onde está o valor e cada lista (o CARTOES do relatorio.py: o PDF segue a mesma ordem)
export const REL_CARDS = [["kpis", "gauge", "Resumo"], ["acaba", "hourglass", "O que acaba e quando"], ["garantias", "calendar", "Garantias vencendo"],
  ["valiosos", "image", "Valiosos sem foto"], ["deprec", "clock", "Valor dos bens daqui a um ano"], ["valor", "wallet", "Onde está o valor"],
  ["comodos", "rooms", "Itens por cômodo"], ["bens", "car", "Bens"], ["cons", "drop", "Consumíveis"]];
export const REL_IDS = REL_CARDS.map((x) => x[0]);
export let REL_SEEN = [];
export function setRELWATCHED(v) { return (REL_SEEN = v); }
const GRAPH_PAIR = "acaba garantias valiosos".split(" "); // os que ficam dois a dois, em mosaico; os outros, na largura toda
// na ordem da casa, sem os escondidos (um novo entra ligado); tela: graficos, agora ou relatorio
export function chartsToShow(st, allItems = GRAPH_IDS, screen = "graficos") {
  const oc = new Set(cardsChart(st && st[`${screen}_ocultos`], allItems));
  return chartsSortOrder(st && st[`${screen}_ordem`], allItems).filter((id) => !oc.has(id));
}
/* A tela: os cartões na Ordem dos cartões, sem os escondidos; um cartão sem nada para mostrar segue a regra dele (C não o
   tem). Os gráficos que levam a uma ação (GRAPH_PAIR) seguidos ficam juntos, em mosaico; os outros, na largura toda, entre um
   mosaico e outro (na ordem de sempre, a tela de antes). No fim, o botão da Ordem dos cartões (o .now-order do ResolvIA).
   SEEN_GRAPHS: [id, ícone, nome] dos que a tela tem, escondidos também, na ordem da casa (as linhas da janela). */
let SEEN_GRAPHS = [];
function chartCards(C, names) {
  const st = S.settings || {};
  SEEN_GRAPHS = chartsSortOrder(st.graficos_ordem).filter((id) => C[id]).map((id) => {
    const [, iconName, name] = CARD_GRAPHS.find((x) => x[0] === id);
    return [id, iconName, names[id] || name];
  });
  const h = [], cardList = (ids) => repeat(ids, (id) => id, (id) => C[id]);
  let pair = [];
  const closes = () => { if (pair.length) h.push([`par-${pair[0]}`, html`<div class="chart-pair mosaic">${cardList(pair)}</div>`]); pair = []; };
  for (const id of chartsToShow(st).filter((x) => C[x])) {
    if (GRAPH_PAIR.includes(id)) pair.push(id);
    else { closes(); h.push([id, C[id]]); }
  }
  closes();
  return html`${h.length ? repeat(h, (x) => x[0], (x) => x[1]) : html`<p class="muted order-empty">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>`}<button type="button" class="order-end" data-act="graf-ordem">${ic("sliders-horizontal")}Ordem dos cartões</button>`;
}
/* A janela: a frase do ResolvIA, uma linha por cartão (o ícone, o nome, a alça e a chave Mostrar; o desligado fica apagado) e, no pé, sempre à
   vista, o Voltar à ordem de sempre (na ordem de sempre, desativado), que volta só a ordem. Arrastar é o alca e o arrastar dos cômodos (o evento
   arrastou, do grupo graf). */
let renderOrder = null;
// A mesma janela serve ao Agora (q = "agora"), com os cartões e os ajustes dele (agora_ordem, agora_ocultos); E ao Relatório
const sortCfg = (q) => (q === "agora"
  ? { ids: NOW_IDS, vistos: NOW_WATCHED, ordem: "agora_ordem", ocultos: "agora_ocultos", nota: "A ordem do Agora e quais cartões aparecem, para todos da casa." }
  : q === "relatorio"
  ? { ids: REL_IDS, vistos: REL_SEEN, ordem: "relatorio_ordem", ocultos: "relatorio_ocultos", nota: "A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa." }
  : { ids: GRAPH_IDS, vistos: SEEN_GRAPHS, ordem: "graficos_ordem", ocultos: "graficos_ocultos", nota: "A ordem dos Gráficos e quais cartões aparecem, para todos da casa." });
export function openChartOrder(q = "graficos") {
  const cfg = sortCfg(q);
  const entry = openDialog({
    cls: "modal narrow ordem-graf", label: "Ordem dos cartões", onClose: () => { renderOrder = null; },
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("sliders-horizontal", "Ordem dos cartões")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><p class="muted ord-note">${cfg.nota}</p><ol class="ord-list" data-slot="ord"></ol></div>
        <div class="dlg-f"><button type="button" class="btn ord-back" data-ord-voltar>${ic("rotate-ccw")}Voltar à ordem de sempre</button></div></div>`,
  });
  const dlg = entry.dlg, itemList = $('[data-slot="ord"]', dlg), goBack = $("[data-ord-voltar]", dlg);
  renderOrder = (focus) => {
    const st = S.settings || {}, seenItems = sortCfg(q).vistos, oc = new Set(cardsChart(st[cfg.ocultos], cfg.ids)), n = seenItems.length;
    draw(chunks(seenItems.map(([id, iconName, name], i) => html`<li class="ord-line${oc.has(id) ? " off" : ""}" data-ordem="${i}" data-id="${id}">${sectionIcon(iconName)}<b class="ord-name">${name}</b>
        ${n > 1 ? handle("graf", name) : ""}<label class="switch"><input type="checkbox" role="switch" switch data-mostrar="${id}" aria-label="${`Mostrar ${name}`}" .checked=${live(!oc.has(id))}><span class="track" aria-hidden="true"></span></label></li>`)), itemList);
    goBack.disabled = chartsSortOrder(st[cfg.ordem], cfg.ids).join() === cfg.ids.join();
    if (focus) $(`[data-id="${focus}"] .grip`, itemList)?.focus({ preventScroll: true });
  };
  renderOrder();
  dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) requestClose(entry, { force: true });
    else if (e.target.closest("[data-ord-voltar]")) saveCharts({ [cfg.ordem]: [] }); // só a ordem: o escondido continua escondido
  });
  dlg.addEventListener("change", (e) => { const t = e.target.closest("[data-mostrar]"); if (t) showChart(t.dataset.mostrar, t.checked, q); });
  dlg.addEventListener("arrastou", (e) => {
    const target = sortCfg(q).vistos[e.detail.para];
    if (e.detail.grupo === "graf" && target) dropChart(e.detail.id, target[0], e.detail.teclado, q);
  });
}
function showChart(id, on, q = "graficos") {
  const cfg = sortCfg(q), oc = cardsChart((S.settings || {})[cfg.ocultos], cfg.ids).filter((x) => x !== id);
  saveCharts({ [cfg.ocultos]: on ? oc : oc.concat(id) });
}
function dropChart(id, to, keyboard = false, q = "graficos") {
  const cfg = sortCfg(q), newOne = moveChart(chartsSortOrder((S.settings || {})[cfg.ordem], cfg.ids), id, to);
  saveCharts({ [cfg.ordem]: newOne.join() === cfg.ids.join() ? [] : newOne }, keyboard ? id : null);
}
// a tela e a janela mudam na hora; o servidor grava um pedido por vez (os seguidos entram na fila); se falhar, volta
let graphQueue = Promise.resolve();
function saveCharts(patch, focus = null) {
  const before = Object.fromEntries(Object.keys(patch).map((k) => [k, S.settings[k]]));
  const paint = (f) => { refreshAll(); if (renderOrder) renderOrder(f); };
  Object.assign(S.settings, patch);
  paint(focus);
  graphQueue = graphQueue.then(() => API.put("api/settings", patch)).catch((e) => { Object.assign(S.settings, before); paint(); fail(e); });
  return graphQueue;
}
// a área do patrimônio: desenhada depois, com a largura de verdade; a linha vertical segue o dedo ou o mouse
export function drawArea() {
  for (const box of $$('#view [data-slot="area"]')) drawsArea(box, box.dataset.serie === "deprec" ? (deprecData() || { serie: [] }).serie : chartData().series);
}
function drawsArea(box, seriesList) {
  if (seriesList.length < 2) return;
  const W = Math.max(240, Math.round(box.clientWidth)), H = 190, L = 62, R = 8, Tp = 14, B = 26;
  const max = Math.max(...seriesList.map((x) => x.v), 1);
  const nice = (() => { const e = 10 ** Math.floor(Math.log10(max)), f = max / e; return (f <= 2 ? 2 : f <= 5 ? 5 : 10) * e; })();
  const x = (i) => L + (i / (seriesList.length - 1)) * (W - L - R), y = (v) => Tp + (1 - v / nice) * (H - Tp - B);
  const pts = seriesList.map((s, i) => [x(i), y(s.v)]);
  const line = pts.map(([a, b], i) => `${i ? "L" : "M"}${a.toFixed(1)} ${b.toFixed(1)}`).join("");
  const grid = chunks([0.5, 1].map((f) => svg`<line class="g" x1="${L}" x2="${W - R}" y1="${y(nice * f).toFixed(1)}" y2="${y(nice * f).toFixed(1)}"/><text class="gt" x="${L - 8}" y="${(y(nice * f) + 4).toFixed(1)}" text-anchor="end">${moneyK(nice * f)}</text>`));
  // Um mês a cada 60 px no mínimo, e nenhum a menos de 60 px do último (que termina no fim do gráfico, alinhado à direita): o dez/27 não cobre mais
  // o out/27
  const step = (W - L - R) / (seriesList.length - 1), every = Math.max(1, Math.ceil(60 / step));
  const ticks = chunks(seriesList.map((s, i) => i === seriesList.length - 1 || (i % every === 0 && (seriesList.length - 1 - i) * step >= 60)
    ? svg`<text class="xt" x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="${i === 0 ? "start" : i === seriesList.length - 1 ? "end" : "middle"}">${s.label}</text>` : ""));
  const iToday = seriesList.findIndex((s) => s.prev) - 1; // A depreciação, depois de hoje, tracejada
  const solid = iToday > 0 ? pts.slice(0, iToday + 1).map(([a, b], i) => `${i ? "L" : "M"}${a.toFixed(1)} ${b.toFixed(1)}`).join("") : line;
  const expected = iToday > 0 ? pts.slice(iToday).map(([a, b], i) => `${i ? "L" : "M"}${a.toFixed(1)} ${b.toFixed(1)}`).join("") : "";
  const [ex, ey] = pts[iToday > 0 ? iToday : pts.length - 1];
  draw(keyed({}, html`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true">
      ${grid}<line class="base" x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}"/>
      <path class="fill" d="${line}L${(W - R).toFixed(1)} ${y(0)}L${L} ${y(0)}Z"/><path class="ln" d="${solid}"/>${expected ? svg`<path class="ln prev" d="${expected}"/>` : ""}
      <circle class="end" cx="${ex.toFixed(1)}" cy="${ey.toFixed(1)}" r="4.5"/>${ticks}
      <line class="cross" x1="0" x2="0" y1="${Tp}" y2="${y(0)}" visibility="hidden"/><circle class="dot" r="4.5" visibility="hidden"/></svg>
      <div class="ctip" hidden></div>`), box); // de novo a cada desenho: os ouvintes e a linha que segue o dedo são deste
  const graph = $("svg", box), tip = $(".ctip", box), cross = $(".cross", graph), dot = $(".dot", graph);
  const show = (clientX) => {
    const rx = clientX - graph.getBoundingClientRect().left;
    const i = Math.max(0, Math.min(seriesList.length - 1, Math.round(((rx - L) / (W - L - R)) * (seriesList.length - 1))));
    const [px, py] = pts[i];
    cross.setAttribute("x1", px); cross.setAttribute("x2", px); cross.setAttribute("visibility", "visible");
    dot.setAttribute("cx", px); dot.setAttribute("cy", py); dot.setAttribute("visibility", "visible");
    tip.hidden = false;
    tip.replaceChildren();
    const b = document.createElement("b"); b.textContent = moneyR(seriesList[i].v);
    const sp = document.createElement("span"); sp.textContent = seriesList[i].add != null ? `${seriesList[i].label} · +${moneyR(seriesList[i].add)}` : seriesList[i].prev ? `${seriesList[i].label} · previsão` : seriesList[i].label;
    tip.append(b, sp);
    tip.style.left = `${Math.max(0, Math.min(W - tip.offsetWidth, px - tip.offsetWidth / 2))}px`;
  };
  const hide = () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); };
  graph.addEventListener("pointermove", (e) => show(e.clientX));
  graph.addEventListener("pointerdown", (e) => show(e.clientX));
  graph.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") hide(); }); // no toque, o valor fica até tocar fora
}
let areaTimer = null;
window.addEventListener("resize", () => { clearTimeout(areaTimer); areaTimer = setTimeout(() => { if (base.name === "charts" || base.name === "report") drawArea(); }, 150); });
