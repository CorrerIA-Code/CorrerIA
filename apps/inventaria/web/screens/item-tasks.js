/* A ficha do item: as tarefas no ResolvIA. */
import { API, didNotCome } from "../api/server.js";
import { calendarCal, dayPlus } from "../components/calendar.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { dlgT, oti } from "../components/item-row.js";
import { toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { sheet } from "../core/router.js";
import { S, shortDate, localDay, isCons } from "../core/state.js";
import { $, LS, cursorNo, ic, int } from "../helpers/format.js";
import { visibleHeight } from "../shared/frame-height.js";
import { draw, asText, html, live, nothing, chunks, travar } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { loadNotes } from "./item-notes.js";
import { repairsHtml } from "./item-repairs.js";
import { DUE_DATES, DUE_DATE_IC } from "./item-shopping.js";

// -- Tarefas no ResolvIA (com Usar equipamentos ligado lá): as abertas ligadas ao item e a Nova tarefa, que entra numa
// lista do Home Assistant e fica ligada ao item (e ao cômodo) no ResolvIA. O servidor faz as duas coisas.
export const TASKS = { id: null, st: null }; // st: {lista: [...]} | {erro} | null (carregando)
const shortDueDate = (d) => { const x = localDay(d); if (!x) return ""; const h = new Date(); h.setHours(0, 0, 0, 0);
  const n = Math.round((x - h) / 864e5); return n === 0 ? "hoje" : n === 1 ? "amanhã" : n < 0 ? `atrasada desde ${shortDate(d).slice(0, 5)}` : `até ${shortDate(d).slice(0, 5)}`; };
export function tasksHtml(it) {
  const st = TASKS.id === it.id ? TASKS.st : null;
  if (!st) return html`<p class="muted">Carregando…</p>`;
  if (st.erro) return didNotCome(st.erro, { 'data-act': 'de-novo', 'data-de': 'tarefas' });
  if (!st.lista.length) return html`<p class="muted">Nenhuma tarefa aberta.</p>`;
  // O ✓ à esquerda conclui; o toque no nome abre a janela da tarefa no próprio ResolvIA: uma manutenção ou rotina do CronologIA (o cal e o
  // ev) abre o Editar de lá, também sem a tela do ResolvIA
  return html`<ul class="tlist">${st.lista.map((t, k) => { const opens = canOpen(t); const inside = html`<span class="ttx"><b>${t.tarefa}</b><span>${t.nome_lista}${t.prazo ? ` · ${asText(shortDueDate(t.prazo))}` : ""}${t.iguais > 1 ? ` · ${int(t.iguais)} iguais na lista` : ""}</span></span>`; return html`<li class="trow"><button type="button" class="tchk" data-act="tarefa-concluir" data-id="${it.id}" data-k="${k}" aria-label="Concluir: ${t.tarefa}" title="Concluir">${ic("check")}</button>${opens ? html`<button type="button" class="tabre" data-act="tarefa-abrir" data-id="${it.id}" data-k="${k}">${inside}${ic("chev")}</button>` : html`<div class="tabre">${inside}</div>`}</li>`; })}</ul>`;
}
const fromCronologia = (t) => !!(t && t.cal && t.ev && S.cronologiaTela);
export const canOpen = (t) => !!S.resolviaTela || fromCronologia(t);
/** O ✓ de uma tarefa: some na hora, o servidor marca no Home Assistant e a lista vem de novo. */
export async function completeTask(it, k) {
  const st = TASKS.id === it.id ? TASKS.st : null;
  const t = st && st.lista ? st.lista[k] : null;
  if (!t) return;
  st.lista = st.lista.filter((x) => x !== t);
  paintTasks(it);
  try {
    await API.post("api/resolvia/concluir", { item: it.id, lista: t.lista, uid: t.uid || "", tarefa: t.tarefa });
    toast(`Tarefa concluída: ${t.tarefa}`);
  } catch (e) { toast(e.message); }
  loadTasks(it, true);
}
export const repairOn = (it) => !isCons(it.room) && it.cat !== "imoveis"; // Um consumível não se conserta, e um imóvel não se troca
function paintTasks(it) {
  const el = sheet && sheet.itemId === it.id ? $('[data-slot="tarefas-lista"]', sheet.dlg) : null;
  if (el) draw(tasksHtml(it), el);
  const con = sheet && sheet.itemId === it.id ? $('[data-slot="item-consertos"]', sheet.dlg) : null;
  if (con) draw(repairsHtml(it), con);
}
export function loadTasks(it, again = false) {
  if (TASKS.id === it.id && TASKS.st && !again) { paintTasks(it); return; }
  Object.assign(TASKS, { id: it.id, st: again ? TASKS.st : null });
  paintTasks(it);
  API.get(`api/resolvia/tarefas?item=${encodeURIComponent(it.id)}`)
    .then((r) => { if (TASKS.id === it.id) { TASKS.st = { lista: r.tarefas || [], consertos: r.consertos || [] }; paintTasks(it); } })
    .catch((e) => { if (TASKS.id === it.id) { TASKS.st = { erro: e }; paintTasks(it); } });
}
/* A Nova tarefa é a janela Novo item do próprio ResolvIA, num quadro (iframe) da mesma origem:
   <tela>/?novo=item&janela=1&equipamento=<id> (o contrato do Adicionar pelo CorrerIA, ResolvIA, que já abre com este item escolhido).
   Ela avisa pronto, salvo e fechou; o X dela, o Voltar, o Esc e o toque fora daqui mandam o fechar (com uma mudança, ela pergunta se
   salva). Sem a tela, ou sem o pronto em 10 s, a janela daqui (openNewTask). */
/* Com a tarefa (t), a janela dela no ResolvIA: <tela>/?novo=item&janela=1&editar=<uid ou nome>&lista=<todo.x>; o salvo vem depois de
   mudar, resolver ou apagar, e a lista daqui vem de novo. */
export function openNewResolvia(it, t = null) {
  const url = t ? `${S.resolviaTela}/?novo=item&janela=1&editar=${encodeURIComponent(t.uid || t.tarefa)}&lista=${encodeURIComponent(t.lista)}`
    : `${S.resolviaTela}/?novo=item&janela=1&equipamento=${encodeURIComponent(it.id)}`;
  appDialog({
    url, app: "ResolvIA", rotulo: t ? "Tarefa no ResolvIA" : "Nova tarefa no ResolvIA",
    fim: (wasSaved, name) => {
      if (!wasSaved) return;
      toast(t ? `Tarefa salva no ResolvIA: ${name || t.tarefa}` : name ? `Tarefa criada no ResolvIA: ${name}` : "Tarefa criada no ResolvIA");
      loadTasks(it, true);
    },
    semResposta: () => { if (t) toast("O ResolvIA não abriu. Tente de novo."); else openNewTask(it); },
  });
}
/* A manutenção ou a rotina que o CronologIA leva ao ResolvIA abre o Editar dela, num quadro da mesma origem:
   <tela>/?editar=<cal>|<ev>&janela=1. O evento que ela não acha (fechou com o erro) ou sem o pronto em 10 s: a janela da tarefa no
   ResolvIA, ou o aviso. */
export function openTask(it, t) {
  if (!fromCronologia(t)) { openNewResolvia(it, t); return; }
  const inResolvia = () => { if (S.resolviaTela) openNewResolvia(it, t); else toast("O CronologIA não abriu. Tente de novo."); };
  appDialog({
    url: `${S.cronologiaTela}/?editar=${encodeURIComponent(`${t.cal}|${t.ev}`)}&janela=1`,
    app: "CronologIA", rotulo: "Tarefa no CronologIA",
    fim: (wasSaved, name, error) => {
      if (error) { inResolvia(); return; }
      if (!wasSaved) return;
      toast(`Salvo no CronologIA: ${name || t.tarefa}`);
      loadTasks(it, true);
    },
    semResposta: inResolvia,
  });
}
/* A janela Nova folha do próprio MemorIA, num quadro da mesma origem: <tela>/?novo=folha&janela=1&equipamento=<id>&nome=<nome> (MemorIA:
   a folha vai para o bloco ligado ao item; sem nenhum, ele cria antes o bloco com o nome do item, ligado a ele). Salva ou fechada, a
   lista daqui vem de novo (um bloco novo pode ter ficado mesmo sem a folha). */
export function openNewSheet(it) {
  appDialog({
    url: `${S.memoriaTela}/?novo=folha&janela=1&equipamento=${encodeURIComponent(it.id)}&nome=${encodeURIComponent(it.name)}`,
    app: "MemorIA", rotulo: "Nova folha no MemorIA",
    fim: (wasSaved, name) => { if (wasSaved) toast(name ? `Folha criada no MemorIA: ${name}` : "Folha criada no MemorIA"); loadNotes(it); },
    semResposta: () => toast("O MemorIA não abriu. Tente de novo."),
  });
}
/* a janela de cadastro de outro app da família num quadro (o contrato do Adicionar pelo CorrerIA): ela avisa pronto, salvo
   e fechou; o X dela, o Voltar, o Esc e o toque fora daqui mandam o fechar (com uma mudança, ela pergunta se salva). Sem
   o pronto em 10 s, o semResposta. */
function appDialog({ url, app, rotulo: label, fim: onEnd, semResposta: noResponse }) {
  const est = { pronto: false, fim: false };
  let entry = null, measures = null;
  const end = (wasSaved, name, error = "", after = () => {}) => {
    if (est.fim) return;
    est.fim = true;
    // O que vem depois (a janela do ResolvIA quando o CronologIA não acha o evento) só depois de esta sair do histórico: aberta antes, o Voltar
    // desta fechava a nova
    finalizeThen(entry, () => { onEnd(wasSaved, name, error); after(); });
  };
  entry = openDialog({
    cls: "modal rv-board", label: label,
    html: html`<div class="rv-waiting" aria-hidden="true">${ic("hourglass")}<span>Abrindo o ${app}…</span></div><iframe title="${label}" src="${url}"></iframe>`,
    // fechar por aqui é pedir à janela do outro app (ela fecha e avisa); antes do pronto, fecha direto
    guard: () => { if (!est.pronto || est.fim) return true; board.contentWindow.postMessage({ novo: "fechar" }, location.origin); return false; },
    onClose: () => { est.fim = true; window.removeEventListener("message", listen); clearTimeout(duration); clearInterval(measures); },
  });
  const board = $("iframe", entry.dlg);
  const measure = () => { const h = visibleHeight(board); if (h > 0) entry.dlg.style.height = `${h}px`; };
  const listen = (e) => {
    if (e.source !== board.contentWindow || e.origin !== location.origin || !e.data || typeof e.data.novo !== "string") return;
    if (e.data.novo === "pronto") {
      est.pronto = true;
      entry.dlg.classList.add("ready");
      try { board.focus(); } catch { /* ok */ }
      measure();
      clearInterval(measures);
      measures = setInterval(measure, 250); // o que muda lá dentro (um campo que abre) muda a altura daqui
    }
    else if (e.data.novo === "salvo") end(true, typeof e.data.nome === "string" ? e.data.nome.slice(0, 120) : "");
    // O fechou com o erro (o CronologIA não achou o evento) vai junto
    else if (e.data.novo === "fechou") end(false, "", typeof e.data.erro === "string" ? e.data.erro.slice(0, 40) : "");
  };
  window.addEventListener("message", listen);
  const duration = setTimeout(() => {
    if (!est.pronto) end(false, "", "", noResponse); // a janela daqui também só depois: aberta antes, fechava na hora
  }, 10000);
}
export function openNewTask(it) {
  const entry = openDialog({
    cls: "modal narrow", label: "Nova tarefa no ResolvIA",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("checks", `Nova tarefa`)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-tn><div class="form">
          <p class="muted" style="margin:0">${it.name}</p>
          <div class="field"><label for="tn-nome">${oti("edit")}Tarefa</label><textarea id="tn-nome" class="input grow" rows="1" name="tarefa" aria-required="true" maxlength="255" placeholder="Ex.: Trocar o filtro" autocomplete="off"></textarea></div>
          <div class="field foldable"><span class="lbl" id="tn-l-list">${oti("checks")}Lista</span>
            <div class="chips grid" role="radiogroup" aria-labelledby="tn-l-list" data-slot="tn-listas"><p class="muted">Carregando…</p></div></div>
          <div class="field foldable" data-tn-prazo hidden><span class="lbl" id="tn-l-deadline">${oti("calendar")}Prazo</span>
            <div class="chips grid" role="radiogroup" aria-labelledby="tn-l-deadline">${DUE_DATES.map(([v, t], k) => html`<label class="chip" ?data-other=${v === "outra"}><input type="radio" name="prazo" value="${v}" .checked=${live(k === 0)}>${v === "outra" ? html`${ic("calendar", "sm")}<span data-outra-l>${t}</span>` : html`${ic(DUE_DATE_IC[v] || "calendar", "sm")}<span>${t}</span>`}</label>`)}</div>
            <div data-tn-cal hidden></div>
</div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button type="button" class="btn other" data-outro disabled>${ic("plus")}Adicionar e abrir outro</button><button class="btn primary" data-ok disabled>${ic("plus")}Adicionar</button></div></div>`,
  });
  // O Adicionar e abrir outro também aqui
  const form = $("[data-tn]", entry.dlg), err = $("[data-err]", entry.dlg), ok = $("[data-ok]", entry.dlg), otherBtn = $("[data-outro]", entry.dlg);
  // as listas como no Nova tarefa do ResolvIA: todas à vista, cada uma com a cor de lá; o prazo só numa lista que aceita
  // prazo, com Controlar prazos ligado lá (o servidor já diz isso em "prazo")
  let allLists = [];
  const slot = $('[data-slot="tn-listas"]', entry.dlg);
  const chosen = () => (form.querySelector('input[name="lista"]:checked') || {}).value || "";
  const dueDateOk = () => { const l = allLists.find((x) => x.id === chosen()); $("[data-tn-prazo]", entry.dlg).hidden = !(l && l.prazo); };  // sem o «Guardado no ResolvIA»
  API.get("api/resolvia/listas").then((r) => {
    allLists = r.listas || [];
    if (!allLists.length) { err.hidden = false; err.textContent = "Nenhuma lista do ResolvIA aceita tarefa nova."; draw(nothing, slot); return; }
    const last = allLists.some((l) => l.id === LS.get("resolviaLista", "")) ? LS.get("resolviaLista", "") : allLists[0].id;
    draw(chunks(allLists.map((l) => html`<label class="chip lchip" style=${l.cor ? `--c:${asText(l.cor)}` : nothing}><input type="radio" name="lista" value="${l.id}" .checked=${live(l.id === last)}><span class="dot"></span><span>${l.nome}</span></label>`)), slot);
    ok.disabled = false; otherBtn.disabled = false; dueDateOk();
  }).catch((e) => { err.hidden = false; err.textContent = e.message; draw(nothing, slot); });
  slot.addEventListener("change", dueDateOk);
  // Outra data: o mês abre embaixo; escolhido o dia, ele fica no botão e o mês fecha (tocar de novo reabre)
  const cal = calendarCal($("[data-tn-cal]", entry.dlg), { aoEscolher: (d) => { $("[data-outra-l]", entry.dlg).textContent = shortDate(d); err.hidden = true; } });
  $("[data-tn-prazo] .chips", entry.dlg).addEventListener("change", (e) => { if (e.target.name === "prazo") { if (e.target.value === "outra") cal.abrir(); else cal.fechar(); } err.hidden = true; });
  $("[data-other]", entry.dlg).addEventListener("click", (e) => { if (e.target.matches("input") && e.target.checked && !cal.aberto && cal.valor) cal.abrir(); });
  form.tarefa.addEventListener("input", () => { err.hidden = true; });
  cursorNo(form.tarefa);
  // o outro adiciona e deixa a janela aberta, limpa, com a mesma lista e o mesmo prazo
  const go = async (other = false) => {
    const task = form.tarefa.value.trim();
    if (!task) { err.hidden = false; err.textContent = "Dê um nome à tarefa."; refuse(form.tarefa); return; }
    if (ok.disabled) return;
    const pv = (form.querySelector('input[name="prazo"]:checked') || {}).value || "";
    const itemList = chosen(), l = allLists.find((x) => x.id === itemList);
    const withDueDate = pv !== "" && l && l.prazo;
    if (withDueDate && pv === "outra" && !cal.valor) { err.hidden = false; err.textContent = "Escolha a data."; cal.abrir(); return; }
    travar(ok); travar(otherBtn);
    try {
      const r = await API.post("api/resolvia/tarefa", { item: it.id, lista: itemList, tarefa: task, prazo: withDueDate ? (pv === "outra" ? cal.valor : dayPlus(+pv)) : "" });
      LS.set("resolviaLista", itemList);
      // Com o ResolvIA fechado, o item (e o prazo que ele guarda) vai quando ele voltar
      const after = r.ligada === false ? `. O ResolvIA não respondeu: a ligação com o item ${r.prazo_depois ? "e o prazo vão" : "vai"} depois.` : "";
      const msg = (r.ja_existia ? `${r.tarefa} já estava em ${r.nome_lista}${after ? "" : ": agora ligada a este item também"}` : `Tarefa criada em ${r.nome_lista}`) + after;
      if (other) {
        form.tarefa.value = ""; err.hidden = true; ok.disabled = false; otherBtn.disabled = false;
        loadTasks(it, true);
        toast(r.ja_existia || after ? msg : "Adicionado. Pode adicionar o próximo.");
        return;
      }
      finalizeThen(entry, () => { toast(msg); loadTasks(it, true); });
    } catch (e) { err.hidden = false; err.textContent = e.message; ok.disabled = false; otherBtn.disabled = false; }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  form.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches("input[type=text], input:not([type])") && !e.isComposing) { e.preventDefault(); go(); } });
  entry.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry, { force: true }); if (e.target.closest("[data-ok]")) go(); if (e.target.closest("[data-outro]")) go(true); });
}
