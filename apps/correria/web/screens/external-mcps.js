/* Os MCPs de fora. */
import { api, pedir } from "../api/server.js";
import { $, ic } from "../components/icons.js";
import { FALTOU, deNovo, veio } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab, rotulo, tituloLinha } from "../core/theme.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { attrs, emTexto, html, nothing, valorVivo } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { digitado } from "./settings-messages.js";

/* Quem, onde, até que horas, em que dias e quem recebe. Só quem administra muda; todos veem, também quem é acompanhado (e o celular dele recebe um
   aviso que diz isso) */
/* Os MCPs de fora, para a Conversa usar as ferramentas deles. Só quem administra vê e muda. O endereço e o token não voltam do servidor: vazios,
   ficam como estão. */
const ferrs = n => `${n} ${n === 1 ? 'ferramenta' : 'ferramentas'}`;
const MC_CAMPOS = ['nome', 'url', 'token', 'assunto'];
const mcDito = (X, k) => String(S.num['mc-' + k] == null ? X[k] || '' : S.num['mc-' + k]).trim();
export const sigMc = X => JSON.stringify([MC_CAMPOS.map(k => mcDito(X, k)), X.todos, [...X.fora].sort(), [...X.direto].sort()]);
/* extras: os programas à parte que a casa instalou e que já trazem um MCP pronto (mcp_extras.py); ligado, ele vira um dos MCPs */
const receiveMcps = r => { S.mcps = r.mcps; S.mcpExtras = r.extras || []; veio('mcps'); };
export function carregarMcps() {
  return pedir('mcps').then(r => {
    receiveMcps(r); render();
    clearTimeout(S.mcpsT);
    if (S.mcps.some(x => x.lendo)) S.mcpsT = setTimeout(carregarMcps, 3000);
  }).catch(err => { FALTOU.mcps = err; render(); });
}
export function cardMcps(e) {
  if (!administra() || e.ia_on === false) return '';
  if (!S.mcpsPedidos) { S.mcpsPedidos = true; carregarMcps(); }
  const L = S.mcps, nova = html`<button class="btn nova" data-a="mc-novo">${ic('plus', 'ic-s')}Novo MCP</button>`;
  const estado = x => (x.lendo ? 'Lendo as ferramentas…' : x.erro || `${ferrs(x.ferramentas.filter(f => !x.fora.includes(f.nome)).length)} · ${x.todos ? 'a casa toda usa' : 'só quem administra usa'}`);
  const linha = x => html`<li data-mcp="${x.id}"><span><b>${x.nome}</b><small class=${x.erro ? 'erro' : nothing}>${estado(x)}</small></span>
      ${x.erro ? html`<button class="bt-icone" data-a="mc-ler" data-v="${x.id}" aria-label="Tentar de novo o ${x.nome}" title="Tentar de novo">${ic('refresh', 'ic-s')}</button>` : ''}<button class="bt-icone" data-a="mc-editar" data-v="${x.id}" aria-label="Editar o ${x.nome}" title="Editar">${ic('pencil', 'ic-s')}</button></li>`;
  const extras = S.mcpExtras || [], extra = x => html`<li data-extra="${x.app}"><span><b>${x.nome}</b><small>${x.resumo}</small></span>
      <button class="btn out peq" data-a="mc-extra" data-v="${x.app}" aria-label="Ligar o ${x.nome}" ?disabled=${!!S.mcpConnecting} aria-busy=${S.mcpConnecting === x.app ? 'true' : nothing}>${ic('plug', 'ic-s')}${S.mcpConnecting === x.app ? 'Ligando…' : 'Ligar'}</button></li>`;
  return html`<section class="card" id="mcps">${cab('layers', 'Outros MCPs')}
      <p class="lead">A Conversa usa as ferramentas de outro serviço que tenha um MCP${daCasa().ha ? ', como o do Home Assistant' : ''}.</p>
      ${FALTOU.mcps ? deNovo('mcps') : !L ? html`<p class="vazio">Abrindo…</p>` : html`${L.length || extras.length ? html`<ul class="zips">${L.map(linha)}${extras.map(extra)}</ul>` : html`<p class="vazio">Nenhum MCP.</p>`}<div class="dados-acoes">${nova}</div>`}</section>`;
}
export function abrirMcp(x) {
  MC_CAMPOS.forEach(k => delete S.num['mc-' + k]);
  S.mc = x ? { ...x, url: '', token: '', onde: x.onde, fim: x.token, fora: [...x.fora], direto: [...x.direto] } : { id: '', nome: '', url: '', token: '', assunto: '', todos: false, fora: [], direto: [], ferramentas: [] };
  S.mc.orig = sigMc(S.mc);
  S.janela = 'mcp-fora';
  render();
}
export function mcpCorpo() {
  const X = S.mc, campo = (k, icone, nome, extra, dica) => html`<div class="campo" id="mc-c-${k}" ?data-sem-valor=${!(k === 'assunto')}>${rotulo('mc-' + k, icone, nome)}<input id="mc-${k}" class="inp" data-escrito autocomplete="off" ${attrs(extra)} .value=${valorVivo(digitado('mc-' + k, X[k]))}>${dica ? html`<span class="dica">${dica}</span>` : ''}</div>`;
  const chip = (a, f, on) => html`<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${f.nome}" aria-pressed="${on}">${ic(f.muda ? 'pencil' : 'eye', 'ic-s')}${f.titulo}</button>`;
  const usa = X.ferramentas.filter(f => !X.fora.includes(f.nome)), livres = usa.filter(f => f.muda && !f.sempre);
  const grupo = (id, icone, nome, a, fs, on, dica) => html`<div class="campo" id="${id}" data-sem-valor>${tituloLinha(icone, nome)}<div class="chips-tempo um" role="group" aria-label="${nome}">${fs.map(f => chip(a, f, on(f)))}</div><span class="dica">${dica}</span></div>`;
  return html`${campo('nome', 'pencil', 'Nome', { maxlength: '40', placeholder: 'Home Assistant' })}
      ${campo('url', 'globe', 'Endereço', { inputmode: 'url', autocapitalize: 'off', spellcheck: 'false', placeholder: X.id ? emTexto(X.onde) + ' · cole outro para trocar' : 'http://192.168.1.10:8123/api/mcp' }, X.id ? '' : 'Muitos terminam em /mcp.')}
      ${campo('token', 'lock', 'Token', { type: 'password', spellcheck: 'false', placeholder: X.fim ? emTexto(X.fim) + ' · cole outro para trocar' : 'Só se o MCP pedir' })}
      ${campo('assunto', 'chat', 'Para que serve', { maxlength: '200', placeholder: 'Automações e histórico da casa' }, 'Ajuda a IA a saber quando usar.')}
      <div class="linha-sw"><div>${tituloLinha('users', 'Liberar para a casa toda')}<span>Todos podem usar, na Conversa, no WhatsApp e no Telegram.</span></div>
        <button class="sw${X.todos ? ' on' : ''}" data-a="mc-todos" role="switch" aria-checked="${X.todos}" aria-label="Liberar para a casa toda"></button></div>
      ${X.ferramentas.length ? grupo('mc-ferr', 'list-checks', 'Ferramentas', 'mc-usa', X.ferramentas, f => !X.fora.includes(f.nome), 'Desmarque o que a IA não deve usar.') : ''}
      ${livres.length ? grupo('mc-direto', 'check', 'Fazer sem pedir o Sim', 'mc-direto', livres, f => X.direto.includes(f.nome), 'Abrir, destrancar, apagar e o alarme sempre esperam o Sim.') : ''}
      <div class="jn-pe"><div class="dados-acoes${X.id ? ' pe-apagar' : ''}">${X.id ? html`<button class="btn perigo so-ic" data-a="mc-apagar" aria-label="Apagar MCP" title="Apagar MCP">${ic('trash', 'ic-s')}</button>` : ''}
        <button class="btn pri" data-a="mc-salvar" ?disabled=${S.mcIndo} aria-busy=${S.mcIndo ? 'true' : nothing}>${ic(X.id ? 'check' : 'plus', 'ic-s')}${S.mcIndo ? 'Conferindo…' : X.id ? 'Salvar' : 'Adicionar'}</button></div></div>`;
}
export async function mcpMudar(rota, corpo, dito, volta) {
  try {
    receiveMcps(await api.post(`mcps/${rota}`, corpo));
    const t = typeof dito === 'function' ? dito() : dito;
    if (t) toast(t, volta ? { rotulo: 'Desfazer', fazer: volta } : undefined);
    return true;
  } catch (err) { toast(err.message); return false; }
}
export async function connectExtra(app) {
  const name = S.mcpExtras.find(x => x.app === app).nome;
  S.mcpConnecting = app; render();
  await mcpMudar('extra', { app }, () => `${name} ligado: ${ferrs(S.mcps.find(x => x.nome === name).ferramentas.length)}`);
  S.mcpConnecting = ''; render();
}
export async function salvarMcp() {
  const X = S.mc, v = { ...(X.id ? { id: X.id } : {}), todos: X.todos, fora: X.fora, direto: X.direto };
  MC_CAMPOS.forEach(k => { v[k] = mcDito(X, k); });
  if (!v.nome) { toast('Escreva o nome do MCP.'); recusar($('#mc-nome')); return; }
  if (!v.url && !X.id) { toast('Cole o endereço do MCP.'); recusar($('#mc-url')); return; }
  S.mcIndo = true; render();
  const deu = await mcpMudar('salvar', v, () => (X.id ? 'MCP salvo' : `${v.nome}: ${ferrs(S.mcps.find(x => x.nome === v.nome).ferramentas.length)}`));
  S.mcIndo = false;
  if (deu) { MC_CAMPOS.forEach(k => delete S.num['mc-' + k]); S.mc = S.janela = null; }
  render();
}
/* ----------: as Alexas da casa, sem o Home Assistant. O cartão das Configurações liga a conta e as listas; a tela Alexa manda o recado e cuida dos
   alarmes */
export const comAlexa = e => !!((e || {}).alexa || {}).ligada;
export const carregarAlexa = () => pedir('alexa').then(r => { S.alexa = r; veio('alexa'); render(); }).catch(err => { FALTOU.alexa = err; render(); });
