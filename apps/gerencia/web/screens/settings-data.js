/* Configurações › Dados: exportar, importar, backups e versões. */
import { MISSING, missingDialog, wasMissing } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { iaOn, keyRow, moreHeader, moreLead, rowTitle } from "../components/search.js";
import { TOP_SHEET, openSheet, renderSheet } from "../components/sheet.js";
import { DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { setMEMO, useHolidays } from "../helpers/cash-math.js";
import { brl, fData, merge, pData, plural } from "../helpers/format.js";
import { useTaxTable } from "../helpers/investment-tax.js";
import { useOutsideRules } from "../helpers/outside-rules.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { html, chunks } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { didNotOpen } from "./home.js";
import { joinAnd, yearlyTipsOn } from "./saving-tips.js";
import { more, numberChoice, numberValue } from "../components/number-choice.js";
import { backupEvery } from "../shared/number-field.js";

/* --------- Dados */
// O que muda por lei ou pelo governo, e o servidor busca sozinho (o data/tables.py)
const tablesCard = () => html`<section class="card" id="tabelas">${moreHeader('sheet', 'Tabelas')}
      ${moreLead('Preços e outros valores que mudam de fora. O GerencIA atualiza sozinho.')}
      <ul class="opts">${S.tables.map(t => html`<li><div class="ot">${rowTitle('sheet', t.nome)}<span>Conferida em ${fData(pData(t.conferida))}. <a class="site" href=${t.fonte} target="_blank" rel="noopener noreferrer" aria-label="Ver a fonte: ${t.nome}">Ver a fonte</a></span></div></li>`)}</ul>
      <button class="btn out" data-a="tables-refresh" ?disabled=${!!S.tablesBusy}>${ic('refresh')}${S.tablesBusy ? 'Buscando…' : 'Atualizar agora'}</button></section>`;
export function refreshTables() {
  S.tablesBusy = true;
  render();
  return api.refreshTables().then(state => {
    const { changed, failed, tables, investment_tax: tax, holiday_rules: rules } = state;
    S.tables = tables;
    if (tax) useTaxTable(tax);
    if (rules) useHolidays(rules);
    useOutsideRules(state);
    S.bancosBr = null;  // O Novo banco pede a lista de novo
    setMEMO({ d: null });  // O que já foi calculado usou a tabela de antes
    toast(failed ? 'Não consegui buscar agora. Continua valendo a tabela que está aqui.' : changed.length ? `Tabela nova: ${changed.join(', ')}` : 'As tabelas já estão em dia');
  }).catch(e => toast(e.message)).finally(() => { S.tablesBusy = false; render(); });
}
// Embaixo dos botões do backup, por que ele não sai: a pasta que não deixa gravar ou, com o Criar backup sozinho ligado, pouco espaço livre
// (S.backups: a resposta do api/backups)
const NO_SHARE = () => window.appsDoSite.casa().noFolder('GerencIA');
const noShare = () => !!S.backups && S.backups.disponivel === false;
function backupNote() {
  const t = noShare() ? NO_SHARE() : S.backups && S.backups.sem_espaco && S.d.ajustes.backup_auto !== false
    ? `O backup sozinho está parado: falta espaço livre no ${ofHome().maquina}. Libere espaço.` : '';
  return t && html`<p class="note-text bk-note">${t}</p>`;
}
export function moreData() {
  // Exportar como no InventarIA, no ResolvIA e no CronologIA: uma linha por arquivo, o que ele tem e o botão. Com os dados que não abriram,
  // o Exportar e o Criar backup guardariam a casa vazia: desligados, com o porquê em cima
  const bad = S.d.dados.nao_abriu, owner = manages(), doesNotDo = bad || noShare();
  const create = html`<button class="btn pri" data-a="backup" ?disabled=${doesNotDo}>${ic('archive')}Criar backup</button>`;
  const exp = (fmt, iconName, title, text, label) => html`<li><div class="ot">${rowTitle(iconName, title)}<span>${text}</span></div>${DEMO || bad
    ? html`<button class="btn" data-a="demo-arq" ?disabled=${bad}>${ic('download', 'ic-s')}${label}</button>`
    : html`<a class="btn" href="api/export/${fmt}" download>${ic('download', 'ic-s')}${label}</a>`}</li>`;
  return html`${bad ? html`<section class="card" id="nao-abriu">${moreHeader('alert', 'Os dados não abriram')}
      ${moreLead(didNotOpen())}${moreLead('Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma cópia vazia.')}</section>
    ` : ''}${S.d.dados.sem_banco && !bad ? html`<section class="card" id="sem-banco">${moreHeader('alert', 'Os dados não mudaram de lugar')}
      ${moreLead('Não consegui atualizar onde os dados ficam guardados. Nada se perdeu. Confira o espaço livre e reinicie o GerencIA.')}</section>
    ` : ''}<section class="card" id="exportar">${moreHeader('download', 'Exportar')}
            <ul class="opts">
        ${exp('lancamentos', 'receipt', 'Lançamentos (CSV)', 'Um lançamento por linha, para Excel ou Google Planilhas.', 'Baixar CSV')}
        ${exp('csv', 'trend', 'Investimentos (CSV)', 'Um investimento por linha.', 'Baixar CSV')}
        ${exp('json', 'braces', 'Dados completos (JSON)', 'Todos os campos.', 'Baixar JSON')}
        ${exp('zip', 'archive', 'Tudo (ZIP)', `Dados, planilhas e imagens.${owner ? ' É o que o Importar traz de volta.' : ''} As chaves das Integrações não vão junto.`, 'Baixar ZIP')}
        ${owner ? exp('banco', 'database', 'Banco de dados (SQLite)', 'Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.', 'Baixar banco de dados') : ''}
      </ul></section>
    <section class="card" id="backup">${moreHeader('archive', 'Backup na pasta share')}
      ${moreLead(html`Cópia completa em <code>share/gerencia</code>. ${ofHome().backups('GerencIA')}`)}
      ${owner ? html`<div class="btns-2 bk-actions">${create}<button class="btn" data-a="ver-backups">${ic('archive-restore')}Ver backups</button></div>` : create}
      ${backupNote()}${keyRow('backup_auto', S.d.ajustes.backup_auto !== false, 'Criar backup sozinho', backupEvery(numberValue('backup_dias')), undefined, doesNotDo)}
      ${more('backup', () => (S.d.ajustes.backup_auto !== false ? ['backup_dias', 'backup_guardar', 'backup_livre'] : ['backup_guardar']).map(numberChoice))}</section>
    ${tablesCard()}
    ${owner ? html`<section class="card" id="importar">${moreHeader('upload', 'Importar')}
      ${moreLead('Um .zip ou .json exportado pelo GerencIA. Antes, o GerencIA guarda uma cópia do que existe hoje.')}
      ${S.importing ? html`<div class="status manual" role="status">${S.importing}</div>` : ''}<button class="btn" data-a="importar" ?disabled=${!!S.importing}>${ic('upload')}Escolher arquivo</button></section>
    <section class="card" id="versoes">${moreHeader('archive-restore', 'Versões anteriores')}
      ${moreLead('O GerencIA guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.')}
      <button class="btn" data-a="versoes">${ic('archive-restore')}Ver versões</button>${more('versions', () => numberChoice('versoes_guardar'))}</section>` : ''}
    <section class="card" id="onde">${moreHeader('database', 'Onde ficam os dados')}
      ${moreLead(html`${ofHome().dados('gerencia', html`Dentro do GerencIA. Entram no backup do Home Assistant.`)} Sem internet, só ${joinAnd(['os índices', ...(iaOn() ? ['a IA'] : []), ...(yearlyTipsOn() ? ['as dicas'] : [])])} param.`)}${more('where', () => ['foto_lado', ...(iaOn() ? ['uso_ia_dias'] : [])].map(numberChoice))}</section>
    ${owner ? html`<section class="card" id="zerar">${moreHeader('trash', 'Começar do zero')}
      ${moreLead('Apaga os lançamentos, os fixos, os investimentos, os bancos, os benefícios, a conversa com a IA e as faturas do e-mail para conferir. As configurações ficam. Antes, o GerencIA guarda uma cópia em Versões anteriores.')}
      <button class="btn risk" data-a="apagar-tudo">${ic('trash')}Apagar tudo</button></section>` : ''}`;
}
const sizeTxt = n => n >= 1048576 ? `${(n / 1048576).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;

// a lista para a janela, um pedido de cada vez; o que não veio (sem conexão) fica escrito nela (FALTA), e não «Nenhum backup»
export function requestBackups() {
  if (S.backups != null || S.bkPedido) return;
  S.bkPedido = true;
  MISSING.delete('backups');
  api.backups().then(b => { S.backups = b; if (backupNote()) render(); }, e => wasMissing('backups', e, requestBackups)).then(() => { S.bkPedido = false; if (TOP_SHEET) renderSheet(); });
}
export function openBackups() {
  openSheet(() => {
    const bks = S.backups && S.backups.backups;
    return {
      titulo: 'Backups', icone: 'archive',
      corpo: !DEMO && bks == null ? missingDialog('backups') || html`<p style="color:var(--muted)">Carregando…</p>`
        : !(bks || []).length ? html`<p style="color:var(--muted)">Nenhum backup. Toque em Criar backup.</p>`
          : chunks(bks.slice(0, 10).map(b => {
            const dt = new Date(b.quando);
            return html`<div class="version-row bk-row"><div><b>${fData(dt)} às ${dt.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}</b><span>${sizeTxt(b.tamanho)} · ${b.nome}</span></div>
              <button class="btn small" data-a="bk-restaurar" data-v="${b.nome}">${ic('archive-restore', 'ic-s')}Restaurar</button></div>`;
          })),
    };
  });
  if (!DEMO) requestBackups();
}

/* --------- versões */
// O Começar do zero conta tudo o que sai
export const countedEntries = d => d.lancamentos.filter(l => !l.pulado).length;
export function whatGoesOut(d) {
  const l = [[countedEntries(d), 'lançamento', 'lançamentos'], [d.recorrencias.length, 'fixo', 'fixos'], [d.investimentos.length, 'investimento', 'investimentos'],
    [d.bancos.length, 'banco', 'bancos'], [d.beneficios.length, 'benefício', 'benefícios'], [d.metas.length, 'oportunidade', 'oportunidades'], [d.cofrinhos.length, 'cofrinho', 'cofrinhos'], [d.financiamentos.length, 'financiamento', 'financiamentos']].filter(x => x[0]).map(x => plural(...x));
  if (d.horas.length) l.push('as horas lançadas');
  return l.length ? `${l.length === 1 && /^1 /.test(l[0]) ? 'Sai' : 'Saem'} ${joinAnd(l)}.` : 'Não há nada cadastrado.';
}
// e cada versão diz o que tem dentro: os lançamentos primeiro
const whatIsThere = v => [v.lancamentos && plural(v.lancamentos, 'lançamento', 'lançamentos'), v.investimentos && plural(v.investimentos, 'investimento', 'investimentos'), v.investimentos && brl(v.total, 0)].filter(Boolean);
export function openVersions() {
  let itemList = null;
  const askFor = () => api.versoes().then(l => { itemList = l; }, e => wasMissing('versoes', e, askFor)).then(() => { if (TOP_SHEET) renderSheet(); });
  MISSING.delete('versoes');
  openSheet(() => ({
    titulo: 'Versões anteriores',
    corpo: itemList == null ? missingDialog('versoes') || html`<p style="color:var(--muted)">Carregando…</p>`
      : !itemList.length ? html`<p style="color:var(--muted)">Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.</p>`
        : chunks(itemList.map(v => {
          const q = v.quando ? new Date(v.quando) : null;
          const reason = { 'antes-de-importar': 'antes de importar', 'antes-de-restaurar': 'antes de restaurar', 'antes-de-apagar': 'antes de começar do zero', 'ficou-de-fora': 'de quando o GerencIA estava numa versão antiga' }[v.motivo] || 'automática';
          return html`<div class="version-row"><div><b>${q ? fData(q) + ' às ' + q.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : v.nome}</b>
            <span>${merge([...(whatIsThere(v).length ? whatIsThere(v) : ['vazia']), reason])}</span></div>
            <button class="btn small" data-a="restaurar" data-v="${v.nome}">${ic('archive-restore', 'ic-s')}Restaurar</button></div>`;
        })),
  }));
  askFor();
}
