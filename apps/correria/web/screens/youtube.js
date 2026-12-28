/* O YouTube na Tela cheia. */
import { api, pedir } from "../api/server.js";
import { $, esc, guardar, ic } from "../components/icons.js";
import { contarAoPainel, esperarLugar, fixa } from "../core/panel-messages.js";
import { S } from "../core/state.js";
import { siteFora } from "../core/theme.js";
import { YT, nvAbrir, nvOuvir, nvTela, recolher, ytFixo } from "./full-screen.js";

export const ytPode = e => !!(e && e.youtube && e.youtube.ligado && e.painel_cabecalho);
// o botão de tela toda do próprio player só funciona se o quadro do Home Assistant deixar (allow="fullscreen" em toda a
// volta); sem isso, ele sai (fs=0) e o Ampliar daqui faz o papel
const ytFs = () => !!document.fullscreenEnabled;
export const ytNv = () => !!(S.e && S.e.chrome && S.e.chrome.ligado);
export const ytChrome = () => YT.modo === 'chrome' && ytNv();
export const ytEhLink = t => /youtu\.?be|^[A-Za-z0-9_-]{11}$/i.test(String(t || '').trim());
export const espera = ms => new Promise(r => setTimeout(r, ms));
function ytSrc(v) {
  const p = new URLSearchParams({ autoplay: '1', playsinline: '1', rel: '0', enablejsapi: '1', origin: location.origin, fs: ytFs() ? '1' : '0' });
  if (v.lista) p.set('list', v.lista);
  else if (v.fila && v.fila.length) p.set('playlist', v.fila.join(','));  // Os seguintes da busca ou dos Recentes, a fila do player
  if (v.inicio) p.set('start', String(v.inicio));
  return `https://www.youtube.com/embed/${v.id ? encodeURIComponent(v.id) : 'videoseries'}?${p}`;
}
const YT_ERRO = { 100: 'Este vídeo não existe mais ou é privado.', 2: 'Este vídeo não abriu aqui.', 5: 'Este vídeo não abriu aqui.' };
export const SAIBA = {
  /* Os mesmos passos no cartão (aqui) e no Saiba mais da Tela cheia */
  // Na Tela cheia, os nomes sem o link, que abriria o navegador; a chave se cola fora dela
  chave: aqui => { const site = aqui ? siteFora : (h, t) => `<b>${t}</b>`; return `<div class="yt-saiba"><p>A chave é grátis e vale até 100 buscas por dia.</p><ol>
      <li>Entre no ${site('https://console.cloud.google.com/projectcreate', 'Google Cloud')} com a sua conta do Google e crie um projeto (qualquer nome; pode ser o mesmo do Gemini Notebook).</li>
      <li>Ative a ${site('https://console.cloud.google.com/apis/library/youtube.googleapis.com', 'YouTube Data API v3')} nele.</li>
      <li>Em ${site('https://console.cloud.google.com/apis/credentials', 'Credenciais')}, toque em <b>Criar credenciais › Chave de API</b>.</li>
      <li>Em <b>Editar chave de API › Restrições de API</b>, escolha só a <b>YouTube Data API v3</b> e salve. A restrição de aplicativo não precisa.</li>
      <li>${aqui ? 'Cole aqui e toque em <b>Salvar e testar</b>.' : 'Cole a chave em <b>Configurações › Integrações › YouTube</b>, fora da Tela cheia, e toque em <b>Salvar e testar</b>.'}</li></ol></div>`; },
  nv: () => `<div class="yt-saiba"><p>O Chrome virtual é um navegador completo, com a sua conta do Google, as inscrições, o mouse e o teclado daqui.</p><ol>
      <li>Fora da Tela cheia, abra <b>Configurações › Opções › Tela cheia</b>.</li>
      <li>Ligue <b>Chrome virtual</b>, embaixo do YouTube. Ele só roda quando você abre e fecha sozinho depois de 20 minutos sem uso. Um vídeo tocando conta como uso.</li>
      <li>Volte aqui: o botão do Chrome virtual aparece no alto do YouTube.</li></ol>
      <p>Só na rede de casa. Netflix, Prime Video e Disney+ não tocam nele.</p></div>`,
};
export function ytEl() {
  let el = $('#yt');
  if (!el) {
    el = document.createElement('section');
    el.id = 'yt';
    el.setAttribute('aria-label', 'YouTube');
    el.innerHTML = `<div class="yt-cab"></div><div class="yt-tela" hidden><div class="yt-erro" hidden></div></div>
        <div class="yt-escolha"></div><button type="button" class="yt-voltar" data-a="yt-amplo" aria-label="Voltar" title="Voltar">${ic('voltar', 'ic-s')}<span>Voltar</span></button>`;
    el.addEventListener('mousemove', ytVoltarMostra, { passive: true });
    document.body.insertBefore(el, $('#app'));
  }
  return el;
}
const ytItem = (v, rec) => `<div class="yt-item"><button type="button" class="yt-ir" data-a="yt-video" data-id="${esc(v.id)}" data-lista="${esc(v.lista || '')}" data-titulo="${esc(v.titulo || '')}" data-canal="${esc(v.canal || '')}">
      ${v.id ? `<img src="https://i.ytimg.com/vi/${encodeURIComponent(v.id)}/mqdefault.jpg" alt="" width="112" height="63" loading="lazy" decoding="async">` : `<span class="yt-sem">${ic('list-checks')}</span>`}
      <span class="yt-txt"><b>${esc(v.titulo || 'Vídeo do YouTube')}</b>${v.canal ? `<small>${esc(v.canal)}</small>` : ''}</span></button>
      ${rec ? `<button type="button" class="bt-icone peq" data-a="yt-esquecer" data-id="${esc(v.id)}" data-lista="${esc(v.lista || '')}" aria-label="Tirar dos Recentes" title="Tirar dos Recentes">${ic('x', 'ic-s')}</button>` : ''}</div>`;
function ytEscolha() {
  if (ytChrome()) {
    const n = YT.nv || {};
    if (n.fase === 'erro') return `<div class="yt-carrega"><p>${esc(n.msg || 'O Chrome virtual não abriu.')}</p><button type="button" class="btn out" data-a="yt-nv-tentar">${ic('refresh', 'ic-s')}Tentar de novo</button></div>`;
    return `<div class="yt-carrega" role="status"><div class="ch-pensando" aria-hidden="true"><span></span><span></span><span></span></div><p>Ligando o Chrome virtual…</p><small>Leva alguns segundos na primeira vez.</small></div>`;
  }
  const chave = !!(YT.dados && YT.dados.chave), rec = (YT.dados && YT.dados.recentes) || [];
  return `<div class="yt-busca"><div class="busca-rapida"><span class="br-ic" aria-hidden="true">${ic(chave ? 'busca' : 'link', 'ic-s')}</span>
        <input id="yt-q" class="inp" type="text" autocomplete="off" spellcheck="false" enterkeyhint="go" placeholder="${chave ? 'Cole o link ou procure' : 'Cole o link do vídeo'}" aria-label="${chave ? 'Link do vídeo ou o que procurar' : 'Link do vídeo'}" value="${esc(YT.q)}">
        <button type="button" class="busca-x" data-a="yt-limpar" aria-label="Limpar"${YT.q ? '' : ' hidden'}>${ic('x', 'ic-s')}</button></div>
        <button type="button" class="btn pri" data-a="yt-ir">${ic('chev', 'ic-s')}<span id="yt-ir-n">${!chave || ytEhLink(YT.q) ? 'Abrir' : 'Procurar'}</span></button></div>
      ${chave ? '' : `<p class="dica">Para procurar pelo nome, falta a chave grátis do YouTube. <button type="button" class="yt-link" data-a="yt-saiba" data-v="chave" aria-expanded="${YT.saiba === 'chave'}">Saiba mais</button></p>${YT.saiba === 'chave' ? SAIBA.chave() : ''}`}
      ${YT.msg ? `<p class="vazio yt-msg">${esc(YT.msg)}</p>` : ''}
      ${YT.buscando ? '<p class="vazio yt-msg">Procurando…</p>' : ''}
      ${YT.res && YT.res.length ? `<h3 class="yt-sub">${ic('busca', 'ic-s')}Resultados</h3><div class="yt-lista">${YT.res.map(v => ytItem(v, false)).join('')}</div>` : ''}
      ${rec.length ? `<h3 class="yt-sub">${ic('clock', 'ic-s')}Recentes</h3><div class="yt-lista">${rec.map(v => ytItem(v, true)).join('')}</div>`
      : YT.dados && !YT.res ? '<p class="vazio">Os vídeos que você abrir aqui ficam em Recentes.</p>' : ''}
      ${YT.dados && !ytNv() && S.e && S.e.chrome && S.e.chrome.disponivel ? `<p class="dica yt-nv-dica">${ic('chrome', 'ic-s')}Também dá para assistir num Chrome virtual. <button type="button" class="yt-link" data-a="yt-saiba" data-v="nv" aria-expanded="${YT.saiba === 'nv'}">Saiba mais</button></p>${YT.saiba === 'nv' ? SAIBA.nv() : ''}` : ''}`;
}
export function ytDesenhar() {
  const on = !!(S.cheia && YT.aberto);
  document.body.classList.toggle('yt-on', on);
  document.body.classList.toggle('yt-junto', on && !!S.aberta);
  document.body.classList.toggle('yt-amplo', on && YT.amplo);
  const el = $('#yt');
  if (!el) return;
  const chrome = ytChrome(), src = chrome ? (YT.nv && YT.nv.fase === 'pronto' ? YT.nv.tela : '') : YT.video ? ytSrc(YT.video) : '';
  const tit = chrome ? 'Chrome virtual' : YT.video ? YT.agora || YT.video.titulo : 'YouTube', f = ytFixo(), tf = f ? 'Soltar o YouTube' : 'Fixar o YouTube aberto';
  const cab0 = el.querySelector('.yt-cab');
  // O Chrome virtual é um botão do alto, aceso quando está nele (o Embutido e o Chrome virtual de baixo saíram), e o fechar tem o ícone do Recolher
  // a Conversa
  const nv = ytNv(), tnv = chrome ? 'Voltar ao player do YouTube' : 'Assistir no Chrome virtual';
  const hCab = `<h2 class="yt-tit">${ic('youtube')}<span>${esc(tit || 'YouTube')}</span></h2>
      ${nv ? `<button type="button" class="bt-icone${chrome ? ' on' : ''}" data-a="yt-modo" data-v="${chrome ? 'embutido' : 'chrome'}" aria-pressed="${chrome}" aria-label="${tnv}" title="${tnv}">${ic('chrome')}</button>` : ''}
      ${!chrome && ytTemProxima() ? '<button type="button" class="bt-icone" data-a="yt-proxima" aria-label="Próxima" title="Próxima">' + ic('skip-forward') + '</button>' : ''}
      ${!chrome && YT.video ? `<button type="button" class="bt-icone" data-a="yt-outro" aria-label="Outro vídeo" title="Outro vídeo">${ic('busca')}</button>` : ''}
      <button type="button" class="bt-icone${f ? ' on' : ''}" data-a="yt-fixar" aria-pressed="${f}" aria-label="${tf}" title="${tf}">${ic('pin')}</button>
      ${src ? `<button type="button" class="bt-icone" data-a="yt-amplo" aria-label="Ampliar" title="Ampliar">${ic('maximize')}</button>` : ''}
      <button type="button" class="bt-icone" data-a="yt-fechar" aria-label="Recolher o YouTube" title="Recolher o YouTube">${ic('recolher')}</button>`;
  if (cab0._h !== hCab) { cab0.innerHTML = hCab; cab0._h = hCab; }
  const tela = el.querySelector('.yt-tela');
  let q = tela.querySelector('iframe');
  if (q && q.dataset.src !== src) { q.remove(); q = null; }
  if (src && !q) {
    q = document.createElement('iframe');
    q.dataset.src = src;
    q.title = chrome ? 'Chrome virtual' : 'YouTube';
    q.setAttribute('allow', chrome ? 'autoplay; fullscreen; clipboard-read; clipboard-write' : 'autoplay; encrypted-media; fullscreen; picture-in-picture');
    if (ytFs()) q.setAttribute('allowfullscreen', '');
    if (!chrome) {
      // O quadro fechado; o título, o logo e o Assistir no YouTube do player não abrem aba nem trocam a página, e a Tela cheia continua
      q.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-presentation');
      // sem o Referer, o player do YouTube recusa (erro 153); a página daqui manda só a origem (Referrer-Policy same-origin)
      q.setAttribute('referrerpolicy', 'strict-origin-when-cross-origin');
      q.addEventListener('load', ytOuvir);
    } else q.addEventListener('load', () => { nvOuvir(q); try { q.focus(); } catch { /* fechou */ } });
    q.src = src;
    tela.insertBefore(q, tela.firstChild);
    if (chrome) nvTela(q);
  }
  tela.hidden = !src;
  const erro = !chrome && YT.video && YT.erro ? YT.erro : 0, ce = tela.querySelector('.yt-erro');
  ce.hidden = !erro;
  // Sem o Assistir no YouTube, que saía da Tela cheia; com o Chrome virtual ligado, assistir nele
  ce.innerHTML = erro ? `<p>${YT_ERRO[erro] || 'Este vídeo não toca fora do YouTube.'}</p><div class="yt-erro-acoes">${ytNv() ? `<button type="button" class="btn pri" data-a="yt-modo" data-v="chrome">${ic('chrome', 'ic-s')}Assistir no Chrome virtual</button>` : ''}<button type="button" class="btn${ytNv() ? ' out' : ' pri'}" data-a="yt-outro">${ic('busca', 'ic-s')}Outro vídeo</button></div>` : '';
  const esc0 = el.querySelector('.yt-escolha'), foco = document.activeElement && document.activeElement.id === 'yt-q';
  const ini = foco ? document.activeElement.selectionStart : null;
  esc0.hidden = !!src;
  const hEsc = src ? '' : ytEscolha();
  if (esc0._h === hEsc) return;
  const topo = esc0.scrollTop;
  esc0.innerHTML = hEsc;
  esc0._h = hEsc;
  esc0.scrollTop = topo;
  if (foco && $('#yt-q')) { const i = $('#yt-q'); i.focus(); try { i.setSelectionRange(ini, ini); } catch { /* o navegador sem seleção */ } }
}
/* o player conta o erro pela API do iframe (postMessage, sem o script do YouTube, que a CSP não deixa): aqui se diz que
   escuta ({event: 'listening'}) e ele manda {event: 'onError', info: 101 | 150 | …} */
function ytOuvir(ev) {
  const q = ev && ev.target, w = q && q.contentWindow;
  let n = 0;
  const dizer = () => {
    if (!q.isConnected || YT.ouviu === q || n++ > 10) return;
    try { w.postMessage(JSON.stringify({ event: 'listening', id: 1, channel: 'widget' }), 'https://www.youtube.com'); } catch { /* fechou */ }
    setTimeout(dizer, 500);
  };
  YT.ouviu = null;
  dizer();
}
window.addEventListener('message', ev => {
  const q = $('#yt .yt-tela iframe');
  if (ev.origin !== 'https://www.youtube.com' || !q || ev.source !== q.contentWindow) return;
  let d = ev.data;
  try { if (typeof d === 'string') d = JSON.parse(d); } catch { return; }
  if (!d || typeof d !== 'object') return;
  YT.ouviu = q;
  if (d.event === 'onError' && YT.video) {
    // Na fila, o vídeo que não toca aqui dá a vez ao seguinte
    if (ytTemProxima() && YT.pulos < 10) { YT.pulos++; ytComando('nextVideo'); return; }
    YT.erro = Number(d.info) || 150; ytDesenhar();
  }
  const info = d.event === 'infoDelivery' || d.event === 'initialDelivery' ? d.info || {} : null;
  if (info && YT.video) {  // O título do vídeo da vez e o lugar dele na fila
    const vd = info.videoData, antes = [YT.agora, YT.pos && YT.pos.i];
    if (vd && typeof vd.title === 'string' && vd.title) YT.agora = vd.title.slice(0, 200);
    if (Array.isArray(info.playlist) && Number.isInteger(info.playlistIndex)) YT.pos = { i: info.playlistIndex, n: info.playlist.length };
    if (info.playerState === 1) YT.pulos = 0;
    if (antes[0] !== YT.agora || antes[1] !== (YT.pos && YT.pos.i)) ytDesenhar();
  }
});
export function ytComando(func) {  // a API do iframe, por postMessage
  const q = $('#yt .yt-tela iframe');
  try { if (q) q.contentWindow.postMessage(JSON.stringify({ event: 'command', func, args: [], id: 1, channel: 'widget' }), 'https://www.youtube.com'); } catch { /* fechou */ }
}
function ytTemProxima() {
  const v = YT.video;
  if (!v || YT.erro || !(v.lista || (v.fila && v.fila.length))) return false;
  return !(YT.pos && YT.pos.n && YT.pos.i >= YT.pos.n - 1);
}
export async function ytCarregar() {
  try { YT.dados = await pedir('youtube'); } catch (err) { YT.msg = err.message; }
  if (YT.aberto && ytChrome() && !YT.nv) nvAbrir();
  ytDesenhar();
}
export function ytAbrir() {
  if (!S.cheia || !ytPode(S.e)) return;
  if (!YT.aberto) {
    if (S.aberta && !fixa()) recolher();
    if (!S.aberta) esperarLugar();  // a folha do painel dá o lugar (a CronologIA abre o lugar com a conversa aberta)
    YT.aberto = true;
    YT.amplo = false;
  }
  ytEl();
  ytDesenhar();
  contarAoPainel();
  ytCarregar();
}
export function ytFechar() {
  if (YT.amplo) ytAmplo(false);
  Object.assign(YT, { aberto: false, video: null, erro: 0, nv: null, res: null, msg: '', saiba: '', agora: '', pos: null });
  ytDesenhar();
  contarAoPainel();
}
export function ytAlternar() { if (YT.aberto) ytFechar(); else ytAbrir(); }
export async function ytTocar(corpo, fila) {
  YT.msg = '';
  try {
    const r = await api.post('youtube/abrir', corpo);
    YT.video = r.video;
    if (fila && fila.length && !r.video.lista) YT.video.fila = fila.filter(id => id !== r.video.id);
    Object.assign(YT, { agora: '', pos: null, pulos: 0 });
    YT.erro = r.video.embutivel === false ? 150 : 0;
    if (YT.dados) YT.dados.recentes = r.recentes;
    if (YT.modo === 'chrome') { YT.modo = 'embutido'; guardar('correria-youtube-modo', 'embutido'); }
    YT.q = ''; YT.res = null;
  } catch (err) { YT.msg = err.message; }
  ytDesenhar();
}
export async function ytIr() {
  const t = YT.q.trim();
  if (!t) return;
  if (ytEhLink(t) || !(YT.dados && YT.dados.chave)) return ytTocar({ link: t });
  Object.assign(YT, { buscando: true, msg: '', res: null });
  ytDesenhar();
  try {
    YT.res = (await pedir('youtube/buscar?q=' + encodeURIComponent(t))).resultados || [];
    if (!YT.res.length) YT.msg = 'Nada com esse nome no YouTube.';
  } catch (err) { YT.msg = err.message; }
  YT.buscando = false;
  ytDesenhar();
}
export function ytAmplo(on, voltou) {
  if (!!YT.amplo === on || (on && !YT.aberto)) return;
  YT.amplo = on;
  if (on) history.pushState({ ...(history.state || {}), ytAmplo: 1 }, '');
  else if (!voltou && history.state && history.state.ytAmplo) history.back();
  ytDesenhar();
  if (on) ytVoltarMostra();
}
let ytVoltarT = null;
function ytVoltarMostra() {  // o Voltar discreto do Ampliar: aparece com o mouse e some sozinho
  const b = $('#yt .yt-voltar');
  if (!b || !YT.amplo) return;
  b.classList.add('mostra');
  clearTimeout(ytVoltarT);
  ytVoltarT = setTimeout(() => b.classList.remove('mostra'), 2500);
}
