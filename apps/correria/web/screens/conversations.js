/* A lista das conversas. */
import { api, pedir } from "../api/server.js";
import { ic } from "../components/icons.js";
import { ladoLista } from "../components/nav.js";
import { FALTOU, cardDeNovo, novasB, veio } from "../components/news-badge.js";
import { aplicarBuscas, buscaTxt, campoBusca, nadaAchado } from "../components/search.js";
import { render } from "../core/render.js";
import { S, lateral, setCarregandoLista } from "../core/state.js";
import { desenhar, html, keyedRow, keyedRows, nothing, renderInto } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { procurarNaCasa } from "./find-things.js";
import { topoTela } from "./more.js";
import { semAcento } from "./rounds.js";
import { confirma } from "./settings-data.js";

/* ---------- Conversas: a lista das conversas com a IA, como nos chats de sempre (a mais recente primeiro) */
export function quando(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return '';
  const hoje = new Date(), ontem = new Date(Date.now() - 864e5), hm = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  const dia = x => x.toDateString();
  return dia(d) === dia(hoje) ? `hoje às ${hm}` : dia(d) === dia(ontem) ? `ontem às ${hm}` : d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' }) + ` às ${hm}`;
}
function listaConversas() {
  // Com algo escrito, as que o servidor achou no nome ou nas mensagens, com o trecho da mensagem
  const q = semAcento(buscaTxt('conv')), achadas = q && S.convAchadas && S.convAchadas.q === q ? S.convAchadas.lista : null;
  if (q) {
    if (!achadas) return html`<p class="vazio">Procurando…</p>`;
    if (!achadas.length) return html`<div class="bq-vazio">${nadaAchado('conv')}</div>`;
  }
  const L = achadas || S.ch.lista;
  return L === undefined ? html`<p class="vazio">Carregando…</p>` : !L.length && FALTOU.conversas ? cardDeNovo('conversas') : !L.length ? html`<p class="vazio">Nenhuma conversa.</p>`
    : html`<ul class="conv-lista" data-resultados>${keyedRows(L.map(x => keyedRow(x.id, html`<li class="conv${x.aberta ? ' aberta' : ''}"><button class="conv-abrir" data-a="conv-abrir" data-v="${x.id}" aria-current=${x.aberta ? 'true' : nothing}>
          <b><i>${x.titulo}</i>${novasB(x.id)}</b>${x.trecho ? html`<i class="conv-trecho">${x.trecho}</i>` : ''}<span>${quando(x.atualizada)} · ${x.mensagens} ${x.mensagens === 1 ? 'mensagem' : 'mensagens'}${x.aberta ? ' · aberta' : ''}</span></button>
          <button class="bt-icone peq perigo" data-a="conv-apagar" data-v="${x.id}" tabindex="-1" aria-label="Apagar ${x.titulo}" title="Apagar">${ic('trash', 'ic-s')}</button></li>`)))}</ul>
        ${achadas ? '' : S.confirma === 'conv-todas' ? confirma('conv-apagar-todas', `Apagar ${L.length === 1 ? 'a conversa' : `as ${L.length} conversas`}?`, 'trash', 'Apagar todas')
        : html`<div class="dados-acoes conv-todas"><button class="btn perigo" data-a="dados-pedir" data-v="conv-todas">${ic('trash', 'ic-s')}Apagar todas</button></div>`}`;
}
// O Procurar das conversas fica à vista com qualquer número delas, aqui e na barra lateral
export function telaConversas() {
  const L = S.ch.lista, q = semAcento(buscaTxt('conv'));
  if (q && !(S.convAchadas && S.convAchadas.q === q)) setTimeout(procurarConversas, 0);  // voltou à tela com algo escrito
  return html`${topoTela('Conversas', 'Conversa')}<div class="conv-pag">
      ${L && !lateral() ? campoBusca('conv', 'Procurar nas conversas') : ''}<div id="conv-corpo" ${renderInto(listaConversas())}></div></div>`;
}
// Só a lista é desenhada de novo (o campo da busca fica, com o teclado aberto)
export function pintarConversas() {
  const c = document.getElementById('conv-corpo');
  if (c) desenhar(listaConversas(), c);
  const l = document.getElementById('lado-corpo');  // A lista da barra lateral também
  if (l && lateral()) desenhar(ladoLista(!S.tela || S.tela === 'conversas'), l);
}
let convTimer = 0;
function procurarConversas() {
  clearTimeout(convTimer);
  const q = semAcento(buscaTxt('conv'));
  if (!q) { S.convAchadas = null; pintarConversas(); return; }
  convTimer = setTimeout(() => {
    pedir('conversas?q=' + encodeURIComponent(q))
      .then(r => { if (semAcento(buscaTxt('conv')) === q) { S.convAchadas = { q, lista: r.conversas || [] }; pintarConversas(); } })
      .catch(err => toast(err.message));
  }, 250);
  pintarConversas();
}
// O que se escreve num campo de busca rápida. Nas Configurações, o primeiro caractere (e o campo vazio de novo) troca a aba pelos cartões de todas:
// a tela é desenhada de novo e o campo volta com o cursor onde estava
export function buscaMudou(el) {
  const k = el.dataset.busca, antes = !!semAcento(buscaTxt(k));
  S.busca[k] = el.value;
  if (k === 'conv') { aplicarBuscas(); procurarConversas(); return; }
  if (k === 'casa') { aplicarBuscas(); procurarNaCasa(); return; }
  if (k === 'config' && antes !== !!semAcento(el.value)) {
    const pos = el.selectionStart;
    render();
    const i = document.getElementById('busca-config');
    if (i) { i.focus(); try { i.setSelectionRange(pos, pos); } catch { /* um campo de busca sem cursor */ } }
    return;
  }
  aplicarBuscas();
}
export function carregarLista() {
  setCarregandoLista(true);
  const pinta = () => { setCarregandoLista(false); if (S.tela === 'conversas' || lateral()) render(); };
  return api.conversas().then(r => { S.ch.lista = r.conversas || []; veio('conversas'); pinta(); })
    .catch(err => { S.ch.lista = S.ch.lista || []; FALTOU.conversas = err; if (S.ch.lista.length) toast(err.message); pinta(); });
}
