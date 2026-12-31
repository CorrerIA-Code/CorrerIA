/* Configurações › Opções. */
import { API, didNotLoad } from "../api/server.js";
import { oti, sectionIcon } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { CAT, CATS, CAT_YEARS, applyCats, isUsualCat } from "../core/constants.js";
import { renderView } from "../core/render.js";
import { S, assetsOn, consOn, derive, houseNumber, warOn, itemsOn, partsOn, setRev, kindsOn, zonesOn } from "../core/state.js";
import { $, PREVIEW, ic, norm, plural } from "../helpers/format.js";
import { manages } from "../shared/home-assistant.js";
import { draw, html, nothing, renderInto, valorVivo } from "../shared/lit.js";
import { searchOn } from "./item-research.js";
import { switchHtml } from "./settings-integrations.js";
import { eachHtml, timeHtml, moreNewsOptions, whoGets } from "./settings-news.js";
import { NAME } from "../shared/text-sizes.js";

export function moreOptions() {
  return html`${moreNewsOptions()}
    <section class="panel" id="p-tipos">
      <h2>${sectionIcon("package")}Inventário</h2>
      <ul class="opts">${[["itens-on", "itens-h", "package", "Usar itens da casa", "Os cômodos e o que há em cada um.", itemsOn()],
      ["bens-on", "bens-h", "car", "Usar bens", "Casa, terreno, carro: o que fica fora de casa.", assetsOn()],
      ["cons-on", "cons-h", "drop", "Usar consumíveis", "Sabão, café, pilhas: o que se gasta.", consOn()]]
      // o único ligado fica preso: pelo menos um tipo
      .map(([k, h, i, t, d, on]) => { const so = on && kindsOn() === 1; return html`<li><div class="ot"><b id="${h}">${oti(i)}${t}</b><span>${so ? "Pelo menos um fica ligado." : d}</span></div>
        <div class="oa">${switchHtml(k, on, h, so)}</div></li>${k === "cons-on" && on && itemsOn() ? html`<li class="sub"><div class="sub-box"><ul class="opts"><li>
          <div class="ot"><b id="consumables-by-room-h">${oti("rooms")}Consumíveis por cômodo</b><span>Cada consumível diz em que cômodo é usado.</span></div>
          <div class="oa">${switchHtml("consc-on", S.settings.cons_comodo === true, "consumables-by-room-h")}</div></li></ul></div></li>` : ""}`; })}</ul>
    </section>
    ${itemsOn() ? html`<section class="panel" id="p-zones">
      <h2>${sectionIcon("pin")}Zonas</h2>
      <ul class="opts"><li><div class="ot"><b id="zones-h">${oti("pin")}Usar zonas</b><span>Divide cada cômodo em partes, como Estante ou Rack da TV.</span></div>
        <div class="oa">${switchHtml("zones-on", zonesOn(), "zones-h")}</div></li></ul>
    </section>` : ""}
    ${itemsOn() || assetsOn() ? html`${warrantyPanel()}
    ${itemsOn() ? valuablePanel() : ""}
    ${lifePanel()}
    <section class="panel" id="p-anexos">
      <h2>${sectionIcon("clip")}Anexos</h2>
      <ul class="opts"><li><div class="ot"><b id="attachment-h">${oti("clip")}Usar anexos</b><span>Cada item ou bem guarda a nota fiscal, a garantia, o manual ou os documentos, em PDF ou foto.</span></div>
        <div class="oa">${switchHtml("anx-on", S.settings.anexos === true, "attachment-h")}</div></li></ul>
    </section>` : ""}
    ${itemsOn() ? html`<section class="panel" id="p-pecas">
      <h2>${sectionIcon("swap")}O que ele usa</h2>
      <ul class="opts"><li><div class="ot"><b id="parts-h">${oti("swap")}Guardar as peças de cada item</b><span>O filtro, o refil ou o saco de cada aparelho, com o código e de quanto em quanto tempo se troca.${partsOn() && !searchOn() ? " Para procurar na internet, ligue o Manual e recall em Integrações." : ""}</span></div>
        <div class="oa">${switchHtml("pecas-on", partsOn(), "parts-h")}</div></li></ul>
    </section>` : ""}
    ${nfceIgnorePanel()}
    ${accessPanel()}
    ${moreShortcut()}`;
}
// embaixo do Controlar garantia, o aviso no celular (desligado de início), com o Horário, o Quem recebe e o Testar no meu celular dos
// outros avisos; não depende da IA
export const warNoticeOn = (which = "garantia_aviso") => (itemsOn() || assetsOn()) && warOn() && S.settings[which] === true;
function warrantyPanel() {
  const on = warOn(), notice = warNoticeOn(), dev = warNoticeOn("devolver_aviso"), time = S.settings.garantia_hora || "10:00";
  return html`<section class="panel" id="p-garantia">
      <h2>${sectionIcon("calendar")}Garantia</h2>
      <ul class="opts"><li><div class="ot"><b id="warranty-h">${oti("calendar")}Controlar garantia</b><span>Cada item ou bem guarda até quando vale a garantia e, se veio pela internet, até quando dá para devolver.</span></div>
        <div class="oa">${switchHtml("gar-on", on, "warranty-h")}</div></li>
      ${on ? html`<li><div class="ot"><b id="warranty-notice-h">${oti("send")}Avisar a garantia que vence</b><span>Uma mensagem no celular, ${plural(houseNumber("garantia_dias"), "dia", "dias")} antes.</span></div>
        <div class="oa">${switchHtml("gar-aviso", notice, "warranty-notice-h")}</div></li>
      <li class=${notice || dev ? 'has-sub' : nothing}><div class="ot"><b id="return-notice-h">${oti("package")}Avisar o prazo de devolver</b><span>Uma mensagem no celular, ${plural(houseNumber("devolver_dias"), "dia", "dias")} antes.</span></div>
        <div class="oa">${switchHtml("dev-aviso", dev, "return-notice-h")}</div></li>` : ""}
      ${notice || dev ? html`<li class="sub"><div class="sub-box notice-when">${notice ? eachHtml("warranty-days") : ""}${dev ? eachHtml("return-days") : ""}${timeHtml("gar-hora", time)}
          <div class="notice-who" data-slot="gar-quem" ${renderInto(whoGets("garantia"))}></div></div></li>` : ""}
      ${on ? html`<li class="sub"><div class="sub-box">${eachHtml("warranty-window")}</div></li>` : ""}</ul>
    </section>`;
}
// De quanto em diante um item entra nos Valiosos sem foto (os Gráficos, o PDF e o CorrerIA)
const valuablePanel = () => html`<section class="panel" id="p-valiosos">
      <h2>${sectionIcon("wallet")}Itens valiosos</h2>
      <p class="lead">O gráfico <b>Valiosos sem foto</b> mostra os que ainda precisam de uma.</p>
      ${eachHtml("valuable-from")}
    </section>`;
// Quantos anos dura cada tipo, para o Consertar ou trocar: os que têm um número de sempre e as categorias criadas na casa. O número que a casa muda
// fica na categoria (o anos do store_categories.py), e vai com ela no Exportar e no backup
const lifeTypes = () => CATS.filter(([id]) => (S.vida[id] || !isUsualCat(id)) && (id === "veiculos" ? assetsOn() : itemsOn()));
function lifePanel() {
  const types = lifeTypes();
  return types.length ? html`<section class="panel" id="p-vida">
      <h2>${sectionIcon("clock")}Quanto dura cada tipo</h2>
      <p class="lead">O <b>Consertar ou trocar?</b> usa esses anos para saber se um item já está velho.</p>
      <div class="ai-fields lifespan-fields">${types.map(([id, name]) => { const own = CAT_YEARS[id], usual = S.vida[id] || 0, n = own || usual; return html`<div class="field"><label for="lifespan-${id}">${name}</label>
        <div class="sale-price-other"><input id="lifespan-${id}" class="input" type="text" inputmode="numeric" maxlength="3" autocomplete="off" enterkeyhint="done" data-input="vida-${id}" data-id="${id}" placeholder="Sem número" .value=${valorVivo(n ? String(n) : "")}><span>${n === 1 ? "ano" : "anos"}</span></div>
        ${own && usual && own !== usual ? html`<button type="button" class="btn lifespan-back" data-act="vida-volta" data-v="${id}">${ic("refresh", "sm")}Voltar ao número de sempre</button>` : ""}</div>`; })}</div>
    </section>` : "";
}
// vazio: o número de sempre
export async function saveLife(id, value) {
  const years = Number(String(value).replace(/\D/g, "")) || null, usual = S.vida[id] || 0, name = CAT[id] || "";
  try {
    const res = await API.put(`api/cats/${encodeURIComponent(id)}`, { anos: years === usual ? null : years });
    setRev(res.rev); applyCats(res.cats, res.consCats || null); derive();
    const now = years || usual;
    toast(now ? `${name}: ${plural(now, "ano", "anos")}` : `${name}: sem número`);
  } catch (er) { fail(er); }
  renderView(false);
}
// A lista do Nunca controlar; ao ler a nota, o que casa vem desmarcado (o servidor confere: nfce.ignorado)
export const isNcm = (r) => /^\d{2,8}$/.test(r), isEan = (r) => /^\d{12,14}$/.test(r);
// Os 8 números do NCM aparecem com os pontos, como na nota; guardado, só os números
export const ncmTxt = (r) => String(r).replace(/^(\d{4})(\d\d)(\d\d)$/, "$1.$2.$3");
function nfceIgnorePanel() {
  const l = S.settings.nfce_ignorar || [];
  return html`<section class="panel" id="p-nfce">
      <h2>${sectionIcon("receipt")}Nota fiscal</h2>
      <p class="lead">O que você nunca vai controlar, como alface ou pão, vem desmarcado ao ler a nota. Escreva um pedaço do nome, o NCM ou o código de barras do produto.</p>
      <div class="nfce-ign-add"><input id="nfce-ign-in" class="input" type="text" maxlength="${NAME}" autocomplete="off" enterkeyhint="done" placeholder="Nome, NCM ou código de barras" aria-label="Nome, NCM ou código de barras para nunca controlar" .value=${valorVivo("")}>
        <button type="button" class="btn" data-act="nfce-ign-add">${ic("plus", "sm")}Adicionar</button></div>
      ${l.length ? html`<ul class="nfce-ign-l" aria-label="Nunca controlar">${l.map((r, i) => html`<li><span class="nfce-ign-t">${ic(isNcm(r) || isEan(r) ? "receipt" : "tag", "sm")}<span>${ncmTxt(r)}${isNcm(r) ? html` <small class="muted">NCM</small>` : isEan(r) ? html` <small class="muted">código de barras</small>` : ""}</span></span>
        <button type="button" class="btn ghost icon" data-act="nfce-ign-x" data-v="${i}" aria-label="${`Tirar ${ncmTxt(r)}`}" title="Tirar">${ic("close", "sm")}</button></li>`)}</ul>` : html`<p class="muted nfce-ign-empty">Nada na lista.</p>`}
    </section>`;
}
export async function nfceIgnore(itemList, msg) {
  const before = S.settings.nfce_ignorar, takes = !/Adicionado/.test(msg);
  S.settings.nfce_ignorar = itemList; // Já na tela: o segundo Tirar, antes da resposta do primeiro, punha de volta o que ele tirou
  if (takes) renderView(false);
  try {
    const out = await API.put("api/settings", { nfce_ignorar: itemList });
    if (S.settings.nfce_ignorar === itemList) S.settings.nfce_ignorar = (out && out.nfce_ignorar) || itemList;
    renderView(false);
    toast(msg);
    const i = $("#nfce-ign-in");
    if (i && !takes) i.focus();
  } catch (er) {
    if (S.settings.nfce_ignorar === itemList) { S.settings.nfce_ignorar = before; if (takes) renderView(false); }
    fail(er);
  }
}
export function nfceIgnoreAdd() {
  const i = $("#nfce-ign-in"), t = String((i && i.value) || "").replace(/\s+/g, " ").trim();
  if (!t) { if (i) i.focus(); return; }
  const l = S.settings.nfce_ignorar || [], so = t.replace(/[\s.]/g, "");
  if (l.some((r) => norm(r) === norm(so) || norm(r) === norm(t))) { toast("Já está na lista."); return; }
  nfceIgnore([...l, t], `Adicionado: ${/^\d+$/.test(so) ? ncmTxt(so) : t}`);
}
// Os logins do Home Assistant que abrem o InventarIA. Só quem administra vê e muda; quem administra entra sempre. O servidor confere cada pedido (o
// access_control.py).
export let ACCESS = null;
const accessPanel = () => (manages() && !PREVIEW && !(ACCESS && !ACCESS.administra) ? html`<section class="panel" id="p-acesso">
      <h2>${sectionIcon("lock")}Quem abre este módulo</h2>
      <div data-slot="acesso" ${renderInto(accessBody())}></div>
    </section>` : "");
function accessBody() {
  const A = ACCESS;
  if (!A) return html`<p class="help">Procurando os logins da casa…</p>`;
  return html`<div class="seg grouping-seg" role="group" aria-label="Quem abre este módulo" style="--n:2">${[[true, "Todos da casa", "users"], [false, "Só alguns", "user"]].map(([k, v, i]) => html`<button type="button" data-act="acesso-todos" data-v="${k ? 1 : ""}" aria-pressed="${A.todos === k}">${ic(i, "sm")}<span>${v}</span></button>`)}</div>
      ${A.todos ? "" : html`<div class="sub-box access-who"><div class="field"><span class="lbl" id="access-l">${oti("users")}Quem pode abrir</span>
        <div class="who" role="group" aria-labelledby="access-l">${A.logins.map((u) => html`<button type="button" class="who-p${u.pode ? " on" : ""}" data-act="acesso-quem" data-id="${u.id}" aria-pressed="${u.pode}" ?disabled=${u.admin}>${ic(u.admin ? "lock" : "user", "sm")}<b>${u.nome}</b></button>`)}</div>
        <p class="help">Quem administra sempre abre. Os outros veem só um aviso, sem nenhum dado.</p></div></div>`}`;
}
function renderAccess() {
  const el = $('#view [data-slot="acesso"]');
  if (el && ACCESS && !ACCESS.administra) el.closest(".panel").remove();
  else if (el) draw(accessBody(), el);
}
export function loadAccess() {
  if (!ACCESS && $('#view [data-slot="acesso"]')) API.get("api/acesso").then((r) => { ACCESS = r; renderAccess(); }, (e) => didNotLoad(e, "acesso"));
}
let accessQueue = Promise.resolve(), accessTurn = 0, accessGoing = 0, accessSaved = null; // o que o servidor confirmou por último
// A escolha aparece no toque, e o toque seguinte parte dela; os pedidos vão um de cada vez, na ordem (como no shared/web/parts/access.js)
export function changeAccess(body, msg, undoes = true) {
  const A = ACCESS, before = { todos: A.todos, quem: A.logins.filter((u) => u.pode && !u.admin).map((u) => u.id) }, d = { ...before, ...body }, mine = ++accessTurn;
  if (!accessGoing++) accessSaved = A;
  ACCESS = { ...A, todos: d.todos, logins: A.logins.map((u) => ({ ...u, pode: u.admin || d.quem.includes(u.id) })) };
  renderAccess();
  const arrived = (r) => { if (r) accessSaved = r; accessGoing--; if (mine === accessTurn) { ACCESS = accessSaved; renderAccess(); } };
  accessQueue = accessQueue.then(() => API.post("api/acesso", body)).then(
    (r) => { arrived(r); toast(msg, undoes ? { action: "Desfazer", onAction: () => changeAccess(before, "Desfeito", false) } : {}); },
    (e) => { arrived(null); toast(e.message, { error: true }); });
}
// Atalho no celular (igual em todos os apps da família): o caminho do app no Home Assistant, para um ícone na tela inicial
// que abre o app direto (Atalho fixado do app do Home Assistant no Android). Fora do Home Assistant, não aparece.
function moreShortcut() {
  if (!S.atalho) return "";
  return html`<section class="panel" id="p-atalho">
      <h2>${sectionIcon("phone")}Atalho no celular</h2>
      <p class="lead">Um ícone na tela inicial do celular que abre o InventarIA direto.</p>
      <ol class="steps"><li>No app do Home Assistant: <b>Configurações › Aplicativo complementar › Gerenciar atalhos</b>.</li><li>Em <b>Atalho fixado</b>, escolha o tipo <b>Painel</b> e cole o <b>Caminho</b> abaixo.</li></ol>
      <div class="field shortcut-f"><label for="shortcut-c">${oti("phone")}Caminho</label><div class="copy-row"><input id="shortcut-c" class="input" readonly value="${S.atalho}">
        <button type="button" class="btn" data-act="copy-field" data-target="shortcut-c">${ic("copy")}Copiar</button></div></div>
    </section>`;
}
