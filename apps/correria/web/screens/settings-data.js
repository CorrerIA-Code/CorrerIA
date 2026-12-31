/* Configurações › Dados: exportar, importar, backups e versões. */
import { api, load, askFor } from "../api/server.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, came } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, rowTitle } from "../core/theme.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { attrs, html, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { backupEvery, numberFields, USAGE_NUMBERS } from "../shared/number-field.js";
import { action } from "../api/server.js";
import { OUTSIDE } from "./google-outlook.js";
import { shortDate } from "./settings-messages.js";
import { didNotOpen } from "./settings.js";

// quantas cópias guardar, de quanto em quanto tempo e quanto deixar livre
export const numberLook = { field: 'form-field', group: 'chips-time', choice: 'chip', other: 'ch-ed-new round-other', input: 'inp', error: 'status error', label: (icon, title) => rowTitle(icon, title), ic: name => ic(name, 'ic-s'), redraw: () => render(),
    arrow: () => ic('chev', 'ic-s arrow'), box: fields => html`<div class="sub-box">${fields}</div>` };
export const COPIES = numberFields({ html, live: valorVivo, save: (key, n) => action('config', { [key]: n }, 'Salvo'),
  look: numberLook });

/* ---------- Configurações › Dados e Aparência (como nos outros apps) */
// Configurações › Dados, na ordem da família: Exportar › Backup na pasta share › Tabelas › Importar › Versões anteriores › Onde ficam os dados › Começar do
// zero. O arquivo leva tudo (o token, a chave secreta e as conversas).
export function loadData() {
  return askFor('dados').then(r => { S.dados = r; came('dados'); render(); }).catch(err => { S.dados = S.dados || { backups: [], versoes: [] }; WAS_MISSING.dados = err; render(); });
}
const dimension = n => n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB';
// a confirmação fica no lugar do botão: Cancelar e o botão que faz, lado a lado: o Apagar da confirmação em vermelho (e o Desconectar
// todas). O Apagar do pé de uma janela que edita (o quadro, a ronda): só a lixeira, à esquerda do Salvar, com o nome no aria-label e no
// title (como no OdisseIA e no InventarIA)
export const deleteFooter = (v, name) => html`<button class="btn risk only-ic" data-a="dados-pedir" data-v="${v}" aria-label="${name}" title="${name}">${ic('trash', 'ic-s')}</button>`;
export const confirms = (id, text, iconName, buttonLabel, data2) => html`<div class="data-confirm"><p>${text}</p><div class="data-actions two-cols">
      <button class="btn out" data-a="dados-cancelar">${ic('x', 'ic-s')}Cancelar</button>
      <button class="btn ${/^(Apagar|Desconectar)/.test(buttonLabel) ? 'risk' : 'pri'}" data-a="${id}" ${attrs(data2 || null)}>${ic(iconName, 'ic-s')}${buttonLabel}</button></div></div>`;
// a data «às» hora em negrito; embaixo, o tamanho e o arquivo (backup) ou o porquê (versão)
const dataAs = iso => shortDate(iso).replace(' ', ' às ');
const fewerAis = () => ((S.dados || {}).ias_ficam ? ', menos as IAs conectadas' : '');  // A que foi desconectada não volta
export function zipList(origin, itemList) {
  return html`<ul class="zips">${itemList.map(x => {
    const key = `${origin}:${x.nome}`;
    return html`<li><span><b>${dataAs(x.em)}</b><small>${dimension(x.tamanho)} · ${origin === 'backup' ? x.nome : (x.motivo || 'automática')}</small></span>
        ${S.confirma === key ? '' : html`<button class="btn out small" data-a="dados-pedir" data-v="${key}">${ic('archive-restore', 'ic-s')}Restaurar</button>`}
        ${S.confirma === key ? confirms('dados-restaurar', `${origin === 'backup' ? 'Restaurar este backup' : 'Restaurar esta versão'}? Troca tudo o que há agora${fewerAis()}.`, 'archive-restore', 'Restaurar', { 'data-origem': origin, 'data-nome': x.nome }) : ''}</li>`;
  })}</ul>`;
}
// O que muda por decisão de fora, que o servidor busca sozinho (o data/tables.py)
const tablesCard = () => html`<section class="card" id="tabelas">${hdr('sheet', 'Tabelas')}
        <p class="lead">Preços e outros valores que mudam de fora. O CorrerIA atualiza sozinho.</p>
        ${((S.dados || {}).tables || []).map(t => html`<div class="export-line"><div><b>${ic('sheet', 'ic-s')}${t.nome}</b><small>Conferida em ${t.conferida.split('-').reverse().join('/')}. <a class="site" href=${t.fonte} target="_blank" rel="noopener noreferrer" aria-label="Ver a fonte: ${t.nome}">Ver a fonte</a></small></div></div>`)}
        <div class="data-actions"><button class="btn out" data-a="tables-refresh" ?disabled=${!!S.tablesBusy}>${ic('refresh', 'ic-s')}${S.tablesBusy ? 'Buscando…' : 'Atualizar agora'}</button></div></section>`;
export function refreshTables() {
  S.tablesBusy = true;
  render();
  return api.post('tables/refresh', {}).then(({ changed, failed, tables }) => {
    S.dados = { ...S.dados, tables };
    toast(failed ? 'Não consegui buscar agora. Continua valendo a tabela que está aqui.' : changed.length ? `Tabela nova: ${changed.join(', ')}` : 'As tabelas já estão em dia');
    return load();  // o custo e a lista de modelos, com o preço novo
  }).catch(err => toast(err.message)).finally(() => { S.tablesBusy = false; render(); });
}
// Os sete cartões da família, na ordem e com os nomes de todos os apps; os backups e as versões numa janela (Ver backups, Ver versões)
export function dataCard(e) {
  // Relidos a cada vez que se entra na aba: o app cria backup e versão sozinho, e o espaço que faltava pode ter voltado
  if (!S.dadosPedidos) { S.dadosPedidos = true; loadData(); }
  const imp = S.importar, bad = !!(e.dados || {}).nao_abriu, zip = html`${ic('baixar', 'ic-s')}Baixar ZIP`, bd = html`${ic('baixar', 'ic-s')}Baixar banco de dados`, owner = manages();
  // Com os dados sem abrir, o Exportar e o Criar backup guardariam uma casa vazia: apagados, com o porquê em cima
  return html`${bad ? html`<section class="card" id="nao-abriu">${hdr('alert', 'Os dados não abriram')}
        <p class="lead">${didNotOpen()}</p>
        <p class="lead">Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma cópia vazia.</p></section>
      ` : e.sem_banco ? html`<section class="card" id="sem-banco">${hdr('alert', 'Os dados não mudaram de lugar')}
        <p class="lead">Não consegui atualizar onde os dados ficam guardados. Nada se perdeu. Confira o espaço livre e reinicie o CorrerIA.</p></section>
      ` : ''}<section class="card" id="exportar">${hdr('baixar', 'Exportar')}
        <p class="lead">O ZIP leva as configurações, as conversas e as suas chaves (WhatsApp, Claude, Gemini, ChatGPT, OpenRouter e YouTube): guarde como uma senha. ${(e.agendas || {}).disponivel ? 'O Gemini Notebook, a Conta do Google e a do Outlook, você liga de novo.' : 'O Gemini Notebook e a Conta do Google, você liga de novo.'}${(e.rastreio || {}).ligado ? ' A chave do Rastreio de encomendas, você cola de novo.' : ''}${(e.telegram || {}).bot ? ' O token do Telegram, você cola de novo, e liga cada pessoa outra vez.' : ''}</p>
        <div class="export-line"><div><b>${ic('archive', 'ic-s')}Tudo (ZIP)</b><small>As configurações, as conversas, as rondas e o Uso da IA.</small></div>
          ${bad ? html`<button class="btn out" disabled>${zip}</button>` : html`<a class="btn out" href="api/dados/exportar" download>${zip}</a>`}</div>
        ${owner ? html`<div class="export-line"><div><b>${ic('database', 'ic-s')}Banco de dados (SQLite)</b><small>Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.</small></div>
          ${bad ? html`<button class="btn out" disabled>${bd}</button>` : html`<a class="btn out" href="api/dados/banco" download>${bd}</a>`}</div>` : ''}</section>
      <section class="card" id="backup">${hdr('archive', 'Backup na pasta share')}
        <p class="lead">Cópia completa em <code>share/correria/backups</code>. ${ofHome().backups('CorrerIA')}</p>
        <div class="data-actions${owner ? ' two-cols' : ''}"><button class="btn pri" data-a="dados-backup" ?disabled=${bad}>${ic('archive', 'ic-s')}Criar backup</button>
          ${owner ? html`<button class="btn out" data-a="janela" data-v="backups">${ic('archive-restore', 'ic-s')}Ver backups</button>` : ''}</div>
        ${e.backup_auto && (S.dados || {}).sem_espaco ? html`<div class="status error" role="status"><span>O backup sozinho está parado: falta espaço livre no ${ofHome().maquina}. Libere espaço.</span></div>` : ''}
        <div class="line-sw"><div>${rowTitle('calendar-clock', 'Criar backup sozinho')}<span>${backupEvery(e.backup_dias)}</span></div>
          <button class="sw${e.backup_auto ? ' on' : ''}" data-a="backup-auto" role="switch" aria-checked="${!!e.backup_auto}" aria-label="Criar backup sozinho" ?disabled=${bad}></button></div>
        ${COPIES.backup(e, e.backup_auto)}</section>
      ${tablesCard()}
      ${owner ? html`<section class="card" id="importar">${hdr('subir', 'Importar')}
        <p class="lead">O arquivo de um Exportar ou de um backup. Troca tudo o que há agora.</p>
        ${imp ? confirms('dados-importar', `Trocar tudo pelo arquivo ${imp.nome}${fewerAis()}?`, 'subir', 'Importar')
        : html`<div class="data-actions"><button class="btn out" data-a="dados-escolher">${ic('subir', 'ic-s')}Escolher arquivo</button></div>`}
        <input type="file" id="data-file" accept=".zip,application/zip" hidden></section>
      <section class="card" id="versoes">${hdr('archive-restore', 'Versões anteriores')}
        <p class="lead">O CorrerIA guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.</p>
        <div class="data-actions"><button class="btn out" data-a="janela" data-v="versoes">${ic('archive-restore', 'ic-s')}Ver versões</button></div>
        ${COPIES.versions(e)}</section>` : ''}
      <section class="card" id="onde">${hdr('database', 'Onde ficam os dados')}
        <p class="lead">${ofHome().dados('correria', html`Dentro do CorrerIA. Entram no backup do Home Assistant.`)}</p>
        ${e.ia_on === false ? '' : html`<p class="lead">A Memória da IA é de todos os módulos e fica na pasta share (<code>share/familia/memoria_ia.json</code>).</p>`}${e.ia_on === false ? '' : COPIES.of('where', USAGE_NUMBERS, e)}</section>
      ${owner ? html`<section class="card" id="zerar">${hdr('trash', 'Começar do zero')}
        <p class="lead">Apaga as conversas, as rondas feitas, as que você criou ou mudou e o Uso da IA. As configurações e as IAs conectadas ficam. ${(e.google || {}).ligado ? 'A Conta do Google sai, e as planilhas continuam no seu Drive. ' : (e.emails || {}).on ? 'A Conta do Google sai. ' : ''}${OUTSIDE.some(x => ((e.agendas || {})[x.id] || {}).on) ? 'As agendas e as listas do Google e do Outlook saem do site e continuam lá. ' : ''}${(e.emails || {}).on ? 'Os E-mails do governo desligam. ' : ''}${(e.rastreio || {}).ligado ? 'O Rastreio de encomendas sai, com a lista e a chave. ' : ''}${(e.paginas || {}).ligado ? 'As páginas vigiadas saem. ' : ''}${(e.assuntos || {}).ligado ? 'Os assuntos acompanhados saem. ' : ''}Antes, o CorrerIA guarda uma cópia em Versões anteriores.</p>
        ${S.confirma === 'zerar' ? confirms('dados-zerar', 'Apagar tudo, menos as configurações?', 'trash', 'Apagar tudo')
        : html`<div class="data-actions"><button class="btn risk" data-a="dados-pedir" data-v="zerar">${ic('trash', 'ic-s')}Apagar tudo</button></div>`}</section>` : ''}`;
}
