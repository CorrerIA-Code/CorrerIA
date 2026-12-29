/* Configurações › Aplicativos: o WhatsApp, quem conversa e os apps. */
import { maiuscula } from "../components/ai-usage.js";
import { ic } from "../components/icons.js";
import { LIGAR_APPS, junto } from "../components/news-badge.js";
import { S } from "../core/state.js";
import { DUCK, META, NUVEM, cab, fone, rotulo, soDono, tituloLinha } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { attrs, emTexto, html, pedacos, valorVivo } from "../shared/lit.js";
import { quando } from "./conversations.js";
import { icApp } from "./home.js";

// O preço da Meta, da tabela: «As 1.000 primeiras respostas do mês são grátis. Depois, a Meta cobra US$ 0,0068 por resposta.»
const replyPrice = ({ gratis, dolar }) => (!dolar ? 'As respostas são grátis.'
  : `${gratis ? `As ${gratis.toLocaleString('pt-BR')} primeiras respostas do mês são grátis. Depois, a` : 'A'} Meta cobra ${junto('US$ ' + dolar.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 4 }))} por resposta.`);
export function cardWhatsApp(e) {
  const c = e.config;
  let st;
  if (!e.pronto) st = html`<div class="status manual">Falta configurar: o ID do número, o token e a chave secreta.</div>`;
  else if (e.conta) st = html`<div class="status">${e.conta.numero}${e.conta.nome ? ' · ' + emTexto(e.conta.nome) : ''}</div>`;
  else st = html`<div class="status manual">Configurado. Toque em Conferir para testar com a Meta.</div>`;
  const f = e.fala || {};  // O áudio é do WhatsApp
  const audio = !e.pronto ? '' : f.pronta ? html`<div class="status">Áudios do WhatsApp viram texto pelo ${f.nome}.</div>`
    : html`<div class="status manual">Áudios do WhatsApp não viram texto. ${f.motivo || 'Falta a fala para texto no Home Assistant.'}</div>`;
  // Liga e desliga como o conector MCP; ligado, o resto fica no quadro embaixo da chave
  const usar = html`<div class="linha-sw"><div>${tituloLinha('chat', 'Usar o WhatsApp')}<span>As pessoas da casa conversam com os módulos pelo WhatsApp.</span></div>
        <button class="sw${c.whatsapp ? ' on' : ''}" data-a="whatsapp" role="switch" aria-checked="${!!c.whatsapp}" aria-label="Usar o WhatsApp"></button></div>`;
  if (!c.whatsapp) return html`<section class="card" id="whatsapp">${cab('chat', 'WhatsApp')}
      <p class="lead">A conta do WhatsApp Business, criada no ${site(META, 'painel da Meta')}.</p>${usar}</section>`;
  return html`<section class="card" id="whatsapp">${cab('chat', 'WhatsApp')}
      <p class="lead">A conta do WhatsApp Business, criada no ${site(META, 'painel da Meta')}.</p>${usar}
      <div class="sub-op"><div class="sub-box">
      ${e.pronto ? html`<div class="linha-sw"><div>${tituloLinha('send', 'Responder pelo WhatsApp')}<span>A IA responde as mensagens que chegam. ${replyPrice(e.preco_whatsapp)}</span></div>
        <button class="sw${c.ligado ? ' on' : ''}" data-a="ligado" role="switch" aria-checked="${c.ligado}" aria-label="Responder pelo WhatsApp"></button></div>` : ''}
      ${st}${audio}
      ${soDono(html`<div class="campo">${rotulo('f-numero', 'hash', 'ID do número de telefone')}
        <input id="f-numero" class="inp" inputmode="numeric" autocomplete="off" data-f="numero_id" .value=${valorVivo(S.form.numero_id != null ? S.form.numero_id : c.numero_id)} placeholder="Ex.: 109876543210"></div>
      <div class="campo">${rotulo('f-token', 'key', 'Token de acesso')}
        <input id="f-token" class="inp" type="password" autocomplete="off" data-f="token" .value=${valorVivo(S.form.token || '')} placeholder="${c.token ? emTexto(c.token) + ' · cole outro para trocar' : 'Do Usuário do sistema, que não vence'}"></div>
      <div class="campo">${rotulo('f-segredo', 'lock', 'Chave secreta do aplicativo')}
        <input id="f-segredo" class="inp" type="password" autocomplete="off" data-f="segredo" .value=${valorVivo(S.form.segredo || '')} placeholder="${c.segredo ? emTexto(c.segredo) + ' · cole outra para trocar' : 'Configurações do app › Básico'}"></div>`)}
      <button class="btn out larga" data-a="conferir" ?disabled=${!e.pronto}>${ic('refresh', 'ic-s')}Conferir com a Meta</button>
      </div></div>
    </section>`;
}

const nomeDe = x => { try { return x ? new URL(x).hostname : ''; } catch { return ''; } };
// O túnel é do conector; o webhook só passa por ele quando o endereço é o mesmo
const pelaNuvem = (e, mcp) => { const t = (e.webhook || {}).tunel || {}, M = e.mcp || {}, end = (e.config || {}).endereco;
  return !!t.ligado && (mcp || (!!end && nomeDe(end) === nomeDe(M.endereco))); };
// O app Duck DNS e o IP para onde o endereço leva
const DUCK_AVISO = { parado: ['O app Duck DNS está parado', 'Em Configurações › Aplicativos › Duck DNS, toque em Iniciar.'],
  sem_dominio: ['O app Duck DNS está sem domínio', 'Na Configuração do app Duck DNS, ponha o domínio deste endereço e reinicie o app.'],
  outro_dominio: ['O app Duck DNS atualiza outro domínio', 'Na Configuração do app Duck DNS, ponha o domínio deste endereço e reinicie o app.'] };
function saudeDe(sd, host) {
  const out = [], duck = host.endsWith('.duckdns.org'), erro = (t, p, a) => html`<div class="status erro" ${attrs(a)}><span><b>${t}</b> · ${p}</span></div>`;
  if (DUCK_AVISO[sd.duck]) out.push(erro(...DUCK_AVISO[sd.duck], { 'data-duck': '' }));
  if (sd.existe === false) out.push(erro('O endereço não existe na internet', duck ? 'Confira o nome aqui e no app Duck DNS.' : 'Confira o nome.', { 'data-ip': '' }));
  else if (sd.leva) out.push(erro('O endereço leva a outro IP', `A casa está no ${emTexto(sd.casa)}, e o endereço leva ao ${emTexto(sd.leva)}. `
    + (duck ? 'Reinicie o app Duck DNS e confira o domínio e o token dele.' : 'Confira o serviço que atualiza o endereço.'), { 'data-ip': '' }));
  return out;
}

// O caminho de fora até aqui: de que endereço é o certificado, a porta no endereço e a última conexão de fora (assim dá para saber se o que falta é
// o Duck DNS, o roteador ou o certificado)
export function caminhoDeFora(e, semCert, { mcp = false } = {}) {
  // O conector MCP tem o endereço público dele (e.mcp.endereco); o webhook, o seu
  const w = e.webhook || {}, M = e.mcp || {}, end = (mcp ? M.endereco : (e.config || {}).endereco) || '', f = w.fora || {}, out = [], t = w.tunel || {};
  const confere = mcp ? M.cert_confere : w.cert_confere;
  // Pelo túnel da Cloudflare, o https e a porta 443 são os dela: só a última conexão que chegou por ele
  if (pelaNuvem(e, mcp)) {
    if (!t.aberto) out.push(html`<div class="status erro" data-fora><span><b>A porta ${t.porta} não abriu</b> · Reinicie o CorrerIA.</span></div>`);
    else if (end) out.push(t.em ? html`<div class="status" data-fora>Chegou uma conexão pelo túnel ${quando(t.em)}.</div>`
      : html`<div class="status manual" data-fora><span><b>Nada chegou pelo túnel desde que o CorrerIA abriu</b> · Confira o app Cloudflared e abra o endereço do conector.</span></div>`);
    return pedacos(out);
  }
  if (!w.https) out.push(html`<div class="status manual"><span>${semCert}</span></div>`);  // num span: a linha é flex, e os links partiriam o texto
  else if (confere === false) out.push(html`<div class="status erro"><span><b>O certificado é de ${w.cert_nome}</b> · No app ${DUCK()}, confira o domínio; depois reinicie o CorrerIA.</span></div>`);
  else out.push(html`<div class="status">Certificado ${w.cert_nome ? 'de ' + emTexto(w.cert_nome) : w.certificado} · porta ${w.porta}</div>`);
  out.push(...saudeDe((w.saude || {})[nomeDe(end)] || {}, nomeDe(end)));
  let u = null;
  try { u = end ? new URL(end) : null; } catch { u = null; }
  // Com uma conexão de fora que abriu, a porta 443 já chega aqui (o aviso laranja ficava mesmo assim)
  if (u && !u.port && Number(w.porta) !== 443 && !(f.ok && f.via !== 'tunel')) out.push(html`<div class="status manual" data-porta><span>No roteador, mande a porta 443 para a ${w.porta}: o endereço não tem o <b>:${w.porta}</b> no fim.</span></div>`);
  // O Claude (e outras IAs) só conectam na porta 443: com outra porta no endereço, o conector não abre
  if (mcp && u && u.port && u.port !== '443') out.push(html`<div class="status erro" data-porta><span><b>As IAs só conectam na porta 443</b> · Tire o :${u.port} do endereço e, no roteador, mande a 443 para a ${w.porta} (ou use o túnel da ${NUVEM()}).</span></div>`);
  if (end && w.https) out.push(!f.em ? html`<div class="status manual" data-fora><span><b>Nenhuma conexão de fora desde que o CorrerIA abriu</b> · Pelo 5G, abra o endereço do conector.</span></div>`
    : f.ok ? html`<div class="status" data-fora>Chegou uma conexão de fora ${quando(f.em)}.</div>`
      : html`<div class="status erro" data-fora><span><b>Chegou de fora ${quando(f.em)}, mas não abriu</b> · ${f.erro}.</span></div>`);
  return pedacos(out);
}

export function cardWebhook(e) {
  const c = e.config, w = e.webhook;
  const cert = caminhoDeFora(e, html`Sem certificado: instale o app ${DUCK()} com o Let's Encrypt (a ${site(META, 'Meta')} só aceita https).`);
  // Chegou assinada, mas a assinatura não conferiu
  const meta = w.assinatura_errada && (!w.ultimo || w.assinatura_errada > w.ultimo)
    ? html`<div class="status erro" data-assinatura><span><b>Chegou uma mensagem, mas a assinatura não confere</b> · Copie de novo a chave secreta na ${site(META, 'Meta')}, em Configurações do app › Básico.</span></div>`
    : w.ultimo ? html`<div class="status">Última mensagem da Meta ${quando(w.ultimo)}.</div>`
    : w.verificado_em ? html`<div class="status">A Meta confirmou o endereço ${quando(w.verificado_em)}.</div>`
      : html`<div class="status manual">A Meta não confirmou o endereço.</div>`;
  return html`<section class="card" id="webhook">${cab('link', 'Webhook na Meta')}
      <p class="lead">${pelaNuvem(e, false) ? html`O endereço que recebe as mensagens da ${site(META, 'Meta')}. Elas chegam pelo túnel da ${NUVEM()}, como as do conector.`
      : html`O endereço que recebe as mensagens da ${site(META, 'Meta')}, como o do ${DUCK()}. No roteador, mande a porta ${w.porta} para o Home Assistant.`}</p>
      <div class="campo">${rotulo('f-endereco', 'globe', 'Endereço público')}
        <input id="f-endereco" class="inp" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" data-f="endereco" .value=${valorVivo(S.form.endereco != null ? S.form.endereco : c.endereco)} placeholder="https://casa-exemplo.duckdns.org:${w.porta}"></div>
      ${c.webhook ? html`<ol class="passos"><li>Na ${site(META, 'Meta')}, em WhatsApp › Configuração › <b>Webhook</b>, toque em Editar.</li><li>Cole a <b>URL de retorno</b> e o <b>Token de verificação</b> abaixo e toque em Verificar e salvar.</li><li>Em Campos do webhook, assine <b>messages</b>.</li></ol>
      <div class="campo">${rotulo('f-url', 'link', 'URL de retorno')}<div class="copiar"><input id="f-url" class="inp" readonly .value=${valorVivo(c.webhook)}><button class="btn peq out" data-a="copiar" data-v="f-url" aria-label="Copiar a URL de retorno">${ic('copy', 'ic-s')}Copiar</button></div></div>` : ''}
      <div class="campo">${rotulo('f-verif', 'shield', 'Token de verificação')}<div class="copiar"><input id="f-verif" class="inp" readonly .value=${valorVivo(c.verificacao)}><button class="btn peq out" data-a="copiar" data-v="f-verif" aria-label="Copiar o token de verificação">${ic('copy', 'ic-s')}Copiar</button></div></div>
      ${cert}${meta}
    </section>`;
}

export function cardPessoas(e) {
  const P = e.pessoas;
  const linhas = pedacos(P.map(p => html`<div class="pessoa${p.numero ? ' com' : ''}"><span class="av">${(p.nome || '?').slice(0, 1).toUpperCase()}</span>
      <b>${p.nome}${p.fora ? html`<small>Não está mais no Home Assistant</small>` : ''}</b>
      <input class="inp" type="tel" inputmode="tel" autocomplete="off" data-pessoa="${p.id}" .value=${valorVivo(fone(p.numero))} placeholder="55 11 99999-0000" aria-label="WhatsApp de ${p.nome}"></div>`));
  return html`<section class="card" id="pessoas">${cab('users', 'Quem conversa')}
      <p class="lead">Só esses números recebem resposta. Os outros ficam em Últimas mensagens, sem resposta.</p>
      ${linhas || html`<p class="vazio">Nenhuma pessoa da casa no Home Assistant.</p>`}
    </section>`;
}

// o que a Conversa faz em cada app: consultar e mudar (as ferramentas) ou só perguntar à IA dele e, além de texto, mandar
// fotos e PDF (pelo correria.json dele)
function oQueFaz(a) {
  // O que o app recebe: o que ele lê com a IA dele (anexos) e o que as ferramentas dele recebem (guarda)
  const t = [...(a.anexos || []), ...(a.guarda || [])], foto = t.some(x => x.startsWith('image/')), pdf = t.includes('application/pdf');
  const le = foto && pdf ? 'fotos e PDF' : foto ? 'fotos' : pdf ? 'PDF' : '';
  const f = [...(a.ferramentas ? ['consulta', ...(a.gravam ? ['muda'] : [])] : a.conversa ? ['faz perguntas'] : []), ...(le ? [`manda ${le}`] : [])];
  return !f.length ? '' : `A Conversa ${f.length === 1 ? `só ${f[0]}` : `${f.slice(0, -1).join(', ')} e ${f[f.length - 1]}`}.`;
}
export function cardApps(e) {
  const A = e.apps;
  // Cada app diz Ligado (verde) ou Desligado ao lado do nome; os desligados vêm depois, embaixo de Desligados (n), com o ícone apagado
  const nomeApp = a => html`<b class="wm">${a.nome.slice(0, -2)}<span>${a.nome.slice(-2)}</span></b>`;
  const st = on => html`<span class="app-st${on ? ' on' : ''}">${on ? 'Ligado' : 'Desligado'}</span>`;
  const lista = A.length ? pedacos(A.map(a => html`<div class="app-l"><span class="rot-ic">${ic(icApp(a.nome))}</span><span class="app-t"><span class="app-n">${nomeApp(a)}${st(true)}</span><small>${maiuscula(a.assunto || '')}</small>${a.erro ? html`<small class="le erro">${a.erro}</small>` : oQueFaz(a) ? html`<small class="le">${oQueFaz(a)}</small>` : ''}</span></div>`))
    : html`<div class="status manual">Nenhum módulo ligado. ${LIGAR_APPS}</div>`;
  // Todos os apps da família aparecem; os que estão com a integração desligada, depois dos ligados, dizendo isso
  const D = e.apps_desligados || [];
  const fora = pedacos(D.map(a => html`<div class="app-l off"><span class="rot-ic">${ic(icApp(a.nome))}</span><span class="app-t"><span class="app-n">${nomeApp(a)}${st(false)}</span><small>${maiuscula(a.assunto || '')}</small></span></div>`));
  return html`<section class="card" id="apps">${cab('layers', 'Módulos')}
      ${lista}${D.length ? html`<p class="apps-off-t">${ic('unlink', 'ic-s')}Desligados (${D.length})${A.length ? html`<small>Ligue no módulo: Mais › Configurações › Integrações › CorrerIA.</small>` : ''}</p>${fora}` : ''}
    </section>`;
}

/* ---------- Configurações › Integrações › IA: qual IA conversa (no WhatsApp e aqui), como nos outros apps; o nome dela no que deu certo ou errado
   (sem cota, por exemplo) e no Uso da IA. E a que pesquisa na internet (a conversa da tela), vazia igual à de conversar */
/* Sem o Home Assistant (no site, com tudo guardado nele), o que depende dele some das Configurações */
// Sem o Home Assistant, quem conta o que o celular sabe é o aplicativo do site
export const noCel = item => `No celular Android, no aplicativo CorrerIA, abra A sua conta › Este celular › Escolher o que os módulos usam e ligue ${item}.`;
