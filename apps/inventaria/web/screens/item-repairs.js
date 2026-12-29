/* A ficha do item: os consertos e o carro. */
import { API, naoVeio } from "../api/server.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { garBr } from "../components/fields.js";
import { dlgT, kpiCard, kpiN, oti } from "../components/item-row.js";
import { paraPesq } from "../components/research.js";
import { faltam } from "../core/constants.js";
import { sheet } from "../core/router.js";
import { S, diaLocal, serpMercOn } from "../core/state.js";
import { $, COARSE, cursorNo, ic, int, money, parseMoney } from "../helpers/format.js";
import { desenhar, html, nothing, pedacos } from "../shared/lit.js";
import { IMERC } from "./item-research.js";
import { TAREFAS } from "./item-tasks.js";

/** Quem consertou este item, quanto cobrou, a garantia do serviço e o WhatsApp. E o Consertar ou trocar?, em todo item. */
export function consertosHtml(it) {
  const l = (S.resolvia && TAREFAS.id === it.id && TAREFAS.st && TAREFAS.st.consertos) || [];
  const btn = html`<button type="button" class="btn" data-act="conserto" data-id="${it.id}">${ic("wrench")}Consertar ou trocar?</button>`;
  if (!l.length) return html`<h3 class="inews-h">${ic("wrench")}Consertos</h3><p class="muted">Compare o preço do conserto com o de um novo.</p>${btn}`;
  return html`<h3 class="inews-h">${ic("wrench")}Consertos</h3><ul class="tlist consertos">${l.map((c) => {
    const vale = c.garantia && faltam(diaLocal(c.garantia)) >= 0;
    return html`<li><span class="ttx"><b>${c.nome}</b>${c.oque ? html`<span>${c.oque}</span>` : ""}<span>${[garBr(c.data), c.valor ? money(c.valor) : ""].filter(Boolean).join(" · ")}</span>
        ${c.garantia ? html`<span class="con-gar${vale ? " vale" : ""}">${ic("seguro", "sm")}${vale ? "Na garantia até" : "A garantia acabou em"} ${garBr(c.garantia)}</span>` : ""}</span>
        ${c.fone ? html`<a class="btn con-zap" href="https://wa.me/${c.fone.length <= 11 ? "55" : ""}${c.fone}" target="_blank" rel="noopener noreferrer" aria-label="Chamar ${c.nome} no WhatsApp">${ic("chat")}WhatsApp</a>` : ""}</li>`; })}</ul>${btn}`;
}
/**
 * O preço do conserto ao lado do que o app sabe do item (quanto vale usado, quanto custa um novo, a idade, a garantia e o que já foi gasto) e o
 * palpite, com o motivo. As contas são do servidor (repair_or_replace.py), as mesmas do CorrerIA. O que o app não sabe não aparece; o preço de um novo é
 * pesquisado só quando a pessoa pede.
 */
export function openConserto(it) {
  let gen = 0, digita = null, job = null, tempo = null, c = null;
  const entry = openDialog({
    cls: "modal narrow", label: "Consertar ou trocar?",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("wrench", "Consertar ou trocar?")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-cst><div class="form">
          <p class="muted" style="margin:0">${it.name}</p>
          <div class="field" data-sem-dobra><label for="cst-preco">${oti("wallet")}Preço do conserto</label><div class="money"><input id="cst-preco" class="input" name="preco" inputmode="decimal" placeholder="0,00" autocomplete="off"></div></div>
          <div class="cst-palp" data-slot="cst-palp" aria-live="polite" hidden></div>
          <div data-slot="cst-dados"><p class="muted">Carregando…</p></div>
          <div data-slot="cst-novo" aria-live="polite" hidden></div>
        </div></form></div>`,
    onClose: () => { gen++; clearTimeout(digita); clearTimeout(tempo); if (job) API.del(`api/mercado/${job}`).catch(() => {}); job = null; },
  });
  entry.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry); });
  const form = $("[data-cst]", entry.dlg), slot = (n) => $(`[data-slot="cst-${n}"]`, entry.dlg);
  const preco = () => { const v = parseMoney(form.preco.value); return v > 0 ? v : 0; };
  const pintaPalpite = (erro = "") => {
    const el = slot("palp"), p = c && c.palpite;
    el.hidden = !preco() || (!erro && !c);
    if (el.hidden) return;
    desenhar(erro ? html`<p class="formerr">${erro}</p>` : p
      ? html`<p class="cst-t">${ic("bulb", "sm")}Palpite</p><b>${p.titulo[0].toUpperCase() + p.titulo.slice(1)}</b><p>${p.motivo}</p><p class="help">É uma conta com os preços. O InventarIA não conhece o defeito.</p>`
      : html`<p>Sem o preço de um novo nem o valor do item, não há com o que comparar.</p>`, el);
  };
  const pintaDados = () => {
    const k = [], nm = (n, um, uns) => `${int(n)} ${n === 1 ? um : uns}`;
    if (c.usado) k.push(["tag", "Vale usado", money(c.usado.valor), c.usado.de === "mercado" ? `em ${garBr(c.usado.em)}` : "o valor no InventarIA"]);
    if (c.novo) k.push(["cart", "Um novo", money(c.novo.valor), `em ${garBr(c.novo.em)}`]);
    if (c.idade) {
      const a = Math.floor(c.idade.meses / 12);
      k.push(["hourglass", "Idade", a ? nm(a, "ano", "anos") : c.idade.meses ? nm(c.idade.meses, "mês", "meses") : "Novo", c.idade.certa ? `desde ${garBr(c.idade.desde)}` : "pelo menos"]);
    }
    if (c.garantia) k.push(["seguro", "Garantia", garBr(c.garantia.ate), c.garantia.dias < 0 ? "acabou" : c.garantia.dias ? `${c.garantia.dias === 1 ? "falta" : "faltam"} ${nm(c.garantia.dias, "dia", "dias")}` : "acaba hoje"]);
    if (c.servico) k.push(["seguro", "Garantia do conserto", garBr(c.servico.ate), c.servico.quem]);
    if (c.gasto) k.push(["wrench", "Já gasto", money(c.gasto.valor), `em ${nm(c.gasto.vezes, "conserto", "consertos")}`]);
    desenhar(k.length ? html`<div class="kpis" style="--k:2;${kpiN(...k.map((x) => x[2]))}">${k.map((x) => kpiCard(...x))}</div>` : "", slot("dados"));
    slot("dados").hidden = !k.length;
  };
  const pintaNovo = (frase = "", erro = false, busy = false) => {
    const el = slot("novo");
    el.hidden = !busy && !(c && c.pesquisar);
    desenhar(busy ? html`<div class="wbusy"><span class="spin"></span><p><b>Pesquisando o preço de um novo…</b><span>Pode levar até um minuto.</span></p></div>`
      : html`${frase ? html`<p class="${erro ? "formerr" : "help"}">${frase}</p>` : ""}<button type="button" class="btn" data-cst-novo>${ic(frase ? "refresh" : serpMercOn() ? "search" : "spark")}${frase ? "Pesquisar de novo" : "Pesquisar o preço de um novo"}</button>`, el);
  };
  const carregar = async () => {
    const my = ++gen, v = preco();
    try {
      const r = await API.get(`api/conserto?item=${encodeURIComponent(it.id)}${v ? `&preco=${v}` : ""}`);
      if (my !== gen) return false;
      c = r; pintaDados(); pintaPalpite();
      if (!job && slot("novo").hidden === !!c.pesquisar) pintaNovo();
      return true;
    } catch (e) {
      if (my !== gen) return false;
      if (c) pintaPalpite(e.message); else desenhar(html`<p class="formerr">${e.message}</p>`, slot("dados"));
      return false;
    }
  };
  const pesquisar = async () => {
    if (job) return;
    job = "-";
    pintaNovo("", false, true);
    const acaba = async (erro, m) => {
      if (job && job !== "-") API.del(`api/mercado/${job}`).catch(() => {});
      job = null;
      if (!entry.dlg.isConnected) return;
      if (erro) { pintaNovo(erro, true); return; }
      if (IMERC.id === it.id && m && m.preco_medio) { paraPesq(IMERC); IMERC.st = { r: m }; IMERC.pinta(); } // a ficha embaixo mostra o mesmo preço
      await carregar();
      pintaNovo(c && c.pesquisar ? "Não achei o preço de um novo." : "");
    };
    const ver = async () => {
      if (!job || !entry.dlg.isConnected) return;
      let st;
      try { st = await API.get(`api/mercado/${job}`); } catch (e) { acaba(e.message); return; }
      if (!job) return;
      if (st.stage === "busy") { tempo = setTimeout(ver, 1000); return; }
      acaba(st.stage === "error" ? st.msg || "Não consegui pesquisar." : "", st.mercado);
    };
    try { job = (await API.post("api/mercado", { item: it.id })).id; } catch (e) { acaba(e.message); return; }
    ver();
  };
  form.preco.addEventListener("input", () => { clearTimeout(digita); if (!preco()) { gen++; pintaPalpite(); if (c) return; } digita = setTimeout(carregar, 350); });
  form.addEventListener("submit", (e) => { e.preventDefault(); clearTimeout(digita); carregar(); if (COARSE) form.preco.blur(); });
  slot("novo").addEventListener("click", (e) => { if (e.target.closest("[data-cst-novo]")) pesquisar(); });
  carregar();
  cursorNo(form.preco);
}
// -- O carro (com o CronologIA): na ficha do item com o nome de um carro de lá, os quilômetros da última leitura e o que vence primeiro. Só
// mostra; mudar é no CronologIA.
export const CARRO = { id: null, st: null }; // st: {carro, painel} | {erro} | null (carregando)
export const ehCarro = (it) => !!S.carros && S.carros.has(it.id);
export function carroHtml(it) {
  const st = CARRO.id === it.id ? CARRO.st : null, head = html`<h3 class="inews-h">${ic("car")}Carro no CronologIA</h3>`;
  if (!st) return html`${head}<p class="muted">Carregando…</p>`;
  if (st.erro) return pedacos([head, naoVeio(st.erro, { 'data-act': 'de-novo', 'data-de': 'carro' })]);
  const c = st.carro;
  if (!c) return "";
  const km = (n) => `${int(n)}\u00a0km`;
  const quando = (m) => {
    const passou = m.limite_km && c.km && c.km >= m.limite_km, venceu = m.data && faltam(diaLocal(m.data)) < 0;
    if (passou) return [`Passou dos ${km(m.limite_km)}`, true];
    if (m.por === "km" && m.limite_km) return [`Aos ${km(m.limite_km)}${m.data && !venceu ? `, por volta de ${garBr(m.data)}` : ""}`, false];
    return [venceu ? `Venceu em ${garBr(m.data)}` : `Até ${garBr(m.data)}${m.limite_km ? ` ou ${km(m.limite_km)}` : ""}`, venceu];
  };
  return html`${head}${c.km ? html`<div class="merc-val"><b>${km(c.km)}</b><span>${[c.em ? `em ${garBr(c.em)}` : "", c.por_mes ? `uns ${km(c.por_mes)} por mês` : ""].filter(Boolean).join(" · ")}</span></div>` : ""}
      ${c.manutencoes.length ? html`<ul class="tlist consertos">${c.manutencoes.slice(0, 5).map((m) => { const [t, fim] = quando(m); return html`<li><span class="ttx"><b>${m.nome}</b><span class=${fim ? 'fim' : nothing}>${t}</span></span></li>`; })}</ul>` : ""}
      ${st.painel ? html`<button type="button" class="btn" data-act="carro-abrir">${ic("external")}Abrir no CronologIA</button>` : ""}`;
}
function paintCarro(it) {
  const el = sheet && sheet.itemId === it.id ? $('[data-slot="item-carro"]', sheet.dlg) : null;
  if (el) desenhar(carroHtml(it), el);
}
export function loadCarro(it) {
  if (CARRO.id !== it.id) Object.assign(CARRO, { id: it.id, st: null });
  paintCarro(it);
  API.get(`api/cronologia/carro?item=${encodeURIComponent(it.id)}`)
    .then((r) => { if (CARRO.id === it.id) { CARRO.st = r; paintCarro(it); } })
    .catch((e) => { if (CARRO.id === it.id) { CARRO.st = { erro: e }; paintCarro(it); } });
}
