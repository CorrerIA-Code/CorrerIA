/* Conferir um cômodo. */
import { API, loadData } from "../api/server.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { dlgT, itemRow, sectionIcon } from "../components/item-row.js";
import { searchField } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { refreshAll, renderView } from "../core/render.js";
import { base, hashOf } from "../core/router.js";
import { D, S, shortDate, setRev, zonesOn } from "../core/state.js";
import { $, $$, LS, ic, int, plural } from "../helpers/format.js";
import { classes, draw, html, live, renderInto, travar } from "../shared/lit.js";
import { foldGroups, groupMarkup } from "./goods.js";
import { emptyMark } from "./home.js";
import { viewRoom } from "./room.js";
import { joinE } from "./settings-news.js";

// -- Conferir um cômodo (#/c/<id>/conferir): em cada item, Está aqui ou Não achei, e o mesmo toque tira. A marca pinta na hora e vai para o
// servidor (o room_check.py, em room.conf), para parar aqui e continuar noutro aparelho. Terminada, ficam o dia e, para cada um que não
// achou, o que fazer com o item. CONF, por cômodo: marcas (as que faltam mandar), indo (as que estão indo; um pedido por vez) e nova (o
// Conferir de novo: o fim da conferência que estava na tela; se outra pessoa já começou a nova, vale a dela)
const CONF = {};
const confItems = (id) => (D.byRoom.get(id) || []).filter((it) => !it.lentTo); // o emprestado está com outra pessoa
function confOf(id) { // o estado do room_check.py, já com as marcas que faltam mandar
  const f = CONF[id] || {}, r = (D.roomById.get(id) || {}).conf || {}, c = f.nova && f.nova === r.fim ? {} : r, its = confItems(id);
  const m = new Map([...(c.aqui || []).map((i) => [i, "aqui"]), ...(c.nao || []).map((i) => [i, "nao"]), ...Object.entries({ ...f.indo, ...f.marcas })]);
  const no = its.filter((it) => m.get(it.id) === "nao");
  return { fim: c.fim || "", ultima: c.fim || c.antes || "", n: c.n || 0, its, nao: no, feitos: no.length + its.filter((it) => m.get(it.id) === "aqui").length, marca: (iid) => m.get(iid) || "" };
}
// no alto do cômodo: «Conferindo: 12 de 30» ou «Conferido em 25/12/2026»
export function confWhen(id) {
  const e = confOf(id);
  if (!e.fim && e.feitos) return html`<span>Conferindo: <b>${int(e.feitos)}</b> de ${int(e.its.length)}</span>`;
  return e.ultima ? html`<span>Conferido em <b>${shortDate(e.ultima)}</b></span>` : "";
}
const confBar = (e) => html`<b>${int(e.feitos)}</b> de ${int(e.its.length)}`;
export function viewCheck(id) {
  if (!D.roomById.has(id)) return viewRoom(id); // o Cômodo não encontrado
  const e = confOf(id), isLent = (D.byRoom.get(id) || []).filter((it) => it.lentTo);
  if (e.fim) return confEnd(id, e);
  if (!e.its.length) {
    return html`<div class="mscreen conferir"><div class="empty">${emptyMark()}<h2>Nenhum item para conferir</h2>${isLent.length ? html`<p>Os emprestados ficam de fora.</p>` : ""}
        <div class="acts"><a class="btn" href="${hashOf({ name: "room", id })}">${ic("rooms")}Ver o cômodo</a></div></div></div>`;
  }
  const row = (it) => itemRow(it, { mode: "room", pe: html`<div class="pick-grid" role="group" aria-label="${it.name}">${[["aqui", "check", "Está aqui"], ["nao", "close", "Não achei"]].map(([v, iconName, name]) => {
    const on = e.marca(it.id) === v;
    return html`<button type="button" class="pk" ${classes({ on })} data-act="conf-marca" data-id="${it.id}" data-v="${v}" aria-pressed=${live(String(on))}>${ic(iconName, "sm")}${name}</button>`;
  })}</div>` });
  const group = (k, name, iconName, its) => groupMarkup("conferir-fechados", `${id}:${k}`, name, iconName,
    html`<span data-slot="conf-g" .textContent=${live(`${int(its.filter((it) => e.marca(it.id)).length)} de ${int(its.length)}`)}></span>`, html`<ul class="ilist">${its.map(row)}</ul>`);
  // quem anda pelo cômodo vai de zona em zona: com as zonas ligadas, um grupo para cada uma
  const zone = (it) => it.zone || "Sem zona", zoneList = zonesOn() ? [...new Set(e.its.map(zone))] : [];
  return html`<div class="mscreen conferir">
      <p class="muted">Dá para parar e continuar depois.</p>
      ${e.its.length > 6 ? searchField("conf", "Procurar neste cômodo", foldGroups(".mscreen.conferir")) : ""}
      ${zoneList.length ? zoneList.map((z) => group(`z:${z}`, z, "pin", e.its.filter((it) => zone(it) === z))) : group("todos", "Itens", "grid", e.its)}
      ${isLent.length ? groupMarkup("conferir-fechados", `${id}:emp`, "Emprestados", "user", plural(isLent.length, "item", "itens"), html`<ul class="ilist">${isLent.map((it) => itemRow(it, { mode: "room" }))}</ul>`) : ""}
      <div class="selbar confirm-footer"><p class="confirm-n" role="status" data-slot="conf-n" ${renderInto(confBar(e))}></p><button type="button" class="btn primary" data-act="conf-terminar">${ic("check")}Terminar</button></div>
    </div>`;
}
// terminada: o dia, quantos estavam aqui e os que não achou, cada um com o que fazer
function confEnd(id, e) {
  const bt = (it, act, iconName, name) => html`<button type="button" class="btn${act === "item-apagar" ? " danger" : ""}" data-act="${act}" data-id="${it.id}">${ic(iconName)}${name}</button>`;
  const row = (it) => itemRow(it, { mode: "room", pe: html`<div class="confirm-acts" role="group" aria-label="${it.name}">${bt(it, "conf-achei", "achei", "Achei")}${bt(it, "item-move", "move", "Mudar de lugar")}${bt(it, "venda-vendido", "check", "Vendido")}${bt(it, "item-apagar", "trash", "Apagar")}</div>` });
  return html`<div class="mscreen conferir">
      <section class="panel" id="conf-fim"><h2>${sectionIcon("conferir")}Conferido em ${shortDate(e.fim)}</h2>
        <p class="lead">${!e.n ? "Nenhum item estava aqui." : e.n === 1 ? "1 item estava aqui." : `${e.nao.length ? "" : "Os "}${int(e.n)} itens estavam aqui.`}</p>
        <div class="sec-action"><button type="button" class="btn" data-act="conf-nova">${ic("refresh")}Conferir de novo</button></div></section>
      ${e.nao.length ? groupMarkup("conferir-fechados", `${id}:nao`, "Não achei", "close", plural(e.nao.length, "item", "itens"), html`<ul class="ilist">${e.nao.map(row)}</ul>`) : ""}
    </div>`;
}
// as marcas e as contas no lugar, sem desenhar a lista de novo: a linha tocada não sai de baixo do dedo
function confRender(id) {
  const e = confOf(id);
  for (const b of $$('#view [data-act="conf-marca"]')) {
    const on = e.marca(b.dataset.id) === b.dataset.v;
    b.classList.toggle("on", on); b.setAttribute("aria-pressed", String(on));
  }
  for (const z of $$("#view .conferir .zone")) { const n = $('[data-slot="conf-g"]', z); if (n) n.textContent = `${int($$(".pk.on", z).length)} de ${int($$(".confirm-li", z).length)}`; }
  const n = $('#view [data-slot="conf-n"]');
  if (n) draw(confBar(e), n);
}
const confQueue = (id) => (CONF[id] ||= { marcas: {}, indo: null, nova: false, vez: Promise.resolve() });
// o que falta mandar fica também no aparelho: recarregar a tela sem conexão não perde a marca, que vai quando o app abre de novo
const confStores = () => LS.set("conferir-fila", Object.fromEntries(Object.entries(CONF)
  .map(([id, f]) => [id, { em: f.em, nova: f.nova, marcas: { ...f.indo, ...f.marcas } }]).filter(([, f]) => Object.keys(f.marcas).length)));
export function confReturn() {
  const staleItems = [];
  for (const [id, f] of Object.entries(LS.get("conferir-fila", {}))) {
    const r = D.roomById.get(id);
    if (CONF[id] || !r) continue;
    if (!(Date.now() - f.em < 864e5)) { staleItems.push(r.name); continue; } // Com mais de um dia, mudaria uma conferência que já terminou
    Object.assign(confQueue(id), f);
    confSend(id);
  }
  if (!staleItems.length) return;
  confStores();
  toast(`As marcas feitas sem conexão em ${joinE(staleItems)} têm mais de um dia e não entraram. Confira de novo.`, { error: true, ms: 9000 });
}
export function confMark(id, iid, v) {
  const f = confQueue(id);
  f.marcas[iid] = confOf(id).marca(iid) === v ? "" : v;
  f.em = Date.now();
  confStores();
  confRender(id);
  confSend(id);
}
// um pedido por vez, com tudo o que foi marcado até ali; mais: o terminar
const confSend = (id, more = null) => { const f = confQueue(id); return (f.vez = f.vez.then(() => confSends(id, f, more))); };
async function confSends(id, f, more) {
  const gap = f.marcas, has = Object.keys(gap).length > 0;
  if (!has && !more) return;
  f.marcas = {}; f.indo = gap;
  try {
    const res = await API.post(`api/rooms/${encodeURIComponent(id)}/conferir`, { ...(f.nova ? { de_novo: f.nova } : {}), ...(has ? { marcas: gap } : {}), ...more });
    Object.assign(f, { indo: null, nova: false, avisou: false });
    confStores();
    confArrived(id, res);
    if (base.name !== "room" || base.id !== id) return;
    if (base.conferir && !res.room.conf.fim) { confRender(id); return; }
    renderView(false);
    if (base.conferir) window.scrollTo(0, 0); // terminou, aqui ou noutro aparelho
  } catch (e) {
    f.indo = null;
    if (e.semRede || e.status === 401 || e.status === 403 || e.status >= 500) { // as marcas ficam na tela e vão quando ele voltar
      f.marcas = { ...gap, ...f.marcas };
      clearTimeout(f.espera);
      if (has) f.espera = setTimeout(() => confSend(id), e.semRede ? 5000 : 20000);
      if (more) fail(e); else if (f.avisou !== e.message) { f.avisou = e.message; toast(`${e.curto || e.message} As marcas vão sozinhas quando voltar.`, { error: true, ms: 7000 }); } // cada motivo, uma vez
      return;
    }
    f.nova = false; confStores();
    fail(e);
    try { await loadData(); refreshAll(); } catch { /* o checkRev tenta de novo */ }
  }
}
function confArrived(id, res) {
  const r = D.roomById.get(id);
  if (r) r.conf = res.room.conf;
  if (res.rev <= S.rev + 1) setRev(res.rev); // mais que isso, outro aparelho gravou no meio: o checkRev traz o resto
}
export async function confFinish(id, b) {
  const e = confOf(id), missing = e.its.length - e.feitos, rest = missing ? await confRest(missing) : "";
  if (missing && !rest) return; // fechou a janela: continua conferindo
  travar(b);
  await confSend(id, { terminar: true, resto: rest });
  b.disabled = false;
}
// na hora de terminar, o que vale para os que ficaram sem marca: "aqui", "nao" ou "" (fechou a janela)
function confRest(n) {
  return new Promise((resolve) => {
    let r = "";
    const entry = openDialog({
      cls: "modal narrow", label: "Terminar a conferência",
      html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("conferir", "Terminar a conferência")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
          <div class="dlg-b"><p class="muted dlg-intro">${n === 1 ? "1 item ficou sem marca. Está aqui?" : `${int(n)} itens ficaram sem marca. Estão aqui?`}</p></div>
          <div class="dlg-f"><button type="button" class="btn" data-r="nao">${ic("close")}Não achei</button><button type="button" class="btn primary" data-r="aqui">${ic("check")}${n === 1 ? "Está aqui" : "Estão aqui"}</button></div></div>`,
      onClose: () => resolve(r),
    });
    entry.dlg.addEventListener("click", (e) => {
      const b = e.target.closest("[data-r], [data-x]");
      if (b) { r = b.dataset.r || ""; requestClose(entry, { force: true }); }
    });
  });
}
export async function confFound(it) { // depois de terminada, a marca vai direto; com o Desfazer
  const writes = async (v) => { confArrived(it.room, await API.post(`api/rooms/${encodeURIComponent(it.room)}/conferir`, { marcas: { [it.id]: v } })); refreshAll(); };
  try {
    await writes("aqui");
    toast(`${it.name}: está aqui`, { action: "Desfazer", onAction: () => writes("nao").catch(fail) });
  } catch (e) { fail(e); }
}
export function confNew(id) { // a nova só começa na primeira marca: quem sai sem marcar nada fica com a de antes
  confQueue(id).nova = ((D.roomById.get(id) || {}).conf || {}).fim || false;
  LS.set("conferir-fechados", LS.get("conferir-fechados", []).filter((k) => !k.startsWith(`${id}:`))); // os grupos começam abertos
  renderView(false);
  window.scrollTo(0, 0);
}
export const confLeaves = () => { for (const [id, f] of Object.entries(CONF)) if (f.nova && !f.indo && !Object.keys(f.marcas).length && !(base.conferir && base.id === id)) f.nova = false; };
