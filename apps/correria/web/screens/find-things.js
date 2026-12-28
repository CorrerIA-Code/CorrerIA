/* Procurar na casa toda, as encomendas e guardar. */
import { api, pedir } from "../api/server.js";
import { esc, ic } from "../components/icons.js";
import { mosaico } from "../components/mosaic.js";
import { FALTOU, cardDeNovo, deNovo, paraVer, veio } from "../components/news-badge.js";
import { aplicarBuscas, buscaTxt, nadaAchado } from "../components/search.js";
import { abrirTela } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab, dobrarTudoBt, fecharCartoes, rotulo, tituloLinha } from "../core/theme.js";
import { teclado } from "../shared/keep-focus.js";
import { toast } from "../shared/toast.js";
import { comProcurar } from "./add-menu.js";
import { ENC_GRUPOS } from "./gov-emails.js";
import { icApp } from "./home.js";
import { topoTela } from "./more.js";
import { semAcento } from "./rounds.js";
import { quandoCurto } from "./settings-house.js";

const procPronto = () => semAcento(buscaTxt('casa')).trim().length > 1;
export function procCorpo(e) {
  const P = S.proc;
  if (!procPronto() || !P) return `<p class="vazio">Escreva o nome de uma coisa, de uma conta ou de um compromisso. Todos os apps ligados respondem.</p>`;
  const linha = x => { const dentro = `<span class="linha-t"><b>${esc(x.nome)}</b>${x.diz ? `<small>${esc(x.diz)}</small>` : ''}</span>`;
    return `<li>${x.href ? `<a class="linha" data-a="abrir-app" href="${esc(x.href)}">${dentro}${ic('chev', 'ic-s chev')}</a>` : `<div class="linha">${dentro}</div>`}</li>`; };
  const apps = e.procurar.apps, falta = apps.filter(a => !P.de[a.app] || P.de[a.app].vez !== P.vez), mudos = apps.filter(a => P.de[a.app] && P.de[a.app].vez === P.vez && P.de[a.app].erro);
  const cards = apps.map(a => {
    const r = P.de[a.app];
    if (!r || !r.itens.length) return '';
    const fora = r.total - r.itens.length;
    return `<section class="card" data-proc="${a.app}">${cab(icApp(a.nome), esc(a.nome), `<span class="proc-n">${r.total}</span>`, 'proc-' + a.app).replace('class="rot"', 'class="rot" data-busca-fora')}<ul class="proc-lista">${r.itens.map(linha).join('')}</ul>
        ${fora > 0 ? `<p class="dica">Mais ${fora} no ${esc(a.nome)}. Escreva mais uma palavra.</p>` : ''}</section>`;
  }).join('');
  const nada = !falta.length && !cards && !mudos.length;
  return `${cards ? `<div class="ag-grade">${cards}</div>` : ''}${falta.length ? '<p class="vazio">Procurando…</p>' : ''}${nada ? `<div class="card">${nadaAchado('casa')}</div>` : ''}
      ${mudos.length && !falta.length ? `<section class="card"><p class="lead">${esc(mudos.map(a => a.nome).join(', ').replace(/, ([^,]+)$/, ' e $1'))} não ${mudos.length === 1 ? 'respondeu' : 'responderam'}.</p><div class="dados-acoes"><button class="btn out" data-a="proc-de-novo">${ic('refresh', 'ic-s')}Tentar de novo</button></div></section>` : ''}`;
}
// com o teclado do computador, já dá para escrever; no celular, o teclado só abre no toque
export function abrirProcurar() {
  if (!comProcurar(S.e)) return;
  if (S.tela !== 'procurar') { S.proc = null; abrirTela('procurar'); }
  const i = document.getElementById('busca-casa');
  if (i && teclado()) i.focus({ preventScroll: true });
}
const pintarProc = () => { const c = document.getElementById('proc-corpo'); if (c && S.e) { c.innerHTML = procCorpo(S.e); fecharCartoes(c); aplicarBuscas(); mosaico(); } };
let procTimer = 0;
export function procurarNaCasa(ja) {
  clearTimeout(procTimer);
  if (!procPronto()) { S.proc = null; pintarProc(); return; }
  const vai = () => {
    const texto = buscaTxt('casa').trim(), P = S.proc = { texto, vez: ((S.proc || {}).vez || 0) + 1, de: (S.proc || {}).de || {} }, vez = P.vez;
    // o que já estava na tela fica até a resposta nova daquele app
    S.e.procurar.apps.forEach(a => api.post('procurar', { app: a.app, texto }).catch(() => ({ itens: [], total: 0, erro: true })).then(r => {
      if (!S.proc || S.proc.vez !== vez) return;
      S.proc.de[a.app] = { ...paraVer(r), vez };
      pintarProc();
    }));
    pintarProc();
  };
  if (ja) vai(); else procTimer = setTimeout(vai, 300);
}

export function telaEncomendas() {
  const E = S.enc, topo = topoTela('Encomendas', 'Mais');
  if (!E) return `${topo}${FALTOU.encomendas ? cardDeNovo('encomendas') : '<p class="vazio">Abrindo…</p>'}`;
  const botoes = x => (x.grupo !== 'chegou' ? `<button class="btn out peq" data-a="enc-chegou" data-v="${esc(x.id)}">${ic('check', 'ic-s')}Chegou</button><button class="bt-icone peq" data-a="enc-tirar" data-v="${esc(x.id)}" aria-label="Tirar ${esc(x.nome)} da lista" title="Tirar da lista">${ic('x', 'ic-s')}</button>`
    : `${E.inventario && !x.guardado ? `<button class="btn out peq" data-a="enc-guardar" data-v="${esc(x.id)}">${ic('package', 'ic-s')}Guardar</button>` : ''}<button class="bt-icone peq" data-a="enc-voltar" data-v="${esc(x.id)}" aria-label="${esc(x.nome)}: não chegou" title="Não chegou">${ic('rotate-ccw', 'ic-s')}</button>`);
  const linha = x => `<li data-enc="${esc(x.id)}"><span><b>${esc(x.nome)}</b><small class="${x.grupo === 'atrasada' ? 'erro' : ''}">${esc(x.frase)}</small><small>${esc(x.de)}${x.guardado ? ' · No InventarIA' : ''}</small></span>${botoes(x)}</li>`;
  const cards = ENC_GRUPOS.map(([g, icone, nome]) => { const L = E.itens.filter(x => x.grupo === g); return L.length ? `<section class="card" id="enc-${g}">${cab(icone, nome)}<ul class="zips">${L.map(linha).join('')}</ul></section>` : ''; });
  const abertas = E.itens.some(x => x.grupo !== 'chegou');
  return `${topo}${FALTOU.encomendas ? cardDeNovo('encomendas') : ''}${abertas ? '' : `<section class="card"><p class="vazio">Nenhuma encomenda a caminho.${((S.e.emails || {}).entregas || []).length ? '' : ' Escolha as lojas em Mais › Configurações › Integrações › Conta do Google.'}</p></section>`}
      ${cards.some(Boolean) ? `${dobrarTudoBt('.card > .rot')}${cards.join('')}` : ''}`;
}
export async function encMudar(corpo, dito, desfazer) {
  try {
    const r = await api.post('encomendas/mudar', corpo);
    S.enc = r; render();
    toast(dito, desfazer ? { rotulo: 'Desfazer', fazer: () => encMudar({ id: corpo.id, acao: desfazer }, 'Desfeito') } : undefined);
    return true;
  } catch (err) { toast(err.message); return false; }
}
export function abrirGuardar(id) {
  const x = ((S.enc || {}).itens || []).find(i => i.id === id);
  if (!x) return;
  S.encG = { id, comodo: '', comodos: null }; S.form['enc-nome'] = x.nome === 'Encomenda' ? '' : x.nome; S.janela = 'enc-guardar';
  encComodos();
}
export const encComodos = () => { delete FALTOU.enc_comodos; render(); return pedir('encomendas/comodos').then(r => { if (S.encG) S.encG.comodos = r.comodos; veio('enc_comodos'); render(); }).catch(err => { FALTOU.enc_comodos = err; render(); }); };
export function guardarCorpo() {
  const G = S.encG;
  return `<div class="campo">${rotulo('f-enc-nome', 'tag', 'Nome')}<input id="f-enc-nome" class="inp" type="text" data-f="enc-nome" value="${esc(S.form['enc-nome'] || '')}" maxlength="120" autocomplete="off"></div>
      <div class="campo" id="enc-comodos">${tituloLinha('casa', 'Cômodo')}${FALTOU.enc_comodos ? deNovo('enc_comodos') : !G.comodos ? '<p class="vazio">Abrindo…</p>' : !G.comodos.length ? '<p class="vazio">Nenhum cômodo no InventarIA.</p>'
      : `<div class="chips-tempo" role="radiogroup" aria-label="Cômodo">${G.comodos.map(c => `<button role="radio" aria-checked="${G.comodo === c.id}" class="chip${G.comodo === c.id ? ' on' : ''}" data-a="enc-comodo" data-v="${esc(c.id)}">${ic(c.id === 'Consumíveis' ? 'refresh' : 'casa', 'ic-s')}${esc(c.nome)}</button>`).join('')}</div>`}</div>
      <div class="jn-pe"><div class="dados-acoes dois"><button class="btn out" data-a="janela-fechar">${ic('x', 'ic-s')}Agora não</button><button class="btn pri" data-a="enc-guardar-ok"${G.indo ? ' disabled' : ''}>${ic('check', 'ic-s')}${G.indo ? 'Guardando…' : 'Guardar'}</button></div></div>`;
}
// «hoje às 21:30», «amanhã às 06:00», «03/01 às 06:00»
export function quandoG(iso) {
  const d = new Date(iso), amanha = new Date();
  amanha.setDate(amanha.getDate() + 1);
  return (d.toDateString() === amanha.toDateString() ? `amanhã ${String(iso).slice(11, 16)}` : quandoCurto(iso)).replace(' ', ' às ');
}
// Os blocos (e o tempo de troca de cada um) só valem com a Tela cheia ligada e o Quadro no painel
export const comBlocos = e => !!(e && e.painel && e.cheia && e.quadro && e.quadro.ligado && e.quadro.usar);
/* Nas Opções, só a chave; os quadros ficam em Mais › Quadros */
export const quadrosOn = e => !!(e && e.quadro && e.quadro.disponivel && e.quadro.usar);
