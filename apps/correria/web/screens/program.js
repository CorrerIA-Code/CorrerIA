/* O Programar. */
import { api, askFor } from "../api/server.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, cardAgain, againNewsBadge, came } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, label, rowTitle } from "../core/theme.js";
import { manages } from "../shared/home-assistant.js";
import { html, nothing, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { joinAnd } from "./boards.js";
import { formatIt } from "./chat.js";
import { screenTop } from "./more.js";
import { typed } from "./settings-messages.js";

/* ----------: Programar. Os programas ficam no computador da pessoa; aqui vai o pedido e volta o andamento, na tela Programar e no fim da Conversa */
const PG = { claude: 'Claude Code', agy: 'Antigravity', codex: 'Codex' }, PG_ALIVE = ['fila', 'fazendo', 'pede'];
const PG_INSTALL = { claude: ['https://code.claude.com/docs/pt/setup', 'claude auth login'], agy: ['https://antigravity.google/docs/cli/overview/', 'agy'], codex: ['https://learn.chatgpt.com/docs/codex/cli', 'codex login'] };
export const withProg = e => !!((e || {}).prog || {}).tem && manages();
const progAlive = () => ((S.prog || {}).pedidos || []).filter(p => PG_ALIVE.includes(p.estado));
function progCame(r) {
  const changed = JSON.stringify(r) !== JSON.stringify(S.prog);
  S.prog = r; came('prog');
  if (S.e) S.e.prog = { ...S.e.prog, tem: r.maquinas.length > 0, andando: progAlive().length };
  return changed;
}
export const loadProg = () => { S.progIndo = true; return askFor('programar').then(r => { S.progIndo = false; if (progCame(r) || !r.maquinas.length) render(); progLook(); }).catch(err => { S.progIndo = false; WAS_MISSING.prog = err; render(); }); };
/* Enquanto há um pedido andando (ou o computador vai aparecer nas Configurações), a tela lê de novo a cada 3 segundos */
export function progLook() {
  clearTimeout(progLook.t);
  const conversation = !S.tela && !document.hidden, waits = S.tela === 'opcoes' && S.pgBaixou && !(S.prog || { maquinas: [] }).maquinas.some(m => m.ligado);
  const something = progAlive().length || ((S.e || {}).prog || {}).andando;
  if (!S.progIndo && (waits || (something && (conversation || S.tela === 'programar')) || (S.tela === 'programar' && !document.hidden))) progLook.t = setTimeout(loadProg, something || waits ? 3000 : 20000);
}
function progBack(sec) {
  if (!sec) return '';
  const d = new Date(sec * 1000), h = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`, days = Math.round((new Date(d).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 864e5);
  return d < new Date() ? '' : days <= 0 ? `volta às ${h}` : days === 1 ? `volta amanhã, ${h}` : `volta ${DAYS_CHG[(d.getDay() + 6) % 7].toLowerCase()}, ${h}`;
}
const progRange = (name, l) => html`<div class="yt-cota${l.resta <= 10 ? ' erro' : l.resta <= 30 ? ' aviso' : ''}"><div class="yt-cota-top"><span class="yt-cota-k">${name}</span><b class="yt-cota-v">resta ${l.resta}%</b>${progBack(l.volta) ? html`<span class="yt-cota-r">${progBack(l.volta)}</span>` : ''}</div>
      <div class="yt-cota-bar" aria-hidden="true"><i style="width:${l.resta}%"></i></div></div>`;
function progProgram(p, x) {
  const [site, cmd] = PG_INSTALL[p], L = (x || {}).limites || {};
  return html`<div class="campo prog-ia" data-sem-valor>${rowTitle('code', PG[p])}${!x ? html`<p class="vazio">Lendo…</p>` : !x.tem ? html`<p class="vazio">Não instalado neste computador. <a href="${site}" target="_blank" rel="noopener noreferrer">Como instalar</a></p>`
    : !x.logado ? html`<p class="vazio">Sem conta. No computador, abra o terminal e rode <b>${cmd}</b></p>`
    : chunks([L['5h'] ? progRange('5 horas', L['5h']) : '', L.semana ? progRange('Semana', L.semana) : '', L['5h'] || L.semana ? '' : html`<p class="vazio">${x.unread ? `Não consegui ler o limite. Atualize o ${PG[p]} neste computador. Os pedidos continuam funcionando.` : 'O limite aparece depois do primeiro pedido.'}</p>`])}</div>`;
}
const progFree = () => { const P = S.prog; return P.maquinas.filter(m => m.ligado).flatMap(m => m.projetos.filter(x => !P.fora.includes(x.id)).map(x => ({ ...x, maq: m }))); };
const progTime = p => { const s = Math.max(0, (p.fim || Date.now() / 1000) - p.inicio); return s < 60 ? 'menos de 1 min' : s < 3600 ? `${Math.round(s / 60)} min` : `${Math.floor(s / 3600)} h ${Math.round(s % 3600 / 60)} min`; };
const PG_STATE = { fila: ['clock', 'Na fila'], fazendo: ['spark', 'Fazendo'], pede: ['alert', 'Esperando você'], pronto: ['check', 'Pronto'], erro: ['alert', 'Não deu'], parado: ['ban', 'Parado'] };
function progRequest(p, short) {
  const question = p.estado === 'pede' && p.pede && p.pede.sim === null, [iconName, spoken] = PG_STATE[p.estado === 'pede' && !question ? 'fazendo' : p.estado], alive = PG_ALIVE.includes(p.estado), steps = p.passos.filter(x => x.t === 'passo').slice(short ? -3 : -6), speech = alive && [...p.passos].reverse().find(x => x.t === 'fala');
  const env = p.enviar.reduce((t, x) => t + x.n, 0), isGoing = S.pgIndo === p.id;
  const bt = (a, icon, name, className) => html`<button class="btn ${className}" data-a="${a}" data-v="${p.id}" ?disabled=${isGoing}>${ic(icon, 'ic-s')}${name}</button>`;
  return html`<div class="prog-pedido" data-prog="${p.id}"><p class="prog-cab">${ic(iconName, 'ic-s')}<b>${spoken}</b><span>${PG[p.programa]} · ${p.projeto_nome} · ${progTime(p)}</span></p>
      <p class="prog-texto">${p.pedido}</p>
      ${alive && steps.length ? html`<ul class="prog-passos">${steps.map(x => html`<li>${x.texto}</li>`)}</ul>` : ''}
      ${speech ? html`<p class="dica prog-fala">${speech.texto}</p>` : ''}
      ${question ? html`<div class="prog-sim" role="alert"><p><b>Posso ${p.pede.motivo}?</b></p><pre>${p.pede.comando}</pre><div class="dados-acoes dois">${bt('prog-nao', 'x', 'Não', 'out')}${bt('prog-sim', 'check', 'Sim', 'pri')}</div></div>` : ''}
      ${p.texto ? html`<div class="prog-fim">${formatIt(p.texto)}</div>` : ''}${p.erro ? html`<p class="prog-erro">${p.erro}</p>` : ''}
      ${p.enviar.length ? html`<div class="prog-sim"><p><b>Posso enviar para o GitHub?</b> ${env === 1 ? '1 mudança gravada' : `${env} mudanças gravadas`} em ${joinAnd(p.enviar.map(x => x.repo))}.</p><div class="dados-acoes dois">${bt('prog-nao', 'x', 'Não', 'out')}${bt('prog-sim', 'check', 'Sim', 'pri')}</div></div>` : ''}
      <div class="dados-acoes prog-bts">${alive || short ? '' : html`<button class="btn perigo so-ic" data-a="prog-apagar" data-v="${p.id}" aria-label="Apagar pedido" title="Apagar pedido">${ic('trash', 'ic-s')}</button>`}${p.tem_dif ? bt('prog-dif', 'file-text', 'Ver o que mudou', 'out') : ''}${alive ? html`<button class="btn out" data-a="prog-parar" data-v="${p.id}" ?disabled=${p.parando}>${ic('ban', 'ic-s')}${p.parando ? 'Parando…' : 'Parar'}</button>` : bt('prog-mais', 'chat', 'Continuar', 'out')}</div></div>`;
}
/* no fim da Conversa: o que está andando, o que espera o Sim e o que acabou há pouco */
export function progConversation(e) {
  if (!withProg(e)) return '';
  if (!S.prog) { if (e.prog.andando && !S.progIndo) setTimeout(loadProg, 0); return ''; }
  const L = S.prog.pedidos.filter(p => PG_ALIVE.includes(p.estado) || Date.now() / 1000 - p.fim < 1800).slice(0, 3).reverse();
  return L.length ? html`<section class="card prog-conversa">${L.map(p => progRequest(p, true))}</section>` : '';
}
export function scheduleScreen() {
  const P = S.prog, top = screenTop('Programar', 'Mais');
  if (!P) return chunks([top, WAS_MISSING.prog ? cardAgain('prog') : html`<p class="vazio">Abrindo…</p>`]);
  if (!P.maquinas.length) return html`${top}<section class="card"><p class="vazio">Nenhum computador. Ligue o seu em Configurações › Integrações › Programar.</p></section>`;
  const freeList = progFree(), N = S.pgNovo || (S.pgNovo = { projeto: '', programa: '' });
  if (!freeList.some(x => x.id === N.projeto)) N.projeto = freeList.length === 1 ? freeList[0].id : '';
  const maq = (freeList.find(x => x.id === N.projeto) || freeList[0] || {}).maq, chip = (a, v, name, on, iconName) => html`<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${v}" role="radio" aria-checked="${on}">${ic(iconName, 'ic-s')}${name}</button>`;
  const readyItems = Object.keys(PG).filter(p => maq && (maq.programas[p] || {}).tem && maq.programas[p].logado);
  if (N.programa !== 'limite' && !readyItems.includes(N.programa)) N.programa = readyItems.includes(P.ia) ? P.ia : 'limite';
  return html`${top}${WAS_MISSING.prog ? cardAgain('prog') : ''}
      ${P.maquinas.map(m => html`<section class="card" id="prog-m-${m.id}">${hdr('monitor', m.nome)}${m.ligado ? html`<div class="prog-ias">${Object.keys(PG).map(p => progProgram(p, m.programas[p]))}</div>` : html`<p class="vazio">Desligado. Ligue o computador para mandar um pedido.</p>`}
        ${m.velho ? html`<p class="dica op-porque">O ajudante deste computador é de outra versão. Baixe de novo em Configurações › Programar.</p>` : ''}</section>`)}
      ${freeList.length ? html`<section class="card" id="prog-novo">${hdr('code', 'Novo pedido')}
        <div class="campo" id="prog-projeto" data-sem-valor>${rowTitle('layers', 'Projeto')}<div class="chips-tempo" role="radiogroup" aria-label="Projeto">${freeList.map(x => chip('prog-projeto', x.id, P.maquinas.filter(m => m.ligado).length > 1 ? `${x.nome} (${x.maq.nome})` : x.nome, x.id === N.projeto, 'layers'))}</div></div>
        ${readyItems.length > 1 ? html`<div class="campo" id="prog-programa" data-sem-valor>${rowTitle('spark', 'Quem faz')}<div class="chips-tempo" role="radiogroup" aria-label="Quem faz">${chip('prog-programa', 'limite', 'Com mais limite', N.programa === 'limite', 'gauge')}${readyItems.map(p => chip('prog-programa', p, PG[p], N.programa === p, 'code'))}</div></div>` : ''}
        <div class="campo" data-sem-valor>${label('prog-texto', 'chat', 'O que fazer')}<textarea id="prog-texto" class="inp" data-main-field data-escrito rows="4" maxlength="8000" placeholder="Corrige o total do carrinho e roda os testes" .value=${valorVivo(typed('prog-texto', ''))}></textarea></div>
        <div class="dados-acoes"><button class="btn pri" data-a="prog-enviar" ?disabled=${S.pgIndo === 'novo' || !readyItems.length}>${ic('send', 'ic-s')}Enviar</button></div>
        ${readyItems.length ? '' : html`<p class="dica op-porque">Nenhum programa pronto neste computador.</p>`}</section>`
      : P.maquinas.some(m => m.ligado) ? html`<section class="card"><p class="vazio">Nenhum projeto liberado. Escolha em Configurações › Integrações › Programar.</p></section>` : ''}
      ${P.pedidos.length ? html`<section class="card" id="prog-pedidos">${hdr('list-checks', 'Pedidos')}${P.pedidos.map(p => progRequest(p))}</section>` : ''}`;
}
export function codingCard(e) {
  if (!manages()) return '';
  const P = S.prog, head = html`${hdr('code', 'Programar')}<p class="lead">Mande pedidos ao Claude Code, ao Antigravity e ao Codex do seu computador, com a conta que já está neles.</p>`;
  if (!P) {
    if (!S.progPedido) { S.progPedido = true; setTimeout(loadProg, 0); }
    return html`<section class="card" id="programar">${head}${WAS_MISSING.prog ? againNewsBadge('prog') : html`<p class="vazio">Abrindo…</p>`}</section>`;
  }
  const sug = P.endereco || (P.https ? '' : `http://${location.hostname}:${P.porta}`), newOne = S.pgOutro || !P.maquinas.length;
  const chip = (v, name, iconName) => html`<button class="chip${P.ia === v ? ' on' : ''}" data-a="prog-ia" data-v="${v}" role="radio" aria-checked="${P.ia === v}">${ic(iconName, 'ic-s')}${name}</button>`;
  const projs = P.maquinas.flatMap(m => m.projetos);
  return html`<section class="card" id="programar">${head}
      ${P.maquinas.length ? html`<ul class="zips">${P.maquinas.map(m => html`<li><span><b>${m.nome}</b><small>${m.ligado ? 'Ligado' : 'Desligado'}${m.velho ? ' · baixe o ajudante de novo' : ''}</small></span><button class="bt-icone" data-a="prog-tirar" data-v="${m.id}" aria-label="Tirar ${m.nome}" title="Tirar">${ic('trash', 'ic-s')}</button></li>`)}</ul>` : ''}
      ${projs.length ? html`<div class="campo" id="prog-liberados">${rowTitle('layers', 'Projetos liberados')}<div class="chips-tempo" role="group" aria-label="Projetos liberados">${projs.map(x => { const on = !P.fora.includes(x.id); return html`<button class="chip${on ? ' on' : ''}" data-a="prog-fora" data-v="${x.id}" aria-pressed="${on}">${ic('layers', 'ic-s')}${x.nome}</button>`; })}</div><span class="dica">As pastas você escolhe no computador, no ajudante.</span></div>
      <div class="campo" id="prog-inicio">${rowTitle('spark', 'IA de início')}<div class="chips-tempo" role="radiogroup" aria-label="IA de início">${chip('auto', 'Com mais limite', 'gauge')}${Object.keys(PG).map(p => chip(p, PG[p], 'code'))}</div></div>` : ''}
      ${newOne ? html`<ol class="passos"><li>No computador dos projetos, instale o <a href="https://www.python.org/downloads/" target="_blank" rel="noopener noreferrer">Python</a>, se ele não tiver.</li><li>Abra esta tela nele e toque em <b>Baixar o ajudante</b>.</li>
        <li>Dê dois cliques no arquivo e escolha a pasta dos seus projetos. O arquivo vale por 15 minutos.</li></ol>
        <div class="campo" id="prog-c-end">${label('prog-end', 'globe', 'Endereço do CorrerIA para o computador')}<input id="prog-end" class="inp" data-escrito type="text" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="https://correria.exemplo.com" .value=${valorVivo(typed('prog-end', sug))}></div>` : ''}
      <p class="dica">Só quem administra usa. Enviar ao GitHub espera o seu Sim. No Claude Code, apagar e publicar também.</p>
      <div class="dados-acoes">${newOne ? html`<button class="btn pri" data-a="prog-baixar">${ic('baixar', 'ic-s')}Baixar o ajudante</button>` : html`<button class="btn nova" data-a="prog-outro">${ic('plus', 'ic-s')}Novo computador</button>`}</div></section>`;
}
export const progMoreBody = () => html`<div class="campo" data-sem-valor>${label('prog-mais', 'chat', 'O que fazer agora')}<textarea id="prog-mais" class="inp" data-escrito rows="4" maxlength="8000" placeholder="Agora faz o mesmo na outra tela" .value=${valorVivo(typed('prog-mais', ''))}></textarea></div>
      <div class="jn-pe"><div class="dados-acoes"><button class="btn pri" data-a="prog-mais-enviar" ?disabled=${S.pgIndo}>${ic('send', 'ic-s')}Enviar</button></div></div>`;
export function progDiffBody() {
  const V = S.pgV, rows = (V.dif || '').split('\n'), cuts = rows.length > 4000;
  return html`<ul class="zips prog-arqs">${V.mudou.map(a => html`<li><span><b>${a.nome}</b></span><small class="prog-mm"><i>+${a.mais}</i> <u>−${a.menos}</u></small></li>`)}</ul>
      ${V.dif == null ? html`<p class="vazio">Abrindo…</p>` : V.dif ? html`<pre class="prog-dif">${rows.slice(0, 4000).map(l => html`<span class=${/^\+(?!\+\+ )/.test(l) ? 'm' : /^-(?!-- )/.test(l) ? 'n' : /^(diff|@@)/.test(l) ? 't' : nothing}>${l || ' '}</span>`)}</pre>${cuts ? html`<p class="dica">O resto você vê no computador.</p>` : ''}` : ''}`;
}
export async function progPost(route, body, spoken, who) {
  S.pgIndo = who || (body || {}).id || ''; render();
  let r = null;
  try {
    r = await api.post(`programar/${route}`, body || {});
    if (r.pedidos) progCame(r);
    if (spoken) toast(spoken);
  } catch (err) { toast(err.message); }
  S.pgIndo = ''; render(); progLook();
  return r;
}
export const DAYS_CHG = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'];
