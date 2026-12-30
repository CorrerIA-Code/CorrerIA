/* A ficha do item: as anotações no MemorIA. */
import { API, didNotCome } from "../api/server.js";
import { sheet } from "../core/router.js";
import { S, shortDate } from "../core/state.js";
import { $, ic, int } from "../helpers/format.js";
import { goInHA } from "../shared/go-to-panel.js";
import { draw, html, nothing } from "../shared/lit.js";

// -- Anotações no MemorIA: os blocos do MemorIA ligados ao item (MemorIA, Usar equipamentos), com a última folha de cada um; o toque abre o
// bloco no MemorIA (o painel dele, pelo Home Assistant em volta).
const NOTES_DOWN = { id: null, st: null, all: false }; // st: {lista} | {erro} | null (carregando); all: o Ver todas
const FIRST_NOTES = 10;
const PAPER_ROLES = ["pautado", "quadriculado", "pontilhado", "liso"];
export function annotationsHtml(it) {
  const st = NOTES_DOWN.id === it.id ? NOTES_DOWN.st : null;
  if (!st) return html`<p class="muted">Carregando…</p>`;
  if (st.erro) return didNotCome(st.erro, { 'data-act': 'de-novo', 'data-de': 'anotacoes' });
  // Com a Nova folha (a tela do MemorIA), ela mesma liga um bloco ao item
  if (!st.lista.length) return html`<p class="muted">${S.memoriaTela ? "Nenhuma anotação deste item ainda." : "Nenhum bloco ligado a este item. No MemorIA, escolha o equipamento no Ajustes do bloco."}</p>`;
  // Embaixo do bloco, a última folha como uma folha de caderno (as pautas, a margem na cor do bloco, o título e o texto com as linhas); uma folha
  // longa mostra o começo e o Ler tudo (dialog-whole) abre o resto
  const shown = NOTES_DOWN.all ? st.lista : st.lista.slice(0, FIRST_NOTES);
  return html`<ul class="alist">${shown.map((a, k) => {
    const text = a.texto || a.trecho || "";
    const long = text.length > 420 || text.split("\n").length > 9;
    // O papel (pautado, quadriculado, pontilhado ou liso) e a letra (à mão ou normal) do bloco no MemorIA
    const role = PAPER_ROLES.includes(a.papel) ? a.papel : "pautado";
    return html`<li class="note-down" data-accent=${a.cor || nothing}><button type="button" class="arow" data-act="anotacao-abrir" data-bloco="${a.bloco_id}">
        <span class="zone-ic" data-accent=${a.cor || nothing}>${ic("book")}</span>
        <span class="atx"><b>${a.bloco}${a.arquivado ? html` <span class="muted">· arquivado</span>` : ""}</b>
          <span>${[!a.folhas ? "Sem folhas" : a.folhas > 1 ? `${int(a.folhas)} folhas` : "1 folha", a.atualizada ? shortDate(a.atualizada) : ""].filter(Boolean).join(" · ")}</span></span>
        ${S.memoriaPainel ? ic("chev") : ""}</button>
        ${a.titulo || text ? html`<div class="page-sheet paper-${role}${a.letra === "normal" ? " normal" : ""}${long ? " is-long" : ""}" id="dialog-${k}">${a.titulo ? html`<b class="dialog-t">${a.titulo}</b>` : ""}${text ? html`<p class="dialog-x">${text}</p>` : ""}</div>
        ${long ? html`<button type="button" class="link dialog-whole" data-act="folha-toda" aria-expanded="false" aria-controls="dialog-${k}">${ic("chev")}<span>Ler tudo</span></button>` : ""}` : ""}</li>`;
  })}</ul>${st.lista.length > shown.length ? html`<button type="button" class="link dialog-whole" data-act="anotacoes-todas">${ic("chev")}<span>Ver todas (${int(st.lista.length)})</span></button>` : ""}`;
}
/** O Ver todas: as anotações que não couberam nas primeiras. */
export function showAllNotes(it) {
  NOTES_DOWN.all = true;
  paintNotes(it);
}
/** O Ler tudo de uma folha longa: abre e fecha o resto do texto. */
export function wholeSheet(b) {
  const f = b.closest(".note-down") && $(".page-sheet", b.closest(".note-down"));
  if (!f) return;
  const whole = f.classList.toggle("whole");
  b.setAttribute("aria-expanded", whole ? "true" : "false");
  $("span", b).textContent = whole ? "Ler menos" : "Ler tudo";
}
function paintNotes(it) {
  const el = sheet && sheet.itemId === it.id ? $('[data-slot="anotacoes-lista"]', sheet.dlg) : null;
  if (el) draw(annotationsHtml(it), el);
}
export function loadNotes(it) {
  Object.assign(NOTES_DOWN, { id: it.id, st: null, all: false });
  paintNotes(it);
  API.get(`api/memoria/anotacoes?item=${encodeURIComponent(it.id)}`)
    .then((r) => { if (NOTES_DOWN.id === it.id) { NOTES_DOWN.st = { lista: r.anotacoes || [] }; paintNotes(it); } })
    .catch((e) => { if (NOTES_DOWN.id === it.id) { NOTES_DOWN.st = { erro: e }; paintNotes(it); } });
}
/** O bloco no MemorIA: o caminho /app/<slug>/bloco/<id> no Home Assistant em volta (como os links das rondas). */
export function openNote(block) {
  if (S.memoriaPainel) openPanel(`${S.memoriaPainel}/bloco/${encodeURIComponent(block)}`);
}
/** Leva o Home Assistant em volta para o painel de outro app; fora dele, abre noutra aba. */
export const openPanel = (href) => { if (!goInHA(href)) window.open(href, "_blank", "noopener"); };
