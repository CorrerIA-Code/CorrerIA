/* O Sortear e o Juntos. */
import { untilAge, capa, card, lbl, opsAge, badge, hasAge } from "../components/header.js";
import { withSide, stash, ic } from "../components/icons.js";
import { nameOf, leaveTxt, willLeave } from "../components/title-row.js";
import { checkRev } from "../core/changes.js";
import { openSheet, goTo } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S, KIND, api, isTV, readJSON } from "../core/state.js";
import { pickCat } from "../core/theme.js";
import { durationLen, todayISO, person, pickPerson, plural } from "../helpers/format.js";
import { html, nothing, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { staysQuiet } from "./home.js";
import { usAtHome, hasStream } from "./search.js";

// Sem categoria e as da casa. Sem o Nova; a categoria nasce em Mais › Categorias, e sem nenhuma o campo não aparece
export function categoryField(t) {
  const cats = S.e.categorias[t.tipo] || [], noC = !cats.some(c => c.id === t.categoria);
  return !cats.length ? '' : html`<div class="form-field">${lbl('tag', 'Categoria')}<div class="choices"><button class="choice${noC ? ' on' : ''}" data-a="cat" data-v="">${ic('x', 'ic-s')}Sem categoria</button>${cats.map(c => pickCat('cat', c, t.categoria === c.id))}</div></div>`;
}
/* O que ver hoje, no Quero ver do Agora: sorteia um filme ou uma série que ninguém começou e que já estreou, para quem vai ver (de início, quem está
   em casa) e o tempo que há. O que está numa assinatura ou de graça tem o triplo da chance */
export const released = t => t.tipo === 'filme' ? !(t.data > todayISO()) : !!t.ultimo || !(t.proximo && t.proximo.data > todayISO());
const epMin = t => (t.ultimo || {}).min || (t.proximo || {}).min || 0;
export const hasWhere = t => [...((t.onde || {}).assinatura || []), ...((t.onde || {}).gratis || [])];
const fits = (t, min) => !min || (t.tipo === 'filme' ? t.duracao > 0 && t.duracao <= min : (epMin(t) || 60) <= min);
export const LUCK_MIN = 10, LUCK_MAX = 600, luckIsValid = x => +x >= LUCK_MIN && +x <= LUCK_MAX;
export function drawable() {
  return drawableIn(S.sorte).filter(t => !hasStream() || usAtHome(t).length);
}
const drawableIn = ({ quem: who, min, ate: until }) => S.e.titulos.filter(t => isTV(t.tipo) && staysQuiet(t) && released(t) && fits(t, min) && (!until || untilAge(t, until)) && (!t.quem.length || who.every(p => t.quem.includes(p))));
export function pickRandom() {
  const o = S.sorte, ts = drawable();
  if (ts.every(t => o.ja.includes(t.id))) o.ja = ts.length > 1 ? [o.id] : [];  // já passaram todos: começa de novo, sem repetir o da tela
  // O que sai do streaming nesta semana vem antes dos outros
  const freeList = ts.filter(t => !o.ja.includes(t.id)), run = freeList.filter(t => (willLeave(t) || { n: 99 }).n <= 7);
  const tickets = (run.length ? run : freeList).flatMap(t => t.plataforma || hasWhere(t).length ? [t, t, t] : [t]);
  o.id = tickets.length ? tickets[Math.floor(Math.random() * tickets.length)].id : '';
  if (o.id) o.ja.push(o.id);
}
// mudou o tempo ou quem vai ver: o da tela fica, se ainda serve
export const luckChanged = () => { if (!drawable().some(t => t.id === S.sorte.id)) pickRandom(); render(); };
// o título na janela: a capa, o nome, quanto dura e onde está (sin: a sinopse também no celular)
function luckBlock(t, sin) {
  const rents = !hasWhere(t).length && ((t.onde || {}).alugar || []).length ? 'Para alugar: ' + t.onde.alugar.join(', ') : '', nos = hasStream() ? usAtHome(t) : [];
  const where = nos.length ? (nos.includes(t.plataforma) ? t.plataforma : nos.join(', ')) : t.plataforma || hasWhere(t).join(', ') || rents;
  const info = [t.ano, KIND[t.tipo][0], t.tipo === 'filme' ? durationLen(t.duracao) : epMin(t) ? `${durationLen(epMin(t))} por episódio` : ''].filter(Boolean).join(' · ');
  return html`<div class="top-heading">${capa(t, true)}<div class="info"><b class="lucky-name">${t.nome}</b><span class="meta">${badge(t)}${info}</span>${where ? html`<span class="meta lucky-where">${ic('tv', 'ic-s')}<span>${where}</span></span>` : ''}${leaveTxt(t)}
        ${t.generos.length ? html`<span class="gens">${t.generos.map(g => html`<span class="tag">${g}</span>`)}</span>` : ''}${withSide() && t.sinopse ? html`<p class="synopsis">${t.sinopse}</p>` : ''}</div></div>${sin && !withSide() && t.sinopse ? html`<p class="synopsis">${t.sinopse}</p>` : ''}`;
}
export function drawingLotsSheet() {
  const o = S.sorte, a = S.e.ajustes, ts = drawable(), t = ts.find(x => x.id === o.id);
  const bt = (v, name, iconName, on) => html`<button type="button" class="choice${on ? ' on' : ''}" data-a="sorte-tempo" data-v="${v}" aria-pressed="${on}">${ic(iconName, 'ic-s')}${name}</button>`;
  const outside = !t && hasStream() && drawableIn(o).length > 0;  // Há o que ver, mas em nenhum streaming da casa
  const error = o.outro && !!o.txt && !luckIsValid(o.txt), ages = hasAge(), changePlease = ['o tempo', ages && 'a idade', a.quem && 'quem vai ver'].filter(Boolean);
  return { titulo: 'O que ver hoje', icone: 'dices', corpo: html`${t ? luckBlock(t)
    : html`<p class="empty-text">${outside ? 'Nada do Quero ver está nos streamings da casa com essas escolhas.' : 'Nada no Quero ver com essas escolhas.'} Mude ${changePlease.length > 1 ? changePlease.slice(0, -1).join(', ') + ' ou ' + changePlease[changePlease.length - 1] : changePlease[0]}.</p>`}
      ${a.quem && S.e.pessoas.length ? html`<div class="form-field">${lbl('users', 'Quem')}<div class="choices" role="group" aria-label="Quem">${S.e.pessoas.map(p => pickPerson('sorte-quem', p, o.quem.includes(p.id), { 'aria-pressed': o.quem.includes(p.id) }))}</div></div>` : ''}
      <div class="form-field">${lbl('hourglass', 'Tempo')}<div class="choices" role="group" aria-label="Tempo">${bt(0, 'Qualquer', 'clock', !o.outro && !o.min)}${bt(90, 'Até 1h30', 'hourglass', !o.outro && o.min === 90)}${bt(120, 'Até 2h', 'hourglass', !o.outro && o.min === 120)}${bt('outro', 'Outro', 'pencil', o.outro)}</div>${!o.outro ? '' : html`
        <div class="page-sel"><span aria-hidden="true">Até</span><input class="inp" id="lucky-min" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="3" autocomplete="off" enterkeyhint="done" .value=${valorVivo(o.txt)} placeholder="45" aria-label="Até quantos minutos" aria-describedby="lucky-error" aria-invalid=${error ? 'true' : nothing}><span aria-hidden="true">minutos</span></div>
        <p class="status error" id="lucky-error" role="alert" ?hidden=${!error}>De ${LUCK_MIN} a ${LUCK_MAX} minutos.</p>`}</div>${!ages ? '' : html`
      <div class="form-field">${lbl('baby', 'Idade')}<div class="choices" role="group" aria-label="Idade">${[['', 'Todas', ic('layers', 'ic-s')], ...opsAge()].map(([v, n, i]) => html`<button type="button" class="choice${o.ate === v ? ' on' : ''}" data-a="sorte-ate" data-v="${v}" aria-pressed="${o.ate === v}">${i}${n}</button>`)}</div></div>`}${togetherCan().length && ts.length > 1 ? html`
      <div class="form-field">${lbl('users', 'Escolher juntos')}<p class="help-text together-tip">Cada um responde no seu celular. A tela mostra o primeiro que todos querem ver.</p>
        <div class="actions"><button class="btn out" data-a="juntos">${ic('users', 'ic-s')}Escolher juntos</button></div></div>` : ''}`,
    pe: t ? html`<button class="btn out" data-a="abrir-sorteado" data-id="${t.id}">${ic(KIND[t.tipo][1], 'ic-s')}Ver a ficha</button>${ts.length > 1 ? html`<button class="btn pri" data-a="sorte-outro">${ic('dices', 'ic-s')}Sortear outro</button>` : ''}`
      : outside ? html`<button class="btn out" data-a="ir-config" data-v="opcoes">${ic('tv', 'ic-s')}Streamings da casa</button>` : '' };
}
/* Os mesmos títulos do O que ver hoje passam em cada celular, na mesma ordem; o primeiro que todos querem é a resposta (o choose_together.py). A escolha fica
   no servidor: fechar a janela não sai dela, e o cartão do Agora traz de volta. Só para quem tem login: cada um responde no seu */
export const togetherOf = () => (S.e.juntos || {}).agora || null;
export const togetherCan = () => { const p = (S.e.juntos || {}).pode || []; return p.length > 1 && p.includes(S.e.eu) ? p : []; };
const TOGETHER_MAX = 30, togetherMissing = J => J.ids.filter(i => !(i in J.meus) && S.e.titulos.some(t => t.id === i));
const first = i => nameOf(i).split(' ')[0], joinWithAnd = l => (l.length > 1 ? `${l.slice(0, -1).join(', ')} e ${l[l.length - 1]}` : l[0] || '');
// os títulos para esta gente, embaralhados com a mesma chance do sorteio
export function togetherTitles() {
  const ts = drawableIn(Object.assign({}, S.sorte, { quem: S.e.ajustes.quem ? S.jq : [] })).filter(t => !hasStream() || usAtHome(t).length), leaves = [];
  const bag = ts.flatMap(t => t.plataforma || hasWhere(t).length ? [t.id, t.id, t.id] : [t.id]);
  while (bag.length && leaves.length < TOGETHER_MAX) { const [id] = bag.splice(Math.floor(Math.random() * bag.length), 1); if (!leaves.includes(id)) leaves.push(id); }
  return leaves;
}
// byMerged: guarda o que o servidor disse; devolve se mudou
export const byMerged = v => { const before = JSON.stringify(S.e.juntos); S.e.juntos = v; return JSON.stringify(v) !== before; };
// o resultado que esta tela já mostrou não conta mais no número do Agora
const togetherWatched = J => J.id + J.achou.id;
export async function togetherRequest(body) {
  if (S.jIndo) return;
  S.jIndo = true;
  try { S.e.juntos = await api.post('juntos', body); S.jq = null; } catch (err) { toast(err.message); await checkRev().catch(() => {}); }
  S.jIndo = false;
  render();
}
// os outros: «Beto respondeu 5 de 18», «Carla não entrou»
const togetherOthers = J => J.quem.filter(p => p.id !== S.e.eu).map(p => `${first(p.id)}: ${p.n ? `${p.n} de ${J.ids.length}` : 'não começou'}`).join(' · ');
export function togetherSheet() {
  const J = togetherOf(), hdr = { titulo: 'Escolher juntos', icone: 'users' };
  if (!J && !S.jq) return Object.assign(hdr, { corpo: html`<p class="empty-text">A escolha terminou.</p>` });
  if (!J) {
    const n = togetherTitles().length, serve = S.jq.length > 1 && n > 1;
    return Object.assign(hdr, { corpo: html`<div class="form-field">${lbl('users', 'Com quem')}<div class="choices" role="group" aria-label="Com quem">${togetherCan().filter(i => i !== S.e.eu).map(i => pickPerson('juntos-quem', person(i), S.jq.includes(i), { 'aria-pressed': S.jq.includes(i) }))}</div></div>
        <p class="${serve ? 'help-text' : 'empty-text'}">${S.jq.length < 2 ? 'Escolha com quem você vai escolher.' : n > 1 ? `${plural(n, 'título', 'títulos')} do Quero ver, um por vez. ${joinWithAnd(S.jq.filter(i => i !== S.e.eu).map(first))} ${S.jq.length > 2 ? 'recebem' : 'recebe'} um aviso no celular.` : 'Poucos títulos servem a todos. Volte e mude o tempo, a idade ou quem vai ver.'}</p>`,
    pe: html`<button class="btn pri" data-a="juntos-comecar" ?disabled=${!serve}>${ic('play', 'ic-s')}Começar</button>` });
  }
  const A = J.achou, missing = togetherMissing(J), t = S.e.titulos.find(x => x.id === (A ? A.id : missing[0]));
  if (A) {
    stash('odisseia-juntos-visto', JSON.stringify(togetherWatched(J)));
    const follows = A.todos ? J.ids.length > 1 : missing.length || J.quem.some(p => p.n < J.ids.length);
    return Object.assign(hdr, { corpo: html`<p class="together-says" role="status">${ic(t ? 'visto' : 'x', 'ic-s')}<span>${A.todos ? 'Todos querem ver' : t ? `O mais votado: ${A.sims} de ${J.quem.length} ${A.sims > 1 ? 'querem' : 'quer'} ver` : 'Ninguém quis ver nenhum deles'}</span></p>${t ? luckBlock(t, true) : ''}`,
      pe: chunks([follows ? html`<button class="btn out" data-a="juntos-seguir">${ic('refresh', 'ic-s')}Continuar</button>` : '', t ? html`<button class="btn pri" data-a="abrir-sorteado" data-id="${t.id}">${ic(KIND[t.tipo][1], 'ic-s')}Ver a ficha</button>` : '']) });
  }
  const done = J.ids.length - missing.length, back = Object.keys(J.meus).length ? html`<div class="actions"><button class="btn out" data-a="juntos-voltar">${ic('undo-2', 'ic-s')}Mudar a última resposta</button></div>` : '';
  if (!t) {
    return Object.assign(hdr, { corpo: html`<p class="together-says">${ic('hourglass', 'ic-s')}<span>Falta quem não terminou</span></p><p class="meta together-others">${togetherOthers(J)}</p>${back}`,
      pe: html`<button class="btn pri" data-a="juntos-fechar">${ic('visto', 'ic-s')}Ver o mais votado</button>` });
  }
  return Object.assign(hdr, { corpo: html`<p class="together-says">${ic('users', 'ic-s')}<span>${done + 1} de ${J.ids.length}</span><small>${togetherOthers(J)}</small></p>${luckBlock(t, true)}${back}`,
    pe: html`<button class="btn out" data-a="juntos-voto" data-v="nao" data-id="${t.id}">${ic('x', 'ic-s')}Não</button><button class="btn pri" data-a="juntos-voto" data-v="sim" data-id="${t.id}">${ic('check', 'ic-s')}Quero ver</button>` });
}
// no alto do Agora, fora da ordem dos cartões: é de agora, e some quando a escolha acaba
export function togetherCard() {
  const J = togetherOf();
  if (!J) return '';
  const missing = togetherMissing(J).length, t = J.achou && S.e.titulos.find(x => x.id === J.achou.id);
  const says = J.achou ? (t ? `${J.achou.todos ? 'Todos querem ver' : 'O mais votado é'} ${t.nome}.` : 'Ninguém quis ver nenhum deles.')
    : !missing ? 'Você respondeu tudo. Falta quem não terminou.' : Object.keys(J.meus).length ? `${missing > 1 ? 'Faltam' : 'Falta'} ${plural(missing, 'título', 'títulos')} para você.` : J.de === S.e.eu ? 'A sua escolha está aberta.' : `${first(J.de)} chamou você para escolher o que ver.`;
  return card('juntos', 'users', 'Escolher juntos', html`<p class="lead">${says}</p><div class="actions two-cols"><button class="btn out" data-a="juntos-sair">${ic(J.achou ? 'check' : 'x', 'ic-s')}${J.achou ? 'Pronto' : 'Sair'}</button><button class="btn pri" data-a="juntos">${ic('users', 'ic-s')}${J.achou ? 'Ver' : 'Escolher'}</button></div>`);
}
export const togetherRequest1 = () => { const J = togetherOf(); return J && (J.achou ? readJSON('odisseia-juntos-visto', '') !== togetherWatched(J) : togetherMissing(J).length) ? 1 : 0; };
// o aviso do celular (/juntos): o app já aberto pode não saber da escolha
export function openTogether() {
  S.juntosPend = !S.e;
  if (S.e) checkRev().catch(() => {}).then(() => { goTo('agora'); if (togetherOf()) openSheet({ tipo: 'juntos' }); else toast('A escolha terminou.'); });
}
// com a janela aberta, a resposta dos outros chega sozinha
setInterval(() => {
  if (!S.e || !S.folha || S.folha.tipo !== 'juntos' || !togetherOf() || S.jIndo || document.visibilityState !== 'visible') return;
  api.get('juntos').then(v => { if (!S.jIndo && byMerged(v)) render(); }, () => {});
}, 2000);
// O toque na categoria de uma linha (ou no Sem categoria) abre só a escolha dela; escolhida, a janela fecha
export function catTitleSheet(t) {
  return { titulo: t.nome, icone: 'tag', corpo: categoryField(t) };
}
