/* A ficha do item: as tarefas no ResolvIA. */
import { API, naoVeio } from "../api/server.js";
import { calendario, diaMais } from "../components/calendar.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { dlgT, oti } from "../components/item-row.js";
import { toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { sheet } from "../core/router.js";
import { S, dataCurta, diaLocal, isCons } from "../core/state.js";
import { $, LS, cursorNo, ic, int } from "../helpers/format.js";
import { alturaDentro } from "../shared/frame-size.js";
import { desenhar, emTexto, html, live, nothing, pedacos, travar } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { loadAnotacoes } from "./item-notes.js";
import { consertosHtml } from "./item-repairs.js";
import { PRAZOS, PRAZO_IC } from "./item-shopping.js";

// -- Tarefas no ResolvIA (com Usar equipamentos ligado lá): as abertas ligadas ao item e a Nova tarefa, que entra numa
// lista do Home Assistant e fica ligada ao item (e ao cômodo) no ResolvIA. O servidor faz as duas coisas.
export const TAREFAS = { id: null, st: null }; // st: {lista: [...]} | {erro} | null (carregando)
const prazoCurto = (d) => { const x = diaLocal(d); if (!x) return ""; const h = new Date(); h.setHours(0, 0, 0, 0);
  const n = Math.round((x - h) / 864e5); return n === 0 ? "hoje" : n === 1 ? "amanhã" : n < 0 ? `atrasada desde ${dataCurta(d).slice(0, 5)}` : `até ${dataCurta(d).slice(0, 5)}`; };
export function tarefasHtml(it) {
  const st = TAREFAS.id === it.id ? TAREFAS.st : null;
  if (!st) return html`<p class="muted">Carregando…</p>`;
  if (st.erro) return naoVeio(st.erro, { 'data-act': 'de-novo', 'data-de': 'tarefas' });
  if (!st.lista.length) return html`<p class="muted">Nenhuma tarefa aberta.</p>`;
  // O ✓ à esquerda conclui; o toque no nome abre a janela da tarefa no próprio ResolvIA: uma manutenção ou rotina do CronologIA (o cal e o
  // ev) abre o Editar de lá, também sem a tela do ResolvIA
  return html`<ul class="tlist">${st.lista.map((t, k) => { const abre = podeAbrir(t); const dentro = html`<span class="ttx"><b>${t.tarefa}</b><span>${t.nome_lista}${t.prazo ? ` · ${emTexto(prazoCurto(t.prazo))}` : ""}${t.iguais > 1 ? ` · ${int(t.iguais)} iguais na lista` : ""}</span></span>`; return html`<li class="trow"><button type="button" class="tchk" data-act="tarefa-concluir" data-id="${it.id}" data-k="${k}" aria-label="Concluir: ${t.tarefa}" title="Concluir">${ic("check")}</button>${abre ? html`<button type="button" class="tabre" data-act="tarefa-abrir" data-id="${it.id}" data-k="${k}">${dentro}${ic("chev")}</button>` : html`<div class="tabre">${dentro}</div>`}</li>`; })}</ul>`;
}
const daCronologia = (t) => !!(t && t.cal && t.ev && S.cronologiaTela);
export const podeAbrir = (t) => !!S.resolviaTela || daCronologia(t);
/** O ✓ de uma tarefa: some na hora, o servidor marca no Home Assistant e a lista vem de novo. */
export async function concluirTarefa(it, k) {
  const st = TAREFAS.id === it.id ? TAREFAS.st : null;
  const t = st && st.lista ? st.lista[k] : null;
  if (!t) return;
  st.lista = st.lista.filter((x) => x !== t);
  paintTarefas(it);
  try {
    await API.post("api/resolvia/concluir", { item: it.id, lista: t.lista, uid: t.uid || "", tarefa: t.tarefa });
    toast(`Tarefa concluída: ${t.tarefa}`);
  } catch (e) { toast(e.message); }
  loadTarefas(it, true);
}
export const consertoOn = (it) => !isCons(it.room) && it.cat !== "imoveis"; // Um consumível não se conserta, e um imóvel não se troca
function paintTarefas(it) {
  const el = sheet && sheet.itemId === it.id ? $('[data-slot="tarefas-lista"]', sheet.dlg) : null;
  if (el) desenhar(tarefasHtml(it), el);
  const con = sheet && sheet.itemId === it.id ? $('[data-slot="item-consertos"]', sheet.dlg) : null;
  if (con) desenhar(consertosHtml(it), con);
}
export function loadTarefas(it, again = false) {
  if (TAREFAS.id === it.id && TAREFAS.st && !again) { paintTarefas(it); return; }
  Object.assign(TAREFAS, { id: it.id, st: again ? TAREFAS.st : null });
  paintTarefas(it);
  API.get(`api/resolvia/tarefas?item=${encodeURIComponent(it.id)}`)
    .then((r) => { if (TAREFAS.id === it.id) { TAREFAS.st = { lista: r.tarefas || [], consertos: r.consertos || [] }; paintTarefas(it); } })
    .catch((e) => { if (TAREFAS.id === it.id) { TAREFAS.st = { erro: e }; paintTarefas(it); } });
}
/* A Nova tarefa é a janela Novo item do próprio ResolvIA, num quadro (iframe) da mesma origem:
   <tela>/?novo=item&janela=1&equipamento=<id> (o contrato do Adicionar pelo CorrerIA, ResolvIA, que já abre com este item escolhido).
   Ela avisa pronto, salvo e fechou; o X dela, o Voltar, o Esc e o toque fora daqui mandam o fechar (com uma mudança, ela pergunta se
   salva). Sem a tela, ou sem o pronto em 10 s, a janela daqui (openTarefaNova). */
/* Com a tarefa (t), a janela dela no ResolvIA: <tela>/?novo=item&janela=1&editar=<uid ou nome>&lista=<todo.x>; o salvo vem depois de
   mudar, resolver ou apagar, e a lista daqui vem de novo. */
export function openNovoResolvia(it, t = null) {
  const url = t ? `${S.resolviaTela}/?novo=item&janela=1&editar=${encodeURIComponent(t.uid || t.tarefa)}&lista=${encodeURIComponent(t.lista)}`
    : `${S.resolviaTela}/?novo=item&janela=1&equipamento=${encodeURIComponent(it.id)}`;
  janelaDoApp({
    url, app: "ResolvIA", rotulo: t ? "Tarefa no ResolvIA" : "Nova tarefa no ResolvIA",
    fim: (salvo, nome) => {
      if (!salvo) return;
      toast(t ? `Tarefa salva no ResolvIA: ${nome || t.tarefa}` : nome ? `Tarefa criada no ResolvIA: ${nome}` : "Tarefa criada no ResolvIA");
      loadTarefas(it, true);
    },
    semResposta: () => { if (t) toast("O ResolvIA não abriu. Tente de novo."); else openTarefaNova(it); },
  });
}
/* A manutenção ou a rotina que o CronologIA leva ao ResolvIA abre o Editar dela, num quadro da mesma origem:
   <tela>/?editar=<cal>|<ev>&janela=1. O evento que ela não acha (fechou com o erro) ou sem o pronto em 10 s: a janela da tarefa no
   ResolvIA, ou o aviso. */
export function abrirTarefa(it, t) {
  if (!daCronologia(t)) { openNovoResolvia(it, t); return; }
  const noResolvia = () => { if (S.resolviaTela) openNovoResolvia(it, t); else toast("O CronologIA não abriu. Tente de novo."); };
  janelaDoApp({
    url: `${S.cronologiaTela}/?editar=${encodeURIComponent(`${t.cal}|${t.ev}`)}&janela=1`,
    app: "CronologIA", rotulo: "Tarefa no CronologIA",
    fim: (salvo, nome, erro) => {
      if (erro) { noResolvia(); return; }
      if (!salvo) return;
      toast(`Salvo no CronologIA: ${nome || t.tarefa}`);
      loadTarefas(it, true);
    },
    semResposta: noResolvia,
  });
}
/* A janela Nova folha do próprio MemorIA, num quadro da mesma origem: <tela>/?novo=folha&janela=1&equipamento=<id>&nome=<nome> (MemorIA:
   a folha vai para o bloco ligado ao item; sem nenhum, ele cria antes o bloco com o nome do item, ligado a ele). Salva ou fechada, a
   lista daqui vem de novo (um bloco novo pode ter ficado mesmo sem a folha). */
export function openNovaFolha(it) {
  janelaDoApp({
    url: `${S.memoriaTela}/?novo=folha&janela=1&equipamento=${encodeURIComponent(it.id)}&nome=${encodeURIComponent(it.name)}`,
    app: "MemorIA", rotulo: "Nova folha no MemorIA",
    fim: (salvo, nome) => { if (salvo) toast(nome ? `Folha criada no MemorIA: ${nome}` : "Folha criada no MemorIA"); loadAnotacoes(it); },
    semResposta: () => toast("O MemorIA não abriu. Tente de novo."),
  });
}
/* a janela de cadastro de outro app da família num quadro (o contrato do Adicionar pelo CorrerIA): ela avisa pronto, salvo
   e fechou; o X dela, o Voltar, o Esc e o toque fora daqui mandam o fechar (com uma mudança, ela pergunta se salva). Sem
   o pronto em 10 s, o semResposta. */
function janelaDoApp({ url, app, rotulo, fim: aoFim, semResposta }) {
  const est = { pronto: false, fim: false };
  let entry = null, mede = null;
  const fim = (salvo, nome, erro = "", depois = () => {}) => {
    if (est.fim) return;
    est.fim = true;
    // O que vem depois (a janela do ResolvIA quando o CronologIA não acha o evento) só depois de esta sair do histórico: aberta antes, o Voltar
    // desta fechava a nova
    finalizeThen(entry, () => { aoFim(salvo, nome, erro); depois(); });
  };
  entry = openDialog({
    cls: "modal rv-quadro", label: rotulo,
    html: html`<div class="rv-espera" aria-hidden="true">${ic("hourglass")}<span>Abrindo o ${app}…</span></div><iframe title="${rotulo}" src="${url}"></iframe>`,
    // fechar por aqui é pedir à janela do outro app (ela fecha e avisa); antes do pronto, fecha direto
    guard: () => { if (!est.pronto || est.fim) return true; quadro.contentWindow.postMessage({ novo: "fechar" }, location.origin); return false; },
    onClose: () => { est.fim = true; window.removeEventListener("message", ouvir); clearTimeout(tempo); clearInterval(mede); },
  });
  const quadro = $("iframe", entry.dlg);
  const medir = () => { const h = alturaDentro(quadro); if (h > 0) entry.dlg.style.height = `${h}px`; };
  const ouvir = (e) => {
    if (e.source !== quadro.contentWindow || e.origin !== location.origin || !e.data || typeof e.data.novo !== "string") return;
    if (e.data.novo === "pronto") {
      est.pronto = true;
      entry.dlg.classList.add("pronto");
      try { quadro.focus(); } catch { /* ok */ }
      medir();
      clearInterval(mede);
      mede = setInterval(medir, 250); // o que muda lá dentro (um campo que abre) muda a altura daqui
    }
    else if (e.data.novo === "salvo") fim(true, typeof e.data.nome === "string" ? e.data.nome.slice(0, 120) : "");
    // O fechou com o erro (o CronologIA não achou o evento) vai junto
    else if (e.data.novo === "fechou") fim(false, "", typeof e.data.erro === "string" ? e.data.erro.slice(0, 40) : "");
  };
  window.addEventListener("message", ouvir);
  const tempo = setTimeout(() => {
    if (!est.pronto) fim(false, "", "", semResposta); // a janela daqui também só depois: aberta antes, fechava na hora
  }, 10000);
}
export function openTarefaNova(it) {
  const entry = openDialog({
    cls: "modal narrow", label: "Nova tarefa no ResolvIA",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("checks", `Nova tarefa`)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-tn><div class="form">
          <p class="muted" style="margin:0">${it.name}</p>
          <div class="field"><label for="tn-nome">${oti("edit")}Tarefa</label><textarea id="tn-nome" class="input grow" rows="1" name="tarefa" aria-required="true" maxlength="255" placeholder="Ex.: Trocar o filtro" autocomplete="off"></textarea></div>
          <div class="field dobravel"><span class="lbl" id="tn-l-lista">${oti("checks")}Lista</span>
            <div class="chips grid" role="radiogroup" aria-labelledby="tn-l-lista" data-slot="tn-listas"><p class="muted">Carregando…</p></div></div>
          <div class="field dobravel" data-tn-prazo hidden><span class="lbl" id="tn-l-prazo">${oti("calendar")}Prazo</span>
            <div class="chips grid" role="radiogroup" aria-labelledby="tn-l-prazo">${PRAZOS.map(([v, t], k) => html`<label class="chip" ?data-outra=${v === "outra"}><input type="radio" name="prazo" value="${v}" .checked=${live(k === 0)}>${v === "outra" ? html`${ic("calendar", "sm")}<span data-outra-l>${t}</span>` : html`${ic(PRAZO_IC[v] || "calendar", "sm")}<span>${t}</span>`}</label>`)}</div>
            <div data-tn-cal hidden></div>
</div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button type="button" class="btn outro" data-outro disabled>${ic("plus")}Adicionar e abrir outro</button><button class="btn primary" data-ok disabled>${ic("plus")}Adicionar</button></div></div>`,
  });
  // O Adicionar e abrir outro também aqui
  const form = $("[data-tn]", entry.dlg), err = $("[data-err]", entry.dlg), ok = $("[data-ok]", entry.dlg), outroBt = $("[data-outro]", entry.dlg);
  // as listas como no Nova tarefa do ResolvIA: todas à vista, cada uma com a cor de lá; o prazo só numa lista que aceita
  // prazo, com Controlar prazos ligado lá (o servidor já diz isso em "prazo")
  let listas = [];
  const slot = $('[data-slot="tn-listas"]', entry.dlg);
  const escolhida = () => (form.querySelector('input[name="lista"]:checked') || {}).value || "";
  const prazoOk = () => { const l = listas.find((x) => x.id === escolhida()); $("[data-tn-prazo]", entry.dlg).hidden = !(l && l.prazo); };  // sem o «Guardado no ResolvIA»
  API.get("api/resolvia/listas").then((r) => {
    listas = r.listas || [];
    if (!listas.length) { err.hidden = false; err.textContent = "Nenhuma lista do ResolvIA aceita tarefa nova."; desenhar(nothing, slot); return; }
    const last = listas.some((l) => l.id === LS.get("resolviaLista", "")) ? LS.get("resolviaLista", "") : listas[0].id;
    desenhar(pedacos(listas.map((l) => html`<label class="chip lchip" style=${l.cor ? `--c:${emTexto(l.cor)}` : nothing}><input type="radio" name="lista" value="${l.id}" .checked=${live(l.id === last)}><span class="dot"></span><span>${l.nome}</span></label>`)), slot);
    ok.disabled = false; outroBt.disabled = false; prazoOk();
  }).catch((e) => { err.hidden = false; err.textContent = e.message; desenhar(nothing, slot); });
  slot.addEventListener("change", prazoOk);
  // Outra data: o mês abre embaixo; escolhido o dia, ele fica no botão e o mês fecha (tocar de novo reabre)
  const cal = calendario($("[data-tn-cal]", entry.dlg), { aoEscolher: (d) => { $("[data-outra-l]", entry.dlg).textContent = dataCurta(d); err.hidden = true; } });
  $("[data-tn-prazo] .chips", entry.dlg).addEventListener("change", (e) => { if (e.target.name === "prazo") { if (e.target.value === "outra") cal.abrir(); else cal.fechar(); } err.hidden = true; });
  $("[data-outra]", entry.dlg).addEventListener("click", (e) => { if (e.target.matches("input") && e.target.checked && !cal.aberto && cal.valor) cal.abrir(); });
  form.tarefa.addEventListener("input", () => { err.hidden = true; });
  cursorNo(form.tarefa);
  // o outro adiciona e deixa a janela aberta, limpa, com a mesma lista e o mesmo prazo
  const go = async (outro = false) => {
    const tarefa = form.tarefa.value.trim();
    if (!tarefa) { err.hidden = false; err.textContent = "Dê um nome à tarefa."; recusar(form.tarefa); return; }
    if (ok.disabled) return;
    const pv = (form.querySelector('input[name="prazo"]:checked') || {}).value || "";
    const lista = escolhida(), l = listas.find((x) => x.id === lista);
    const comPrazo = pv !== "" && l && l.prazo;
    if (comPrazo && pv === "outra" && !cal.valor) { err.hidden = false; err.textContent = "Escolha a data."; cal.abrir(); return; }
    travar(ok); travar(outroBt);
    try {
      const r = await API.post("api/resolvia/tarefa", { item: it.id, lista, tarefa, prazo: comPrazo ? (pv === "outra" ? cal.valor : diaMais(+pv)) : "" });
      LS.set("resolviaLista", lista);
      // Com o ResolvIA fechado, o item (e o prazo que ele guarda) vai quando ele voltar
      const depois = r.ligada === false ? `. O ResolvIA não respondeu: a ligação com o item ${r.prazo_depois ? "e o prazo vão" : "vai"} depois.` : "";
      const msg = (r.ja_existia ? `${r.tarefa} já estava em ${r.nome_lista}${depois ? "" : ": agora ligada a este item também"}` : `Tarefa criada em ${r.nome_lista}`) + depois;
      if (outro) {
        form.tarefa.value = ""; err.hidden = true; ok.disabled = false; outroBt.disabled = false;
        loadTarefas(it, true);
        toast(r.ja_existia || depois ? msg : "Adicionado. Pode adicionar o próximo.");
        return;
      }
      finalizeThen(entry, () => { toast(msg); loadTarefas(it, true); });
    } catch (e) { err.hidden = false; err.textContent = e.message; ok.disabled = false; outroBt.disabled = false; }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  form.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches("input[type=text], input:not([type])") && !e.isComposing) { e.preventDefault(); go(); } });
  entry.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry, { force: true }); if (e.target.closest("[data-ok]")) go(); if (e.target.closest("[data-outro]")) go(true); });
}
