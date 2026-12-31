/* Configurações › MCP e as últimas mensagens. */
import { ic } from "../components/icons.js";
import { S } from "../core/state.js";
import { DUCK, CLOUD, hdr, shortTime, label, rowTitle } from "../core/theme.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { asText, html, live, nothing, chunks, valorVivo } from "../shared/lit.js";
import { joinAnd } from "./boards.js";
import { when } from "./conversations.js";
import { outsidePath } from "./settings-apps.js";
import { confirms } from "./settings-data.js";
import { loadRounds } from "./settings-messages.js";

// o conector MCP (para qualquer IA que aceite um, sem nome de marca na tela): o endereço, os pedidos esperando aprovação e quem está conectado
/* O que cada IA conectada pode fazer, escolhido no pedido e trocado nos Conectados. Em Só ver, as ferramentas que gravam ou agem na casa nem
   aparecem para ela, e o servidor recusa a que ela chamar direto (o mcp.py) */
const MCP_CAN = [['', 'Ver e mudar', 'pencil', 'Lê os módulos e faz o que você pedir.'], ['ver', 'Só ver', 'eye', 'Só lê os módulos. Não muda nada.']];
export const mcpCan = (tap, id, name, viewOnly, says) => html`<div class="chips-time mcp-allowed" role="radiogroup" aria-label="O que ${name} pode fazer">
        ${MCP_CAN.map(([v, txt, i]) => { const on = !!v === !!viewOnly; return html`<button type="button" role="radio" aria-checked="${on}" class="chip${on ? ' on' : ''}" data-a="${tap}" data-v="${id}" data-pode="${v}" aria-describedby=${says ? `mcp-says-${v || 'mudar'}-${asText(id)}` : nothing}>${ic(i, 'ic-s')}${txt}</button>`; })}
        ${says ? MCP_CAN.map(([v, , , sentence]) => html`<span class="tip-text" id="mcp-says-${v || 'mudar'}-${id}">${sentence}</span>`) : ''}</div>`;
// O que cada IA leu nos últimos 7 dias, por app: o nome da ferramenta e quantas vezes
export function whatWasRead(c) {
  const L = c.leu || {}, apps = L.apps || [], n = apps.reduce((t, a) => t + a.itens.reduce((s, i) => s + i[1], 0), 0);
  return html`<details class="usage-last was-read" data-v="${c.id}" ?open=${live(!!((S.leuAberto || {})[c.id]))}><summary>${ic('chev', 'ic-s')}${ic('eye', 'ic-s')}Leu nos últimos 7 dias (${n})</summary>
      <ul>${chunks(apps.map(a => html`<li><b>${a.nome}</b><span class="t">${a.itens.map(([t, v]) => `${asText(t)}${v > 1 ? ` (${v}\u00a0vezes)` : ''}`).join(' · ')}</span></li>`)) || html`<li>Nada lido.</li>`}</ul>
      ${L.desde ? html`<p class="tip-text">Contado desde ${L.desde.slice(8, 10)}/${L.desde.slice(5, 7)}.</p>` : ''}</details>`;
}
export const forWho = (admins, id) => html`<p class="tip-text" id="${id}">${admins.length ? `Chega para ${asText(joinAnd(admins))}.` : `Quem administra está sem celular: ${ofHome().comoLigar}`}</p>`;
export function mcpCard(e) {
  const m = e.mcp || {};
  const sw = html`<div class="line-sw"><div>${rowTitle('plug', 'Ligar o conector')}<span>As IAs que você aprovar leem os módulos e, se você deixar, mudam.</span></div>
        <button class="sw${m.ligado ? ' on' : ''}" data-a="mcp" role="switch" aria-checked="${!!m.ligado}" aria-label="Ligar o conector"></button></div>`;
  const lead = 'Pergunte e peça aos módulos de dentro de qualquer IA que aceite um conector MCP.';
  // Ligar, aprovar e trocar o que a IA pode é de quem administra, como o servidor confere; desconectar uma é de todos
  const owner = manages();
  if (!m.ligado) return html`<section class="card" id="mcp">${hdr('plug', 'Conector MCP')}
      <p class="lead">${lead}</p>${owner ? sw : html`<p class="tip-text">Só quem administra liga o conector.</p>`}</section>`;
  const requests = chunks((m.pedidos || []).map(p => html`<div class="request"><div class="request-t"><b>${p.nome} quer se conectar</b><span>Código <b class="code">${p.codigo}</b> · ${p.host}</span>${owner ? '' : html`<span>Quem administra aprova.</span>`}</div>
        ${owner ? mcpCan('mcp-pode', p.id, p.nome, (S.mcpVer || {})[p.id], true) : ''}
        ${owner ? html`<div class="btns"><button class="btn out" data-a="mcp-recusar" data-v="${p.id}">${ic('x', 'ic-s')}Recusar</button><button class="btn pri" data-a="mcp-aprovar" data-v="${p.id}">${ic('check', 'ic-s')}Aprovar</button></div>` : ''}</div>`));
  const C = m.conexoes || [], connections = chunks(C.map(c => html`<div class="connection"><span class="av">${(c.nome || '?').slice(0, 1).toUpperCase()}</span>
        <div class="connection-t"><b>${c.nome}</b>${c.saiu ? html`<span class="departed">${c.pessoa || 'Quem aprovou'} não está mais no Home Assistant, e esta IA não entra mais.</span>`
        : html`<span>${[c.pessoa, c.usado ? 'usou ' + when(c.usado) : ''].filter(Boolean).join(' · ')}</span>`}</div>
        <button class="btn small out" data-a="mcp-desconectar" data-v="${c.id}">${ic('unlink', 'ic-s')}Desconectar</button>${c.saiu || !owner ? '' : mcpCan('mcp-escolher', c.id, c.nome, c.so_ver)}${c.saiu ? '' : whatWasRead(c)}</div>`));
  // Com duas ou mais, todas de uma vez; é de quem administra o Home Assistant, como o servidor confere
  const everyOne = C.length < 2 || !owner ? '' : S.confirma === 'mcp-todas'
    ? confirms('mcp-desconectar-todas', `Desconectar as ${C.length} IAs? Cada uma vai pedir para conectar de novo.`, 'unlink', 'Desconectar todas')
    : html`<div class="data-actions"><button class="btn risk" data-a="dados-pedir" data-v="mcp-todas">${ic('unlink', 'ic-s')}Desconectar todas</button></div>`;
  // Só quem administra liga, como o servidor confere, e é a quem ele chega
  if (owner && m.avisa && S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; loadRounds(); }
  const admins = m.avisa && (S.avisoPessoas || {}).urgente;
  const notifies = !owner || !(C.length || m.avisa) ? '' : html`<div class="line-sw"><div>${rowTitle('shield', 'Avisar acesso estranho')}<span>Avisa quem administra se a conexão do Claude for usada de um endereço que não é do Claude.</span></div>
        <button class="sw${m.avisa ? ' on' : ''}" data-a="mcp-avisar" role="switch" aria-checked="${!!m.avisa}" aria-label="Avisar acesso estranho"></button></div>
      ${admins ? forWho(admins, 'acesso-para') : ''}`;
  // Só com o Claude conectado (o cartão não cita marca de IA antes de alguém conectar)
  const screenList = !owner || !(m.telas || C.some(c => c.claude && !c.saiu)) ? '' : html`<div class="line-sw" id="mcp-screens"><div>${rowTitle('list-checks', 'Telas dentro do Claude')}<span>A lista de compras, o dia e as contas aparecem na conversa para você marcar ali mesmo.</span></div>
        <button class="sw${m.telas ? ' on' : ''}" data-a="mcp-telas" role="switch" aria-checked="${!!m.telas}" aria-label="Telas dentro do Claude"></button></div>
      ${m.telas ? html`<div class="sub-op"><div class="sub-box"><p class="tip-text">Peça «mostra a lista de compras» numa conversa nova. Se a tela não aparecer, desconecte o CorrerIA no Claude e conecte outra vez.</p></div></div>` : ''}`;
  const w = e.webhook || {};  // O endereço público e o certificado, aqui também
  // O endereço público do conector é dele (antes era o mesmo campo do webhook, nas duas abas)
  const publicItem = html`<div class="form-field">${label('f-address-mcp', 'globe', 'Endereço da casa na internet')}
        <input id="f-address-mcp" class="inp" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" data-f="endereco_mcp" .value=${valorVivo(S.form.endereco_mcp != null ? S.form.endereco_mcp : (m.endereco || ''))} placeholder="https://correria.casa-exemplo.com.br"></div>
      ${outsidePath(e, html`Sem certificado: instale o app ${DUCK()} com o Let's Encrypt (as IAs só conectam por https), ou use o túnel da ${CLOUD()}.`, { mcp: true })}`;
  const address = m.url ? html`<div class="form-field">${label('f-mcp', 'plug', 'Endereço do conector')}<div class="copy-button"><input id="f-mcp" class="inp" readonly .value=${valorVivo(m.url)}><button class="btn small out" data-a="copiar" data-v="f-mcp" aria-label="Copiar o endereço do conector">${ic('copy', 'ic-s')}Copiar</button></div></div>
      ${connections ? '' : html`<ol class="instructions"><li>Toque em <b>Copiar</b>.</li><li>Na IA, em Conectores, adicione um <b>conector personalizado</b> e cole o endereço que termina em <b>/mcp</b>.</li><li>Ao entrar, abre uma página com um <b>código</b>: aprove aqui o pedido com o mesmo código.</li></ol>`}`
    : '';
  // O que depende do conector fica num quadro recuado logo abaixo de Ligar o conector. O túnel da Cloudflare (o app Cloudflared): sem abrir
  // porta no roteador, na 443 dela (a operadora pode bloquear a 443 de casa); o que vai no additional_hosts do app, pronto para copiar
  const t = w.tunel || {};
  // O IP que o Supervisor sabe
  const ipHa = t.ip || (/^\d{1,3}(\.\d{1,3}){3}$/.test(location.hostname) ? location.hostname : 'IP-do-Home-Assistant');
  let hostPub = '';
  try { hostPub = m.endereco ? new URL(m.endereco).hostname : ''; } catch { hostPub = ''; }
  const yaml = `- hostname: ${hostPub || 'correria.seu-dominio.com.br'}\n  service: http://${ipHa}:${t.porta || 8444}`;
  // Uma frase só, a mesma ligado ou não
  const tunnel = html`<div class="line-sw"><div>${rowTitle('cloud', 'Pelo túnel da Cloudflare')}<span>Para quando a operadora bloqueia a porta 443: entra pela Cloudflare, sem abrir porta no roteador.</span></div>
        <button class="sw${t.ligado ? ' on' : ''}" data-a="tunel" role="switch" aria-checked="${!!t.ligado}" aria-label="Pelo túnel da Cloudflare"></button></div>
      ${t.ligado ? html`<div class="sub-op"><div class="sub-box"><div class="form-field">${label('f-tunnel', 'code', 'No app Cloudflared, em Additional Hosts')}
        <textarea id="f-tunnel" class="inp mono" rows="2" readonly data-size="off" .value=${valorVivo(yaml)}></textarea>
        <button class="btn small out" data-a="copiar" data-v="f-tunnel" aria-label="Copiar a configuração do túnel">${ic('copy', 'ic-s')}Copiar</button></div></div></div>` : ''}`;
  const R = e.registro_mcp || [];
  const changes = html`<details class="usage-last changes" id="changes" ?open=${live(!!S.mudAberto)}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}Últimas mudanças (${logTotal(e, 'mcp', R)})</summary>
      ${msgList(R, 'Nenhuma mudança.', 'mcp')}</details>`;
  return html`<section class="card" id="mcp">${hdr('plug', 'Conector MCP')}
      <p class="lead">${lead} O endereço, como o do ${DUCK()}, precisa abrir de fora, na porta 443. No roteador, mande a 443 para a ${w.porta}, ou ligue o túnel da ${CLOUD()}.</p>${owner ? sw : ''}
      <div class="sub-op"><div class="sub-box">${requests}${owner ? html`${publicItem}${tunnel}` : ''}${address}
        ${connections ? html`<div class="lbl">${ic('users', 'ic-s')}Conectados</div>${connections}${everyOne}` : ''}${notifies}${screenList}
        ${changes}</div></div>
    </section>`;
}

const KIND = { recebida: ['entra', 'Recebida'], enviada: ['sai', 'Enviada'], bloqueada: ['ban', 'Número sem cadastro'], erro: ['alert', 'Erro'], mcp: ['plug', 'Conector MCP'] };
/* Quantas há no canal; as que o servidor não contou (o de uma versão antiga), as que vieram */
export const logTotal = (e, channel, R) => Math.max(((e || {}).registro_total || {})[channel] || 0, R.length);
// limpar: o Limpar no fim da lista (no cabeçalho, o título passaria por baixo dele)
export function msgList(R, empty, clear) {
  return R.length ? html`<div class="msgs">${R.map(r => {
    const [iconName, labelText] = KIND[r.tipo] || ['chat', r.tipo];
    return html`<div class="msg ${{ enviada: 'sent', bloqueada: 'blocked', erro: 'error' }[r.tipo] || r.tipo}"><span class="msg-ic" title="${labelText}">${ic(iconName, 'ic-s')}</span><div>
        <div class="msg-t"><b>${r.quem}${r.tipo === 'bloqueada' ? (r.canal === 'telegram' ? ' · não conversa' : ' · sem cadastro') : ''}</b><time datetime="${r.em}">${shortTime(r.em)}</time></div>
        <p>${r.texto}${r.app && r.tipo === 'mcp' ? html` <small>· ${r.app}</small>` : ''}</p></div></div>`;
  })}</div>
      <div class="data-actions">${(n => n > 0 ? html`<button class="btn out" data-a="log-mais" tabindex="-1">${ic('chev', 'ic-s')}Ver mais (${n})</button>` : '')(logTotal(S.e, clear, R) - R.length)}<button class="btn risk" data-a="limpar" data-v="${clear}">${ic('trash', 'ic-s')}Limpar</button></div>` : html`<p class="empty-text">${empty}</p>`;
}
// as últimas mensagens do WhatsApp (as do conector ficam no cartão dele)
export function messagesCard(e) {
  const R = e.registro || [];
  return html`<section class="card" id="mensagens">${hdr('inbox', 'Últimas mensagens')}
      ${msgList(R, 'Nenhuma mensagem.', 'whatsapp')}
    </section>`;
}
