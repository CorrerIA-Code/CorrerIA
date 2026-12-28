/* Os Gráficos. */
import { alca, pedir } from "../api/server.js";
import { grupoUso } from "../components/ai-usage.js";
import { esc, ic } from "../components/icons.js";
import { FALTOU, cardDeNovo, paraVer, usd, veio } from "../components/news-badge.js";
import { FIXOS_CR } from "../components/window.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab } from "../core/theme.js";
import { marcaNome } from "../shared/about.js";
import { IC_MODELO, icLista } from "./boards.js";
import { quadrosOn } from "./find-things.js";
import { cardHojeApps, cardPagina, cardPlacarAgora, naAgora } from "./home.js";
import { cartoesRelatorio } from "./report.js";

let casaLendo = false;
export function carregarCasa(novo) {
  if (casaLendo) return;
  casaLendo = true;
  pedir('casa/graficos' + (novo ? '?novo=1' : ''), { cache: 'no-store', priority: 'low' })
    .then(r => { S.casaG = paraVer(r.graficos || []); S.casaEm = Date.now(); veio('casa'); })
    .catch(err => { S.casaG = S.casaG || []; S.casaEm = Date.now(); FALTOU.casa = err; })
    .finally(() => { casaLendo = false; if (naAgora() || S.tela === 'relatorio') render(); });
}
export const casaErro = () => (FALTOU.casa && !(S.casaG || []).length ? cardDeNovo('casa', 'Não consegui ler os gráficos da casa. ') : '');
export const CASA_IC = { saude_da_casa: 'activity', carga_por_pessoa: 'users', o_que_piorou: 'trending-up', orcamento_realizado: 'wallet', acaba_14_dias: 'hourglass' };
const cgFrase = g => (g.frase ? `<p class="cg-frase s-${esc(g.sinal || 'neutro')}"><i aria-hidden="true"></i><span>${esc(g.frase)}</span></p>` : '');
const cgBarra = (n, max, cls = '') => `<span class="cg-bar${cls ? ` ${cls}` : ''}" aria-hidden="true"><i style="width:${max > 0 ? Math.max(n > 0 ? 3 : 0, Math.round((n / max) * 100)) : 0}%"></i></span>`;
const cgLinha = (x, valor, cls = '') => `<li${cls ? ` class="${cls}"` : ''}><span class="cg-t"><b>${esc(x.titulo)}</b><small>${esc([x.nome, x.detalhe].filter(Boolean).join(' · '))}</small></span><span class="cg-v">${esc(valor)}</span></li>`;
const CASA_CORPO = {
  saude_da_casa: g => `<div class="cg-nota s-${esc(g.sinal)}"><b>${g.nota}</b><span>de 100</span></div>
      <ul class="cg-apps">${g.apps.map(a => `<li><span class="cg-an">${marcaNome(a.nome)}</span>${cgBarra(a.total - a.ruins, a.total, a.ruins ? '' : 'ok')}<small>${a.ruins ? `${a.ruins} de ${a.total} ${a.ruins === 1 ? 'pede' : 'pedem'} atenção` : 'tudo bem'}</small></li>`).join('')}</ul>
      ${g.linhas.length ? `<ul class="cg-lin">${g.linhas.map(x => cgLinha(x, x.valor, 'ruim')).join('')}</ul>` : ''}`,
  carga_por_pessoa: g => {
    const feitas = p => p.numeros.filter(x => x.id === 'feitas_30_dias').reduce((s, x) => s + x.valor, 0);
    const max = Math.max(0, ...g.pessoas.map(feitas));
    return `<ul class="cg-pessoas">${g.pessoas.map(p => `<li${p.atrasadas ? ' class="ruim"' : ''}><span class="cg-pn">${esc(p.nome)}</span>${max ? cgBarra(feitas(p), max) : ''}<small>${esc(p.texto || '')}</small></li>`).join('')}</ul>`;
  },
  o_que_piorou: g => (g.linhas.length ? `<ul class="cg-lin">${g.linhas.map(x => cgLinha({ titulo: x.titulo, nome: x.nome }, `${x.antes} → ${x.agora}`, 'ruim')).join('')}</ul>` : ''),
  orcamento_realizado: g => {
    return `<ul class="cg-orc">${g.linhas.map(x => { const max = Math.max(x.realizado, x.orcamento);
      return `<li class="${x.acima ? 'ruim' : ''}"><span class="cg-on">${esc(x.titulo)}</span><span class="cg-ob" aria-hidden="true"><i style="width:${max ? Math.round((x.realizado / max) * 100) : 0}%"></i><u style="left:${max ? Math.round((x.orcamento / max) * 100) : 0}%"></u></span>
          <small>${esc(x.texto_realizado)} de ${esc(x.texto_orcamento)}${(x.outros || []).map(o => ` · ${esc(o.nome)}: ${esc(o.valor)}`).join('')}</small></li>`; }).join('')}</ul>
        <p class="cg-leg"><i aria-hidden="true"></i>a média do gasto da casa nos 3 últimos meses</p>`;
  },
  acaba_14_dias: g => (g.linhas.length ? `<ul class="cg-lin">${g.linhas.map(x => cgLinha(x, x.valor, x.sinal === 'ruim' ? 'ruim' : '')).join('')}</ul>` : ''),
};
/* O cartão Uso da IA nos Gráficos. Em cima, o custo do mês (com a previsão até o fim do mês), os tokens e os pedidos, e o de hoje; embaixo, o custo
   por app (quem gasta), os tokens por tipo (o que gasta), o custo por IA e o custo por dia (hoje na cor do app). Tudo nas cores do app; os nomes são
   os do Agrupar por do Uso da IA (grupoUso). */
function cardUsoIAG(c) {
  const milT = n => n >= 1e6 ? `${String(Math.round(n / 1e5) / 10).replace('.', ',')} mi` : n >= 1000 ? `${String(Math.round(n / 100) / 10).replace('.', ',')} mil` : String(Math.round(n || 0));
  const tok = t => (t.entrada || 0) + (t.cache_lida || 0) + (t.cache_gravada || 0) + (t.saida || 0);
  const soma = (por, val) => {
    const g = {};
    for (const t of c.tipos) { const k = grupoUso(t.tipo, por, t.ia); g[k] = (g[k] || 0) + val(t); }
    return Object.entries(g).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
  };
  const agora = new Date(), nDias = new Date(agora.getFullYear(), agora.getMonth() + 1, 0).getDate();
  const tokens = c.tipos.reduce((s, t) => s + tok(t), 0), pedidos = c.tipos.reduce((s, t) => s + (t.chamadas || 0), 0);
  const tile = (k, v, s) => `<div class="uso-t din"><span class="k">${k}</span><b>${v}</b>${s ? `<span class="s">${s}</span>` : ''}</div>`;
  const barras = (rot, lin, fmt) => `<ul class="ia-barras" aria-label="${rot}">${lin.map(([k, v]) => `<li><span class="ia-n">${esc(k)}</span>${cgBarra(v, lin[0][1])}<span class="ia-v">${fmt(v)}</span></li>`).join('')}</ul>`;
  const bloco = (titulo, corpo, cls = '') => `<div class="ia-b${cls}"><div class="ia-st">${titulo}</div>${corpo}</div>`;
  const porIA = soma('ia', t => +t.usd || 0), totIA = porIA.reduce((s, [, v]) => s + v, 0) || 1;
  const corIA = k => ({ 'Claude API': 'ia-c', 'Gemini API': 'ia-gem', 'ChatGPT API': 'ia-gpt' })[k] || 'ia-o';
  return `<section class="card ag-casa ag-ia" id="cg-uso-ia">${cab('sparkles', 'Uso da IA')}
      <div class="uso-ts ia-ts">${tile('Custo do mês', usd(c.mes), `previsão: ${usd(c.mes / agora.getDate() * nDias)}`)}${tile('Tokens do mês', milT(tokens), `${pedidos} ${pedidos === 1 ? 'pedido' : 'pedidos'}`)}${tile('Hoje', usd(c.hoje), `7 dias: ${usd(c.semana)}`)}</div>
      <div class="ia-graf">
        ${bloco('Custo por app', barras('Custo por app', soma('app', t => +t.usd || 0), usd))}
        ${bloco('Custo por IA', `<div class="ia-div" aria-hidden="true">${porIA.map(([k, v]) => `<i class="${corIA(k)}" style="flex:${Math.max(1, Math.round(v / totIA * 100))}"></i>`).join('')}</div>
          <ul class="ia-leg">${porIA.map(([k, v]) => `<li><i class="${corIA(k)}" aria-hidden="true"></i>${esc(k)} · ${usd(v)} (${Math.round(v / totIA * 100)}%)</li>`).join('')}</ul>`)}
        ${/* Na largura do cartão */
        bloco('Tokens por tipo', barras('Tokens por tipo', soma('tipo', tok), milT), ' ia-larga')}
      </div></section>`;
}
export function cardCasaG(g) {  // 1.124.0 (o cardCasa é o da Casa nas Configurações)
  const corpo = g.vazio ? g.vazio.map(v => `<p class="cg-vazio">${ic('info', 'ic-s')}${esc(v)}</p>`).join('') : `${cgFrase(g)}${(CASA_CORPO[g.id] || (() => ''))(g)}`;
  return `<section class="card ag-casa" id="cg-${esc(g.id)}">${cab(CASA_IC[g.id] || 'chart', esc(g.titulo))}${corpo}
      ${(g.faltam || []).map(v => `<p class="cg-falta">${ic('info', 'ic-s')}${esc(v)}</p>`).join('')}</section>`;
}
// O gráfico da casa que também é um quadro ligado (Saúde, O que piorou, O que acaba, Orçamento) aparece uma vez só
const CASA_QUADRO = { saude_da_casa: 'saude', o_que_piorou: 'piorou', acaba_14_dias: 'acaba', orcamento_realizado: 'orcamento' };
/* A Ordem dos cartões no fim dos Gráficos, como a do ResolvIA. Os cartões (Hoje nos apps, os quadros e os gráficos da casa) vêm na ordem guardada
   (graficos.ordem, a mesma para a casa toda; vazia, a de sempre; um cartão novo entra no lugar de sempre). A chave Mostrar de um quadro é a dele nos
   Quadros (ligada); a de Hoje nos apps e a de um gráfico da casa, graficos.ocultos. */
export function ordenarCartoes(rows, salvo) {
  const pos = new Map(salvo.map((id, i) => [id, i]));
  const out = rows.filter(r => pos.has(r.id)).sort((a, b) => pos.get(a.id) - pos.get(b.id));
  rows.forEach((r, i) => { if (!pos.has(r.id)) out.splice(Math.min(i, out.length), 0, r); });
  return out;
}
/* A ordem que se grava leva também o cartão que não está na janela agora (sem dado, os Quadros desligados): ele continua depois do mesmo vizinho.
   Antes, arrastar outro tirava esse da ordem. O quadro apagado sai. */
export function ordemInteira(ids, salvo) {
  const tudo = [...ids], ha = id => !id.startsWith('q:') || S.e.quadro.listas.some(l => 'q:' + l.id === id);
  salvo.forEach((id, i) => {
    if (tudo.includes(id) || !ha(id)) return;
    let antes = i - 1;
    while (antes >= 0 && !tudo.includes(salvo[antes])) antes -= 1;
    tudo.splice(antes < 0 ? 0 : tudo.indexOf(salvo[antes]) + 1, 0, id);
  });
  return tudo;
}
/* A mesma janela para os Gráficos e o Relatório: o que cada um ordena, a ordem guardada e as chaves dela no config */
export const ORDEM = {
  gr: { diz: 'A ordem dos Gráficos e quais cartões aparecem, para todos da casa.', rows: e => (S.ag ? cartoesGraficos(e, S.ag) : []), abrindo: () => !S.ag, de: e => e.graficos || {}, ordem: 'graficos_ordem', ocultos: 'graficos_ocultos' },
  rel: { diz: 'A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.', rows: e => (S.rel.dados ? cartoesRelatorio(e, S.rel.dados) : []), abrindo: () => !S.rel.dados, de: e => e.relatorio || {}, ordem: 'relatorio_ordem', ocultos: 'relatorio_ocultos' },
};
export const SEM_CARTOES = 'Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.';
export const botaoOrdem = g => `<button type="button" class="ordem-fim" data-a="${g}-ordem-abrir">${ic('sliders-horizontal')}Ordem dos cartões</button>`;
export function ordemCorpo(g, e) {
  const O = ORDEM[g], rows = O.rows(e);
  // O Voltar sempre à vista (preso no fim da janela); na ordem de sempre, apagado
  return `<p class="lead gr-nota">${O.diz}</p>
        ${O.abrindo() ? '<p class="vazio">Abrindo…</p>' : ''}<ol class="gr-ordem">${rows.map((r, i) => `<li class="gr-linha${r.off || r.sub ? ' off' : ''}" data-ordem="${i}" data-cartao="${esc(r.id)}"><span class="rot-ic">${ic(r.ic)}</span>
          <div class="gr-nome"><b>${esc(r.nome)}</b>${r.sub || r.nota ? `<small>${r.sub || r.nota}</small>` : ''}</div>${rows.length > 1 ? alca(g, r.nome) : ''}
          <button class="sw${r.off ? '' : ' on'}" data-a="${g}-mostrar" data-v="${esc(r.id)}" role="switch" aria-checked="${!r.off}" aria-label="Mostrar ${esc(r.nome)}"></button></li>`).join('')}</ol>
        <div class="jn-pe"><button class="btn out gr-voltar" data-a="${g}-ordem-voltar"${(O.de(e).ordem || []).length ? '' : ' disabled'}>${ic('rotate-ccw', 'ic-s')}Voltar à ordem de sempre</button></div>`;
}
export function cartoesGraficos(e, A) {
  const G = e.graficos || { ordem: [], ocultos: [] }, oc = new Set(G.ocultos), rows = [];
  if (A.apps.length || A.sem_resposta) rows.push({ id: 'hoje', ic: 'layers', nome: 'Hoje nos apps', off: oc.has('hoje'), html: () => cardHojeApps(A) });
  const pags = new Map(A.paginas.filter(p => !p.fixo).map(p => [p.id, p]));
  const pag = p => () => (p.placar ? cardPlacarAgora(p) : cardPagina(p));
  const listas = quadrosOn(e) ? e.quadro.listas.filter(l => !FIXOS_CR.includes(l.pronta)) : [];
  listas.forEach(l => {
    const p = pags.get(l.id);
    rows.push({ id: 'q:' + l.id, ic: icLista(l), nome: l.nome, off: !l.ligada, sub: l.ligada && !p ? 'Sem nada agora' : '', html: p ? pag(p) : null });
  });
  // A página que ainda não está nas listas (a leitura do Agora chegou antes do config) aparece, depois dos quadros
  pags.forEach(p => { if (!listas.some(l => l.id === p.id)) rows.push({ id: 'q:' + p.id, ic: IC_MODELO[p.id] || 'gauge', nome: p.titulo, off: false, sub: '', html: pag(p) }); });
  // Os da casa, no fim (de início); só os porquês (nenhum gráfico com números) não tiram o caminho para os Quadros
  if (e.apps.length && (A.apps.length || pags.size || (S.casaG || []).some(g => !g.vazio))) {
    (S.casaG || []).filter(g => !A.paginas.some(p => p.id === CASA_QUADRO[g.id])).forEach(g => {
      rows.push({ id: 'casa:' + g.id, ic: CASA_IC[g.id] || 'chart', nome: g.titulo, off: oc.has('casa:' + g.id), html: () => cardCasaG(g) });
    });
  }
  // Aparece direto nos Gráficos (sem duplicar se o quadro Cotas já estiver ligado)
  if (A.cotas && !pags.has('cotas')) rows.push({ id: 'cotas', ic: 'gauge', nome: 'Cotas das integrações', off: oc.has('cotas'), html: () => cardPagina(A.cotas) });
  // O Uso da IA, com o custo do mês; sem custo neste mês, sem o cartão
  const ci = e.custo_ia;
  if (ci && ci.mes > 0 && (ci.tipos || []).length) rows.push({ id: 'uso_ia', ic: 'sparkles', nome: 'Uso da IA', off: oc.has('uso_ia'), html: () => cardUsoIAG(ci) });
  return ordenarCartoes(rows, G.ordem);
}
