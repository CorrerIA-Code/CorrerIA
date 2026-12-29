/* Os alarmes, os timers e os lembretes da Alexa. */
import { api } from "../api/server.js";
import { $, guardada, ic } from "../components/icons.js";
import { FALTOU, cardDeNovo, deNovo, veio } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab, rotulo, tituloLinha } from "../core/theme.js";
import { administra } from "../shared/home-assistant.js";
import { attrs, emTexto, html, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { Gravador, VOZ_MAX_S, erroMicrofone } from "../shared/voice-recorder.js";
import { juntarE } from "./boards.js";
import { topoTela } from "./more.js";
import { DIAS_CHG } from "./program.js";
import { horaLivre } from "./settings-house.js";
import { digitado } from "./settings-messages.js";

export const carregarAlexaListas = () => api.post('alexa/listas', {}).then(r => { S.alexaListas = r.listas; veio('alexaListas'); render(); }).catch(err => { FALTOU.alexaListas = err; render(); });
export function cardAlexa(e) {
  const X = e.alexa || {}, cabeca = cab('speaker', 'Alexa');
  if (!X.ligada) {
    if (!administra()) return '';
    return html`<section class="card" id="alexa">${cabeca}<p class="lead">Mande recado e áudio, marque alarmes e ligue as listas das Alexas da casa.</p>
        ${X.erro ? html`<p class="dica ronda-sem-aviso">${ic('alert', 'ic-s')}<span>${X.erro}</span></p>` : ''}
        ${!S.alexaUrl ? html`<div class="dados-acoes"><button class="btn pri" data-a="alexa-comecar">${ic('plug', 'ic-s')}Entrar na Amazon</button></div>` : html`<ol class="passos"><li>Num computador, <a href="${S.alexaUrl}" target="_blank" rel="noopener noreferrer">abra a página da Amazon</a> e entre na sua conta.</li>
          <li>No fim, a página não abre. Copie o endereço dela.</li><li>Cole aqui e toque em <b>Ligar</b>. O endereço vale por 5 minutos.</li></ol>
        <div class="campo" data-sem-valor>${rotulo('alexa-fim', 'globe', 'Endereço da página final')}<input id="alexa-fim" class="inp" data-escrito type="text" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="https://www.amazon.com/ap/maplanding?…" .value=${valorVivo(digitado('alexa-fim', ''))}></div>
        <div class="dados-acoes"><button class="btn pri" data-a="alexa-entrar" ?disabled=${S.alexaIndo} aria-busy=${S.alexaIndo ? 'true' : nothing}>${ic('check', 'ic-s')}${S.alexaIndo ? 'Ligando…' : 'Ligar'}</button></div>`}</section>`;
  }
  const tem = id => e.apps.some(a => a.app === id), L = S.alexaListas, erro = (k, frase) => (X.listas || {})[k] || frase;
  if (administra() && tem('resolvia') && !S.alexaListasPedidas) { S.alexaListasPedidas = true; carregarAlexaListas(); }
  const chip = (v, nome) => html`<button class="chip${X.tarefas === v ? ' on' : ''}" data-a="alexa-tarefas" data-v="${v}" role="radio" aria-checked="${X.tarefas === v}">${ic(v ? 'list-checks' : 'x', 'ic-s')}${nome}</button>`;
  return html`<section class="card" id="alexa">${cabeca}<p class="lead">${X.conta ? `Na conta de ${emTexto(X.conta)}. ` : ''}Mande recado e áudio em <b>Mais › Alexa</b>, ou peça na Conversa.</p>
      ${!administra() ? '' : html`${tem('economia') ? html`<div class="linha-sw"><div>${tituloLinha('cart', 'Igualar a lista de compras')}<span>${erro('compras', 'O que entra ou sai na Alexa muda no EconomIA, e o contrário.')}</span></div>
        <button class="sw${X.compras ? ' on' : ''}" data-a="alexa-compras" role="switch" aria-checked="${!!X.compras}" aria-label="Igualar a lista de compras"></button></div>` : ''}
      ${tem('resolvia') ? html`<div class="campo" id="alexa-tarefas">${tituloLinha('list-checks', 'Igualar a lista de tarefas com')}${FALTOU.alexaListas ? deNovo('alexaListas') : !L ? html`<p class="vazio">Abrindo…</p>`
      : html`<div class="chips-tempo" role="radiogroup" aria-label="Igualar a lista de tarefas com">${chip('', 'Nenhuma')}${L.map(x => chip(x.id, x.nome))}</div>`}<span class="dica">${erro('tarefas', 'As listas do ResolvIA.')}</span></div>` : ''}
      <div class="dados-acoes"><button class="btn out" data-a="alexa-sair">${ic('x', 'ic-s')}Sair da conta</button></div>`}</section>`;
}
const TIPO_AVISO = { alarme: ['alarm-clock', 'Alarme'], lembrete: ['bell', 'Lembrete'], timer: ['clock', 'Timer'] };
export const alexaOnde = () => { const ha = ((S.alexa || {}).aparelhos || []).map(x => x.id); return (S.alOnde || (S.alOnde = lerLista('correria-alexa'))).filter(id => ha.includes(id)); };
const lerLista = k => { try { const v = JSON.parse(guardada(k) || '[]'); return Array.isArray(v) ? v : []; } catch { return []; } };
const alexaChip = (a, x, on, papel) => html`<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${x.id}" ${attrs(papel)}>${ic(x.tipo === 'grupo' ? 'layers' : 'speaker', 'ic-s')}${x.nome}</button>`;
export function telaAlexa() {
  const T = S.alexa, topo = topoTela('Alexa', 'Mais');
  if (!T) return pedacos([topo, FALTOU.alexa ? cardDeNovo('alexa') : html`<p class="vazio">Abrindo…</p>`]);
  if (!T.aparelhos.length) return html`${topo}<section class="card"><p class="vazio">Nenhuma Alexa nesta conta da Amazon.</p></section>`;
  const onde = alexaOnde(), fora = T.aparelhos.filter(x => onde.includes(x.id) && !x.online).map(x => x.nome), g = S.alFala || '', ouvindo = g === 'ouvindo', trava = g && !ouvindo ? { disabled: true } : null;
  const linha = a => html`<li data-alarme="${a.id}"><span><b>${a.quando_txt || TIPO_AVISO[a.tipo][1]}</b><small>${TIPO_AVISO[a.tipo][1]}${a.nome ? ` ${emTexto(a.nome)}` : ''} · ${a.onde}${a.ligado ? '' : ' · desligado'}</small></span>
      ${a.tipo === 'alarme' ? html`<button class="bt-icone" data-a="alexa-apagar" data-v="${a.id}" aria-label="Apagar o alarme ${a.quando_txt} em ${a.onde}" title="Apagar">${ic('trash', 'ic-s')}</button>` : ''}</li>`;
  return html`${topo}${FALTOU.alexa ? cardDeNovo('alexa') : ''}<section class="card" id="alexa-recado">${cab('speaker', 'Mandar recado')}
        <div class="campo" id="alexa-onde" data-sem-valor>${tituloLinha('speaker', 'Onde falar')}<div class="chips-tempo" role="group" aria-label="Onde falar">${T.aparelhos.map(x => alexaChip('alexa-onde', x, onde.includes(x.id), { 'aria-pressed': onde.includes(x.id) }))}</div>
          ${fora.length ? html`<span class="dica">Sem internet agora: ${juntarE(fora)}.</span>` : ''}</div>
        <div class="campo" data-sem-valor>${rotulo('alexa-texto', 'chat', 'O que falar')}<textarea id="alexa-texto" class="inp" data-escrito rows="3" maxlength="1500" placeholder="O jantar está pronto" .value=${valorVivo(digitado('alexa-texto', ''))}></textarea></div>
        <div class="linha-sw"><div>${tituloLinha('bell', 'Sininho antes')}<span>Toca um som antes do recado escrito.</span></div>
          <button class="sw${S.alSino ? ' on' : ''}" data-a="alexa-sino" role="switch" aria-checked="${!!S.alSino}" aria-label="Sininho antes"></button></div>
        ${ouvindo ? html`<p class="dica" role="status">Gravando. Fale até 2 minutos.</p>` : ''}
        <div class="dados-acoes dois"><button class="btn ${ouvindo ? 'pri' : 'out'}" data-a="alexa-gravar" ${attrs(T.audio ? trava : { disabled: true })}>${ic(ouvindo ? 'send' : 'mic', 'ic-s')}${ouvindo ? 'Enviar gravação' : g === 'mandando' ? 'Enviando…' : 'Gravar'}</button>
          ${ouvindo ? html`<button class="btn out" data-a="alexa-parar">${ic('x', 'ic-s')}Cancelar</button>` : html`<button class="btn pri" data-a="alexa-mandar" ?disabled=${g}>${ic('send', 'ic-s')}Enviar</button>`}</div>
        ${T.audio ? '' : html`<p class="dica op-porque">Para gravar, escreva o Endereço da casa na internet em Configurações › MCP e ligue o conector.</p>`}</section>
      <section class="card" id="alexa-alarmes">${cab('alarm-clock', 'Alarmes')}${T.avisos.length ? html`<ul class="zips">${T.avisos.map(linha)}</ul>` : html`<p class="vazio">Nenhum alarme.</p>`}
        <div class="dados-acoes"><button class="btn nova" data-a="alexa-novo">${ic('plus', 'ic-s')}Novo alarme</button></div></section>`;
}
export const sigAl = x => JSON.stringify([x.onde, digitado('alexa-hora', x.hora), x.dias]);
export function alarmeCorpo() {
  const X = S.al, caixas = S.alexa.aparelhos.filter(x => x.tipo !== 'grupo');
  return html`<div class="campo" id="alexa-qual" data-sem-valor>${tituloLinha('speaker', 'Alexa')}<div class="chips-tempo" role="radiogroup" aria-label="Alexa">${caixas.map(x => alexaChip('alexa-qual', x, X.onde === x.id, { role: 'radio', 'aria-checked': X.onde === x.id }))}</div></div>
      <div class="campo" data-sem-valor>${rotulo('alexa-hora', 'clock', 'Hora')}<input id="alexa-hora" class="inp" type="text" inputmode="numeric" data-hora maxlength="5" autocomplete="off" placeholder="07:00" .value=${valorVivo(digitado('alexa-hora', X.hora))}></div>
      <div class="campo" id="alexa-dias" data-sem-valor>${tituloLinha('calendar-days', 'Repetir')}<div class="chips-tempo sete" data-sc-grade role="group" aria-label="Repetir">${DIAS_CHG.map((n, i) => html`<button class="chip${X.dias.includes(i) ? ' on' : ''}" data-a="alexa-dia" data-v="${i}" aria-pressed="${X.dias.includes(i)}">${n}</button>`)}</div>
        <span class="dica">Sem nenhum dia, toca uma vez só.</span></div>
      <div class="jn-pe"><div class="dados-acoes"><button class="btn pri" data-a="alexa-criar" ?disabled=${S.alIndo} aria-busy=${S.alIndo ? 'true' : nothing}>${ic('plus', 'ic-s')}Adicionar</button></div></div>`;
}
export async function alexaPost(rota, corpo, dito) {
  try {
    const r = await api.post(`alexa/${rota}`, corpo);
    if (r.aparelhos) { S.alexa = r; veio('alexa'); }
    if (r.alexa) S.e.alexa = { ...S.e.alexa, ...r.alexa };
    const t = dito === undefined ? r.dito : dito;
    if (t) toast(t);
    return r;
  } catch (err) { toast(err.message); return null; }
}
export async function criarAlarme() {
  const X = S.al, campo = $('#alexa-hora'), hora = horaLivre(campo ? campo.value : '');
  if (!X.onde) { toast('Escolha uma Alexa.'); return; }
  if (!hora) { toast('Escreva a hora do alarme.'); recusar(campo); return; }
  S.alIndo = true; render();
  const deu = await alexaPost('alarme', { onde: [X.onde], hora, dias: X.dias });
  S.alIndo = false;
  if (deu) { delete S.num['alexa-hora']; S.al = S.janela = null; }
  render();
}
/* a gravação do recado: o mesmo Gravador da Conversa; sair da tela cancela (pararAlexa) */
let ALG = null;
export function pararAlexa() {
  if (ALG) ALG.cancel();
  ALG = null; clearTimeout(pararAlexa.t);
  if (S.alFala !== 'mandando') S.alFala = '';
}
export async function gravarAlexa() {
  if (S.alFala === 'ouvindo') {
    const g = ALG;
    ALG = null; clearTimeout(pararAlexa.t);
    const b = new Uint8Array(g.stop().buffer);
    let t = '';
    for (let i = 0; i < b.length; i += 32768) t += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
    S.alFala = 'mandando'; render();
    await alexaPost('audio', { pcm: btoa(t), onde: alexaOnde() });
    S.alFala = ''; return render();
  }
  if (S.alFala) return;
  if (!alexaOnde().length) return toast('Escolha uma Alexa.');
  const g = ALG = new Gravador();
  S.alFala = 'abrindo'; render();
  try {
    await g.start();
    if (ALG !== g) return g.cancel();
    S.alFala = 'ouvindo';
    pararAlexa.t = setTimeout(() => { if (ALG === g) gravarAlexa(); }, VOZ_MAX_S * 1000);
  } catch (err) {
    g.cancel();
    if (ALG === g) { ALG = null; S.alFala = ''; toast(erroMicrofone(err)); }
  }
  render();
}
