/* Configurações › Dados: exportar, importar, backups e versões. */
import { oti, secIc } from "../components/item-row.js";
import { campoBusca, temBusca } from "../components/search-box.js";
import { base } from "../core/router.js";
import { S } from "../core/state.js";
import { ALL_TABS, moreTab, moreTabs } from "../core/theme.js";
import { MULTI_PICK, ic } from "../helpers/format.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { attrs, html, keyed, pedacos } from "../shared/lit.js";
import { naoAbriu } from "./home.js";
import { tablesPanel } from "./official-tables.js";
import { moreIntegrations, switchHtml } from "./settings-integrations.js";
import { moreOptions } from "./settings-options.js";
import { moreLook } from "./settings.js";

const DOBRAR_CONFIG = html`<button type="button" class="dobrar-tudo" data-cabecas="section.panel > h2 > .fold-btn" data-escopo="#mp" data-todas hidden></button>`;
export let CFG_TODAS = false;
export function setCFG_TODAS(v) { return (CFG_TODAS = v); }
export function viewData() {
  const tab = moreTab(base.tab);
  const label = ALL_TABS.find(([k]) => k === tab)[1];
  const bodies = { dados: () => pedacos([moreNaoAbriu(), moreExport(), moreData()]), integracoes: moreIntegrations, aparencia: moreLook, opcoes: moreOptions };
  // Com algo escrito no campo, os cartões de todas as abas, um embaixo do outro, sem as abas. O campo é o mesmo nos dois jeitos (o teclado do celular
  // fica aberto); o painel de cada aba nasce de novo
  const todas = temBusca("config") || CFG_TODAS;
  const abas = todas ? "" : html`<div class="tabs-wrap"><div class="more-tabs" role="tablist" aria-label="Seções de Configurações">
      ${moreTabs().map(([k, l, i]) => html`<button type="button" role="tab" id="mt-${k}" aria-controls="mp" aria-selected="${k === tab}" tabindex="${k === tab ? 0 : -1}" data-act="more-tab" data-tab="${k}">${ic(i, "sm")}<span>${l}</span></button>`)}
    </div><span class="tabs-fim esq" aria-hidden="true">${ic("back", "sm")}</span><span class="tabs-fim dir" aria-hidden="true">${ic("chev", "sm")}</span></div>
    `;
  const panel = todas ? html`<div class="more-panel config-tudo cfg-pares" id="mp">${ALL_TABS.map(([k]) => bodies[k]())}</div>`
    : html`<div class="more-panel cfg-pares" id="mp" role="tabpanel" aria-labelledby="mt-${tab}" aria-label="${label}">${Object.hasOwn(bodies, tab) ? bodies[tab]() : ""}</div>`;
  return html`<div class="more-anchor" aria-hidden="true"></div>
    ${campoBusca("config", "Procurar", DOBRAR_CONFIG)}
    ${abas}${keyed(todas ? "todas" : tab, panel)}`;
}
// Com os dados sem abrir, o Exportar e o Criar backup guardariam uma casa vazia: desligados, com o porquê em cima
const moreNaoAbriu = () => (S.naoAbriu ? html`<section class="panel" id="p-nao-abriu">
      <h2>${secIc("alert")}Os dados não abriram</h2>
      <p class="lead">${naoAbriu()}</p>
      <p class="lead">Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma cópia vazia.</p>
    </section>` : S.semBanco ? html`<section class="panel" id="p-sem-banco">
      <h2>${secIc("alert")}Os dados não mudaram de lugar</h2>
      <p class="lead">Não consegui passar os dados para o banco. Nada se perdeu: o InventarIA continua com os arquivos de antes. Confira o espaço livre e reinicie o InventarIA.</p>
    </section>` : "");
function moreExport() {
  const nao = S.naoAbriu ? { disabled: true } : null;
  return html`
    <section class="panel" id="p-export">
      <h2>${secIc("download")}Exportar</h2>
      <ul class="opts">
        <li><div class="ot"><b>${oti("sheet")}Planilha (CSV)</b><span>Abre no Excel e no Google Planilhas.</span></div><div class="oa"><button class="btn" data-act="export" data-kind="csv" ${attrs(nao)}>${ic("download")}Baixar CSV</button></div></li>
        <li><div class="ot"><b>${oti("braces")}Dados completos (JSON)</b><span>Todos os campos.</span></div><div class="oa"><button class="btn" data-act="export" data-kind="json" ${attrs(nao)}>${ic("download")}Baixar JSON</button></div></li>
        <li><div class="ot"><b>${oti("archive")}Tudo com fotos (ZIP)</b><span>JSON, CSV e fotos. As chaves das Integrações não vão junto.</span></div><div class="oa"><button class="btn" data-act="export" data-kind="zip" ${attrs(nao)}>${ic("download")}Baixar ZIP</button></div></li>${administra() ? html`
        <li><div class="ot"><b>${oti("database")}Banco de dados (SQLite)</b><span>Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.</span></div><div class="oa"><button class="btn" data-act="export" data-kind="db" ${attrs(nao)}>${ic("download")}Baixar banco</button></div></li>` : ""}
      </ul>
    </section>`;
}
function moreData() {
  const dono = administra(); // O Importar, as Versões anteriores e o Começar do zero
  return html`
    <section class="panel" id="p-backup">
      <h2>${secIc("archive")}Backup na pasta share</h2>
      <p class="lead">Cópia completa, com fotos, em <span class="codepath">share/inventario</span>. ${daCasa().backups("InventarIA")}</p>
      <div data-slot="backups"><p class="muted">Carregando backups…</p></div>
      <ul class="opts"><li><div class="ot"><b id="bk-auto-h">${oti("calendar-clock")}Criar backup sozinho</b><span>Um por semana. Ficam os 10 últimos.</span></div><div class="oa">${switchHtml("bk-auto", S.settings.backup_auto !== false, "bk-auto-h")}</div></li></ul>
    </section>
    ${tablesPanel()}
    <section class="panel" id="p-apagados">
      <h2>${secIc("rotate-ccw")}Apagados</h2>
      <p class="lead">Os itens e os cômodos apagados ficam aqui por 30 dias.</p>
      <div class="sec-acao"><button type="button" class="btn" data-act="apagados">${ic("rotate-ccw")}Ver apagados</button></div>
    </section>${dono ? html`
    <section class="panel" id="p-import">
      <h2>${secIc("upload")}Importar</h2>
      <p class="lead">Um .zip, com fotos, ou .json exportado pelo InventarIA. Antes, o InventarIA guarda uma cópia do que existe hoje. ${MULTI_PICK ? "Backup em partes: escolha todas de uma vez." : "Backup em partes: uma de cada vez, começando pela parte 1."}</p>
      <div class="sec-acao"><button class="btn" data-act="import-file">${ic("upload")}Escolher arquivo</button></div>
    </section>
    <section class="panel" id="p-history">
      <h2>${secIc("archive-restore")}Versões anteriores</h2>
      <p class="lead">O InventarIA guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.</p>
      <div class="sec-acao"><button class="btn" data-act="versions">${ic("archive-restore")}Ver versões</button></div>
    </section>` : ""}
    <section class="panel" id="p-where">
      <h2>${secIc("database")}Onde ficam os dados</h2>
      <p class="lead">${daCasa().dados("inventario", html`Itens em <span class="codepath">inventaria.db</span> e fotos em JPG, dentro do InventarIA, no backup do Home Assistant.`)}</p>
    </section>${dono ? html`
    <section class="panel" id="p-zero">
      <h2>${secIc("trash")}Começar do zero</h2>
      <p class="lead">Apaga os cômodos, os itens, os bens, os consumíveis e as vendas. As configurações ficam. Antes, o InventarIA guarda uma cópia em Versões anteriores.</p>
      <div class="sec-acao"><button type="button" class="btn danger" data-act="erase-all" ?disabled=${!(S.items.length || S.rooms.length || S.naoAbriu)}>${ic("trash")}Apagar tudo</button></div>
    </section>` : ""}`;
}
