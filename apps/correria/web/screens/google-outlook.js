/* O Google e o Outlook. */
import { askFor } from "../api/server.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, againNewsBadge, came } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { ADM_ONLY, hdr, label, rowTitle } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { manages } from "../shared/home-assistant.js";
import { asText, html, intercalar, live, chunks, valorVivo } from "../shared/lit.js";
import { joinAnd } from "./boards.js";
import { whenG } from "./find-things.js";
import { govEmails } from "./gov-emails.js";
import { iaOn } from "./rounds-ask.js";
import { shortWhen } from "./settings-house.js";
import { HOURS, weatherChoice } from "./settings-messages.js";
import { activateApi, googleSteps } from "./settings-screen.js";

/* Configurações › Integrações › Conta do Google, desligada de início: cada lista que a pessoa escolher vira uma planilha no Google Drive
   dela, e o Resumo do mês e os blocos do MemorIA, documentos. O login usa o ID do cliente do Gemini Notebook, se houver; da conta só vem
   o começo do e-mail, do cliente, o fim da chave, e nenhum token.
   O login aparece uma vez, no quadro da primeira chave ligada; quem entrou só para as planilhas permite o Gmail no quadro dos e-mails,
   sem perder as planilhas. O Google Agenda e o Google Tasks, só no site com a base nele: no Home Assistant, eles já chegam pela
   integração dele */
const G_ICONS = { lancamentos: 'wallet', investimentos: 'trending-up', itens: 'package', compras: 'cart', tarefas: 'list-checks', agenda: 'calendar-days' };
export function loadBlocksG() {
  return askFor('google/blocos').then(r => { S.gBlocos = r.blocos || []; came('google_blocos'); render(); }).catch(err => { WAS_MISSING.google_blocos = err; render(); });
}
// as partes do cartão, na ordem: a primeira ligada leva o login, o nome da conta e o Sair; apis: as que a pessoa ativa no Google Cloud
function googleParts(e) {
  const g = e.google || {}, m = e.emails || {}, A = e.agendas || {}, ofIt = (id, name, api) => ({ id, nome: name, on: !!(A[id] || {}).on, pode: !(A[id] || {}).falta, apis: [[api, name]] });
  return [{ id: 'planilhas', nome: 'o Google Drive', on: !!g.ligado, pode: true, apis: [['sheets', 'Google Planilhas'], ['drive', 'Google Drive']] },
    { id: 'emails', nome: 'Gmail', on: !!m.on, pode: !!m.permitido, apis: [['gmail', 'Gmail']] },
    ofIt('google_agenda', 'Google Agenda', 'calendar-json'), ofIt('google_tarefas', 'Google Tasks', 'tasks')].filter(p => p.on);
}
const ownerG = (e, id) => (googleParts(e)[0] || {}).id === id;
export const accountG = e => html`<div class="status">Conectado · ${asText(e.google.conta.email).replace('…', '…\u2060')}</div>${manages() ? '' : ADM_ONLY}`;
// o que falta permitir, tudo num login só, no quadro da primeira que falta; nos outros, só a frase
export function allowG(e, id) {
  const missing = googleParts(e).filter(p => !p.pode), me = missing.find(p => p.id === id);
  return chunks([missing[0] === me ? loginGoogle(e, `Falta permitir ${joinAnd(missing.map(p => 'o ' + p.nome))}`) : html`<div class="status manual">Falta permitir o ${me.nome}</div>`, ownerG(e, id) && manages() ? html`<div class="data-actions">${LEAVE_G}</div>` : '']);
}
export function googleCard(e) {
  const g = e.google || {}, m = e.emails || {}, A = e.agendas || {}, board = body => html`<div class="sub-op"><div class="sub-box">${body}</div></div>`;
  const key = (id, a, on, iconName, name, sentence) => html`<div class="line-sw" id="${id}"><div>${rowTitle(iconName, name)}<span>${sentence}</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="${a}" role="switch" aria-checked="${!!on}" aria-label="${name}"></button></div>`;
  return html`<section class="card" id="google">${hdr('cloud', 'Conta do Google')}
      ${key('google-chave', 'google-ligar', g.ligado, 'sheet', 'Listas em planilhas', 'As listas da casa em planilhas do seu Google Drive, sempre em dia.')}
      ${g.ligado ? board(g.conta.conectado ? googleLists(g) : loginGoogle(e)) : ''}
      ${key('emails-chave', 'emails-ligar', m.on, 'mail', 'E-mails do governo', `Os avisos do governo que chegam no seu Gmail viram mensagem ${iaOn(e) ? 'na Conversa' : 'nos Gráficos'} e no celular.`)}
      ${m.on ? board(govEmails(e)) : ''}
      ${A.disponivel ? OUTSIDE.filter(x => x.conta === 'google').map(x => chunks([externalKey(e, x), A[x.id].on ? board(fromOutside(e, x)) : ''])) : ''}</section>`;
}
/* As agendas e as listas de fora no site: quais aparecem. Quem lê e grava nelas é a ponte do site; o CronologIA e o ResolvIA mostram como as outras */
export const OUTSIDE = [
  { id: 'google_agenda', conta: 'google', icone: 'calendar-days', nome: 'Google Agenda', frase: 'As suas agendas do Google no CronologIA. O que muda num lado muda no outro.', quais: 'Quais agendas', ver: true },
  { id: 'google_tarefas', conta: 'google', icone: 'list-checks', nome: 'Google Tasks', frase: 'As suas listas do Google no ResolvIA. O que muda num lado muda no outro.', quais: 'Quais listas', dica: 'O Google guarda só o dia do prazo, sem a hora.' },
  { id: 'outlook', conta: 'outlook', icone: 'calendar-days', nome: 'Agenda do Outlook', frase: 'As suas agendas do Outlook no CronologIA. O que muda num lado muda no outro.', quais: 'Quais agendas', ver: true, a: true }];
const externalKey = (e, x) => html`<div class="line-sw" id="outside-${x.id}"><div>${rowTitle(x.icone, x.nome)}<span>${x.frase}</span></div>
        <button class="sw${e.agendas[x.id].on ? ' on' : ''}" data-a="fora-ligar" data-v="${x.id}" role="switch" aria-checked="${!!e.agendas[x.id].on}" aria-label="${x.nome}"></button></div>`;
function fromOutside(e, x) {
  const a = e.agendas[x.id], owner = ownerG(e, x.id);
  if (!e.google.conta.conectado) return owner ? loginGoogle(e) : html`<div class="status manual">Falta entrar com o Google</div>`;
  if (a.falta) return allowG(e, x.id);
  const leaves = owner && manages();
  return html`${owner ? accountG(e) : ''}${outsideChoices(a, x)}
      <div class="data-actions${leaves ? ' two-cols' : ''}">${leaves ? LEAVE_G : ''}<button class="btn out" data-a="fora-atualizar" data-v="${x.id}">${ic('refresh', 'ic-s')}Atualizar agora</button></div>`;
}
function outsideChoices(a, x) {
  const errors = [...new Set(a.itens.filter(i => i.sim && i.erro).map(i => i.erro))], so = x.ver && a.itens.some(i => !i.grava);
  return html`${a.erro ? html`<div class="status error"><span>${a.erro}${a.link ? html` ${site(a.link[1], a.link[0])}` : ''}</span></div>` : ''}
      ${errors.map(t => html`<div class="status error"><span>${joinAnd(a.itens.filter(i => i.sim && i.erro === t).map(i => i.nome))}: ${t}</span></div>`)}
      ${a.itens.length ? html`<div class="form-field">${rowTitle(x.icone, x.quais)}
        <div class="chips-time" role="group" aria-label="${x.quais}">${a.itens.map(i => html`<button class="chip${i.sim ? ' on' : ''}" data-a="fora-escolher" data-v="${x.id}" data-id="${i.id}" aria-pressed="${i.sim}">${ic(i.grava ? x.icone : 'eye', 'ic-s')}${i.nome}</button>`)}</div>
        ${so || x.dica ? html`<span class="tip-text">${so ? 'As que têm o olho são só para ver.' : x.dica}</span>` : ''}</div>` : a.erro ? '' : html`<div class="status manual">Procurando…</div>`}`;
}
/* A conta da Microsoft: o ID do aplicativo que a pessoa registrou e o login pelo código, colado na página dela. Enquanto o código espera, a tela
   pergunta a cada 4 segundos (o relógio do fim deste arquivo) */
export function outlookCard(e) {
  const A = e.agendas || {}, x = OUTSIDE.find(y => y.id === 'outlook');
  if (!A.disponivel) return '';
  return html`<section class="card" id="outlook">${hdr('cloud', 'Conta do Outlook')}
      ${externalKey(e, x)}${A.outlook.on ? html`<div class="sub-op"><div class="sub-box">${e.outlook.conectado && !A.outlook.falta ? html`<div class="status">Conectado${e.outlook.email ? ` · ${asText(e.outlook.email).replace('…', '…\u2060')}` : ''}</div>${outsideChoices(A.outlook, x)}
        ${manages() ? '' : ADM_ONLY}<div class="data-actions${manages() ? ' two-cols' : ''}">${manages() ? html`<button class="btn risk" data-a="outlook-sair">${ic('unlink', 'ic-s')}Sair da conta</button>` : ''}<button class="btn out" data-a="fora-atualizar" data-v="outlook">${ic('refresh', 'ic-s')}Atualizar agora</button></div>` : loginOutlook(e.outlook)}</div></div>` : ''}</section>`;
}
function loginOutlook(o) {
  if (!manages()) return html`<div class="status ${o.vencido || o.erro ? 'error' : 'manual'}">${o.erro || o.vencido || 'Falta entrar com o Outlook'}</div>${ADM_ONLY}`;
  if (!o.cliente) {
    return html`<div class="yt-learn-more"><p>Uma vez só, com a sua conta da Microsoft:</p><ol>
          <li>Em ${site('https://go.microsoft.com/fwlink/?linkid=2083908', 'Registros de aplicativo')}, toque em <b>Novo registro</b>, dê um nome e escolha <b>Qualquer locatário do Entra ID + contas pessoais da Microsoft</b>.</li>
          <li>Toque em <b>Registrar</b>, abra <b>Autenticação</b> e ligue <b>Permitir fluxos de clientes públicos</b>.</li>
          <li>Em <b>Visão geral</b>, copie o <b>ID do aplicativo (cliente)</b> e cole aqui.</li></ol>
          <p>Se a página pedir um diretório, crie antes a ${site('https://azure.microsoft.com/pricing/purchase-options/azure-account', 'conta gratuita do Azure')} com o mesmo e-\u2060mail.</p></div>
        <div class="form-field">${label('f-o-id', 'key', 'ID do aplicativo')}<input id="f-o-id" class="inp" type="text" data-f="o-id" .value=${valorVivo(S.form['o-id'] || '')} autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="00000000-0000-0000-0000-000000000000"></div>
        <div class="data-actions"><button class="btn pri" data-a="outlook-cliente">${ic('check', 'ic-s')}Salvar</button></div>`;
  }
  if (o.codigo) {
    return html`<div class="status manual">Falta entrar com o Outlook</div>
        <div class="yt-learn-more"><ol><li>Copie o código e abra a página da Microsoft.</li><li>Cole o código lá, escolha a conta e toque em <b>Aceitar</b>.</li><li>Volte aqui: as agendas aparecem sozinhas.</li></ol></div>
        <div class="form-field">${label('f-o-code', 'key', 'Código')}<div class="copy-button"><input id="f-o-code" class="inp" readonly .value=${valorVivo(o.codigo)}><button class="btn small out" data-a="copiar" data-v="f-o-code" aria-label="Copiar o código">${ic('copy', 'ic-s')}Copiar</button></div></div>
        <div class="data-actions two-cols"><button class="btn out" data-a="outlook-cancelar">${ic('x', 'ic-s')}Cancelar</button><a class="btn pri" href="${o.pagina}" target="_blank" rel="noopener noreferrer">${ic('external-link', 'ic-s')}Abrir a página</a></div>`;
  }
  return html`<div class="status ${o.vencido || o.erro ? 'error' : 'manual'}">${o.erro || o.vencido || 'Falta entrar com o Outlook'}</div>
      <div class="data-actions two-cols"><button class="btn risk" data-a="outlook-esquecer">${ic('trash', 'ic-s')}Apagar o ID</button><button class="btn pri" data-a="outlook-login">${ic('external-link', 'ic-s')}Entrar com o Outlook</button></div>`;
}
// falta: já entrou, e só uma parte não foi permitida; a mesma conta entra de novo, e o que ela já tinha dado continua valendo
export function loginGoogle(e, missing = '') {
  if (!manages()) return html`<div class="status ${e.google.conta.vencido ? 'error' : 'manual'}">${e.google.conta.vencido || missing || 'Falta entrar com o Google'}</div>${ADM_ONLY}`;
  const g = e.google.conta, c = { ...g, do_notebook: g.do_notebook && g.tem_notebook };  // o ID pode ter saído do Gemini Notebook depois: aí é uma cópia daqui
  const activate = googleParts(e).filter(p => !missing || !p.pode).flatMap(p => p.apis).map(x => html`o ${activateApi(...x)}`);
  const field = (id, iconName, title, kind, hint) => html`<div class="form-field">${label('f-' + id, iconName, title)}<input id="f-${id}" class="inp" type="${kind}" data-f="${id}" .value=${valorVivo(S.form[id] || '')} autocomplete="off" spellcheck="false" placeholder="${hint}"></div>`;
  if (!c.cliente) {
    return html`${googleSteps()}
        ${field('g-id', 'key', 'ID do cliente', 'text', '…apps.googleusercontent.com')}
        ${field('g-seg', 'lock', 'Chave secreta do cliente', 'password', 'Cole aqui')}
        <div class="data-actions${c.tem_notebook ? ' two-cols' : ''}">${c.tem_notebook ? html`<button class="btn out" data-a="google-outro">${ic('notebook', 'ic-s')}Usar o do Gemini Notebook</button>` : ''}<button class="btn pri" data-a="google-cliente">${ic('check', 'ic-s')}Salvar</button></div>`;
  }
  return html`<div class="status ${c.vencido ? 'error' : 'manual'}">${c.vencido || missing || 'Falta entrar com o Google'}</div>
        <div class="yt-learn-more">${c.do_notebook && !missing ? html`<p>Vale o ID do cliente que já está no Gemini Notebook.</p>` : ''}<ol>${c.vencido ? '' : html`
          <li>Ative ${intercalar(activate.slice(0, -1), ', ')}${activate.length > 1 ? ' e ' : ''}${activate[activate.length - 1]} no mesmo projeto.</li>`}
          <li>Toque em <b>Entrar com o Google</b>, escolha a ${missing ? 'mesma ' : ''}conta, marque todas as caixas e toque em <b>Continuar</b>.</li>
          <li>No fim, a página não abre, e tudo bem: copie o endereço inteiro da barra (começa com http://127.0.0.1) e cole aqui.</li></ol>${c.vencido ? html`
          <p>Para o login não vencer de novo, passe o app para <b>Em produção</b> em ${site('https://console.cloud.google.com/auth/audience', 'Público-alvo')} antes de entrar.</p>` : c.do_notebook || missing ? '' : html`
          <p>Se aparecer <b>redirect_uri_mismatch</b>: o cliente não é do tipo App para computador. Toque em <b>Apagar o ID do cliente</b> e crie outro.</p>`}</div>
        ${field('g-end', 'link', 'Endereço copiado', 'text', 'http://127.0.0.1…')}
        <div class="data-actions two-cols"><button class="btn out" data-a="google-login">${ic('external-link', 'ic-s')}Entrar com o Google</button><button class="btn pri" data-a="google-concluir">${ic('check', 'ic-s')}Concluir</button></div>
        ${missing ? '' : html`<div class="data-actions">${c.do_notebook ? html`<button class="btn out" data-a="google-outro" data-v="1">${ic('key', 'ic-s')}Usar outro ID do cliente</button>` : html`<button class="btn risk" data-a="google-esquecer">${ic('trash', 'ic-s')}Apagar o ID do cliente</button>`}</div>`}`;
}
export const LEAVE_G = html`<button class="btn risk" data-a="google-sair">${ic('unlink', 'ic-s')}Sair da conta</button>`;
// uma de cada: a última vez, o erro com o próximo passo e o Abrir
export const goingG = x => x.fazendo || (x.espera && !x.erro);
export const ofGoogle = g => (g && g.conta && g.ligado && g.conta.conectado ? [...g.listas.filter(x => x.on), ...(g.resumo.on ? [{ ...g.resumo, nome: 'Resumo do mês', doc: true }] : []), ...g.blocos.map(x => ({ ...x, doc: true }))] : []);
function googleRow(x) {
  const o = x.doc ? 'o' : 'a';
  return html`<li><span><b>${x.nome}</b>${goingG(x) ? html`<small>Atualizando…</small>` : x.em ? html`<small>Atualizad${o} ${shortWhen(x.em).replace(' ', ' às ')}</small>` : ''}
        ${x.erro && !x.fazendo ? html`<small class="error">${x.erro}${x.espera ? ' Tento de novo sozinho.' : ''}${x.link.length ? html` ${site(x.link[1], x.link[0])}` : ''}</small>` : ''}${x.nova ? html`<small>${x.doc ? 'Não achei o documento de antes: este é novo.' : 'Não achei a planilha de antes: esta é nova.'}</small>` : ''}</span>
        ${x.abrir ? html`<a class="btn out small" href="${x.abrir}" target="_blank" rel="noopener noreferrer" aria-label="Abrir ${x.nome} no Google">${ic('external-link', 'ic-s')}Abrir</a>` : ''}</li>`;
}
function googleLists(g) {
  if (g.memoria && !S.gBlocosPedidos) { S.gBlocosPedidos = true; loadBlocksG(); }
  const chip = (on, key, iconName, name) => html`<button class="chip${on ? ' on' : ''}" data-a="google-escolher" data-v="${key}" data-nome="${name}" aria-pressed="${!!on}">${ic(iconName, 'ic-s')}${name}</button>`;
  const group = (name, chips) => html`<div class="chips-time" role="group" aria-label="${name}">${chips}</div>`;
  // os blocos do MemorIA, na ordem de lá; um marcado que saiu de lá (apagado, arquivado) fica no fim, para dar para desmarcar
  const markedItems = new Set(g.blocos.map(b => b.id)), B = g.memoria && S.gBlocos || [], blocks = [...B, ...g.blocos.filter(b => !B.some(x => x.id === b.id))];
  const everyOne = ofGoogle(g), walking = everyOne.some(goingG), day = whenG(g.proxima);
  return html`${accountG(S.e)}
      <div class="form-field">${rowTitle('sheet', 'Quais listas')}
        ${g.listas.length ? html`${group('Quais listas', g.listas.map(x => chip(x.on, x.id, G_ICONS[x.id], x.nome)))}<span class="tip-text">Uma planilha para cada. Telefones, IMEI e números de série ficam de fora.</span>` : html`<span class="tip-text">Nenhum módulo ligado tem uma lista.</span>`}</div>
      <div class="line-sw" id="google-summary"><div>${rowTitle('file-text', 'Resumo do mês')}<span>Um documento por mês, com o que aconteceu nos módulos.</span></div>
        <button class="sw${g.resumo.on ? ' on' : ''}" data-a="google-escolher" data-v="resumo" role="switch" aria-checked="${!!g.resumo.on}" aria-label="Resumo do mês"></button></div>
      ${g.memoria || blocks.length ? html`<div class="form-field" id="google-blocks">${rowTitle('notebook-text', 'Blocos do MemorIA')}
        ${blocks.length ? chunks([group('Blocos do MemorIA', blocks.map(b => chip(markedItems.has(b.id), 'bloco:' + b.id, 'notebook-text', b.nome))), WAS_MISSING.google_blocos ? againNewsBadge('google_blocos') : html`<span class="tip-text">Um documento para cada.</span>`]) : WAS_MISSING.google_blocos ? againNewsBadge('google_blocos') : html`<span class="tip-text">${S.gBlocos ? 'Nenhum bloco.' : 'Procurando os blocos…'}</span>`}</div>` : ''}
      ${everyOne.length ? html`<div class="form-field">${rowTitle('refresh', 'Atualizar')}${weatherChoice('google_cada')}</div>
      ${g.cada ? html`<div class="form-field">${label('google-time', 'clock', 'Horário')}<select id="google-time" class="inp" data-google-hora aria-label="Horário das planilhas">${HOURS.map(h => html`<option value="${h}" .selected=${live(h === g.hora)}>${h}</option>`)}</select><span class="tip-text">Próxima vez: ${day}.</span></div>` : ''}
      <div class="form-field">${rowTitle('cloud', 'No seu Google Drive')}<ul class="zips" id="google-files">${everyOne.map(googleRow)}</ul></div>` : ''}
      ${manages() || everyOne.length ? html`<div class="data-actions${manages() && everyOne.length ? ' two-cols' : ''}">${manages() ? LEAVE_G : ''}${everyOne.length ? html`<button class="btn out" data-a="google-atualizar" ?disabled=${walking}>${ic('refresh', 'ic-s')}${walking ? 'Atualizando…' : 'Atualizar agora'}</button>` : ''}</div>` : ''}`;
}
