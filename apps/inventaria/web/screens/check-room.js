/* Conferir um cômodo. */
import { API, loadData } from "../api/server.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { dlgT, itemRow, secIc } from "../components/item-row.js";
import { campoBusca } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { refreshAll, renderView } from "../core/render.js";
import { base, hashOf } from "../core/router.js";
import { D, S, dataCurta, setRev, zonesOn } from "../core/state.js";
import { $, $$, LS, ic, int, plural } from "../helpers/format.js";
import { classes, desenhar, html, live, renderInto, travar } from "../shared/lit.js";
import { dobrarGrupos, grupoHtml } from "./goods.js";
import { emptyMark } from "./home.js";
import { viewRoom } from "./room.js";
import { joinE } from "./settings-news.js";

// -- Conferir um cômodo (#/c/<id>/conferir): em cada item, Está aqui ou Não achei, e o mesmo toque tira. A marca pinta na hora e vai para o
// servidor (o conferencia.py, em room.conf), para parar aqui e continuar noutro aparelho. Terminada, ficam o dia e, para cada um que não
// achou, o que fazer com o item. CONF, por cômodo: marcas (as que faltam mandar), indo (as que estão indo; um pedido por vez) e nova (o
// Conferir de novo: o fim da conferência que estava na tela; se outra pessoa já começou a nova, vale a dela)
const CONF = {};
const confItens = (id) => (D.byRoom.get(id) || []).filter((it) => !it.lentTo); // o emprestado está com outra pessoa
function confDe(id) { // o estado do conferencia.py, já com as marcas que faltam mandar
  const f = CONF[id] || {}, r = (D.roomById.get(id) || {}).conf || {}, c = f.nova && f.nova === r.fim ? {} : r, its = confItens(id);
  const m = new Map([...(c.aqui || []).map((i) => [i, "aqui"]), ...(c.nao || []).map((i) => [i, "nao"]), ...Object.entries({ ...f.indo, ...f.marcas })]);
  const nao = its.filter((it) => m.get(it.id) === "nao");
  return { fim: c.fim || "", ultima: c.fim || c.antes || "", n: c.n || 0, its, nao, feitos: nao.length + its.filter((it) => m.get(it.id) === "aqui").length, marca: (iid) => m.get(iid) || "" };
}
// no alto do cômodo: «Conferindo: 12 de 30» ou «Conferido em 25/12/2026»
export function confQuando(id) {
  const e = confDe(id);
  if (!e.fim && e.feitos) return html`<span>Conferindo: <b>${int(e.feitos)}</b> de ${int(e.its.length)}</span>`;
  return e.ultima ? html`<span>Conferido em <b>${dataCurta(e.ultima)}</b></span>` : "";
}
const confBarra = (e) => html`<b>${int(e.feitos)}</b> de ${int(e.its.length)}`;
export function viewConferir(id) {
  if (!D.roomById.has(id)) return viewRoom(id); // o Cômodo não encontrado
  const e = confDe(id), emp = (D.byRoom.get(id) || []).filter((it) => it.lentTo);
  if (e.fim) return confFim(id, e);
  if (!e.its.length) {
    return html`<div class="mscreen conferir"><div class="empty">${emptyMark()}<h2>Nenhum item para conferir</h2>${emp.length ? html`<p>Os emprestados ficam de fora.</p>` : ""}
        <div class="acts"><a class="btn" href="${hashOf({ name: "room", id })}">${ic("rooms")}Ver o cômodo</a></div></div></div>`;
  }
  const linha = (it) => itemRow(it, { mode: "room", pe: html`<div class="pick-grid" role="group" aria-label="${it.name}">${[["aqui", "check", "Está aqui"], ["nao", "close", "Não achei"]].map(([v, icone, nome]) => {
    const on = e.marca(it.id) === v;
    return html`<button type="button" class="pk" ${classes({ on })} data-act="conf-marca" data-id="${it.id}" data-v="${v}" aria-pressed=${live(String(on))}>${ic(icone, "sm")}${nome}</button>`;
  })}</div>` });
  const grupo = (k, nome, icone, its) => grupoHtml("conferir-fechados", `${id}:${k}`, nome, icone,
    html`<span data-slot="conf-g" .textContent=${live(`${int(its.filter((it) => e.marca(it.id)).length)} de ${int(its.length)}`)}></span>`, html`<ul class="ilist">${its.map(linha)}</ul>`);
  // quem anda pelo cômodo vai de zona em zona: com as zonas ligadas, um grupo para cada uma
  const zona = (it) => it.zone || "Sem zona", zonas = zonesOn() ? [...new Set(e.its.map(zona))] : [];
  return html`<div class="mscreen conferir">
      <p class="muted">Dá para parar e continuar depois.</p>
      ${e.its.length > 6 ? campoBusca("conf", "Procurar neste cômodo", dobrarGrupos(".mscreen.conferir")) : ""}
      ${zonas.length ? zonas.map((z) => grupo(`z:${z}`, z, "pin", e.its.filter((it) => zona(it) === z))) : grupo("todos", "Itens", "grid", e.its)}
      ${emp.length ? grupoHtml("conferir-fechados", `${id}:emp`, "Emprestados", "user", plural(emp.length, "item", "itens"), html`<ul class="ilist">${emp.map((it) => itemRow(it, { mode: "room" }))}</ul>`) : ""}
      <div class="selbar conf-pe"><p class="conf-n" role="status" data-slot="conf-n" ${renderInto(confBarra(e))}></p><button type="button" class="btn primary" data-act="conf-terminar">${ic("check")}Terminar</button></div>
    </div>`;
}
// terminada: o dia, quantos estavam aqui e os que não achou, cada um com o que fazer
function confFim(id, e) {
  const bt = (it, act, icone, nome) => html`<button type="button" class="btn${act === "item-apagar" ? " danger" : ""}" data-act="${act}" data-id="${it.id}">${ic(icone)}${nome}</button>`;
  const linha = (it) => itemRow(it, { mode: "room", pe: html`<div class="conf-acts" role="group" aria-label="${it.name}">${bt(it, "conf-achei", "achei", "Achei")}${bt(it, "item-move", "move", "Mudar de lugar")}${bt(it, "venda-vendido", "check", "Vendido")}${bt(it, "item-apagar", "trash", "Apagar")}</div>` });
  return html`<div class="mscreen conferir">
      <section class="panel" id="conf-fim"><h2>${secIc("conferir")}Conferido em ${dataCurta(e.fim)}</h2>
        <p class="lead">${!e.n ? "Nenhum item estava aqui." : e.n === 1 ? "1 item estava aqui." : `${e.nao.length ? "" : "Os "}${int(e.n)} itens estavam aqui.`}</p>
        <div class="sec-acao"><button type="button" class="btn" data-act="conf-nova">${ic("refresh")}Conferir de novo</button></div></section>
      ${e.nao.length ? grupoHtml("conferir-fechados", `${id}:nao`, "Não achei", "close", plural(e.nao.length, "item", "itens"), html`<ul class="ilist">${e.nao.map(linha)}</ul>`) : ""}
    </div>`;
}
// as marcas e as contas no lugar, sem desenhar a lista de novo: a linha tocada não sai de baixo do dedo
function confPinta(id) {
  const e = confDe(id);
  for (const b of $$('#view [data-act="conf-marca"]')) {
    const on = e.marca(b.dataset.id) === b.dataset.v;
    b.classList.toggle("on", on); b.setAttribute("aria-pressed", String(on));
  }
  for (const z of $$("#view .conferir .zone")) { const n = $('[data-slot="conf-g"]', z); if (n) n.textContent = `${int($$(".pk.on", z).length)} de ${int($$(".conf-li", z).length)}`; }
  const n = $('#view [data-slot="conf-n"]');
  if (n) desenhar(confBarra(e), n);
}
const confFila = (id) => (CONF[id] ||= { marcas: {}, indo: null, nova: false, vez: Promise.resolve() });
// o que falta mandar fica também no aparelho: recarregar a tela sem conexão não perde a marca, que vai quando o app abre de novo
const confGuarda = () => LS.set("conferir-fila", Object.fromEntries(Object.entries(CONF)
  .map(([id, f]) => [id, { em: f.em, nova: f.nova, marcas: { ...f.indo, ...f.marcas } }]).filter(([, f]) => Object.keys(f.marcas).length)));
export function confVolta() {
  const velhas = [];
  for (const [id, f] of Object.entries(LS.get("conferir-fila", {}))) {
    const r = D.roomById.get(id);
    if (CONF[id] || !r) continue;
    if (!(Date.now() - f.em < 864e5)) { velhas.push(r.name); continue; } // Com mais de um dia, mudaria uma conferência que já terminou
    Object.assign(confFila(id), f);
    confManda(id);
  }
  if (!velhas.length) return;
  confGuarda();
  toast(`As marcas feitas sem conexão em ${joinE(velhas)} têm mais de um dia e não entraram. Confira de novo.`, { error: true, ms: 9000 });
}
export function confMarca(id, iid, v) {
  const f = confFila(id);
  f.marcas[iid] = confDe(id).marca(iid) === v ? "" : v;
  f.em = Date.now();
  confGuarda();
  confPinta(id);
  confManda(id);
}
// um pedido por vez, com tudo o que foi marcado até ali; mais: o terminar
const confManda = (id, mais = null) => { const f = confFila(id); return (f.vez = f.vez.then(() => confEnvia(id, f, mais))); };
async function confEnvia(id, f, mais) {
  const vao = f.marcas, tem = Object.keys(vao).length > 0;
  if (!tem && !mais) return;
  f.marcas = {}; f.indo = vao;
  try {
    const res = await API.post(`api/rooms/${encodeURIComponent(id)}/conferir`, { ...(f.nova ? { de_novo: f.nova } : {}), ...(tem ? { marcas: vao } : {}), ...mais });
    Object.assign(f, { indo: null, nova: false, avisou: false });
    confGuarda();
    confChegou(id, res);
    if (base.name !== "room" || base.id !== id) return;
    if (base.conferir && !res.room.conf.fim) { confPinta(id); return; }
    renderView(false);
    if (base.conferir) window.scrollTo(0, 0); // terminou, aqui ou noutro aparelho
  } catch (e) {
    f.indo = null;
    if (e.semRede || e.status === 401 || e.status === 403 || e.status >= 500) { // as marcas ficam na tela e vão quando ele voltar
      f.marcas = { ...vao, ...f.marcas };
      clearTimeout(f.espera);
      if (tem) f.espera = setTimeout(() => confManda(id), e.semRede ? 5000 : 20000);
      if (mais) fail(e); else if (f.avisou !== e.message) { f.avisou = e.message; toast(`${e.curto || e.message} As marcas vão sozinhas quando voltar.`, { error: true, ms: 7000 }); } // cada motivo, uma vez
      return;
    }
    f.nova = false; confGuarda();
    fail(e);
    try { await loadData(); refreshAll(); } catch { /* o checkRev tenta de novo */ }
  }
}
function confChegou(id, res) {
  const r = D.roomById.get(id);
  if (r) r.conf = res.room.conf;
  if (res.rev <= S.rev + 1) setRev(res.rev); // mais que isso, outro aparelho gravou no meio: o checkRev traz o resto
}
export async function confTerminar(id, b) {
  const e = confDe(id), falta = e.its.length - e.feitos, resto = falta ? await confResto(falta) : "";
  if (falta && !resto) return; // fechou a janela: continua conferindo
  travar(b);
  await confManda(id, { terminar: true, resto });
  b.disabled = false;
}
// na hora de terminar, o que vale para os que ficaram sem marca: "aqui", "nao" ou "" (fechou a janela)
function confResto(n) {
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
export async function confAchei(it) { // depois de terminada, a marca vai direto; com o Desfazer
  const grava = async (v) => { confChegou(it.room, await API.post(`api/rooms/${encodeURIComponent(it.room)}/conferir`, { marcas: { [it.id]: v } })); refreshAll(); };
  try {
    await grava("aqui");
    toast(`${it.name}: está aqui`, { action: "Desfazer", onAction: () => grava("nao").catch(fail) });
  } catch (e) { fail(e); }
}
export function confNova(id) { // a nova só começa na primeira marca: quem sai sem marcar nada fica com a de antes
  confFila(id).nova = ((D.roomById.get(id) || {}).conf || {}).fim || false;
  LS.set("conferir-fechados", LS.get("conferir-fechados", []).filter((k) => !k.startsWith(`${id}:`))); // os grupos começam abertos
  renderView(false);
  window.scrollTo(0, 0);
}
export const confSai = () => { for (const [id, f] of Object.entries(CONF)) if (f.nova && !f.indo && !Object.keys(f.marcas).length && !(base.conferir && base.id === id)) f.nova = false; };
