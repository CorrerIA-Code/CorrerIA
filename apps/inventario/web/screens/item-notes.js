/* A ficha do item: as anotações no MemorIA. */
import { API, naoVeio } from "../api/server.js";
import { sheet } from "../core/router.js";
import { S, dataCurta } from "../core/state.js";
import { $, esc, ic, int } from "../helpers/format.js";
import { irNoHA } from "../shared/go-to-panel.js";

// -- Anotações no MemorIA: os blocos do MemorIA ligados ao item (MemorIA 1.86.0, Usar equipamentos), com a última folha de cada um; o toque abre o
// bloco no MemorIA (o painel dele, pelo Home Assistant em volta).
const ANOTA = { id: null, st: null }; // st: {lista} | {erro} | null (carregando)
const PAPEIS = ["pautado", "quadriculado", "pontilhado", "liso"];
export function anotacoesHtml(it) {
  const st = ANOTA.id === it.id ? ANOTA.st : null;
  if (!st) return `<p class="muted">Carregando…</p>`;
  if (st.erro) return naoVeio(st.erro, 'data-act="de-novo" data-de="anotacoes"');
  // Com a Nova folha (a tela do MemorIA), ela mesma liga um bloco ao item
  if (!st.lista.length) return `<p class="muted">${S.memoriaTela ? "Nenhuma anotação deste item ainda." : "Nenhum bloco ligado a este item. No MemorIA, escolha o equipamento no Ajustes do bloco."}</p>`;
  // Embaixo do bloco, a última folha como uma folha de caderno (as pautas, a margem na cor do bloco, o título e o texto com as linhas); uma folha
  // longa mostra o começo e o Ler tudo (folha-toda) abre o resto
  return `<ul class="alist">${st.lista.map((a, k) => {
    const texto = a.texto || a.trecho || "";
    const longa = texto.length > 420 || texto.split("\n").length > 9;
    // O papel (pautado, quadriculado, pontilhado ou liso) e a letra (à mão ou normal) do bloco no MemorIA
    const papel = PAPEIS.includes(a.papel) ? a.papel : "pautado";
    return `<li class="anota"${a.cor ? ` data-accent="${esc(a.cor)}"` : ""}><button type="button" class="arow" data-act="anotacao-abrir" data-bloco="${esc(a.bloco_id)}">
        <span class="zone-ic"${a.cor ? ` data-accent="${esc(a.cor)}"` : ""}>${ic("book")}</span>
        <span class="atx"><b>${esc(a.bloco)}${a.arquivado ? ` <span class="muted">· arquivado</span>` : ""}</b>
          <span>${esc([!a.folhas ? "Sem folhas" : a.folhas > 1 ? `${int(a.folhas)} folhas` : "1 folha", a.atualizada ? dataCurta(a.atualizada) : ""].filter(Boolean).join(" · "))}</span></span>
        ${S.memoriaPainel ? ic("chev") : ""}</button>
        ${a.titulo || texto ? `<div class="folha papel-${papel}${a.letra === "normal" ? " normal" : ""}${longa ? " longa" : ""}" id="folha-${k}">${a.titulo ? `<b class="folha-t">${esc(a.titulo)}</b>` : ""}${texto ? `<p class="folha-x">${esc(texto)}</p>` : ""}</div>
        ${longa ? `<button type="button" class="link folha-toda" data-act="folha-toda" aria-expanded="false" aria-controls="folha-${k}">${ic("chev")}<span>Ler tudo</span></button>` : ""}` : ""}</li>`;
  }).join("")}</ul>`;
}
/** O Ler tudo de uma folha longa: abre e fecha o resto do texto. */
export function folhaToda(b) {
  const f = b.closest(".anota") && $(".folha", b.closest(".anota"));
  if (!f) return;
  const toda = f.classList.toggle("toda");
  b.setAttribute("aria-expanded", toda ? "true" : "false");
  $("span", b).textContent = toda ? "Ler menos" : "Ler tudo";
}
function paintAnotacoes(it) {
  const el = sheet && sheet.itemId === it.id ? $('[data-slot="anotacoes-lista"]', sheet.dlg) : null;
  if (el) el.innerHTML = anotacoesHtml(it);
}
export function loadAnotacoes(it) {
  Object.assign(ANOTA, { id: it.id, st: null });
  paintAnotacoes(it);
  API.get(`api/memoria/anotacoes?item=${encodeURIComponent(it.id)}`)
    .then((r) => { if (ANOTA.id === it.id) { ANOTA.st = { lista: r.anotacoes || [] }; paintAnotacoes(it); } })
    .catch((e) => { if (ANOTA.id === it.id) { ANOTA.st = { erro: e }; paintAnotacoes(it); } });
}
/** O bloco no MemorIA: o caminho /app/<slug>/bloco/<id> no Home Assistant em volta (como os links das rondas). */
export function abrirAnotacao(bloco) {
  if (S.memoriaPainel) abrirPainel(`${S.memoriaPainel}/bloco/${encodeURIComponent(bloco)}`);
}
/** Leva o Home Assistant em volta para o painel de outro app; fora dele, abre noutra aba. */
export const abrirPainel = (href) => { if (!irNoHA(href)) window.open(href, "_blank", "noopener"); };
