/* Configurações: a casa. */
import { api, pedir } from "../api/server.js";
import { ic } from "../components/icons.js";
import { FALTOU, LIGAR_APPS, cardDeNovo, deNovo, veio } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab, horaCurta, rotulo, tituloLinha } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa, noSite } from "../shared/house.js";
import { attrs, emTexto, html, intercalar, live, pedacos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { juntarE } from "./boards.js";
import { quando } from "./conversations.js";
import { topoTela } from "./more.js";
import { mcpPode, oQueLeu } from "./settings-mcp.js";
import { digitado } from "./settings-messages.js";

// 14:32 hoje; 11/11 14:32 nos outros dias (como nos outros apps)
export function quandoCurto(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return '';
  const hm = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === new Date().toDateString() ? 'hoje ' + hm : `${d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })} ${hm}`;
}

/* ---------- Configurações › Integrações › Casa: o Home Assistant como mais um app (o Assist liga e desliga o que está exposto a ele;
   ver como está, sem mexer), ligada de início; as mudanças, como as dos apps, depois do sim */
export function cardCasa(e) {
  if (!daCasa().aparelhos) return '';
  const c = e.casa || {}, on = !!c.ligado;
  // O preço é o da Conta de luz do GerencIA e não aparece aqui: o lead e a frase dizem o que a pessoa ganha; o «Cada mudança espera o seu
  // sim» estava errado desde a 1.69.0 (a casa faz na hora; só trancas, alarme e portões esperam)
  return html`<section class="card" id="casa">${cab('casa', 'Casa')}
      <div class="linha-sw"><div>${tituloLinha('luz', 'Mexer na casa')}<span>${!c.disponivel ? 'Só dentro do Home Assistant.' : 'Peça pela Conversa, pelo WhatsApp ou pelo Telegram, como "liga a luz da entrada": luzes, tomadas, cortinas, ar e cenas.'}</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="casa" role="switch" aria-checked="${on}" aria-label="Mexer na casa"></button></div>
      ${on ? html`<div class="sub-op"><div class="sub-box"><p class="lead">Só o que está exposto ao Assist (no Home Assistant, <b>Configurações › Assistentes de voz › Expor</b>). Trancas, alarme e portões esperam o seu <b>sim</b>.</p></div></div>` : ''}</section>`;
}

/* ----------: Falar nas caixas da casa: em quais, o quê e o horário de silêncio. A lista é a do Home Assistant: as que dizem que são
   caixas de som e, em Outras, as que só tocam um arquivo; sem nenhuma, o que falta */
const CAIXA_FALA = [['remedio', 'Remédio atrasado', 'pill'], ['ronda', 'Ronda concluída', 'ronda'], ['ronda_atrasada', 'Ronda atrasada', 'hourglass']];
export const SILENCIOS = [['22:00', '07:00'], ['23:00', '08:00'], ['', '']];
export function carregarCaixas() {
  return pedir('caixas').then(r => { S.caixas = r; veio('caixas'); render(); }).catch(err => { FALTOU.caixas = err; render(); });
}
// «7», «22», «730» e «2230»: a hora escrita à mão; o que não é hora, vazio
export const horaLivre = v => { const d = String(v || '').replace(/\D/g, ''), h = d.length < 3 ? d : d.slice(0, -2), m = d.length < 3 ? '00' : d.slice(-2);
  return d && Number(h) < 24 && Number(m) < 60 ? `${h.padStart(2, '0')}:${m}` : ''; };
function caixasOpcoes(e, C) {
  if (!S.caixasPedidas) { S.caixasPedidas = true; carregarCaixas(); }
  const R = S.caixas, falta = txt => html`<p class="dica ronda-sem-aviso">${ic('alert', 'ic-s')}<span>${txt}</span></p>`;
  if (FALTOU.caixas) return deNovo('caixas');
  if (!R) return html`<p class="dica">Procurando as caixas da casa…</p>`;
  const alexa = site('https://www.home-assistant.io/integrations/alexa_devices/', 'Alexa Devices'), fala = site('https://www.home-assistant.io/integrations/tts/', 'texto para fala');
  if (!R.caixas.length) return falta(html`Nenhuma caixa no Home Assistant. Para um Echo, ligue a integração ${alexa}. Para outra caixa de som, ligue também uma de ${fala}.`);
  const minhas = R.caixas.filter(x => C.onde.includes(x.id)), fora = minhas.filter(x => x.fora).map(x => x.nome), que = CAIXA_FALA.filter(([k]) => R.pode.includes(k));
  const chip = (a, v, on, icone, nome, papel = { 'aria-pressed': on }) => html`<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${v}" ${attrs(papel)}>${ic(icone, 'ic-s')}${nome}</button>`;
  const um = on => ({ role: 'radio', 'aria-checked': on }), sil = SILENCIOS.findIndex(([de, ate]) => de === C.de && ate === C.ate), outro = !!S.outro.caixas || sil < 0;
  const hora = (id, icone, nome, v) => html`<div class="campo">${rotulo(id, icone, nome)}<input id="${id}" class="inp" type="text" inputmode="numeric" data-hora maxlength="5" autocomplete="off" placeholder="${nome === 'De' ? '22:00' : '07:00'}" .value=${valorVivo(digitado(id, v))}></div>`;
  const outras = R.caixas.filter(x => x.outra && !C.onde.includes(x.id)), certas = R.caixas.filter(x => !outras.includes(x)), chips = l => l.map(x => chip('caixa-onde', x.id, C.onde.includes(x.id), 'speaker', x.nome));
  return html`${certas.length || C.onde.length ? html`<div class="campo" id="caixas-onde">${tituloLinha('speaker', 'Onde falar')}
        ${certas.length ? html`<div class="chips-tempo" role="group" aria-label="Onde falar">${chips(certas)}</div>` : ''}
        ${fora.length ? html`<span class="dica">Sem resposta agora: ${juntarE(fora)}.</span>` : ''}${minhas.length < C.onde.length ? html`<span class="dica">Uma caixa escolhida saiu do Home Assistant.</span>` : ''}</div>` : ''}
      ${outras.length ? html`<div class="campo" id="caixas-outras">${tituloLinha('music', 'Outras que tocam som')}
        <div class="chips-tempo" role="group" aria-label="Outras que tocam som">${chips(outras)}</div>
        <span class="dica">Nem todas falam um recado. Escolha uma e toque em Testar.</span></div>` : ''}
      ${minhas.some(x => x.sino) ? html`<div class="campo" id="caixas-como">${tituloLinha('bell', 'Como a Alexa avisa')}
        <div class="chips-tempo" role="radiogroup" aria-label="Como a Alexa avisa">${chip('caixa-como', '', !C.sino, 'speaker', 'Só a voz', um(!C.sino))}${chip('caixa-como', '1', C.sino, 'bell', 'Sininho antes', um(C.sino))}</div></div>` : ''}
      <div class="campo" id="caixas-que">${tituloLinha('list-checks', 'O que falar')}
        ${!que.length ? html`<span class="dica">Falta o que falar: ligue as Rondas ou o CronologIA.</span>` : html`<div class="chips-tempo" role="group" aria-label="O que falar">${que.map(([k, n, i]) => chip('caixa-que', k, C.que.includes(k), i, n))}</div>`}
        ${R.pode.includes('remedio') && C.que.includes('remedio') ? html`<span class="dica">O nome do remédio nunca é dito.</span>` : ''}${R.pode.includes('ronda_atrasada') && C.que.includes('ronda_atrasada') ? html`<span class="dica">A ronda atrasada sai às ${e.rondas.hora}, o horário do aviso das Rondas.</span>` : ''}</div>
      <div class="campo" id="caixas-silencio">${tituloLinha('moon', 'Horário de silêncio')}
        <div class="chips-tempo" role="radiogroup" aria-label="Horário de silêncio">${SILENCIOS.map(([de, ate], i) => chip('caixa-silencio', i, !outro && i === sil, de ? 'moon' : 'speaker', de ? `${de} às ${ate}` : 'Nenhum', um(!outro && i === sil)))}${chip('caixa-silencio', 'outro', outro, 'pencil', 'Outro', um(outro))}</div>
        ${outro ? html`<div class="duas-horas">${hora('caixas-de', 'moon', 'De', sil < 0 ? C.de : '')}${hora('caixas-ate', 'sun', 'Até', sil < 0 ? C.ate : '')}<button class="btn pri" id="caixas-hora-ok" data-a="caixa-silencio-salvar">${ic('check', 'ic-s')}Salvar</button></div>` : ''}</div>
      <button class="btn out op-testar" data-a="caixas-testar" ?disabled=${!minhas.length}>${ic('speaker', 'ic-s')}${minhas.length > 1 ? 'Testar nas caixas' : 'Testar na caixa'}</button>${minhas.length ? '' : html`<p class="dica op-porque">Escolha onde falar.</p>`}`;
}
export function cardCaixas(e) {
  if (!daCasa().aparelhos) return '';
  const C = e.caixas || {};
  return html`<section class="card" id="caixas">${cab('speaker', 'Caixas de som')}
      <div class="linha-sw"><div>${tituloLinha('speaker', 'Falar nas caixas da casa')}<span>Quem está sem o celular na mão ouve o recado.</span></div>
        <button class="sw${C.on ? ' on' : ''}" data-a="caixas-ligar" role="switch" aria-checked="${!!C.on}" aria-label="Falar nas caixas da casa"></button></div>
      ${C.on ? html`<div class="sub-op"><div class="sub-box">${caixasOpcoes(e, C)}</div></div>` : ''}</section>`;
}

/* ----------: a voz do Home Assistant pergunta aos apps. O CorrerIA se apresenta a ele sozinho (o house_voice.py); aqui, os passos que faltam lá, o que a
   voz pode e de quais apps. É de quem administra */
function vozOpcoes(V) {
  const falta = txt => html`<p class="dica ronda-sem-aviso">${ic('alert', 'ic-s')}<span>${txt}</span></p>`;
  if (!V.disponivel) return falta('Só dentro do Home Assistant.');
  if (V.versao_velha) return falta(`Precisa do Home Assistant 2026.12 ou mais novo. O seu é o ${emTexto(V.versao_velha)}.`);
  if (V.erro) return falta(V.erro);
  const st = V.caiu ? ['erro', 'Sem ligação', html`Confira se o CorrerIA continua em <b>Configurações › Dispositivos e serviços</b>, no Home Assistant.`]
    : V.pergunta ? ['', 'Ligado', `Última pergunta ${quando(V.pergunta)}.`] : V.ligada ? ['manual', 'Falta escolher na IA da voz', ''] : ['manual', 'Falta confirmar no Home Assistant', ''];
  const passos = V.pergunta ? '' : html`<div class="como">${tituloLinha('info', 'Como configurar')}</div><ol class="passos">
        ${V.ligada ? '' : html`<li>No Home Assistant, abra <b>Configurações › Dispositivos e serviços</b> e confirme o <b>CorrerIA</b>, no alto da tela.</li>`}
        <li>Na mesma tela, abra a IA que responde por voz, como o Gemini ou o Claude. No <b>Agente de conversação</b>, toque na engrenagem.</li>
        <li>Em <b>Ferramentas de IA</b>, marque o <b>CorrerIA</b> e salve. No Gemini, desligue antes a pesquisa do Google.</li>
        <li>Pergunte para a caixa de voz ou para o Assist do celular: «o que falta comprar?»</li></ol>`;
  const mudou = ((S.e || {}).registro_mcp || []).filter(r => r.quem.startsWith('Voz do Home Assistant')).slice(0, 10);
  return html`<div class="status ${st[0]}"><span><b>${st[1]}</b>${st[2] ? html` · ${st[2]}` : ''}</span></div>${passos}
      <div class="campo">${tituloLinha('eye', 'O que pode por voz')}${mcpPode('voz-pode', 'voz', 'a voz', !V.muda, true)}${V.muda ? html`<span class="dica">Por voz, nada é apagado.</span>` : ''}</div>
      <div class="campo" id="voz-apps">${tituloLinha('list-checks', 'De quais módulos')}
        ${V.apps.length ? html`<div class="chips-tempo" role="group" aria-label="De quais módulos">${V.apps.map(x => html`<button class="chip${x.fora ? '' : ' on'}" data-a="voz-app" data-v="${x.id}" aria-pressed="${!x.fora}">${ic(x.fora ? 'plus' : 'check', 'ic-s')}${x.nome}</button>`)}</div>
        <span class="dica">A caixa responde a quem perguntar, também a uma visita.</span>` : html`<span class="dica">Nenhum módulo ligado. ${LIGAR_APPS}</span>`}</div>
      ${V.pergunta ? oQueLeu({ id: 'voz', leu: V.leu }) : ''}
      ${mudou.length ? html`<details class="uso-ult leu" data-v="voz-mudou" ?open=${live(!!((S.leuAberto || {})['voz-mudou']))}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}Mudou por voz (${mudou.length})</summary>
        <ul>${mudou.map(r => html`<li><b>${horaCurta(r.em)}</b><span class="t">${r.texto}${r.app ? ` · ${emTexto(r.app)}` : ''}</span></li>`)}</ul></details>` : ''}`;
}
export function cardVoz(e) {
  const V = e.voz || {};
  if (!administra() || noSite()) return ''; // no site, o CorrerIA não se apresenta ao Home Assistant
  return html`<section class="card" id="voz">${cab('mic', 'Perguntar por voz')}
      <div class="linha-sw"><div>${tituloLinha('mic', 'Perguntar aos módulos por voz')}<span>«O que falta comprar?» respondido pela caixa de voz do Home Assistant ou pelo Assist do celular.</span></div>
        <button class="sw${V.ligado ? ' on' : ''}" data-a="voz" role="switch" aria-checked="${!!V.ligado}" aria-label="Perguntar aos módulos por voz"></button></div>
      ${V.ligado ? html`<div class="sub-op"><div class="sub-box">${vozOpcoes(V)}</div></div>` : ''}</section>`;
}

/* ----------: o que se compartilha do celular com o Home Assistant e a pergunta «Onde guardar?» */
export const comCelular = e => !!((e || {}).celular || {}).on;
const CEL_IC = { compras: 'cart', memoria: 'book-open', quero: 'clapperboard' }, SEM_ONDE = 'Nenhum módulo ligado para guardar.';
export function cardCelular(e) {
  const C = e.celular || {};
  return html`<section class="card" id="celular">${cab('inbox', 'Mandar do celular')}
      <div class="linha-sw"><div>${tituloLinha('inbox', 'Mandar do celular para a casa')}<span>O produto, a receita ou o filme que você achar vai para o módulo certo.</span></div>
        <button class="sw${C.on ? ' on' : ''}" data-a="celular-ligar" role="switch" aria-checked="${!!C.on}" aria-label="Mandar do celular para a casa"></button></div>
      ${C.on ? html`<div class="sub-op"><div class="sub-box">${celularOpcoes(C)}</div></div>` : ''}</section>`;
}
const DE_ONDE = () => [daCasa().ha && 'Home Assistant', noSite() && 'CorrerIA'].filter(Boolean);  // No Compartilhar do Android, o aplicativo do Home Assistant e o do site
function celularOpcoes(C) {
  const passos = html`<div class="yt-saiba"><ol><li>No celular, na página ou no app onde você está, toque em <b>Compartilhar</b>.</li><li>Escolha ${intercalar(DE_ONDE().map(x => html`<b>${x}</b>`), ' ou ')}${daCasa().ha ? '' : ', no celular com o aplicativo CorrerIA'}.</li><li>No aviso «Onde guardar?», toque no lugar.${daCasa().ha ? ' No iPhone, segure o aviso para ver os botões.' : ''}</li><li>Para mudar o nome ou ver os outros módulos, toque no próprio aviso.</li></ol></div>`;
  if (!C.onde.length) return html`${passos}<p class="dica">${SEM_ONDE} ${LIGAR_APPS}</p>`;
  if (!C.onde.some(o => o.id === 'memoria')) return passos;
  if (!S.celBlocos && !FALTOU.cel_blocos && !S.celPedidos) { S.celPedidos = true; carregarBlocosCel(); }
  const B = (S.celBlocos || []).filter(b => b.nome !== 'Do celular'), em = B.some(b => b.id === C.bloco) ? C.bloco : '';
  const b = (v, nome) => html`<button role="radio" aria-checked="${em === v}" class="chip${em === v ? ' on' : ''}" data-a="celular-bloco" data-v="${v}">${ic('book-open', 'ic-s')}${nome}</button>`;
  return html`${passos}<div class="campo" id="celular-blocos">${tituloLinha('book-open', 'Bloco do MemorIA')}${FALTOU.cel_blocos ? deNovo('cel_blocos') : !S.celBlocos ? html`<p class="vazio">Abrindo…</p>`
    : html`<div class="chips-tempo" role="radiogroup" aria-label="Bloco do MemorIA">${b('', 'Do celular')}${B.map(x => b(x.id, x.nome))}</div>`}</div>`;
}
export const carregarBlocosCel = () => pedir('celular/blocos').then(r => { S.celBlocos = r.blocos; veio('cel_blocos'); render(); }).catch(err => { FALTOU.cel_blocos = err; render(); });
export const carregarCelular = () => pedir('celular').then(r => { S.cel = r; veio('celular'); celularQuerido(); render(); }).catch(err => { FALTOU.celular = err; render(); });
const celItem = id => ((S.cel || {}).itens || []).find(x => x.id === id);
export function telaCelular() {
  const C = S.cel, topo = topoTela('Do celular', 'Mais');
  if (!C) return pedacos([topo, FALTOU.celular ? cardDeNovo('celular') : html`<p class="vazio">Abrindo…</p>`]);
  const linha = x => html`<li data-cel="${x.id}"><span><b>${x.nome}</b><small>${[x.site, quando(x.em)].filter(Boolean).join(' · ')}</small></span>
      <button class="btn out peq" data-a="cel-abrir" data-v="${x.id}">${ic('check', 'ic-s')}Guardar</button><button class="bt-icone peq" data-a="cel-tirar" data-v="${x.id}" aria-label="Tirar ${x.nome} da lista" title="Tirar da lista">${ic('x', 'ic-s')}</button></li>`;
  return html`${topo}${FALTOU.celular ? cardDeNovo('celular') : ''}<section class="card" id="cel-lista">${C.itens.length ? html`<ul class="zips">${C.itens.map(linha)}</ul><p class="dica">O que não for guardado sai daqui em 7 dias.</p>`
    : html`<p class="vazio">Nada para guardar. No celular, toque em Compartilhar e escolha ${DE_ONDE().join(' ou ')}.</p>`}</section>`;
}
// o toque no aviso (/celular/<id>) abre a janela daquele; se ele já foi guardado, a tela diz
function celularQuerido() {
  const id = S.celQuer;
  if (!id || !S.cel) return;
  S.celQuer = null;
  if (celItem(id)) abrirCelular(id); else toast('Isso já foi guardado ou saiu da lista.');
}
export function abrirCelular(id) {
  const x = celItem(id);
  if (!x) return;
  S.celG = { id }; S.form['cel-nome'] = x.nome; S.janela = 'cel-guardar';
  render();
}
export function celularCorpo() {
  const G = S.celG, x = celItem(G.id), C = S.cel;
  if (!x) return html`<p class="vazio">Isso já foi guardado ou saiu da lista.</p>`;
  const bt = (a, v, icone, nome) => html`<button class="btn out" data-a="${a}" data-v="${v}" ?disabled=${G.indo}>${icone}${G.indo === v ? 'Guardando…' : nome}</button>`;
  const texto = x.texto && x.texto !== x.nome ? html`<p class="dica cel-texto">${x.texto}</p>` : '';
  return html`<div class="campo">${rotulo('f-cel-nome', 'tag', 'Nome')}<input id="f-cel-nome" class="inp" type="text" data-f="cel-nome" .value=${valorVivo(S.form['cel-nome'] || '')} maxlength="160" autocomplete="off">${x.url ? html`<p class="dica cel-texto">${ic('external-link', 'ic-s')} ${site(x.url, x.site)}</p>` : ''}${texto}</div>
      <div class="campo" id="cel-onde">${tituloLinha('inbox', 'Guardar em')}${C.onde.length || C.janelas.length ? html`<div class="cel-onde">${C.onde.map(o => bt('cel-guardar', o.id, ic(CEL_IC[o.id], 'ic-s'), o.nome))}${C.janelas.map(o => bt('cel-janela', o.v, ic(o.app === 'cronologia' ? 'calendar' : 'list-checks', 'ic-s'), o.nome))}</div>`
      : html`<p class="lead">${SEM_ONDE} ${LIGAR_APPS}</p>`}</div>`;
}
export async function celMudar(rota, corpo, dito, volta) {
  try {
    const r = await api.post(`celular/${rota}`, corpo);
    S.cel = r; render();
    toast(dito || r.dito, volta || r.desfaz ? { rotulo: 'Desfazer', fazer: () => celMudar('voltar', { id: corpo.id }, 'Desfeito') } : undefined);
    return true;
  } catch (err) { toast(err.message); return false; }
}
