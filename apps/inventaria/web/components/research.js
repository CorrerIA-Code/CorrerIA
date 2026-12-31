/* As pesquisas da IA de um item (recursos, parecer, preço de mercado, novidades, manual e recall): a parte da ficha, a janela e o
   lote das Pesquisas. */
import { API, didNotLoad } from "../api/server.js";
import { sheet } from "../core/router.js";
import { D, aiOn } from "../core/state.js";
import { $, $$, ic, plural } from "../helpers/format.js";
import { searchOf } from "../screens/research-news.js";
import { runningBatch } from "../screens/research.js";
import { draw, html, nothing, chunks } from "../shared/lit.js";
import { confirmBox, openDialog, footResearch, requestClose } from "./dialog.js";
import { dlgT } from "./item-row.js";
import { nav } from "./nav.js";
import { fail, toast } from "./toast.js";
import { finalizeThen } from "./viewer.js";

export const AI_DISABLED = "A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.";
export const ofItem = (it) => `item=${encodeURIComponent(it.id)}`;
const searchingHtml = (txt, turnover = "") => html`<div class="wbusy"><span class="spin${turnover}"></span><p><b>${txt}</b><span>Pode levar até um minuto.</span></p></div>`;
// a busca anda no servidor e segue lá se a tela fechar: pergunta até acabar. vale(): ainda interessa; relogio(t): para poder parar
async function followSearch(route, id, { vale: isValid, relogio: clock, erro: error, pronto: isReady }) {
  if (!isValid()) return;
  let st;
  try { st = await API.get(`${route}/${id}`); }
  catch (e) { if (isValid()) error(e.message); return; }
  if (st.stage === "busy") { if (isValid()) clock(setTimeout(() => followSearch(route, id, { vale: isValid, relogio: clock, erro: error, pronto: isReady }), 1200)); return; }
  API.del(`${route}/${id}`).catch(() => {});
  if (!isValid()) return;
  if (st.stage === "error") error(st.msg); else isReady(st);
}

/* Na ficha: o que já foi buscado aparece direto, sem chamar a IA; o botão busca (de novo) ali mesmo. P, o estado e o jeito de cada
   pesquisa: { id, st ({ busy }, { error } ou { r }), gen, timer, ato (o data-act e o data-slot), rota, titulo, icone, vazio(), botao()
   → [ícone, nome], procurando, disabled() → o aviso, guardado(r), achou(st, it) → r, corpo(r, it), deletable(r) } */
// o que o servidor olha para dizer que o item mudou (o item_sig e a marca e o modelo do manual): com outro, a resposta de antes não vale
export const itemNow = (it) => JSON.stringify([it.name, it.details, it.brand, it.model].map((x) => x || ""));
export function researchSpecSheet(o) {
  const P = { id: null, was: "", st: null, gen: 0, timer: null, disabled: () => (aiOn() ? "" : AI_DISABLED), deletable: () => true, pinta: () => renderResearch(P), ...o };
  return P;
}
export function researchSpecSheetHtml(P, it) {
  const st = P.id === it.id ? P.st : null;
  const btn = (icon, label) => html`<button type="button" class="btn" data-act="${P.ato}" data-id="${it.id}">${ic(icon)}${label}</button>`;
  const head = html`<h3 class="inews-h">${ic(P.icone)}${P.titulo}</h3>`, again = btn("refresh", "Buscar de novo");
  if (!st) return html`${head}<p class="muted">${P.vazio()}</p>${btn(...P.botao())}`;
  if (st.busy) return chunks([head, searchingHtml(P.procurando)]);
  if (st.error) return html`${head}<p class="formerr">${st.error}</p>${again}`;
  const body = chunks([head, P.corpo(st.r || {}, it)]);
  return P.deletable(st.r) ? html`${body}<div class="inews-acts">${again}<button type="button" class="btn danger" data-act="${P.ato}-del" data-id="${it.id}">${ic("trash")}Apagar</button></div>` : chunks([body, again]);
}
export function renderResearch(P) {
  const slot = sheet && sheet.itemId === P.id && $(`[data-slot="${P.ato}"]`, sheet.dlg), it = P.id && D.itemById.get(P.id);
  if (!slot || !it) return null;
  draw(researchSpecSheetHtml(P, it), slot);
  return { slot, it };
}
export function forResearch(P) { P.gen++; clearTimeout(P.timer); }
export function readResearch(P, it, before = null) {
  if (P.id === it.id && P.was === itemNow(it)) { P.pinta(); return; } // a ficha foi redesenhada: fica como estava
  forResearch(P);
  const my = P.gen;
  Object.assign(P, { id: it.id, was: itemNow(it), st: before });
  P.pinta();
  API.get(`${P.rota}?${ofItem(it)}`).then((r) => {
    if (my !== P.gen) return;
    P.st = P.guardado(r) ? { r } : null;
    P.pinta();
  }).catch(() => {});
}
export async function searchResearch(P, it) {
  const notice = P.disabled();
  if (notice) { toast(notice); return; }
  forResearch(P);
  const my = P.gen, isValid = () => my === P.gen, end = (st) => { if (isValid()) { P.st = st; P.pinta(); } };
  Object.assign(P, { id: it.id, was: itemNow(it), st: { busy: true } });
  P.pinta();
  let id;
  try { id = (await API.post(P.rota, { item: it.id })).id; }
  catch (e) { end({ error: e.message }); return; }
  followSearch(P.rota, id, { vale: isValid, relogio: (t) => { P.timer = t; }, erro: (error) => end({ error }), pronto: (st) => end({ r: P.didFind(st, it) }) });
}
// Depois: o que a tela refaz. Devolve o que o servidor respondeu, ou null
export async function deletesResearch(P, it, { title, body = "Dá para buscar de novo quando quiser.", aviso: notice, depois: after }) {
  if (!await confirmBox({ title, body, ok: "Apagar", danger: true })) return null;
  let r;
  try { r = await API.del(`${P.rota}?${ofItem(it)}`); }
  catch (e) { fail(e); return null; }
  if (P.id === it.id) { P.st = null; P.pinta(); }
  await after(r);
  toast(notice);
  return r || true;
}

/* A janela de uma pesquisa: o guardado, sem chamar a IA; sem nada guardado, busca. o: { titulo, icone, slot, nome, classe, pe, giro,
   procurando, rota, post, pedido, direto (o POST já traz a resposta), achou(st) → r, corpo(r) → [html, dá para apagar], apagar() → r
   (ou true, com o apagado), apagado, inicio(janela), clique(e, janela), aoMostrar(pronto, dlg), item (o do Ver item) } */
export function researchDialog(o) {
  let job = null, timer = null, gen = 0;
  const release = () => { clearTimeout(timer); if (job) API.del(`${o.rota}/${job}`).catch(() => {}); job = null; };
  const entry = openDialog({
    cls: "modal", label: o.titulo,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(o.icone, o.titulo)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><p class="news-of">${o.nome}</p><div class=${o.classe || nothing} data-slot="${o.slot}" aria-live="polite"></div></div>
        ${footResearch(o.pe)}</div>`,
    onClose: () => { gen++; release(); },
  });
  const dlg = entry.dlg, slot = $(`[data-slot="${o.slot}"]`, dlg), again = $("[data-again]", dlg), delete_ = $("[data-delete]", dlg);
  const j = {
    entry, dlg, slot, atual: null,
    mostra(brand, isReady, has = false) { draw(brand, slot); again.hidden = !isReady; delete_.hidden = !(isReady && has); if (o.aoMostrar) o.aoMostrar(isReady, dlg); },
    erro: (m) => j.mostra(html`<p class="formerr">${m}</p>`, true),
    pinta(r) { j.atual = r; const [brand, has] = o.corpo(r); j.mostra(brand, true, has); },
    async busca() {
      const my = ++gen, isValid = () => my === gen;
      release();
      j.mostra(searchingHtml(o.procurando, o.giro), false);
      let r;
      try { r = await API.post(o.post || o.rota, o.pedido()); }
      catch (e) { if (isValid()) j.erro(e.message); return; }
      if (!isValid()) return;
      if (o.direto) { j.pinta(o.didFind(r)); if (o.depois) o.depois(); return; }
      job = r.id;
      followSearch(o.rota, job, { vale: isValid, relogio: (t) => { timer = t; }, erro: (m) => { job = null; j.erro(m); }, pronto: (st) => { job = null; j.pinta(o.didFind(st)); if (o.depois) o.depois(); } });
    },
    // a resposta guardada (uma promessa): sem ela, busca; o que chega depois de a pessoa tocar em Buscar de novo não vale
    abre(stored, noNothing = j.busca) { const my = gen; stored.then((r) => { if (my === gen) { if (r) j.pinta(r); else noNothing(); } }).catch((e) => { if (my === gen) noNothing(e); }); },
  };
  dlg.addEventListener("click", async (e) => {
    const at = (s) => e.target.closest(s);
    if (at("[data-x]")) { requestClose(entry, { force: true }); return; } // O X fechava só pelo Voltar
    if (at("[data-item]") && o.item) { finalizeThen(entry, () => nav(`#/i/${encodeURIComponent(o.item.id)}`)); return; } // a ficha; o Voltar volta para as Pesquisas da IA
    if (at("[data-again]")) j.busca();
    if (at("[data-delete]")) {
      const r = await o.apagar();
      if (r && o.apagado) { j.atual = null; j.mostra(html`<p class="muted">${o.apagado}</p>`, true); }
      else if (r && document.contains(dlg)) j.pinta(r);
    }
    if (o.clique) o.clique(e, j);
  });
  if (o.inicio) o.inicio(j); else j.abre(API.get(`${o.rota}?${ofItem(o.item)}`).then((r) => (o.guardado(r) ? r : null)));
  return j;
}

/* O lote de uma aba: Todos ou Os que faltam, com a barra e o Parar. L: { rota, ato (o começo dos data-act e dos data-slot), andando,
   liga(), listas (os lugares das listas), pinta(), did(resumo) → a frase, parou, ov (o que o servidor tem), job, timer, feitos } */
export function researchBatch(o) { return { ov: null, job: null, timer: null, feitos: -1, ...o }; }  // função: há arquivo que a chama já ao carregar
export async function readBatch(L) {
  if (!L.liga()) return;
  try { L.ov = await API.get(`${L.rota}/todos`); }
  catch (e) { didNotLoad(e, ...L.listas); return; }
  L.pinta();
  if (L.ov.job && !L.job) { L.job = L.ov.job.id; followsBatch(L); } // uma busca andando: acompanha
  else if (!L.job) renderBatch(L, null);
}
export function renderBatch(L, st) {
  const walking = !!(st && st.stage === "busy");
  for (const b of $$(`#view [data-act="${L.ato}-faltam"], #view [data-act="${L.ato}-todos"]`)) b.disabled = walking;
  for (const s of $$(`#view [data-slot="${L.ato}-job"]`)) draw(walking ? runningBatch(st, L.andando, `${L.ato}-cancel`) : st && st.stage === "error" ? html`<p class="formerr njob">${st.msg}</p>` : "", s);
}
export function widenBatch(L) { L.job = null; clearTimeout(L.timer); }
export async function startsBatch(L, items) {
  try { L.job = (await API.post(`${L.rota}/lote`, items ? { itens: items } : {})).id; L.feitos = -1; renderBatch(L, { stage: "busy", msg: "Começando…" }); followsBatch(L); }
  catch (e) { fail(e); }
}
async function followsBatch(L) {
  clearTimeout(L.timer);
  if (!L.job) return;
  let st;
  try { st = await API.get(`${L.rota}/${L.job}`); }
  catch (e) { L.job = null; renderBatch(L, { stage: "error", msg: e.message }); return; }
  if (st.stage === "busy") {
    renderBatch(L, st);
    if (!$(`#view [data-slot="${L.ato}-job"]`)) { L.job = null; return; } // saiu da aba: segue no servidor
    const f = (st.progress || {}).feitos;
    if (f !== L.feitos) { L.feitos = f; if (f > 0) API.get(`${L.rota}/todos`).then((r) => { L.ov = { ...r, job: null }; L.pinta(); }).catch(() => {}); } // o que já foi feito aparece na lista
    L.timer = setTimeout(() => followsBatch(L), 1500);
    return;
  }
  API.del(`${L.rota}/${L.job}`).catch(() => {});
  L.job = null;
  const sm = st.summary || {};
  if (st.stage === "done") toast(L.did(sm, sm.erros ? `; ${plural(sm.erros, "não deu", "não deram")}` : ""));
  await readBatch(L);
  if (st.stage === "error") renderBatch(L, st);
}
export async function forBatch(L) {
  if (!L.job) return;
  const j = L.job;
  widenBatch(L);
  await API.del(`${L.rota}/${j}`).catch(() => {});
  toast(L.parou);
  readBatch(L);
}

/* As listas das abas: uma linha por equipamento. O mesmo em vários cômodos (ou no plural) fica junto, com o nome mais curto; abre
   o que tem o resultado mais novo */
export function searchedGroups(itemList, ov) {
  const res = (ov && ov.itens) || {}, grp = (ov && ov.grupos) || {}, by = new Map();
  for (const it of itemList) {
    const k = grp[it.id] || it.id;
    if (!by.has(k)) by.set(k, []);
    by.get(k).push(it);
  }
  return [...by.values()].map((items) => {
    const it = items.toSorted((a, b) => a.name.length - b.name.length || a.name.localeCompare(b.name, "pt-BR"))[0];
    const r = items.map((x) => res[x.id]).filter(Boolean).sort((a, b) => String(b.at).localeCompare(String(a.at)))[0] || null;
    return { it, r, items, open: items.find((x) => r && res[x.id] === r) || it };
  });
}
// os da pesquisa (o servidor diz quais), os que já têm resposta primeiro
export const ofSearch = (ov) => searchedGroups(D.pat.filter((x) => x.id in ((ov && ov.itens) || {})), ov);
export const byName = (a, b) => a.it.name.localeCompare(b.it.name, "pt-BR"), doneBefore = (a, b) => Number(!a.r) - Number(!b.r) || byName(a, b);
const whereKept = (items) => { const rooms = [...new Set(items.map((x) => x.room))]; return rooms.length > 1 ? plural(rooms.length, "cômodo", "cômodos") : (D.roomById.get(rooms[0])?.name || ""); };
export const researchRow = ({ ato: act, id, nome: name, sub, busca: search, pill = "", nova: newOne = false }) => html`<li data-busca="${search}"><button type="button" class="nrow${newOne ? " tem-nova" : ""}" data-act="${act}" data-id="${id}">
        <span class="nb"><b>${name}</b><span class="nm">${sub}</span></span>${pill}${ic("chev", "sm")}</button></li>`;
export const researchItemRow = (act, g, st, pill, newOne) => researchRow({ ato: act, id: g.open.id, nome: g.it.name, sub: `${whereKept(g.items)} · ${st}`, busca: searchOf(g.items), pill, nova: newOne });
export const researchList = (rows, blank) => (rows.length ? html`<ul class="nlist" data-results>${rows}</ul>` : html`<p class="muted">${blank}</p>`);
