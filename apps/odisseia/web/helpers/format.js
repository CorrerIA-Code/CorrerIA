/* Escrever dinheiro, datas, nomes e plurais. */
import { ic } from "../components/icons.js";
import { NAMES, S, isTV, readJSON } from "../core/state.js";
import { colorStyle } from "../core/theme.js";
import { attrs, html } from "../shared/lit.js";
import { PALETTE } from "../shared/palette.js";

/* ---------- datas e textos */
export const todayISO = () => (S.e && S.e.hoje) || new Date().toISOString().slice(0, 10);
export function day(iso) {
  if (!iso) return '';
  const d = new Date(iso + 'T12:00:00'), h = new Date(todayISO() + 'T12:00:00'), n = Math.round((d - h) / 864e5);
  if (n === 0) return 'hoje';
  if (n === 1) return 'amanhã';
  if (n === -1) return 'ontem';
  return d.toLocaleDateString('pt-BR', { weekday: 'short', day: '2-digit', month: '2-digit' }).replace('.', '');
}
export const ep = (t, e) => `T${t} E${e}`;
export const leavesIn = iso => /^(hoje|amanhã)$/.test(day(iso)) ? day(iso) : 'em ' + new Date(iso + 'T12:00:00').toLocaleDateString('pt-BR');
export const durationLen = m => m ? (m >= 60 ? `${Math.floor(m / 60)}h${m % 60 ? ' ' + String(m % 60).padStart(2, '0') : ''}` : `${m} min`) : '';
/* O tempo médio para terminar um jogo, do IGDB, em minutos: h, só a história; n, com extras; c, com tudo. Na capa e no Ordenar por, o da história
   (sem ele, o que houver) */
export const playTime = t => { const v = t.tempo || {}; return v.h || v.n || v.c || 0; };
export const timeTxt = (m, short) => { const n = Math.round(m / 60); return m < 60 ? `${m} min` : short ? `${n} h` : plural(n, 'hora', 'horas'); };
export const noAccent = s => String(s || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase();
// As palavras em qualquer ordem («chave casa» acha «Chave da casa»), como nos outros apps; txt e q já sem acento nem maiúscula
export const hasAll = (txt, q) => q.split(/\s+/).every(p => txt.includes(p));
export const hasName = (t, q) => hasAll(noAccent(t.nome), q) || hasAll(noAccent(t.original), q);
export const plural = (n, one, several) => `${n} ${n === 1 ? one : several}`;
export const togetherList = (xs, e = 'e') => xs.length > 1 ? `${xs.slice(0, -1).join(', ')} ${e} ${xs[xs.length - 1]}` : xs[0] || '';
export const person = id => S.e.pessoas.find(p => p.id === id);
export const initial = id => { const p = person(id); return (p ? p.nome : id.replace('person.', '')).trim().charAt(0).toUpperCase(); };
/** Copia um texto. No endereço sem https, o navegador não dá o clipboard: aí vai pelo campo escondido. */
export async function copy(t) {
  if (navigator.clipboard && window.isSecureContext) { try { await navigator.clipboard.writeText(t); return; } catch { /* sem a permissão: do outro jeito */ } }
  const c = Object.assign(document.createElement('textarea'), { value: t, readOnly: true, className: 'sr-only' }), before = document.activeElement;
  document.body.append(c);
  c.select();
  const wasDone = document.execCommand('copy');
  c.remove();
  if (before && before.focus) before.focus({ preventScroll: true });
  if (!wasDone) throw new Error('sem copiar');
}

// O que sai, com as contas do title_rules.py: o episódio (no dia, o TMDB já pode contar o de hoje como o último que saiu), a estreia do filme e o
// lançamento do jogo que a casa quer
export const epOf = t => t.ultimo && t.ultimo.data === todayISO() ? t.ultimo : t.proximo;
export function leaves(t) {
  const d = t.tipo === 'serie' ? (epOf(t) || {}).data : t.tipo !== 'livro' && t.situacao === 'quero' ? t.data : '';
  return d && d >= todayISO() ? d : '';
}
export const thatGoOut = ts => ts.filter(leaves).sort((a, b) => leaves(a).localeCompare(leaves(b)) || a.nome.localeCompare(b.nome, 'pt-BR'));
// as mesmas contas do title_rules.py (o servidor confere de novo)
function episodesUpTo(t, temp, e) {
  let n = 0;
  for (const s of t.temporadas) { if (s.n < temp) n += s.episodios; else if (s.n === temp) n += Math.min(e, s.episodios); }
  return n;
}
/* CadaUm: as pessoas de Quem com o Cada um no seu ligado; parou: onde uma delas parou (sem dizer qual, a que está na tela). Sem ele, ou fora de
   Quem, o da casa: o de quem está mais à frente */
export const eachOne = t => t.cada && t.quem.length > 1 && S.e.ajustes.quem ? t.quem : [];
export const hasStopped = (t, p = S.e.eu) => eachOne(t).includes(p) ? t.cada[p] || { temp: 0, ep: 0 } : t;
export function stillMissing(t, p) {
  if (t.tipo !== 'serie' || !t.ultimo) return null;
  const x = hasStopped(t, p);
  return Math.max(0, episodesUpTo(t, t.ultimo.temp, t.ultimo.ep) - (x.temp ? episodesUpTo(t, x.temp, x.ep) : 0));
}
function following(t, p) {
  const ts = t.temporadas, x = hasStopped(t, p);  // o servidor sempre manda a lista (title_rules.py)
  if (!ts.length) return null;
  if (!x.temp) return [ts[0].n, 1];
  const i = ts.findIndex(s => s.n === x.temp);
  if (i >= 0) return x.ep < ts[i].episodios ? [ts[i].n, x.ep + 1] : (ts[i + 1] ? [ts[i + 1].n, 1] : null);
  const d = ts.find(s => s.n > x.temp);
  return d ? [d.n, 1] : null;
}
const untilEp = (s, e) => s[0] < e.temp || (s[0] === e.temp && s[1] <= e.ep);
// o próximo com a data de hoje (ou de antes) também já saiu (o laço lê o TMDB de novo em até 20 horas)
const alreadyLeft = (t, s) => (!!t.proximo && (t.proximo.data || '9') <= todayISO() && untilEp(s, t.proximo)) || !t.ultimo || untilEp(s, t.ultimo);
// os tipos que a casa controla (Opções › O que controlar)
export const enabled = () => Object.keys(NAMES).filter(k => S.e.ajustes.tipos[k]);
/** Só os tipos ligados, numa frase, na ordem dada: kindsOn({ filme: 'os filmes', serie: 'as séries' }). */
export const kindsOn = words => togetherList(Object.keys(words).filter(k => S.e.ajustes.tipos[k]).map(k => words[k]));
// a fonte do tipo tem a conta posta (o TMDB nos filmes e nas séries, o IGDB nos jogos)? sem tipo: alguma dos ligados
export function hasSource(kind) {
  const tv = S.e.tmdb.chave, jg = S.e.igdb.chave, l = enabled();
  if (kind === 'livro') return true;  // os livros vêm da Open Library, sem conta
  if (kind === 'jogo') return jg;
  if (kind) return tv;
  return (tv && l.some(isTV)) || (jg && l.includes('jogo')) || l.includes('livro');
}
// «do filme, da série ou do jogo», com os tipos ligados
const OF_KIND = { filme: 'do filme', serie: 'da série', jogo: 'do jogo', livro: 'do livro' };
export const ofKinds = (kinds = enabled()) => togetherList(kinds.map(k => OF_KIND[k]), 'ou');
// «Nome do filme, da série ou do jogo», com os tipos ligados (ou o escolhido)
function whatItIs(kind) {
  const l = kind ? [kind] : enabled();
  return l.length === 1 && l[0] === 'livro' ? 'Nome do livro, autor ou ISBN' : 'Nome ' + ofKinds(l);
}
// Dentro do campo, só «Procurar»; o que ele acha vai no nome para o leitor de tela («Procurar pelo nome do filme…»)
export const searchFor = kind => 'Procurar pelo ' + whatItIs(kind).charAt(0).toLowerCase() + whatItIs(kind).slice(1);
// com o Cada um no seu, quem não está em Quem não tem o seu episódio para marcar
export const canNext = (t, p = S.e.eu) => { const s = t.tipo === 'serie' && (!eachOne(t).length || eachOne(t).includes(p)) && following(t, p); return s && alreadyLeft(t, s) ? s : null; };

/* ---------- pedaços da tela */
export const closedList = () => new Set(readJSON('odisseia-fechadas', []));
// toda seção (cartão) contrai e expande num toque no cabeçalho; o aparelho lembra as fechadas: no Relatório (semDobra), o cartão sem a seta e o
// título não fecha, como no CorrerIA; Também no Sobre, como nos outros
export let noFold = false;
export const noClose = screen => { noFold = true; try { return screen(); } finally { noFold = false; } };
// A bolinha de cada pessoa na cor dela (a ordem da casa; a mesma do placar dos Gráficos)
const PERSON_COLOR = ['azul', 'rosa', 'verde', 'laranja', 'lilas', 'turquesa', 'ouro', 'coral', 'menta', 'indigo', 'vermelho'];
// A cor da CronologIA (p.cor, achada pelo nome no servidor) ou, sem ela, a da ordem da casa entre as que ninguém de lá tem
export const personColor = id => {
  const P = S.e.pessoas, has = x => PALETTE.some(c => c.id === x.cor), p = P.find(x => x.id === id);
  if (p && has(p)) return p.cor;
  const used = new Set(P.filter(has).map(x => x.cor)), L = PERSON_COLOR.filter(c => !used.has(c));
  return L[Math.max(0, P.filter(x => !has(x)).findIndex(x => x.id === id)) % L.length];
};
// o botão de uma pessoa (Quem, Quem recebe, Alterar vários): com a cor da CronologIA, como o da categoria (o pontinho na cor e, marcado, o fundo
// clarinho nessa cor, .choice.color.on); sem ela, neutro como antes; o tema não muda
export const cronColor = id => { const p = S.e.pessoas.find(x => x.id === id); return p && PALETTE.some(c => c.id === p.cor) ? p.cor : ''; };
export const pickPerson = (a, p, on, extra = null, end = '') => cronColor(p.id)
  ? html`<button class="choice color${on ? ' on' : ''}" style="${colorStyle(cronColor(p.id))}" data-a="${a}" data-v="${p.id}" ${attrs(extra)}><span class="dot"></span>${p.nome.split(' ')[0]}${end}</button>`
  : html`<button class="choice${on ? ' on' : ''}" data-a="${a}" data-v="${p.id}" ${attrs(extra)}>${ic(on ? 'check' : 'user', 'ic-s')}${p.nome.split(' ')[0]}${end}</button>`;
