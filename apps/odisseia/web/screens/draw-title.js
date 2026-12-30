/* O Sortear e o Juntos. */
import { ateIdade, capa, card, lbl, opsIdade, selo, temIdade } from "../components/header.js";
import { comLado, guardar, ic } from "../components/icons.js";
import { nomeDe, saiTxt, vaiSair } from "../components/title-row.js";
import { conferirRev } from "../core/changes.js";
import { abrirFolha, ir } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S, TIPO, api, ehTV, lerJSON } from "../core/state.js";
import { pickCat } from "../core/theme.js";
import { duracao, hojeISO, pessoa, pickPessoa, plural } from "../helpers/format.js";
import { html, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { quieto } from "./home.js";
import { nosDaCasa, temStream } from "./search.js";

// Sem categoria e as da casa. Sem o Nova; a categoria nasce em Mais › Categorias, e sem nenhuma o campo não aparece
export function campoCategoria(t) {
  const cats = S.e.categorias[t.tipo] || [], semC = !cats.some(c => c.id === t.categoria);
  return !cats.length ? '' : html`<div class="campo">${lbl('tag', 'Categoria')}<div class="escolhas"><button class="escolha${semC ? ' on' : ''}" data-a="cat" data-v="">${ic('x', 'ic-s')}Sem categoria</button>${cats.map(c => pickCat('cat', c, t.categoria === c.id))}</div></div>`;
}
/* O que ver hoje, no Quero ver do Agora: sorteia um filme ou uma série que ninguém começou e que já estreou, para quem vai ver (de início, quem está
   em casa) e o tempo que há. O que está numa assinatura ou de graça tem o triplo da chance */
export const estreou = t => t.tipo === 'filme' ? !(t.data > hojeISO()) : !!t.ultimo || !(t.proximo && t.proximo.data > hojeISO());
const epMin = t => (t.ultimo || {}).min || (t.proximo || {}).min || 0;
export const temOnde = t => [...((t.onde || {}).assinatura || []), ...((t.onde || {}).gratis || [])];
const cabe = (t, min) => !min || (t.tipo === 'filme' ? t.duracao > 0 && t.duracao <= min : (epMin(t) || 60) <= min);
export const SORTE_MIN = 10, SORTE_MAX = 600, sorteVale = x => +x >= SORTE_MIN && +x <= SORTE_MAX;
export function sorteaveis() {
  return sorteaveisEm(S.sorte).filter(t => !temStream() || nosDaCasa(t).length);
}
const sorteaveisEm = ({ quem, min, ate }) => S.e.titulos.filter(t => ehTV(t.tipo) && quieto(t) && estreou(t) && cabe(t, min) && (!ate || ateIdade(t, ate)) && (!t.quem.length || quem.every(p => t.quem.includes(p))));
export function sortear() {
  const o = S.sorte, ts = sorteaveis();
  if (ts.every(t => o.ja.includes(t.id))) o.ja = ts.length > 1 ? [o.id] : [];  // já passaram todos: começa de novo, sem repetir o da tela
  // O que sai do streaming nesta semana vem antes dos outros
  const livres = ts.filter(t => !o.ja.includes(t.id)), corre = livres.filter(t => (vaiSair(t) || { n: 99 }).n <= 7);
  const bilhetes = (corre.length ? corre : livres).flatMap(t => t.plataforma || temOnde(t).length ? [t, t, t] : [t]);
  o.id = bilhetes.length ? bilhetes[Math.floor(Math.random() * bilhetes.length)].id : '';
  if (o.id) o.ja.push(o.id);
}
// mudou o tempo ou quem vai ver: o da tela fica, se ainda serve
export const sorteMudou = () => { if (!sorteaveis().some(t => t.id === S.sorte.id)) sortear(); render(); };
// o título na janela: a capa, o nome, quanto dura e onde está (sin: a sinopse também no celular)
function blocoSorte(t, sin) {
  const aluga = !temOnde(t).length && ((t.onde || {}).alugar || []).length ? 'Para alugar: ' + t.onde.alugar.join(', ') : '', nos = temStream() ? nosDaCasa(t) : [];
  const onde = nos.length ? (nos.includes(t.plataforma) ? t.plataforma : nos.join(', ')) : t.plataforma || temOnde(t).join(', ') || aluga;
  const info = [t.ano, TIPO[t.tipo][0], t.tipo === 'filme' ? duracao(t.duracao) : epMin(t) ? `${duracao(epMin(t))} por episódio` : ''].filter(Boolean).join(' · ');
  return html`<div class="topo-tit">${capa(t, true)}<div class="info"><b class="sorte-nome">${t.nome}</b><span class="meta">${selo(t)}${info}</span>${onde ? html`<span class="meta sorte-onde">${ic('tv', 'ic-s')}<span>${onde}</span></span>` : ''}${saiTxt(t)}
        ${t.generos.length ? html`<span class="gens">${t.generos.map(g => html`<span class="tag">${g}</span>`)}</span>` : ''}${comLado() && t.sinopse ? html`<p class="sinopse">${t.sinopse}</p>` : ''}</div></div>${sin && !comLado() && t.sinopse ? html`<p class="sinopse">${t.sinopse}</p>` : ''}`;
}
export function folhaSorteio() {
  const o = S.sorte, a = S.e.ajustes, ts = sorteaveis(), t = ts.find(x => x.id === o.id);
  const bt = (v, nome, icone, on) => html`<button type="button" class="escolha${on ? ' on' : ''}" data-a="sorte-tempo" data-v="${v}" aria-pressed="${on}">${ic(icone, 'ic-s')}${nome}</button>`;
  const fora = !t && temStream() && sorteaveisEm(o).length > 0;  // Há o que ver, mas em nenhum streaming da casa
  const erro = o.outro && !!o.txt && !sorteVale(o.txt), idades = temIdade(), mude = ['o tempo', idades && 'a idade', a.quem && 'quem vai ver'].filter(Boolean);
  return { titulo: 'O que ver hoje', icone: 'dices', corpo: html`${t ? blocoSorte(t)
    : html`<p class="vazio">${fora ? 'Nada do Quero ver está nos streamings da casa com essas escolhas.' : 'Nada no Quero ver com essas escolhas.'} Mude ${mude.length > 1 ? mude.slice(0, -1).join(', ') + ' ou ' + mude[mude.length - 1] : mude[0]}.</p>`}
      ${a.quem && S.e.pessoas.length ? html`<div class="campo">${lbl('users', 'Quem')}<div class="escolhas" role="group" aria-label="Quem">${S.e.pessoas.map(p => pickPessoa('sorte-quem', p, o.quem.includes(p.id), { 'aria-pressed': o.quem.includes(p.id) }))}</div></div>` : ''}
      <div class="campo">${lbl('hourglass', 'Tempo')}<div class="escolhas" role="group" aria-label="Tempo">${bt(0, 'Qualquer', 'clock', !o.outro && !o.min)}${bt(90, 'Até 1h30', 'hourglass', !o.outro && o.min === 90)}${bt(120, 'Até 2h', 'hourglass', !o.outro && o.min === 120)}${bt('outro', 'Outro', 'pencil', o.outro)}</div>${!o.outro ? '' : html`
        <div class="pag-sel"><span aria-hidden="true">Até</span><input class="inp" id="sorte-min" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="3" autocomplete="off" enterkeyhint="done" .value=${valorVivo(o.txt)} placeholder="45" aria-label="Até quantos minutos" aria-describedby="sorte-erro" aria-invalid=${erro ? 'true' : nothing}><span aria-hidden="true">minutos</span></div>
        <p class="status erro" id="sorte-erro" role="alert" ?hidden=${!erro}>De ${SORTE_MIN} a ${SORTE_MAX} minutos.</p>`}</div>${!idades ? '' : html`
      <div class="campo">${lbl('baby', 'Idade')}<div class="escolhas" role="group" aria-label="Idade">${[['', 'Todas', ic('layers', 'ic-s')], ...opsIdade()].map(([v, n, i]) => html`<button type="button" class="escolha${o.ate === v ? ' on' : ''}" data-a="sorte-ate" data-v="${v}" aria-pressed="${o.ate === v}">${i}${n}</button>`)}</div></div>`}${juntosPodem().length && ts.length > 1 ? html`
      <div class="campo">${lbl('users', 'Escolher juntos')}<p class="ajuda juntos-dica">Cada um responde no seu celular. A tela mostra o primeiro que todos querem ver.</p>
        <div class="acoes"><button class="btn out" data-a="juntos">${ic('users', 'ic-s')}Escolher juntos</button></div></div>` : ''}`,
    pe: t ? html`<button class="btn out" data-a="abrir-sorteado" data-id="${t.id}">${ic(TIPO[t.tipo][1], 'ic-s')}Ver a ficha</button>${ts.length > 1 ? html`<button class="btn pri" data-a="sorte-outro">${ic('dices', 'ic-s')}Sortear outro</button>` : ''}`
      : fora ? html`<button class="btn out" data-a="ir-config" data-v="opcoes">${ic('tv', 'ic-s')}Streamings da casa</button>` : '' };
}
/* Os mesmos títulos do O que ver hoje passam em cada celular, na mesma ordem; o primeiro que todos querem é a resposta (o choose_together.py). A escolha fica
   no servidor: fechar a janela não sai dela, e o cartão do Agora traz de volta. Só para quem tem login: cada um responde no seu */
export const juntosDe = () => (S.e.juntos || {}).agora || null;
export const juntosPodem = () => { const p = (S.e.juntos || {}).pode || []; return p.length > 1 && p.includes(S.e.eu) ? p : []; };
const JUNTOS_MAX = 30, juntosFalta = J => J.ids.filter(i => !(i in J.meus) && S.e.titulos.some(t => t.id === i));
const primeiro = i => nomeDe(i).split(' ')[0], juntaE = l => (l.length > 1 ? `${l.slice(0, -1).join(', ')} e ${l[l.length - 1]}` : l[0] || '');
// os títulos para esta gente, embaralhados com a mesma chance do sorteio
export function juntosTitulos() {
  const ts = sorteaveisEm(Object.assign({}, S.sorte, { quem: S.e.ajustes.quem ? S.jq : [] })).filter(t => !temStream() || nosDaCasa(t).length), sai = [];
  const saco = ts.flatMap(t => t.plataforma || temOnde(t).length ? [t.id, t.id, t.id] : [t.id]);
  while (saco.length && sai.length < JUNTOS_MAX) { const [id] = saco.splice(Math.floor(Math.random() * saco.length), 1); if (!sai.includes(id)) sai.push(id); }
  return sai;
}
// porJuntos: guarda o que o servidor disse; devolve se mudou
export const porJuntos = v => { const antes = JSON.stringify(S.e.juntos); S.e.juntos = v; return JSON.stringify(v) !== antes; };
// o resultado que esta tela já mostrou não conta mais no número do Agora
const juntosVisto = J => J.id + J.achou.id;
export async function juntosPede(corpo) {
  if (S.jIndo) return;
  S.jIndo = true;
  try { S.e.juntos = await api.post('juntos', corpo); S.jq = null; } catch (err) { toast(err.message); await conferirRev().catch(() => {}); }
  S.jIndo = false;
  render();
}
// os outros: «Beto respondeu 5 de 18», «Carla não entrou»
const juntosOutros = J => J.quem.filter(p => p.id !== S.e.eu).map(p => `${primeiro(p.id)}: ${p.n ? `${p.n} de ${J.ids.length}` : 'não começou'}`).join(' · ');
export function folhaJuntos() {
  const J = juntosDe(), cab = { titulo: 'Escolher juntos', icone: 'users' };
  if (!J && !S.jq) return Object.assign(cab, { corpo: html`<p class="vazio">A escolha terminou.</p>` });
  if (!J) {
    const n = juntosTitulos().length, serve = S.jq.length > 1 && n > 1;
    return Object.assign(cab, { corpo: html`<div class="campo">${lbl('users', 'Com quem')}<div class="escolhas" role="group" aria-label="Com quem">${juntosPodem().filter(i => i !== S.e.eu).map(i => pickPessoa('juntos-quem', pessoa(i), S.jq.includes(i), { 'aria-pressed': S.jq.includes(i) }))}</div></div>
        <p class="${serve ? 'ajuda' : 'vazio'}">${S.jq.length < 2 ? 'Escolha com quem você vai escolher.' : n > 1 ? `${plural(n, 'título', 'títulos')} do Quero ver, um por vez. ${juntaE(S.jq.filter(i => i !== S.e.eu).map(primeiro))} ${S.jq.length > 2 ? 'recebem' : 'recebe'} um aviso no celular.` : 'Poucos títulos servem a todos. Volte e mude o tempo, a idade ou quem vai ver.'}</p>`,
    pe: html`<button class="btn pri" data-a="juntos-comecar" ?disabled=${!serve}>${ic('play', 'ic-s')}Começar</button>` });
  }
  const A = J.achou, falta = juntosFalta(J), t = S.e.titulos.find(x => x.id === (A ? A.id : falta[0]));
  if (A) {
    guardar('odisseia-juntos-visto', JSON.stringify(juntosVisto(J)));
    const segue = A.todos ? J.ids.length > 1 : falta.length || J.quem.some(p => p.n < J.ids.length);
    return Object.assign(cab, { corpo: html`<p class="juntos-diz" role="status">${ic(t ? 'visto' : 'x', 'ic-s')}<span>${A.todos ? 'Todos querem ver' : t ? `O mais votado: ${A.sims} de ${J.quem.length} ${A.sims > 1 ? 'querem' : 'quer'} ver` : 'Ninguém quis ver nenhum deles'}</span></p>${t ? blocoSorte(t, true) : ''}`,
      pe: pedacos([segue ? html`<button class="btn out" data-a="juntos-seguir">${ic('refresh', 'ic-s')}Continuar</button>` : '', t ? html`<button class="btn pri" data-a="abrir-sorteado" data-id="${t.id}">${ic(TIPO[t.tipo][1], 'ic-s')}Ver a ficha</button>` : '']) });
  }
  const feitos = J.ids.length - falta.length, volta = Object.keys(J.meus).length ? html`<div class="acoes"><button class="btn out" data-a="juntos-voltar">${ic('undo-2', 'ic-s')}Mudar a última resposta</button></div>` : '';
  if (!t) {
    return Object.assign(cab, { corpo: html`<p class="juntos-diz">${ic('hourglass', 'ic-s')}<span>Falta quem não terminou</span></p><p class="meta juntos-outros">${juntosOutros(J)}</p>${volta}`,
      pe: html`<button class="btn pri" data-a="juntos-fechar">${ic('visto', 'ic-s')}Ver o mais votado</button>` });
  }
  return Object.assign(cab, { corpo: html`<p class="juntos-diz">${ic('users', 'ic-s')}<span>${feitos + 1} de ${J.ids.length}</span><small>${juntosOutros(J)}</small></p>${blocoSorte(t, true)}${volta}`,
    pe: html`<button class="btn out" data-a="juntos-voto" data-v="nao" data-id="${t.id}">${ic('x', 'ic-s')}Não</button><button class="btn pri" data-a="juntos-voto" data-v="sim" data-id="${t.id}">${ic('check', 'ic-s')}Quero ver</button>` });
}
// no alto do Agora, fora da ordem dos cartões: é de agora, e some quando a escolha acaba
export function cardJuntos() {
  const J = juntosDe();
  if (!J) return '';
  const falta = juntosFalta(J).length, t = J.achou && S.e.titulos.find(x => x.id === J.achou.id);
  const diz = J.achou ? (t ? `${J.achou.todos ? 'Todos querem ver' : 'O mais votado é'} ${t.nome}.` : 'Ninguém quis ver nenhum deles.')
    : !falta ? 'Você respondeu tudo. Falta quem não terminou.' : Object.keys(J.meus).length ? `${falta > 1 ? 'Faltam' : 'Falta'} ${plural(falta, 'título', 'títulos')} para você.` : J.de === S.e.eu ? 'A sua escolha está aberta.' : `${primeiro(J.de)} chamou você para escolher o que ver.`;
  return card('juntos', 'users', 'Escolher juntos', html`<p class="lead">${diz}</p><div class="acoes dois"><button class="btn out" data-a="juntos-sair">${ic(J.achou ? 'check' : 'x', 'ic-s')}${J.achou ? 'Pronto' : 'Sair'}</button><button class="btn pri" data-a="juntos">${ic('users', 'ic-s')}${J.achou ? 'Ver' : 'Escolher'}</button></div>`);
}
export const juntosPede1 = () => { const J = juntosDe(); return J && (J.achou ? lerJSON('odisseia-juntos-visto', '') !== juntosVisto(J) : juntosFalta(J).length) ? 1 : 0; };
// o aviso do celular (/juntos): o app já aberto pode não saber da escolha
export function abrirJuntos() {
  S.juntosPend = !S.e;
  if (S.e) conferirRev().catch(() => {}).then(() => { ir('agora'); if (juntosDe()) abrirFolha({ tipo: 'juntos' }); else toast('A escolha terminou.'); });
}
// com a janela aberta, a resposta dos outros chega sozinha
setInterval(() => {
  if (!S.e || !S.folha || S.folha.tipo !== 'juntos' || !juntosDe() || S.jIndo || document.visibilityState !== 'visible') return;
  api.get('juntos').then(v => { if (!S.jIndo && porJuntos(v)) render(); }, () => {});
}, 2000);
// O toque na categoria de uma linha (ou no Sem categoria) abre só a escolha dela; escolhida, a janela fecha
export function folhaCatTitulo(t) {
  return { titulo: t.nome, icone: 'tag', corpo: campoCategoria(t) };
}
