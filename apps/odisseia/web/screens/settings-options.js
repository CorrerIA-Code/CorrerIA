/* Configurações › Opções e Aparência. */
import { guarda } from "../components/fields.js";
import { card, lbl } from "../components/header.js";
import { $, ic } from "../components/icons.js";
import { render } from "../core/render.js";
import { S, api, ehTV } from "../core/state.js";
import { corAtual } from "../core/theme.js";
import { juntos, ligados, pickPessoa } from "../helpers/format.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { attrs, html, juntar, live, pedacos, valorVivo } from "../shared/lit.js";
import { PALETA } from "../shared/palette.js";
import { toast } from "../shared/toast.js";
import { freeOptions } from "./free-games.js";
import { FALTA, faltaHtml, faltou } from "./home.js";
import { NOV_HORAS } from "./more.js";
import { streamOn, temStream } from "./search.js";

// Opções › Novidades dos jogos: a chave (só com o Usar IA e os Jogos ligados) e, embaixo dela, o Conferir a cada e o Horário, lado a lado, e o
// Avisar no celular, com o Avisar de, o Quem recebe (um botão por pessoa) e o Testar no meu celular
/* O Conferir a cada (das Novidades dos jogos e do Menor preço) em botões, com o Outro no fim. Marcado, o número de dias abre logo embaixo; o
   guardado só muda com um número que vale (ao sair do campo, no Enter ou um instante depois da última tecla) ou com o toque numa das prontas. O que
   está guardado e não é uma delas abre com o Outro marcado */
const CADA = {
  nov_cada: [[0, 'Só quando eu pedir'], [1, 'Todo dia'], [3, 'A cada 3 dias'], [7, 'Toda semana'], [15, 'A cada 15 dias'], [30, 'Todo mês']],
  pre_cada: [[0, 'Só quando eu pedir'], [1, 'Todo dia'], [3, 'A cada 3 dias'], [7, 'Toda semana']],
};
export const CADA_MAX = 365, cadaT = {};
const cadaNome = (k, n) => (CADA[k].find(x => x[0] === n) || [n, `A cada ${n} dias`])[1];
const cadaVale = t => (/^\d{1,3}$/.test(t) && +t >= 1 && +t <= CADA_MAX ? +t : 0);
export function campoCada(k) {
  const n = S.e.ajustes[k], ab = S.cada[k], outro = !!ab || !CADA[k].some(x => x[0] === n), txt = ab ? ab.txt : String(n), erro = !!(ab && ab.erro);
  const bt = (v, nome, i, on) => html`<button type="button" class="escolha${on ? ' on' : ''}" data-a="cada" data-k="${k}" data-v="${v}" aria-pressed="${on}">${ic(i, 'ic-s')}${nome}</button>`;
  return html`<div class="campo">${lbl('refresh', 'Conferir a cada')}<div class="escolhas cada${CADA[k].length > 5 ? ' c4' : ''}" role="group" aria-label="Conferir a cada">${CADA[k].map(([v, nome]) => bt(v, nome, v ? 'calendar' : 'hand', !outro && v === n))}${bt('outro', 'Outro', 'pencil', outro)}</div>${!outro ? '' : html`
      <div class="pag-sel"><span aria-hidden="true">A cada</span><input class="inp" id="cada-${k}" data-cada="${k}" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="3" autocomplete="off" enterkeyhint="done" .value=${valorVivo(txt)} placeholder="10" aria-label="A cada quantos dias" aria-describedby="cada-${k}-erro" ${attrs({ 'aria-invalid': erro ? 'true' : null })}><span aria-hidden="true" .textContent=${live(txt === '1' ? 'dia' : 'dias')}></span></div>
      <p class="status erro" id="cada-${k}-erro" role="alert" ?hidden=${live(!erro)}>De 1 a ${CADA_MAX} dias.</p>`}</div>`;
}
// escrevendo: só os números entram, e fora da faixa a frase aparece na hora (sem desenhar a tela, que tiraria o campo da mão)
export function cadaEscreveu(c) {
  const k = c.dataset.cada, so = c.value.replace(/\D/g, '');
  if (c.value !== so) c.value = so;
  S.cada[k] = { txt: so, escreveu: true };
  cadaErro(k, !!so && !cadaVale(so));
  c.nextElementSibling.textContent = so === '1' ? 'dia' : 'dias';
  clearTimeout(cadaT[k]);
  if (cadaVale(so)) cadaT[k] = setTimeout(() => cadaGravar(k), 800);
}
function cadaErro(k, erro) {
  const c = $('#cada-' + k);
  S.cada[k].erro = erro;
  if (!c) return;
  if (erro) c.setAttribute('aria-invalid', 'true'); else c.removeAttribute('aria-invalid');
  $(`#cada-${k}-erro`).hidden = !erro;
}
// fim: a pessoa saiu do campo; um número que é uma das prontas fecha o Outro e marca a pronta. Sem escrever nada, o Outro
// continua aberto (até ela sair da tela)
export async function cadaGravar(k, fim) {
  const ab = S.cada[k], n = ab ? cadaVale(ab.txt) : 0;
  clearTimeout(cadaT[k]);
  if (!ab) return;
  if (!n || !ab.escreveu) { if (!$('#cada-' + k)) delete S.cada[k]; else if (ab.escreveu) cadaErro(k, true); return; }
  try {
    if (n !== S.e.ajustes[k]) { S.e.ajustes = (await api.post('ajustes', { [k]: n })).ajustes; toast(`Conferir ${cadaNome(k, n).toLowerCase()}.`); }
    if (fim && S.cada[k] === ab) delete S.cada[k];
    render();
  } catch (err) { toast(err.message); }
}
// O aviso no dia em que sai algo da lista, com o Horário e o Quem recebe dos outros avisos
function cardSai() {
  const a = S.e.ajustes, um = [['serie', 'um episódio'], ['filme', 'um filme'], ['jogo', 'um jogo']].filter(([k]) => a.tipos[k]).map(x => x[1]);
  const deSaga = guarda() && juntos([a.tipos.filme && 'filmes', a.tipos.jogo && 'jogos'].filter(Boolean)), fora = (a.sagas_fora || []).filter(x => a.tipos[x.tipo]);
  const saga = !deSaga ? '' : html`<div class="linha-sw"><div><b>${ic('layers', 'ic-s')}Continuações</b><span>O Agora mostra a parte nova dos ${deSaga} que a casa já ${a.tipos.filme ? 'viu' : 'jogou'}.${a.sagas && a.sai_aviso ? ' O celular avisa quando ela ganha data.' : ''}</span></div>
      <button class="sw${a.sagas ? ' on' : ''}" data-a="aj" data-k="sagas" role="switch" aria-checked="${!!a.sagas}" aria-label="Continuações"></button></div>${a.sagas && fora.length ? html`<div class="sub-box"><div class="campo">${lbl('layers', 'Sem acompanhar')}<div class="escolhas">${fora.map(x => html`<button class="escolha" data-a="saga-voltar" data-t="${x.tipo}" data-id="${x.id}" aria-label="Voltar a acompanhar ${x.nome}">${ic('back', 'ic-s')}${x.nome}</button>`)}</div></div></div>` : ''}`;
  return !um.length ? '' : card('sai', 'ticket', 'O que sai', html`<div class="linha-sw"><div><b>${ic('bell', 'ic-s')}Avisar no celular</b><span>Um aviso no dia em que sai ${juntos(um, 'ou')} da lista.</span></div>
      <button class="sw${a.sai_aviso ? ' on' : ''}" data-a="aj" data-k="sai_aviso" role="switch" aria-checked="${!!a.sai_aviso}" aria-label="Avisar no celular"></button></div>${!a.sai_aviso ? '' : html`
      <div class="sub-box"><div class="campo">${lbl('clock', 'Horário', 'sai-hora')}<select class="inp select" id="sai-hora" data-ic="clock">${NOV_HORAS.map(x => html`<option value="${x}" .selected=${live(x === a.sai_hora)}>${x}</option>`)}</select></div>${quemRecebe('sai')}</div>`}${saga}`);
}
/* Os logins do Home Assistant que abrem o OdisseIA. Só quem administra vê e muda, e entra sempre. O servidor confere cada pedido (o access_control.py) */
function cardAcesso() {
  const A = S.acesso;
  if (!administra() || (A && !A.administra)) return '';
  if (!A && !FALTA.has('acesso')) carregarAcesso();
  const bt = (a, v, on, i, n, extra = null) => html`<button class="escolha${on ? ' on' : ''}" data-a="${a}" data-v="${v}" aria-pressed="${on}" ${attrs(extra)}>${ic(i, 'ic-s')}${n}</button>`;
  return card('quem-abre', 'lock', 'Quem abre este módulo', !A ? (FALTA.has('acesso') ? faltaHtml('acesso') : html`<p class="vazio">Procurando os logins da casa…</p>`)
    : html`<div class="escolhas" role="group" aria-label="Quem abre este módulo">${bt('acesso-todos', '1', A.todos, 'users', 'Todos da casa')}${bt('acesso-todos', '', !A.todos, 'user', 'Só alguns')}</div>${A.todos ? '' : html`
      <div class="sub-box"><div class="campo">${lbl('users', 'Quem pode abrir')}<div class="escolhas" role="group" aria-label="Quem pode abrir">${A.logins.map(u => bt('acesso-quem', u.id, u.pode, u.admin ? 'lock' : 'user', u.nome, u.admin ? { disabled: true } : null))}</div>
        <p class="nota">Quem administra sempre abre. Os outros veem só um aviso, sem nenhum dado.</p></div></div>`}`);
}
function carregarAcesso() {
  if (S.acessoPedido) return;
  S.acessoPedido = api.get('acesso').then(r => { S.acesso = r; }, e => faltou('acesso', e, carregarAcesso)).then(() => { S.acessoPedido = null; render(); });
}
export const gravarAcesso = c => api.post('acesso', c);
/* Os Streamings da casa. Os que o GerencIA diz que a casa assina já vêm marcados, com o nome dele no botão; os conhecidos do Brasil e os dos títulos
   da casa ficam todos à vista */
function cardStreamings() {
  if (!ligados().some(ehTV)) return '';
  const a = S.e.ajustes, ger = a.servicos_gerencia || [];
  const bt = n => { const on = streamOn(n); return html`<button class="escolha${on ? ' on' : ''}" data-a="streaming" data-v="${n}" aria-pressed="${on}">${ic(on ? 'check' : 'tv', 'ic-s')}${n}${ger.includes(n) ? html` <small>GerencIA</small>` : ''}</button>`; };
  return card('streamings', 'tv', 'Streamings da casa', html`<p class="lead">Marque os que a casa assina: O que ver hoje sorteia só o que está neles.</p>
      <div class="escolhas c4" role="group" aria-label="Streamings da casa">${(S.e.streamings || []).map(bt)}</div>${!temStream() ? '' : html`
      <div class="linha-sw"><div><b>${ic('bell', 'ic-s')}Avisar no celular</b><span>Um aviso quando um título do Quero ver entra num dos marcados.</span></div>
      <button class="sw${a.ser_aviso ? ' on' : ''}" data-a="aj" data-k="ser_aviso" role="switch" aria-checked="${!!a.ser_aviso}" aria-label="Avisar no celular"></button></div>${!(S.e.saidas || {}).chave ? '' : html`
      <div class="linha-sw"><div><b>${ic('hourglass', 'ic-s')}Avisar antes de sair</b><span>Uma vez por semana, o que sai nos próximos 7 dias.</span></div>
      <button class="sw${a.ser_saida ? ' on' : ''}" data-a="aj" data-k="ser_saida" role="switch" aria-checked="${!!a.ser_saida}" aria-label="Avisar antes de sair"></button></div>`}${!(a.ser_aviso || ((S.e.saidas || {}).chave && a.ser_saida)) ? '' : html`
      <div class="sub-box"><div class="campo">${lbl('clock', 'Horário', 'ser-hora')}<select class="inp select" id="ser-hora" data-ic="clock">${NOV_HORAS.map(x => html`<option value="${x}" .selected=${live(x === a.ser_hora)}>${x}</option>`)}</select></div>${quemRecebe('ser')}</div>`}`}`);
}
function cardNovidades() {
  const a = S.e.ajustes;
  if (!a.tipos.jogo) return '';
  const opt = (v, n, atual) => html`<option value="${v}" .selected=${live(String(v) === String(atual))}>${n}</option>`;
  const sw = (k, nome, txt, icone) => html`<div class="linha-sw"><div><b>${ic(icone, 'ic-s')}${nome}</b><span>${txt}</span></div>
      <button class="sw${a[k] ? ' on' : ''}" data-a="aj" data-k="${k}" role="switch" aria-checked="${!!a[k]}" aria-label="${nome}"></button></div>`;
  let h = !a.ia ? '' : juntar(sw('novidades', 'Novidades dos jogos', 'A IA acha as atualizações, temporadas, expansões, eventos e o fim dos servidores dos jogos que vocês acompanham.', 'sparkles'));
  if (a.ia && a.novidades) {
    h = juntar(h, html`<div class="sub-box">${campoCada('nov_cada')}
        ${a.nov_cada ? html`<div class="campo">${lbl('clock', 'Horário', 'nov-hora')}<select class="inp select" id="nov-hora" data-ic="clock">${NOV_HORAS.map(x => opt(x, x, a.nov_hora))}</select></div>` : ''}
        ${a.nov_cada ? sw('nov_aviso', 'Avisar no celular', 'Um aviso com os jogos que tiveram novidade, depois de cada conferência.', 'send') : ''}
        ${a.nov_cada && a.nov_aviso ? html`<div class="sub-box">${quemRecebe()}</div>` : ''}</div>`);
  }
  h = juntar(h, freeOptions(a));
  return card('novidades', 'sparkles', 'Novidades dos jogos', h);
}
// O mesmo Quem recebe no Menor preço (pre) e no Grátis na Epic (gra); o Avisar de é só das Novidades: o que são as grandes, em cima dos botões
function carregarPessoas() {
  S.novPPedindo = true;
  api.get('novidades/pessoas').then(r => { S.novP = r.pessoas; }).catch(err => faltou('pessoas', err, carregarPessoas)).finally(() => { S.novPPedindo = false; render(); });
}
export function quemRecebe(q = 'nov') {
  const a = S.e.ajustes, P = S.novP;
  if (!P && !S.novPPedindo && !FALTA.has('pessoas')) carregarPessoas();
  const para = new Set(a[q + '_para']), eu = (P || []).find(p => p.eu);
  const sem = (P || []).filter(p => para.has(p.id) && !p.celular).map(p => p.nome);
  const { ha, semCelular, comoLigar } = daCasa();
  // no site, o login já é a pessoa: falta só ligar os avisos em A sua conta
  const por = !P ? '' : !eu && ha ? 'Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).' : eu && eu.celular ? '' : semCelular;
  return html`${q !== 'nov' ? '' : html`<div class="campo">${lbl('send', 'Avisar de')}<p class="nota campo-cima">As grandes são temporada nova, expansão e fim dos servidores.</p><div class="escolhas">${[[true, 'Grandes', 'star'], [false, 'Todas', 'list']].map(([v, n, i]) => html`<button class="escolha${a.nov_grandes === v ? ' on' : ''}" data-a="nov-grandes" data-v="${v ? 1 : 0}">${ic(i, 'ic-s')}${n}</button>`)}</div></div>`}
      <div class="campo">${lbl('users', 'Quem recebe')}${!P ? FALTA.has('pessoas') ? faltaHtml('pessoas') : html`<p class="vazio">Procurando as pessoas da casa…</p>` : !P.length ? html`<p class="vazio">${ha ? 'Nenhuma pessoa da casa no Home Assistant.' : 'Nenhuma pessoa cadastrada no site.'}</p>`
      : html`<div class="escolhas" role="group" aria-label="Quem recebe">${P.map(p => pickPessoa('nov-pessoa', p, para.has(p.id), { 'data-p': q, 'aria-pressed': para.has(p.id) }, p.celular ? '' : html` <small>sem celular</small>`))}</div>`}
        ${sem.length ? html`<p class="nota">Sem celular para ${sem.join(', ')}: ${comoLigar}</p>` : !para.size && P && P.length ? html`<p class="nota">${q === 'sai' || q === 'ser' ? 'Escolha quem recebe o aviso.' : 'Ninguém escolhido: o OdisseIA confere, mas ninguém recebe o aviso.'}</p>` : (q === 'sai' || q === 'ser') && a.quem && para.size ? html`<p class="nota">Cada pessoa recebe o que está marcado para ela.</p>` : ''}</div>
      <div class="acoes larga"><button class="btn out" data-a="nov-testar" data-p="${q}" ?disabled=${por || !P}>${ic('send', 'ic-s')}Testar no meu celular</button></div>${por ? html`<p class="nota">${por}</p>` : ''}`;
}
const TEMAS = [['auto', 'Sistema', 'phone'], ['claro', 'Claro', 'sun'], ['escuro', 'Escuro', 'moon']];
export const TAG = 'M8 0h20a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8L0 13V7z', FURO = 'M9.7 10a2.7 2.7 0 1 0-5.4 0a2.7 2.7 0 1 0 5.4 0z';
export function abaAparencia() {
  const a = S.e.ajustes, atual = corAtual();
  return pedacos([card('tema', 'contrast', 'Tema', html`<p class="lead">Cada aparelho guarda a sua escolha.</p>
        <div class="temas" role="radiogroup" aria-label="Tema">${TEMAS.map(([k, n, i]) => html`<button role="radio" aria-checked="${S.tema === k}" class="${S.tema === k ? 'on' : ''}" data-a="tema" data-v="${k}">${ic(i)}<span>${n}</span></button>`)}</div>`), card('cor', 'palette', 'Cor do módulo', html`<p class="lead">Vale para todos os aparelhos.</p>
        <div class="linha-sw"><div><b>${ic('calendar', 'ic-s')}Cor do dia</b><span>Muda a cor do módulo todo dia.</span></div>
          <button class="sw${a.cor_dia ? ' on' : ''}" data-a="aj" data-k="cor_dia" role="switch" aria-checked="${a.cor_dia}" aria-label="Cor do dia"></button></div>
        <div class="cores" role="radiogroup" aria-label="Cor do módulo">${PALETA.map(c => html`<button class="tsw${c.id === atual ? ' on' : ''}" role="radio" aria-checked="${c.id === atual}" style="--a:${c.fill}" data-a="cor" data-v="${c.id}">
          <svg viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="${TAG}"/><path class="sw-gap" d="${TAG}"/><path class="sw-fill" d="${TAG + FURO}"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg><span>${c.nome}</span></button>`)}</div>`)]);
}
// O caminho do OdisseIA no Home Assistant, para o Atalho fixado do aplicativo dele no Android; fora do Home Assistant, não vem
function shortcutCard() {
  return !S.e.atalho ? '' : card('atalho', 'phone', 'Atalho no celular', html`<p class="lead">Um ícone na tela inicial do celular que abre o OdisseIA direto.</p>
      <ol class="passos"><li>No app do Home Assistant: <b>Configurações › Aplicativo complementar › Gerenciar atalhos</b>.</li><li>Em <b>Atalho fixado</b>, escolha o tipo <b>Painel</b> e cole o <b>Caminho</b> abaixo.</li></ol>
      <div class="campo">${lbl('phone', 'Caminho', 'f-atalho')}<div class="copy-field"><input id="f-atalho" class="inp" readonly .value=${valorVivo(S.e.atalho)}><button class="btn out" data-a="copy-shortcut" aria-label="Copiar o caminho">${ic('copy', 'ic-s')}Copiar</button></div></div>`);
}
export function abaOpcoes() {
  const a = S.e.ajustes, so = ligados().length === 1;
  const tipo = (k, icone, nome, txt) => html`<div class="linha-sw"><div><b>${ic(icone, 'ic-s')}${nome}</b><span>${so && a.tipos[k] ? 'Pelo menos um fica ligado.' : txt}</span></div>
      <button class="sw${a.tipos[k] ? ' on' : ''}" data-a="aj-tipo" data-k="${k}" role="switch" aria-checked="${a.tipos[k]}" aria-label="${nome}" ?disabled=${so && a.tipos[k]}></button></div>`;
  return pedacos([card('controlar', 'layers', 'O que controlar', html`
      ${tipo('filme', 'film', 'Filmes', 'Os filmes e as coleções (as sagas).')}${tipo('serie', 'tv', 'Séries', 'O episódio em que cada um parou e os que vão sair.')}${tipo('jogo', 'gamepad', 'Jogos', 'Os jogos e as coleções, pelo IGDB.')}${tipo('livro', 'book-open', 'Livros', 'Os livros, pelo nome ou pelo código de barras.')}`), card('historico', 'visto', 'Concluídos', html`<div class="linha-sw"><div><b>${ic('archive', 'ic-s')}Guardar o que foi concluído</b><span>O que a casa viu, jogou ou leu fica no Concluídos, nos gráficos e no relatório.</span></div>
      <button class="sw${guarda() ? ' on' : ''}" data-a="aj" data-k="historico" role="switch" aria-checked="${guarda()}" aria-label="Guardar o que foi concluído"></button></div>`), card('cat-unicas', 'tag', 'Categorias', html`<div class="linha-sw"><div><b>${ic('tag', 'ic-s')}Categorias únicas</b><span>Uma lista só de categorias, para todos os tipos.</span></div>
      <button class="sw${a.cat_unicas ? ' on' : ''}" data-a="aj-cat" role="switch" aria-checked="${!!a.cat_unicas}" aria-label="Categorias únicas"></button></div>`), card('quem-ve', 'users', 'Quem vê', html`<div class="linha-sw"><div><b>${ic('users', 'ic-s')}Marcar quem vê</b><span>Cada título diz quem da casa está vendo ou já viu.</span></div>
      <button class="sw${a.quem ? ' on' : ''}" data-a="aj" data-k="quem" role="switch" aria-checked="${a.quem}" aria-label="Marcar quem vê"></button></div>`), cardStreamings(), cardSai(), cardNovidades(), cardAcesso(), shortcutCard()]);
}
