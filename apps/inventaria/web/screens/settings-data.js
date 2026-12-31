/* Configurações › Dados: exportar, importar, backups e versões. */
import { oti, sectionIcon } from "../components/item-row.js";
import { searchField, hasSearch } from "../components/search-box.js";
import { base } from "../core/router.js";
import { aiOn, houseNumber, S } from "../core/state.js";
import { ALL_TABS, moreTab, moreTabs } from "../core/theme.js";
import { MULTI_PICK, ic } from "../helpers/format.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { attrs, html, keyed, chunks } from "../shared/lit.js";
import { didNotOpen } from "./home.js";
import { tablesPanel } from "./official-tables.js";
import { moreIntegrations, switchHtml } from "./settings-integrations.js";
import { moreOptions } from "./settings-options.js";
import { moreLook } from "./settings.js";
import { backupEvery, keptFor } from "../shared/number-field.js";
import { eachHtml, more } from "./settings-news.js";

const FOLD_CONFIG = html`<button type="button" class="fold-all-button" data-cabecas="section.panel > h2 > .fold-btn" data-escopo="#mp" data-todas hidden></button>`;
export let CFG_ALL = false;
export function setCFGALL(v) { return (CFG_ALL = v); }
export function viewData() {
  const tab = moreTab(base.tab);
  const label = ALL_TABS.find(([k]) => k === tab)[1];
  const bodies = { dados: () => chunks([moreDidNotOpen(), moreExport(), moreData()]), integracoes: moreIntegrations, aparencia: moreLook, opcoes: moreOptions };
  // Com algo escrito no campo, os cartões de todas as abas, um embaixo do outro, sem as abas. O campo é o mesmo nos dois jeitos (o teclado do celular
  // fica aberto); o painel de cada aba nasce de novo
  const everyOne = hasSearch("config") || CFG_ALL;
  const tabs = everyOne ? "" : html`<div class="tabs-wrap"><div class="more-tabs" role="tablist" aria-label="Seções de Configurações">
      ${moreTabs().map(([k, l, i]) => html`<button type="button" role="tab" id="mt-${k}" aria-controls="mp" aria-selected="${k === tab}" tabindex="${k === tab ? 0 : -1}" data-act="more-tab" data-tab="${k}">${ic(i, "sm")}<span>${l}</span></button>`)}
    </div><span class="tabs-end at-left" aria-hidden="true">${ic("back", "sm")}</span><span class="tabs-end at-right" aria-hidden="true">${ic("chev", "sm")}</span></div>
    `;
  const panel = everyOne ? html`<div class="more-panel config-everything cfg-pairs" id="mp">${ALL_TABS.map(([k]) => bodies[k]())}</div>`
    : html`<div class="more-panel cfg-pairs" id="mp" role="tabpanel" aria-labelledby="mt-${tab}" aria-label="${label}">${Object.hasOwn(bodies, tab) ? bodies[tab]() : ""}</div>`;
  return html`<div class="more-anchor" aria-hidden="true"></div>
    ${searchField("config", "Procurar", FOLD_CONFIG)}
    ${tabs}${keyed(everyOne ? "todas" : tab, panel)}`;
}
// Com os dados sem abrir, o Exportar e o Criar backup guardariam uma casa vazia: desligados, com o porquê em cima
const moreDidNotOpen = () => (S.naoAbriu ? html`<section class="panel" id="p-nao-abriu">
      <h2>${sectionIcon("alert")}Os dados não abriram</h2>
      <p class="lead">${didNotOpen()}</p>
      <p class="lead">Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma cópia vazia.</p>
    </section>` : S.semBanco ? html`<section class="panel" id="p-sem-banco">
      <h2>${sectionIcon("alert")}Os dados não mudaram de lugar</h2>
      <p class="lead">Não consegui atualizar onde os dados ficam guardados. Nada se perdeu. Confira o espaço livre e reinicie o InventarIA.</p>
    </section>` : "");
function moreExport() {
  const no = S.naoAbriu ? { disabled: true } : null;
  return html`
    <section class="panel" id="p-export">
      <h2>${sectionIcon("download")}Exportar</h2>
      <ul class="opts">
        <li><div class="ot"><b>${oti("sheet")}Planilha (CSV)</b><span>Abre no Excel e no Google Planilhas.</span></div><div class="oa"><button class="btn" data-act="export" data-kind="csv" ${attrs(no)}>${ic("download")}Baixar CSV</button></div></li>
        <li><div class="ot"><b>${oti("braces")}Dados completos (JSON)</b><span>Todos os campos.</span></div><div class="oa"><button class="btn" data-act="export" data-kind="json" ${attrs(no)}>${ic("download")}Baixar JSON</button></div></li>
        <li><div class="ot"><b>${oti("archive")}Tudo com fotos (ZIP)</b><span>JSON, CSV e fotos. As chaves das Integrações não vão junto.</span></div><div class="oa"><button class="btn" data-act="export" data-kind="zip" ${attrs(no)}>${ic("download")}Baixar ZIP</button></div></li>${manages() ? html`
        <li><div class="ot"><b>${oti("database")}Banco de dados (SQLite)</b><span>Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.</span></div><div class="oa"><button class="btn" data-act="export" data-kind="db" ${attrs(no)}>${ic("download")}Baixar banco de dados</button></div></li>` : ""}
      </ul>
    </section>`;
}
function moreData() {
  const owner = manages(); // O Importar, as Versões anteriores e o Começar do zero
  return html`
    <section class="panel" id="p-backup">
      <h2>${sectionIcon("archive")}Backup na pasta share</h2>
      <p class="lead">Cópia completa, com fotos, em <span class="codepath">share/inventario</span>. ${ofHome().backups("InventarIA")}</p>
      <div data-slot="backups"><p class="muted">Carregando backups…</p></div>
      <ul class="opts"><li><div class="ot"><b id="bk-auto-h">${oti("calendar-clock")}Criar backup sozinho</b><span>${backupEvery(houseNumber("backup_dias"))}</span></div><div class="oa">${switchHtml("bk-auto", S.settings.backup_auto !== false, "bk-auto-h")}</div></li></ul>
      ${more("backup", () => (S.settings.backup_auto !== false ? ["backup-days", "backup-keep", "backup-spare"] : ["backup-keep"]).map((k) => eachHtml(k)))}
    </section>
    ${tablesPanel()}
    <section class="panel" id="p-apagados">
      <h2>${sectionIcon("rotate-ccw")}Apagados</h2>
      <p class="lead">Os itens e os cômodos apagados ficam aqui ${keptFor(houseNumber("apagados_dias"))}.</p>
      <div class="sec-action"><button type="button" class="btn" data-act="apagados">${ic("rotate-ccw")}Ver apagados</button></div>
      ${owner ? more("deleted", () => eachHtml("deleted-days")) : ""}
    </section>${owner ? html`
    <section class="panel" id="p-import">
      <h2>${sectionIcon("upload")}Importar</h2>
      <p class="lead">Um .zip, com fotos, ou .json exportado pelo InventarIA. Antes, o InventarIA guarda uma cópia do que existe hoje. ${MULTI_PICK ? "Backup em partes: escolha todas de uma vez." : "Backup em partes: uma de cada vez, começando pela parte 1."}</p>
      <div class="sec-action"><button class="btn" data-act="import-file">${ic("upload")}Escolher arquivo</button></div>
    </section>
    <section class="panel" id="p-history">
      <h2>${sectionIcon("archive-restore")}Versões anteriores</h2>
      <p class="lead">O InventarIA guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.</p>
      <div class="sec-action"><button class="btn" data-act="versions">${ic("archive-restore")}Ver versões</button></div>
      ${more("versions", () => eachHtml("versions-keep"))}
    </section>` : ""}
    <section class="panel" id="p-where">
      <h2>${sectionIcon("database")}Onde ficam os dados</h2>
      <p class="lead">${ofHome().dados("inventario", html`Itens em <span class="codepath">inventaria.db</span> e fotos em JPG, dentro do InventarIA, no backup do Home Assistant.`)}</p>
      ${more("where", () => ["photo-side", ...(aiOn() ? ["usage-days"] : [])].map((k) => eachHtml(k)))}
    </section>${owner ? html`
    <section class="panel" id="p-zero">
      <h2>${sectionIcon("trash")}Começar do zero</h2>
      <p class="lead">Apaga os cômodos, os itens, os bens, os consumíveis e as vendas. As configurações ficam. Antes, o InventarIA guarda uma cópia em Versões anteriores.</p>
      <div class="sec-action"><button type="button" class="btn danger" data-act="erase-all" ?disabled=${!(S.items.length || S.rooms.length || S.naoAbriu)}>${ic("trash")}Apagar tudo</button></div>
    </section>` : ""}`;
}
