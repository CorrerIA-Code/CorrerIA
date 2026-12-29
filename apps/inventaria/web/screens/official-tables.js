/* Configurações › Dados › Tabelas: os prazos do Código do Consumidor e o limite grátis do Google, que o servidor busca sozinho (o data/tables.py), com o Atualizar agora. */
import { API, naoVeio } from "../api/server.js";
import { oti, secIc } from "../components/item-row.js";
import { toast } from "../components/toast.js";
import { S } from "../core/state.js";
import { $, ic } from "../helpers/format.js";
import { desenhar, html } from "../shared/lit.js";

export const tablesPanel = () => html`<section class="panel" id="p-tables">
      <h2>${secIc("sheet")}Tabelas</h2>
      <p class="lead">O que muda por decisão de fora. O InventarIA busca a versão nova todo dia.</p>
      <div data-slot="tables"><p class="muted">Carregando…</p></div>
      <div class="sec-acao"><button type="button" class="btn" data-act="tables-refresh">${ic("refresh")}Atualizar agora</button></div>
    </section>`;
const rows = (tables) => html`<ul class="opts">${tables.map((t) => html`<li><div class="ot"><b>${oti("sheet")}${t.nome}</b><span>Conferida em ${t.conferida.split("-").reverse().join("/")}. <a class="site" href=${t.fonte} target="_blank" rel="noopener noreferrer" aria-label="Ver a fonte: ${t.nome}">Ver a fonte</a></span></div></li>`)}</ul>`;
const paint = (what) => { const slot = $('#view [data-slot="tables"]'); if (slot) desenhar(what, slot); };
export function loadTables() {
  if ($('#view [data-slot="tables"]')) API.get("api/tables").then((r) => paint(rows(r.tables))).catch((e) => paint(naoVeio(e)));
}
export async function refreshTables(btn) {
  btn.disabled = true;
  try {
    const { changed, failed, tables, prazos } = await API.post("api/tables/refresh", {});
    S.prazos = prazos;
    paint(rows(tables));
    toast(failed ? "Não consegui buscar agora. Continua valendo a tabela que está aqui." : changed.length ? `Tabela nova: ${changed.join(", ")}` : "As tabelas já estão em dia");
  } catch (e) { toast(e.message); }
  btn.disabled = false;
}
