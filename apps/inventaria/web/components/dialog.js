/* As janelas: abrir, fechar, confirmar e perguntar se salva. */
import { $, ic } from "../helpers/format.js";
import { desenhar, emTexto, html } from "../shared/lit.js";
import { JANELA } from "../shared/window-mode.js";
import { alternarCampo, dobrarCampos, iconesCampos, stack, valoresCampos } from "./fields.js";
import { dlgT } from "./item-row.js";
import { SUG, sugClose, sugPick } from "./suggestions.js";
import { showToasts } from "./toast.js";

/** Uma janela «modal» com dois campos ou mais (fora a Conversa, o quadro do ResolvIA e a pergunta de sair). */
function janelaLarga(dlg) {
  return dlg.classList.contains("modal") && !/\b(chat|rv-quadro|sair|curta)\b/.test(dlg.className) && dlg.querySelectorAll(".field").length >= 2;
}

export function openDialog({ cls = "modal", html: marca, routed = false, guard = null, onClose = null, label = "", over = null, backOver = null }) {
  const dlg = document.createElement("dialog");
  dlg.className = cls;
  dlg.setAttribute("closedby", "any");
  if (label) dlg.setAttribute("aria-label", label);
  desenhar(marca, dlg);
  iconesCampos(dlg);
  dobrarCampos(dlg);
  // A janela de adicionar ou de editar (dois campos ou mais) vai até 1280 px no computador; as confirmações, as escolhas curtas, a Conversa e o
  // quadro do ResolvIA ficam com a largura delas
  dlg.classList.toggle("larga", /\blarga\b/.test(cls) || janelaLarga(dlg));  // Ou a janela que já pede (a Nota fiscal)
  dlg.addEventListener("click", (e) => { const l = e.target.closest(".field.dobravel > .lbl"); if (l) { if (l.tagName === "LABEL") e.preventDefault(); alternarCampo(l); } });
  dlg.addEventListener("keydown", (e) => { const l = (e.key === "Enter" || e.key === " ") && e.target.closest(".field.dobravel > .lbl"); if (l) { e.preventDefault(); alternarCampo(l); } });
  // what a closed field shows follows what is chosen or written (also by the AI filling the form)
  let vez = 0;
  const seguir = () => { if (!vez) vez = requestAnimationFrame(() => { vez = 0; valoresCampos(dlg); }); };
  for (const ev of ["click", "input"]) dlg.addEventListener(ev, seguir);
  dlg.addEventListener("change", seguir);
  document.body.append(dlg);
  const entry = { dlg, routed, guard, onClose, over, backOver, closing: false, awaitingPop: false };
  stack.push(entry);
  if (!routed && herdar && history.state && history.state.invModal === stack.length) {
    // A janela que abre no lugar de outra (finalizeTroca) fica com a entrada dela, posta num toque
    herdar = false;
    try { history.replaceState({ invModal: stack.length }, ""); entry.pushed = true; } catch { entry.pushed = false; }
  } else if (!routed) { try { history.pushState({ invModal: stack.length }, ""); entry.pushed = true; } catch { entry.pushed = false; } }
  dlg.addEventListener("cancel", (e) => { if (e.target !== dlg) return; e.preventDefault(); requestClose(entry); });
  dlg.addEventListener("close", () => {
    // fechada pelo navegador (ex.: Esc duas vezes seguidas no Chrome): limpa o que ficou para trás
    if (!stack.includes(entry)) return;
    stack.splice(stack.indexOf(entry), 1);
    const box = $("#toasts");
    if (box && dlg.contains(box)) ((stack.length && stack[stack.length - 1].dlg) || document.body).append(box);
    dlg.remove();
    entry.onClose && entry.onClose();
    if (entry.routed) { entry.onRouteClose && entry.onRouteClose(); }
    else if (entry.pushed && !entry.awaitingPop && history.state && history.state.invModal) { ignorePops++; history.back(); }
  });
  if (!("closedBy" in HTMLDialogElement.prototype)) {
    dlg.addEventListener("pointerdown", (e) => { entry.downOnBackdrop = e.target === dlg; });
    // o toque que começou dentro (selecionar um texto e soltar fora) não fecha: o preventDefault diz ao keyboard-keys.js que já foi visto
    dlg.addEventListener("click", (e) => { if (e.target !== dlg) return; e.preventDefault(); if (entry.downOnBackdrop) requestClose(entry); });
  }
  entry.opener = document.activeElement && document.activeElement !== document.body ? document.activeElement : null; // antes de abrir: depois, o foco já está na janela
  entry.openerKey = openerKey(entry.opener);
  entry.openerSec = entry.opener && entry.opener.closest("#view section[id]")?.id;
  dlg.showModal();
  showToasts(); // os avisos (com o Desfazer) vão para a janela nova, à mão
  return entry;
}
// a janela fecha depois de a tela ser redesenhada: o foco volta para o botão equivalente, não para o começo da página
function openerKey(el) {
  if (!el || !el.dataset || !el.dataset.act) return "";
  const q = (k) => (el.dataset[k] ? `[data-${k}="${CSS.escape(el.dataset[k])}"]` : "");
  return `[data-act="${CSS.escape(el.dataset.act)}"]${q("room")}${q("id")}`;
}
function focusBack(entry) {
  setTimeout(() => {
    if (stack.length) return;
    const a = document.activeElement;
    if (a && a !== document.body && a.isConnected) return;
    const el = (entry.opener && entry.opener.isConnected ? entry.opener : entry.openerKey ? $(entry.openerKey) : null)
      || (entry.openerSec && $(`#${CSS.escape(entry.openerSec)} li :is(button, a)`)); // A linha saiu (foi lida): a primeira do cartão
    if (el) try { el.focus({ preventScroll: true }); } catch { /* ok */ }
  }, 0);
}
export async function requestClose(entry, { force = false } = {}) {
  if (entry.closing || !stack.includes(entry)) return;
  if (!force && entry.guard) {
    entry.closing = true;
    let ok = false;
    try { ok = await entry.guard(); } finally { entry.closing = false; }
    if (!ok) return;
  }
  entry.closing = true;
  if (entry.routed) { entry.onRouteClose && entry.onRouteClose(); return; }
  if (entry.pushed && !entry.jaSaiu && history.state && history.state.invModal) {
    entry.awaitingPop = true;
    // a entrada do microfone ou do menu do clipe (ovSync) sai junto
    if (entry.ov) { entry.ov = false; history.go(-2); } else history.back();
    // se o navegador não devolver o "voltar" (navegação concorrente), fecha mesmo assim
    setTimeout(() => { if (stack.includes(entry)) finalize(entry); }, 700);
  } else finalize(entry);
}
export function finalize(entry) {
  const i = stack.indexOf(entry);
  if (i >= 0) stack.splice(i, 1);
  const box = $("#toasts");
  if (box && entry.dlg.contains(box)) ((stack.length && stack[stack.length - 1].dlg) || document.body).append(box);
  try { entry.dlg.close(); } catch { /* já fechado */ }
  entry.dlg.remove();
  entry.onClose && entry.onClose();
  focusBack(entry);
}
export let ignorePops = 0;
export function setIgnorePops(v) { return (ignorePops = v); }
export let herdar = false;
export function setHerdar(v) { return (herdar = v); } // A próxima janela herda a entrada do histórico (finalizeTroca)
window.addEventListener("popstate", () => {
  if (JANELA) return; // O popstate de mentira é só da caixa de seleção
  if (ignorePops > 0) { ignorePops--; return; }
  const top = stack[stack.length - 1];
  // Com a pergunta de salvar aberta (ela não tem entrada), o Voltar fecha a janela sem salvar; a entrada dela já saiu
  if (top && top.pergunta) {
    const baixo = stack[stack.length - 2];
    if (baixo) baixo.jaSaiu = true;
    top.responder("descartar");
    return;
  }
  if (!top || top.routed) return;
  if (top.awaitingPop) { finalize(top); return; }
  // Saiu a entrada do microfone ou do menu do clipe (ovSync): só para a gravação ou fecha o menu
  if (top.ov && !(history.state && history.state.invOv === stack.length)) {
    top.ov = false;
    top.backOver && top.backOver();
    // o Chrome pode pular também a entrada da janela (posta no mesmo toque): aí a janela fecha junto
    if (!(history.state && history.state.invModal >= stack.length)) finalize(top);
    return;
  }
  // a janela com guard: o Voltar volta para a entrada dela (history.forward, sem entrada nova) e pergunta. O requestClose espera o forward
  // chegar: antes, sem mudança, a janela fechava ainda na entrada de baixo, o forward chegava depois e a entrada da janela ficava sobrando
  // (o Voltar seguinte não fazia nada)
  if (top.guard) {
    ignorePops++;
    let feito = false;
    const depois = () => { if (feito) return; feito = true; window.removeEventListener("popstate", depois); requestClose(top); };
    window.addEventListener("popstate", depois);
    history.forward();
    setTimeout(depois, 400); // sem o popstate do forward, segue assim mesmo
    return;
  }
  finalize(top);
});
export const topEntry = () => stack[stack.length - 1];
/* O que abre por cima de uma janela (o microfone, o menu do clipe, as perguntas prontas) ganha uma entrada no histórico quando abre, no toque, e a
   perde quando fecha pelo botão. Pôr a entrada depois do Voltar não serve: o Chrome pula a entrada posta sem um toque, e o Voltar seguinte sairia do
   app. A janela diz o que está aberto (over) e chama isto a cada mudança. */
export function ovSync() {
  const top = stack[stack.length - 1];
  if (!top || top.routed || !top.over || !top.pushed || top.closing || top.awaitingPop) return;
  const quer = !!top.over();
  if (quer && !top.ov && history.state && history.state.invModal === stack.length && !history.state.invOv) {
    try { history.pushState({ invModal: stack.length, invOv: stack.length }, ""); top.ov = true; } catch { /* ok */ }
  } else if (!quer && top.ov) {
    top.ov = false;
    if (history.state && history.state.invOv === stack.length) { ignorePops++; history.back(); }
  }
}
document.addEventListener("keydown", (e) => {
  if (!SUG || e.target !== SUG.inp) return;
  const ops = [...SUG.box.querySelectorAll(".sug-op")];
  if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); sugClose(); return; } // só a lista, não a janela
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    SUG.at = Math.max(-1, Math.min(ops.length - 1, SUG.at + (e.key === "ArrowDown" ? 1 : -1)));
    ops.forEach((o, i) => { o.classList.toggle("on", i === SUG.at); o.setAttribute("aria-selected", i === SUG.at ? "true" : "false"); });
    if (ops[SUG.at]) ops[SUG.at].scrollIntoView({ block: "nearest" });
    return;
  }
  if (e.key === "Enter" && ops[SUG.at] && !e.isComposing) { e.preventDefault(); e.stopPropagation(); sugPick(ops[SUG.at]); }
  else if (e.key === "Tab") sugClose();
}, true);

// o formulário de uma janela: o Enter e o Salvar gravam (go), o Adicionar e abrir outro grava e limpa (go(true)) e o X pergunta «Salvar as
// mudanças?»
export function ligaForm(entry, form, go) {
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  guardaCampos(entry);
  entry.dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) requestClose(entry);
    if (e.target.closest("[data-ok]")) go();
    if (e.target.closest("[data-outro]")) go(true);
  });
}
// o pé da janela de uma pesquisa da IA: perguntar outra vez, apagar o que foi achado e abrir a ficha (os dois primeiros, com resposta)
export const pePesq = (ultimo = html`<button type="button" class="btn primary" data-item>${ic("external")}Ver item</button>`) =>
  html`<div class="dlg-f news-f"><button type="button" class="btn" data-again hidden>${ic("refresh")}Buscar de novo</button>
          <button type="button" class="btn danger" data-apagar hidden>${ic("trash")}Apagar</button>${ultimo}</div>`;
export function confirmBox({ title, body = "", ok = "Confirmar", cancel = "Cancelar", danger = false }) {
  return new Promise((resolve) => {
    let answer = false;
    const entry = openDialog({
      cls: "modal narrow", label: title,
      html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(danger ? "trash" : "info", `${emTexto(title)}`)}</h2></div>
          ${body ? html`<div class="dlg-b"><p style="margin:0">${body}</p></div>` : ""}
          <div class="dlg-f"><button type="button" class="btn" data-r="0">${ic("close")}${cancel}</button>
          <button type="button" class="btn ${danger ? "danger" : "primary"}" data-r="1">${ic(danger ? "trash" : "check")}${ok}</button></div></div>`,
      onClose: () => resolve(answer),
    });
    entry.dlg.addEventListener("click", (e) => {
      const b = e.target.closest("[data-r]");
      if (!b) return;
      answer = b.dataset.r === "1";
      requestClose(entry, { force: true });
    });
    setTimeout(() => $(`[data-r="${danger ? 0 : 1}"]`, entry.dlg)?.focus(), 30);
  });
}

/* Numa janela com Salvar, mudou algo e tocou no X, no Cancelar, fora da janela, no Esc ou no Voltar, a pergunta «Salvar as mudanças?», com Descartar
   (vermelho) e Salvar. A pergunta não ocupa uma entrada no histórico: tocar fora dela continua editando; o Voltar de novo fecha sem salvar. Devolve
   "descartar", "salvar" ou "ficar". */
function perguntaSalvar() {
  return new Promise((resolve) => {
    let answer = "ficar";
    const entry = openDialog({
      cls: "modal narrow sair", label: "Salvar as mudanças?", routed: true,
      html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("alert", "Salvar as mudanças?")}</h2></div>
          <div class="dlg-b"><p style="margin:0">Você mudou e ainda não salvou.</p></div>
          <div class="dlg-f"><button type="button" class="btn danger" data-r="descartar">${ic("close")}Descartar</button>
          <button type="button" class="btn primary" data-r="salvar">${ic("check")}Salvar</button></div></div>`,
      onClose: () => resolve(answer),
    });
    entry.pergunta = true;
    entry.responder = (r) => { answer = r; finalize(entry); };
    entry.onRouteClose = () => finalize(entry);
    entry.dlg.addEventListener("click", (e) => {
      const b = e.target.closest("[data-r]");
      if (!b) return;
      answer = b.dataset.r;
      finalize(entry);
    });
  });
}
/** O guard de uma janela com Salvar: sem mudança, fecha; com, a pergunta (Salvar chama salvar, que fecha a janela). */
export function guardaPor(mudou, salvar) {
  return async () => {
    if (!mudou()) return true;
    const r = await perguntaSalvar();
    if (r === "descartar") return true;
    if (r === "salvar") salvar();
    return false;
  };
}
/** Uma janela de campos simples: mudou é o que está nos campos agora contra o que estava ao abrir; Salvar toca no OK. */
export function guardaCampos(entry, ok = "[data-ok]") {
  const foto = () => JSON.stringify([...entry.dlg.querySelectorAll("input, textarea, select, [aria-pressed], [aria-checked]")].filter((x) => x.type !== "file" && !x.matches('[data-ficou][aria-pressed="false"]')) // A lista que chega depois não é uma mudança
    .map((x) => (x.matches("input, textarea, select") ? (x.type === "checkbox" || x.type === "radio" ? x.checked : x.value) : x.getAttribute("aria-pressed") || x.getAttribute("aria-checked"))));
  const antes = foto();
  entry.guard = guardaPor(() => foto() !== antes, () => { const b = $(ok, entry.dlg); if (b && !b.disabled) b.click(); });
}
