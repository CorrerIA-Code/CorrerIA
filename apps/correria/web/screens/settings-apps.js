/* Configurações › Aplicativos: o WhatsApp, quem conversa e os apps. */
import { capitalize } from "../components/ai-usage.js";
import { ic } from "../components/icons.js";
import { ENABLE_APPS, together } from "../components/news-badge.js";
import { S } from "../core/state.js";
import { DUCK, META, CLOUD, hdr, phoneNum, label, ownerOnly, rowTitle } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { manages } from "../shared/home-assistant.js";
import { attrs, asText, html, chunks, valorVivo } from "../shared/lit.js";
import { when } from "./conversations.js";
import { icApp } from "./home.js";
import { iaOn } from "./rounds-ask.js";
import { moreOptions, numberField } from "../components/more-options.js";

// O preço da Meta, da tabela: «As 1.000 primeiras respostas do mês são grátis. Depois, a Meta cobra US$ 0,0068 por resposta.»
const replyPrice = ({ gratis: freeOfCharge, dolar: dollar }) => (!dollar ? 'As respostas são grátis.'
  : `${freeOfCharge ? `As ${freeOfCharge.toLocaleString('pt-BR')} primeiras respostas do mês são grátis. Depois, a` : 'A'} Meta cobra ${together('US$ ' + dollar.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 4 }))} por resposta.`);
export function whatsAppCard(e) {
  const c = e.config;
  let st;
  if (!e.pronto) st = html`<div class="status manual">Falta configurar: o ID do número, o token e a chave secreta.</div>`;
  else if (e.conta) st = html`<div class="status">${e.conta.numero}${e.conta.nome ? ' · ' + asText(e.conta.nome) : ''}</div>`;
  else st = html`<div class="status manual">Configurado. Toque em Conferir para testar com a Meta.</div>`;
  const f = e.fala || {};  // O áudio é do WhatsApp
  const audio = !e.pronto ? '' : f.pronta ? html`<div class="status">Áudios do WhatsApp viram texto pelo ${f.nome}.</div>`
    : html`<div class="status manual">Áudios do WhatsApp não viram texto. ${f.motivo || 'Falta a fala para texto no Home Assistant.'}</div>`;
  // Liga e desliga como o conector MCP; ligado, o resto fica no quadro embaixo da chave
  const use = html`<div class="line-sw"><div>${rowTitle('chat', 'Usar o WhatsApp')}<span>As pessoas da casa conversam com os módulos pelo WhatsApp.</span></div>
        <button class="sw${c.whatsapp ? ' on' : ''}" data-a="whatsapp" role="switch" aria-checked="${!!c.whatsapp}" aria-label="Usar o WhatsApp"></button></div>`;
  if (!c.whatsapp) return html`<section class="card" id="whatsapp">${hdr('chat', 'WhatsApp')}
      <p class="lead">A conta do WhatsApp Business, criada no ${site(META, 'painel da Meta')}.</p>${use}</section>`;
  return html`<section class="card" id="whatsapp">${hdr('chat', 'WhatsApp')}
      <p class="lead">A conta do WhatsApp Business, criada no ${site(META, 'painel da Meta')}.</p>${use}
      <div class="sub-op"><div class="sub-box">
      ${e.pronto ? html`<div class="line-sw"><div>${rowTitle('send', 'Responder pelo WhatsApp')}<span>A IA responde as mensagens que chegam. ${replyPrice(e.preco_whatsapp)}</span></div>
        <button class="sw${c.ligado ? ' on' : ''}" data-a="ligado" role="switch" aria-checked="${c.ligado}" aria-label="Responder pelo WhatsApp"></button></div>` : ''}
      ${st}${audio}
      ${ownerOnly(html`<div class="form-field">${label('f-number', 'hash', 'ID do número de telefone')}
        <input id="f-number" class="inp" inputmode="numeric" autocomplete="off" data-f="numero_id" .value=${valorVivo(S.form.numero_id != null ? S.form.numero_id : c.numero_id)} placeholder="Ex.: 109876543210"></div>
      <div class="form-field">${label('f-token', 'key', 'Token de acesso')}
        <input id="f-token" class="inp" type="password" autocomplete="off" data-f="token" .value=${valorVivo(S.form.token || '')} placeholder="${c.token ? asText(c.token) + ' · cole outro para trocar' : 'Do usuário do sistema, que não vence'}"></div>
      <div class="form-field">${label('f-secret', 'lock', 'Chave secreta do aplicativo')}
        <input id="f-secret" class="inp" type="password" autocomplete="off" data-f="segredo" .value=${valorVivo(S.form.segredo || '')} placeholder="${c.segredo ? asText(c.segredo) + ' · cole outra para trocar' : 'Configurações do app › Básico'}"></div>`)}
      <button class="btn out is-wide" data-a="conferir" ?disabled=${!e.pronto}>${ic('refresh', 'ic-s')}Conferir com a Meta</button>
      </div></div>
    </section>`;
}

const nameOfSettingsApps = x => { try { return x ? new URL(x).hostname : ''; } catch { return ''; } };
// O túnel é do conector; o webhook só passa por ele quando o endereço é o mesmo
const viaCloud = (e, mcp) => { const t = (e.webhook || {}).tunel || {}, M = e.mcp || {}, end = (e.config || {}).endereco;
  return !!t.ligado && (mcp || (!!end && nameOfSettingsApps(end) === nameOfSettingsApps(M.endereco))); };
// O app Duck DNS e o IP para onde o endereço leva
const DUCK_NOTICE = { parado: ['O app Duck DNS está parado', 'Em Configurações › Aplicativos › Duck DNS, toque em Iniciar.'],
  sem_dominio: ['O app Duck DNS está sem domínio', 'Na Configuração do app Duck DNS, ponha o domínio deste endereço e reinicie o app.'],
  outro_dominio: ['O app Duck DNS atualiza outro domínio', 'Na Configuração do app Duck DNS, ponha o domínio deste endereço e reinicie o app.'] };
function healthOf(sd, host) {
  const out = [], duck = host.endsWith('.duckdns.org'), error = (t, p, a) => html`<div class="status error" ${attrs(a)}><span><b>${t}</b> · ${p}</span></div>`;
  if (DUCK_NOTICE[sd.duck]) out.push(error(...DUCK_NOTICE[sd.duck], { 'data-duck': '' }));
  if (sd.existe === false) out.push(error('O endereço não existe na internet', duck ? 'Confira o nome aqui e no app Duck DNS.' : 'Confira o nome.', { 'data-ip': '' }));
  else if (sd.leva) out.push(error('O endereço leva a outro IP', `A casa está no ${asText(sd.casa)}, e o endereço leva ao ${asText(sd.leva)}. `
    + (duck ? 'Reinicie o app Duck DNS e confira o domínio e o token dele.' : 'Confira o serviço que atualiza o endereço.'), { 'data-ip': '' }));
  return out;
}

// O caminho de fora até aqui: de que endereço é o certificado, a porta no endereço e a última conexão de fora (assim dá para saber se o que falta é
// o Duck DNS, o roteador ou o certificado)
export function outsidePath(e, noCert, { mcp = false } = {}) {
  // O conector MCP tem o endereço público dele (e.mcp.endereco); o webhook, o seu
  const w = e.webhook || {}, M = e.mcp || {}, end = (mcp ? M.endereco : (e.config || {}).endereco) || '', f = w.fora || {}, out = [], t = w.tunel || {};
  const checks = mcp ? M.cert_confere : w.cert_confere;
  // Pelo túnel da Cloudflare, o https e a porta 443 são os dela: só a última conexão que chegou por ele
  if (viaCloud(e, mcp)) {
    if (!t.aberto) out.push(html`<div class="status error" data-outside><span><b>A porta ${t.porta} não abriu</b> · Reinicie o CorrerIA.</span></div>`);
    else if (end) out.push(t.em ? html`<div class="status" data-outside>Chegou uma conexão pelo túnel ${when(t.em)}.</div>`
      : html`<div class="status manual" data-outside><span><b>Nada chegou pelo túnel desde que o CorrerIA abriu</b> · Confira o app Cloudflared e abra o endereço do conector.</span></div>`);
    return chunks(out);
  }
  if (!w.https) out.push(html`<div class="status manual"><span>${noCert}</span></div>`);  // num span: a linha é flex, e os links partiriam o texto
  else if (checks === false) out.push(html`<div class="status error"><span><b>O certificado é de ${w.cert_nome}</b> · No app ${DUCK()}, confira o domínio; depois reinicie o CorrerIA.</span></div>`);
  else out.push(html`<div class="status">Certificado ${w.cert_nome ? 'de ' + asText(w.cert_nome) : w.certificado} · porta ${w.porta}</div>`);
  out.push(...healthOf((w.saude || {})[nameOfSettingsApps(end)] || {}, nameOfSettingsApps(end)));
  let u = null;
  try { u = end ? new URL(end) : null; } catch { u = null; }
  // Com uma conexão de fora que abriu, a porta 443 já chega aqui (o aviso laranja ficava mesmo assim)
  if (u && !u.port && Number(w.porta) !== 443 && !(f.ok && f.via !== 'tunel')) out.push(html`<div class="status manual" data-porta><span>No roteador, mande a porta 443 para a ${w.porta}: o endereço não tem o <b>:${w.porta}</b> no fim.</span></div>`);
  // O Claude (e outras IAs) só conectam na porta 443: com outra porta no endereço, o conector não abre
  if (mcp && u && u.port && u.port !== '443') out.push(html`<div class="status error" data-porta><span><b>As IAs só conectam na porta 443</b> · Tire o :${u.port} do endereço e, no roteador, mande a 443 para a ${w.porta} (ou use o túnel da ${CLOUD()}).</span></div>`);
  if (end && w.https) out.push(!f.em ? html`<div class="status manual" data-outside><span><b>Nenhuma conexão de fora desde que o CorrerIA abriu</b> · Pelo 5G, abra o endereço do conector.</span></div>`
    : f.ok ? html`<div class="status" data-outside>Chegou uma conexão de fora ${when(f.em)}.</div>`
      : html`<div class="status error" data-outside><span><b>Chegou de fora ${when(f.em)}, mas não abriu</b> · ${f.erro}.</span></div>`);
  return chunks(out);
}

export function webhookCard(e) {
  const c = e.config, w = e.webhook;
  const cert = outsidePath(e, html`Sem certificado: instale o app ${DUCK()} com o Let's Encrypt (a ${site(META, 'Meta')} só aceita https).`);
  // Chegou assinada, mas a assinatura não conferiu
  const meta = w.assinatura_errada && (!w.ultimo || w.assinatura_errada > w.ultimo)
    ? html`<div class="status error" data-assinatura><span><b>Chegou uma mensagem, mas a assinatura não confere</b> · Copie de novo a chave secreta na ${site(META, 'Meta')}, em Configurações do app › Básico.</span></div>`
    : w.ultimo ? html`<div class="status">Última mensagem da Meta ${when(w.ultimo)}.</div>`
    : w.verificado_em ? html`<div class="status">A Meta confirmou o endereço ${when(w.verificado_em)}.</div>`
      : html`<div class="status manual">A Meta não confirmou o endereço.</div>`;
  return html`<section class="card" id="webhook">${hdr('link', 'Webhook na Meta')}
      <p class="lead">${viaCloud(e, false) ? html`O endereço que recebe as mensagens da ${site(META, 'Meta')}. Elas chegam pelo túnel da ${CLOUD()}, como as do conector.`
      : html`O endereço que recebe as mensagens da ${site(META, 'Meta')}, como o do ${DUCK()}. No roteador, mande a porta ${w.porta} para o Home Assistant.`}</p>
      <div class="form-field">${label('f-address', 'globe', 'Endereço público')}
        <input id="f-address" class="inp" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" data-f="endereco" .value=${valorVivo(S.form.endereco != null ? S.form.endereco : c.endereco)} placeholder="https://casa-exemplo.duckdns.org:${w.porta}"></div>
      ${c.webhook ? html`<ol class="instructions"><li>Na ${site(META, 'Meta')}, em WhatsApp › Configuração › <b>Webhook</b>, toque em Editar.</li><li>Cole a <b>URL de retorno</b> e o <b>Token de verificação</b> abaixo e toque em Verificar e salvar.</li><li>Em Campos do webhook, assine <b>messages</b>.</li></ol>
      <div class="form-field">${label('f-url', 'link', 'URL de retorno')}<div class="copy-button"><input id="f-url" class="inp" readonly .value=${valorVivo(c.webhook)}><button class="btn small out" data-a="copiar" data-v="f-url" aria-label="Copiar a URL de retorno">${ic('copy', 'ic-s')}Copiar</button></div></div>` : ''}
      <div class="form-field">${label('f-check', 'shield', 'Token de verificação')}<div class="copy-button"><input id="f-check" class="inp" readonly .value=${valorVivo(c.verificacao)}><button class="btn small out" data-a="copiar" data-v="f-check" aria-label="Copiar o token de verificação">${ic('copy', 'ic-s')}Copiar</button></div></div>
      ${cert}${meta}
    </section>`;
}

export function peopleCard(e) {
  const P = e.pessoas;
  const rows = chunks(P.map(p => html`<div class="person${p.numero ? ' with' : ''}"><span class="av">${(p.nome || '?').slice(0, 1).toUpperCase()}</span>
      <b>${p.nome}${p.fora ? html`<small>Não está mais no Home Assistant</small>` : ''}</b>
      <input class="inp" type="tel" inputmode="tel" autocomplete="off" ?disabled=${!manages()} data-pessoa="${p.id}" .value=${valorVivo(phoneNum(p.numero))} placeholder="55 11 99999-0000" aria-label="WhatsApp de ${p.nome}"></div>`));
  return html`<section class="card" id="pessoas">${hdr('users', 'Quem conversa')}
      <p class="lead">Só esses números recebem resposta. Os outros ficam em Últimas mensagens, sem resposta.</p>${manages() ? '' : html`<p class="tip-text">Só quem administra muda os números.</p>`}
      ${rows || html`<p class="empty-text">Nenhuma pessoa da casa no Home Assistant.</p>`}
    </section>`;
}

// o que a Conversa ou, sem a IA, uma IA conectada pelo MCP faz em cada app: consultar e mudar (as ferramentas) ou só perguntar à IA dele e, além de texto, mandar
// fotos e PDF (pelo correria.json dele)
function whatItDoes(e, a) {
  if (!iaOn(e)) return (e.mcp || {}).ligado && a.ferramentas ? `Uma IA conectada ${a.gravam ? 'consulta e muda' : 'só consulta'}.` : '';
  // O que o app recebe: o que ele lê com a IA dele (anexos) e o que as ferramentas dele recebem (guarda)
  const t = [...(a.anexos || []), ...(a.guarda || [])], photo = t.some(x => x.startsWith('image/')), pdf = t.includes('application/pdf');
  const le = photo && pdf ? 'fotos e PDF' : photo ? 'fotos' : pdf ? 'PDF' : '';
  const f = [...(a.ferramentas ? ['consulta', ...(a.gravam ? ['muda'] : [])] : a.conversa ? ['faz perguntas'] : []), ...(le ? [`manda ${le}`] : [])];
  return !f.length ? '' : `A Conversa ${f.length === 1 ? `só ${f[0]}` : `${f.slice(0, -1).join(', ')} e ${f[f.length - 1]}`}.`;
}
export function appsCard(e) {
  const A = e.apps;
  // Cada app diz Ligado (verde) ou Desligado ao lado do nome; os desligados vêm depois, embaixo de Desligados (n), com o ícone apagado
  const appName = a => html`<b class="wm">${a.nome.slice(0, -2)}<span>${a.nome.slice(-2)}</span></b>`;
  const st = on => html`<span class="app-st${on ? ' on' : ''}">${on ? 'Ligado' : 'Desligado'}</span>`;
  const itemList = A.length ? chunks(A.map(a => html`<div class="app-l"><span class="rot-ic">${ic(icApp(a.nome))}</span><span class="app-t"><span class="app-n">${appName(a)}${st(true)}</span><small>${capitalize(a.assunto || '')}</small>${a.erro ? html`<small class="le error">${a.erro}</small>` : whatItDoes(e, a) ? html`<small class="le">${whatItDoes(e, a)}</small>` : ''}</span></div>`))
    : html`<div class="status manual">Nenhum módulo ligado. ${ENABLE_APPS}</div>`;
  // Todos os apps da família aparecem; os que estão com a integração desligada, depois dos ligados, dizendo isso
  const D = e.apps_desligados || [];
  const outside = chunks(D.map(a => html`<div class="app-l off"><span class="rot-ic">${ic(icApp(a.nome))}</span><span class="app-t"><span class="app-n">${appName(a)}${st(false)}</span><small>${capitalize(a.assunto || '')}</small></span></div>`));
  return html`<section class="card" id="apps">${hdr('layers', 'Módulos')}
      ${itemList}${D.length ? html`<p class="apps-off-t">${ic('unlink', 'ic-s')}Desligados (${D.length})${A.length ? html`<small>Ligue no módulo: Mais › Configurações › Integrações › CorrerIA.</small>` : ''}</p>${outside}` : ''}
      ${A.length ? moreOptions('apps', numberField('modulo_espera', 'hourglass', 'Esperar um módulo por', 'Num aparelho antigo, ou logo depois de reiniciar, um módulo pode demorar a responder, e a Conversa segue sem ele.')) : ''}
    </section>`;
}

/* ---------- Configurações › Integrações › IA: qual IA conversa (no WhatsApp e aqui), como nos outros apps; o nome dela no que deu certo ou errado
   (sem cota, por exemplo) e no Uso da IA. E a que pesquisa na internet (a conversa da tela), vazia igual à de conversar */
/* Sem o Home Assistant (no site, com tudo guardado nele), o que depende dele some das Configurações */
// Sem o Home Assistant, quem conta o que o celular sabe é o aplicativo do site
export const onPhone = item => `No celular Android, no aplicativo CorrerIA, abra A sua conta › Este celular › Escolher o que os módulos usam e ligue ${item}.`;
