/* Configurações › MCP e as últimas mensagens. */
import { esc, ic } from "../components/icons.js";
import { S } from "../core/state.js";
import { DUCK, NUVEM, cab, horaCurta, rotulo, tituloLinha } from "../core/theme.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { juntarE } from "./boards.js";
import { quando } from "./conversations.js";
import { caminhoDeFora } from "./settings-apps.js";
import { confirma } from "./settings-data.js";
import { carregarRondas } from "./settings-messages.js";

// o conector MCP (para qualquer IA que aceite um, sem nome de marca na tela): o endereço, os pedidos esperando aprovação e quem está conectado
/* O que cada IA conectada pode fazer, escolhido no pedido e trocado nos Conectados. Em Só ver, as ferramentas que gravam ou agem na casa nem
   aparecem para ela, e o servidor recusa a que ela chamar direto (o mcp.py) */
const MCP_PODE = [['', 'Ver e mudar', 'nova', 'Lê os apps e faz o que você pedir.'], ['ver', 'Só ver', 'eye', 'Só lê os apps. Não muda nada.']];
export const mcpPode = (toque, id, nome, soVer, diz) => `<div class="chips-tempo mcp-pode" role="radiogroup" aria-label="O que ${esc(nome)} pode fazer">
        ${MCP_PODE.map(([v, txt, i]) => { const on = !!v === !!soVer; return `<button type="button" role="radio" aria-checked="${on}" class="chip${on ? ' on' : ''}" data-a="${toque}" data-v="${esc(id)}" data-pode="${v}"${diz ? ` aria-describedby="mcp-diz-${v || 'mudar'}-${esc(id)}"` : ''}>${ic(i, 'ic-s')}${txt}</button>`; }).join('')}
        ${diz ? MCP_PODE.map(([v, , , frase]) => `<span class="dica" id="mcp-diz-${v || 'mudar'}-${esc(id)}">${frase}</span>`).join('') : ''}</div>`;
// O que cada IA leu nos últimos 7 dias, por app: o nome da ferramenta e quantas vezes
export function oQueLeu(c) {
  const L = c.leu || {}, apps = L.apps || [], n = apps.reduce((t, a) => t + a.itens.reduce((s, i) => s + i[1], 0), 0);
  return `<details class="uso-ult leu" data-v="${esc(c.id)}"${(S.leuAberto || {})[c.id] ? ' open' : ''}><summary>${ic('chev', 'ic-s')}${ic('eye', 'ic-s')}Leu nos últimos 7 dias (${n})</summary>
      <ul>${apps.map(a => `<li><b>${esc(a.nome)}</b><span class="t">${a.itens.map(([t, v]) => `${esc(t)}${v > 1 ? ` (${v}\u00a0vezes)` : ''}`).join(' · ')}</span></li>`).join('') || '<li>Nada lido.</li>'}</ul>
      ${L.desde ? `<p class="dica">Contado desde ${esc(L.desde.slice(8, 10))}/${esc(L.desde.slice(5, 7))}.</p>` : ''}</details>`;
}
export const paraQuem = (admins, id) => `<p class="dica" id="${id}">${admins.length ? `Chega para ${esc(juntarE(admins))}.` : `Quem administra está sem celular: ${daCasa().comoLigar}`}</p>`;
export function cardMcp(e) {
  const m = e.mcp || {};
  const sw = `<div class="linha-sw"><div>${tituloLinha('plug', 'Ligar o conector')}<span>As IAs que você aprovar leem os apps e, se você deixar, mudam.</span></div>
        <button class="sw${m.ligado ? ' on' : ''}" data-a="mcp" role="switch" aria-checked="${!!m.ligado}" aria-label="Ligar o conector"></button></div>`;
  // O lead diz para que serve (antes: «Os apps dentro de outras IAs, como um conector.»)
  const lead = 'Pergunte e peça aos apps de dentro de qualquer IA que aceite um conector MCP.';
  if (!m.ligado) return `<section class="card" id="mcp">${cab('plug', 'Conector MCP')}
      <p class="lead">${lead}</p>${sw}</section>`;
  // Aprovar e trocar o que a IA pode é de quem administra, como o servidor confere
  const dono = administra();
  const pedidos = (m.pedidos || []).map(p => `<div class="pedido"><div class="pedido-t"><b>${esc(p.nome)} quer se conectar</b><span>Código <b class="cod">${esc(p.codigo)}</b> · ${esc(p.host)}</span>${dono ? '' : '<span>Quem administra aprova.</span>'}</div>
        ${dono ? mcpPode('mcp-pode', p.id, p.nome, (S.mcpVer || {})[p.id], true) : ''}
        ${dono ? `<div class="btns"><button class="btn out" data-a="mcp-recusar" data-v="${esc(p.id)}">${ic('x', 'ic-s')}Recusar</button><button class="btn pri" data-a="mcp-aprovar" data-v="${esc(p.id)}">${ic('check', 'ic-s')}Aprovar</button></div>` : ''}</div>`).join('');
  const C = m.conexoes || [], conexoes = C.map(c => `<div class="conexao"><span class="av">${esc((c.nome || '?').slice(0, 1).toUpperCase())}</span>
        <div class="conexao-t"><b>${esc(c.nome)}</b>${c.saiu ? `<span class="saiu">${esc(c.pessoa || 'Quem aprovou')} não está mais no Home Assistant, e esta IA não entra mais.</span>`
        : `<span>${[c.pessoa, c.usado ? 'usou ' + quando(c.usado) : ''].filter(Boolean).map(esc).join(' · ')}</span>`}</div>
        <button class="btn peq out" data-a="mcp-desconectar" data-v="${esc(c.id)}">${ic('unlink', 'ic-s')}Desconectar</button>${c.saiu || !dono ? '' : mcpPode('mcp-escolher', c.id, c.nome, c.so_ver)}${c.saiu ? '' : oQueLeu(c)}</div>`).join('');
  // Com duas ou mais, todas de uma vez; é de quem administra o Home Assistant, como o servidor confere
  const todas = C.length < 2 || !dono ? '' : S.confirma === 'mcp-todas'
    ? confirma('mcp-desconectar-todas', `Desconectar as ${C.length} IAs? Cada uma vai pedir para conectar de novo.`, 'unlink', 'Desconectar todas')
    : `<div class="dados-acoes"><button class="btn perigo" data-a="dados-pedir" data-v="mcp-todas">${ic('unlink', 'ic-s')}Desconectar todas</button></div>`;
  // Só quem administra liga, como o servidor confere, e é a quem ele chega
  if (dono && m.avisa && S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; carregarRondas(); }
  const admins = m.avisa && (S.avisoPessoas || {}).urgente;
  const avisa = !dono || !(C.length || m.avisa) ? '' : `<div class="linha-sw"><div>${tituloLinha('shield', 'Avisar acesso estranho')}<span>Avisa quem administra se a conexão do Claude for usada de um endereço que não é dele.</span></div>
        <button class="sw${m.avisa ? ' on' : ''}" data-a="mcp-avisar" role="switch" aria-checked="${!!m.avisa}" aria-label="Avisar acesso estranho"></button></div>
      ${admins ? paraQuem(admins, 'acesso-para') : ''}`;
  // Só com o Claude conectado (o cartão não cita marca de IA antes de alguém conectar)
  const telas = !dono || !(m.telas || C.some(c => c.claude && !c.saiu)) ? '' : `<div class="linha-sw" id="mcp-telas"><div>${tituloLinha('list-checks', 'Telas dentro do Claude')}<span>A lista de compras, o dia e as contas aparecem na conversa para você marcar ali mesmo.</span></div>
        <button class="sw${m.telas ? ' on' : ''}" data-a="mcp-telas" role="switch" aria-checked="${!!m.telas}" aria-label="Telas dentro do Claude"></button></div>
      ${m.telas ? '<div class="sub-op"><div class="sub-box"><p class="dica">Peça «mostra a lista de compras» numa conversa nova. Se a tela não aparecer, desconecte o CorrerIA no Claude e conecte outra vez.</p></div></div>' : ''}`;
  const w = e.webhook || {};  // O endereço público e o certificado aqui também (antes: "Escreva o endereço público na aba WhatsApp")
  // O endereço público do conector é dele (antes era o mesmo campo do webhook, nas duas abas)
  const publico = `<div class="campo">${rotulo('f-endereco-mcp', 'globe', 'Endereço da casa na internet')}
        <input id="f-endereco-mcp" class="inp" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" data-f="endereco_mcp" value="${esc(S.form.endereco_mcp != null ? S.form.endereco_mcp : (m.endereco || ''))}" placeholder="https://correria.casa-exemplo.com.br"></div>
      ${caminhoDeFora(e, `Sem certificado: instale o app ${DUCK()} com o Let's Encrypt (as IAs só conectam por https), ou use o túnel da ${NUVEM()}.`, { mcp: true })}`;
  const endereco = m.url ? `<div class="campo">${rotulo('f-mcp', 'plug', 'Endereço do conector')}<div class="copiar"><input id="f-mcp" class="inp" readonly value="${esc(m.url)}"><button class="btn peq out" data-a="copiar" data-v="f-mcp" aria-label="Copiar o endereço do conector">${ic('copy', 'ic-s')}Copiar</button></div></div>
      ${conexoes ? '' : `<ol class="passos"><li>Toque em <b>Copiar</b>.</li><li>Na IA, em Conectores, adicione um <b>conector personalizado</b> e cole o endereço que termina em <b>/mcp</b>.</li><li>Ao entrar, abre uma página com um <b>código</b>: aprove aqui o pedido com o mesmo código.</li></ol>`}`
    : '';
  // Tudo o que depende do conector (os pedidos, os endereços, os conectados e as Últimas mudanças) fica num quadro recuado logo abaixo de Ligar o
  // conector, dentro do cartão dele 1.13.0: o túnel da Cloudflare (o app Cloudflared): sem abrir porta no roteador, na 443 dela (a operadora pode
  // bloquear a 443 de casa); o que vai no additional_hosts do app, pronto para copiar
  const t = w.tunel || {};
  // O IP que o Supervisor sabe (antes, aberto pelo nome, «IP-do-Home-Assistant»)
  const ipHa = t.ip || (/^\d{1,3}(\.\d{1,3}){3}$/.test(location.hostname) ? location.hostname : 'IP-do-Home-Assistant');
  let hostPub = '';
  try { hostPub = m.endereco ? new URL(m.endereco).hostname : ''; } catch { hostPub = ''; }
  const yaml = `- hostname: ${hostPub || 'correria.seu-dominio.com.br'}\n  service: http://${ipHa}:${t.porta || 8444}`;
  // Uma frase só, a mesma ligado ou não
  const tunel = `<div class="linha-sw"><div>${tituloLinha('cloud', 'Pelo túnel da Cloudflare')}<span>Para quando a operadora bloqueia a porta 443: entra pela Cloudflare, sem abrir porta no roteador.</span></div>
        <button class="sw${t.ligado ? ' on' : ''}" data-a="tunel" role="switch" aria-checked="${!!t.ligado}" aria-label="Pelo túnel da Cloudflare"></button></div>
      ${t.ligado ? `<div class="sub-op"><div class="sub-box"><div class="campo">${rotulo('f-tunel', 'code', 'No app Cloudflared, em Additional Hosts')}
        <textarea id="f-tunel" class="inp mono" rows="2" readonly data-size="off">${esc(yaml)}</textarea>
        <button class="btn peq out" data-a="copiar" data-v="f-tunel" aria-label="Copiar a configuração do túnel">${ic('copy', 'ic-s')}Copiar</button></div></div></div>` : ''}`;
  const R = e.registro_mcp || [];
  const mudancas = `<details class="uso-ult mudancas" id="mudancas"${S.mudAberto ? ' open' : ''}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}Últimas mudanças (${R.length})</summary>
      ${listaMsgs(R, 'Nenhuma mudança.', 'mcp')}</details>`;
  return `<section class="card" id="mcp">${cab('plug', 'Conector MCP')}
      <p class="lead">${lead} O endereço, como o do ${DUCK()}, precisa abrir de fora, na porta 443. No roteador, mande a 443 para a ${w.porta}, ou ligue o túnel da ${NUVEM()}.</p>${sw}
      <div class="sub-op"><div class="sub-box">${pedidos}${publico}${tunel}${endereco}
        ${conexoes ? `<div class="lbl">${ic('users', 'ic-s')}Conectados</div>${conexoes}${todas}` : ''}${avisa}${telas}
        ${mudancas}</div></div>
    </section>`;
}

const TIPO = { recebida: ['entra', 'Recebida'], enviada: ['sai', 'Enviada'], bloqueada: ['ban', 'Número sem cadastro'], erro: ['alert', 'Erro'], mcp: ['plug', 'Conector MCP'] };
// limpar: o Limpar no fim da lista (no cabeçalho das Últimas mensagens, o título passava por baixo dele)
function listaMsgs(R, vazio, limpar) {
  return R.length ? `<div class="msgs">${R.map(r => {
    const [icone, rot] = TIPO[r.tipo] || ['chat', r.tipo];
    return `<div class="msg ${esc(r.tipo)}"><span class="msg-ic" title="${rot}">${ic(icone, 'ic-s')}</span><div>
        <div class="msg-t"><b>${esc(r.quem)}${r.tipo === 'bloqueada' ? ' · sem cadastro' : ''}</b><time datetime="${esc(r.em)}">${horaCurta(r.em)}</time></div>
        <p>${esc(r.texto)}${r.app && r.tipo === 'mcp' ? ` <small>· ${esc(r.app)}</small>` : ''}</p></div></div>`;
  }).join('')}</div>
      <div class="dados-acoes"><button class="btn perigo" data-a="limpar" data-v="${limpar}">${ic('trash', 'ic-s')}Limpar</button></div>` : `<p class="vazio">${vazio}</p>`;
}
// as últimas mensagens do WhatsApp (as do conector ficam no cartão dele, 0.16.3)
export function cardMensagens(e) {
  const R = e.registro || [];
  return `<section class="card" id="mensagens">${cab('inbox', 'Últimas mensagens')}
      ${listaMsgs(R, 'Nenhuma mensagem.', 'whatsapp')}
    </section>`;
}
