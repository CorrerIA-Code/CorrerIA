/* As faturas por e-mail e o Open Finance. */
import { missingCard, wasMissing, whenToReturn } from "../api/server.js";
import { shortWhen } from "../components/ai-usage.js";
import { ic } from "../components/date-field.js";
import { noAccent } from "../components/photos.js";
import { iaOn, keyRow, moreHeader, fieldLabel, rowTitle } from "../components/search.js";
import { TOP_SHEET, openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { AIS } from "../components/voice.js";
import { $, DEMO } from "../core/constants.js";
import { goTo, render } from "../core/render.js";
import { api, freshState, persist } from "../core/save.js";
import { S } from "../core/state.js";
import { KEYS_SOLO, onlyAdminNote } from "../core/theme.js";
import { accountOf, materialize, ymFrom, ymToday } from "../helpers/cash-math.js";
import { brl, clone, fData, fDataC, today, merge, pData, plural, uid } from "../helpers/format.js";
import { appPasswordProvider, isWholeEmail, noPasswordText, providerOf, refusesPassword } from "../helpers/mail-providers.js";
import { site } from "../shared/ai-usage.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { attrs, classes, asText, html, doMerge, live, nothing, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { openIA, aiRead, aiResult, withoutStatementPayments } from "./ai-reader.js";
import { breakEnd, collapsed } from "./bank-form.js";
import { numberChoice } from "../components/number-choice.js";
import { learnedNotices, noticeText } from "./bank-notices.js";

const RECEIVED_SHOWN = 5;  // antes do Ver mais
import { activeRecurrings } from "./cash-categories.js";
import { NAME } from "../shared/text-sizes.js";

/* --------- Faturas por e-mail: a integração IMAP do Home Assistant (o Gmail, com uma senha de app) avisa cada e-mail
   novo; o servidor pega o PDF da fatura, abre com as Senhas dos PDFs e lê com a IA. A fatura lida espera a conferência
   (um aviso no Início); nada é lançado sozinho. */
export const emailOn = () => S.d.ajustes.email === true && iaOn();
// a lista vale também para o que chega pelo WhatsApp (o CorrerIA): uma foto ou PDF lido fica para conferir no Início. E para as compras do
// cartão pelo aviso do banco, que não passam pela IA. E para o extrato dos bancos pelo Open Finance, também sem a IA
export const shoppingOn = () => S.d.ajustes.compras === true;
export const openFinanceOn = () => S.d.ajustes.openfinance === true;
export const pendingOn = () => shoppingOn() || openFinanceOn() || (iaOn() && (S.d.ajustes.email === true || S.d.ajustes.correria === true));
const ofPhone = it => it.origem === 'celular';
const ofBankStatement = it => it.origem === 'banco';
const doEmail = it => it.origem !== 'whatsapp' && !ofPhone(it) && !ofBankStatement(it);
const EMAIL_PEND = ['conferir', 'senha', 'lendo', 'erro'];
const EMAIL_ST = { lendo: 'Lendo…', conferir: 'Para conferir', senha: 'Precisa da senha', erro: 'Não li', fora: 'Não é fatura', feito: 'Lançada', ignorado: 'Ignorada' };
export function applyEmails(r) {
  S.emails = r;
  clearTimeout(S.emailsTimer);
  // alguma sendo lida pela IA, ou procurando na caixa de entrada: olha de novo daqui a pouco
  if (r && (r.procura || {}).rodando) S.emailsTimer = setTimeout(() => loadEmails(), 2500);
  else if (r && (r.itens || []).some(x => x.estado === 'lendo')) S.emailsTimer = setTimeout(() => loadEmails(), 4000);
  render();
  return r;
}
export function loadEmails(force) {
  if (!pendingOn()) { S.emails = null; return Promise.resolve(null); }
  if (S.emailsPedido) return S.emailsPedido;
  const failed = e => {
    if (!S.emails) wasMissing('emails', e, loadEmails); else if (e.semRede) whenToReturn('emails', () => loadEmails());
    return S.emails || null;
  };
  S.emailsPedido = api.emails(force).then(r => r, failed).then(r => { S.emailsPedido = null; return applyEmails(r); });
  return S.emailsPedido;
}
export function emailAction(action, id, msg, sights) {
  return api.emailAction(action, id, sights).then(r => { if (msg) toast(msg); return applyEmails(r); }).catch(e => toast(e.message));
}
const pendingEmails = () => (pendingOn() && S.emails && S.emails.itens ? S.emails.itens.filter(x => EMAIL_PEND.includes(x.estado) && (ofPhone(x) ? shoppingOn() : ofBankStatement(x) ? openFinanceOn() : iaOn() && (emailOn() || !doEmail(x)))) : []);
// o total e a contagem da fatura, sem o pagamento da própria fatura (fica desmarcado na conferência)
function totalEmail(it) {
  return withoutStatementPayments((it.resultado || {}).lancamentos).reduce((a, x) => a + (x.tipo === 'receita' ? -1 : 1) * (+x.valor || 0), 0);
}
function emailSummary(it) {
  if (it.estado === 'lendo') return 'lendo com IA…';
  if (it.estado === 'senha') return 'o PDF tem senha';
  if (it.estado === 'erro') return it.erro || 'não consegui ler';
  const r = it.resultado || {}, l = withoutStatementPayments(r.lancamentos), v = r.investimentos || [];
  return (r.lancamentos || []).length ? plural(l.length, 'lançamento', 'lançamentos') : plural(v.length, 'investimento', 'investimentos');
}
// no Início, junto dos avisos: cada fatura que chegou e ainda não foi lançada nem ignorada
const PENDING_SHOWN = 8;
export function emailNotices() {
  const waiting = pendingEmails(), hidden = S.ui.pendingAll ? 0 : Math.max(0, waiting.length - PENDING_SHOWN);
  const rows = waiting.slice(0, waiting.length - hidden).map(it => {
    const t = it.estado === 'conferir' ? totalEmail(it) : 0;
    const cls = it.estado === 'erro' ? ' warning' : it.estado === 'senha' ? ' neutro' : ' third';
    return { n: it.estado === 'lendo' ? 0 : 1, html: html`<button class="op" data-a="email-abrir" data-v="${it.id}" ?disabled=${it.estado === 'lendo'}><div class="op-ic${cls}">${ic(it.estado === 'senha' ? 'lock' : it.estado === 'erro' ? 'alert' : ofPhone(it) ? 'card' : ofBankStatement(it) ? 'bank' : doEmail(it) ? 'mail' : 'chat')}</div>
      <div class="op-t">${ofPhone(it) ? html`<b>Compras do cartão</b><span>Para conferir · ${emailSummary(it)}</span>`
        : ofBankStatement(it) ? (it.estado === 'erro' ? html`<b>${it.de} ${it.vence ? 'vai parar' : 'parou'}</b><span>${it.erro}</span>` : html`<b>Extrato ${it.de}</b><span>${it.assunto || 'Para conferir'} · ${emailSummary(it)}</span>`)
        : doEmail(it) ? html`<b>Fatura ${it.de || it.endereco}</b><span>Por e-mail · ${emailSummary(it)}</span>`
        : html`<b>Enviado por ${it.de}</b><span>Pelo WhatsApp · ${emailSummary(it)}</span>`}</div>
      ${t > 0 ? html`<div class="op-n">${brl(t, 0)}</div>` : ''}${it.estado === 'lendo' ? html`<span class="turnover small"></span>` : ic('chev', 'chev')}</button>` };
  });
  if (hidden) rows.push({ n: hidden, html: html`<button class="op" data-a="pending-all"><div class="op-ic third">${ic('layers')}</div><div class="op-t"><b>Mais ${hidden} para conferir</b><span>Toque para ver todos</span></div>${ic('chev', 'chev')}</button>` });
  return rows;
}
// tocar no aviso: a conferência do que a IA leu; com senha, o PDF com o campo da senha; com erro, lê de novo
export function openEmail(id) {
  const it = ((S.emails && S.emails.itens) || []).find(x => x.id === id);
  if (!it || it.estado === 'lendo') return;
  if (ofBankStatement(it) && it.estado === 'erro') { S.ui.maisAba = 'integracoes'; goTo('mais', 'openfinance', 'config'); return; }
  if (it.estado === 'erro') { emailAction('ler', id, 'Lendo de novo'); return; }
  openIA('caixa');
  Object.assign(AIS, { email: id, so: 'arquivo', celular: ofPhone(it), extrato: ofBankStatement(it), vistas: ofPhone(it) || ofBankStatement(it) ? ((it.resultado || {}).lancamentos || []).length : undefined, fixoEmail: it.resultado && it.resultado.sem_fixo ? '' : recurringFromEmail(it) }); // o fixo já foi lançado: o resto não é o fixo
  if (it.estado === 'conferir') { aiResult(clone(it.resultado)); return; }
  AIS.erro = 'Abrindo o PDF…';
  renderSheet();
  api.emailPdf(id).then(r => {
    if (!AIS || AIS.email !== id) return;
    // primeiro com as senhas cadastradas (uma pode ter entrado depois que o e-mail chegou); só pede a senha se nenhuma abrir
    Object.assign(AIS, { arquivo: { nome: r.nome, pdf: true, dataUrl: r.b64 }, pedeSenha: false, erro: '' });
    aiRead();
  }).catch(e => { if (AIS && AIS.email === id) { AIS.erro = e.message; renderSheet(); } });
}
/* O servidor de quem usa o Home Assistant vai na integração de lá */
function imapExample() {
  const p = appPasswordProvider();
  return `Adicione a integração IMAP${p ? `: no ${p.nome}, ${p.servidor}, porta ${p.porta || 993}, com uma senha de app` : ''}.`;
}
export function emailCard() {
  const a = S.d.ajustes, on = a.email === true;
  if (on && S.emails === undefined) loadEmails(true);
  const E = S.emails, fromHere = !ofHome().ha || !!((E && E.caixas) || []).length;  // Sem o Home Assistant, a caixa de entrada aberta pelo app
  let h = doMerge(html`${moreHeader('mail', 'Faturas por e-mail')}
    ${keyRow('email', on, 'Ler as faturas do e-mail', on && !fromHere && E && E.conectada ? 'Recebendo os e-mails pelo Home Assistant.' : 'A IA lê as faturas em PDF que chegam no e-mail e deixa para você conferir no Agora.')}`);
  if (!on) return html`<section class="card" id="email">${h}</section>`;
  // a conta de e-mail é a integração IMAP do Home Assistant
  const C = E ? E.contas : undefined;
  if (!E) h = doMerge(h, missingCard('emails') || html`<div class="status manual">Procurando as contas de e-mail…</div>`);
  else if (fromHere) h = doMerge(h, emailAccounts(E), searchEmail(E));
  else if (!C) h = doMerge(h, html`<div class="status manual">Não consegui ver as contas de e-mail do Home Assistant.</div>`);
  else if (!C.length) h = doMerge(h, html`<div class="status manual">Nenhuma conta de e-mail no Home Assistant. ${imapExample()}</div>`);
  else h = doMerge(h, html`<div class="status${C.every(c => c.ok) && E.conectada ? '' : ' manual'}">${C.map(c => asText(c.nome) + (c.ok ? '' : ' (com erro no Home Assistant)')).join(' · ')}${E.conectada ? '' : ' · conectando…'}</div>`,
    searchEmail(E));
  const src = a.email_de || [];
  h = doMerge(h, html`<div class="form-field email-field"><label for="email-from">${ic('user', 'ic-s')}De quem</label>
    ${src.length ? html`<div class="chips email-from">${src.map(r => html`<button class="chip on" data-a="email-de-rm" data-v="${r}" aria-label="Tirar ${r}">${r}${ic('x', 'ic-s')}</button>`)}</div>` : ''}
    <div class="email-add"><input id="email-from" class="inp" placeholder="Ex.: bancoazul.com.br" autocomplete="off" autocapitalize="off" spellcheck="false" inputmode="email" enterkeyhint="done"><button class="btn new-button" data-a="email-de-add">${ic('plus')}Adicionar</button></div>
    <div class="help-text">${src.length ? 'Só os e-mails desses remetentes.' : 'Sem nenhum, os e-mails com PDF e “fatura”, “boleto”, “recibo” ou “assinatura” no assunto.'}</div></div>`);
  // as regras: os fixos à vista; Nunca considerar e os e-mails ignorados ficam no fim, recolhidos
  const R = a.email_remetentes || [], ruleDef = r => html`<div class="email-l"><span><b>${r.de}</b>
      <small>${r.acao === 'nunca' ? 'Nunca considerar' : 'Fixo: ' + asText((S.d.recorrencias.find(x => x.id === r.fixo) || {}).descricao || 'que saiu')}</small></span>
      <button class="icbtn" data-a="email-regra-rm" data-v="${r.de}" tabindex="-1" aria-label="Tirar a regra de ${r.de}">${ic('trash', 'ic-s')}</button></div>`;
  const pinned = R.filter(r => r.acao === 'fixo'), never = R.filter(r => r.acao === 'nunca');
  h = doMerge(h, pinned.length ? html`<div class="form-field email-rules"><div class="lbl">${ic('users', 'ic-s')}Remetentes</div>${pinned.map(ruleDef)}</div>` : '');
  const allItems = ((E && E.itens) || []).filter(doEmail), L = allItems.filter(x => x.estado !== 'ignorado'), ign = allItems.filter(x => x.estado === 'ignorado'), hidden = S.ui.emailsAll ? 0 : L.length - RECEIVED_SHOWN;
  h = doMerge(h, L.length ? html`<h3 class="ai-sec">Recebidos</h3><div class="emails">${(hidden > 0 ? L.slice(0, RECEIVED_SHOWN) : L).map(emailRow)}</div>
    ${hidden > 0 ? html`<button class="link op-all" data-a="emails-all">${ic('chev', 'ic-s')}Ver mais ${hidden}</button>` : ''}` : '');
  h = doMerge(h, collapsed('email-ignorados', 'Ignorados', ign.length, html`<div class="emails">${ign.map(emailRow)}</div>`),
    collapsed('email-nunca', 'Nunca considerar', never.length, html`<div class="email-rules">${never.map(ruleDef)}</div>`));
  return html`<section class="card" id="email">${h}</section>`;
}
/* A compra do cartão pelo aviso do banco. O celular Android conta à casa o último aviso dos aplicativos que a pessoa escolheu nele; a compra aprovada
   entra no Agora, para conferir. A pessoa escolhe o sensor: o que já trouxe um aviso vem como sugestão, e os outros ficam na caixa. */
const noticeOption = (list, value, empty) => html`<option value="" .selected=${live(!value)}>${empty}</option>${list.map(x => html`<option value="${x.id}" .selected=${live(x.id === value)}>${x.name}</option>`)}`;
function noticeSensor(x, people) {
  const now = x.sumiu ? 'O sensor não existe mais. Desligue e escolha outro.' : merge([x.on ? '' : 'Sugestão', x.pessoa, x.agora ? noticeText(x.agora) : 'Sem aviso agora']);
  return html`<div class="line-sw"><div>${rowTitle('smartphone', x.nome)}<span>${now}</span></div>
      <button class="sw${x.on ? ' on' : ''}" data-a="compra-cel" data-k="${x.ent}" role="switch" aria-checked="${!!x.on}" aria-label="${x.nome}"></button></div>
    ${x.on && !x.dono && !x.sumiu && people.length ? html`<div class="form-field">${fieldLabel('user', 'De quem é', 'purchase-from-' + x.ent)}<select class="inp" id="purchase-from-${x.ent}" data-notice-owner="${x.ent}">${noticeOption(people.map(p => ({ id: p, name: p })), x.pessoa, 'Não dizer')}</select></div>` : ''}`;
}
export function chooseNoticeSensor(sensor, use, owner = '') {
  persist(d => { const { [sensor]: _, ...others } = d.ajustes.compras_sensores || {}; d.ajustes.compras_sensores = use ? { ...others, [sensor]: owner } : others; }).then(ok => { if (ok) loadEmails(); });
}
export function shoppingCard() {
  const on = shoppingOn();
  if (on && S.emails === undefined) loadEmails(true);
  const C = S.emails && S.emails.compras, L = (C && C.sensores) || [], others = (C && C.outros) || [];
  let h = doMerge(html`${moreHeader('card', 'Compras do cartão')}
    ${keyRow('compras', on, 'Trazer as compras do aviso do banco', 'A compra aprovada aparece no Agora com a loja e o valor, para você conferir.')}`);
  if (!on) return html`<section class="card" id="compras">${h}</section>`;
  if (!C) h = doMerge(h, missingCard('emails') || html`<div class="status manual">Procurando os sensores…</div>`);
  else if (!C.sensores) h = doMerge(h, html`<div class="status manual">Não consegui ver os sensores ${ofHome().ha ? 'do Home Assistant' : 'da casa'}.</div>`);
  else if (L.length || others.length) h = doMerge(h, html`<div class="sub-op">${L.map(x => noticeSensor(x, C.pessoas || []))}${others.length ? html`<div class="form-field">${fieldLabel('plus', 'Outro sensor', 'purchase-other')}<select class="inp" id="purchase-other" data-notice-sensor>${noticeOption(others.map(x => ({ id: x.ent, name: merge([x.nome, x.agora ? noticeText(x.agora).slice(0, 40) : '']) })), '', 'Escolha')}</select></div>` : ''}</div>`);
  const steps = !ofHome().ha ? html`<ol class="instructions"><li>No celular Android, no aplicativo CorrerIA, abra <b>A sua conta › Este celular › Escolher o que os módulos usam</b>.</li>
      <li>Ligue <b>Compras do cartão</b> e deixe o aplicativo ler os avisos.</li>
      <li>Em <b>Escolher os bancos</b>, marque só os aplicativos dos bancos.</li>
      <li>Depois do próximo aviso do banco, o celular aparece aqui como sugestão. Ligue a chave dele.</li></ol>` : html`<ol class="instructions"><li>No celular Android, abra o app do Home Assistant em <b>Configurações › Aplicativo complementar › Gerenciar sensores</b>.</li>
      <li>Ligue <b>Última notificação</b> e deixe o app ler os avisos.</li>
      <li>Na lista de permissão desse sensor, marque só os aplicativos dos bancos.</li>
      <li>Depois do próximo aviso do banco, o celular aparece aqui como sugestão. Ligue a chave dele.</li></ol>`;
  h = doMerge(h, numberChoice('banco_dias'), (C && C.sensores) ? (L.length ? collapsed('compras-como', 'Outro celular', 1, steps, 'plus', false) : html`<div class="instructions-box"><b>Como configurar</b>${steps}</div>`) : '', learnedNotices());
  return html`<section class="card" id="compras">${h}</section>`;
}
/* O extrato que chega sozinho, pelo Open Finance. A pessoa liga os bancos no Meu Pluggy e cola aqui as chaves e o código de cada banco; o que é novo
   entra no Agora, na conferência do extrato em arquivo. As chaves ficam no servidor (só o fim volta). */
function fieldOF(k, iconName, title, hint, secret) {
  return html`<div class="form-field">${fieldLabel(iconName, title, 'of-' + k)}
    <input class="inp" id="of-${k}" data-of="${k}" type=${secret ? 'password' : nothing} autocomplete="off" autocapitalize="off" spellcheck="false" .value=${valorVivo((S.ofRasc || {})[k] || '')} placeholder="${hint}"></div>`;
}
export function openFinanceCard() {
  const on = openFinanceOn();
  if (on && S.emails === undefined) loadEmails(true);
  const B = S.emails && S.emails.bancos, busy = S.ofBusca ? { disabled: true } : null, owner = manages();
  let h = doMerge(html`${moreHeader('bank', 'Bancos pelo Open Finance')}
    ${keyRow('openfinance', on, 'Trazer o extrato sozinho', 'O que entra e sai das contas e dos cartões aparece no Agora, para você conferir.')}`);
  if (!on) return html`<section class="card" id="openfinance">${h}</section>`;
  if (!B) return html`<section class="card" id="openfinance">${h}${missingCard('emails') || html`<div class="status manual">Carregando…</div>`}</section>`;
  const myOne = site('https://meu.pluggy.ai', 'Meu Pluggy'), code = 'O itemId, em Acesso à API';
  if (!B.tem && !owner) return html`<section class="card" id="openfinance">${h}<div class="status manual">Nenhum banco ligado.</div>${KEYS_SOLO}</section>`;
  if (!B.tem) return html`<section class="card" id="openfinance">${h}<div class="instructions-box"><b>Como configurar</b><ol class="instructions">
      <li>Abra o ${myOne}, crie a sua conta e ligue os seus bancos. A Pluggy lê o extrato com a sua autorização e passa para o GerencIA.</li>
      <li>Lá, em <b>Acesso à API</b>, ligue o acesso e escolha os bancos.</li>
      <li>Copie o Client ID, o Client Secret e o itemId de um banco e cole aqui.</li></ol></div>
    ${fieldOF('id', 'key', 'Client ID', 'Cole aqui')}${fieldOF('segredo', 'key', 'Client Secret', 'Cole aqui', true)}${fieldOF('item', 'bank', 'Código do banco', code)}
    <button class="btn out is-wide" data-a="of-salvar" ${attrs(busy)}>${ic('check')}Salvar e testar</button></section>`;
  const when = B.atualizado_em ? shortWhen(B.atualizado_em) : '';
  h = doMerge(h, html`<div class="status${B.erro || B.bancos.some(b => b.situacao !== 'ok') ? ' manual' : ''}">Chave ${B.fim}${when ? ` · atualizado ${when}` : ''}${B.erro ? html`<br>${B.erro}` : ''}</div>`);
  h = doMerge(h, (B.trocar && owner) ? html`${fieldOF('segredo', 'key', 'Client Secret', 'Cole o novo aqui', true)}<button class="btn out is-wide" data-a="of-trocar" ${attrs(busy)}>${ic('check')}Salvar e testar</button>` : '');
  h = doMerge(h, (B.bancos || []).map(b => html`<div class="of-bank"><div class="email-l"><span><b>${b.nome}</b>${b.situacao === 'ok' ? (b.ate ? html`<small>Autorizado até ${fData(pData(b.ate))}</small>` : '') : html`<small class="of-stopped">${b.situacao === 'entrar' ? html`Parou. Entre de novo no ${myOne}.` : html`Saiu do ${myOne}.${owner ? ' Ligue lá de novo e cole o código novo aqui.' : ''}`}</small>`}</span>${owner ? html`
      <button class="icbtn" data-a="of-tirar" data-v="${b.item}" tabindex="-1" aria-label="Tirar ${b.nome}">${ic('trash', 'ic-s')}</button>` : ''}</div>
    <div class="sub-op">${chunks(b.contas.map(c => { const name = c.nome + (c.final ? ' final ' + c.final : ''); return html`<div class="line-sw"><div>${rowTitle(c.cartao ? 'card' : 'wallet', name)}</div>
      <button class="sw${c.on ? ' on' : ''}" data-a="of-conta" data-k="${c.id}" role="switch" aria-checked="${!!c.on}" aria-label="${b.nome + ', ' + name}"></button></div>`; })) || html`<div class="help-text">Nenhuma conta nesse banco.</div>`}</div></div>`));
  if (!owner) return html`<section class="card" id="openfinance">${h}${B.bancos.length ? html`<button class="btn out footer" data-a="of-atualizar" ${attrs(busy)}>${ic('refresh')}Atualizar agora</button>` : ''}${KEYS_SOLO}</section>`;
  return html`<section class="card" id="openfinance">${h}<div class="form-field">${fieldLabel('plus', B.bancos.length ? 'Outro banco' : 'Código do banco', 'of-item')}
      <div class="email-add"><input id="of-item" class="inp" data-of="item" .value=${valorVivo((S.ofRasc || {}).item || '')} placeholder="${code}" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="done"><button class="btn new-button" data-a="of-item" ${attrs(busy)}>${ic('plus')}Adicionar</button></div></div>
    <div class="invest-actions footer"><button class="btn out" data-a="of-atualizar" ${attrs(busy || B.bancos.length ? null : { disabled: true })}>${ic('refresh')}Atualizar agora</button>
      <button class="btn risk" data-a="of-apagar">${ic('trash')}Tirar as chaves</button></div></section>`;
}
// espera: o que aparece enquanto a Pluggy responde; limpa: o que foi colado e já está guardado
export function openFinanceAction(body, ok, waits) {
  if (S.ofBusca) return Promise.resolve();
  S.ofBusca = true;
  if (waits) { toast(waits); render(); }
  return api.banksChange(body).then(r => {
    S.ofRasc = null;
    const b = r.bancos || {};
    S.emails = r;
    toast(b.erro || ok);
    if (!DEMO) return freshState();
  }).catch(e => toast(e.message)).then(() => { S.ofBusca = false; render(); });
}
export const draftOF = k => String(($('#of-' + k) || {}).value || '').trim();
/* As contas de e-mail sem o Home Assistant. A senha é a de app, só para isto: o app só lê, e ela não volta para a tela */
/* O servidor que vai com o Salvar: o escrito; o campo apagado volta ao do provedor */
export function chosenServer(email) {
  const field = $('#mail-servidor'), draft = String((field || S.mailRasc || {})[field ? 'value' : 'servidor'] || '').trim();
  return draft || (field && (providerOf(email) || {}).servidor) || '';
}
/* Qual senha o provedor aceita e onde ela é criada */
function passwordHint(p) {
  const kind = p.senha === 'app' ? `O ${p.nome} só aceita a senha de app.` : p.senha === 'conta' ? `O ${p.nome} usa a senha do próprio e-mail.` : `Se o ${p.nome} tiver senha de app, crie uma e use aqui. Se não, use a senha do e-mail.`;
  return html`<div class="help-text">${kind}${p.ativar ? ` Antes, ligue o IMAP nas configurações do site do ${p.nome}.` : ''}${p.pagina ? html` ${site(p.pagina, 'Criar a senha de app')}` : ''}</div>`;
}
function mailForm(bad) {
  const R = S.mailRasc || {}, email = R.email != null ? R.email : bad ? bad.nome : '', p = providerOf(email), isBad = !!bad && bad.nome === email;
  const own = R.servidor != null ? R.servidor : (isBad && bad.servidor) || '', account = !!p && p.senha === 'conta', refused = refusesPassword(p) && !own;
  const field = (k, icon, title, example, value, type, hint = '') => html`<div class="form-field">${fieldLabel(icon, title, 'mail-' + k)}
    <input class="inp" id="mail-${k}" data-mail="${k}" type="${type}" inputmode=${type === 'email' ? 'email' : nothing} autocomplete="off" autocapitalize="off" spellcheck="false" .value=${valorVivo(value || '')} placeholder="${example}">${hint}</div>`;
  const serverField = () => field('servidor', 'globe', 'Servidor IMAP', p ? p.servidor : 'imap.exemplo.com.br', own, 'text');
  const server = p || isBad ? collapsed('mail-servidor', !refused && (own || p) ? `Servidor: ${own || p.servidor}` : 'Usar outro servidor', 1, serverField, 'globe', false) : isWholeEmail(email) ? serverField() : '';
  return chunks([field('email', 'mail', 'E-mail', 'ana@exemplo.com', email, 'email'),
    refused ? html`<div class="status manual" id="mail-refused" role="status">${noPasswordText(p)}</div>` : field('senha', 'lock', account ? 'Senha do e-mail' : 'Senha de app', account ? 'Escreva aqui' : 'Cole aqui', R.senha, 'password', p ? passwordHint(p) : ''),
    server, refused ? '' : html`<button class="btn out is-wide" data-a="mail-salvar" ${attrs(S.mailBusca ? { disabled: true } : null)}>${ic('check')}Salvar e testar</button>`]);
}
function emailAccounts(E) {
  const owner = manages(), L = E.caixas || [], bad = L.find(c => c.recusada), newItem = !L.length || bad || S.mailNova;
  return chunks([L.length ? html`<div class="email-bills">${L.map(c => html`<div class="email-l"><span><b>${c.nome}</b>${c.erro ? html`<small class="of-stopped">${c.erro}</small>` : html`<small>Confere a caixa de entrada a cada 5 minutos.</small>`}</span>${owner ? html`
      <button class="icbtn" data-a="mail-tirar" data-v="${c.id}" tabindex="-1" aria-label="Tirar ${c.nome}">${ic('trash', 'ic-s')}</button>` : ''}</div>`)}</div>` : !owner ? html`<div class="status manual">Nenhuma conta de e-mail ligada.</div>` : html`<div class="instructions-box"><b>Como configurar</b><ol class="instructions">
      <li>Escreva o seu e-mail: aparece qual senha ele aceita.</li>
      <li>Se pedir senha de app, crie uma. No Gmail, ligue antes a verificação em duas etapas.</li>
      <li>Cole a senha aqui. O GerencIA só lê: nada muda na sua caixa de entrada.</li></ol></div>`,
    !owner ? onlyAdminNote('note-text before') : !newItem ? html`<button class="btn out is-wide" data-a="mail-nova">${ic('plus')}Outra conta de e-mail</button>` : mailForm(bad)]);
}
export function mailAction(body, ok, waits) {
  if (S.mailBusca) return Promise.resolve();
  S.mailBusca = true;
  if (waits) toast(waits);
  render();
  return api.emailAccount(body).then(r => { S.emails = r; S.mailRasc = null; S.mailNova = false; toast(ok); }, e => toast(e.message)).then(() => { S.mailBusca = false; render(); });
}
// Procurar faturas agora: abre os e-mails mais novos da caixa de entrada (o Home Assistant só avisa os que chegam)
function searchEmail(E) {
  if (![...(E.contas || []), ...(E.caixas || [])].some(c => c.ok)) return '';
  const P = E.procura || {};
  if (P.rodando) return html`<button class="btn out is-wide email-find" disabled>${ic('search', 'ic-s')}Procurando… ${P.vistos} de ${P.total}</button>
    <div class="help-text">${P.etapa || ''}</div>`;
  const end = !P.fim ? 'Abre os 30 e-mails mais novos e lê as faturas que achar.'
    : P.erro ? P.erro
      : P.achados ? `Achei ${plural(P.achados, 'fatura', 'faturas')} nos ${P.vistos} e-mails mais novos.`
        : P.pdfs ? `Nenhuma fatura nos ${P.vistos} e-mails mais novos; ${P.pdfs === 1 ? 'o PDF que achei está' : 'os PDFs que achei estão'} em Recebidos.`
          : `Nenhum PDF nos ${P.vistos} e-mails mais novos.`;
  return html`<button class="btn out is-wide email-find" data-a="email-procurar">${ic('search', 'ic-s')}Procurar faturas agora</button><div class="help-text">${end}</div>`;
}
function emailRow(it) {
  const read = ['fora', 'erro', 'ignorado'].includes(it.estado);
  const dt = pData(String(it.data || it.recebido_em || '').slice(0, 10)), rg = emailRule(it.endereco), fx = rg && rg.acao === 'fixo' && S.d.recorrencias.find(r => r.id === rg.fixo);
  return html`<div class="email-l"><span><b>${it.de || it.endereco}</b><small>${merge([it.assunto || it.arquivo, dt && fDataC(dt)])}</small>${fx ? html`<small class="email-fixed">${ic('repeat', 'ic-s')}${fx.descricao}</small>` : ''}</span>
    ${read ? html`<button class="btn out small" data-a="email-ler" data-v="${it.id}">${ic('ia', 'ic-s')}Ler</button>` : html`<em class="email-st st-${it.estado}">${EMAIL_ST[it.estado]}</em>`}
    <button class="icbtn" data-a="email-menu" data-v="${it.id}" aria-label="Mais de ${it.endereco || it.de || 'este e-mail'}">${ic('dots')}</button></div>`;
}
// Recebidos › ⋯: um menu com Abrir o PDF (o arquivo do e-mail, baixado e aberto pelo celular) e E-mails deste remetente (as regras), que abre por
// cima e volta para o menu no Voltar
export function openEmailMenu(id) {
  const it = ((S.emails && S.emails.itens) || []).find(x => x.id === id);
  if (!it) return;
  openSheet(() => ({
    titulo: it.de || it.endereco || 'E-mail',
    corpo: html`${it.assunto ? html`<p class="note-text email-menu-ass">${it.assunto}</p>` : ''}<div class="email-menu">
      <a class="btn is-wide" href="api/emails/arquivo?id=${encodeURIComponent(it.id)}" download="${it.arquivo || 'fatura.pdf'}" target="_blank" rel="noopener">${ic('file', 'ic-s')}Abrir o PDF</a>
      ${it.endereco ? html`<button class="btn is-wide" data-a="email-remetente" data-v="${it.id}">${ic('mail', 'ic-s')}E-mails deste remetente</button>` : ''}</div>`,
  }));
}
/* As regras por remetente (Recebidos › ⋯): Sempre é um fixo (lido todo mês; o valor vai para o fixo do mês, que pode
   ser criado ali) ou Nunca considerar (nem entra). Iguais ao emails.regra do servidor: a mais precisa vale. */
export function emailRule(address, ruleList = S.d.ajustes.email_remetentes || []) {
  const src = String(address || '').toLowerCase();
  const home = r => !!r && (src === r || src.endsWith('@' + r) || src.endsWith('.' + r));
  return ruleList.filter(r => r && home(r.de)).sort((a, b) => b.de.length - a.de.length)[0] || null;
}
export let FREM = null;
export function openSender(id) {
  const it = ((S.emails && S.emails.itens) || []).find(x => x.id === id);
  if (!it || !it.endereco) return;
  const end = it.endereco, dom = end.includes('@') ? end.split('@')[1] : '', rg = emailRule(end);
  // o nome do fixo novo: o do remetente ("Nuvem Sol <...>") ou o do domínio (nuvemsol.com → Nuvemsol)
  const name = it.de && it.de !== end ? it.de : (dom.split('.')[0] || end).replace(/^./, c => c.toUpperCase());
  FREM = { id, end, dom, estado: it.estado, de: rg ? rg.de : end, acao: rg ? rg.acao : '', fixo: (rg && rg.fixo) || '', novoNome: name.slice(0, 60), novoValor: '', erro: '',
    dia: +(pData(String(it.data || it.recebido_em || '').slice(0, 10)) || today()).getDate(), ym: ymFrom(String(it.data || it.recebido_em || '')) || ymToday() };
  openSheet(buildSender, () => { FREM = null; }, !!TOP_SHEET); // do menu do ⋯: por cima dele
}
function buildSender() {
  const f = FREM, recurrings = activeRecurrings().filter(r => r.tipo !== 'receita');
  const txt = { '': 'Lido quando o assunto fala de fatura, boleto, recibo ou assinatura.', fixo: 'Lido sempre, e o valor vai para o fixo do mês.', nunca: 'Não entra, mesmo com fatura ou boleto no assunto.' }[f.acao];
  return {
    titulo: 'E-mails deste remetente',
    corpo: html`<div class="form-field"><div class="lbl">Vale para</div><div class="chips" style="margin:0">
        <button class="chip${f.de === f.end ? ' on' : ''}" data-a="frem-de" data-v="${f.end}">${ic('mail', 'ic-s')}${breakEnd(f.end)}</button>
        ${f.dom ? html`<button class="chip${f.de === f.dom ? ' on' : ''}" data-a="frem-de" data-v="${f.dom}">${ic('layers', 'ic-s')}Todo o ${breakEnd(f.dom)}</button>` : ''}</div></div>
      <div class="form-field"><div class="lbl">O que fazer</div><div class="seg" style="margin:0" role="radiogroup" aria-label="O que fazer">
        ${[['', 'Normal'], ['fixo', 'É um fixo'], ['nunca', 'Nunca']].map(([v, t]) => html`<button class="${f.acao === v ? 'on' : ''}" data-a="frem-acao" data-v="${v}" role="radio" aria-checked="${f.acao === v}">${ic({ '': 'check', fixo: 'repeat', nunca: 'x' }[v], 'ic-s')}${t}</button>`)}</div>
        <div class="help-text">${txt}</div></div>
      ${f.acao === 'fixo' ? html`<div class="form-field"><label for="frem-fixed">Fixo</label><select id="frem-fixed" class="inp" data-frem="fixo">
          <option value="" .selected=${live(!f.fixo)}>Escolha o fixo</option>${recurrings.map(r => html`<option value="${r.id}" .selected=${live(r.id === f.fixo)}>${r.descricao}${+r.valor ? ' · ' + brl(+r.valor) : ''}</option>`)}
          <option value="novo" .selected=${live(f.fixo === 'novo')}>+ Novo fixo</option></select></div>
        ${f.fixo === 'novo' ? html`<div class="form-field frem-new"><label for="frem-name">Nome do fixo</label><input id="frem-name" class="inp" ${classes({ error: f.erro && !String(f.novoNome || '').trim() })} data-frem="novoNome" aria-required="true" .value=${valorVivo(f.novoNome)} autocomplete="off" maxlength="${NAME}">
          <div class="help-text">Todo dia ${f.dia}, em Assinaturas. O valor vem da leitura do e-mail.</div></div>` : ''}` : ''}
      ${f.erro ? html`<div class="msg-error">${f.erro}</div>` : ''}`,
    pe: html`<button class="btn pri" data-a="frem-salvar">${ic('check')}Salvar</button>`,
  };
}
export function saveSender() {
  const f = FREM;
  if (f.acao === 'fixo' && !f.fixo) { f.erro = 'Escolha o fixo.'; renderSheet(); return; }
  if (f.acao === 'fixo' && f.fixo === 'novo' && !f.novoNome.trim()) { f.erro = 'Escreva o nome do fixo.'; renderSheet(); return; }
  // o fixo novo: uma despesa de todo mês, em Assinaturas, no dia do e-mail; o valor vem da primeira leitura
  const newItem = f.acao === 'fixo' && f.fixo === 'novo' ? { id: 'r-' + uid(), tipo: 'despesa', descricao: f.novoNome.trim().slice(0, NAME), valor: 0,
    categoria: S.d.categorias.some(c => c.id === 'c-assinaturas') ? 'c-assinaturas' : (S.d.categorias.find(c => c.tipo === 'despesa') || {}).id || '',
    conta: '', cartao: false, obs: '', dia: f.dia, inicio: /^\d{4}-\d{2}$/.test(f.ym) ? f.ym : ymToday(), fim: null } : null;
  const recurring = newItem ? newItem.id : f.fixo, nomeFx = newItem ? newItem.descricao : (S.d.recorrencias.find(r => r.id === recurring) || {}).descricao || '';
  const ruleDef = f.acao === 'fixo' ? { de: f.de, acao: 'fixo', fixo: recurring } : f.acao === 'nunca' ? { de: f.de, acao: 'nunca' } : null;
  const read = f.acao === 'fixo' && ['fora', 'erro', 'ignorado'].includes(f.estado), id = f.id;
  const msg = f.acao === 'nunca' ? `Os e-mails de ${f.de} não entram mais` : f.acao === 'fixo' ? `Os e-mails de ${f.de} vão para ${nomeFx}` : 'Pronto';
  persist(d => {
    if (newItem) d.recorrencias.push(newItem);
    d.ajustes.email_remetentes = (d.ajustes.email_remetentes || []).filter(r => r.de !== f.end && r.de !== f.dom);
    if (ruleDef) d.ajustes.email_remetentes.push(ruleDef);
  }, msg).then(ok => {
    if (!ok) return;
    closeSheet();
    if (read) emailAction('ler', id, ''); else loadEmails(true);
  });
}
// Conferência: uma despesa vira fixo (o Fixo da linha): um fixo que já existe (o mês dele recebe o valor) ou um novo,
// feito da própria linha (nome, valor, categoria, conta e o dia da data); Não é fixo desfaz
export const dayOfMonth = data => +String(data || '').slice(8, 10) || 1;
export function openRecurringIA(k) {
  const it = AIS && AIS.itens[k];
  if (!it) return;
  const recurrings = activeRecurrings().filter(r => r.tipo !== 'receita'), near = noAccent(it.descricao).slice(0, 5);
  // o fixo de nome parecido vem primeiro
  recurrings.sort((a, b) => (noAccent(b.descricao).startsWith(near) ? 1 : 0) - (noAccent(a.descricao).startsWith(near) ? 1 : 0));
  const op = (v, iconName, t, sub) => html`<button class="op" data-a="ia-fixo-usar" data-i="${k}" data-v="${v}"><div class="op-ic">${ic(iconName)}</div><div class="op-t"><b>${t}</b><span>${sub}</span></div>${it.fixo === v ? ic('check', 'chev') : ''}</button>`;
  openSheet(() => ({
    titulo: 'Despesa fixa',
    corpo: html`<p class="da-intro joined">${it.descricao} · ${brl(it.valor)}</p><div class="ai-fixed-list">
      ${op('novo', 'plus', 'Novo fixo', `${asText(it.descricao)} · ${brl(it.valor)} todo dia ${dayOfMonth(it.data)}`)}
      ${recurrings.map(r => op(r.id, 'repeat', r.descricao, `${+r.valor ? brl(+r.valor) + ' · ' : ''}todo dia ${r.dia}`))}
      ${it.fixo ? op('', 'x', 'Não é fixo', 'Lança só este.') : ''}</div>`,
  }), null, true);
}
export function useRecurringAI(k, v) {
  const it = AIS && AIS.itens[k];
  if (!it) return;
  const r = v && v !== 'novo' && S.d.recorrencias.find(x => x.id === v);
  if (!v) { delete it.fixo; delete it.fixoNome; delete it.fixoMes; }
  else Object.assign(it, { fixo: r ? r.id : 'novo', fixoNome: r ? r.descricao : it.descricao, fixoMes: ymFrom(it.data) });
  if (r && r.categoria && S.d.categorias.some(c => c.id === r.categoria)) it.categoria = r.categoria;
  if (r && r.conta && accountOf(r.conta)) { it.conta = r.conta; it.noCartao = !!r.cartao && !!accountOf(r.conta).cartao; }
  closeSheet(false, true);
}
// a fatura de um remetente ligado a um fixo: o fixo (se ainda existe e está ativo)
function recurringFromEmail(it) {
  const rg = it && it.endereco ? emailRule(it.endereco) : null;
  return rg && rg.acao === 'fixo' && activeRecurrings().some(r => r.id === rg.fixo) ? rg.fixo : '';
}
// o que a IA leu vai para o fixo do mês: o mês já lançado muda o valor (e fica pago, se for); senão, o mês é lançado.
// Um fixo sem valor (criado pelo e-mail) fica com o valor lido, e sem conta, com a conta do lançamento.
export function postToRecurring(d, it, card, paid) {
  const r = d.recorrencias.find(x => x.id === it.fixo), ym = it.fixoMes || ymFrom(it.data), pg = paid(it.data);
  if (!(+r.valor > 0)) r.valor = it.valor;
  if (!r.conta && it.conta) Object.assign(r, { conta: it.conta, cartao: card });
  const m = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
  if (m) {
    Object.assign(m, { valor: it.valor, conta: it.conta || m.conta, cartao: card, categoria: it.categoria || m.categoria });
    if (!m.pago) Object.assign(m, { pago: pg, data: it.data });
    if (it.id_banco) m.id_banco = it.id_banco;
    delete m.pulado;
  } else d.lancamentos.push(materialize(Object.assign({}, r, { valor: it.valor, data: it.data, recorrencia: r.id, competencia: ym, pago: pg, conta: it.conta || '', cartao: card, categoria: it.categoria || r.categoria }), it.id_banco ? { id_banco: it.id_banco } : {}));
}
export function addingEmail() {
  const i = $('#email-from'), v = String(i ? i.value : '').trim().toLowerCase().replace(/^.*<([^>]+)>.*$/, '$1').replace(/\s+/g, '').replace(/^@/, '');
  if (!v) { if (i) i.focus(); return; }
  const written = i.value;
  persist(d => { const l = d.ajustes.email_de || []; if (!l.includes(v)) d.ajustes.email_de = [...l, v]; })
    .then(ok => { const field = $('#email-from'); if (ok && field && field.value === written) field.value = ''; });  // Sem conexão, o escrito fica no campo
}
