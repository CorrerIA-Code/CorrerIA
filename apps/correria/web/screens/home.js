/* A tela Agora. */
import { pedir } from "../api/server.js";
import { linhasModelos } from "../components/ai-card.js";
import { maiuscula } from "../components/ai-usage.js";
import { ic } from "../components/icons.js";
import { FALTOU, LIGAR_APPS, cardDeNovo, paraVer, veio } from "../components/news-badge.js";
import { linhaBackup, linhaGoogle, linhaUrgente } from "../components/quota.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { cab, dobrarTudoBt } from "../core/theme.js";
import { PRODUTOS, marcaNome } from "../shared/about.js";
import { emTexto, html, nothing, pedacos, svg } from "../shared/lit.js";
import { PALETA } from "../shared/palette.js";
import { airText, isAirBad } from "./settings-services.js";
import { toast } from "../shared/toast.js";
import { botaoAdicionar, botaoProcurar } from "./add-menu.js";
import { IC_FIXO, IC_MODELO } from "./boards.js";
import { SEM_CARTOES, botaoOrdem, carregarCasa, cartoesGraficos, casaErro } from "./charts.js";
import { botaoCheia } from "./chat.js";
import { quadrosOn } from "./find-things.js";
import { cardGov } from "./gov-emails.js";
import { eyebrowApp, tituloTela, topoTela } from "./more.js";
import { iaOn } from "./rounds-ask.js";
import { avisoDados, pendentes } from "./settings.js";

/* ----------: a tela Agora. Sem a IA, é onde o app abre; com ela, a primeira linha do Mais. No alto, Hoje nos apps (a ferramenta agora de cada app);
   depois as listas ligadas do Quadro, as mesmas da Tela cheia (o Tempo, a energia, o Placar e as listas de sensores). Lê de novo a cada 30 s. */
const AGORA_MS = 30000;
let agoraLendo = false, agTentou = 0;
export function carregarAgora(novo) {
  if (agoraLendo) return;
  agoraLendo = true; agTentou = Date.now();
  pedir('agora' + (novo ? '?novo=1' : ''), { cache: 'no-store', priority: 'low' })
    .then(r => { S.ag = paraVer(r); S.agEm = Date.now(); veio('agora'); })
    .catch(err => { if (S.ag && !FALTOU.agora) toast(err.message); FALTOU.agora = err; })  // Com os de antes na tela, avisa uma vez
    .finally(() => { agoraLendo = false; if (naAgora()) render(); });
}
export const naAgora = () => !!S.e && (S.tela === 'agora' || (!S.tela && !iaOn(S.e)));
// pelo id (resolvia) ou pelo nome (ResolvIA); as etapas e as ferramentas da casa vêm com o nome Home Assistant. O InventarIA se apresenta como
// 'inventario', o id de sempre, e a tabela tem a pasta dele
export const icApp = id => {
  const n = id === 'inventario' ? 'inventaria' : String(id || '-').toLowerCase();
  return ['casa', 'home assistant'].includes(n) ? 'casa' : (PRODUTOS.find(p => p[0].toLowerCase() === n || p[1].toLowerCase().startsWith(n)) || [])[2] || 'layers';
};
// De, a escala da linha (a bateria e a umidade vão de 0 a 100), em vez do maior do quadro
const barra = (n, max, de) => { const t = de > 0 ? de : max; return n != null && t > 0 ? html`<span class="ag-bar" aria-hidden="true"><i style="width:${Math.max(2, Math.min(100, Math.round((n / t) * 100)))}%"></i></span>` : ''; };
// O que é cada linha (o tipo que o app manda no agora) vira o ícone; sem o tipo (um app de antes), o ícone do app
const TIPO_IC = { remedio: 'pill', rotina: 'spray-can', conta: 'receipt', manutencao: 'wrench', evento: 'calendar', tarefa: 'list-checks',
  lista: 'list-checks', compras: 'cart', repor: 'refresh', consumivel: 'package', garantia: 'shield', fatura: 'mail', aviso: 'alert',
  beneficio: 'gift', oportunidade: 'chart', saldo: 'wallet', bloco: 'book-open', serie: 'tv', filme: 'clapperboard', jogo: 'gamepad', livro: 'book',
  horas: 'clock', nota: 'receipt', novidade: 'sparkles', recall: 'alert' };
export function cardHojeApps(A) {
  const app = a => html`<div class="ag-app" data-app="${a.app}"><div class="ag-app-h"><span class="rot-ic">${ic(icApp(a.app))}</span><b>${marcaNome(a.nome)}</b></div>
      <ul class="ag-linhas">${a.linhas.map(l => html`<li class=${l.tom || nothing}><span class="ag-l-ic" aria-hidden="true">${ic(TIPO_IC[l.tipo] || icApp(a.app))}</span><span class="ag-t">${l.texto}</span>${l.detalhe ? html`<small>${l.detalhe}</small>` : ''}</li>`)}</ul>
      ${a.total > a.linhas.length ? html`<p class="ag-mais">e mais ${a.total - a.linhas.length}</p>` : ''}</div>`;
  // Em duas colunas no computador (.duas). O app que não respondeu aparece com uma frase, em vez de sumir
  const falta = A.sem_resposta ? html`<p class="cg-${A.apps.length ? 'falta' : 'vazio'}">${ic('info', 'ic-s')}${A.sem_resposta}</p>` : '';
  return html`<section class="card" id="ag-apps">${cab('layers', 'Hoje nos módulos')}
      ${A.apps.length ? html`<div class="ag-apps-cols${A.apps.length > 1 ? ' duas' : ''}">${A.apps.map(app)}</div>` : ''}${falta}</section>`;
}
/* O desenho do placar da CronologIA (o _renderPlacarNow): com duas pessoas, o duelo (a barra de cabo de guerra e a coroa em quem está na
   frente); com mais, o ranking. Uma cor do CorrerIA por pessoa, na ordem da CronologIA. O compacto: o ranking, sem a linha de baixo nem
   o prêmio */
const COR_PESSOA = ['var(--accent)', '#5b8def', '#3fbf8f', '#b07cf0', '#e86f9a', '#4fb3d9', '#d9a441', '#8a94a2'];
export function cardPlacarAgora(p) {
  const P = p.placar, comp = p.tamanho === 'compacto', cor = i => COR_PESSOA[i % COR_PESSOA.length];
  const gente = P.pessoas.map((x, i) => ({ ...x, i })), ord = [...gente].sort((a, b) => b.pontos - a.pontos);
  const lider = /^(empate|ningu)/i.test(P.lider || '') ? '' : P.lider || '';
  const av = (x, grande) => html`<span class="pl-av${grande ? ' xl' : ''}" aria-hidden="true">${(x.nome.trim()[0] || '?').toUpperCase()}${grande && x.nome === lider ? html`<span class="pl-coroa">${ic('coroa')}</span>` : ''}</span>`;
  let corpo;
  if (!comp && gente.length === 2) {
    const [a, b] = gente, lo = Math.min(0, a.pontos, b.pontos), vao = a.pontos - lo + (b.pontos - lo), parte = vao ? (a.pontos - lo) / vao : 0.5;
    const lado = x => html`<div class="pl-lado${x.nome === lider ? ' lider' : ''}" style="--c:${cor(x.i)}">${av(x, true)}<b class="pl-nome">${x.nome}</b><span class="pl-pts">${String(x.pontos)}</span></div>`;
    corpo = html`<div class="pl-duelo">${lado(a)}<span class="pl-x" aria-hidden="true">×</span>${lado(b)}</div>
        <div class="pl-cabo" style="--a:${cor(0)};--b:${cor(1)}" role="img" aria-label="${a.nome} ${a.pontos} pontos, ${b.nome} ${b.pontos} pontos"><span style="width:${(parte * 100).toFixed(1)}%"></span></div>`;
  } else {
    const max = Math.max(1, ...gente.map(x => x.pontos));
    corpo = html`<ul class="pl-rank">${ord.map((x, n) => html`<li class=${x.nome === lider ? 'lider' : nothing} style="--c:${cor(x.i)}"><span class="pl-n">${n + 1}</span>${av(x)}<span class="pl-m"><b>${x.nome}</b><span class="pl-bar" aria-hidden="true"><i style="width:${Math.max(0, (x.pontos / max) * 100).toFixed(1)}%"></i></span></span><span class="pl-pts">${String(x.pontos)}</span></li>`)}</ul>`;
  }
  const dif = ord[1] ? ord[0].pontos - ord[1].pontos : 0;
  const pe = comp ? '' : lider ? html`${ic('coroa', 'ic-s')}<span><b>${lider}</b> na frente${dif > 0 ? ` por ${dif} ${dif === 1 ? 'ponto' : 'pontos'}` : ''}</span>`
    : /^empate/i.test(P.lider || '') ? html`<span>Empatados</span>` : /^ningu/i.test(P.lider || '') ? html`<span>Ninguém pontuou</span>` : '';
  return html`<section class="card ag-pag${comp ? ' compacto' : ''}" id="ag-${p.id}">${cab('trofeu', p.titulo, P.periodo ? html`<small class="ag-sub">${P.periodo}</small>` : '')}
      ${corpo}${pe ? html`<p class="pl-pe">${pe}</p>` : ''}${P.premio && !comp ? html`<p class="ag-premio">${ic('trofeu', 'ic-s')}${P.premio}</p>` : ''}</section>`;
}
// A condição do Home Assistant vira o ícone; de noite, o céu limpo é a lua
const TEMPO_IC = { sunny: 'sun', 'clear-night': 'moon', partlycloudy: 'cloud-sun', cloudy: 'cloud', fog: 'cloud-fog', rainy: 'cloud-rain',
  pouring: 'cloud-rain', 'lightning-rainy': 'cloud-lightning', lightning: 'cloud-lightning', snowy: 'cloud-snow', 'snowy-rainy': 'cloud-snow',
  hail: 'cloud-snow', windy: 'wind', 'windy-variant': 'wind', exceptional: 'alert' };
const grau = n => (n == null ? '' : `${n}°`);
function cardTempo(p) {
  const T = p.tempo, a = T.agora, hoje = T.dias[0] && T.dias[0].nome === 'Hoje' ? T.dias[0] : null;
  const extra = [a.sensacao != null && a.sensacao !== a.temp ? `Sensação de ${a.sensacao}°` : '', a.umidade != null ? `Umidade ${a.umidade}%` : '',
    a.vento != null ? `Vento ${a.vento} ${emTexto(a.vento_un || 'km/h')}` : ''].filter(Boolean);
  const dia = d => html`<li class=${d.chuva >= 50 ? 'chove' : nothing}><span class="tp-dia">${d.curto}</span><span class="tp-dic" title="${d.texto}">${ic(TEMPO_IC[d.cond] || 'cloud')}</span>
        <span class="tp-mx">${grau(d.max)}</span><span class="tp-mn">${grau(d.min)}</span><span class="tp-ch">${d.chuva ? html`${ic('droplet', 'ic-s')}${d.chuva}%` : ''}</span></li>`;
  return html`<section class="card ag-pag ag-tempo" id="ag-${p.id}">${cab(TEMPO_IC[a.cond] || 'sun', p.titulo)}
      <div class="tp-agora"><span class="tp-ic" aria-hidden="true">${ic(TEMPO_IC[a.cond] || 'cloud')}</span>
        <div class="tp-num"><b>${a.temp != null ? html`${a.temp}<small>${T.un}</small>` : '–'}</b><span>${a.texto}</span></div>
        ${hoje && (hoje.max != null || hoje.min != null) ? html`<div class="tp-hoje"><span aria-label="Máxima">${ic('seta-cima', 'ic-s')}${grau(hoje.max)}</span><span class="mn" aria-label="Mínima">${ic('seta-baixo', 'ic-s')}${grau(hoje.min)}</span>${hoje.chuva ? html`<span class="ch">${ic('droplet', 'ic-s')}${hoje.chuva}%</span>` : ''}</div>` : ''}</div>
      ${extra.length ? html`<p class="tp-extra">${extra.join(' · ')}</p>` : ''}
      ${T.ar ? html`<p class="tp-air${isAirBad(T.ar) ? ' bad' : ''}">${ic('wind', 'ic-s')}<span>Ar: <b>${airText(T.ar)}</b>${T.ar.evitar ? html`<small>${T.ar.evitar}</small>` : ''}</span></p>` : ''}
      ${T.dias.length > 1 ? html`<ul class="tp-dias" style="--n:${T.dias.length}">${T.dias.map(dia)}</ul>` : ''}</section>`;
}
/* A rosca com o total no meio e, ao lado (embaixo no celular), cada parte com a cor, os watts e a porcentagem do total. O que não coube nas linhas
   (os menores) vira «Outros», em cinza. A cor de cada parte vem da ordem dos nomes, para não pular de cor quando o gasto muda. */
const EN_CORES = ['ouro', 'turquesa', 'coral', 'indigo', 'verde', 'rosa', 'azul', 'laranja', 'lilas', 'menta', 'vermelho']
  .map(id => PALETA.find(c => c.id === id));
const fmtW = w => (w >= 1000 ? `${(w / 1000).toFixed(2).replace('.', ',')} kW` : `${Math.round(w)} W`);
function cardEnergia(p) {
  const E = p.energia, partes = p.linhas.filter(l => !l.destaque && l.n > 0).map(l => ({ nome: l.nome, valor: l.valor, n: l.n, outros: l.nome === 'Outros' }));
  const soma = partes.reduce((t, l) => t + l.n, 0), total = Math.max(E.total || 0, soma), fora = total - soma;
  if (fora >= Math.max(1, total * 0.005)) {
    const o = partes.find(l => l.outros);
    if (o) { o.n += fora; o.valor = fmtW(o.n); } else partes.push({ nome: 'Outros', valor: fmtW(fora), n: fora, outros: true });
  }
  partes.sort((x, y) => (x.outros - y.outros) || (y.n - x.n));
  const nomes = partes.filter(l => !l.outros).map(l => l.nome).sort((a, b) => a.localeCompare(b, 'pt'));
  const cor = l => (l.outros ? 'var(--muted)' : EN_CORES[nomes.indexOf(l.nome) % EN_CORES.length].fill);
  const R = 52, C = 2 * Math.PI * R, vao = partes.length > 1 ? 2.2 : 0;
  let ini = 0;
  const arcos = total > 0 ? pedacos(partes.map(l => {
    const tam = (l.n / total) * C, d = Math.max(0.6, tam - vao);
    const arco = svg`<circle cx="64" cy="64" r="${R}" stroke="${cor(l)}" stroke-dasharray="${d.toFixed(2)} ${C.toFixed(2)}" stroke-dashoffset="${(-ini).toFixed(2)}"><title .textContent=${`${l.nome}: ${l.valor}`}></title></circle>`;
    ini += tam;
    return arco;
  })) : '';
  const pct = l => { const v = (l.n / total) * 100; return v >= 10 || v === 0 ? `${Math.round(v)}%` : `${v.toFixed(1).replace('.', ',')}%`; };
  const [num, un] = String(E.valor || fmtW(total)).split(' ');
  return html`<section class="card ag-pag ag-en" id="ag-${p.id}">${cab('zap', p.titulo)}
      <div class="en-dist">
        <div class="en-rosca" role="img" aria-label="${p.titulo}: ${E.valor || fmtW(total)}">
          <svg viewBox="0 0 128 128" aria-hidden="true"><circle class="en-trilho" cx="64" cy="64" r="${R}"/>${arcos}</svg>
          <div class="en-centro"><b>${num}<small>${un || ''}</small></b><span>agora</span></div>
        </div>
        <ul class="en-leg">${partes.map(l => html`<li class=${l.outros ? 'outros' : nothing}><i style="--c:${cor(l)}"></i><span class="en-n">${l.nome}</span><b>${l.valor}</b><span class="en-p">${pct(l)}</span>
          <span class="en-bar" aria-hidden="true"><s style="--c:${cor(l)};width:${Math.max(1.5, Math.round((l.n / total) * 1000) / 10)}%"></s></span></li>`)}</ul>
      </div></section>`;
}
export const urlFoto = id => new URL('api/fotos/' + id, location.href).pathname;  // A cópia de uma foto do quadro Fotos
const FOTO_EXEMPLO = html`<svg class="qp-foto" viewBox="0 0 320 180" aria-hidden="true"><rect width="320" height="180" fill="#8fc7e8"/><circle cx="246" cy="46" r="20" fill="#ffd76a"/><path d="M0 132 78 62l54 50 44-36 144 84v20H0z" fill="#5c8f7b"/><path d="M0 150c70-22 150-18 320 6v24H0z" fill="#3f6f57"/></svg>`;
export function cardPagina(p) {
  if (p.fotos) return html`<section class="card ag-pag" id="ag-${p.id}">${cab('image', p.titulo)}${p.fotos.uma ? html`<img class="qp-foto" src="${urlFoto(p.fotos.uma)}" alt="Uma foto do álbum">` : FOTO_EXEMPLO}</section>`;  // Só a Prévia
  if (p.nasa) return html`<section class="card ag-pag" id="ag-${p.id}">${cab('image', p.titulo)}${p.nasa.id ? html`<img class="qp-foto" src="${urlFoto(p.nasa.id)}" alt="${p.nasa.titulo}"><p class="qp-legenda"><b>${p.nasa.titulo}</b>${p.nasa.credito ? html`<small>Crédito: ${p.nasa.credito}</small>` : ''}</p>` : FOTO_EXEMPLO}</section>`;
  if (p.tempo && p.tempo.agora) return cardTempo(p);
  if (p.energia && p.linhas.some(l => l.n > 0)) return cardEnergia(p);
  const ns = p.linhas.filter(l => l.n != null).map(l => l.n), max = ns.length ? Math.max(...ns) : 0;
  const icone = p.id === 'tempo' ? 'sun' : p.id === 'energia' || p.id === 'comodos' ? 'zap' : IC_MODELO[p.id] || IC_FIXO[p.id] || 'gauge';  // O do quadro pronto
  if (p.estilo === 'cartoes' || (p.estilo === 'proprio' && p.vis === 'cartoes')) return html`<section class="card ag-pag" id="ag-${p.id}">${cab(icone, p.titulo)}${cartoesQd(p)}</section>`;
  if (p.estilo === 'proprio' && VIS_DESENHO[p.vis]) return html`<section class="card ag-pag vis-pag" id="ag-${p.id}">${cab(icone, p.titulo)}${VIS_DESENHO[p.vis](p)}</section>`;
  return html`<section class="card ag-pag" id="ag-${p.id}">${cab(icone, p.titulo)}
      <dl class="ag-qd${p.colunas > 1 ? ' cols' : ''}" style="--c:${p.colunas || 1}">${p.linhas.map(l => html`<div class="${l.destaque ? 'big' : ''}"><dt>${l.nome}</dt><dd>${valorQd(l)}</dd>${barra(l.n, max, l.de)}</div>`)}</dl></section>`;
}
/* A linha com partes (o Clima da casa) leva o ícone de cada uma (PARTE_IC); sem partes, o valor em texto */
const PARTE_IC = { temperatura: 'thermometer', umidade: 'droplet' };
/* O modo Cartões: cada linha vira um cartão com o ícone (o da linha, cartao.ic, ou o do quadro, p.ic), o nome, o grande (a temperatura,
   a bateria; sem ele, um valor curto) e o pequeno; a linha em destaque fica em cima, como o resumo. O ícone se mexe, a não ser com o
   «reduzir movimento» do aparelho. */
const CARTAO_IC = { ...TIPO_IC, frio: 'snowflake', calor: 'sun', seco: 'droplet', vento: 'wind', auto: 'refresh', ligado: 'wind',
  temperatura: 'thermometer', umidade: 'droplet', luz: 'luz', porta: 'lock', trava: 'lock', bateria: 'battery', tocando: 'tv',
  sem_sinal: 'unlink', atualizar: 'refresh', combustivel: 'fuel', dinheiro: 'wallet', entrada: 'entra', saida: 'sai', energia: 'zap', sensor: 'gauge', voo: 'plane' };
const noResumo = l => (l.valor ? html`<span>${l.nome}</span><b>${l.valor}</b>` : html`<b>${l.nome}</b>`);  // O resumo que é uma frase só (as Cotas)
function cartoesQd(p) {
  const destaque = p.linhas.filter(l => l.destaque), resto = p.linhas.filter(l => !l.destaque);
  const letras = v => v.length + (v.match(/[mw%]/gi) || []).length / 2; // as largas (o W, o m e o %) contam por uma e meia
  const curto = l => String(l.valor || '').length <= (/^-?R\$/.test(l.valor) ? 13 : 10), grandeDe = l => String((l.cartao || {}).grande || (curto(l) ? l.valor || '' : ''));
  const um = l => {
    const c = l.cartao || {}, k = CARTAO_IC[c.ic] ? c.ic : p.ic;
    const grande = grandeDe(l), pequeno = c.pequeno || (curto(l) ? '' : l.valor);
    return html`<div class="qd-card${l.tom ? ` ${l.tom}` : ''}${k ? ` ic-${k}` : ''}"><span class="qd-c-ic" aria-hidden="true">${ic(CARTAO_IC[k] || 'gauge')}</span>
        <span class="qd-c-n">${l.nome}</span>${grande ? html`<b class="qd-c-g">${grande}</b>` : ''}${c.titulo ? html`<span class="qd-c-t">${c.titulo}</span>` : ''}
        ${pequeno ? html`<span class="qd-c-p">${pequeno}</span>` : ''}</div>`;
  };
  return html`${destaque.map(l => html`<p class="qd-c-resumo">${noResumo(l)}</p>`)}
      <div class="qd-cards" style="--c:${p.colunas || 2};--n:${Math.max(4, ...resto.map(l => letras(grandeDe(l))))}">${resto.map(um)}</div>`;
}
/* O desenho próprio de cada quadro pronto (estilo proprio; o servidor diz qual, vis). numeros: cada valor grande num quadrinho; barras:
   quanto cada um; estado: o que está ligado, aberto ou em casa; agenda: a hora à esquerda e a linha do dia; lista: o que fazer, com a
   faixa da cor do prazo; capas: os filmes, as séries, os jogos e os livros. O mesmo desenho está na Tela cheia (o _pnProprio da
   CronologIA): mudou aqui, muda lá. */
const VIS_ALERTA = /destrancad|abert[ao]|desarmad|vazamento|fumaça|monóxido|sem resposta|regar|fraca|atrasad/i;
// O que está seguro ou em paz fica verde (trancado, fechado, armado, em casa, nenhum); destrancado e desarmado não entram (a letra antes)
const VIS_OK = /(^|[^\p{L}])(trancad|fechad|armad|em casa|tudo certo|nenhum)/iu;
const visSegs = v => String(v || '').split(' · ').map(x => x.trim()).filter(Boolean);
const visResumo = p => pedacos(p.linhas.filter(l => l.destaque).map(l => html`<p class="vis-hero">${noResumo(l)}</p>`));
const visIc = (l, p) => { const k = (l.cartao && CARTAO_IC[l.cartao.ic]) ? l.cartao.ic : p.ic; return CARTAO_IC[k] || 'gauge'; };
const visCor = nome => { let h = 0; for (const ch of String(nome)) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return EN_CORES[h % EN_CORES.length].fill; };
const visIniciais = nome => String(nome).replace(/^(o|a|os|as)\s+/i, '').split(/\s+/).filter(w => /^[\p{L}\p{N}]/u.test(w)).slice(0, 2).map(w => w[0].toUpperCase()).join('');
const VIS_DESENHO = {
  numeros: p => {
    const um = l => {
      const ps = Array.isArray(l.partes) ? l.partes.filter(x => x && x.texto) : [], sg = visSegs(l.valor), c = l.cartao || {};
      const grande = c.grande || (ps[0] && ps[0].texto) || sg[0] || '', resto = c.pequeno || (ps.length ? ps.slice(1).map(x => x.texto) : sg.slice(1)).join(' · ');
      /* a letra pelo tamanho do número: o mais comprido do quadro cabe na largura do quadrinho (--k em cqi), e todos ficam do
         mesmo tamanho; o resumo, sozinho na largura toda */
      const k = l.destaque ? Math.min(40, Math.floor(190 / Math.max(4, grande.length))) : 0;
      return html`<div class="vis-n${l.destaque ? ' hero' : ''}${l.tom ? ` ${l.tom}` : ''}" style=${k ? `--k:${k}` : nothing}><span class="vis-n-t">${ic(visIc(l, p), 'ic-s')}<span>${l.nome}</span></span>
          <span class="vis-n-c"><b class="vis-n-g">${grande}</b>${resto ? html`<small>${resto}</small>` : ''}</span></div>`;
    };
    const grandes = p.linhas.filter(l => !l.destaque).map(l => { const ps = Array.isArray(l.partes) ? l.partes.filter(x => x && x.texto) : [];
      return String((l.cartao && l.cartao.grande) || (ps[0] && ps[0].texto) || visSegs(l.valor)[0] || ''); });
    const k = Math.min(40, Math.floor(190 / Math.max(4, ...grandes.map(g => g.length))));
    return html`<div class="vis-num" style="--k:${k}">${p.linhas.map(um)}</div>`;
  },
  /* De, a escala da linha (a bateria, a umidade: de 0 a 100); ref, a marca de outro dia (o de ontem dos medidores), que entra na escala: um medidor
     só não enche mais a barra toda */
  barras: p => {
    const num = v => typeof v === 'number' && v >= 0;
    const ls = p.linhas.filter(l => !l.destaque), ns = ls.filter(l => num(l.n)).map(l => Math.max(l.n, num(l.ref) ? l.ref : 0)), max = ns.length ? Math.max(...ns) : 0;
    const pc = (v, t) => Math.min(100, Math.round((v / t) * 100));
    return html`${visResumo(p)}<ul class="vis-bar">${ls.map((l, k) => { const sg = visSegs(l.valor), t = l.de > 0 ? l.de : max;
      return html`<li class="${l.tom || ''}"><span class="vis-b-l"><span>${l.nome}</span><b>${sg[0] || ''}</b></span>${sg.length > 1 ? html`<small>${maiuscula(sg.slice(1).join(' · '))}</small>` : ''}
          ${num(l.n) && t > 0 ? html`<span class="vis-b-t" aria-hidden="true"><i style="--c:${l.tom === 'atrasado' ? 'var(--danger)' : EN_CORES[k % EN_CORES.length].fill};width:${Math.max(2, pc(l.n, t))}%"></i>${num(l.ref) ? html`<u style="left:${pc(l.ref, t)}%"></u>` : ''}</span>` : ''}</li>`; })}</ul>`;
  },
  estado: p => {
    const ls = p.linhas.filter(l => !l.destaque);
    // O tom que o servidor manda decide (o Tocando agora manda o dele: o nome da música não é alerta); sem ele, as palavras: o alerta em vermelho, o
    // seguro em verde, o resto na cor do app
    const um = l => { const tom = l.tom || (VIS_ALERTA.test(`${l.nome} ${l.valor}`) ? 'atrasado' : VIS_OK.test(l.valor) ? 'hoje' : '');
      return html`<li class="${tom === 'atrasado' ? 'alerta' : tom === 'hoje' ? 'ok' : ''}"><i class="vis-dot" aria-hidden="true"></i><span><b>${l.nome}</b>${l.valor ? html`<small>${l.valor}</small>` : ''}</span></li>`; };
    const resumo = pedacos(p.linhas.filter(l => l.destaque).map(l => { const alerta = VIS_ALERTA.test(l.valor) && !/tudo|nenhum|em dia/i.test(l.valor);
      return html`<p class="vis-hero${ls.length ? '' : ' so'}${alerta ? ' alerta' : ''}"><span>${ls.length ? '' : ic(alerta ? 'alert' : 'check', 'ic-s')}${l.nome}</span><b>${l.valor}</b></p>`; }));
    return pedacos([resumo, ls.length ? html`<ul class="vis-est">${ls.map(um)}</ul>` : '']);
  },
  agenda: p => html`${visResumo(p)}<ol class="vis-ag">${p.linhas.filter(l => !l.destaque).map(l => { const sg = visSegs(l.valor), h = String(sg[0] || '').replace(/^às\s+/i, '');
    return html`<li class="${l.tom || ''}"><span class="vis-ag-h">${h}</span><i class="vis-ag-p" aria-hidden="true"></i><span class="vis-ag-t"><b>${l.nome}</b>${sg.length > 1 ? html`<small>${sg.slice(1).join(' · ')}</small>` : ''}</span></li>`; })}</ol>`,
  lista: p => html`${visResumo(p)}<ul class="vis-lst">${p.linhas.filter(l => !l.destaque).map(l => { const sg = visSegs(l.valor), direita = sg[0] && sg[0].length <= 14 && /R\$|\d/.test(sg[0]) && !/^(há|em|até|às)\b/i.test(sg[0]);
    return html`<li class="${l.tom || ''}"><span class="vis-l-ic" aria-hidden="true">${ic(visIc(l, p), 'ic-s')}</span><span class="vis-l-t"><b>${l.nome}</b>${(direita ? sg.slice(1) : sg).length ? html`<small>${(direita ? sg.slice(1) : sg).join(' · ')}</small>` : ''}</span>${direita ? html`<b class="vis-l-v">${sg[0]}</b>` : ''}</li>`; })}</ul>`,
  capas: p => html`${visResumo(p)}<div class="vis-capas">${p.linhas.filter(l => !l.destaque).map(l => html`<div class="vis-capa${l.tom ? ` ${l.tom}` : ''}" style="--c:${visCor(l.nome)}">
      <span class="vis-capa-arte" aria-hidden="true">${ic(visIc(l, p))}<b>${visIniciais(l.nome)}</b></span><b class="vis-capa-n">${l.nome}</b>${l.valor ? html`<small>${l.valor}</small>` : ''}</div>`)}</div>`,
  // Cartão de embarque com contagem regressiva em destaque, rota ORIGEM ✈ DESTINO, linha picotada e terminal/portão; demais voos abaixo
  voo: p => {
    const ls = p.linhas.filter(l => l.voo);
    if (!ls.length) return html`<p class="vis-hero so"><span>${ic('plane', 'ic-s')}${(p.linhas[0] && (p.linhas[0].valor || p.linhas[0].nome)) || 'Nenhum voo acompanhado'}</span></p>`;
    const um = ls[0], v = um.voo, resto = ls.slice(1);
    const cls = um.tom === 'atrasado' ? ' alerta' : um.tom === 'hoje' ? ' hoje' : '';
    const temRota = v.origem || v.destino;
    const meta = [
      v.data ? ['Data', v.data] : null,
      v.hora ? ['Partida', v.hora] : null,
      v.terminal ? ['Terminal', v.terminal] : null,
      v.portao ? ['Portão', v.portao, true] : null,
    ].filter(Boolean);
    return html`<div class="vis-voo${cls}">
        <div class="vis-voo-pass">
          <div class="vis-voo-top">
            <span class="vis-voo-cod">${ic('plane', 'ic-s')}<b>${v.codigo}</b>${v.nota ? html`<em class="vis-voo-nota">${v.nota}</em>` : ''}</span>
            <span class="vis-voo-st">${v.situacao || 'Programado'}</span>
          </div>
          <div class="vis-voo-tempo">
            <small>Embarque</small>
            <b>${v.falta}</b>
          </div>
          ${temRota ? html`<div class="vis-voo-rota">
            <div class="vis-voo-pt"><b>${v.origem || '—'}</b>${v.origem_nome ? html`<span>${v.origem_nome}</span>` : ''}${v.hora ? html`<small>${v.hora}</small>` : ''}</div>
            <div class="vis-voo-trilha" aria-hidden="true"><i></i>${ic('plane', 'vis-voo-av')}<i></i></div>
            <div class="vis-voo-pt dir"><b>${v.destino || '—'}</b>${v.destino_nome ? html`<span>${v.destino_nome}</span>` : ''}${v.chegada ? html`<small>${v.chegada}</small>` : ''}</div>
          </div>` : html`<div class="vis-voo-aguarda">${ic('clock', 'ic-s')}<span>${v.data ? `Voo em ${v.data} · atualiza na véspera` : 'Aguardando dados do voo'}</span></div>`}
          ${meta.length ? html`<div class="vis-voo-perf" aria-hidden="true"></div><div class="vis-voo-meta">${meta.map(([k, val, dest]) => html`<div class=${dest ? 'dest' : nothing}><span>${k}</span><b>${val}</b></div>`)}</div>` : ''}
        </div>
        ${resto.length ? html`<ul class="vis-voo-prox">${resto.map(l => { const x = l.voo; const rt = x.origem && x.destino ? `${x.origem} → ${x.destino}` : x.destino || x.origem || x.data;
        return html`<li class=${l.tom || nothing}>${ic('plane', 'ic-s')}<span class="vis-vp-t"><b>${x.codigo}${x.nota ? ` · ${emTexto(x.nota)}` : ''}</b>${rt ? html`<small>${rt}${x.destino_nome ? ` (${emTexto(x.destino_nome)})` : ''}</small>` : ''}</span><b class="vis-vp-f">${x.falta}</b></li>`; })}</ul>` : ''}
      </div>`;
  },
};
function valorQd(l) {
  const ps = Array.isArray(l.partes) ? l.partes.filter(x => x && PARTE_IC[x.ic] && x.texto) : [];
  return ps.length ? pedacos(ps.map(x => html`<span class="qd-p">${ic(PARTE_IC[x.ic], 'ic-s')}${x.texto}</span>`)) : l.valor;
}
/* Os gráficos da casa, no fim dos Gráficos, dos números que cada app manda (a ferramenta indicadores). Cada um com a frase do bom ou do
   ruim e o «Abrir o <app>» onde agir; sem os números, o porquê. O servidor guarda 10 minutos; a tela lê de novo a cada 5. A Saúde da
   casa que já está nos quadros não aparece duas vezes. */
const CASA_MS = 300000;
export function telaAgora(e, inicio) {
  if (S.ag === undefined) { S.ag = null; carregarAgora(); } else if (!agoraLendo && !S.agEm && !FALTOU.agora) carregarAgora();
  if (S.casaG === undefined && e.apps.length) { S.casaG = null; carregarCasa(); }
  const A = S.ag;
  const topo = inicio ? html`<header class="cab"><div class="cab-l">${eyebrowApp()}<h1>${tituloTela('Gráficos')}</h1></div>
        <div class="cab-bts">${botaoProcurar(e)}${botaoCheia(e)}${botaoAdicionar(e)}${lateral() || S.cheia ? '' : html`<button class="bt-icone" data-a="mais" aria-label="Mais" title="Mais">${ic('mais')}</button>`}</div></header>${pendentes(e)}${avisoDados(e)}`
    // Com a barra lateral, os Gráficos vêm dela, sem o ‹ Mais
    : topoTela('Gráficos', lateral() ? '' : 'Mais');
  const falta = !A && !!FALTOU.agora;  // Não carregou: o porquê no alto e, embaixo, o que veio (o Uso da IA, os da casa)
  const saiu = pedacos([linhaUrgente(), linhaBackup(), linhaGoogle(e), linhasModelos(e), cardGov(e)]);  // e a do Google; E os e-mails do governo, sem a Conversa
  if (!A && !falta) return html`${topo}${saiu}<p class="vazio">Abrindo…</p>`;
  // Os da CronologIA só na Tela cheia; Na Ordem dos cartões, sem os escondidos
  const rows = cartoesGraficos(e, A || { paginas: [], apps: [], em_dia: [] }), cards = pedacos(rows.filter(r => r.html && !r.off).map(r => r.html()));
  const escondidos = e.apps.length && rows.length && rows.every(r => r.off);  // A frase da família, a do Relatório
  const hora = S.agEm ? new Date(S.agEm).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : '';
  return html`${topo}${saiu}${falta ? cardDeNovo('agora') : ''}${cards ? html`${dobrarTudoBt('.ag-grade .card > .rot')}<div class="ag-grade">${cards}</div>` : falta ? '' : escondidos ? html`<section class="card" id="ag-nada"><p class="vazio">${SEM_CARTOES}</p></section>` : html`<div class="ch-vazio ag-vazio"><p>${e.apps.length ? (quadrosOn(e) ? 'Nada para mostrar. Escolha os quadros em Mais › Quadros.' : 'Nada para mostrar.') : `Nenhum módulo ligado. ${LIGAR_APPS}`}</p>
        <button class="btn out" data-a="ir-quadro">${e.apps.length && quadrosOn(e) ? html`${ic('gauge', 'ic-s')}Quadros` : html`${ic('gear', 'ic-s')}Configurações`}</button></div>`}
      ${falta ? '' : casaErro()}${cards && hora ? html`<p class="ag-em">Atualizado às ${hora}</p>` : ''}
      ${rows.length ? botaoOrdem('gr') : ''}`;
}
setInterval(() => {
  if (naAgora() && !document.hidden && Date.now() - agTentou >= AGORA_MS) carregarAgora();
  if (naAgora() && !document.hidden && S.casaEm && Date.now() - S.casaEm >= CASA_MS) carregarCasa();
}, 5000);
