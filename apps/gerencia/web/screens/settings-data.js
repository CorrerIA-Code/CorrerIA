/* Configurações › Dados: exportar, importar, backups e versões. */
import { FALTA, faltaJanela, faltou } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { linhaChave, maisCab, maisLead, tituloLinha } from "../components/search.js";
import { FOLHA, abrirFolha, pintarFolha } from "../components/sheet.js";
import { DEMO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { brl, esc, fData, junta, plural } from "../helpers/format.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { naoAbriu } from "./home.js";
import { juntarE } from "./saving-tips.js";

/* --------- Dados */
// Embaixo dos botões do backup, por que ele não sai: a pasta que não deixa gravar ou, com o Criar backup sozinho ligado, menos de 2 GB livres
// (S.backups: a resposta do api/backups)
const SEM_SHARE = () => window.appsDoSite.casa().semPasta('GerencIA');
const semShare = () => !!S.backups && S.backups.disponivel === false;
function notaBackup() {
  const t = semShare() ? SEM_SHARE() : S.backups && S.backups.sem_espaco && S.d.ajustes.backup_auto !== false
    ? `O backup sozinho está parado: há menos de 2\u00a0GB livres no ${daCasa().maquina}. Libere espaço.` : '';
  return t && `<p class="nota bk-nota">${t}</p>`;
}
export function maisDados() {
  // Exportar como no InventarIA, no ResolvIA e no CronologIA: uma linha por arquivo, o que ele tem e o botão
  // 1.192.0: com os dados que não abriram, o Exportar e o Criar backup guardariam a casa vazia: desligados, com o porquê em cima
  const ruim = S.d.dados.nao_abriu, dono = administra(), naoFaz = ruim || semShare();
  const criar = `<button class="btn pri" data-a="backup"${naoFaz ? ' disabled' : ''}>${ic('archive')}Criar backup</button>`;
  const exp = (fmt, icone, titulo, texto, rotulo) => `<li><div class="ot">${tituloLinha(icone, titulo)}<span>${texto}</span></div>${DEMO || ruim
    ? `<button class="btn peq" data-a="demo-arq"${ruim ? ' disabled' : ''}>${ic('download', 'ic-s')}${rotulo}</button>`
    : `<a class="btn peq" href="api/export/${fmt}" download>${ic('download', 'ic-s')}${rotulo}</a>`}</li>`;
  return `${ruim ? `<section class="card" id="nao-abriu">${maisCab('alert', 'Os dados não abriram')}
      ${maisLead(naoAbriu())}${maisLead('Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma cópia vazia.')}</section>
    ` : ''}${S.d.dados.sem_banco && !ruim ? `<section class="card" id="sem-banco">${maisCab('alert', 'Os dados não mudaram de lugar')}
      ${maisLead('Não consegui passar os dados para o banco. Nada se perdeu: o app continua com os arquivos de antes. Confira o espaço livre e reinicie o GerencIA.')}</section>
    ` : ''}<section class="card" id="exportar">${maisCab('download', 'Exportar')}
            <ul class="opts">
        ${exp('lancamentos', 'receipt', 'Lançamentos (CSV)', 'Um lançamento por linha, para Excel ou Google Planilhas.', 'Baixar CSV')}
        ${exp('csv', 'trend', 'Investimentos (CSV)', 'Um investimento por linha.', 'Baixar CSV')}
        ${exp('json', 'braces', 'Dados completos (JSON)', 'Todos os campos.', 'Baixar JSON')}
        ${exp('zip', 'archive', 'Tudo (ZIP)', `Dados, planilhas e imagens.${dono ? ' É o que o Importar traz de volta.' : ''} As chaves das Integrações não vão junto.`, 'Baixar ZIP')}
        ${dono ? exp('banco', 'database', 'Banco de dados (SQLite)', 'Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.', 'Baixar banco') : ''}
      </ul></section>
    <section class="card" id="backup">${maisCab('archive', 'Backup na pasta share')}
      ${maisLead('Cópia completa em <code>share/gerencia</code>. ' + daCasa().backups('GerencIA'))}
      ${dono ? `<div class="btns-2 bk-acoes">${criar}<button class="btn" data-a="ver-backups">${ic('archive-restore')}Ver backups</button></div>` : criar}
      ${notaBackup()}${linhaChave('backup_auto', S.d.ajustes.backup_auto !== false, 'Criar backup sozinho', 'Um por semana. Ficam os 10 últimos.', undefined, naoFaz)}</section>
    ${dono ? `<section class="card" id="importar">${maisCab('upload', 'Importar')}
      ${maisLead('Um .zip ou .json exportado pelo GerencIA. Antes, o app guarda uma cópia do que existe hoje.')}
      <button class="btn" data-a="importar">${ic('upload')}Escolher arquivo</button></section>
    <section class="card" id="versoes">${maisCab('archive-restore', 'Versões anteriores')}
      ${maisLead('O app guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.')}
      <button class="btn" data-a="versoes">${ic('archive-restore')}Ver versões</button></section>` : ''}
    <section class="card" id="onde">${maisCab('database', 'Onde ficam os dados')}
      ${maisLead(daCasa().dados('gerencia', 'Na pasta <code>/data</code> do app, que entra no backup do Home Assistant.') + ' Sem internet, só os índices, a IA e as dicas param.')}</section>
    ${dono ? `<section class="card" id="zerar">${maisCab('trash', 'Começar do zero')}
      ${maisLead('Apaga os lançamentos, os fixos, os investimentos, os bancos, os benefícios, a conversa com a IA e as faturas do e-mail para conferir. As configurações ficam. Antes, o app guarda uma cópia em Versões anteriores.')}
      <button class="btn perigo" data-a="apagar-tudo">${ic('trash')}Apagar tudo</button></section>` : ''}`;
}
const tamanhoTxt = n => n >= 1048576 ? `${(n / 1048576).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;

// a lista para a janela, um pedido de cada vez; o que não veio (sem conexão) fica escrito nela (FALTA), e não «Nenhum backup»
export function pedirBackups() {
  if (S.backups != null || S.bkPedido) return;
  S.bkPedido = true;
  FALTA.delete('backups');
  api.backups().then(b => { S.backups = b; if (notaBackup()) render(); }, e => faltou('backups', e, pedirBackups)).then(() => { S.bkPedido = false; if (FOLHA) pintarFolha(); });
}
export function abrirBackups() {
  abrirFolha(() => {
    const bks = S.backups && S.backups.backups;
    return {
      titulo: 'Backups', icone: 'archive',
      corpo: !DEMO && bks == null ? faltaJanela('backups') || '<p style="color:var(--muted)">Carregando…</p>'
        : !(bks || []).length ? '<p style="color:var(--muted)">Nenhum backup. Toque em Criar backup.</p>'
          : bks.slice(0, 10).map(b => {
            const dt = new Date(b.quando);
            return `<div class="versao-row bk-row"><div><b>${fData(dt)} às ${dt.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}</b><span>${tamanhoTxt(b.tamanho)} · ${esc(b.nome)}</span></div>
              <button class="btn peq" data-a="bk-restaurar" data-v="${esc(b.nome)}">${ic('archive-restore', 'ic-s')}Restaurar</button></div>`;
          }).join(''),
    };
  });
  if (!DEMO) pedirBackups();
}

/* --------- versões */
// O Começar do zero conta tudo o que sai (antes, só os investimentos e os bancos: quem usa só o Caixa lia «0 e 0»)
export const lancsContados = d => d.lancamentos.filter(l => !l.pulado).length;
export function oQueSai(d) {
  const l = [[lancsContados(d), 'lançamento', 'lançamentos'], [d.recorrencias.length, 'fixo', 'fixos'], [d.investimentos.length, 'investimento', 'investimentos'],
    [d.bancos.length, 'banco', 'bancos'], [d.beneficios.length, 'benefício', 'benefícios'], [d.metas.length, 'oportunidade', 'oportunidades'], [d.cofrinhos.length, 'cofrinho', 'cofrinhos'], [d.financiamentos.length, 'financiamento', 'financiamentos']].filter(x => x[0]).map(x => plural(...x));
  if (d.horas.length) l.push('as horas lançadas');
  return l.length ? `${l.length === 1 && /^1 /.test(l[0]) ? 'Sai' : 'Saem'} ${juntarE(l)}.` : 'Não há nada cadastrado.';
}
// e cada versão diz o que tem dentro: os lançamentos primeiro
const oQueTem = v => [v.lancamentos && plural(v.lancamentos, 'lançamento', 'lançamentos'), v.investimentos && plural(v.investimentos, 'investimento', 'investimentos'), v.investimentos && brl(v.total, 0)].filter(Boolean);
export function abrirVersoes() {
  let lista = null;
  const pedir = () => api.versoes().then(l => { lista = l; }, e => faltou('versoes', e, pedir)).then(() => { if (FOLHA) pintarFolha(); });
  FALTA.delete('versoes');
  abrirFolha(() => ({
    titulo: 'Versões anteriores',
    corpo: lista == null ? faltaJanela('versoes') || '<p style="color:var(--muted)">Carregando…</p>'
      : !lista.length ? '<p style="color:var(--muted)">Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.</p>'
        : lista.map(v => {
          const q = v.quando ? new Date(v.quando) : null;
          const motivo = { 'antes-de-importar': 'antes de importar', 'antes-de-restaurar': 'antes de restaurar', 'antes-de-apagar': 'antes de começar do zero', 'ficou-de-fora': 'de quando o app estava numa versão antiga' }[v.motivo] || 'automática';
          return `<div class="versao-row"><div><b>${q ? fData(q) + ' às ' + q.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : esc(v.nome)}</b>
            <span>${junta([...(oQueTem(v).length ? oQueTem(v) : ['vazia']), motivo])}</span></div>
            <button class="btn peq" data-a="restaurar" data-v="${esc(v.nome)}">${ic('archive-restore', 'ic-s')}Restaurar</button></div>`;
        }).join(''),
  }));
  pedir();
}
