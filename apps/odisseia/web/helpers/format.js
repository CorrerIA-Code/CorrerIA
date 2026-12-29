/* Escrever dinheiro, datas, nomes e plurais. */
import { ic } from "../components/icons.js";
import { NOMES, S, ehTV, lerJSON } from "../core/state.js";
import { estiloCor } from "../core/theme.js";
import { attrs, html } from "../shared/lit.js";
import { PALETA } from "../shared/palette.js";

/* ---------- datas e textos */
export const hojeISO = () => (S.e && S.e.hoje) || new Date().toISOString().slice(0, 10);
export function dia(iso) {
  if (!iso) return '';
  const d = new Date(iso + 'T12:00:00'), h = new Date(hojeISO() + 'T12:00:00'), n = Math.round((d - h) / 864e5);
  if (n === 0) return 'hoje';
  if (n === 1) return 'amanhã';
  if (n === -1) return 'ontem';
  return d.toLocaleDateString('pt-BR', { weekday: 'short', day: '2-digit', month: '2-digit' }).replace('.', '');
}
export const ep = (t, e) => `T${t} E${e}`;
export const saiEm = iso => /^(hoje|amanhã)$/.test(dia(iso)) ? dia(iso) : 'em ' + new Date(iso + 'T12:00:00').toLocaleDateString('pt-BR');
export const duracao = m => m ? (m >= 60 ? `${Math.floor(m / 60)}h${m % 60 ? ' ' + String(m % 60).padStart(2, '0') : ''}` : `${m} min`) : '';
/* O tempo médio para terminar um jogo, do IGDB, em minutos: h, só a história; n, com extras; c, com tudo. Na capa e no Ordenar por, o da história
   (sem ele, o que houver) */
export const tempoJogo = t => { const v = t.tempo || {}; return v.h || v.n || v.c || 0; };
export const tempoTxt = (m, curto) => { const n = Math.round(m / 60); return m < 60 ? `${m} min` : curto ? `${n} h` : plural(n, 'hora', 'horas'); };
export const semAcento = s => String(s || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase();
// As palavras em qualquer ordem («chave casa» acha «Chave da casa»), como nos outros apps; txt e q já sem acento nem maiúscula
export const temTudo = (txt, q) => q.split(/\s+/).every(p => txt.includes(p));
export const nomeTem = (t, q) => temTudo(semAcento(t.nome), q) || temTudo(semAcento(t.original), q);
export const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
export const juntos = (xs, e = 'e') => xs.length > 1 ? `${xs.slice(0, -1).join(', ')} ${e} ${xs[xs.length - 1]}` : xs[0] || '';
export const pessoa = id => S.e.pessoas.find(p => p.id === id);
export const inicial = id => { const p = pessoa(id); return (p ? p.nome : id.replace('person.', '')).trim().charAt(0).toUpperCase(); };
/** Copia um texto. No endereço sem https, o navegador não dá o clipboard: aí vai pelo campo escondido. */
export async function copiar(t) {
  if (navigator.clipboard && window.isSecureContext) { try { await navigator.clipboard.writeText(t); return; } catch { /* sem a permissão: do outro jeito */ } }
  const c = Object.assign(document.createElement('textarea'), { value: t, readOnly: true, className: 'sr-only' }), antes = document.activeElement;
  document.body.append(c);
  c.select();
  const foi = document.execCommand('copy');
  c.remove();
  if (antes && antes.focus) antes.focus({ preventScroll: true });
  if (!foi) throw new Error('sem copiar');
}

// O que sai, com as contas do title_rules.py: o episódio (no dia, o TMDB já pode contar o de hoje como o último que saiu), a estreia do filme e o
// lançamento do jogo que a casa quer
export const epDe = t => t.ultimo && t.ultimo.data === hojeISO() ? t.ultimo : t.proximo;
export function sai(t) {
  const d = t.tipo === 'serie' ? (epDe(t) || {}).data : t.tipo !== 'livro' && t.situacao === 'quero' ? t.data : '';
  return d && d >= hojeISO() ? d : '';
}
export const queSaem = ts => ts.filter(sai).sort((a, b) => sai(a).localeCompare(sai(b)) || a.nome.localeCompare(b.nome, 'pt-BR'));
// as mesmas contas do title_rules.py (o servidor confere de novo)
function episodiosAte(t, temp, e) {
  let n = 0;
  for (const s of t.temporadas) { if (s.n < temp) n += s.episodios; else if (s.n === temp) n += Math.min(e, s.episodios); }
  return n;
}
/* CadaUm: as pessoas de Quem com o Cada um no seu ligado; parou: onde uma delas parou (sem dizer qual, a que está na tela). Sem ele, ou fora de
   Quem, o da casa: o de quem está mais à frente */
export const cadaUm = t => t.cada && t.quem.length > 1 && S.e.ajustes.quem ? t.quem : [];
export const parou = (t, p = S.e.eu) => cadaUm(t).includes(p) ? t.cada[p] || { temp: 0, ep: 0 } : t;
export function faltam(t, p) {
  if (t.tipo !== 'serie' || !t.ultimo) return null;
  const x = parou(t, p);
  return Math.max(0, episodiosAte(t, t.ultimo.temp, t.ultimo.ep) - (x.temp ? episodiosAte(t, x.temp, x.ep) : 0));
}
function seguinte(t, p) {
  const ts = t.temporadas, x = parou(t, p);  // o servidor sempre manda a lista (title_rules.py)
  if (!ts.length) return null;
  if (!x.temp) return [ts[0].n, 1];
  const i = ts.findIndex(s => s.n === x.temp);
  if (i >= 0) return x.ep < ts[i].episodios ? [ts[i].n, x.ep + 1] : (ts[i + 1] ? [ts[i + 1].n, 1] : null);
  const d = ts.find(s => s.n > x.temp);
  return d ? [d.n, 1] : null;
}
const ateEp = (s, e) => s[0] < e.temp || (s[0] === e.temp && s[1] <= e.ep);
// o próximo com a data de hoje (ou de antes) também já saiu (o laço lê o TMDB de novo em até 20 horas)
const jaSaiu = (t, s) => (!!t.proximo && (t.proximo.data || '9') <= hojeISO() && ateEp(s, t.proximo)) || !t.ultimo || ateEp(s, t.ultimo);
// os tipos que a casa controla (Opções › O que controlar)
export const ligados = () => Object.keys(NOMES).filter(k => S.e.ajustes.tipos[k]);
// a fonte do tipo tem a conta posta (o TMDB nos filmes e nas séries, o IGDB nos jogos)? sem tipo: alguma dos ligados
export function temFonte(tipo) {
  const tv = S.e.tmdb.chave, jg = S.e.igdb.chave, l = ligados();
  if (tipo === 'livro') return true;  // os livros vêm da Open Library, sem conta
  if (tipo === 'jogo') return jg;
  if (tipo) return tv;
  return (tv && l.some(ehTV)) || (jg && l.includes('jogo')) || l.includes('livro');
}
// «Nome do filme, da série ou do jogo», com os tipos ligados (ou o escolhido)
function oQue(tipo) {
  const n = { filme: 'do filme', serie: 'da série', jogo: 'do jogo', livro: 'do livro' }, l = (tipo ? [tipo] : ligados()).map(k => n[k]);
  if (l.length === 1 && l[0] === n.livro) return 'Nome do livro, autor ou ISBN';
  return 'Nome ' + (l.length > 1 ? l.slice(0, -1).join(', ') + ' ou ' + l[l.length - 1] : l[0]);
}
// Dentro do campo, só «Procurar»; o que ele acha vai no nome para o leitor de tela («Procurar pelo nome do filme…»)
export const procurarPor = tipo => 'Procurar pelo ' + oQue(tipo).charAt(0).toLowerCase() + oQue(tipo).slice(1);
// com o Cada um no seu, quem não está em Quem não tem o seu episódio para marcar
export const podeProximo = (t, p = S.e.eu) => { const s = t.tipo === 'serie' && (!cadaUm(t).length || cadaUm(t).includes(p)) && seguinte(t, p); return s && jaSaiu(t, s) ? s : null; };

/* ---------- pedaços da tela */
export const fechadas = () => new Set(lerJSON('odisseia-fechadas', []));
// toda seção (cartão) contrai e expande num toque no cabeçalho; o aparelho lembra as fechadas: no Relatório (semDobra), o cartão sem a seta e o
// título não fecha, como no CorrerIA; Também no Sobre, como nos outros
export let semDobra = false;
export const semFechar = tela => { semDobra = true; try { return tela(); } finally { semDobra = false; } };
// A bolinha de cada pessoa na cor dela (a ordem da casa; a mesma do placar dos Gráficos)
const COR_PESSOA = ['azul', 'rosa', 'verde', 'laranja', 'lilas', 'turquesa', 'ouro', 'coral', 'menta', 'indigo', 'vermelho'];
// A cor da CronologIA (p.cor, achada pelo nome no servidor) ou, sem ela, a da ordem da casa entre as que ninguém de lá tem
export const corPessoa = id => {
  const P = S.e.pessoas, tem = x => PALETA.some(c => c.id === x.cor), p = P.find(x => x.id === id);
  if (p && tem(p)) return p.cor;
  const usadas = new Set(P.filter(tem).map(x => x.cor)), L = COR_PESSOA.filter(c => !usadas.has(c));
  return L[Math.max(0, P.filter(x => !tem(x)).findIndex(x => x.id === id)) % L.length];
};
// o botão de uma pessoa (Quem, Quem recebe, Alterar vários): com a cor da CronologIA, como o da categoria (o pontinho na cor e, marcado, o fundo
// clarinho nessa cor, .escolha.cor.on); sem ela, neutro como antes; o tema não muda
export const corCron = id => { const p = S.e.pessoas.find(x => x.id === id); return p && PALETA.some(c => c.id === p.cor) ? p.cor : ''; };
export const pickPessoa = (a, p, on, extra = null, fim = '') => corCron(p.id)
  ? html`<button class="escolha cor${on ? ' on' : ''}" style="${estiloCor(corCron(p.id))}" data-a="${a}" data-v="${p.id}" ${attrs(extra)}><span class="dot"></span>${p.nome.split(' ')[0]}${fim}</button>`
  : html`<button class="escolha${on ? ' on' : ''}" data-a="${a}" data-v="${p.id}" ${attrs(extra)}>${ic(on ? 'check' : 'user', 'ic-s')}${p.nome.split(' ')[0]}${fim}</button>`;
