/* A barra lateral e a de baixo. */
import { nAtras, nAtrasB } from "../core/navigation.js";
import { dobraLado } from "../core/shared-html.js";
import { S, carregandoLista, lateral } from "../core/state.js";
import { comProcurar } from "../screens/add-menu.js";
import { carregarLista, quando } from "../screens/conversations.js";
import { iaOn, rondasOn } from "../screens/rounds-ask.js";
import { semAcento } from "../screens/rounds.js";
import { desenhar, html, keyedRow, keyedRows, nothing, pedacos, renderInto } from "../shared/lit.js";
import { CURTO } from "../shared/side-menu.js";
import { ic } from "./icons.js";
import { FALTOU, novasB, porque, tentar } from "./news-badge.js";
import { NADA_ACHADO, buscaTxt, campoBusca, limparBusca } from "./search.js";

export function pintarLado() {
  let el = document.getElementById('lado');
  document.body.classList.toggle('lado-curto', CURTO && lateral());
  if (!lateral()) { if (el) el.remove(); return; }
  if (!el) { el = document.createElement('aside'); el.id = 'lado'; el.setAttribute('aria-label', 'Menu'); document.body.prepend(el); }
  const comIA = iaOn(S.e);  // Sem a IA, o Agora no lugar da Conversa, e sem a lista das conversas
  if (comIA && S.ch.lista === undefined && !carregandoLista) carregarLista();
  const t = S.tela, naConversa = !t || t === 'conversas';
  // O data-caminho do abanova.js
  const link = (k, n, i, on, num = '') => html`<button class="side-link" data-a="lado-ir" data-v="${k}" data-caminho="/${k}" aria-current=${on ? 'page' : nothing} title=${CURTO ? n : nothing}>${ic(i)}<span>${n}</span>${num}</button>`;
  const comRondas = comIA && S.e && (S.e.apps || []).length && rondasOn(S.e), naEscolha = t === 'ronda-escolha';
  // O ponto dos atrasados vem para cá
  const rondas = comRondas ? html`<button class="side-link${nAtras(S.e) ? ' aviso' : ''}" data-a="rondas-lado" data-caminho="/rondas" aria-current=${naEscolha ? 'page' : nothing} aria-label=${nAtras(S.e) ? `Roteiros: ${nAtras(S.e)} ${nAtras(S.e) === 1 ? 'ronda atrasada' : 'rondas atrasadas'}` : nothing} title=${CURTO ? 'Roteiros' : nothing}>${ic('ronda')}<span>Roteiros</span>${nAtrasB(nAtras(S.e))}</button>` : '';
  const proc = comProcurar(S.e) ? link('procurar', 'Procurar', 'busca', t === 'procurar') : '';
  const rel = comRondas ? link('relatorio', 'Relatório', 'relatorio', t === 'relatorio') : '';
  desenhar(html`<div class="side-alto"><button type="button" class="side-brand ir-inicio" data-a="lado-ir" data-v="" tabindex="-1" aria-label="CorrerIA: ir para o início" title="Início"><span class="side-raio" aria-hidden="true">${ic('zap')}</span>${CURTO ? '' : html`<span>Correr<b>IA</b></span>`}</button>${dobraLado()}</div>
      <nav class="side-nav" aria-label="Seções">${comIA ? pedacos([link('', 'Conversa', 'chat', naConversa, novasB()), proc, rondas, link('agora', 'Gráficos', 'chart', t === 'agora')]) : pedacos([link('', 'Gráficos', 'chart', !t), proc])}${rel}${link('mais', 'Mais', 'mais', t !== 'procurar' && t !== 'relatorio' && (comIA ? !naConversa && t !== 'agora' && !naEscolha : !!t))}${CURTO && comIA ? html`<button class="side-link" data-a="ch-nova" title="Nova conversa">${ic('nova')}<span>Nova conversa</span></button>` : ''}</nav>
      ${comIA ? html`<div class="side-h"><span>Conversas</span><button class="side-nova" data-a="ch-nova" aria-label="Nova conversa" title="Nova conversa">${ic('nova', 'ic-s')}</button></div>
      <div class="side-busca">${campoBusca('conv', 'Procurar nas conversas')}</div>
      <div class="side-lista" id="lado-corpo" data-resultados ${renderInto(ladoLista(naConversa))}></div>` : html`<div class="side-lista"></div>`}
      <apps-do-site></apps-do-site>
      <p class="side-foot">CorrerIA ${(S.e && S.e.versao) || ''}</p>`, el);
}
/* A lista da barra lateral, com a busca (as achadas pelo servidor) e a pergunta do Apagar todas */
export function ladoLista(naConversa) {
  const q = semAcento(buscaTxt('conv')), achadas = q && S.convAchadas && S.convAchadas.q === q ? S.convAchadas.lista : null;
  if (q && !achadas) return html`<p class="side-vazio">Procurando…</p>`;
  if (q && !achadas.length) return html`<p class="side-vazio">${NADA_ACHADO}</p>${limparBusca('conv')}`;
  const L = achadas || S.ch.lista;
  if (L === undefined) return html`<p class="side-vazio">Carregando…</p>`;
  if (!L.length && FALTOU.conversas) return html`<p class="side-vazio">${porque('conversas')}</p>${tentar('conversas')}`;
  if (!L.length) return html`<p class="side-vazio">Nenhuma conversa.</p>`;
  const itens = keyedRows(L.map(x => { const on = x.aberta && naConversa; return keyedRow(x.id, html`<div class="side-conv${on ? ' on' : ''}"><button class="side-item" data-resultado data-a="conv-abrir" data-v="${x.id}" data-caminho="/conversa/${encodeURIComponent(x.id)}" aria-current=${on ? 'page' : nothing}>
          <span class="sl-l"><span class="sl-nome">${x.titulo}</span>${novasB(x.id)}</span>${x.trecho ? html`<i class="sl-trecho">${x.trecho}</i>` : ''}<small>${quando(x.atualizada)}</small></button>
          <button class="side-x" data-a="conv-apagar" data-v="${x.id}" tabindex="-1" aria-label="Apagar ${x.titulo}" title="Apagar">${ic('trash', 'ic-s')}</button></div>`); }));
  if (achadas) return itens;
  const n = L.length;
  return pedacos([itens, S.ladoTodas
    ? html`<div class="side-conf"><p>Apagar ${n === 1 ? 'a conversa' : `as ${n} conversas`}?</p>
          <div class="side-conf-bts"><button class="btn out" data-a="lado-todas-nao">${ic('x', 'ic-s')}Cancelar</button>
          <button class="btn perigo" data-a="conv-apagar-todas">${ic('trash', 'ic-s')}Apagar</button></div></div>`
    : html`<button class="side-todas" data-a="conv-todas-lado">${ic('trash', 'ic-s')}<span>Apagar todas</span></button>`]);
}
