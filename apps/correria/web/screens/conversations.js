/* A lista das conversas. */
/* ---------- Conversas: a lista das conversas com a IA, como nos chats de sempre (a mais recente primeiro) */
function quando(iso) {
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
    if (!achadas) return '<p class="vazio">Procurando…</p>';
    if (!achadas.length) return `<div class="bq-vazio">${nadaAchado('conv')}</div>`;
  }
  const L = achadas || S.ch.lista;
  return L === undefined ? '<p class="vazio">Carregando…</p>' : !L.length && FALTOU.conversas ? cardDeNovo('conversas') : !L.length ? '<p class="vazio">Nenhuma conversa.</p>'
    : `<ul class="conv-lista" data-resultados>${L.map(x => `<li class="conv${x.aberta ? ' aberta' : ''}"><button class="conv-abrir" data-a="conv-abrir" data-v="${esc(x.id)}"${x.aberta ? ' aria-current="true"' : ''}>
          <b><i>${esc(x.titulo)}</i>${novasB(x.id)}</b>${x.trecho ? `<i class="conv-trecho">${esc(x.trecho)}</i>` : ''}<span>${esc(quando(x.atualizada))} · ${x.mensagens} ${x.mensagens === 1 ? 'mensagem' : 'mensagens'}${x.aberta ? ' · aberta' : ''}</span></button>
          <button class="bt-icone peq perigo" data-a="conv-apagar" data-v="${esc(x.id)}" tabindex="-1" aria-label="Apagar ${esc(x.titulo)}" title="Apagar">${ic('trash', 'ic-s')}</button></li>`).join('')}</ul>
        ${achadas ? '' : S.confirma === 'conv-todas' ? confirma('conv-apagar-todas', `Apagar ${L.length === 1 ? 'a conversa' : `as ${L.length} conversas`}?`, 'trash', 'Apagar todas')
        : `<div class="dados-acoes conv-todas"><button class="btn perigo" data-a="dados-pedir" data-v="conv-todas">${ic('trash', 'ic-s')}Apagar todas</button></div>`}`;
}
// O Procurar das conversas fica à vista com qualquer número delas, aqui e na barra lateral
function telaConversas() {
  const L = S.ch.lista, q = semAcento(buscaTxt('conv'));
  if (q && !(S.convAchadas && S.convAchadas.q === q)) setTimeout(procurarConversas, 0);  // voltou à tela com algo escrito
  return `${topoTela('Conversas', 'Conversa')}<div class="conv-pag">
      ${L && !lateral() ? campoBusca('conv', 'Procurar nas conversas') : ''}<div id="conv-corpo">${listaConversas()}</div></div>`;
}
// Só a lista é desenhada de novo (o campo da busca fica, com o teclado aberto)
function pintarConversas() {
  const c = document.getElementById('conv-corpo');
  if (c) c.innerHTML = listaConversas();
  const l = document.getElementById('lado-corpo');  // A lista da barra lateral também
  if (l && lateral()) l.innerHTML = ladoLista(!S.tela || S.tela === 'conversas');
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
function buscaMudou(el) {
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
function carregarLista() {
  carregandoLista = true;
  const pinta = () => { carregandoLista = false; if (S.tela === 'conversas' || lateral()) render(); };
  return api.conversas().then(r => { S.ch.lista = r.conversas || []; veio('conversas'); pinta(); })
    .catch(err => { S.ch.lista = S.ch.lista || []; FALTOU.conversas = err; if (S.ch.lista.length) toast(err.message); pinta(); });
}
