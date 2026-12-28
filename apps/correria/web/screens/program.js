/* O Programar. */
import { api, pedir } from "../api/server.js";
import { esc, ic } from "../components/icons.js";
import { FALTOU, cardDeNovo, deNovo, veio } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab, rotulo, tituloLinha } from "../core/theme.js";
import { administra } from "../shared/home-assistant.js";
import { toast } from "../shared/toast.js";
import { juntarE } from "./boards.js";
import { formatar } from "./chat.js";
import { topoTela } from "./more.js";
import { digitado } from "./settings-messages.js";

/* ----------: Programar. Os programas ficam no computador da pessoa; aqui vai o pedido e volta o andamento, na tela Programar e no fim da Conversa */
const PG = { claude: 'Claude Code', agy: 'Antigravity', codex: 'Codex' }, PG_VIVO = ['fila', 'fazendo', 'pede'];
const PG_INSTALAR = { claude: ['https://code.claude.com/docs/pt/setup', 'claude auth login'], agy: ['https://antigravity.google/docs/cli/overview/', 'agy'], codex: ['https://developers.openai.com/codex/cli', 'codex login'] };
export const comProg = e => !!((e || {}).prog || {}).tem && administra();
const progVivos = () => ((S.prog || {}).pedidos || []).filter(p => PG_VIVO.includes(p.estado));
function progVeio(r) {
  const mudou = JSON.stringify(r) !== JSON.stringify(S.prog);
  S.prog = r; veio('prog');
  if (S.e) S.e.prog = { ...S.e.prog, tem: r.maquinas.length > 0, andando: progVivos().length };
  return mudou;
}
export const carregarProg = () => { S.progIndo = true; return pedir('programar').then(r => { S.progIndo = false; if (progVeio(r) || !r.maquinas.length) render(); progOlhar(); }).catch(err => { S.progIndo = false; FALTOU.prog = err; render(); }); };
/* Enquanto há um pedido andando (ou o computador vai aparecer nas Configurações), a tela lê de novo a cada 3 segundos */
export function progOlhar() {
  clearTimeout(progOlhar.t);
  const conversa = !S.tela && !document.hidden, espera = S.tela === 'opcoes' && S.pgBaixou && !(S.prog || { maquinas: [] }).maquinas.some(m => m.ligado);
  const algo = progVivos().length || ((S.e || {}).prog || {}).andando;
  if (!S.progIndo && (espera || (algo && (conversa || S.tela === 'programar')) || (S.tela === 'programar' && !document.hidden))) progOlhar.t = setTimeout(carregarProg, algo || espera ? 3000 : 20000);
}
function progVolta(seg) {
  if (!seg) return '';
  const d = new Date(seg * 1000), h = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`, dias = Math.round((new Date(d).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 864e5);
  return d < new Date() ? '' : dias <= 0 ? `volta às ${h}` : dias === 1 ? `volta amanhã, ${h}` : `volta ${DIAS_CHG[(d.getDay() + 6) % 7].toLowerCase()}, ${h}`;
}
const progFaixa = (nome, l) => `<div class="yt-cota${l.resta <= 10 ? ' erro' : l.resta <= 30 ? ' aviso' : ''}"><div class="yt-cota-top"><span class="yt-cota-k">${nome}</span><b class="yt-cota-v">resta ${l.resta}%</b>${progVolta(l.volta) ? `<span class="yt-cota-r">${progVolta(l.volta)}</span>` : ''}</div>
      <div class="yt-cota-bar" aria-hidden="true"><i style="width:${l.resta}%"></i></div></div>`;
function progPrograma(p, x) {
  const [site, cmd] = PG_INSTALAR[p], L = (x || {}).limites || {};
  return `<div class="campo prog-ia" data-sem-valor>${tituloLinha('code', PG[p])}${!x ? '<p class="vazio">Lendo…</p>' : !x.tem ? `<p class="vazio">Não instalado neste computador. <a href="${site}" target="_blank" rel="noopener noreferrer">Como instalar</a></p>`
    : !x.logado ? `<p class="vazio">Sem conta. No computador, abra o terminal e rode <b>${cmd}</b></p>`
    : `${L['5h'] ? progFaixa('5 horas', L['5h']) : ''}${L.semana ? progFaixa('Semana', L.semana) : ''}${L['5h'] || L.semana ? '' : '<p class="vazio">O limite aparece depois do primeiro pedido.</p>'}`}</div>`;
}
const progLivres = () => { const P = S.prog; return P.maquinas.filter(m => m.ligado).flatMap(m => m.projetos.filter(x => !P.fora.includes(x.id)).map(x => ({ ...x, maq: m }))); };
const progTempo = p => { const s = Math.max(0, (p.fim || Date.now() / 1000) - p.inicio); return s < 60 ? 'menos de 1 min' : s < 3600 ? `${Math.round(s / 60)} min` : `${Math.floor(s / 3600)} h ${Math.round(s % 3600 / 60)} min`; };
const PG_ESTADO = { fila: ['clock', 'Na fila'], fazendo: ['spark', 'Fazendo'], pede: ['alert', 'Esperando você'], pronto: ['check', 'Pronto'], erro: ['alert', 'Não deu'], parado: ['ban', 'Parado'] };
function progPedido(p, curto) {
  const pergunta = p.estado === 'pede' && p.pede && p.pede.sim === null, [icone, dito] = PG_ESTADO[p.estado === 'pede' && !pergunta ? 'fazendo' : p.estado], vivo = PG_VIVO.includes(p.estado), passos = p.passos.filter(x => x.t === 'passo').slice(curto ? -3 : -6), fala = vivo && [...p.passos].reverse().find(x => x.t === 'fala');
  const env = p.enviar.reduce((t, x) => t + x.n, 0), indo = S.pgIndo === p.id;
  const bt = (a, icon, nome, classe) => `<button class="btn ${classe}" data-a="${a}" data-v="${p.id}"${indo ? ' disabled' : ''}>${ic(icon, 'ic-s')}${nome}</button>`;
  return `<div class="prog-pedido" data-prog="${p.id}"><p class="prog-cab">${ic(icone, 'ic-s')}<b>${dito}</b><span>${esc(PG[p.programa])} · ${esc(p.projeto_nome)} · ${progTempo(p)}</span></p>
      <p class="prog-texto">${esc(p.pedido)}</p>
      ${vivo && passos.length ? `<ul class="prog-passos">${passos.map(x => `<li>${esc(x.texto)}</li>`).join('')}</ul>` : ''}
      ${fala ? `<p class="dica prog-fala">${esc(fala.texto)}</p>` : ''}
      ${pergunta ? `<div class="prog-sim" role="alert"><p><b>Posso ${esc(p.pede.motivo)}?</b></p><pre>${esc(p.pede.comando)}</pre><div class="dados-acoes dois">${bt('prog-nao', 'x', 'Não', 'out')}${bt('prog-sim', 'check', 'Sim', 'pri')}</div></div>` : ''}
      ${p.texto ? `<div class="prog-fim">${formatar(p.texto)}</div>` : ''}${p.erro ? `<p class="prog-erro">${esc(p.erro)}</p>` : ''}
      ${p.enviar.length ? `<div class="prog-sim"><p><b>Posso enviar para o GitHub?</b> ${env === 1 ? '1 mudança gravada' : `${env} mudanças gravadas`} em ${esc(juntarE(p.enviar.map(x => x.repo)))}.</p><div class="dados-acoes dois">${bt('prog-nao', 'x', 'Não', 'out')}${bt('prog-sim', 'check', 'Sim', 'pri')}</div></div>` : ''}
      <div class="dados-acoes prog-bts">${vivo || curto ? '' : `<button class="btn perigo so-ic" data-a="prog-apagar" data-v="${p.id}" aria-label="Apagar pedido" title="Apagar pedido">${ic('trash', 'ic-s')}</button>`}${p.tem_dif ? bt('prog-dif', 'file-text', 'Ver o que mudou', 'out') : ''}${vivo ? `<button class="btn out" data-a="prog-parar" data-v="${p.id}"${p.parando ? ' disabled' : ''}>${ic('ban', 'ic-s')}${p.parando ? 'Parando…' : 'Parar'}</button>` : bt('prog-mais', 'chat', 'Continuar', 'out')}</div></div>`;
}
/* no fim da Conversa: o que está andando, o que espera o Sim e o que acabou há pouco */
export function progConversa(e) {
  if (!comProg(e)) return '';
  if (!S.prog) { if (e.prog.andando && !S.progIndo) setTimeout(carregarProg, 0); return ''; }
  const L = S.prog.pedidos.filter(p => PG_VIVO.includes(p.estado) || Date.now() / 1000 - p.fim < 1800).slice(0, 3).reverse();
  return L.length ? `<section class="card prog-conversa">${L.map(p => progPedido(p, true)).join('')}</section>` : '';
}
export function telaProgramar() {
  const P = S.prog, topo = topoTela('Programar', 'Mais');
  if (!P) return `${topo}${FALTOU.prog ? cardDeNovo('prog') : '<p class="vazio">Abrindo…</p>'}`;
  if (!P.maquinas.length) return `${topo}<section class="card"><p class="vazio">Nenhum computador. Ligue o seu em Configurações › Integrações › Programar.</p></section>`;
  const livres = progLivres(), N = S.pgNovo || (S.pgNovo = { projeto: '', programa: '' });
  if (!livres.some(x => x.id === N.projeto)) N.projeto = livres.length === 1 ? livres[0].id : '';
  const maq = (livres.find(x => x.id === N.projeto) || livres[0] || {}).maq, chip = (a, v, nome, on, icone) => `<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${esc(v)}" role="radio" aria-checked="${on}">${ic(icone, 'ic-s')}${esc(nome)}</button>`;
  const prontos = Object.keys(PG).filter(p => maq && (maq.programas[p] || {}).tem && maq.programas[p].logado);
  if (N.programa !== 'limite' && !prontos.includes(N.programa)) N.programa = prontos.includes(P.ia) ? P.ia : 'limite';
  return `${topo}${FALTOU.prog ? cardDeNovo('prog') : ''}
      ${P.maquinas.map(m => `<section class="card" id="prog-m-${m.id}">${cab('monitor', esc(m.nome))}${m.ligado ? `<div class="prog-ias">${Object.keys(PG).map(p => progPrograma(p, m.programas[p])).join('')}</div>` : '<p class="vazio">Desligado. Ligue o computador para mandar um pedido.</p>'}
        ${m.velho ? '<p class="dica op-porque">O ajudante deste computador é de outra versão. Baixe de novo em Configurações › Programar.</p>' : ''}</section>`).join('')}
      ${livres.length ? `<section class="card" id="prog-novo">${cab('code', 'Novo pedido')}
        <div class="campo" id="prog-projeto" data-sem-valor>${tituloLinha('layers', 'Projeto')}<div class="chips-tempo" role="radiogroup" aria-label="Projeto">${livres.map(x => chip('prog-projeto', x.id, P.maquinas.filter(m => m.ligado).length > 1 ? `${x.nome} (${x.maq.nome})` : x.nome, x.id === N.projeto, 'layers')).join('')}</div></div>
        ${prontos.length > 1 ? `<div class="campo" id="prog-programa" data-sem-valor>${tituloLinha('spark', 'Quem faz')}<div class="chips-tempo" role="radiogroup" aria-label="Quem faz">${chip('prog-programa', 'limite', 'Com mais limite', N.programa === 'limite', 'gauge')}${prontos.map(p => chip('prog-programa', p, PG[p], N.programa === p, 'code')).join('')}</div></div>` : ''}
        <div class="campo" data-sem-valor>${rotulo('prog-texto', 'chat', 'O que fazer')}<textarea id="prog-texto" class="inp" data-escrito rows="4" maxlength="8000" placeholder="Corrige o total do carrinho e roda os testes">${digitado('prog-texto', '')}</textarea></div>
        <div class="dados-acoes"><button class="btn pri" data-a="prog-enviar"${S.pgIndo === 'novo' || !prontos.length ? ' disabled' : ''}>${ic('send', 'ic-s')}Enviar</button></div>
        ${prontos.length ? '' : '<p class="dica op-porque">Nenhum programa pronto neste computador.</p>'}</section>`
      : P.maquinas.some(m => m.ligado) ? '<section class="card"><p class="vazio">Nenhum projeto liberado. Escolha em Configurações › Integrações › Programar.</p></section>' : ''}
      ${P.pedidos.length ? `<section class="card" id="prog-pedidos">${cab('list-checks', 'Pedidos')}${P.pedidos.map(p => progPedido(p)).join('')}</section>` : ''}`;
}
export function cardProgramar(e) {
  if (!administra()) return '';
  const P = S.prog, abre = `<section class="card" id="programar">${cab('code', 'Programar')}<p class="lead">Mande pedidos ao Claude Code, ao Antigravity e ao Codex do seu computador, com a conta que já está neles.</p>`;
  if (!P) {
    if (!S.progPedido) { S.progPedido = true; setTimeout(carregarProg, 0); }
    return `${abre}${FALTOU.prog ? deNovo('prog') : '<p class="vazio">Abrindo…</p>'}</section>`;
  }
  const sug = P.endereco || (P.https ? '' : `http://${location.hostname}:${P.porta}`), nova = S.pgOutro || !P.maquinas.length;
  const chip = (v, nome, icone) => `<button class="chip${P.ia === v ? ' on' : ''}" data-a="prog-ia" data-v="${v}" role="radio" aria-checked="${P.ia === v}">${ic(icone, 'ic-s')}${nome}</button>`;
  const projs = P.maquinas.flatMap(m => m.projetos);
  return `${abre}
      ${P.maquinas.length ? `<ul class="zips">${P.maquinas.map(m => `<li><span><b>${esc(m.nome)}</b><small>${m.ligado ? 'Ligado' : 'Desligado'}${m.velho ? ' · baixe o ajudante de novo' : ''}</small></span><button class="bt-icone" data-a="prog-tirar" data-v="${m.id}" aria-label="Tirar ${esc(m.nome)}" title="Tirar">${ic('trash', 'ic-s')}</button></li>`).join('')}</ul>` : ''}
      ${projs.length ? `<div class="campo" id="prog-liberados">${tituloLinha('layers', 'Projetos liberados')}<div class="chips-tempo" role="group" aria-label="Projetos liberados">${projs.map(x => { const on = !P.fora.includes(x.id); return `<button class="chip${on ? ' on' : ''}" data-a="prog-fora" data-v="${x.id}" aria-pressed="${on}">${ic('layers', 'ic-s')}${esc(x.nome)}</button>`; }).join('')}</div><span class="dica">As pastas você escolhe no computador, no ajudante.</span></div>
      <div class="campo" id="prog-inicio">${tituloLinha('spark', 'IA de início')}<div class="chips-tempo" role="radiogroup" aria-label="IA de início">${chip('auto', 'Com mais limite', 'gauge')}${Object.keys(PG).map(p => chip(p, PG[p], 'code')).join('')}</div></div>` : ''}
      ${nova ? `<ol class="passos"><li>No computador dos projetos, instale o <a href="https://www.python.org/downloads/" target="_blank" rel="noopener noreferrer">Python</a>, se ele não tiver.</li><li>Abra esta tela nele e toque em <b>Baixar o ajudante</b>.</li>
        <li>Dê dois cliques no arquivo e escolha a pasta dos seus projetos. O arquivo vale por 15 minutos.</li></ol>
        <div class="campo" id="prog-c-end">${rotulo('prog-end', 'globe', 'Endereço do CorrerIA para o computador')}<input id="prog-end" class="inp" data-escrito type="text" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="https://correria.exemplo.com" value="${digitado('prog-end', sug)}"></div>` : ''}
      <p class="dica">Só quem administra usa. Enviar ao GitHub espera o seu Sim. No Claude Code, apagar e publicar também.</p>
      <div class="dados-acoes">${nova ? `<button class="btn pri" data-a="prog-baixar">${ic('baixar', 'ic-s')}Baixar o ajudante</button>` : `<button class="btn nova" data-a="prog-outro">${ic('plus', 'ic-s')}Novo computador</button>`}</div></section>`;
}
export const progMaisCorpo = () => `<div class="campo" data-sem-valor>${rotulo('prog-mais', 'chat', 'O que fazer agora')}<textarea id="prog-mais" class="inp" data-escrito rows="4" maxlength="8000" placeholder="Agora faz o mesmo na outra tela">${digitado('prog-mais', '')}</textarea></div>
      <div class="jn-pe"><div class="dados-acoes"><button class="btn pri" data-a="prog-mais-enviar"${S.pgIndo ? ' disabled' : ''}>${ic('send', 'ic-s')}Enviar</button></div></div>`;
export function progDifCorpo() {
  const V = S.pgV, linhas = (V.dif || '').split('\n'), corta = linhas.length > 4000;
  return `<ul class="zips prog-arqs">${V.mudou.map(a => `<li><span><b>${esc(a.nome)}</b></span><small class="prog-mm"><i>+${a.mais}</i> <u>−${a.menos}</u></small></li>`).join('')}</ul>
      ${V.dif == null ? '<p class="vazio">Abrindo…</p>' : V.dif ? `<pre class="prog-dif">${linhas.slice(0, 4000).map(l => `<span${/^\+(?!\+\+ )/.test(l) ? ' class="m"' : /^-(?!-- )/.test(l) ? ' class="n"' : /^(diff|@@)/.test(l) ? ' class="t"' : ''}>${esc(l) || ' '}</span>`).join('')}</pre>${corta ? '<p class="dica">O resto você vê no computador.</p>' : ''}` : ''}`;
}
export async function progPost(rota, corpo, dito, quem) {
  S.pgIndo = quem || (corpo || {}).id || ''; render();
  let r = null;
  try {
    r = await api.post(`programar/${rota}`, corpo || {});
    if (r.pedidos) progVeio(r);
    if (dito) toast(dito);
  } catch (err) { toast(err.message); }
  S.pgIndo = ''; render(); progOlhar();
  return r;
}
export const DIAS_CHG = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'];
