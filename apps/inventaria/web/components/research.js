/* As pesquisas da IA de um item (recursos, parecer, preço de mercado, novidades, manual e recall): a parte da ficha, a janela e o
   lote das Pesquisas. */
import { API, naoCarregou } from "../api/server.js";
import { sheet } from "../core/router.js";
import { D, aiOn } from "../core/state.js";
import { $, $$, ic, plural } from "../helpers/format.js";
import { buscaDe } from "../screens/research-news.js";
import { loteAndando } from "../screens/research.js";
import { desenhar, html, nothing, pedacos } from "../shared/lit.js";
import { confirmBox, openDialog, pePesq, requestClose } from "./dialog.js";
import { dlgT } from "./item-row.js";
import { nav } from "./nav.js";
import { fail, toast } from "./toast.js";
import { finalizeThen } from "./viewer.js";

export const IA_DESLIGADA = "A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.";
export const deItem = (it) => `item=${encodeURIComponent(it.id)}`;
const procurandoHtml = (txt, giro = "") => html`<div class="wbusy"><span class="spin${giro}"></span><p><b>${txt}</b><span>Pode levar até um minuto.</span></p></div>`;
// a busca anda no servidor e segue lá se a tela fechar: pergunta até acabar. vale(): ainda interessa; relogio(t): para poder parar
async function acompanhaBusca(rota, id, { vale, relogio, erro, pronto }) {
  if (!vale()) return;
  let st;
  try { st = await API.get(`${rota}/${id}`); }
  catch (e) { if (vale()) erro(e.message); return; }
  if (st.stage === "busy") { if (vale()) relogio(setTimeout(() => acompanhaBusca(rota, id, { vale, relogio, erro, pronto }), 1200)); return; }
  API.del(`${rota}/${id}`).catch(() => {});
  if (!vale()) return;
  if (st.stage === "error") erro(st.msg); else pronto(st);
}

/* Na ficha: o que já foi buscado aparece direto, sem chamar a IA; o botão busca (de novo) ali mesmo. P, o estado e o jeito de cada
   pesquisa: { id, st ({ busy }, { error } ou { r }), gen, timer, ato (o data-act e o data-slot), rota, titulo, icone, vazio(), botao()
   → [ícone, nome], procurando, desligada() → o aviso, guardado(r), achou(st, it) → r, corpo(r, it), apagavel(r) } */
export function pesqFicha(o) {
  const P = { id: null, st: null, gen: 0, timer: null, desligada: () => (aiOn() ? "" : IA_DESLIGADA), apagavel: () => true, pinta: () => pintaPesq(P), ...o };
  return P;
}
export function pesqFichaHtml(P, it) {
  const st = P.id === it.id ? P.st : null;
  const btn = (icon, label) => html`<button type="button" class="btn" data-act="${P.ato}" data-id="${it.id}">${ic(icon)}${label}</button>`;
  const head = html`<h3 class="inews-h">${ic(P.icone)}${P.titulo}</h3>`, deNovo = btn("refresh", "Buscar de novo");
  if (!st) return html`${head}<p class="muted">${P.vazio()}</p>${btn(...P.botao())}`;
  if (st.busy) return pedacos([head, procurandoHtml(P.procurando)]);
  if (st.error) return html`${head}<p class="formerr">${st.error}</p>${deNovo}`;
  const corpo = pedacos([head, P.corpo(st.r || {}, it)]);
  return P.apagavel(st.r) ? html`${corpo}<div class="inews-acts">${deNovo}<button type="button" class="btn danger" data-act="${P.ato}-del" data-id="${it.id}">${ic("trash")}Apagar</button></div>` : pedacos([corpo, deNovo]);
}
export function pintaPesq(P) {
  const slot = sheet && sheet.itemId === P.id && $(`[data-slot="${P.ato}"]`, sheet.dlg), it = P.id && D.itemById.get(P.id);
  if (!slot || !it) return null;
  desenhar(pesqFichaHtml(P, it), slot);
  return { slot, it };
}
export function paraPesq(P) { P.gen++; clearTimeout(P.timer); }
export function lePesq(P, it, antes = null) {
  if (P.id === it.id) { P.pinta(); return; } // a ficha foi redesenhada: fica como estava
  paraPesq(P);
  const my = P.gen;
  Object.assign(P, { id: it.id, st: antes });
  P.pinta();
  API.get(`${P.rota}?${deItem(it)}`).then((r) => {
    if (my !== P.gen) return;
    P.st = P.guardado(r) ? { r } : null;
    P.pinta();
  }).catch(() => {});
}
export async function buscaPesq(P, it) {
  const aviso = P.desligada();
  if (aviso) { toast(aviso); return; }
  paraPesq(P);
  const my = P.gen, vale = () => my === P.gen, fim = (st) => { if (vale()) { P.st = st; P.pinta(); } };
  Object.assign(P, { id: it.id, st: { busy: true } });
  P.pinta();
  let id;
  try { id = (await API.post(P.rota, { item: it.id })).id; }
  catch (e) { fim({ error: e.message }); return; }
  acompanhaBusca(P.rota, id, { vale, relogio: (t) => { P.timer = t; }, erro: (error) => fim({ error }), pronto: (st) => fim({ r: P.achou(st, it) }) });
}
// Depois: o que a tela refaz. Devolve o que o servidor respondeu, ou null
export async function apagaPesq(P, it, { title, body = "Dá para buscar de novo quando quiser.", aviso, depois }) {
  if (!await confirmBox({ title, body, ok: "Apagar", danger: true })) return null;
  let r;
  try { r = await API.del(`${P.rota}?${deItem(it)}`); }
  catch (e) { fail(e); return null; }
  if (P.id === it.id) { P.st = null; P.pinta(); }
  await depois(r);
  toast(aviso);
  return r || true;
}

/* A janela de uma pesquisa: o guardado, sem chamar a IA; sem nada guardado, busca. o: { titulo, icone, slot, nome, classe, pe, giro,
   procurando, rota, post, pedido, direto (o POST já traz a resposta), achou(st) → r, corpo(r) → [html, dá para apagar], apagar() → r
   (ou true, com o apagado), apagado, inicio(janela), clique(e, janela), aoMostrar(pronto, dlg), item (o do Ver item) } */
export function janelaPesq(o) {
  let job = null, timer = null, gen = 0;
  const solta = () => { clearTimeout(timer); if (job) API.del(`${o.rota}/${job}`).catch(() => {}); job = null; };
  const entry = openDialog({
    cls: "modal", label: o.titulo,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(o.icone, o.titulo)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><p class="news-of">${o.nome}</p><div class=${o.classe || nothing} data-slot="${o.slot}" aria-live="polite"></div></div>
        ${pePesq(o.pe)}</div>`,
    onClose: () => { gen++; solta(); },
  });
  const dlg = entry.dlg, slot = $(`[data-slot="${o.slot}"]`, dlg), again = $("[data-again]", dlg), apagar = $("[data-apagar]", dlg);
  const j = {
    entry, dlg, slot, atual: null,
    mostra(marca, pronto, tem = false) { desenhar(marca, slot); again.hidden = !pronto; apagar.hidden = !(pronto && tem); if (o.aoMostrar) o.aoMostrar(pronto, dlg); },
    erro: (m) => j.mostra(html`<p class="formerr">${m}</p>`, true),
    pinta(r) { j.atual = r; const [marca, tem] = o.corpo(r); j.mostra(marca, true, tem); },
    async busca() {
      const my = ++gen, vale = () => my === gen;
      solta();
      j.mostra(procurandoHtml(o.procurando, o.giro), false);
      let r;
      try { r = await API.post(o.post || o.rota, o.pedido()); }
      catch (e) { if (vale()) j.erro(e.message); return; }
      if (!vale()) return;
      if (o.direto) { j.pinta(o.achou(r)); if (o.depois) o.depois(); return; }
      job = r.id;
      acompanhaBusca(o.rota, job, { vale, relogio: (t) => { timer = t; }, erro: (m) => { job = null; j.erro(m); }, pronto: (st) => { job = null; j.pinta(o.achou(st)); if (o.depois) o.depois(); } });
    },
    // a resposta guardada (uma promessa): sem ela, busca; o que chega depois de a pessoa tocar em Buscar de novo não vale
    abre(guardada, semNada = j.busca) { const my = gen; guardada.then((r) => { if (my === gen) { if (r) j.pinta(r); else semNada(); } }).catch((e) => { if (my === gen) semNada(e); }); },
  };
  dlg.addEventListener("click", async (e) => {
    const em = (s) => e.target.closest(s);
    if (em("[data-x]")) { requestClose(entry, { force: true }); return; } // O X fechava só pelo Voltar
    if (em("[data-item]") && o.item) { finalizeThen(entry, () => nav(`#/i/${encodeURIComponent(o.item.id)}`)); return; } // a ficha; o Voltar volta para as Pesquisas da IA
    if (em("[data-again]")) j.busca();
    if (em("[data-apagar]")) {
      const r = await o.apagar();
      if (r && o.apagado) { j.atual = null; j.mostra(html`<p class="muted">${o.apagado}</p>`, true); }
      else if (r && document.contains(dlg)) j.pinta(r);
    }
    if (o.clique) o.clique(e, j);
  });
  if (o.inicio) o.inicio(j); else j.abre(API.get(`${o.rota}?${deItem(o.item)}`).then((r) => (o.guardado(r) ? r : null)));
  return j;
}

/* O lote de uma aba: Todos ou Os que faltam, com a barra e o Parar. L: { rota, ato (o começo dos data-act e dos data-slot), andando,
   liga(), listas (os lugares das listas), pinta(), fez(resumo) → a frase, parou, ov (o que o servidor tem), job, timer, feitos } */
export function pesqLote(o) { return { ov: null, job: null, timer: null, feitos: -1, ...o }; }  // função: há arquivo que a chama já ao carregar
export async function leLote(L) {
  if (!L.liga()) return;
  try { L.ov = await API.get(`${L.rota}/todos`); }
  catch (e) { naoCarregou(e, ...L.listas); return; }
  L.pinta();
  if (L.ov.job && !L.job) { L.job = L.ov.job.id; segueLote(L); } // uma busca andando: acompanha
  else if (!L.job) pintaLote(L, null);
}
export function pintaLote(L, st) {
  const andando = !!(st && st.stage === "busy");
  for (const b of $$(`#view [data-act="${L.ato}-faltam"], #view [data-act="${L.ato}-todos"]`)) b.disabled = andando;
  for (const s of $$(`#view [data-slot="${L.ato}-job"]`)) desenhar(andando ? loteAndando(st, L.andando, `${L.ato}-cancel`) : st && st.stage === "error" ? html`<p class="formerr njob">${st.msg}</p>` : "", s);
}
export function largaLote(L) { L.job = null; clearTimeout(L.timer); }
export async function comecaLote(L, itens) {
  try { L.job = (await API.post(`${L.rota}/lote`, itens ? { itens } : {})).id; L.feitos = -1; pintaLote(L, { stage: "busy", msg: "Começando…" }); segueLote(L); }
  catch (e) { fail(e); }
}
async function segueLote(L) {
  clearTimeout(L.timer);
  if (!L.job) return;
  let st;
  try { st = await API.get(`${L.rota}/${L.job}`); }
  catch (e) { L.job = null; pintaLote(L, { stage: "error", msg: e.message }); return; }
  if (st.stage === "busy") {
    pintaLote(L, st);
    if (!$(`#view [data-slot="${L.ato}-job"]`)) { L.job = null; return; } // saiu da aba: segue no servidor
    const f = (st.progress || {}).feitos;
    if (f !== L.feitos) { L.feitos = f; if (f > 0) API.get(`${L.rota}/todos`).then((r) => { L.ov = { ...r, job: null }; L.pinta(); }).catch(() => {}); } // o que já foi feito aparece na lista
    L.timer = setTimeout(() => segueLote(L), 1500);
    return;
  }
  API.del(`${L.rota}/${L.job}`).catch(() => {});
  L.job = null;
  const sm = st.summary || {};
  if (st.stage === "done") toast(L.fez(sm, sm.erros ? `; ${plural(sm.erros, "não deu", "não deram")}` : ""));
  await leLote(L);
  if (st.stage === "error") pintaLote(L, st);
}
export async function paraLote(L) {
  if (!L.job) return;
  const j = L.job;
  largaLote(L);
  await API.del(`${L.rota}/${j}`).catch(() => {});
  toast(L.parou);
  leLote(L);
}

/* As listas das abas: uma linha por equipamento. O mesmo em vários cômodos (ou no plural) fica junto, com o nome mais curto; abre
   o que tem o resultado mais novo */
export function gruposPesq(lista, ov) {
  const res = (ov && ov.itens) || {}, grp = (ov && ov.grupos) || {}, by = new Map();
  for (const it of lista) {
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
export const daPesq = (ov) => gruposPesq(D.pat.filter((x) => x.id in ((ov && ov.itens) || {})), ov);
export const porNome = (a, b) => a.it.name.localeCompare(b.it.name, "pt-BR"), feitosAntes = (a, b) => Number(!a.r) - Number(!b.r) || porNome(a, b);
const ondeFicam = (items) => { const rooms = [...new Set(items.map((x) => x.room))]; return rooms.length > 1 ? plural(rooms.length, "cômodo", "cômodos") : (D.roomById.get(rooms[0])?.name || ""); };
export const linhaPesq = ({ ato, id, nome, sub, busca, pill = "", nova = false }) => html`<li data-busca="${busca}"><button type="button" class="nrow${nova ? " tem-nova" : ""}" data-act="${ato}" data-id="${id}">
        <span class="nb"><b>${nome}</b><span class="nm">${sub}</span></span>${pill}${ic("chev", "sm")}</button></li>`;
export const linhaItem = (ato, g, st, pill, nova) => linhaPesq({ ato, id: g.open.id, nome: g.it.name, sub: `${ondeFicam(g.items)} · ${st}`, busca: buscaDe(g.items), pill, nova });
export const listaPesq = (linhas, vazia) => (linhas.length ? html`<ul class="nlist" data-resultados>${linhas}</ul>` : html`<p class="muted">${vazia}</p>`);
