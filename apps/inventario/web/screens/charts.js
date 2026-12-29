/* Os Gráficos. */
import { API } from "../api/server.js";
import { nomeUso } from "../components/ai-usage.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { garAte, garDias } from "../components/fields.js";
import { anel, dlgT, kpiCard, kpiN, secIc } from "../components/item-row.js";
import { fail } from "../components/toast.js";
import { CAT, VENCE, fimData, pelaValidade, venceGrupo } from "../core/constants.js";
import { refreshAll, renderView } from "../core/render.js";
import { base } from "../core/router.js";
import { graficoUsoIA } from "../core/shared-html.js";
import { BENS_GROUPS, D, S, aiOn, anxOn, bensGroup, bensOn, consOn, deprecOn, diaLocal, garOn, isBens, luzKwh, luzOn, luzReais, valorHoje, vl } from "../core/state.js";
import { corCat, corRoom } from "../helpers/colors.js";
import { $, $$, PREVIEW, RS, ic, iconText, int, moneyR, nf1, pct, plural } from "../helpers/format.js";
import { cartoesGraf, moverGrafico, ordemGraficos } from "../shared/card-order.js";
import { desenhar, emTexto, html, keyed, live, nothing, pedacos, repeat, svg } from "../shared/lit.js";
import { cotasGraficoHtml } from "./external-apis.js";
import { emptyMark, primeiroItem } from "./home.js";
import { alca } from "./room-forms.js";
import { extInteg } from "./settings.js";

// -- Gráficos: os que levam a uma ação (o graficosNovos) e onde está o valor da casa. Barras de uma cor só (a do app), da
// maior para a menor, com o valor escrito (o gráfico não depende do toque), e o patrimônio mês a mês.
const MES_C = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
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
  const house = D.pat.filter((i) => !isBens(i.room)); // o patrimônio: sem os consumíveis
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
  let series = [];
  if (months.length >= 2) {
    const now = new Date(), last = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
    const add = new Map();
    for (const i of D.pat) { const m = ym(i.createdAt) || months[0]; add.set(m, (add.get(m) || 0) + vl(i)); }
    let [y, mo] = months[0].split("-").map(Number), sum = 0;
    for (let k = 0; k < 120; k++) { // até 10 anos
      const key = `${y}-${String(mo).padStart(2, "0")}`;
      sum += add.get(key) || 0;
      series.push({ key, label: `${MES_C[mo - 1]}/${String(y).slice(2)}`, v: sum, add: add.get(key) || 0 });
      if (key >= last && key >= months[months.length - 1]) break;
      mo++; if (mo > 12) { mo = 1; y++; }
    }
  }
  const bens = D.bensItems.toSorted((a, b) => vl(b) - vl(a));
  const groups = BENS_GROUPS.map(([k, name]) => ({ k, name, v: bens.filter((i) => bensGroup(i) === k).reduce((s, i) => s + vl(i), 0) })).filter((g) => g.v > 0).sort((a, b) => b.v - a.v);
  return { total, rooms, cats, items, valued, top10, half, series, bens, groups, photos: house.filter((i) => (i.photos || []).length).length };
}
// Nenhuma linha abre outra tela. x.vt: o texto no lugar do valor (a data de uma garantia); max: a escala; itens: uma linha por item, com o nome
// comprido (na barra estreita, o nome em cima e o valor embaixo)
function hbars(rows, conta = false, max = Math.max(...rows.map((x) => x.v), 1), itens = false) { // barras de uma cor, da maior para a menor (conta: quantos, não reais)
  const fmt = conta ? int : moneyR;
  // x.cor: a cor da categoria
  return html`<ul class="hbars${itens ? " itens" : ""}">${rows.map((x) => html`<li><div class="hbar" data-accent=${x.cor || nothing}>
        <span class="hb-t"><span class="hb-n">${x.cor ? html`<span class="cat-dot" aria-hidden="true"></span>` : ""}${x.tag || ""}<b>${x.name}</b></span><span class="hb-s">${x.sub}</span></span>
        <span class="hb-v"><b>${x.vt != null ? x.vt : fmt(x.v)}</b><span>${x.share}</span></span>
        <span class="hb-bar" aria-hidden="true"><i style="width:${Math.max(0.6, (x.v / max) * 100).toFixed(2)}%"></i></span></div></li>`)}</ul>`;
}
// Os gráficos que levam a uma ação, cada um com a frase que diz se a notícia é boa ou ruim (na cor do sinal). As mesmas contas do graficos.py (o PDF
// e a ferramenta indicadores do CorrerIA; o e2e_graficos_acao confere as frases). O Categorias dos consumíveis saiu: só contava.
const GAR_JANELA = 90;
const cmpTxt = (a, b) => (a < b ? -1 : a > b ? 1 : 0); // a ordem do Python (pelos códigos), não a do idioma
const diaIso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const dm = (d) => `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}`;
// O que acaba e quando: os consumíveis pelo Dura até ou pela validade, o que vem antes, nos grupos do Vencimento
function acabaData() {
  if (!consOn()) return null;
  const its = D.consItems || [];
  const com = its.filter((it) => fimData(it)).map((it) => [it, diaIso(fimData(it))]).sort((a, b) => cmpTxt(a[1], b[1]) || cmpTxt(a[0].name || "", b[0].name || ""));
  if (!com.length) return null;
  const hoje = new Date(), h = diaIso(hoje);
  const grupos = VENCE.filter(([k]) => k !== "sem").map(([k, nome]) => { const itens = com.filter(([it]) => venceGrupo(it, hoje) === k).map(([it]) => it); return { k, nome, itens, n: itens.length }; });
  const acabou = grupos[0].n, semana = grupos[1].n, prox = com.find(([, f]) => f >= h);
  const [passou, chega] = grupos.map((g) => g.itens.some(pelaValidade)); // Algum pela validade
  const [frase, sinal] = acabou ? [`${plural(acabou, `consumível já acabou${passou ? " ou venceu" : ""}`, `consumíveis já acabaram${passou ? " ou venceram" : ""}`)}: hora de comprar de novo.`, "ruim"]
    : semana ? [`${plural(semana, `consumível acaba${chega ? " ou vence" : ""}`, `consumíveis acabam${chega ? " ou vencem" : ""}`)} esta semana.`, "ruim"]
      : prox ? [`Nada acaba esta semana: o próximo, ${prox[0].name || ""}, ${pelaValidade(prox[0]) ? "vence em" : "dura até"} ${dm(fimData(prox[0]))}.`, "bom"] : ["Nada acaba esta semana.", "bom"];
  return { grupos, total: com.length, sem: its.length - com.length, frase, sinal };
}
// Garantias vencendo: as que acabam nos próximos 90 dias, a mais perto primeiro, com o anexo do item (o Baixar)
function garantiasData() {
  if (!garOn()) return null;
  const com = D.pat.map((it) => [it, garDias(it)]).filter(([, n]) => n != null);
  if (!com.length) return null;
  const linhas = com.filter(([, n]) => n >= 0 && n <= GAR_JANELA).sort((a, b) => a[1] - b[1] || cmpTxt(a[0].name || "", b[0].name || ""))
    .map(([it, n]) => ({ it, n, anexo: (anxOn() && (it.anexos || [])[0]) || null }));
  const p = linhas[0], um = linhas.length === 1;
  const [frase, sinal] = p ? [`${plural(linhas.length, "garantia acaba", "garantias acabam")} nos próximos ${GAR_JANELA} dias${um ? ": " : "; a primeira, "}${p.it.name || ""}, ${p.n === 0 ? "hoje" : `em ${dm(diaLocal(garAte(p.it)))}`}.`, "ruim"]
    : [`Nenhuma garantia acaba nos próximos ${GAR_JANELA} dias.`, "bom"];
  return { linhas, total: com.length, frase, sinal };
}
// Os itens da casa de R$ 1 mil ou mais (o valor de hoje, como nos outros gráficos; os bens e os consumíveis não entram) sem foto ou, com os Anexos,
// sem nenhum anexo (a nota fiscal), o mais caro primeiro; cada linha abre o item. A mesma conta do graficos.valiosos (o PDF e a ferramenta
// indicadores do CorrerIA). Só a foto conta.
const VALIOSO = 1000;
function valiososData() {
  const caros = D.pat.filter((it) => !isBens(it.room)).map((it) => [it, vl(it)]).filter(([, v]) => v >= VALIOSO)
    .sort((a, b) => b[1] - a[1] || cmpTxt(a[0].name || "", b[0].name || ""));
  if (!caros.length) return null;
  const linhas = caros.filter(([it]) => !(it.photos || []).length).map(([it, v]) => ({ it, v })), p = linhas[0];
  const soma = linhas.reduce((s, x) => s + Math.round(x.v * 100) / 100, 0);
  const [frase, sinal] = linhas.length === 1 ? [`${p.it.name || ""}, de ${moneyR(p.v)}, está sem foto.`, "ruim"]
    : linhas.length ? [`${plural(linhas.length, "item", "itens")} de ${RS}1 mil ou mais estão sem foto, ${moneyR(soma)} ao todo; o mais caro, ${p.it.name || ""}.`, "ruim"]
      : [caros.length === 1 ? `O item de ${RS}1 mil ou mais tem foto.` : `Os ${plural(caros.length, "item", "itens")} de ${RS}1 mil ou mais têm foto.`, "bom"];
  return { linhas, total: caros.length, frase, sinal };
}
// Valor dos bens daqui a um ano (a Depreciação dos bens até a 1.215.0; com o Valor de hoje): o valor dos bens de 11 meses atrás a daqui a 12 (o 12º ponto é hoje); um bem
// conta do dia do valor dele
function deprecData() {
  if (!deprecOn() || !bensOn()) return null;
  const com = (D.bensItems || []).filter((it) => +it.value > 0 && diaLocal(it.valueAt || it.createdAt));
  if (!com.length) return null;
  const h = new Date(), serie = [];
  for (let k = -11; k <= 12; k++) {
    const d = new Date(h.getFullYear(), h.getMonth() + k, 1);
    d.setDate(Math.min(h.getDate(), new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()));
    const v = com.reduce((s, it) => (d >= diaLocal(it.valueAt || it.createdAt) ? s + valorHoje(it, d) : s), 0);
    serie.push({ label: `${MES_C[d.getMonth()]}/${String(d.getFullYear()).slice(2)}`, v: Math.round(v * 100) / 100, prev: k > 0 });
  }
  const agora = serie[11].v, ano = serie[23].v, dif = ano - agora;
  const [frase, sinal] = Math.round(dif) < 0 ? [`Os bens perdem ${moneyR(-dif)} (${pctTxt(-dif, agora)}) nos próximos 12 meses: de ${moneyR(agora)} para ${moneyR(ano)}.`, "ruim"]
    : Math.round(dif) > 0 ? [`Os bens ganham ${moneyR(dif)} (${pctTxt(dif, agora)}) nos próximos 12 meses: de ${moneyR(agora)} para ${moneyR(ano)}.`, "bom"]
      : ["Os bens não perdem valor nos próximos 12 meses.", "neutro"];
  return { serie, frase, sinal };
}
// os gráficos novos, na ordem: o que acaba, as garantias, os valiosos sem foto e a depreciação (o Amados × odiados saiu na 1.190.0: «popde tirar
// fora esse nos gráfricos e relatório»). A tela Gráficos e o Relatório usam os mesmos
export function graficosNovos() {
  const out = [], cap = (t) => html`<p class="muted bands-cap">${t}</p>`;
  const a = acabaData();
  if (a) out.push({ id: "acaba", icon: "hourglass", title: "O que acaba e quando", d: a,
    body: pedacos([hbars(a.grupos.filter((g) => g.n).map((g) => ({ name: g.nome, sub: g.itens.slice(0, 2).map((it) => it.name).join(", ") + (g.n > 2 ? "…" : ""), v: g.n, share: pctTxt(g.n, a.total) })), true), a.sem ? cap(`${plural(a.sem, "consumível está", "consumíveis estão")} sem duração.`) : ""]) });
  const g = garantiasData();
  if (g) out.push({ id: "garantias", icon: "calendar", title: "Garantias vencendo", d: g,
    body: g.linhas.length ? pedacos([hbars(g.linhas.slice(0, 10).map(({ it, n, anexo }) => ({ name: it.name, sub: anexo ? anexo.nome : "",
      v: n, vt: dm(diaLocal(garAte(it))), share: n === 0 ? "hoje" : plural(n, "dia", "dias") })), true, GAR_JANELA, true), g.linhas.length > 10 ? cap(`E mais ${plural(g.linhas.length - 10, "garantia", "garantias")}.`) : ""]) : "" });
  const v = valiososData();
  if (v) out.push({ id: "valiosos", icon: "image", title: "Valiosos sem foto", d: v,
    body: v.linhas.length ? pedacos([hbars(v.linhas.slice(0, 10).map(({ it, v: val }) => ({ name: it.name,
      sub: D.roomById.get(it.room)?.name || "", v: val, share: "" })), false, undefined, true), v.linhas.length > 10 ? cap(`E mais ${plural(v.linhas.length - 10, "item", "itens")}.`) : ""]) : "" });
  const dp = deprecData();
  if (dp) out.push({ id: "deprec", icon: "clock", title: "Valor dos bens daqui a um ano", d: dp,
    body: html`<div class="area" data-slot="area" data-serie="deprec" role="img" aria-label="${`Valor dos bens mês a mês, de ${dp.serie[0].label} a ${dp.serie[23].label}, com a previsão a partir de ${dp.serie[12].label}: de ${moneyR(dp.serie[0].v)} a ${moneyR(dp.serie[23].v)}`}"></div>` });
  return out;
}
export const leadSinal = (g) => html`<p class="lead ${g.d.sinal}">${g.d.frase}</p>`;
const painelNovo = (g) => html`<section class="panel" id="g-${g.id}"><h2>${secIc(g.icon)}${g.title}</h2>${leadSinal(g)}${g.body}</section>`;
/* Os gráficos que só repartem o valor (os cômodos, as categorias, os mais valiosos e os bens) não dizem se a notícia é boa ou ruim nem levam a uma
   ação: ficam juntos em «Onde está o valor», no fim, fechado de início nos Gráficos (data-recolhida; o Relatório e o PDF mostram aberto). As Faixas
   de valor saíram. pre: o começo dos ids (g nos Gráficos, rg no Relatório); leads: a frase de cada um (só nos Gráficos, como antes). */
export function ondeValor(c, pre, leads) {
  const T = c.total, nb = c.bens.length, of = nb ? "do que há em casa" : "do patrimônio";
  const lead = (t) => (leads ? html`<p class="lead">${t}</p>` : "");
  const parte = (id, icon, title, body) => html`<div class="valor-parte" id="${pre}-${id}"><h3>${secIc(icon)}${title}</h3>${body}</div>`;
  const top = c.valued.slice(0, 10);
  return pedacos([
    c.rooms.length ? parte("rooms", "rooms", "Cômodos", pedacos([c.rooms.length > 1 ? lead(c.half === 1 ? `${emTexto(c.rooms[0].r.name)} tem ${pctTxt(c.rooms[0].v, T)} ${of}.` : `${int(c.half)} cômodos somam metade ${of}.`) : "", hbars(c.rooms.map((x) => ({ tag: html`<span class="mt soft">${x.r.code}</span>`, cor: corRoom(x.r.id), name: x.r.name, sub: plural(x.n, "item", "itens"), v: x.v, share: pctTxt(x.v, T) })))])) : "",
    c.cats.length ? parte("cats", "grid", "Categorias", pedacos([c.cats.length > 1 ? lead(`${emTexto(c.cats[0].name)} vale ${pctTxt(c.cats[0].v, T)} do total.`) : "", hbars(c.cats.map((x) => ({ cor: corCat(x.k), name: x.name, sub: plural(x.n, "item", "itens"), v: x.v, share: pctTxt(x.v, T) })))])) : "",
    top.length ? parte("top", "gem", "Itens mais valiosos", pedacos([c.items.length >= 10 ? lead(`Os 10 itens mais caros somam ${pctTxt(c.top10, T)} ${of}.`) : "", hbars(top.map((i) => ({ name: i.name, sub: D.roomById.get(i.room)?.name || "", v: vl(i), share: pctTxt(vl(i), T) })), false, undefined, true)])) : "",
    nb ? parte("bens", "home", "Bens", pedacos([lead(c.groups.length > 1 ? `${emTexto(c.groups[0].name)} são ${pctTxt(c.groups[0].v, D.bensTotal)} dos bens.` : `${plural(nb, "bem", "bens")} fora de casa, ${moneyR(D.bensTotal)}.`), hbars(c.bens.slice(0, 10).map((i) => ({ name: i.name, sub: { imoveis: "Imóvel", veiculos: "Veículo" }[i.cat] || CAT[i.cat] || "Outro", v: vl(i), share: pctTxt(vl(i), D.bensTotal) })), false, undefined, true)])) : "",
  ]);
}
export function viewCharts() {
  // Um cartão por id (a Ordem dos cartões); nomes: o título de cada um que muda (o dos valiosos), para a janela
  const C = {}, nomes = {};
  for (const g of graficosNovos()) { C[g.id] = painelNovo(g); nomes[g.id] = g.title; }
  const usoH = cardUsoIAG(usoGraf);  // O Uso da IA, só com custo neste mês (com ou sem patrimônio)
  if (usoH) C.uso_ia = usoH;
  const dobrar = html`<div class="dobrar-linha"><button type="button" class="dobrar-tudo" data-cabecas="section.panel > h2" data-escopo=".mscreen.charts" hidden></button></div>`;
  if (!D.pat.length) {
    delete C.deprec; // sem patrimônio, só os gráficos que levam a uma ação (como antes)
    if (!Object.keys(C).length) return html`<div class="empty">${emptyMark()}<h2>Nada para mostrar ainda</h2><p>Cadastre itens com valor para ver os gráficos.</p><div class="acts">${primeiroItem().acts}</div></div>`;
    return html`<div class="mscreen charts">${dobrar}${cartoesGraficos(C, nomes)}</div>`;
  }
  const c = chartData(), T = c.total, nb = c.bens.length;
  const lead = (t) => html`<p class="lead">${t}</p>`;
  C.kpis = html`<section class="panel" id="g-kpis">
      <h2>${secIc("gauge")}Resumo</h2>
      <div class="kpis" style="${kpiN(moneyR(D.total))}">
      ${kpiCard("wallet", "Patrimônio", moneyR(D.total), nb ? `${moneyR(D.bensTotal)} em bens` : "")}
      ${kpiCard("package", "Itens", int(c.items.length), plural(D.rooms.length, "cômodo", "cômodos"))}
      ${kpiCard("tag", "Valor médio", moneyR(c.valued.length ? T / c.valued.length : 0), "por item com valor")}
      ${kpiCard("image", "Com foto", pctTxt(c.photos, c.items.length), "", "", anel(c.photos, c.items.length))}
      </div>
    </section>`;
  if (c.series.length >= 2) {
    C.time = html`<section class="panel" id="g-time">
      <h2>${secIc("history")}Patrimônio mês a mês</h2>
      ${lead(`Pela data de cadastro: ${moneyR(c.series[c.series.length - 1].v)} em ${emTexto(c.series[c.series.length - 1].label)}.`)}
      <div class="area" data-slot="area" role="img" aria-label="${`Patrimônio cadastrado mês a mês, de ${c.series[0].label} a ${c.series[c.series.length - 1].label}: de ${moneyR(c.series[0].v)} a ${moneyR(c.series[c.series.length - 1].v)}`}"></div>
    </section>`;
  }
  const luzH = cardLuz();
  if (luzH) C.luz = luzH;
  C.valor = html`<section class="panel valor" id="g-valor" data-recolhida>
      <h2>${secIc("wallet")}Onde está o valor</h2>
      <div class="valor-partes mosaico">${ondeValor(c, "g", true)}</div>
    </section>`;
  const cotasH = cotasGraficoHtml(extInteg);
  if (cotasH) C.cotas = cotasH;
  return html`<div class="mscreen charts">
    ${dobrar}
    ${cartoesGraficos(C, nomes)}
    </div>`;
}
// os itens com medidor, do que mais gasta de luz para o que menos (um medidor novo, sem o mês, espera)
function cardLuz() {
  const gs = luzOn() && S.luz ? S.luz.gastos.filter((g) => g.kwh != null && D.itemById.has(g.id)) : [];
  if (!gs.length) return "";
  const r = gs.every((g) => g.reais != null), soma = (k) => gs.reduce((s, g) => s + g[k], 0);
  const linhas = gs.map((g) => { const it = D.itemById.get(g.id); return { name: it.name, sub: (D.roomById.get(it.room) || {}).name || "", v: g.kwh, vt: r ? luzReais(g.reais) : luzKwh(g.kwh), share: r ? luzKwh(g.kwh) : "" }; });
  return html`<section class="panel" id="g-luz">
      <h2>${secIc("bulb")}Gasto de luz</h2>
      <p class="lead">${gs.length > 1 ? `Juntos, ${plural(gs.length, "item", "itens")} gastam ${r ? luzReais(soma("reais")) : luzKwh(soma("kwh"))} por mês.` : "Por mês, pela média dos últimos 30 dias."}</p>
      ${hbars(linhas, false, Math.max(...linhas.map((x) => x.v), 0.01), true)}
    </section>`;
}
// O Uso da IA dos Gráficos. Os números vêm do /api/ai/usage (o mesmo do Uso da IA), lido ao abrir os Gráficos (loadUsoGraf)
let usoGraf = null, usoGrafEm = 0, usoGrafPedido = false;
function cardUsoIAG(u) {
  const icone = { custo: "wallet", ia: "spark", tokens: "bars" };
  const h = aiOn() ? graficoUsoIA(u, nomeUso, (parte, titulo, corpo, cls = "") => `<div class="iag-b field${cls}"><div class="lbl"><span class="ot-ic" aria-hidden="true">${iconText(icone[parte])}</span>${titulo}</div>${corpo}</div>`) : "";
  return h && html`<section class="panel uso-ia-g" id="g-uso-ia">
      <h2>${secIc("spark")}Uso da IA</h2>
      ${h}
    </section>`;
}
// lê o uso ao abrir os Gráficos (de novo depois de 30 s); o cartão que mudou desenha a tela de novo, no mesmo lugar
export function loadUsoGraf() {
  if (PREVIEW || !aiOn() || usoGrafPedido || Date.now() - usoGrafEm < 30000) return;
  usoGrafPedido = true;
  API.get("api/ai/usage").then((u) => {
    const mudou = JSON.stringify(u) !== JSON.stringify(usoGraf);
    usoGraf = u;
    if (base.name === "charts" && mudou) renderView(false);
  }).catch(() => { /* sem os números, sem o cartão */ }).finally(() => { usoGrafPedido = false; usoGrafEm = Date.now(); });
}
const GRAF_CARTOES = [["kpis", "gauge", "Resumo"], ["acaba", "hourglass", "O que acaba e quando"], ["garantias", "calendar", "Garantias vencendo"],
  ["valiosos", "image", "Valiosos sem foto"], ["luz", "bulb", "Gasto de luz"], ["deprec", "clock", "Valor dos bens daqui a um ano"],
  ["time", "history", "Patrimônio mês a mês"], ["valor", "wallet", "Onde está o valor"],
  ["cotas", "gauge", "Cotas das integrações"], ["uso_ia", "spark", "Uso da IA"]];
export const GRAF_IDS = GRAF_CARTOES.map((x) => x[0]);
// Os cartões do Agora que mudam de ordem (o alto, com o Procurar e o Resumo, fica em cima); AGORA_VISTOS: os que a tela tem agora,
// escondidos também (as linhas da janela). Primeiro os três que pedem ação (AGORA_ACAO); Depois deles, as Garantias vencendo (só informam)
export const AGORA_CARTOES = [["cons", "drop", "Consumíveis acabando"], ["pilhas", "battery", "Pilhas fracas"], ["notas", "receipt", "Pendentes de lançamento"], ["novas", "spark", "Novidades para ler"], ["bilhetes", "seguro", "Bilhetes para emitir"],
  ["devolver", "package", "Dá para devolver"], ["garantias", "calendar", "Garantias vencendo"], ["comodos", "rooms", "Cômodos"], ["bens", "home", "Bens"], ["recentes", "clock", "Últimos cadastros"]];
export const AGORA_IDS = AGORA_CARTOES.map((x) => x[0]);
export let AGORA_VISTOS = [];
export function setAGORA_VISTOS(v) { return (AGORA_VISTOS = v); }
// Os do Relatório: os números, cada gráfico, o Onde está o valor e cada lista (o CARTOES do relatorio.py: o PDF segue a mesma ordem)
export const REL_CARTOES = [["kpis", "gauge", "Resumo"], ["acaba", "hourglass", "O que acaba e quando"], ["garantias", "calendar", "Garantias vencendo"],
  ["valiosos", "image", "Valiosos sem foto"], ["deprec", "clock", "Valor dos bens daqui a um ano"], ["valor", "wallet", "Onde está o valor"],
  ["comodos", "rooms", "Itens por cômodo"], ["bens", "home", "Bens"], ["cons", "drop", "Consumíveis"]];
export const REL_IDS = REL_CARTOES.map((x) => x[0]);
export let REL_VISTOS = [];
export function setREL_VISTOS(v) { return (REL_VISTOS = v); }
const GRAF_PAR = "acaba garantias valiosos".split(" "); // os que ficam dois a dois, em mosaico; os outros, na largura toda
// na ordem da casa, sem os escondidos (um novo entra ligado); tela: graficos, agora ou relatorio
export function graficosAMostrar(st, todos = GRAF_IDS, tela = "graficos") {
  const oc = new Set(cartoesGraf(st && st[`${tela}_ocultos`], todos));
  return ordemGraficos(st && st[`${tela}_ordem`], todos).filter((id) => !oc.has(id));
}
/* A tela: os cartões na Ordem dos cartões, sem os escondidos; um cartão sem nada para mostrar segue a regra dele (C não o
   tem). Os gráficos que levam a uma ação (GRAF_PAR) seguidos ficam juntos, em mosaico; os outros, na largura toda, entre um
   mosaico e outro (na ordem de sempre, a tela de antes). No fim, o botão da Ordem dos cartões (o .now-order do ResolvIA).
   GRAF_VISTOS: [id, ícone, nome] dos que a tela tem, escondidos também, na ordem da casa (as linhas da janela). */
let GRAF_VISTOS = [];
function cartoesGraficos(C, nomes) {
  const st = S.settings || {};
  GRAF_VISTOS = ordemGraficos(st.graficos_ordem).filter((id) => C[id]).map((id) => {
    const [, icone, nome] = GRAF_CARTOES.find((x) => x[0] === id);
    return [id, icone, nomes[id] || nome];
  });
  const h = [], cartoes = (ids) => repeat(ids, (id) => id, (id) => C[id]);
  let par = [];
  const fecha = () => { if (par.length) h.push([`par-${par[0]}`, html`<div class="chart-pair mosaico">${cartoes(par)}</div>`]); par = []; };
  for (const id of graficosAMostrar(st).filter((x) => C[x])) {
    if (GRAF_PAR.includes(id)) par.push(id);
    else { fecha(); h.push([id, C[id]]); }
  }
  fecha();
  return html`${h.length ? repeat(h, (x) => x[0], (x) => x[1]) : html`<p class="muted ordem-vazio">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>`}<button type="button" class="ordem-fim" data-act="graf-ordem">${ic("sliders-horizontal")}Ordem dos cartões</button>`;
}
/* A janela: a frase do ResolvIA, uma linha por cartão (o ícone, o nome, a alça e a chave Mostrar; o desligado fica apagado) e, no pé, sempre à
   vista, o Voltar à ordem de sempre (na ordem de sempre, desativado), que volta só a ordem. Arrastar é o alca e o arrastar dos cômodos (o evento
   arrastou, do grupo graf). */
let ordemPinta = null;
// A mesma janela serve ao Agora (q = "agora"), com os cartões e os ajustes dele (agora_ordem, agora_ocultos); E ao Relatório
const ordCfg = (q) => (q === "agora"
  ? { ids: AGORA_IDS, vistos: AGORA_VISTOS, ordem: "agora_ordem", ocultos: "agora_ocultos", nota: "A ordem do Agora e quais cartões aparecem, para todos da casa." }
  : q === "relatorio"
  ? { ids: REL_IDS, vistos: REL_VISTOS, ordem: "relatorio_ordem", ocultos: "relatorio_ocultos", nota: "A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa." }
  : { ids: GRAF_IDS, vistos: GRAF_VISTOS, ordem: "graficos_ordem", ocultos: "graficos_ocultos", nota: "A ordem dos Gráficos e quais cartões aparecem, para todos da casa." });
export function abrirOrdemGraficos(q = "graficos") {
  const cfg = ordCfg(q);
  const entry = openDialog({
    cls: "modal narrow ordem-graf", label: "Ordem dos cartões", onClose: () => { ordemPinta = null; },
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("grip", "Ordem dos cartões")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><p class="muted ord-nota">${cfg.nota}</p><ol class="ord-lista" data-slot="ord"></ol></div>
        <div class="dlg-f"><button type="button" class="btn ord-voltar" data-ord-voltar>${ic("rotate-ccw")}Voltar à ordem de sempre</button></div></div>`,
  });
  const dlg = entry.dlg, lista = $('[data-slot="ord"]', dlg), voltar = $("[data-ord-voltar]", dlg);
  ordemPinta = (foco) => {
    const st = S.settings || {}, vistos = ordCfg(q).vistos, oc = new Set(cartoesGraf(st[cfg.ocultos], cfg.ids)), n = vistos.length;
    desenhar(pedacos(vistos.map(([id, icone, nome], i) => html`<li class="ord-linha${oc.has(id) ? " off" : ""}" data-ordem="${i}" data-id="${id}">${secIc(icone)}<b class="ord-nome">${nome}</b>
        ${n > 1 ? alca("graf", nome) : ""}<label class="switch"><input type="checkbox" role="switch" switch data-mostrar="${id}" aria-label="${`Mostrar ${nome}`}" .checked=${live(!oc.has(id))}><span class="track" aria-hidden="true"></span></label></li>`)), lista);
    voltar.disabled = ordemGraficos(st[cfg.ordem], cfg.ids).join() === cfg.ids.join();
    if (foco) $(`[data-id="${foco}"] .grip`, lista)?.focus({ preventScroll: true });
  };
  ordemPinta();
  dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) requestClose(entry, { force: true });
    else if (e.target.closest("[data-ord-voltar]")) salvarGraficos({ [cfg.ordem]: [] }); // só a ordem: o escondido continua escondido
  });
  dlg.addEventListener("change", (e) => { const t = e.target.closest("[data-mostrar]"); if (t) mostrarGrafico(t.dataset.mostrar, t.checked, q); });
  dlg.addEventListener("arrastou", (e) => {
    const alvo = ordCfg(q).vistos[e.detail.para];
    if (e.detail.grupo === "graf" && alvo) soltarGrafico(e.detail.id, alvo[0], e.detail.teclado, q);
  });
}
function mostrarGrafico(id, on, q = "graficos") {
  const cfg = ordCfg(q), oc = cartoesGraf((S.settings || {})[cfg.ocultos], cfg.ids).filter((x) => x !== id);
  salvarGraficos({ [cfg.ocultos]: on ? oc : oc.concat(id) });
}
function soltarGrafico(id, para, teclado = false, q = "graficos") {
  const cfg = ordCfg(q), nova = moverGrafico(ordemGraficos((S.settings || {})[cfg.ordem], cfg.ids), id, para);
  salvarGraficos({ [cfg.ordem]: nova.join() === cfg.ids.join() ? [] : nova }, teclado ? id : null);
}
// a tela e a janela mudam na hora; o servidor grava um pedido por vez (os seguidos entram na fila); se falhar, volta
let grafFila = Promise.resolve();
function salvarGraficos(patch, foco = null) {
  const antes = Object.fromEntries(Object.keys(patch).map((k) => [k, S.settings[k]]));
  const pinta = (f) => { refreshAll(); if (ordemPinta) ordemPinta(f); };
  Object.assign(S.settings, patch);
  pinta(foco);
  grafFila = grafFila.then(() => API.put("api/settings", patch)).catch((e) => { Object.assign(S.settings, antes); pinta(); fail(e); });
  return grafFila;
}
// a área do patrimônio: desenhada depois, com a largura de verdade; a linha vertical segue o dedo ou o mouse
export function drawArea() {
  for (const box of $$('#view [data-slot="area"]')) desenhaArea(box, box.dataset.serie === "deprec" ? (deprecData() || { serie: [] }).serie : chartData().series);
}
function desenhaArea(box, series) {
  if (series.length < 2) return;
  const W = Math.max(240, Math.round(box.clientWidth)), H = 190, L = 62, R = 8, Tp = 14, B = 26;
  const max = Math.max(...series.map((x) => x.v), 1);
  const nice = (() => { const e = 10 ** Math.floor(Math.log10(max)), f = max / e; return (f <= 2 ? 2 : f <= 5 ? 5 : 10) * e; })();
  const x = (i) => L + (i / (series.length - 1)) * (W - L - R), y = (v) => Tp + (1 - v / nice) * (H - Tp - B);
  const pts = series.map((s, i) => [x(i), y(s.v)]);
  const line = pts.map(([a, b], i) => `${i ? "L" : "M"}${a.toFixed(1)} ${b.toFixed(1)}`).join("");
  const grid = pedacos([0.5, 1].map((f) => svg`<line class="g" x1="${L}" x2="${W - R}" y1="${y(nice * f).toFixed(1)}" y2="${y(nice * f).toFixed(1)}"/><text class="gt" x="${L - 8}" y="${(y(nice * f) + 4).toFixed(1)}" text-anchor="end">${moneyK(nice * f)}</text>`));
  // Um mês a cada 60 px no mínimo, e nenhum a menos de 60 px do último (que termina no fim do gráfico, alinhado à direita): o dez/27 não cobre mais
  // o out/27
  const passo = (W - L - R) / (series.length - 1), every = Math.max(1, Math.ceil(60 / passo));
  const ticks = pedacos(series.map((s, i) => i === series.length - 1 || (i % every === 0 && (series.length - 1 - i) * passo >= 60)
    ? svg`<text class="xt" x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="${i === 0 ? "start" : i === series.length - 1 ? "end" : "middle"}">${s.label}</text>` : ""));
  const iHoje = series.findIndex((s) => s.prev) - 1; // A depreciação, depois de hoje, tracejada
  const solida = iHoje > 0 ? pts.slice(0, iHoje + 1).map(([a, b], i) => `${i ? "L" : "M"}${a.toFixed(1)} ${b.toFixed(1)}`).join("") : line;
  const prevista = iHoje > 0 ? pts.slice(iHoje).map(([a, b], i) => `${i ? "L" : "M"}${a.toFixed(1)} ${b.toFixed(1)}`).join("") : "";
  const [ex, ey] = pts[iHoje > 0 ? iHoje : pts.length - 1];
  desenhar(keyed({}, html`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true">
      ${grid}<line class="base" x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}"/>
      <path class="fill" d="${line}L${(W - R).toFixed(1)} ${y(0)}L${L} ${y(0)}Z"/><path class="ln" d="${solida}"/>${prevista ? svg`<path class="ln prev" d="${prevista}"/>` : ""}
      <circle class="end" cx="${ex.toFixed(1)}" cy="${ey.toFixed(1)}" r="4.5"/>${ticks}
      <line class="cross" x1="0" x2="0" y1="${Tp}" y2="${y(0)}" visibility="hidden"/><circle class="dot" r="4.5" visibility="hidden"/></svg>
      <div class="ctip" hidden></div>`), box); // de novo a cada desenho: os ouvintes e a linha que segue o dedo são deste
  const graf = $("svg", box), tip = $(".ctip", box), cross = $(".cross", graf), dot = $(".dot", graf);
  const show = (clientX) => {
    const rx = clientX - graf.getBoundingClientRect().left;
    const i = Math.max(0, Math.min(series.length - 1, Math.round(((rx - L) / (W - L - R)) * (series.length - 1))));
    const [px, py] = pts[i];
    cross.setAttribute("x1", px); cross.setAttribute("x2", px); cross.setAttribute("visibility", "visible");
    dot.setAttribute("cx", px); dot.setAttribute("cy", py); dot.setAttribute("visibility", "visible");
    tip.hidden = false;
    tip.replaceChildren();
    const b = document.createElement("b"); b.textContent = moneyR(series[i].v);
    const sp = document.createElement("span"); sp.textContent = series[i].add != null ? `${series[i].label} · +${moneyR(series[i].add)}` : series[i].prev ? `${series[i].label} · previsão` : series[i].label;
    tip.append(b, sp);
    tip.style.left = `${Math.max(0, Math.min(W - tip.offsetWidth, px - tip.offsetWidth / 2))}px`;
  };
  const hide = () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); };
  graf.addEventListener("pointermove", (e) => show(e.clientX));
  graf.addEventListener("pointerdown", (e) => show(e.clientX));
  graf.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") hide(); }); // no toque, o valor fica até tocar fora
}
let areaTimer = null;
window.addEventListener("resize", () => { clearTimeout(areaTimer); areaTimer = setTimeout(() => { if (base.name === "charts" || base.name === "report") drawArea(); }, 150); });
