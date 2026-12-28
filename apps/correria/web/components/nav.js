/* A barra lateral e a de baixo. */
import { nAtras, nAtrasB } from "../core/navigation.js";
import { S, carregandoLista, lateral } from "../core/state.js";
import { comProcurar } from "../screens/add-menu.js";
import { carregarLista, quando } from "../screens/conversations.js";
import { iaOn, rondasOn } from "../screens/rounds-ask.js";
import { semAcento } from "../screens/rounds.js";
import { CURTO, dicaLado, dobraLado } from "../shared/side-menu.js";
import { esc, ic } from "./icons.js";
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
  const link = (k, n, i, on, num = '') => `<button class="side-link" data-a="lado-ir" data-v="${k}" data-caminho="/${k}"${on ? ' aria-current="page"' : ''}${dicaLado(n)}>${ic(i)}<span>${n}</span>${num}</button>`;
  const comRondas = comIA && S.e && (S.e.apps || []).length && rondasOn(S.e), naEscolha = t === 'ronda-escolha';
  // O ponto dos atrasados vem para cá
  const rondas = comRondas ? `<button class="side-link${nAtras(S.e) ? ' aviso' : ''}" data-a="rondas-lado" data-caminho="/rondas"${naEscolha ? ' aria-current="page"' : ''}${nAtras(S.e) ? ` aria-label="Roteiros: ${nAtras(S.e)} ${nAtras(S.e) === 1 ? 'ronda atrasada' : 'rondas atrasadas'}"` : ''}${dicaLado('Roteiros')}>${ic('ronda')}<span>Roteiros</span>${nAtrasB(nAtras(S.e))}</button>` : '';
  const proc = comProcurar(S.e) ? link('procurar', 'Procurar', 'busca', t === 'procurar') : '';
  const rel = comRondas ? link('relatorio', 'Relatório', 'relatorio', t === 'relatorio') : '';
  // o campo que está com o foco (a busca das conversas) volta com o cursor onde estava
  const foco = document.activeElement && el.contains(document.activeElement) ? document.activeElement : null;
  const fid = foco && foco.id, pos = foco && foco.selectionStart;
  el.innerHTML = `<div class="side-alto"><button type="button" class="side-brand ir-inicio" data-a="lado-ir" data-v="" tabindex="-1" aria-label="Ir para o início" title="Início"><span class="side-raio" aria-hidden="true">${ic('zap')}</span>${CURTO ? '' : '<span>Correr<b>IA</b></span>'}</button>${dobraLado()}</div>
      <nav class="side-nav" aria-label="Seções">${comIA ? link('', 'Conversa', 'chat', naConversa, novasB()) + proc + rondas + link('agora', 'Gráficos', 'chart', t === 'agora') : link('', 'Gráficos', 'chart', !t) + proc}${rel}${link('mais', 'Mais', 'mais', t !== 'procurar' && t !== 'relatorio' && (comIA ? !naConversa && t !== 'agora' && !naEscolha : !!t))}${CURTO && comIA ? `<button class="side-link" data-a="ch-nova" title="Nova conversa">${ic('nova')}<span>Nova conversa</span></button>` : ''}</nav>
      ${comIA ? `<div class="side-h"><span>Conversas</span><button class="side-nova" data-a="ch-nova" aria-label="Nova conversa" title="Nova conversa">${ic('nova', 'ic-s')}</button></div>
      <div class="side-busca">${campoBusca('conv', 'Procurar nas conversas')}</div>
      <div class="side-lista" id="lado-corpo" data-resultados>${ladoLista(naConversa)}</div>` : '<div class="side-lista"></div>'}
      <apps-do-site></apps-do-site>
      <p class="side-foot">CorrerIA ${esc((S.e && S.e.versao) || '')}</p>`;
  if (fid) { const i = document.getElementById(fid); if (i) { i.focus(); try { i.setSelectionRange(pos, pos); } catch { /* sem cursor */ } } }
}
/* A lista da barra lateral, com a busca (as achadas pelo servidor) e a pergunta do Apagar todas */
export function ladoLista(naConversa) {
  const q = semAcento(buscaTxt('conv')), achadas = q && S.convAchadas && S.convAchadas.q === q ? S.convAchadas.lista : null;
  if (q && !achadas) return '<p class="side-vazio">Procurando…</p>';
  if (q && !achadas.length) return `<p class="side-vazio">${NADA_ACHADO}</p>${limparBusca('conv')}`;
  const L = achadas || S.ch.lista;
  if (L === undefined) return '<p class="side-vazio">Carregando…</p>';
  if (!L.length && FALTOU.conversas) return `<p class="side-vazio">${porque('conversas')}</p>${tentar('conversas')}`;
  if (!L.length) return '<p class="side-vazio">Nenhuma conversa.</p>';
  const itens = L.map(x => { const on = x.aberta && naConversa; return `<div class="side-conv${on ? ' on' : ''}"><button class="side-item" data-resultado data-a="conv-abrir" data-v="${esc(x.id)}" data-caminho="/conversa/${esc(encodeURIComponent(x.id))}"${on ? ' aria-current="page"' : ''}>
          <span class="sl-l"><span class="sl-nome">${esc(x.titulo)}</span>${novasB(x.id)}</span>${x.trecho ? `<i class="sl-trecho">${esc(x.trecho)}</i>` : ''}<small>${esc(quando(x.atualizada))}</small></button>
          <button class="side-x" data-a="conv-apagar" data-v="${esc(x.id)}" tabindex="-1" aria-label="Apagar ${esc(x.titulo)}" title="Apagar">${ic('trash', 'ic-s')}</button></div>`; }).join('');
  if (achadas) return itens;
  const n = L.length;
  return itens + (S.ladoTodas
    ? `<div class="side-conf"><p>Apagar ${n === 1 ? 'a conversa' : `as ${n} conversas`}?</p>
          <div class="side-conf-bts"><button class="btn out" data-a="lado-todas-nao">${ic('x', 'ic-s')}Cancelar</button>
          <button class="btn perigo" data-a="conv-apagar-todas">${ic('trash', 'ic-s')}Apagar</button></div></div>`
    : `<button class="side-todas" data-a="conv-todas-lado">${ic('trash', 'ic-s')}<span>Apagar todas</span></button>`);
}
