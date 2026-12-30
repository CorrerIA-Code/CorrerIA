/* A ficha do item: os consertos e o carro. */
import { API, didNotCome } from "../api/server.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { warBr } from "../components/fields.js";
import { dlgT, kpiCard, kpiN, oti } from "../components/item-row.js";
import { forResearch } from "../components/research.js";
import { stillMissing } from "../core/constants.js";
import { sheet } from "../core/router.js";
import { S, localDay, serpGroceryOn } from "../core/state.js";
import { $, COARSE, cursorNo, ic, int, money, parseMoney } from "../helpers/format.js";
import { draw, html, nothing, chunks } from "../shared/lit.js";
import { IMARKET } from "./item-research.js";
import { TASKS } from "./item-tasks.js";

/** Quem consertou este item, quanto cobrou, a garantia do serviço e o WhatsApp. E o Consertar ou trocar?, em todo item. */
export function repairsHtml(it) {
  const l = (S.resolvia && TASKS.id === it.id && TASKS.st && TASKS.st.consertos) || [];
  const btn = html`<button type="button" class="btn" data-act="conserto" data-id="${it.id}">${ic("wrench")}Consertar ou trocar?</button>`;
  if (!l.length) return html`<h3 class="inews-h">${ic("wrench")}Consertos</h3><p class="muted">Compare o preço do conserto com o de um novo.</p>${btn}`;
  return html`<h3 class="inews-h">${ic("wrench")}Consertos</h3><ul class="tlist repairs">${l.map((c) => {
    const isValid = c.garantia && stillMissing(localDay(c.garantia)) >= 0;
    return html`<li><span class="ttx"><b>${c.nome}</b>${c.oque ? html`<span>${c.oque}</span>` : ""}<span>${[warBr(c.data), c.valor ? money(c.valor) : ""].filter(Boolean).join(" · ")}</span>
        ${c.garantia ? html`<span class="con-warranty${isValid ? " worth" : ""}">${ic("seguro", "sm")}${isValid ? "Na garantia até" : "A garantia acabou em"} ${warBr(c.garantia)}</span>` : ""}</span>
        ${c.fone ? html`<a class="btn con-zap" href="https://wa.me/${c.fone.length <= 11 ? "55" : ""}${c.fone}" target="_blank" rel="noopener noreferrer" aria-label="Chamar ${c.nome} no WhatsApp">${ic("chat")}WhatsApp</a>` : ""}</li>`; })}</ul>${btn}`;
}
/**
 * O preço do conserto ao lado do que o app sabe do item (quanto vale usado, quanto custa um novo, a idade, a garantia e o que já foi gasto) e o
 * palpite, com o motivo. As contas são do servidor (repair_or_replace.py), as mesmas do CorrerIA. O que o app não sabe não aparece; o preço de um novo é
 * pesquisado só quando a pessoa pede.
 */
export function openRepair(it) {
  let gen = 0, types = null, job = null, duration = null, c = null;
  const entry = openDialog({
    cls: "modal narrow", label: "Consertar ou trocar?",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("wrench", "Consertar ou trocar?")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-cst><div class="form">
          <p class="muted" style="margin:0">${it.name}</p>
          <div class="field" data-no-fold><label for="repair-cost-price">${oti("wallet")}Preço do conserto</label><div class="money"><input id="repair-cost-price" class="input" name="preco" inputmode="decimal" placeholder="0,00" autocomplete="off"></div></div>
          <div class="repair-cost-palp" data-slot="cst-palp" aria-live="polite" hidden></div>
          <div data-slot="cst-dados"><p class="muted">Carregando…</p></div>
          <div data-slot="cst-novo" aria-live="polite" hidden></div>
        </div></form></div>`,
    onClose: () => { gen++; clearTimeout(types); clearTimeout(duration); if (job) API.del(`api/mercado/${job}`).catch(() => {}); job = null; },
  });
  entry.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry); });
  const form = $("[data-cst]", entry.dlg), slot = (n) => $(`[data-slot="cst-${n}"]`, entry.dlg);
  const price = () => { const v = parseMoney(form.preco.value); return v > 0 ? v : 0; };
  const renderGuess = (error = "") => {
    const el = slot("palp"), p = c && c.palpite;
    el.hidden = !price() || (!error && !c);
    if (el.hidden) return;
    draw(error ? html`<p class="formerr">${error}</p>` : p
      ? html`<p class="repair-cost-t">${ic("bulb", "sm")}Palpite</p><b>${p.titulo[0].toUpperCase() + p.titulo.slice(1)}</b><p>${p.motivo}</p><p class="help">É uma conta com os preços. O InventarIA não conhece o defeito.</p>`
      : html`<p>Sem o preço de um novo nem o valor do item, não há com o que comparar.</p>`, el);
  };
  const renderData = () => {
    const k = [], nm = (n, one, ones) => `${int(n)} ${n === 1 ? one : ones}`;
    if (c.usado) k.push(["tag", "Vale usado", money(c.usado.valor), c.usado.de === "mercado" ? `em ${warBr(c.usado.em)}` : "o valor no InventarIA"]);
    if (c.novo) k.push(["cart", "Um novo", money(c.novo.valor), `em ${warBr(c.novo.em)}`]);
    if (c.idade) {
      const a = Math.floor(c.idade.meses / 12);
      k.push(["hourglass", "Idade", a ? nm(a, "ano", "anos") : c.idade.meses ? nm(c.idade.meses, "mês", "meses") : "Novo", c.idade.certa ? `desde ${warBr(c.idade.desde)}` : "pelo menos"]);
    }
    if (c.garantia) k.push(["seguro", "Garantia", warBr(c.garantia.ate), c.garantia.dias < 0 ? "acabou" : c.garantia.dias ? `${c.garantia.dias === 1 ? "falta" : "faltam"} ${nm(c.garantia.dias, "dia", "dias")}` : "acaba hoje"]);
    if (c.servico) k.push(["seguro", "Garantia do conserto", warBr(c.servico.ate), c.servico.quem]);
    if (c.gasto) k.push(["wrench", "Já gasto", money(c.gasto.valor), `em ${nm(c.gasto.vezes, "conserto", "consertos")}`]);
    draw(k.length ? html`<div class="kpis" style="--k:2;${kpiN(...k.map((x) => x[2]))}">${k.map((x) => kpiCard(...x))}</div>` : "", slot("dados"));
    slot("dados").hidden = !k.length;
  };
  const renderNew = (sentence = "", error = false, busy = false) => {
    const el = slot("novo");
    el.hidden = !busy && !(c && c.pesquisar);
    draw(busy ? html`<div class="wbusy"><span class="spin"></span><p><b>Pesquisando o preço de um novo…</b><span>Pode levar até um minuto.</span></p></div>`
      : html`${sentence ? html`<p class="${error ? "formerr" : "help"}">${sentence}</p>` : ""}<button type="button" class="btn" data-cst-novo>${ic(sentence ? "refresh" : serpGroceryOn() ? "search" : "spark")}${sentence ? "Pesquisar de novo" : "Pesquisar o preço de um novo"}</button>`, el);
  };
  const load = async () => {
    const my = ++gen, v = price();
    try {
      const r = await API.get(`api/conserto?item=${encodeURIComponent(it.id)}${v ? `&preco=${v}` : ""}`);
      if (my !== gen) return false;
      c = r; renderData(); renderGuess();
      if (!job && slot("novo").hidden === !!c.pesquisar) renderNew();
      return true;
    } catch (e) {
      if (my !== gen) return false;
      if (c) renderGuess(e.message); else draw(html`<p class="formerr">${e.message}</p>`, slot("dados"));
      return false;
    }
  };
  const doResearch = async () => {
    if (job) return;
    job = "-";
    renderNew("", false, true);
    const runsOut = async (error, m) => {
      if (job && job !== "-") API.del(`api/mercado/${job}`).catch(() => {});
      job = null;
      if (!entry.dlg.isConnected) return;
      if (error) { renderNew(error, true); return; }
      if (IMARKET.id === it.id && m && m.preco_medio) { forResearch(IMARKET); IMARKET.st = { r: m }; IMARKET.pinta(); } // a ficha embaixo mostra o mesmo preço
      await load();
      renderNew(c && c.pesquisar ? "Não achei o preço de um novo." : "");
    };
    const view = async () => {
      if (!job || !entry.dlg.isConnected) return;
      let st;
      try { st = await API.get(`api/mercado/${job}`); } catch (e) { runsOut(e.message); return; }
      if (!job) return;
      if (st.stage === "busy") { duration = setTimeout(view, 1000); return; }
      runsOut(st.stage === "error" ? st.msg || "Não consegui pesquisar." : "", st.mercado);
    };
    try { job = (await API.post("api/mercado", { item: it.id })).id; } catch (e) { runsOut(e.message); return; }
    view();
  };
  form.preco.addEventListener("input", () => { clearTimeout(types); if (!price()) { gen++; renderGuess(); if (c) return; } types = setTimeout(load, 350); });
  form.addEventListener("submit", (e) => { e.preventDefault(); clearTimeout(types); load(); if (COARSE) form.preco.blur(); });
  slot("novo").addEventListener("click", (e) => { if (e.target.closest("[data-cst-novo]")) doResearch(); });
  load();
  cursorNo(form.preco);
}
// -- O carro (com o CronologIA): na ficha do item com o nome de um carro de lá, os quilômetros da última leitura e o que vence primeiro. Só
// mostra; mudar é no CronologIA.
export const CAR = { id: null, st: null }; // st: {carro, painel} | {erro} | null (carregando)
export const isCar = (it) => !!S.carros && S.carros.has(it.id);
export function carHtml(it) {
  const st = CAR.id === it.id ? CAR.st : null, head = html`<h3 class="inews-h">${ic("car")}Carro no CronologIA</h3>`;
  if (!st) return html`${head}<p class="muted">Carregando…</p>`;
  if (st.erro) return chunks([head, didNotCome(st.erro, { 'data-act': 'de-novo', 'data-de': 'carro' })]);
  const c = st.carro;
  if (!c) return "";
  const km = (n) => `${int(n)}\u00a0km`;
  const when = (m) => {
    const passed = m.limite_km && c.km && c.km >= m.limite_km, isExpired = m.data && stillMissing(localDay(m.data)) < 0;
    if (passed) return [`Passou dos ${km(m.limite_km)}`, true];
    if (m.por === "km" && m.limite_km) return [`Aos ${km(m.limite_km)}${m.data && !isExpired ? `, por volta de ${warBr(m.data)}` : ""}`, false];
    return [isExpired ? `Venceu em ${warBr(m.data)}` : `Até ${warBr(m.data)}${m.limite_km ? ` ou ${km(m.limite_km)}` : ""}`, isExpired];
  };
  return html`${head}${c.km ? html`<div class="market-val"><b>${km(c.km)}</b><span>${[c.em ? `em ${warBr(c.em)}` : "", c.por_mes ? `uns ${km(c.por_mes)} por mês` : ""].filter(Boolean).join(" · ")}</span></div>` : ""}
      ${c.manutencoes.length ? html`<ul class="tlist repairs">${c.manutencoes.slice(0, 5).map((m) => { const [t, end] = when(m); return html`<li><span class="ttx"><b>${m.nome}</b><span class=${end ? 'at-end' : nothing}>${t}</span></span></li>`; })}</ul>` : ""}
      ${st.painel ? html`<button type="button" class="btn" data-act="carro-abrir">${ic("external")}Abrir no CronologIA</button>` : ""}`;
}
function paintCar(it) {
  const el = sheet && sheet.itemId === it.id ? $('[data-slot="item-carro"]', sheet.dlg) : null;
  if (el) draw(carHtml(it), el);
}
export function loadCar(it) {
  if (CAR.id !== it.id) Object.assign(CAR, { id: it.id, st: null });
  paintCar(it);
  API.get(`api/cronologia/carro?item=${encodeURIComponent(it.id)}`)
    .then((r) => { if (CAR.id === it.id) { CAR.st = r; paintCar(it); } })
    .catch((e) => { if (CAR.id === it.id) { CAR.st = { erro: e }; paintCar(it); } });
}
