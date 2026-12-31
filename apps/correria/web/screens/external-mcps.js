/* Os MCPs de fora. */
import { api, askFor } from "../api/server.js";
import { $, ic } from "../components/icons.js";
import { WAS_MISSING, againNewsBadge, came } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, label, rowTitle } from "../core/theme.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { attrs, asText, html, nothing, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { talkPlaces } from "./rounds-ask.js";
import { typed } from "./settings-messages.js";

/* Quem, onde, até que horas, em que dias e quem recebe. Só quem administra muda; todos veem, também quem é acompanhado (e o celular dele recebe um
   aviso que diz isso) */
/* Os MCPs de fora, para a Conversa usar as ferramentas deles. Só quem administra vê e muda. O endereço e o token não voltam do servidor: vazios,
   ficam como estão. */
const toolDefs = n => `${n} ${n === 1 ? 'ferramenta' : 'ferramentas'}`;
const MC_FIELDS = ['nome', 'url', 'token', 'assunto'];
const mcSaid = (X, k) => String(S.num['mcp-' + k] == null ? X[k] || '' : S.num['mcp-' + k]).trim();
export const sigMc = X => JSON.stringify([MC_FIELDS.map(k => mcSaid(X, k)), X.todos, [...X.fora].sort(), [...X.direto].sort()]);
/* extras: os programas à parte que a casa instalou e que já trazem um MCP pronto (mcp_extras.py); ligado, ele vira um dos MCPs */
const receiveMcps = r => { S.mcps = r.mcps; S.mcpExtras = r.extras || []; came('mcps'); };
export function loadMcps() {
  return askFor('mcps').then(r => {
    receiveMcps(r); render();
    clearTimeout(S.mcpsT);
    if (S.mcps.some(x => x.lendo)) S.mcpsT = setTimeout(loadMcps, 3000);
  }).catch(err => { WAS_MISSING.mcps = err; render(); });
}
export function mcpsCard(e) {
  if (!manages() || e.ia_on === false) return '';
  if (!S.mcpsPedidos) { S.mcpsPedidos = true; loadMcps(); }
  const L = S.mcps, newOne = html`<button class="btn new-button" data-a="mc-novo">${ic('plus', 'ic-s')}Novo MCP</button>`;
  const state = x => (x.lendo ? 'Lendo as ferramentas…' : x.erro || `${toolDefs(x.ferramentas.filter(f => !x.fora.includes(f.nome)).length)} · ${x.todos ? 'a casa toda usa' : 'só quem administra usa'}`);
  const row = x => html`<li data-mcp="${x.id}"><span><b>${x.nome}</b><small class=${x.erro ? 'error' : nothing}>${state(x)}</small></span>
      ${x.erro ? html`<button class="bt-icon" data-a="mc-ler" data-v="${x.id}" aria-label="Tentar de novo o ${x.nome}" title="Tentar de novo">${ic('refresh', 'ic-s')}</button>` : ''}<button class="bt-icon" data-a="mc-editar" data-v="${x.id}" aria-label="Editar o ${x.nome}" title="Editar">${ic('pencil', 'ic-s')}</button></li>`;
  const extras = S.mcpExtras || [], extra = x => html`<li data-extra="${x.app}"><span><b>${x.nome}</b><small>${x.resumo}</small></span>
      <button class="btn out small" data-a="mc-extra" data-v="${x.app}" aria-label="Ligar o ${x.nome}" ?disabled=${!!S.mcpConnecting} aria-busy=${S.mcpConnecting === x.app ? 'true' : nothing}>${ic('plug', 'ic-s')}${S.mcpConnecting === x.app ? 'Ligando…' : 'Ligar'}</button></li>`;
  return html`<section class="card" id="mcps">${hdr('layers', 'Outros MCPs')}
      <p class="lead">A Conversa usa as ferramentas de outro serviço que tenha um MCP${ofHome().ha ? ', como o do Home Assistant' : ''}.</p>
      ${WAS_MISSING.mcps ? againNewsBadge('mcps') : !L ? html`<p class="empty-text">Abrindo…</p>` : html`${L.length || extras.length ? html`<ul class="zips">${L.map(row)}${extras.map(extra)}</ul>` : html`<p class="empty-text">Nenhum MCP.</p>`}<div class="data-actions">${newOne}</div>`}</section>`;
}
export function openMcp(x) {
  MC_FIELDS.forEach(k => delete S.num['mcp-' + k]);
  S.mc = x ? { ...x, url: '', token: '', onde: x.onde, fim: x.token, fora: [...x.fora], direto: [...x.direto] } : { id: '', nome: '', url: '', token: '', assunto: '', todos: false, fora: [], direto: [], ferramentas: [] };
  S.mc.orig = sigMc(S.mc);
  S.janela = 'mcp-fora';
  render();
}
export function mcpBody() {
  const X = S.mc, field = (k, iconName, name, extra, hint) => html`<div class="form-field" id="mcp-c-${k}" ?data-sem-valor=${!(k === 'assunto')}>${label('mcp-' + k, iconName, name)}<input id="mcp-${k}" class="inp" data-escrito autocomplete="off" ${attrs(extra)} .value=${valorVivo(typed('mcp-' + k, X[k]))}>${hint ? html`<span class="tip-text">${hint}</span>` : ''}</div>`;
  const chip = (a, f, on) => html`<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${f.nome}" aria-pressed="${on}">${ic(f.muda ? 'pencil' : 'eye', 'ic-s')}${f.titulo}</button>`;
  const uses = X.ferramentas.filter(f => !X.fora.includes(f.nome)), freeList = uses.filter(f => f.muda && !f.sempre);
  const group = (id, iconName, name, a, fs, on, hint) => html`<div class="form-field" id="${id}" data-sem-valor>${rowTitle(iconName, name)}<div class="chips-time one" role="group" aria-label="${name}">${fs.map(f => chip(a, f, on(f)))}</div><span class="tip-text">${hint}</span></div>`;
  return html`${field('nome', 'pencil', 'Nome', { maxlength: '40', placeholder: 'Home Assistant' })}
      ${field('url', 'globe', 'Endereço', { inputmode: 'url', autocapitalize: 'off', spellcheck: 'false', placeholder: X.id ? asText(X.onde) + ' · cole outro para trocar' : 'http://192.168.1.10:8123/api/mcp' }, X.id ? '' : 'Muitos terminam em /mcp.')}
      ${field('token', 'lock', 'Token', { type: 'password', spellcheck: 'false', placeholder: X.fim ? asText(X.fim) + ' · cole outro para trocar' : 'Só se o MCP pedir' })}
      ${field('assunto', 'chat', 'Para que serve', { maxlength: '200', placeholder: 'Automações e histórico da casa' }, 'Ajuda a IA a saber quando usar.')}
      <div class="line-sw"><div>${rowTitle('users', 'Liberar para a casa toda')}<span>Todos podem usar, ${talkPlaces(S.e, 'na Conversa', 'no')}.</span></div>
        <button class="sw${X.todos ? ' on' : ''}" data-a="mc-todos" role="switch" aria-checked="${X.todos}" aria-label="Liberar para a casa toda"></button></div>
      ${X.ferramentas.length ? group('mcp-ferr', 'list-checks', 'Ferramentas', 'mc-usa', X.ferramentas, f => !X.fora.includes(f.nome), 'Desmarque o que a IA não deve usar.') : ''}
      ${freeList.length ? group('mcp-direto', 'check', 'Fazer sem pedir o Sim', 'mc-direto', freeList, f => X.direto.includes(f.nome), 'Abrir, destrancar, apagar e o alarme sempre esperam o Sim.') : ''}
      <div class="window-footer"><div class="data-actions${X.id ? ' footer-delete' : ''}">${X.id ? html`<button class="btn risk only-ic" data-a="mc-apagar" aria-label="Apagar MCP" title="Apagar MCP">${ic('trash', 'ic-s')}</button>` : ''}
        <button class="btn pri" data-a="mc-salvar" ?disabled=${S.mcIndo} aria-busy=${S.mcIndo ? 'true' : nothing}>${ic(X.id ? 'check' : 'plus', 'ic-s')}${S.mcIndo ? 'Conferindo…' : X.id ? 'Salvar' : 'Adicionar'}</button></div></div>`;
}
export async function mcpChange(route, body, spoken, back) {
  try {
    receiveMcps(await api.post(`mcps/${route}`, body));
    const t = typeof spoken === 'function' ? spoken() : spoken;
    if (t) toast(t, back ? { rotulo: 'Desfazer', fazer: back } : undefined);
    return true;
  } catch (err) { toast(err.message); return false; }
}
export async function connectExtra(app) {
  const name = S.mcpExtras.find(x => x.app === app).nome;
  S.mcpConnecting = app; render();
  await mcpChange('extra', { app }, () => `${name} ligado: ${toolDefs(S.mcps.find(x => x.nome === name).ferramentas.length)}`);
  S.mcpConnecting = ''; render();
}
export async function saveMcp() {
  const X = S.mc, v = { ...(X.id ? { id: X.id } : {}), todos: X.todos, fora: X.fora, direto: X.direto };
  MC_FIELDS.forEach(k => { v[k] = mcSaid(X, k); });
  v.nome = v.nome.replace(/\s+/g, ' ');  // como o servidor guarda, e por ele se acha o que voltou
  if (!v.nome) { toast('Escreva o nome do MCP.'); refuse($('#mcp-nome')); return; }
  if (!v.url && !X.id) { toast('Cole o endereço do MCP.'); refuse($('#mcp-url')); return; }
  S.mcIndo = true; render();
  const gave = await mcpChange('salvar', v, () => (X.id ? 'MCP salvo' : `${v.nome}: ${toolDefs(S.mcps.find(x => x.nome === v.nome).ferramentas.length)}`));
  S.mcIndo = false;
  if (gave && S.mc === X) { MC_FIELDS.forEach(k => delete S.num['mcp-' + k]); S.mc = S.janela = null; }
  render();
}
/* ----------: as Alexas da casa, sem o Home Assistant. O cartão das Configurações liga a conta e as listas; a tela Alexa manda o recado e cuida dos
   alarmes */
export const withAlexa = e => !!((e || {}).alexa || {}).ligada;
export const loadAlexa = () => askFor('alexa').then(r => { S.alexa = r; came('alexa'); render(); }).catch(err => { WAS_MISSING.alexa = err; render(); });
