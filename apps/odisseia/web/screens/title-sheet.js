/* A ficha de um título. */
import { guarda } from "../components/fields.js";
import { capa, lbl, selo } from "../components/header.js";
import { $, comLado, guardar, ic } from "../components/icons.js";
import { acompanhandoJogo, dataBR, fonteLivro, jogandoJogo, lendoLivro, nomeDe, paginaTxt, saiTxt } from "../components/title-row.js";
import { novaRev, trocar } from "../core/changes.js";
import { render } from "../core/render.js";
import { S, SIT, TIPO, api, ehTV, lerJSON, ref, sitN } from "../core/state.js";
import { pickCat } from "../core/theme.js";
import { cadaUm, dia, duracao, ep, faltam, hojeISO, parou, pickPessoa, plural, podeProximo, saiEm, tempoJogo, tempoTxt } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { attrs, emTexto, html, live, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { escolhasOnde, grade } from "./add-title.js";
import { ICONE_TIPO, MANTER, apagarPe, sagasOn } from "./categories.js";
import { anel, mesG } from "./charts.js";
import { campoCategoria } from "./draw-title.js";
import { curta, deNovo } from "./home.js";
import { campoPreco } from "./prices.js";
import { campoNovidades } from "./research.js";
import { ratingsField } from "./title-ratings.js";

// A página em que parou, com o anel do «quantos de quantos» (o quanto já foi lido). O total também se muda (a fonte diz o de outra edição)
function campoPagina(t) {
  const p = t.pagina || 0, tot = t.paginas || 0;
  const a = tot ? anel({ valor: p, de: tot, parte: Math.round(100 * p / tot) + '%' }) : '';
  const fim = guarda() ? 'Chegou ao fim: marque como Lido.' : 'Chegou ao fim? A lixeira embaixo tira da lista.';  // Sem o Lido
  const txt = p ? html`<b>${paginaTxt(t)}</b>${tot ? html`<small>${p >= tot ? fim : `Faltam ${plural(tot - p, 'página', 'páginas')}.`}</small>` : ''}${ritmoTxt(t) ? html`<small>${ritmoTxt(t)}</small>` : ''}` : html`<b>Ainda não começou</b><small>Marque a página para ficar em Lendo.</small>`;
  const num = (id, v, rot) => html`<input class="inp" id="${id}" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="5" autocomplete="off" .value=${valorVivo(v || '')} placeholder="0" aria-label="${rot}">`;
  return html`<div class="campo" data-resumo="${p ? paginaTxt(t) : 'ainda não começou'}">${lbl('book-open', 'Página', 'f-pagina')}<div class="pag-box">${a}<div class="pag-txt">${txt}</div></div>
      <div class="pag-sel">${num('f-pagina', p, 'Página em que parou')}<span>de</span>${num('f-paginas', tot, 'Quantas páginas tem o livro')}
      <button class="btn pri" data-a="pagina">${ic('check', 'ic-s')}Marcar a página</button></div></div>`;
}
/* A nota só vale como salva depois da resposta do servidor. Até lá, o que se escreveu fica em NOTAS (e no aparelho): volta ao campo quando a ficha
   abre, e vai ao sair do campo, ao fechar a ficha e quando a conexão volta. antes: a nota como estava quando a pessoa começou (duas pessoas
   escrevendo ao mesmo tempo: o servidor fica com os dois textos) */
const MAX_NOTAS = 2000;
const NOTAS = lerJSON('odisseia-notas', {});
const guardarNotas = () => guardar('odisseia-notas', JSON.stringify(Object.fromEntries(Object.entries(NOTAS).map(([k, n]) => [k, { txt: n.txt, antes: n.antes, erro: n.erro }]))));
const cabemNotas = n => { const r = MAX_NOTAS - n; return r > 200 ? '' : r > 0 ? `${r === 1 ? 'Cabe' : 'Cabem'} mais ${plural(r, 'letra', 'letras')}.` : 'A nota chegou ao limite de 2.000 letras.'; };
export function escreverNota(t, txt) {
  const n = NOTAS[t.id] || (NOTAS[t.id] = { txt: '', antes: t.notas, erro: '' });
  n.txt = txt;
  guardarNotas();
  const c = $('#f-notas-conta');
  if (c) { c.textContent = cabemNotas(txt.length); c.hidden = !c.textContent; }
}
export async function salvarNota(id) {
  const n = NOTAS[id], t = S.e.titulos.find(x => x.id === id);
  if (!n || n.indo) return;
  if (!t || n.txt === n.antes) { delete NOTAS[id]; guardarNotas(); return; }
  const txt = n.txt;
  n.indo = true;
  try {
    const r = await api.post('titulo', { acao: 'mudar', id, campos: { notas: txt, notas_antes: n.antes } }), ficou = r.titulo.notas;
    trocar(r.titulo);
    novaRev(r.rev);
    if (n.txt === txt) delete NOTAS[id];
    else Object.assign(n, { txt: n.txt.startsWith(txt) ? ficou + n.txt.slice(txt.length) : n.txt, antes: ficou, erro: '' });  // escreveu mais enquanto ia
    if (ficou !== txt) toast('Outra pessoa também escreveu nesta nota. Ficaram os dois textos.');
  } catch (err) { n.erro = err.message; }
  n.indo = false;
  guardarNotas();
  render();
}
// as que ficaram por salvar, menos a do campo em que a pessoa escreve agora
export function salvarNotas() {
  const a = document.activeElement, agora = a && a.id === 'f-notas' && S.folha ? S.folha.id : '';
  Object.keys(NOTAS).filter(id => id !== agora).forEach(salvarNota);
}
function campoNotas(t) {
  const n = NOTAS[t.id], txt = n ? n.txt : t.notas, conta = cabemNotas(txt.length);
  return html`<div class="campo">${lbl('pencil', 'Notas', 'f-notas')}<textarea class="inp" id="f-notas" rows="3" maxlength="${MAX_NOTAS}" placeholder="${ehTV(t.tipo) ? 'O que a casa achou, quem indicou…' : 'Onde parou, o que achou…'}" .value=${valorVivo(txt)}></textarea>
      <p class="ajuda" id="f-notas-conta" aria-live="polite" ?hidden=${live(!conta)} .textContent=${live(conta)}></p>
      ${n && n.erro ? html`<div class="nota-falta" role="status"><p>A nota não foi salva. ${curta(n.erro)}</p><button class="btn out" data-a="nota-salvar" data-id="${t.id}">${ic('refresh', 'ic-s')}Tentar de novo</button></div>` : ''}</div>`;
}
// Um toque duplo no «Vi o episódio» marcava dois: o botão espera a resposta e mais 0,8 s (o aria-disabled, que não tira o foco do teclado)
export const VENDO = new Set();
export const espera = id => VENDO.has(id) ? { 'aria-disabled': 'true' } : null;
// as situações de um título, na ficha e na linha de Mídias, e a de agora
const sitsDe = t => (t.tipo === 'livro' ? [['quero', 'Quero ler', 'bookmark'], ['lendo', 'Lendo', 'book-open'], ['visto', 'Lido', 'visto']]
  : t.tipo === 'jogo' ? [['quero', 'Quero jogar', 'bookmark'], ['jogando', 'Jogando', 'play'], ['acompanhando', 'Acompanhando', 'sparkles'], ['visto', 'Jogado', 'visto']]
    : Object.entries(SIT).map(([k, [, i]]) => [k, sitN(t.tipo, k), i])).filter(([k]) => k !== 'visto' || guarda());
const sitAgora = t => lendoLivro(t) ? 'lendo' : jogandoJogo(t) ? 'jogando' : acompanhandoJogo(t) ? 'acompanhando' : t.situacao;
function campoSituacao(t) {
  const sits = sitsDe(t), on = sitAgora(t);
  return sits.length < 2 ? '' : html`<div class="campo">${lbl('bookmark', guarda() ? 'Situação' : 'Andamento')}<div class="escolhas">${sits.map(([k, n, i]) => html`<button class="escolha${on === k ? ' on' : ''}" data-a="sit" data-v="${k}">${ic(i, 'ic-s')}${n}</button>`)}</div></div>`;
}
/* No fim da linha, a situação de agora num botão, que abre a escolha das outras (a janela da categoria); a série segue com o próximo episódio. No
   celular, só o ícone */
export function sitToque(t, naCapa) {
  const s = t.tipo === 'serie' ? [] : sitsDe(t), on = s.find(([k]) => k === sitAgora(t));
  return s.length < 2 || !on ? '' : html`<button class="${naCapa ? 'cz-bt' : 'mais1 sit-toque'}" data-a="sit-rapida" data-id="${t.id}" aria-haspopup="dialog" aria-label="${on[1]}: ${t.nome}. Mudar" title="${on[1]}">${ic(on[2], 'ic-s')}${naCapa ? '' : html`<span>${on[1]}</span>`}</button>`;
}
// A data em que viu, jogou ou leu: o botão com ela abre o mês embaixo
export const campoVisto = (tipo, v) => html`<div class="campo" data-resumo="${v ? dataBR(v) : 'sem a data'}">${lbl('calendar', sitN(tipo, 'visto') + ' em')}<div class="escolhas"><button type="button" class="escolha" id="visto-data" data-a="visto-data" data-v="${String(v || hojeISO()).slice(0, 10)}" aria-expanded="${!!S.cal}">${ic('calendar', 'ic-s')}${v ? dataBR(v) : 'Escolher a data'}</button></div>${S.cal ? mesG(S.cal) : ''}</div>`;
/* No seu ritmo, acaba em 9 dias: o que falta (as páginas do livro em Lendo, os episódios que já saíram da série) pelo que o título anda por dia (o
   ritmo do estado, a conta do pace.py). Com um dia para terminar, quanto por dia */
const faltaAcabar = t => t.situacao !== 'quero' || t.cada ? 0 : t.tipo === 'livro' ? (t.pagina && t.paginas ? Math.max(0, t.paginas - t.pagina) : 0) : t.tipo === 'serie' && t.temp ? faltam(t) || 0 : 0;
function ritmoTxt(t) {
  const r = (S.e.ritmo || {})[t.id], d = r ? Math.ceil(faltaAcabar(t) / r) : 0;
  return d > 0 && d <= 365 ? `No seu ritmo, ${t.tipo === 'livro' || t.fim ? 'acaba' : 'fica em dia'} em ${plural(d, 'dia', 'dias')}.` : '';
}
function campoTerminar(t) {
  const n = faltaAcabar(t), v = t.terminar || '', hj = hojeISO(), un = t.tipo === 'livro' ? ['página', 'páginas'] : ['episódio', 'episódios'];
  if (!n) return '';
  const dias = v >= hj ? Math.round((new Date(v + 'T12:00') - new Date(hj + 'T12:00')) / 864e5) + 1 : 0, k = Math.ceil(n / dias);
  const txt = !v ? '' : dias ? `${k === 1 ? 'É' : 'São'} ${plural(k, ...un)} por dia.` : `O dia passou, e ${n === 1 ? 'falta' : 'faltam'} ${plural(n, ...un)}.`;
  return html`<div class="campo" data-resumo="${v ? dataBR(v) : 'sem dia'}">${lbl('calendar-days', 'Terminar até')}<div class="escolhas"><button type="button" class="escolha${v ? ' on' : ''}" id="terminar-data" data-a="terminar-data" data-v="${v >= hj ? v : hj}" aria-expanded="${!!S.cal}">${ic('calendar', 'ic-s')}${v ? dataBR(v) : 'Escolher o dia'}</button>${v ? html`<button type="button" class="escolha" data-a="terminar-tirar">${ic('x', 'ic-s')}Tirar</button>` : ''}</div>${S.cal && S.cal.futuro ? mesG(S.cal) : ''}${txt ? html`<p class="ep-info">${txt}</p>` : ''}</div>`;
}
// O trailer no YouTube, que veio com os detalhes do título
const botaoTrailer = t => t.trailer ? html`<div class="acoes trailer"><a class="btn out" href="https://www.youtube.com/watch?v=${t.trailer}" target="_blank" rel="noopener noreferrer">${ic('play', 'ic-s')}Trailer</a></div>` : '';
export const folhaSitTitulo = t => ({ titulo: t.nome, icone: ICONE_TIPO[t.tipo], corpo: campoSituacao(t) });
// De quem é o Parou em da ficha: a pessoa tocada, a que está na tela ou a primeira de Quem
export const deQuem = t => { const c = cadaUm(t); return [S.folha.p, S.e.eu].find(p => c.includes(p)) || c[0]; };
/* Quanto tempo leva, na ficha do jogo; com as horas das lojas da Biblioteca, quanto falta para a história acabar */
function campoTempo(t) {
  const v = t.tempo || {}, ja = (S.e.jogado || {})[t.id], quer = tempoJogo(t);
  if (!quer) return '';
  const l = [['h', 'Só a história'], ['n', 'Com extras'], ['c', 'Com tudo']].filter(([k]) => v[k]).map(([k, n]) => [n, 'Cerca de ' + tempoTxt(v[k])]);
  const falta = t.situacao !== 'visto' && ja < quer ? tempoTxt(quer - ja) : '';
  if (ja) l.push(['Já jogado', tempoTxt(ja) + (falta ? ` · ${falta === '1 hora' ? 'falta' : 'faltam'} cerca de ${falta}` : '')]);
  return html`<div class="campo" data-resumo="cerca de ${tempoTxt(quer)}">${lbl('hourglass', 'Quanto tempo leva')}<dl class="onde">${l.map(([n, x]) => html`<div><dt>${n}</dt><dd>${x}</dd></div>`)}</dl></div>`;
}
export function folhaTitulo(t) {
  const e = S.e, cada = cadaUm(t), de = deQuem(t), em = parou(t, de), pode = podeProximo(t, de), lado = comLado();
  const jg = t.tipo === 'jogo', lv = t.tipo === 'livro';
  const info = [t.ano, TIPO[t.tipo][0], lv && t.paginas ? plural(t.paginas, 'página', 'páginas') : t.tipo === 'filme' ? duracao(t.duracao) : t.tipo === 'serie' ? (t.temporadas.length ? plural(t.temporadas.length, 'temporada', 'temporadas') : '') : '',
    t.tipo === 'serie' && t.fim ? 'terminou' : '', t.tipo !== 'serie' && t.data && t.data >= hojeISO() ? 'sai ' + saiEm(t.data) : ''].filter(Boolean).join(' · ');
  const h = html`<div class="topo-tit">${capa(t, true)}<div class="info">${t.original && t.original !== t.nome ? html`<span class="orig">${t.original}</span>` : ''}<span class="meta">${selo(t)}${info}</span>${t.idade === '' ? html`<span class="meta">Sem idade indicada no Brasil</span>` : ''}${saiTxt(t, true)}
      ${t.generos.length ? html`<span class="gens">${t.generos.map(g => html`<span class="tag">${g}</span>`)}</span>` : ''}${lado && t.sinopse ? html`<p class="sinopse">${t.sinopse}</p>` : ''}${lado ? botaoTrailer(t) : ''}</div></div>${lado ? '' : botaoTrailer(t)}`;
  const C = {};  // os campos, pelo nome
  // Num livro, Quero ler, Lendo e Lido. Sem guardar o que foi concluído, nada de Visto, Jogado ou Lido; o título só está na lista. O que
  // anda continua: a série pelo Parou em; o livro pelo Andamento (Quero ler ou Lendo, que põe a página e leva ao Lendo do Agora). No filme
  // e no jogo só sobraria o Quero: a seção sai. Terminou: a lixeira tira da lista. Num jogo, Quero jogar, Jogando e Jogado (sem guardar o
  // que foi concluído, o Andamento: Quero jogar e Jogando)
  C.sit = campoSituacao(t);
  if (t.situacao === 'visto') C.visto = campoVisto(t.tipo, t.visto_em);
  if (lv && t.situacao === 'quero') C.anda = campoPagina(t);
  if (t.tipo === 'serie' && t.temporadas.length) {
    const tempSel = S.tempEsc[t.id] != null ? S.tempEsc[t.id] : em.temp;
    const temp = t.temporadas.find(s => s.n === tempSel);
    const f = faltam(t, de);
    const linhas = [];
    if (em.temp) linhas.push(f ? `Faltam ${plural(f, 'episódio', 'episódios')} que já saíram.` : 'Em dia com o que já saiu.');
    if (ritmoTxt(t)) linhas.push(ritmoTxt(t));
    if (t.proximo) linhas.push(`Próximo: ${ep(t.proximo.temp, t.proximo.ep)}, ${dia(t.proximo.data)}.`);
    C.anda = html`<div class="campo">${lbl('play', 'Parou em')}<div class="ep-box">${cada.length ? html`<div class="escolhas c1">${cada.map(p => { const x = parou(t, p); return pickPessoa('cada-p', { id: p, nome: nomeDe(p) }, p === de, null, ` · ${x.temp ? ep(x.temp, x.ep) : 'nenhum episódio'}`); })}</div>` : ''}<div class="ep-sel">
        <select class="inp select" id="f-temp" data-ic="tv" aria-label="Temporada"><option value="0" .selected=${live(!tempSel)}>Nenhum ainda</option>${t.temporadas.map(s => html`<option value="${s.n}" .selected=${live(s.n === tempSel)}>Temporada ${s.n}</option>`)}</select>
        <select class="inp select" id="f-ep" data-ic="list" aria-label="Episódio" ?disabled=${!temp}>${temp ? pedacos([tempSel !== em.temp ? html`<option value="" selected>Episódio…</option>` : '', Array.from({ length: temp.episodios }, (_, i) => html`<option value="${i + 1}" .selected=${live(!!(tempSel === em.temp && em.ep === i + 1))}>Episódio ${i + 1}</option>`)]) : html`<option>Episódio</option>`}</select></div>
        ${linhas.length ? html`<p class="ep-info">${linhas.join(' ')}</p>` : ''}
        ${pode ? html`<div class="acoes"><button class="btn pri" data-a="proximo" data-id="${t.id}" data-t="${pode[0]}" data-e="${pode[1]}" data-p="${de || ''}" ${attrs(espera(t.id))}>${ic('check', 'ic-s')}${de && de !== e.eu ? `${emTexto(nomeDe(de).split(' ')[0])} viu o` : 'Vi o'} ${ep(pode[0], pode[1])}</button></div>` : ''}
        ${e.ajustes.quem && t.quem.length > 1 ? html`<div class="linha-sw"><div><b>${ic('users', 'ic-s')}Cada um no seu</b><span>Cada pessoa marca onde parou.</span></div>
          <button class="sw${t.cada ? ' on' : ''}" data-a="cada-um" role="switch" aria-checked="${!!t.cada}" aria-label="Cada um no seu"></button></div>` : ''}</div></div>`;
  }
  if ((t.tipo === 'filme' || jg) && t.colecao) {
    C.col = html`<div class="campo" data-resumo="${t.colecao.nome}">${lbl('layers', 'Coleção')}<div class="acoes"><button class="btn out" data-a="abrir-colecao" data-id="${t.colecao.id}" data-j=${jg ? '1' : nothing}>${ic('layers', 'ic-s')}${t.colecao.nome}</button></div></div>`;
  }
  C.fim = campoTerminar(t);
  C.cat = campoCategoria(t);
  if (e.ajustes.quem && e.pessoas.length) {
    const todos = e.pessoas.every(p => t.quem.includes(p.id));
    C.quem = html`<div class="campo">${lbl('users', 'Quem')}<div class="escolhas">${e.pessoas.length > 1 ? html`<button class="escolha${todos ? ' on' : ''}" data-a="quem-todos">${ic(todos ? 'check' : 'users', 'ic-s')}Todos</button>` : ''}${e.pessoas.map(p => pickPessoa('quem', p, t.quem.includes(p.id)))}</div></div>`;
  }
  const daFonte = !!ref(t), credito = h => daFonte ? html`
        <p class="credito">${h}</p>` : '';  // O escrito à mão não tem fonte
  if (lv) {
    const fl = fonteLivro(t), autores = (t.autores || []).join(', ');
    C.onde = html`<div class="campo" data-resumo="${autores || 'sem o autor'}">${lbl('user', (t.autores || []).length > 1 ? 'Autores' : 'Autor')}${autores ? html`<p class="sinopse">${autores}</p>` : html`<p class="vazio">${daFonte ? 'A fonte não diz o autor.' : 'Sem o autor.'}</p>`}${credito(html`${t.editora ? `${emTexto(t.editora)} · ` : ''}${t.isbn ? `ISBN ${emTexto(t.isbn)} · ` : ''}Dados ${fl[0]} ${t.link ? site(t.link, fl[1]) : fl[1]}${t.ol_em ? `, de ${emTexto(dia(t.ol_em.slice(0, 10)))}` : ''}.`)}</div>`;
  } else if (jg) {
    C.onde = html`<div class="campo" data-resumo="${t.plataforma || (t.plataformas || []).join(', ') || 'sem as plataformas'}">${lbl('gamepad', 'Onde jogar')}${escolhasOnde(t) || ((t.plataformas || []).length ? html`<dl class="onde"><div><dt>Plataformas</dt><dd>${t.plataformas.join(', ')}</dd></div></dl>` : html`<p class="vazio">O IGDB não diz as plataformas.</p>`)}${credito(html`Dados do ${t.link ? site(t.link, 'IGDB') : 'IGDB'}${t.igdb_em ? `, de ${emTexto(dia(t.igdb_em.slice(0, 10)))}` : ''}.`)}</div>`;
  } else if (daFonte) {
    const o = t.onde || {}, partes = [['assinatura', 'Assinatura'], ['gratis', 'Grátis'], ['alugar', 'Alugar'], ['comprar', 'Comprar']].filter(([k]) => (o[k] || []).length);
    C.onde = html`<div class="campo" data-resumo="${t.plataforma || [...new Set(partes.flatMap(([k]) => o[k]))].join(', ') || 'nada no Brasil'}">${lbl('tv', 'Onde assistir')}${partes.length ? html`<dl class="onde">${partes.map(([k, n]) => html`<div><dt>${n}</dt><dd>${o[k].join(', ')}</dd></div>`)}</dl>` : html`<p class="vazio">Nada no Brasil, pelo que a JustWatch sabe.</p>`}${escolhasOnde(t)}${credito(html`Dados da ${o.link ? site(o.link, 'JustWatch') : 'JustWatch'}${t.tmdb_em ? `, de ${emTexto(dia(t.tmdb_em.slice(0, 10)))}` : ''}.`)}</div>`;
  }
  if (jg) C.tempo = campoTempo(t);
  C.rate = ratingsField(t);
  C.nov = campoNovidades(t);  // No jogo, com as Novidades dos jogos ligadas
  C.preco = campoPreco(t);  // O Menor preço, num jogo em Quero jogar
  if (t.sinopse && !lado) C.sin = html`<div class="campo" data-resumo="${t.sinopse.slice(0, 60)}">${lbl('texto', 'Sinopse')}<p class="sinopse">${t.sinopse}</p></div>`;
  C.notas = campoNotas(t);
  // No computador, a sinopse ao lado da capa e os campos em pares, lado a lado; no celular, um embaixo do outro, como sempre
  const pares = lado ? [...(C.visto ? [['sit', 'visto'], ['anda']] : [['sit', 'anda']]), ['fim'], ['cat'], ['quem'], ['tempo'], ['col', 'onde'], ['rate'], ['preco', 'nov'], ['notas']] : [['sit'], ['visto'], ['anda'], ['fim'], ['tempo'], ['col'], ['cat'], ['quem'], ['onde'], ['rate'], ['nov'], ['preco'], ['sin'], ['notas']];
  const corpo = pedacos(pares.map(p => p.map(k => C[k]).filter(Boolean)).map(p => p.length > 1 ? html`<div class="campos-par">${p}</div>` : p));
  const pe = S.conf === 'apagar:' + t.id ? html`<p class="conf">${guarda() ? `Apagar «${emTexto(t.nome)}» da lista?` : `Terminou «${emTexto(t.nome)}»? Sai da lista.`}</p><button class="btn out" data-a="conf-nao">${ic('x', 'ic-s')}Cancelar</button><button class="btn perigo" data-a="apagar" data-id="${t.id}">${ic('trash', 'ic-s')}Apagar</button>`
    : pedacos([apagarPe('apagar:' + t.id), ref(t) ? html`<button class="btn out" data-a="atualizar" data-id="${t.id}">${ic('refresh', 'ic-s')}Atualizar</button>` : html`<button class="btn out" data-a="mao-editar" data-id="${t.id}">${ic('pencil', 'ic-s')}Editar</button>`]);
  return { titulo: t.nome, icone: TIPO[t.tipo][1], corpo: pedacos([h, corpo]), pe };
}
export function folhaColecao(f) {
  const jg = !!f.jogo, nome = jg ? 'Coleção de jogos' : 'Coleção de filmes';
  const c = S.col && S.col.id === f.id && S.col.jogo === jg ? S.col : null;
  if (!c) {
    S.col = { id: f.id, jogo: jg, dados: null, erro: '' };
    api.get(`colecao?id=${f.id}${jg ? '&tipo=jogo' : ''}`).then(r => { if (S.col && S.col.id === f.id) { S.col.dados = r.colecao; render(); } })
      .catch(err => { if (S.col && S.col.id === f.id) { S.col.erro = err.message; render(); } });
    return { titulo: nome, icone: 'layers', corpo: html`<p class="vazio">Abrindo…</p>` };
  }
  if (c.erro) return { titulo: nome, icone: 'layers', corpo: deNovo(c.erro, 'col-de-novo') };
  if (!c.dados) return { titulo: nome, icone: 'layers', corpo: html`<p class="vazio">Abrindo…</p>` };
  const d = c.dados, saiu = d.itens.filter(x => x.saiu), cats = S.e.categorias[jg ? 'jogo' : 'filme'] || [];
  // A categoria de todos vale no Quero ver todos e no Já vi todos; a de cada um, na etiqueta embaixo da capa
  const cc = S.colCat || MANTER;
  const campoCat = cats.length ? html`<div class="campo">${lbl('tag', jg ? 'Categoria de todos os jogos' : 'Categoria de todos os filmes')}<div class="escolhas">
      <button class="escolha${cc === MANTER ? ' on' : ''}" data-a="col-cat" data-v="${MANTER}">${ic(cc === MANTER ? 'check' : 'igual', 'ic-s')}Manter</button>${cats.map(x => pickCat('col-cat', x, cc === x.id))}</div></div>` : '';
  // A chave das Continuações desta saga, com um título visto dela
  const segue = !(S.e.ajustes.sagas_fora || []).some(x => x.tipo === (jg ? 'jogo' : 'filme') && x.id === f.id);
  const acompanha = !sagasOn() || !d.itens.some(x => x.situacao === 'visto') ? '' : html`<div class="linha-sw"><div><b>${ic('layers', 'ic-s')}Continuações</b><span>${jg ? 'O jogo novo desta série' : 'O filme novo desta coleção'} aparece no Agora.</span></div>
      <button class="sw${segue ? ' on' : ''}" data-a="${segue ? 'saga-parar' : 'saga-voltar'}" data-t="${jg ? 'jogo' : 'filme'}" data-id="${f.id}" role="switch" aria-checked="${segue}" aria-label="Continuações"></button></div>`;
  // Sem guardar o que foi concluído, só o Quero ver todos (cheio: o botão principal da janela)
  const pe = html`<button class="btn ${guarda() ? 'out' : 'pri'}" data-a="col-todos" data-v="quero" ?disabled=${d.itens.every(x => x.ja)}>${ic('bookmark', 'ic-s')}${jg ? 'Quero jogar todos' : 'Quero ver todos'}</button>
      ${!guarda() ? '' : html`<button class="btn pri" data-a="col-todos" data-v="visto" ?disabled=${saiu.every(x => x.situacao === 'visto')}>${ic('visto', 'ic-s')}${jg ? 'Já joguei todos' : 'Já vi todos'}</button>`}`;
  return { titulo: d.nome, icone: 'layers', alta: true, pe, corpo: html`${d.sinopse ? html`<p class="sinopse">${d.sinopse}</p>` : ''}
      <div class="campo col-itens" data-resumo="">${lbl(jg ? 'gamepad' : 'film', jg ? plural(d.itens.length, 'jogo', 'jogos') : plural(d.itens.length, 'filme', 'filmes'))}${grade(d.itens, 'col')}</div>${campoCat}${acompanha}` };
}
