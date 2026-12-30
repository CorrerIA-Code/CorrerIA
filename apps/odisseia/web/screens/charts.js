/* Os Gráficos. */
import { guarda } from "../components/fields.js";
import { card, topo } from "../components/header.js";
import { comLado, filtrosAbertos, guardada, guardar, ic } from "../components/icons.js";
import { mosaicoGrade } from "../components/mosaic.js";
import { render } from "../core/render.js";
import { NOMES, S, api } from "../core/state.js";
import { estiloCor } from "../core/theme.js";
import { hojeISO, ligados, semFechar } from "../helpers/format.js";
import { emTexto, html, juntar, nothing, pedacos } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { ICONE_APP, cardNaoAbriu, deNovo, listaAgora } from "./home.js";
import { filtroGrupo, filtrosResumo, opsTipo } from "./search.js";

/* ---------- Mais, Configurações e Sobre */
// No computador, com a barra lateral à vista (`comLado`, o mesmo 1000 px do styles.css), o Mais deixa de fora a linha cuja tela já está na barra
// (`telasDoLado`); no celular, tudo. Hoje a barra tem Agora, Buscar, Concluídos e Mais (e as situações, que abrem o Buscar): nenhuma linha do Mais
// se repete, e Categorias, Configurações e Sobre ficam. No celular também, a linha cuja tela está na barra de baixo (os Gráficos, sem guardar o que
// foi concluído)
/* ----------: os Gráficos e o Relatório do OdisseIA, no Mais (no computador, na barra lateral, e o Mais não repete). A conta é a do servidor
   (relatorio.py), a mesma do PDF e da ferramenta graficos. Trocar o filtro não pisca: o de antes fica à vista, apagado se a espera passa de 150 ms,
   até o novo chegar; o esqueleto só na primeira vez */
// As opções na ordem e com os nomes de todos os apps, mais o Outro, no fim
const G_PERIODOS = [['mes', 'Este mês'], ['mes-passado', 'Mês passado'], ['90d', 'Últimos 3 meses'], ['ano', 'Este ano'], ['12m', 'Último ano'], ['tudo', 'Tudo']];
export const REL_ITENS = 'odisseia-rel-itens';  // o Mostrar itens do Relatório (o aparelho lembra; desligado de início)
export const relItens = () => guardada(REL_ITENS) === '1';
export const telaGr = () => S.tela === 'graficos' || S.tela === 'relatorio';
function grQuery(rel) {
  const q = new URLSearchParams();
  q.set('periodo', S.gr.periodo);
  if (S.gr.periodo === 'outro') { q.set('de', S.gr.de); q.set('ate', S.gr.ate); }
  if (ligados().includes(S.gr.tipo)) q.set('tipo', S.gr.tipo);
  if (rel && relItens()) q.set('itens', '1');
  return q.toString();
}
// o PDF na cor do app: a cor (o fundo das barras) e a tinta (a que se lê no branco)
function pdfQuery() {
  const q = new URLSearchParams(grQuery(true)), st = document.documentElement.style;
  const cor = st.getPropertyValue('--accent').trim(), tinta = st.getPropertyValue('--accent-ink').trim();
  if (/^#[0-9a-f]{6}$/i.test(cor)) q.set('cor', cor);
  if (/^#[0-9a-f]{6}$/i.test(tinta)) q.set('tinta', tinta);
  return q.toString();
}
export function carregarGr(forcar) {
  const g = S.gr, qs = grQuery(S.tela === 'relatorio'), rev = S.e.rev;
  if (!forcar && g.qs === qs && g.rev === rev && (g.dados || g.lendo || g.erro)) return;  // o erro fica até mudar o filtro ou a lista
  Object.assign(g, { qs, rev, lendo: true, erro: '' });
  api.get('graficos?' + qs).then(r => { if (g.qs === qs) { g.dados = r; g.lendo = false; if (telaGr()) render(); } })
    .catch(err => { if (g.qs === qs) { g.erro = err.message; g.lendo = false; if (telaGr()) render(); } });
}
// o Quantos de quantos: o anel de 44 px, o feito sobre o total; a parte (37%, 4,5%) vem do servidor, a mesma do PDF
export function anel(n) {
  const c = 2 * Math.PI * 15, v = Math.min(1, n.valor / Math.max(1, n.de));
  return html`<span class="anel" role="img" aria-label="${n.valor} de ${n.de}"><svg viewBox="0 0 36 36" aria-hidden="true"><circle class="a-bg" cx="18" cy="18" r="15"/><circle class="a-fg" cx="18" cy="18" r="15" stroke-dasharray="${(v * c).toFixed(1)} ${c.toFixed(1)}" opacity="${Math.ceil(v)}"/></svg><b>${n.parte}</b></span>`;
}
// os números do resumo: o ícone num quadrado e o nome em cima, o número embaixo e uma linha curta
const numG = n => html`<div class="g-num${n.de != null ? ' com-anel' : ''}"><span class="g-num-ic" aria-hidden="true">${ic(n.icone)}</span><span class="g-num-n">${n.nome}</span><b>${n.valor}</b>${n.de != null ? anel(n) : ''}<small aria-hidden=${n.sub ? nothing : 'true'}>${n.sub || ''}</small></div>`;
// Cada gráfico dos Gráficos com a frase do bom ou do ruim (a bolinha na cor do sinal); a fila × concluídos com as duas colunas de cada mês; o que
// está parado com o Continuar (abre a ficha) e o Largar (tira da lista, depois do Sim), só nos Gráficos
const grFrase = g => g.frase ? html`<p class="g-frase s-${g.sinal}"><i aria-hidden="true"></i><span>${g.frase}</span></p>` : '';
/* Nada dentro dos cartões dos Gráficos e do Relatório se toca; os que não couberam, só quantos */
const restoG = n => n < 1 ? '' : html`<p class="g-mais">e mais ${n}</p>`;
const grParados = g => pedacos([g.parados.length ? html`<ul class="g-parados">${g.parados.map(x => html`<li class="g-parado"><span class="g-parado-t">${ic(x.icone, 'ic-s')}<span><b>${x.nome}</b><small>${x.onde} · parado há ${x.ha}</small></span></span></li>`)}</ul>` : '', restoG(g.n - g.parados.length)]);
function grDupla(g) {
  const mx = Math.max(1, ...g.colunas.flatMap(c => [c.n, c.entrou])), alt = v => (v ? Math.max(4, Math.round(v / mx * 100)) : 0);
  const txt = c => `${c.rotulo}/${c.ano}: entraram ${c.entrou}, concluídos ${c.n}`;
  return html`<div class="g-cols dupla" role="img" aria-label="${g.colunas.map(txt).join('; ')}">${g.colunas.map(c => html`<div class="g-col" title="${txt(c)}"><span class="g-col-t2"><i class="ent" style="height:${alt(c.entrou)}%"></i><i style="height:${alt(c.n)}%"></i></span><span class="g-col-m">${c.rotulo}</span></div>`)}</div>
      <p class="g-legenda"><span><i class="ent"></i>Entraram ${g.entraram}</span><span><i></i>Concluídos ${g.total}</span></p>`;
}
// O gráfico ainda sem dados diz quando aparece, no lugar do desenho
const grCorpo = g => pedacos([grFrase(g), g.vazio ? html`<p class="vazio g-ainda">${g.vazio}</p>` : g.dupla ? grDupla(g) : g.parados ? grParados(g) : grCorpoAntes(g)]);
function grCorpoAntes(g) {
  // A bolinha na cor da pessoa com a inicial, o nome, a barra e quantos; o da frente marcado. Uma pessoa só, sem placar
  if (g.placar) {
    const un = n => n === 1 ? g.unidade[0] : g.unidade[1], av = l => html`<span class="pav" aria-hidden="true">${l.nome.charAt(0).toUpperCase()}</span>`;
    if (g.linhas.length === 1) { const l = g.linhas[0]; return html`<div class="rank-um" style="${estiloCor(l.pcor)}">${av(l)}<b>${l.nome}</b><span class="rank-pts">${l.n}<small>${un(l.n)}</small></span></div>`; }
    const mx = Math.max(1, ...g.linhas.map(l => l.n));
    return html`<div class="ranking">${g.linhas.map((l, i) => html`<div class="rank-row${l.lider ? ' frente' : ''}" style="${estiloCor(l.pcor)}"><span class="rank-n">${i + 1}</span>${av(l)}<span class="rank-main"><b><span class="rank-nome">${l.nome}</span>${l.lider ? html`<span class="rank-lead">Na frente</span>` : ''}</b><span class="rank-bar"><i style="width:${Math.max(4, Math.round(l.n / mx * 100))}%"></i></span></span><span class="rank-pts">${l.n}<small>${un(l.n)}</small></span></div>`)}</div>`;
  }
  if (g.colunas) {  // os concluídos por mês, em colunas
    const mx = Math.max(1, ...g.colunas.map(c => c.n));
    return html`<div class="g-cols" role="img" aria-label="${g.colunas.map(c => `${c.rotulo} de ${c.ano}: ${c.n}`).join(', ')}">${g.colunas.map(c => html`<div class="g-col" title="${`${c.rotulo}/${c.ano}: ${c.n}`}"><span class="g-col-n">${c.n || ''}</span><span class="g-col-t"><i style="height:${c.n ? Math.max(4, Math.round(c.n / mx * 100)) : 0}%"></i></span><span class="g-col-m">${c.rotulo}</span></div>`)}</div>`;
  }
  const mx = Math.max(1, ...g.linhas.map(l => l.n));
  return html`<div class="rel-bars">${g.linhas.map(l => html`<div class="rel-bar${l.cor ? ' cor' : l.cor === '' ? ' sem' : ''}${l.n ? '' : ' zero'}" style=${l.cor ? estiloCor(l.cor) : nothing}><div class="rel-bar-top"><b>${l.icone ? ic(l.icone, 'ic-s') : ''}${l.nome}</b><span>${l.n} · ${l.parte}</span></div>
      <div class="rel-track"><i class="rel-fill" style="width:${Math.max(4, Math.round(l.n / mx * 100))}%"></i></div></div>`)}</div>`;
}
// As plataformas e as categorias (o rel) só no Relatório (os gêneros nos dois); o aviso dos jogos sem plataforma nos dois os nomes numa frase («Ana,
// Beto e mais 3»)
const nomesG = (l, resto) => new Intl.ListFormat('pt-BR').format(resto > 0 ? [...l, 'mais ' + resto] : l);
const grAlertas = d => pedacos((d.alertas || []).map(a => card('g-' + a.k, a.icone, a.titulo, html`<p class="g-frase s-ruim"><i aria-hidden="true"></i><span>${a.texto}</span></p>
    <p class="lead">${nomesG(a.titulos.map(x => x.nome), a.n - a.titulos.length)}</p>`, 'g-' + a.k)));
/* O Outro do Período abre o De e o Até embaixo dos botões, com as datas do que está na tela. Cada um é um botão que abre o mês logo embaixo dele (o
   campo de data dos outros apps, nunca a janela de data do celular); tocar no nome do mês mostra os meses do ano. Nada depois de hoje, e o Até não
   vem antes do De. */
const MES_C = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
const MES_L = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
const DIA_L = ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado'];
// «1 a 15 de dez», «23 dez a 5 jan»; um dia só, «15 de dez»; com o ano quando não é o de agora (o datas_texto do relatorio.py)
function datasTexto(de, ate) {
  const [a, b] = [de, ate].map(x => x.split('-').map(Number)), este = +hojeISO().slice(0, 4), ano = (x, antes) => x[0] === este ? '' : antes + x[0];
  if (a[0] === b[0] && a[1] === b[1]) return `${a[2]}${de === ate ? '' : ` a ${b[2]}`} de ${MES_C[b[1] - 1]}${ano(b, ' de ')}`;
  return [a, b].map(x => `${x[2]} ${MES_C[x[1] - 1]}${ano(x, ' ')}`).join(' a ');
}
export const anoMes = (a, m) => { const d = new Date(a, m, 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };
// Também na janela, para o Visto em (o S.cal, com a data nele)
export const calAgora = () => S.folha ? S.cal : S.gr.cal;
export function mesG(c) {
  const v = c.v || S.gr[c.qual], j = c.v ? '-j' : '', hj = hojeISO(), min = c.futuro ? hj : c.qual === 'ate' ? S.gr.de : '', max = c.futuro ? anoMes(+hj.slice(0, 4) + 2, 11) + '-31' : hj, [a, m] = c.mes.split('-').map(Number), marca = (sim, eHoje) => (sim ? ' on' : '') + (eHoje ? ' hoje' : '');
  const cab = (n, antes, depois, temAntes, temDepois, nome, dito) => html`<div class="cal-cab"><button type="button" class="icbtn cal-nav" id="cal-antes${j}" data-a="cal-mes" data-v="${-n}" aria-label="${antes}" ?disabled=${!temAntes}>${ic('back')}</button><button type="button" class="cal-tit" id="cal-tit${j}" data-a="cal-meses" aria-label="${dito}">${nome}</button><button type="button" class="icbtn cal-nav" id="cal-depois${j}" data-a="cal-mes" data-v="${n}" aria-label="${depois}" ?disabled=${!temDepois}>${ic('chev')}</button></div>`;
  if (c.meses) return html`<div class="cal" role="group" aria-label="Escolher o mês">${cab(12, 'Ano anterior', 'Próximo ano', min.slice(0, 4) < c.mes.slice(0, 4), max.slice(0, 4) > c.mes.slice(0, 4), a, 'Voltar aos dias')}
      <div class="cal-meses">${MES_C.map((t, k) => { const x = anoMes(a, k); return html`<button type="button" class="cal-m${marca(x === v.slice(0, 7), x === hj.slice(0, 7))}" data-a="cal-ir" data-v="${x}" aria-pressed="${x === v.slice(0, 7)}" ?disabled=${x > max.slice(0, 7) || x < min.slice(0, 7)}>${t}</button>`; })}</div></div>`;
  const dias = Array.from({ length: new Date(a, m, 0).getDate() }, (_, i) => {
    const x = `${c.mes}-${String(i + 1).padStart(2, '0')}`;
    return html`<button type="button" class="cal-d${marca(x === v, x === hj)}" data-a="cal-dia" data-v="${x}" aria-pressed="${x === v}" aria-current=${x === hj ? 'date' : nothing} aria-label="${DIA_L[new Date(a, m - 1, i + 1).getDay()]}, ${i + 1} de ${MES_L[m - 1]} de ${a}" ?disabled=${x > max || x < min}>${i + 1}</button>`;
  });
  return html`<div class="cal" role="group" aria-label="Escolher a data">${cab(1, 'Mês anterior', 'Próximo mês', min.slice(0, 7) < c.mes, max.slice(0, 7) > c.mes, `${MES_L[m - 1][0].toUpperCase()}${MES_L[m - 1].slice(1)} de ${a}`, `${MES_L[m - 1]} de ${a}: escolher o mês`)}
      <div class="cal-grade">${DIA_L.map(t => html`<span class="cal-s" aria-hidden="true">${t[0].toUpperCase()}</span>`)}${Array.from({ length: new Date(a, m - 1, 1).getDay() }, () => html`<span></span>`)}${dias}</div></div>`;
}
const grDatas = () => html`<div class="fg-datas">${[['de', 'De'], ['ate', 'Até']].map(([q, t]) => {
  const aberto = !!S.gr.cal && S.gr.cal.qual === q;
  return html`<div><button type="button" class="f-chip" id="g-${q}" data-a="g-data" data-v="${q}" aria-expanded="${aberto}">${ic('calendar', 'ic-s')}${t} ${datasTexto(S.gr[q], S.gr[q])}</button>${aberto ? mesG(S.gr.cal) : ''}</div>`;
})}</div>`;
export const guardarPer = () => { guardar('odisseia-g-periodo', S.gr.periodo); guardar('odisseia-g-datas', JSON.stringify({ de: S.gr.de, ate: S.gr.ate })); };
export function grFiltro(k, v) {
  const g = S.gr, d = g.dados, hj = hojeISO();
  if (k === 'g-tipo') g.tipo = v;
  else {
    if (v === 'outro' && g.periodo !== v) Object.assign(g, { de: (d && d.de) || hj.slice(0, 8) + '01', ate: (d && d.ate) || hj });
    Object.assign(g, { periodo: v, cal: null });
    guardarPer();
  }
  render();
}
export const focar = id => { const el = document.getElementById(id); if (el) el.focus({ preventScroll: true }); };
// o mês redesenhado: o foco continua na seta tocada; quando ela apaga (ou o mês foi escolhido), vai para o nome do mês
export function pintarMes(muda) {
  Object.assign(calAgora(), muda);
  render();
  if (!document.activeElement || !document.activeElement.closest('.cal')) focar(S.folha ? 'cal-tit-j' : 'cal-tit');
}
// os filtros: o período e o tipo (com mais de um ligado), em botões; no Relatório, o Mostrar itens ao lado do Baixar PDF
function grFiltros(rel) {
  const g = S.gr, tipos = ligados(), aberto = filtrosAbertos('odisseia-filtros'), outro = g.periodo === 'outro', tipo = tipos.includes(g.tipo) ? g.tipo : '';
  const ops = G_PERIODOS.map(([k, n]) => [k, n, ic('calendar', 'ic-s')]).concat([['outro', 'Outro', ic('pencil', 'ic-s')]]);
  const grupos = [{ html: filtroGrupo('g-periodo', 'calendar', 'Período', ops, g.periodo, outro ? grDatas() : ''), ativo: outro ? datasTexto(g.de, g.ate) : G_PERIODOS.find(([k]) => k === g.periodo)[1] }];
  if (tipos.length > 1) grupos.push({ html: filtroGrupo('g-tipo', 'layers', 'Tipo', opsTipo(), tipo), ativo: tipo ? NOMES[tipo] : '' });
  const dobrar = html`<div class="dobrar-linha"><button type="button" class="dobrar-tudo" data-cabecas="#app .card > .rot" data-escopo="#app" hidden></button></div>`;
  // O Filtros dos Gráficos, com o Mostrar itens dentro, e só o Baixar PDF fora dele, sempre à vista
  if (rel) grupos.push({ html: html`<button type="button" class="btn out rel-sw" data-a="rel-itens" role="switch" aria-checked="${relItens()}"><span class="rel-sw-l">${ic('list', 'ic-s')}<span>Mostrar itens</span></span><span class="sw${relItens() ? ' on' : ''}" aria-hidden="true"></span></button>`, ativo: relItens() ? 'com os itens' : '' });
  const cartao = html`<section class="sbar g-filtros"><div class="alto-card"><button class="filtros-h" tabindex="-1" data-a="filtros" aria-expanded="${aberto}">${ic('sliders', 'ic-s')}<span>Filtros${aberto ? '' : filtrosResumo(grupos)}</span>${ic('chev', 'ic-s seta')}</button>
      <div class="sfiltros-chips" ?hidden=${!aberto}>${grupos.map(x => x.html)}</div></div></section>`;
  if (!rel) return pedacos([dobrar, cartao]);
  // Sem nenhum título no período, o Baixar PDF fica apagado; Com todos os cartões escondidos, também
  const nada = g.dados && !cartoesDe('relatorio').some(r => !r.off), pdf = html`${ic('baixar', 'ic-s')}Baixar PDF`;
  return html`<div class="rep-tools">${cartao}${nada ? html`<button type="button" class="btn pri rep-pdf" disabled>${pdf}</button>` : html`<a class="btn pri rep-pdf" href="api/relatorio.pdf?${pdfQuery()}" download="relatorio-da-jornada-${hojeISO()}.pdf">${pdf}</a>`}</div>`;
}
// o de antes, apagado, enquanto o novo não chega (os blocos do #app ganham o .lendo e o aria-busy), depois de cada pintura
export function marcarLendo() {
  const sim = S.gr.lendo && !!S.gr.dados;
  document.querySelectorAll('#app > .card, #app > .rel-cab, #app > .rel-marca, #app > .g-mosaico, #app > .g-mosaico .card').forEach(x => {
    x.classList.toggle('lendo', sim);
    if (sim) x.setAttribute('aria-busy', 'true'); else x.removeAttribute('aria-busy');
  });
}
// o Resumo antes da primeira resposta (o esqueleto ou o erro) e sem nada no período
const resumoG = corpo => card('g-resumo', 'layers', 'Resumo', corpo, 'g-resumo');
function grEsperando() {
  if (S.gr.erro) return resumoG(deNovo(S.gr.erro, 'gr-de-novo'));
  return resumoG(html`<p class="sr-only">Fazendo as contas…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:42%"></div><div class="skel-bar" style="width:92%"></div><div class="skel-bar" style="width:70%"></div></div>`);
}
const grVazio = () => resumoG(S.e.titulos.length ? html`<p class="vazio">Nenhum título nesse período.</p>` : html`<p class="lead">Os números aparecem com o primeiro título na lista.</p>
      <div class="acoes"><button class="btn nova" data-a="adicionar">${ic('plus', 'ic-s')}Adicionar</button></div>`);
/* A Ordem dos cartões do ResolvIA no fim da aba. Os cartões (o Resumo, os alertas e os gráficos da aba) vêm na ordem guardada
   (graficos_ordem, a mesma para a casa toda; vazia, a de sempre; um cartão novo entra no lugar de sempre) e sem os escondidos
   (graficos_ocultos). O Relatório tem a dele, com os gráficos que só ele mostra e a lista de cada tipo; o PDF sai igual (o
   ordenar_cartoes do relatorio.py). */
function ordenarCartoes(ids, salvo) {
  const pos = new Map(salvo.map((id, i) => [id, i]));
  const out = ids.filter(id => pos.has(id)).sort((a, b) => pos.get(a) - pos.get(b));
  ids.forEach((id, i) => { if (!pos.has(id)) out.splice(Math.min(i, out.length), 0, id); });
  return out;
}
function grCotasApis() {
  const t = S.e && S.e.gb;
  if (!(t && t.chave && t.cota && t.cota.limite)) return '';
  const u = Math.max(0, Number(t.cota.usadas) || 0);
  const lim = Math.max(1, Number(t.cota.limite) || 1000);
  const rest = Math.max(0, Number(t.cota.restam != null ? t.cota.restam : lim - u) || 0);
  const pct = Math.min(100, Math.round((u * 100) / lim));
  const tom = pct >= 90 || rest === 0 ? ' erro' : pct >= 70 ? ' aviso' : '';
  const corpo = html`<p class="g-frase">${pct >= 90 || rest === 0 ? 'Limite diário perto do fim.' : 'Consumo das integrações com limite diário.'}</p>
      <div class="api-cota${tom}"><div class="api-cota-top"><span class="api-cota-k">Livros (Google Books) · hoje</span><b class="api-cota-v">${u.toLocaleString('pt-BR')} de ${lim.toLocaleString('pt-BR')} buscas</b><span class="api-cota-r">restam ${rest.toLocaleString('pt-BR')}</span></div><div class="api-cota-bar" aria-hidden="true"><i style="width:${pct}%"></i></div></div>`;
  return card('g-cotas', 'gauge', 'Cotas das integrações', corpo, 'g-cotas');
}
function listaGr(d, rel) {
  const c = [{ id: 'resumo', icone: 'layers', nome: 'Resumo', largo: true, html: () => resumoG(html`<div class="g-nums">${d.numeros.map(numG)}</div>`) }];
  (d.alertas || []).forEach(a => c.push({ id: a.k, icone: a.icone, nome: a.titulo, largo: true, html: () => grAlertas({ alertas: [a] }) }));
  d.graficos.filter(g => rel || !g.rel).forEach(g => c.push({ id: g.k, icone: g.icone, nome: g.titulo, html: () => card('g-' + g.k, g.icone, g.titulo, grCorpo(g), 'g-' + g.k) }));
  if (!rel && S.e && S.e.gb && S.e.gb.chave && S.e.gb.cota && S.e.gb.cota.limite) {
    c.push({ id: 'cotas', icone: 'gauge', nome: 'Cotas das integrações', html: () => grCotasApis() });
  }
  // os títulos vêm só com o Mostrar itens ligado (desligado, os de antes ficam apagados até a resposta)
  if (rel) (d.itens || []).forEach(s => c.push({ id: 'itens_' + s.tipo, icone: s.icone, nome: s.nome, largo: true, html: () => relItensHtml(s) }));
  return c;
}
const relItensHtml = s => card('r-' + s.tipo, s.icone, html`${s.nome} <span class="cont">${s.titulos.length}</span>`, html`<ul class="rel-list">${s.titulos.map(t => html`<li><span class="rel-m"><b>${t.nome}${t.ano ? html` <span class="ano">${t.ano}</span>` : ''}</b>${t.categoria ? html`<small><span class="cat-dot" style="${estiloCor(t.cor)}"></span>${t.categoria}</small>` : ''}</span><span class="rel-r${t.visto ? ' visto' : ''}">${t.situacao}${t.ep ? ` · ${emTexto(t.ep)}` : ''}<small>${t.data}</small></span></li>`)}</ul>`, 'r-' + s.tipo);
// A mesma Ordem dos cartões nos Gráficos e no Agora (e no Relatório), cada tela com a sua ordem e os seus escondidos
const cartoesGr = rel => { const d = S.gr.dados; return d && d.numeros[0].valor ? listaGr(d, rel) : []; };
export const ORDEM = {
  graficos: { ordem: 'graficos_ordem', ocultos: 'graficos_ocultos', texto: 'A ordem dos Gráficos e quais cartões aparecem, para todos da casa.', lista: () => cartoesGr(false) },
  relatorio: { ordem: 'relatorio_ordem', ocultos: 'relatorio_ocultos', texto: 'A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.', lista: () => cartoesGr(true) },
  agora: { ordem: 'agora_ordem', ocultos: 'agora_ocultos', texto: 'A ordem do Agora e quais cartões aparecem, para todos da casa.', lista: listaAgora },
};
export function cartoesDe(onde, padrao) {
  const o = ORDEM[onde], c = o.lista(), a = S.e.ajustes, oc = new Set(a[o.ocultos] || []), por = new Map(c.map(x => [x.id, x]));
  return ordenarCartoes(c.map(x => x.id), padrao ? [] : a[o.ordem] || []).map(id => Object.assign(por.get(id), { off: oc.has(id) }));
}
export const botaoOrdem = onde => html`<button type="button" class="ordem-fim" data-a="gr-ordem-abrir" data-v="${onde}">${ic('sliders-horizontal')}Ordem dos cartões</button>`;
// a aba: o Resumo, os alertas e as listas do Relatório na largura toda, os gráficos em mosaico entre eles
function grAba(onde) {
  let h = '', mos = '';
  const fecha = () => { if (mos) h = juntar(h, html`<div class="g-mosaico">${mos}</div>`); mos = ''; };
  cartoesDe(onde).filter(r => !r.off).forEach(r => { if (r.largo) { fecha(); h = juntar(h, r.html()); } else mos = juntar(mos, r.html()); });
  fecha();
  return h || html`<p class="vazio gr-todos-off">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>`;
}
// a janela: a frase, uma linha por cartão (o ícone, o nome, a alça e a chave Mostrar; o desligado, apagado) e, no pé, sempre
// à vista, o Voltar à ordem de sempre (na ordem de sempre, desativado); ele volta só a ordem
export function folhaOrdem(f) {
  const onde = f.onde || 'graficos', rows = cartoesDe(onde), salvo = S.e.ajustes[ORDEM[onde].ordem] || [];
  const linhas = pedacos(rows.map(r => html`<li class="ord-linha${r.off ? ' off' : ''}" data-cartao="${r.id}"><span class="ord-ic" aria-hidden="true">${ic(r.icone)}</span><b class="ord-nome">${r.nome}</b>${rows.length > 1 ? html`<button type="button" class="icbtn grip" data-arrasta="gr" tabindex="-1" aria-label="Arrastar ${r.nome}" title="Arrastar para mudar a ordem">${ic('grip-vertical')}</button>` : ''}<button type="button" class="sw${r.off ? '' : ' on'}" data-a="gr-mostrar" data-v="${r.id}" role="switch" aria-checked="${!r.off}" aria-label="Mostrar ${r.nome}"></button></li>`));
  return { titulo: 'Ordem dos cartões', icone: 'sliders-horizontal', corpo: html`<p class="lead ord-nota">${ORDEM[onde].texto}</p><ol class="ord-lista">${linhas}</ol>`,
    pe: html`<button type="button" class="btn out ord-voltar" data-a="gr-ordem-voltar" ?disabled=${!salvo.length}>${ic('rotate-ccw', 'ic-s')}Voltar à ordem de sempre</button>` };
}
export async function salvarGr(corpo) {
  try { S.e.ajustes = (await api.post('ajustes', corpo)).ajustes; render(); } catch (err) { toast(err.message); }
}
// o cartão solto no lugar de outro; os guardados que a aba não tem agora (outro filtro, o Mostrar itens desligado) continuam depois do mesmo cartão
// de antes (iam para o fim da ordem)
export function soltarCartao(id, para) {
  const onde = (S.folha && S.folha.onde) || 'graficos', chave = ORDEM[onde].ordem;
  const ids = cartoesDe(onde).map(r => r.id), i = ids.indexOf(id), j = ids.indexOf(para);
  if (i < 0 || j < 0 || i === j) return;
  ids.splice(i, 1);
  ids.splice(j, 0, id);
  const salvo = S.e.ajustes[chave] || [], resto = salvo.filter(x => !ids.includes(x));
  const igual = !resto.length && ids.join() === cartoesDe(onde, true).map(r => r.id).join();
  resto.forEach(x => ids.splice(ids.indexOf(salvo[salvo.indexOf(x) - 1]) + 1, 0, x));
  salvarGr({ [chave]: igual ? [] : ids });
}
export function telaGraficos() {
  const alto = topo('Gráficos', comLado() || !guarda() ? '' : 'Mais');  // Na barra, sem o Voltar
  if (S.e.nao_abriu) return pedacos([alto, cardNaoAbriu()]);  // Os zeros de uma casa vazia não são verdade
  carregarGr();
  const d = S.gr.dados, h = pedacos([alto, grFiltros(false)]);
  if (!d) return pedacos([h, grEsperando()]);
  return pedacos([h, d.numeros[0].valor ? pedacos([grAba('graficos'), botaoOrdem('graficos')]) : grVazio()]);
}
// o Relatório (antes «Relatório da jornada»; o modelo é o #/relatorio do InventarIA): o cabeçalho dos relatórios dos apps, os números, os gráficos,
// os títulos de cada tipo (o Mostrar itens) e a marca CorrerIA Code; o PDF sai igual
export const telaRelatorio = () => semFechar(telaRelatorioCorpo);
function telaRelatorioCorpo() {
  const alto = topo('Relatório', comLado() ? '' : 'Mais');
  if (S.e.nao_abriu) return pedacos([alto, cardNaoAbriu()]);
  carregarGr();
  const d = S.gr.dados, h = pedacos([alto, grFiltros(true)]);
  if (!d) return pedacos([h, grEsperando()]);
  const tem = d.numeros[0].valor;
  return pedacos([h, html`<header class="rel-cab">${ICONE_APP}<div class="rel-cab-t"><p class="rel-app"><span class="sb-wm">Odisse<span>IA</span></span> · filmes, séries, jogos e livros</p>
        <h2 class="rel-tit">Relatório</h2><p class="rel-meta">${d.contagem} · ${d.quando}</p></div></header>
      ${tem ? grAba('relatorio') : grVazio()}
      <footer class="rel-marca"><span class="rel-raio" aria-hidden="true">${ic('zap')}</span><span><b class="sb-wm">Correr<span>IA</span> Code</b><small>desenvolvimento de softwares</small></span></footer>`, tem ? botaoOrdem('relatorio') : '']);
}
// no computador, os gráficos (e os cartões do Agora) em duas colunas, em mosaico (o do GerencIA): cada um na coluna mais
// curta, sem buraco; as linhas da grade têm 2 px e cada cartão ocupa as da altura dele; no fim, o último de cada coluna
// estica até o mais comprido
export const MOSAICO_LINHA = 2;
export function mosaicoG() { document.querySelectorAll('#app .g-mosaico').forEach(g => mosaicoGrade(g)); }
let MOS_T = 0;
addEventListener('resize', () => { clearTimeout(MOS_T); MOS_T = setTimeout(mosaicoG, 120); });
