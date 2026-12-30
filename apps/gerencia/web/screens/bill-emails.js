/* As faturas por e-mail e o Open Finance. */
import { faltaCartao, faltou, quandoVoltar } from "../api/server.js";
import { quandoCurto } from "../components/ai-usage.js";
import { ic } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { iaOn, linhaChave, maisCab, rotuloCampo, tituloLinha } from "../components/search.js";
import { FOLHA, abrirFolha, fecharFolha, pintarFolha } from "../components/sheet.js";
import { IAS } from "../components/voice.js";
import { $, DEMO } from "../core/constants.js";
import { irPara, render } from "../core/render.js";
import { api, persistir } from "../core/save.js";
import { S, normalizar } from "../core/state.js";
import { SO_CHAVES, onlyAdminNote } from "../core/theme.js";
import { contaDe, materializar, ymDe, ymHoje } from "../helpers/cash-math.js";
import { brl, clone, fData, fDataC, hoje, junta, pData, plural, uid } from "../helpers/format.js";
import { appPasswordProvider, isWholeEmail, noPasswordText, providerOf, refusesPassword } from "../helpers/mail-providers.js";
import { site } from "../shared/ai-usage.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { attrs, classes, emTexto, html, juntar, live, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { abrirIA, iaLer, iaResultado, semPagamentosFatura } from "./ai-reader.js";
import { quebraEnd, recolhido } from "./bank-form.js";
import { learnedNotices, noticeText } from "./bank-notices.js";
import { fixosAtivos } from "./cash-categories.js";

/* --------- Faturas por e-mail: a integração IMAP do Home Assistant (o Gmail, com uma senha de app) avisa cada e-mail
   novo; o servidor pega o PDF da fatura, abre com as Senhas dos PDFs e lê com a IA. A fatura lida espera a conferência
   (um aviso no Início); nada é lançado sozinho. */
export const emailOn = () => S.d.ajustes.email === true && iaOn();
// a lista vale também para o que chega pelo WhatsApp (o CorrerIA): uma foto ou PDF lido fica para conferir no Início. E para as compras do
// cartão pelo aviso do banco, que não passam pela IA. E para o extrato dos bancos pelo Open Finance, também sem a IA
export const comprasOn = () => S.d.ajustes.compras === true;
export const openFinanceOn = () => S.d.ajustes.openfinance === true;
export const pendentesOn = () => comprasOn() || openFinanceOn() || (iaOn() && (S.d.ajustes.email === true || S.d.ajustes.correria === true));
const doCelular = it => it.origem === 'celular';
const doExtrato = it => it.origem === 'banco';
const doEmail = it => it.origem !== 'whatsapp' && !doCelular(it) && !doExtrato(it);
const EMAIL_PEND = ['conferir', 'senha', 'lendo', 'erro'];
const EMAIL_ST = { lendo: 'Lendo…', conferir: 'Para conferir', senha: 'Precisa da senha', erro: 'Não li', fora: 'Não é fatura', feito: 'Lançada', ignorado: 'Ignorada' };
export function aplicarEmails(r) {
  S.emails = r;
  clearTimeout(S.emailsTimer);
  // alguma sendo lida pela IA, ou procurando na caixa de entrada: olha de novo daqui a pouco
  if (r && (r.procura || {}).rodando) S.emailsTimer = setTimeout(() => carregarEmails(), 2500);
  else if (r && (r.itens || []).some(x => x.estado === 'lendo')) S.emailsTimer = setTimeout(() => carregarEmails(), 4000);
  render();
  return r;
}
export function carregarEmails(forcar) {
  if (!pendentesOn()) { S.emails = null; return Promise.resolve(null); }
  if (S.emailsPedido) return S.emailsPedido;
  const falhou = e => {
    if (!S.emails) faltou('emails', e, carregarEmails); else if (e.semRede) quandoVoltar('emails', () => carregarEmails());
    return S.emails || null;
  };
  S.emailsPedido = api.emails(forcar).then(r => r, falhou).then(r => { S.emailsPedido = null; return aplicarEmails(r); });
  return S.emailsPedido;
}
export function emailAcao(acao, id, msg, vistas) {
  return api.emailAcao(acao, id, vistas).then(r => { if (msg) toast(msg); return aplicarEmails(r); }).catch(e => toast(e.message));
}
const emailsPendentes = () => (pendentesOn() && S.emails && S.emails.itens ? S.emails.itens.filter(x => EMAIL_PEND.includes(x.estado) && (doCelular(x) ? comprasOn() : doExtrato(x) ? openFinanceOn() : iaOn() && (emailOn() || !doEmail(x)))) : []);
// o total e a contagem da fatura, sem o pagamento da própria fatura (fica desmarcado na conferência)
function totalEmail(it) {
  return semPagamentosFatura((it.resultado || {}).lancamentos).reduce((a, x) => a + (x.tipo === 'receita' ? -1 : 1) * (+x.valor || 0), 0);
}
function resumoEmail(it) {
  if (it.estado === 'lendo') return 'lendo com IA…';
  if (it.estado === 'senha') return 'o PDF tem senha';
  if (it.estado === 'erro') return it.erro || 'não consegui ler';
  const r = it.resultado || {}, l = semPagamentosFatura(r.lancamentos), v = r.investimentos || [];
  return (r.lancamentos || []).length ? plural(l.length, 'lançamento', 'lançamentos') : plural(v.length, 'investimento', 'investimentos');
}
// no Início, junto dos avisos: cada fatura que chegou e ainda não foi lançada nem ignorada
export function avisosEmail() {
  return emailsPendentes().map(it => {
    const t = it.estado === 'conferir' ? totalEmail(it) : 0;
    const cls = it.estado === 'erro' ? ' alerta' : it.estado === 'senha' ? ' neutro' : ' terc';
    return { n: it.estado === 'lendo' ? 0 : 1, html: html`<button class="op" data-a="email-abrir" data-v="${it.id}" ?disabled=${it.estado === 'lendo'}><div class="op-ic${cls}">${ic(it.estado === 'senha' ? 'lock' : it.estado === 'erro' ? 'alert' : doCelular(it) ? 'card' : doExtrato(it) ? 'bank' : doEmail(it) ? 'mail' : 'chat')}</div>
      <div class="op-t">${doCelular(it) ? html`<b>Compras do cartão</b><span>Para conferir · ${resumoEmail(it)}</span>`
        : doExtrato(it) ? (it.estado === 'erro' ? html`<b>${it.de} ${it.vence ? 'vai parar' : 'parou'}</b><span>${it.erro}</span>` : html`<b>Extrato ${it.de}</b><span>${it.assunto || 'Para conferir'} · ${resumoEmail(it)}</span>`)
        : doEmail(it) ? html`<b>Fatura ${it.de || it.endereco}</b><span>Por e-mail · ${resumoEmail(it)}</span>`
        : html`<b>Enviado por ${it.de}</b><span>Pelo WhatsApp · ${resumoEmail(it)}</span>`}</div>
      ${t > 0 ? html`<div class="op-n">${brl(t, 0)}</div>` : ''}${it.estado === 'lendo' ? html`<span class="giro peq"></span>` : ic('chev', 'chev')}</button>` };
  });
}
// tocar no aviso: a conferência do que a IA leu; com senha, o PDF com o campo da senha; com erro, lê de novo
export function abrirEmail(id) {
  const it = ((S.emails && S.emails.itens) || []).find(x => x.id === id);
  if (!it || it.estado === 'lendo') return;
  if (doExtrato(it) && it.estado === 'erro') { S.ui.maisAba = 'integracoes'; irPara('mais', 'openfinance', 'config'); return; }
  if (it.estado === 'erro') { emailAcao('ler', id, 'Lendo de novo'); return; }
  abrirIA('caixa');
  Object.assign(IAS, { email: id, so: 'arquivo', celular: doCelular(it), extrato: doExtrato(it), vistas: doCelular(it) || doExtrato(it) ? ((it.resultado || {}).lancamentos || []).length : undefined, fixoEmail: it.resultado && it.resultado.sem_fixo ? '' : fixoDoEmail(it) }); // o fixo já foi lançado: o resto não é o fixo
  if (it.estado === 'conferir') { iaResultado(clone(it.resultado)); return; }
  IAS.erro = 'Abrindo o PDF…';
  pintarFolha();
  api.emailPdf(id).then(r => {
    if (!IAS || IAS.email !== id) return;
    // primeiro com as senhas cadastradas (uma pode ter entrado depois que o e-mail chegou); só pede a senha se nenhuma abrir
    Object.assign(IAS, { arquivo: { nome: r.nome, pdf: true, dataUrl: r.b64 }, pedeSenha: false, erro: '' });
    iaLer();
  }).catch(e => { if (IAS && IAS.email === id) { IAS.erro = e.message; pintarFolha(); } });
}
/* O servidor de quem usa o Home Assistant vai na integração de lá */
function imapExample() {
  const p = appPasswordProvider();
  return `Adicione a integração IMAP${p ? `: no ${p.nome}, ${p.servidor}, porta ${p.porta || 993}, com uma senha de app` : ''}.`;
}
export function cardEmail() {
  const a = S.d.ajustes, on = a.email === true;
  if (on && S.emails === undefined) carregarEmails(true);
  const E = S.emails, daqui = !daCasa().ha || !!((E && E.caixas) || []).length;  // Sem o Home Assistant, a caixa de entrada aberta pelo app
  let h = juntar(html`${maisCab('mail', 'Faturas por e-mail')}
    ${linhaChave('email', on, 'Ler as faturas do e-mail', on && !daqui && E && E.conectada ? 'Recebendo os e-mails pelo Home Assistant.' : 'A IA lê as faturas em PDF que chegam no e-mail e deixa para você conferir no Agora.')}`);
  if (!on) return html`<section class="card" id="email">${h}</section>`;
  // a conta de e-mail é a integração IMAP do Home Assistant
  const C = E ? E.contas : undefined;
  if (!E) h = juntar(h, faltaCartao('emails') || html`<div class="status manual">Procurando as contas de e-mail…</div>`);
  else if (daqui) h = juntar(h, contasDeEmail(E), procurarEmail(E));
  else if (!C) h = juntar(h, html`<div class="status manual">Não consegui ver as contas de e-mail do Home Assistant.</div>`);
  else if (!C.length) h = juntar(h, html`<div class="status manual">Nenhuma conta de e-mail no Home Assistant. ${imapExample()}</div>`);
  else h = juntar(h, html`<div class="status${C.every(c => c.ok) && E.conectada ? '' : ' manual'}">${C.map(c => emTexto(c.nome) + (c.ok ? '' : ' (com erro no Home Assistant)')).join(' · ')}${E.conectada ? '' : ' · conectando…'}</div>`,
    procurarEmail(E));
  const de = a.email_de || [];
  h = juntar(h, html`<div class="campo email-campo"><label for="email-de">${ic('mail', 'ic-s')}De quem</label>
    ${de.length ? html`<div class="chips email-de">${de.map(r => html`<button class="chip on" data-a="email-de-rm" data-v="${r}" aria-label="Tirar ${r}">${r}${ic('x', 'ic-s')}</button>`)}</div>` : ''}
    <div class="email-add"><input id="email-de" class="inp" placeholder="Ex.: bancoazul.com.br" autocomplete="off" autocapitalize="off" spellcheck="false" inputmode="email" enterkeyhint="done"><button class="btn nova" data-a="email-de-add">${ic('plus')}Adicionar</button></div>
    <div class="ajuda">${de.length ? 'Só os e-mails desses remetentes.' : 'Sem nenhum, os e-mails com PDF e “fatura”, “boleto”, “recibo” ou “assinatura” no assunto.'}</div></div>`);
  // as regras: os fixos à vista; Nunca considerar e os e-mails ignorados ficam no fim, recolhidos
  const R = a.email_remetentes || [], regra = r => html`<div class="email-l"><span><b>${r.de}</b>
      <small>${r.acao === 'nunca' ? 'Nunca considerar' : 'Fixo: ' + emTexto((S.d.recorrencias.find(x => x.id === r.fixo) || {}).descricao || 'que saiu')}</small></span>
      <button class="icbtn" data-a="email-regra-rm" data-v="${r.de}" tabindex="-1" aria-label="Tirar a regra de ${r.de}">${ic('trash', 'ic-s')}</button></div>`;
  const fixas = R.filter(r => r.acao === 'fixo'), nunca = R.filter(r => r.acao === 'nunca');
  h = juntar(h, fixas.length ? html`<div class="campo email-regras"><div class="lbl">${ic('users', 'ic-s')}Remetentes</div>${fixas.map(regra)}</div>` : '');
  const todos = ((E && E.itens) || []).filter(doEmail), L = todos.filter(x => x.estado !== 'ignorado').slice(0, 5), ign = todos.filter(x => x.estado === 'ignorado').slice(0, 10);
  h = juntar(h, L.length ? html`<h3 class="ia-sec">Recebidos</h3><div class="emails">${L.map(linhaEmail)}</div>` : '');
  h = juntar(h, recolhido('email-ignorados', 'Ignorados', ign.length, html`<div class="emails">${ign.map(linhaEmail)}</div>`),
    recolhido('email-nunca', 'Nunca considerar', nunca.length, html`<div class="email-regras">${nunca.map(regra)}</div>`));
  return html`<section class="card" id="email">${h}</section>`;
}
/* A compra do cartão pelo aviso do banco. O celular Android conta à casa o último aviso dos aplicativos que a pessoa escolheu nele; a compra aprovada
   entra no Agora, para conferir. A pessoa escolhe o sensor: o que já trouxe um aviso vem como sugestão, e os outros ficam na caixa. */
const noticeOption = (list, value, empty) => html`<option value="" .selected=${live(!value)}>${empty}</option>${list.map(x => html`<option value="${x.id}" .selected=${live(x.id === value)}>${x.name}</option>`)}`;
function noticeSensor(x, people) {
  const now = x.sumiu ? 'O sensor não existe mais. Desligue e escolha outro.' : junta([x.on ? '' : 'Sugestão', x.pessoa, x.agora ? noticeText(x.agora) : 'Sem aviso agora']);
  return html`<div class="linha-sw"><div>${tituloLinha('smartphone', x.nome)}<span>${now}</span></div>
      <button class="sw${x.on ? ' on' : ''}" data-a="compra-cel" data-k="${x.ent}" role="switch" aria-checked="${!!x.on}" aria-label="${x.nome}"></button></div>
    ${x.on && !x.dono && !x.sumiu && people.length ? html`<div class="campo">${rotuloCampo('user', 'De quem é', 'compra-de-' + x.ent)}<select class="inp" id="compra-de-${x.ent}" data-notice-owner="${x.ent}">${noticeOption(people.map(p => ({ id: p, name: p })), x.pessoa, 'Não dizer')}</select></div>` : ''}`;
}
export function chooseNoticeSensor(sensor, use, owner = '') {
  persistir(d => { const { [sensor]: _, ...others } = d.ajustes.compras_sensores || {}; d.ajustes.compras_sensores = use ? { ...others, [sensor]: owner } : others; }).then(ok => { if (ok) carregarEmails(); });
}
export function cardCompras() {
  const on = comprasOn();
  if (on && S.emails === undefined) carregarEmails(true);
  const C = S.emails && S.emails.compras, L = (C && C.sensores) || [], others = (C && C.outros) || [];
  let h = juntar(html`${maisCab('card', 'Compras do cartão')}
    ${linhaChave('compras', on, 'Trazer as compras do aviso do banco', 'A compra aprovada aparece no Agora com a loja e o valor, para você conferir.')}`);
  if (!on) return html`<section class="card" id="compras">${h}</section>`;
  if (!C) h = juntar(h, faltaCartao('emails') || html`<div class="status manual">Procurando os sensores…</div>`);
  else if (!C.sensores) h = juntar(h, html`<div class="status manual">Não consegui ver os sensores ${daCasa().ha ? 'do Home Assistant' : 'da casa'}.</div>`);
  else if (L.length || others.length) h = juntar(h, html`<div class="sub-op">${L.map(x => noticeSensor(x, C.pessoas || []))}${others.length ? html`<div class="campo">${rotuloCampo('plus', 'Outro sensor', 'compra-outro')}<select class="inp" id="compra-outro" data-notice-sensor>${noticeOption(others.map(x => ({ id: x.ent, name: junta([x.nome, x.agora ? noticeText(x.agora).slice(0, 40) : '']) })), '', 'Escolha')}</select></div>` : ''}</div>`);
  const passos = !daCasa().ha ? html`<ol class="passos"><li>No celular Android, no aplicativo CorrerIA, abra <b>A sua conta › Este celular › Escolher o que os módulos usam</b>.</li>
      <li>Ligue <b>Compras do cartão</b> e deixe o aplicativo ler os avisos.</li>
      <li>Em <b>Escolher os bancos</b>, marque só os aplicativos dos bancos.</li>
      <li>Depois do próximo aviso do banco, o celular aparece aqui como sugestão. Ligue a chave dele.</li></ol>` : html`<ol class="passos"><li>No celular Android, abra o app do Home Assistant em <b>Configurações › Aplicativo complementar › Gerenciar sensores</b>.</li>
      <li>Ligue <b>Última notificação</b> e deixe o app ler os avisos.</li>
      <li>Na lista de permissão desse sensor, marque só os aplicativos dos bancos.</li>
      <li>Depois do próximo aviso do banco, o celular aparece aqui como sugestão. Ligue a chave dele.</li></ol>`;
  h = juntar(h, (C && C.sensores) ? (L.length ? recolhido('compras-como', 'Outro celular', 1, passos, 'plus', false) : html`<div class="passos-box"><b>Como configurar</b>${passos}</div>`) : '', learnedNotices());
  return html`<section class="card" id="compras">${h}</section>`;
}
/* O extrato que chega sozinho, pelo Open Finance. A pessoa liga os bancos no Meu Pluggy e cola aqui as chaves e o código de cada banco; o que é novo
   entra no Agora, na conferência do extrato em arquivo. As chaves ficam no servidor (só o fim volta). */
function campoOF(k, icone, titulo, dica, segredo) {
  return html`<div class="campo">${rotuloCampo(icone, titulo, 'of-' + k)}
    <input class="inp" id="of-${k}" data-of="${k}" type=${segredo ? 'password' : nothing} autocomplete="off" autocapitalize="off" spellcheck="false" .value=${valorVivo((S.ofRasc || {})[k] || '')} placeholder="${dica}"></div>`;
}
export function cardOpenFinance() {
  const on = openFinanceOn();
  if (on && S.emails === undefined) carregarEmails(true);
  const B = S.emails && S.emails.bancos, ocupado = S.ofBusca ? { disabled: true } : null, dono = administra();
  let h = juntar(html`${maisCab('bank', 'Bancos pelo Open Finance')}
    ${linhaChave('openfinance', on, 'Trazer o extrato sozinho', 'O que entra e sai das contas e dos cartões aparece no Agora, para você conferir.')}`);
  if (!on) return html`<section class="card" id="openfinance">${h}</section>`;
  if (!B) return html`<section class="card" id="openfinance">${h}${faltaCartao('emails') || html`<div class="status manual">Carregando…</div>`}</section>`;
  const meu = site('https://meu.pluggy.ai', 'Meu Pluggy'), codigo = 'O itemId, em Acesso à API';
  if (!B.tem && !dono) return html`<section class="card" id="openfinance">${h}<div class="status manual">Nenhum banco ligado.</div>${SO_CHAVES}</section>`;
  if (!B.tem) return html`<section class="card" id="openfinance">${h}<div class="passos-box"><b>Como configurar</b><ol class="passos">
      <li>Abra o ${meu}, crie a sua conta e ligue os seus bancos. A Pluggy lê o extrato com a sua autorização e passa para o GerencIA.</li>
      <li>Lá, em <b>Acesso à API</b>, ligue o acesso e escolha os bancos.</li>
      <li>Copie o Client ID, o Client Secret e o itemId de um banco e cole aqui.</li></ol></div>
    ${campoOF('id', 'lock', 'Client ID', 'Cole aqui')}${campoOF('segredo', 'lock', 'Client Secret', 'Cole aqui', true)}${campoOF('item', 'bank', 'Código do banco', codigo)}
    <button class="btn out larga" data-a="of-salvar" ${attrs(ocupado)}>${ic('check')}Salvar e testar</button></section>`;
  const quando = B.atualizado_em ? quandoCurto(B.atualizado_em) : '';
  h = juntar(h, html`<div class="status${B.erro || B.bancos.some(b => b.situacao !== 'ok') ? ' manual' : ''}">Chave ${B.fim}${quando ? ` · atualizado ${quando}` : ''}${B.erro ? html`<br>${B.erro}` : ''}</div>`);
  h = juntar(h, (B.trocar && dono) ? html`${campoOF('segredo', 'lock', 'Client Secret', 'Cole o novo aqui', true)}<button class="btn out larga" data-a="of-trocar" ${attrs(ocupado)}>${ic('check')}Salvar e testar</button>` : '');
  h = juntar(h, (B.bancos || []).map(b => html`<div class="of-banco"><div class="email-l"><span><b>${b.nome}</b>${b.situacao === 'ok' ? (b.ate ? html`<small>Autorizado até ${fData(pData(b.ate))}</small>` : '') : html`<small class="of-parou">${b.situacao === 'entrar' ? html`Parou. Entre de novo no ${meu}.` : html`Saiu do ${meu}.${dono ? ' Ligue lá de novo e cole o código novo aqui.' : ''}`}</small>`}</span>${dono ? html`
      <button class="icbtn" data-a="of-tirar" data-v="${b.item}" tabindex="-1" aria-label="Tirar ${b.nome}">${ic('trash', 'ic-s')}</button>` : ''}</div>
    <div class="sub-op">${pedacos(b.contas.map(c => { const nome = c.nome + (c.final ? ' final ' + c.final : ''); return html`<div class="linha-sw"><div>${tituloLinha(c.cartao ? 'card' : 'wallet', nome)}</div>
      <button class="sw${c.on ? ' on' : ''}" data-a="of-conta" data-k="${c.id}" role="switch" aria-checked="${!!c.on}" aria-label="${b.nome + ', ' + nome}"></button></div>`; })) || html`<div class="ajuda">Nenhuma conta nesse banco.</div>`}</div></div>`));
  if (!dono) return html`<section class="card" id="openfinance">${h}${B.bancos.length ? html`<button class="btn out pe" data-a="of-atualizar" ${attrs(ocupado)}>${ic('refresh')}Atualizar agora</button>` : ''}${SO_CHAVES}</section>`;
  return html`<section class="card" id="openfinance">${h}<div class="campo">${rotuloCampo('plus', B.bancos.length ? 'Outro banco' : 'Código do banco', 'of-item')}
      <div class="email-add"><input id="of-item" class="inp" data-of="item" .value=${valorVivo((S.ofRasc || {}).item || '')} placeholder="${codigo}" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="done"><button class="btn nova" data-a="of-item" ${attrs(ocupado)}>${ic('plus')}Adicionar</button></div></div>
    <div class="inv-acoes pe"><button class="btn out" data-a="of-atualizar" ${attrs(ocupado || B.bancos.length ? null : { disabled: true })}>${ic('refresh')}Atualizar agora</button>
      <button class="btn perigo" data-a="of-apagar">${ic('trash')}Tirar as chaves</button></div></section>`;
}
// espera: o que aparece enquanto a Pluggy responde; limpa: o que foi colado e já está guardado
export function openFinanceAcao(corpo, ok, espera) {
  if (S.ofBusca) return Promise.resolve();
  S.ofBusca = true;
  if (espera) { toast(espera); render(); }
  return api.bancosMudar(corpo).then(r => {
    S.ofRasc = null;
    const b = r.bancos || {};
    S.emails = r;
    toast(b.erro || ok);
    if (!DEMO) return api.state().then(d => { S.d = normalizar(d); });
  }).catch(e => toast(e.message)).then(() => { S.ofBusca = false; render(); });
}
export const rascOF = k => String(($('#of-' + k) || {}).value || '').trim();
/* As contas de e-mail sem o Home Assistant. A senha é a de app, só para isto: o app só lê, e ela não volta para a tela */
/* O servidor que vai com o Salvar: o escrito; o campo apagado volta ao do provedor */
export function chosenServer(email) {
  const field = $('#mail-servidor'), draft = String((field || S.mailRasc || {})[field ? 'value' : 'servidor'] || '').trim();
  return draft || (field && (providerOf(email) || {}).servidor) || '';
}
/* Qual senha o provedor aceita e onde ela é criada */
function passwordHint(p) {
  const kind = p.senha === 'app' ? `O ${p.nome} só aceita a senha de app.` : p.senha === 'conta' ? `O ${p.nome} usa a senha do próprio e-mail.` : `Se o ${p.nome} tiver senha de app, crie uma e use aqui. Se não, use a senha do e-mail.`;
  return html`<div class="ajuda">${kind}${p.ativar ? ` Antes, ligue o IMAP nas configurações do site do ${p.nome}.` : ''}${p.pagina ? html` ${site(p.pagina, 'Criar a senha de app')}` : ''}</div>`;
}
function mailForm(bad) {
  const R = S.mailRasc || {}, email = R.email != null ? R.email : bad ? bad.nome : '', p = providerOf(email), isBad = !!bad && bad.nome === email;
  const own = R.servidor != null ? R.servidor : (isBad && bad.servidor) || '', account = !!p && p.senha === 'conta', refused = refusesPassword(p) && !own;
  const field = (k, icon, title, example, value, type, hint = '') => html`<div class="campo">${rotuloCampo(icon, title, 'mail-' + k)}
    <input class="inp" id="mail-${k}" data-mail="${k}" type="${type}" inputmode=${type === 'email' ? 'email' : nothing} autocomplete="off" autocapitalize="off" spellcheck="false" .value=${valorVivo(value || '')} placeholder="${example}">${hint}</div>`;
  const serverField = () => field('servidor', 'globe', 'Servidor IMAP', p ? p.servidor : 'imap.exemplo.com.br', own, 'text');
  const server = p || isBad ? recolhido('mail-servidor', !refused && (own || p) ? `Servidor: ${own || p.servidor}` : 'Usar outro servidor', 1, serverField, 'globe', false) : isWholeEmail(email) ? serverField() : '';
  return pedacos([field('email', 'mail', 'E-mail', 'ana@exemplo.com', email, 'email'),
    refused ? html`<div class="status manual" id="mail-refused" role="status">${noPasswordText(p)}</div>` : field('senha', 'lock', account ? 'Senha do e-mail' : 'Senha de app', account ? 'Escreva aqui' : 'Cole aqui', R.senha, 'password', p ? passwordHint(p) : ''),
    server, refused ? '' : html`<button class="btn out larga" data-a="mail-salvar" ${attrs(S.mailBusca ? { disabled: true } : null)}>${ic('check')}Salvar e testar</button>`]);
}
function contasDeEmail(E) {
  const dono = administra(), L = E.caixas || [], ruim = L.find(c => c.recusada), novo = !L.length || ruim || S.mailNova;
  return pedacos([L.length ? html`<div class="email-contas">${L.map(c => html`<div class="email-l"><span><b>${c.nome}</b>${c.erro ? html`<small class="of-parou">${c.erro}</small>` : html`<small>Confere a caixa de entrada a cada 5 minutos.</small>`}</span>${dono ? html`
      <button class="icbtn" data-a="mail-tirar" data-v="${c.id}" tabindex="-1" aria-label="Tirar ${c.nome}">${ic('trash', 'ic-s')}</button>` : ''}</div>`)}</div>` : !dono ? html`<div class="status manual">Nenhuma conta de e-mail ligada.</div>` : html`<div class="passos-box"><b>Como configurar</b><ol class="passos">
      <li>Escreva o seu e-mail. O cartão mostra qual senha o provedor aceita.</li>
      <li>Se o cartão pedir senha de app, crie uma. No Gmail, ligue antes a verificação em duas etapas.</li>
      <li>Cole a senha aqui. O GerencIA só lê: nada muda na sua caixa de entrada.</li></ol></div>`,
    !dono ? onlyAdminNote('nota antes') : !novo ? html`<button class="btn out larga" data-a="mail-nova">${ic('plus')}Outra conta de e-mail</button>` : mailForm(ruim)]);
}
export function mailAcao(corpo, ok, espera) {
  if (S.mailBusca) return Promise.resolve();
  S.mailBusca = true;
  if (espera) toast(espera);
  render();
  return api.emailConta(corpo).then(r => { S.emails = r; S.mailRasc = null; S.mailNova = false; toast(ok); }, e => toast(e.message)).then(() => { S.mailBusca = false; render(); });
}
// Procurar faturas agora: abre os e-mails mais novos da caixa de entrada (o Home Assistant só avisa os que chegam)
function procurarEmail(E) {
  if (![...(E.contas || []), ...(E.caixas || [])].some(c => c.ok)) return '';
  const P = E.procura || {};
  if (P.rodando) return html`<button class="btn out larga email-procurar" disabled>${ic('search', 'ic-s')}Procurando… ${P.vistos} de ${P.total}</button>
    <div class="ajuda">${P.etapa || ''}</div>`;
  const fim = !P.fim ? 'Abre os 30 e-mails mais novos e lê as faturas que achar.'
    : P.erro ? P.erro
      : P.achados ? `Achei ${plural(P.achados, 'fatura', 'faturas')} nos ${P.vistos} e-mails mais novos.`
        : P.pdfs ? `Nenhuma fatura nos ${P.vistos} e-mails mais novos; ${P.pdfs === 1 ? 'o PDF que achei está' : 'os PDFs que achei estão'} em Recebidos.`
          : `Nenhum PDF nos ${P.vistos} e-mails mais novos.`;
  return html`<button class="btn out larga email-procurar" data-a="email-procurar">${ic('search', 'ic-s')}Procurar faturas agora</button><div class="ajuda">${fim}</div>`;
}
function linhaEmail(it) {
  const ler = ['fora', 'erro', 'ignorado'].includes(it.estado);
  const dt = pData(String(it.data || it.recebido_em || '').slice(0, 10)), rg = regraEmail(it.endereco), fx = rg && rg.acao === 'fixo' && S.d.recorrencias.find(r => r.id === rg.fixo);
  return html`<div class="email-l"><span><b>${it.de || it.endereco}</b><small>${junta([it.assunto || it.arquivo, dt && fDataC(dt)])}</small>${fx ? html`<small class="email-fixo">${ic('repeat', 'ic-s')}${fx.descricao}</small>` : ''}</span>
    ${ler ? html`<button class="btn out peq" data-a="email-ler" data-v="${it.id}">${ic('ia', 'ic-s')}Ler</button>` : html`<em class="email-st st-${it.estado}">${EMAIL_ST[it.estado]}</em>`}
    <button class="icbtn" data-a="email-menu" data-v="${it.id}" aria-label="Mais de ${it.endereco || it.de || 'este e-mail'}">${ic('dots')}</button></div>`;
}
// Recebidos › ⋯: um menu com Abrir o PDF (o arquivo do e-mail, baixado e aberto pelo celular) e E-mails deste remetente (as regras), que abre por
// cima e volta para o menu no Voltar
export function abrirMenuEmail(id) {
  const it = ((S.emails && S.emails.itens) || []).find(x => x.id === id);
  if (!it) return;
  abrirFolha(() => ({
    titulo: it.de || it.endereco || 'E-mail',
    corpo: html`${it.assunto ? html`<p class="nota email-menu-ass">${it.assunto}</p>` : ''}<div class="email-menu">
      <a class="btn larga" href="api/emails/arquivo?id=${encodeURIComponent(it.id)}" download="${it.arquivo || 'fatura.pdf'}" target="_blank" rel="noopener">${ic('file', 'ic-s')}Abrir o PDF</a>
      ${it.endereco ? html`<button class="btn larga" data-a="email-remetente" data-v="${it.id}">${ic('mail', 'ic-s')}E-mails deste remetente</button>` : ''}</div>`,
  }));
}
/* As regras por remetente (Recebidos › ⋯): Sempre é um fixo (lido todo mês; o valor vai para o fixo do mês, que pode
   ser criado ali) ou Nunca considerar (nem entra). Iguais ao emails.regra do servidor: a mais precisa vale. */
export function regraEmail(endereco, regras = S.d.ajustes.email_remetentes || []) {
  const de = String(endereco || '').toLowerCase();
  const casa = r => !!r && (de === r || de.endsWith('@' + r) || de.endsWith('.' + r));
  return regras.filter(r => r && casa(r.de)).sort((a, b) => b.de.length - a.de.length)[0] || null;
}
export let FREM = null;
export function abrirRemetente(id) {
  const it = ((S.emails && S.emails.itens) || []).find(x => x.id === id);
  if (!it || !it.endereco) return;
  const end = it.endereco, dom = end.includes('@') ? end.split('@')[1] : '', rg = regraEmail(end);
  // o nome do fixo novo: o do remetente ("Nuvem Sol <...>") ou o do domínio (nuvemsol.com → Nuvemsol)
  const nome = it.de && it.de !== end ? it.de : (dom.split('.')[0] || end).replace(/^./, c => c.toUpperCase());
  FREM = { id, end, dom, estado: it.estado, de: rg ? rg.de : end, acao: rg ? rg.acao : '', fixo: (rg && rg.fixo) || '', novoNome: nome.slice(0, 60), novoValor: '', erro: '',
    dia: +(pData(String(it.data || it.recebido_em || '').slice(0, 10)) || hoje()).getDate(), ym: ymDe(String(it.data || it.recebido_em || '')) || ymHoje() };
  abrirFolha(montarRemetente, () => { FREM = null; }, !!FOLHA); // do menu do ⋯: por cima dele
}
function montarRemetente() {
  const f = FREM, fixos = fixosAtivos().filter(r => r.tipo !== 'receita');
  const txt = { '': 'Lido quando o assunto fala de fatura, boleto, recibo ou assinatura.', fixo: 'Lido sempre, e o valor vai para o fixo do mês.', nunca: 'Não entra, mesmo com fatura ou boleto no assunto.' }[f.acao];
  return {
    titulo: 'E-mails deste remetente',
    corpo: html`<div class="campo"><div class="lbl">Vale para</div><div class="chips" style="margin:0">
        <button class="chip${f.de === f.end ? ' on' : ''}" data-a="frem-de" data-v="${f.end}">${ic('mail', 'ic-s')}${quebraEnd(f.end)}</button>
        ${f.dom ? html`<button class="chip${f.de === f.dom ? ' on' : ''}" data-a="frem-de" data-v="${f.dom}">${ic('layers', 'ic-s')}Todo o ${quebraEnd(f.dom)}</button>` : ''}</div></div>
      <div class="campo"><div class="lbl">O que fazer</div><div class="seg" style="margin:0" role="radiogroup" aria-label="O que fazer">
        ${[['', 'Normal'], ['fixo', 'É um fixo'], ['nunca', 'Nunca']].map(([v, t]) => html`<button class="${f.acao === v ? 'on' : ''}" data-a="frem-acao" data-v="${v}" role="radio" aria-checked="${f.acao === v}">${ic({ '': 'check', fixo: 'repeat', nunca: 'x' }[v], 'ic-s')}${t}</button>`)}</div>
        <div class="ajuda">${txt}</div></div>
      ${f.acao === 'fixo' ? html`<div class="campo"><label for="frem-fixo">Fixo</label><select id="frem-fixo" class="inp" data-frem="fixo">
          <option value="" .selected=${live(!f.fixo)}>Escolha o fixo</option>${fixos.map(r => html`<option value="${r.id}" .selected=${live(r.id === f.fixo)}>${r.descricao}${+r.valor ? ' · ' + brl(+r.valor) : ''}</option>`)}
          <option value="novo" .selected=${live(f.fixo === 'novo')}>+ Novo fixo</option></select></div>
        ${f.fixo === 'novo' ? html`<div class="campo frem-novo"><label for="frem-nome">Nome do fixo</label><input id="frem-nome" class="inp" ${classes({ erro: f.erro && !String(f.novoNome || '').trim() })} data-frem="novoNome" aria-required="true" .value=${valorVivo(f.novoNome)} autocomplete="off" maxlength="60">
          <div class="ajuda">Todo dia ${f.dia}, em Assinaturas. O valor vem da leitura do e-mail.</div></div>` : ''}` : ''}
      ${f.erro ? html`<div class="msg-erro">${f.erro}</div>` : ''}`,
    pe: html`<button class="btn pri" data-a="frem-salvar">${ic('check')}Salvar</button>`,
  };
}
export function salvarRemetente() {
  const f = FREM;
  if (f.acao === 'fixo' && !f.fixo) { f.erro = 'Escolha o fixo.'; pintarFolha(); return; }
  if (f.acao === 'fixo' && f.fixo === 'novo' && !f.novoNome.trim()) { f.erro = 'Escreva o nome do fixo.'; pintarFolha(); return; }
  // o fixo novo: uma despesa de todo mês, em Assinaturas, no dia do e-mail; o valor vem da primeira leitura
  const novo = f.acao === 'fixo' && f.fixo === 'novo' ? { id: 'r-' + uid(), tipo: 'despesa', descricao: f.novoNome.trim().slice(0, 60), valor: 0,
    categoria: S.d.categorias.some(c => c.id === 'c-assinaturas') ? 'c-assinaturas' : (S.d.categorias.find(c => c.tipo === 'despesa') || {}).id || '',
    conta: '', cartao: false, obs: '', dia: f.dia, inicio: /^\d{4}-\d{2}$/.test(f.ym) ? f.ym : ymHoje(), fim: null } : null;
  const fixo = novo ? novo.id : f.fixo, nomeFx = novo ? novo.descricao : (S.d.recorrencias.find(r => r.id === fixo) || {}).descricao || '';
  const regra = f.acao === 'fixo' ? { de: f.de, acao: 'fixo', fixo } : f.acao === 'nunca' ? { de: f.de, acao: 'nunca' } : null;
  const ler = f.acao === 'fixo' && ['fora', 'erro', 'ignorado'].includes(f.estado), id = f.id;
  const msg = f.acao === 'nunca' ? `Os e-mails de ${f.de} não entram mais` : f.acao === 'fixo' ? `Os e-mails de ${f.de} vão para ${nomeFx}` : 'Pronto';
  persistir(d => {
    if (novo) d.recorrencias.push(novo);
    d.ajustes.email_remetentes = (d.ajustes.email_remetentes || []).filter(r => r.de !== f.end && r.de !== f.dom);
    if (regra) d.ajustes.email_remetentes.push(regra);
  }, msg).then(ok => {
    if (!ok) return;
    fecharFolha();
    if (ler) emailAcao('ler', id, ''); else carregarEmails(true);
  });
}
// Conferência: uma despesa vira fixo (o Fixo da linha): um fixo que já existe (o mês dele recebe o valor) ou um novo,
// feito da própria linha (nome, valor, categoria, conta e o dia da data); Não é fixo desfaz
export const diaDe = data => +String(data || '').slice(8, 10) || 1;
export function abrirFixoIA(k) {
  const it = IAS && IAS.itens[k];
  if (!it) return;
  const fixos = fixosAtivos().filter(r => r.tipo !== 'receita'), perto = semAcento(it.descricao).slice(0, 5);
  // o fixo de nome parecido vem primeiro
  fixos.sort((a, b) => (semAcento(b.descricao).startsWith(perto) ? 1 : 0) - (semAcento(a.descricao).startsWith(perto) ? 1 : 0));
  const op = (v, icone, t, sub) => html`<button class="op" data-a="ia-fixo-usar" data-i="${k}" data-v="${v}"><div class="op-ic">${ic(icone)}</div><div class="op-t"><b>${t}</b><span>${sub}</span></div>${it.fixo === v ? ic('check', 'chev') : ''}</button>`;
  abrirFolha(() => ({
    titulo: 'Despesa fixa',
    corpo: html`<p class="da-intro junta">${it.descricao} · ${brl(it.valor)}</p><div class="ia-fixos">
      ${op('novo', 'plus', 'Novo fixo', `${emTexto(it.descricao)} · ${brl(it.valor)} todo dia ${diaDe(it.data)}`)}
      ${fixos.map(r => op(r.id, 'repeat', r.descricao, `${+r.valor ? brl(+r.valor) + ' · ' : ''}todo dia ${r.dia}`))}
      ${it.fixo ? op('', 'x', 'Não é fixo', 'Lança só este.') : ''}</div>`,
  }), null, true);
}
export function usarFixoIA(k, v) {
  const it = IAS && IAS.itens[k];
  if (!it) return;
  const r = v && v !== 'novo' && S.d.recorrencias.find(x => x.id === v);
  if (!v) { delete it.fixo; delete it.fixoNome; delete it.fixoMes; }
  else Object.assign(it, { fixo: r ? r.id : 'novo', fixoNome: r ? r.descricao : it.descricao, fixoMes: ymDe(it.data) });
  if (r && r.categoria && S.d.categorias.some(c => c.id === r.categoria)) it.categoria = r.categoria;
  if (r && r.conta && contaDe(r.conta)) { it.conta = r.conta; it.noCartao = !!r.cartao && !!contaDe(r.conta).cartao; }
  fecharFolha(false, true);
}
// a fatura de um remetente ligado a um fixo: o fixo (se ainda existe e está ativo)
function fixoDoEmail(it) {
  const rg = it && it.endereco ? regraEmail(it.endereco) : null;
  return rg && rg.acao === 'fixo' && fixosAtivos().some(r => r.id === rg.fixo) ? rg.fixo : '';
}
// o que a IA leu vai para o fixo do mês: o mês já lançado muda o valor (e fica pago, se for); senão, o mês é lançado.
// Um fixo sem valor (criado pelo e-mail) fica com o valor lido, e sem conta, com a conta do lançamento.
export function lancarNoFixo(d, it, cartao, pago) {
  const r = d.recorrencias.find(x => x.id === it.fixo), ym = it.fixoMes || ymDe(it.data), pg = pago(it.data);
  if (!(+r.valor > 0)) r.valor = it.valor;
  if (!r.conta && it.conta) Object.assign(r, { conta: it.conta, cartao });
  const m = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
  if (m) {
    Object.assign(m, { valor: it.valor, conta: it.conta || m.conta, cartao, categoria: it.categoria || m.categoria });
    if (!m.pago) Object.assign(m, { pago: pg, data: it.data });
    if (it.id_banco) m.id_banco = it.id_banco;
    delete m.pulado;
  } else d.lancamentos.push(materializar(Object.assign({}, r, { valor: it.valor, data: it.data, recorrencia: r.id, competencia: ym, pago: pg, conta: it.conta || '', cartao, categoria: it.categoria || r.categoria }), it.id_banco ? { id_banco: it.id_banco } : {}));
}
export function emailDeAdicionar() {
  const i = $('#email-de'), v = String(i ? i.value : '').trim().toLowerCase().replace(/^.*<([^>]+)>.*$/, '$1').replace(/\s+/g, '').replace(/^@/, '');
  if (!v) { if (i) i.focus(); return; }
  if (i) i.value = '';
  persistir(d => { const l = d.ajustes.email_de || []; if (!l.includes(v)) d.ajustes.email_de = [...l, v].slice(0, 20); });
}
