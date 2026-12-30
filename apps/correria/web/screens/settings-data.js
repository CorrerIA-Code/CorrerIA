/* Configurações › Dados: exportar, importar, backups e versões. */
import { api, carregar, pedir } from "../api/server.js";
import { ic } from "../components/icons.js";
import { FALTOU, veio } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab, tituloLinha } from "../core/theme.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { attrs, html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { DE_FORA } from "./google-outlook.js";
import { dataCurta } from "./settings-messages.js";
import { naoAbriu } from "./settings.js";

/* ---------- Configurações › Dados e Aparência (como nos outros apps) */
// Configurações › Dados, na ordem da família: Exportar › Backup na pasta share › Tabelas › Importar › Versões anteriores › Onde ficam os dados › Começar do
// zero. O arquivo leva tudo (o token, a chave secreta e as conversas).
export function carregarDados() {
  return pedir('dados').then(r => { S.dados = r; veio('dados'); render(); }).catch(err => { S.dados = S.dados || { backups: [], versoes: [] }; FALTOU.dados = err; render(); });
}
const tamanho = n => n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB';
// a confirmação fica no lugar do botão: Cancelar e o botão que faz, lado a lado: o Apagar da confirmação em vermelho (e o Desconectar
// todas). O Apagar do pé de uma janela que edita (o quadro, a ronda): só a lixeira, à esquerda do Salvar, com o nome no aria-label e no
// title (como no OdisseIA e no InventarIA)
export const apagarPe = (v, nome) => html`<button class="btn perigo so-ic" data-a="dados-pedir" data-v="${v}" aria-label="${nome}" title="${nome}">${ic('trash', 'ic-s')}</button>`;
export const confirma = (id, texto, icone, rotuloBotao, dados2) => html`<div class="dados-conf"><p>${texto}</p><div class="dados-acoes dois">
      <button class="btn out" data-a="dados-cancelar">${ic('x', 'ic-s')}Cancelar</button>
      <button class="btn ${/^(Apagar|Desconectar)/.test(rotuloBotao) ? 'perigo' : 'pri'}" data-a="${id}" ${attrs(dados2 || null)}>${ic(icone, 'ic-s')}${rotuloBotao}</button></div></div>`;
// a data «às» hora em negrito; embaixo, o tamanho e o arquivo (backup) ou o porquê (versão)
const dataAs = iso => dataCurta(iso).replace(' ', ' às ');
const menosIas = () => ((S.dados || {}).ias_ficam ? ', menos as IAs conectadas' : '');  // A que foi desconectada não volta
export function listaZips(origem, lista) {
  return html`<ul class="zips">${lista.map(x => {
    const chave = `${origem}:${x.nome}`;
    return html`<li><span><b>${dataAs(x.em)}</b><small>${tamanho(x.tamanho)} · ${origem === 'backup' ? x.nome : (x.motivo || 'automática')}</small></span>
        ${S.confirma === chave ? '' : html`<button class="btn out peq" data-a="dados-pedir" data-v="${chave}">${ic('archive-restore', 'ic-s')}Restaurar</button>`}
        ${S.confirma === chave ? confirma('dados-restaurar', `${origem === 'backup' ? 'Restaurar este backup' : 'Restaurar esta versão'}? Troca tudo o que há agora${menosIas()}.`, 'archive-restore', 'Restaurar', { 'data-origem': origem, 'data-nome': x.nome }) : ''}</li>`;
  })}</ul>`;
}
// O que muda por decisão de fora, que o servidor busca sozinho (o data/tables.py)
const tablesCard = () => html`<section class="card" id="tabelas">${cab('sheet', 'Tabelas')}
        <p class="lead">O que muda por decisão de fora. O CorrerIA busca a versão nova sozinho.</p>
        ${((S.dados || {}).tables || []).map(t => html`<div class="exp-linha"><span class="exp-ic">${ic('sheet', 'ic-s')}</span><div><b>${t.nome}</b><small>Conferida em ${t.conferida.split('-').reverse().join('/')}. <a href=${t.fonte} target="_blank" rel="noopener noreferrer" aria-label="Ver a fonte: ${t.nome}">Ver a fonte</a></small></div></div>`)}
        <div class="dados-acoes"><button class="btn out" data-a="tables-refresh" ?disabled=${!!S.tablesBusy}>${ic('refresh', 'ic-s')}${S.tablesBusy ? 'Buscando…' : 'Atualizar agora'}</button></div></section>`;
export function refreshTables() {
  S.tablesBusy = true;
  render();
  return api.post('tables/refresh', {}).then(({ changed, failed, tables }) => {
    S.dados = { ...S.dados, tables };
    toast(failed ? 'Não consegui buscar agora. Continua valendo a tabela que está aqui.' : changed.length ? `Tabela nova: ${changed.join(', ')}` : 'As tabelas já estão em dia');
    return carregar();  // o custo e a lista de modelos, com o preço novo
  }).catch(err => toast(err.message)).finally(() => { S.tablesBusy = false; render(); });
}
// Os sete cartões da família, na ordem e com os nomes de todos os apps; os backups e as versões numa janela (Ver backups, Ver versões)
export function cardDados(e) {
  // Relidos a cada vez que se entra na aba: o app cria backup e versão sozinho, e o espaço que faltava pode ter voltado
  if (!S.dadosPedidos) { S.dadosPedidos = true; carregarDados(); }
  const imp = S.importar, ruim = !!(e.dados || {}).nao_abriu, zip = html`${ic('baixar', 'ic-s')}Baixar ZIP`, bd = html`${ic('baixar', 'ic-s')}Baixar banco`, dono = administra();
  // Com os dados sem abrir, o Exportar e o Criar backup guardariam uma casa vazia: apagados, com o porquê em cima
  return html`${ruim ? html`<section class="card" id="nao-abriu">${cab('alert', 'Os dados não abriram')}
        <p class="lead">${naoAbriu()}</p>
        <p class="lead">Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma cópia vazia.</p></section>
      ` : e.sem_banco ? html`<section class="card" id="sem-banco">${cab('alert', 'Os dados não mudaram de lugar')}
        <p class="lead">Não consegui passar os dados para o banco. Nada se perdeu: o CorrerIA continua com os arquivos de antes. Confira o espaço livre e reinicie o CorrerIA.</p></section>
      ` : ''}<section class="card" id="exportar">${cab('baixar', 'Exportar')}
        <p class="lead">O ZIP leva as configurações, as conversas e as suas chaves (WhatsApp, Claude, Gemini, ChatGPT, OpenRouter e YouTube): guarde como uma senha. ${(e.agendas || {}).disponivel ? 'O Gemini Notebook, a Conta do Google e a do Outlook, você liga de novo.' : 'O Gemini Notebook e a Conta do Google, você liga de novo.'}${(e.rastreio || {}).ligado ? ' A chave do Rastreio de encomendas, você cola de novo.' : ''}${(e.telegram || {}).bot ? ' O token do Telegram, você cola de novo, e liga cada pessoa outra vez.' : ''}</p>
        <div class="exp-linha"><span class="exp-ic">${ic('arquivo', 'ic-s')}</span><div><b>Tudo (ZIP)</b><small>As configurações, as conversas, as rondas e o Uso da IA.</small></div>
          ${ruim ? html`<button class="btn out" disabled>${zip}</button>` : html`<a class="btn out" href="api/dados/exportar" download>${zip}</a>`}</div>
        ${dono ? html`<div class="exp-linha"><span class="exp-ic">${ic('database', 'ic-s')}</span><div><b>Banco de dados (SQLite)</b><small>Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.</small></div>
          ${ruim ? html`<button class="btn out" disabled>${bd}</button>` : html`<a class="btn out" href="api/dados/banco" download>${bd}</a>`}</div>` : ''}</section>
      <section class="card" id="backup">${cab('archive', 'Backup na pasta share')}
        <p class="lead">Cópia completa em <code>share/correria/backups</code>. ${daCasa().backups('CorrerIA')}</p>
        <div class="dados-acoes${dono ? ' dois' : ''}"><button class="btn pri" data-a="dados-backup" ?disabled=${ruim}>${ic('archive', 'ic-s')}Criar backup</button>
          ${dono ? html`<button class="btn out" data-a="janela" data-v="backups">${ic('archive-restore', 'ic-s')}Ver backups</button>` : ''}</div>
        ${e.backup_auto && (S.dados || {}).sem_espaco ? html`<div class="status erro" role="status"><span>O backup sozinho está parado: há menos de 2&nbsp;GB livres no ${daCasa().maquina}. Libere espaço.</span></div>` : ''}
        <div class="linha-sw"><div>${tituloLinha('calendar-clock', 'Criar backup sozinho')}<span>Um por semana. Ficam os 10 últimos.</span></div>
          <button class="sw${e.backup_auto ? ' on' : ''}" data-a="backup-auto" role="switch" aria-checked="${!!e.backup_auto}" aria-label="Criar backup sozinho" ?disabled=${ruim}></button></div></section>
      ${tablesCard()}
      ${dono ? html`<section class="card" id="importar">${cab('subir', 'Importar')}
        <p class="lead">O arquivo de um Exportar ou de um backup. Troca tudo o que há agora.</p>
        ${imp ? confirma('dados-importar', `Trocar tudo pelo arquivo ${imp.nome}${menosIas()}?`, 'subir', 'Importar')
        : html`<div class="dados-acoes"><button class="btn out" data-a="dados-escolher">${ic('subir', 'ic-s')}Escolher arquivo</button></div>`}
        <input type="file" id="dados-arquivo" accept=".zip,application/zip" hidden></section>
      <section class="card" id="versoes">${cab('archive-restore', 'Versões anteriores')}
        <p class="lead">O CorrerIA guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.</p>
        <div class="dados-acoes"><button class="btn out" data-a="janela" data-v="versoes">${ic('archive-restore', 'ic-s')}Ver versões</button></div></section>` : ''}
      <section class="card" id="onde">${cab('database', 'Onde ficam os dados')}
        <p class="lead">${daCasa().dados('correria', html`Na pasta <code>/data</code> do CorrerIA, que entra no backup do Home Assistant.`)}</p>
        <p class="lead">A Memória da IA é de todos os módulos e fica na pasta share (<code>share/familia/memoria_ia.json</code>).</p></section>
      ${dono ? html`<section class="card" id="zerar">${cab('trash', 'Começar do zero')}
        <p class="lead">Apaga as conversas, as rondas feitas, as que você criou ou mudou e o Uso da IA. As configurações e as IAs conectadas ficam. ${(e.google || {}).ligado ? 'A Conta do Google sai, e as planilhas continuam no seu Drive. ' : (e.emails || {}).on ? 'A Conta do Google sai. ' : ''}${DE_FORA.some(x => ((e.agendas || {})[x.id] || {}).on) ? 'As agendas e as listas do Google e do Outlook saem do site e continuam lá. ' : ''}${(e.emails || {}).on ? 'Os E-mails do governo desligam. ' : ''}${(e.rastreio || {}).ligado ? 'O Rastreio de encomendas sai, com a lista e a chave. ' : ''}${(e.paginas || {}).ligado ? 'As páginas vigiadas saem. ' : ''}${(e.assuntos || {}).ligado ? 'Os assuntos acompanhados saem. ' : ''}Antes, o CorrerIA guarda uma cópia em Versões anteriores.</p>
        ${S.confirma === 'zerar' ? confirma('dados-zerar', 'Apagar tudo, menos as configurações?', 'trash', 'Apagar tudo')
        : html`<div class="dados-acoes"><button class="btn perigo" data-a="dados-pedir" data-v="zerar">${ic('trash', 'ic-s')}Apagar tudo</button></div>`}</section>` : ''}`;
}
