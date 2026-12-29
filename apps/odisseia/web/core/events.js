/* O clique, escrever, escolher e as teclas. */
import { buscarTMDB } from "../api/lists.js";
import { lerFoto } from "../components/barcode.js";
import { $, guardar } from "../components/icons.js";
import { filtrarLado, setLADO_Q } from "../components/nav.js";
import { encolher, lerFotos } from "../components/photos.js";
import { aplicarBuscas, bq } from "../components/search.js";
import { nomeDe } from "../components/title-row.js";
import { pintarJanela } from "../components/window.js";
import { ep, fechadas, parou, semAcento } from "../helpers/format.js";
import { lerComIA } from "../screens/add-title.js";
import { carregarIA, enviarConversa, noCelular } from "../screens/chat.js";
import { sorteMudou, sorteVale } from "../screens/draw-title.js";
import { lerAss } from "../screens/settings-data.js";
import { cadaEscreveu, cadaGravar } from "../screens/settings-options.js";
import { deQuem, escreverNota, salvarNota } from "../screens/title-sheet.js";
import { semPular } from "../shared/keep-scroll.js";
import { toast } from "../shared/toast.js";
import { ACOES } from "./actions.js";
import { mudar } from "./changes.js";
import { guardaFechar } from "./navigation.js";
import { render } from "./render.js";
import { S, api, lerJSON } from "./state.js";

// Os Últimos pedidos abertos continuam abertos quando a tela se desenha de novo (como o S.usoAberto do CorrerIA): os Deixados de fora, uma
// lista dentro do cartão, também: a seta, o ícone, o número, e aberto continua aberto. No toque, e não no toggle: a lista que já nasce
// aberta no computador também dispara o toggle, e ficava aberta no celular sem ninguém ter tocado nela
function lembrarLista(d) {
  const tem = c => d.classList.contains(c), aberta = !d.open;
  if (tem('uso-onde')) S.usoOndeAberto = aberta;  // A dobra das notas
  else if (tem('uso-ult')) S.usoAberto = aberta;
  else if (tem('nov-fora')) S.novForaAberto = aberta;
}
document.addEventListener('click', ev => {
  const titulo = ev.target.closest('details > summary');
  if (titulo) lembrarLista(titulo.parentElement);
  const el = ev.target.closest('[data-a]');
  if (el && ACOES[el.dataset.a] && !el.disabled) { ev.preventDefault(); ACOES[el.dataset.a](el); return; }
  // O toque no número do Outro já o marca (escrever troca, sem apagar antes), depois de o navegador pôr o cursor
  const dias = ev.target.dataset && ev.target.dataset.cada;
  if (dias) setTimeout(() => { if (!(S.cada[dias] || {}).escreveu) ev.target.select(); });
  const campo = ev.target.closest('[data-campo]');
  if (campo) {
    ev.preventDefault();
    const F = new Set(lerJSON('odisseia-campos', [])), k = campo.dataset.campo, veio = !!(S.folha && S.folha.nov && campo.closest('.nov-campo'));
    if (veio) S.folha.nov = false;
    if (F.has(k) && !veio) F.delete(k); else F.add(k);
    guardar('odisseia-campos', JSON.stringify([...F]));
    semPular(`[data-campo="${CSS.escape(k)}"]`, render);
    return;
  }
  const dobra = ev.target.closest('[data-dobra]');
  if (dobra) {
    const F = fechadas(), k = dobra.dataset.dobra;
    if (F.has(k)) F.delete(k); else F.add(k);
    guardar('odisseia-fechadas', JSON.stringify([...F]));
    semPular(`[data-dobra="${CSS.escape(k)}"]`, render);
  }
});
document.addEventListener('contextmenu', ev => {
  const b = ev.target.closest && ev.target.closest('#app .linha-tit .tit[data-a="abrir"]');
  if (!b || S.sel || !b.closest('.lista-g').querySelector('[data-a="sel-comecar"]')) return;  // O Selecionar fica na linha de cima, fora dos cartões dos grupos
  ev.preventDefault();
  try { navigator.vibrate && navigator.vibrate(12); } catch { /* sem vibração */ }
  S.sel = new Set([b.dataset.id]);
  history.pushState({ t: S.tela, sel: 1 }, '');
  render();
});
document.addEventListener('keydown', ev => {
  if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches('[data-dobra]')) { ev.preventDefault(); ev.target.click(); }
  if (ev.key === 'Escape' && S.folha && !(window.__selectSheet && window.__selectSheet.isOpen())) { if (S.sair) { S.sair = false; render(); } else guardaFechar(); }
  // a Conversa: com teclado de verdade, o Enter envia; no celular, é uma linha nova (o botão envia), como nos outros apps
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.id === 'conv-texto' && !noCelular() && !ev.isComposing) { ev.preventDefault(); enviarConversa(); }
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.id === 'mem-texto') { ev.preventDefault(); ACOES['mem-add'](); }
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.id === 'perg-nova') { ev.preventDefault(); ACOES['perg-add'](); }
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.classList && ev.target.classList.contains('perg-txt')) { ev.preventDefault(); ev.target.blur(); }
  if (ev.key === 'Enter' && ev.target.id === 'f-chave') { ev.preventDefault(); ACOES['chave-salvar']($('[data-a="chave-salvar"]')); }
  if (ev.key === 'Enter' && ev.target.id === 'f-gb') { ev.preventDefault(); ACOES['gb-salvar']($('[data-a="gb-salvar"]')); }
  if (ev.key === 'Enter' && (ev.target.id === 'f-pagina' || ev.target.id === 'f-paginas')) { ev.preventDefault(); ACOES.pagina(); }
  if (ev.key === 'Enter' && ev.target.dataset && ev.target.dataset.cada) { ev.preventDefault(); ev.target.blur(); }  // Sair do campo grava
  if (ev.key === 'Enter' && ev.target.id === 'f-igdb-segredo') { ev.preventDefault(); ACOES['igdb-salvar']($('[data-a="igdb-salvar"]')); }
  if (ev.key === 'Enter' && ev.target.dataset && ev.target.dataset.loja) { ev.preventDefault(); ACOES['loja-conectar']($(`[data-a="loja-conectar"][data-v="${ev.target.dataset.loja}"]`)); }
  if (ev.key === 'Enter' && ev.target.id === 'f-itad') { ev.preventDefault(); ACOES['itad-salvar']($('[data-a="itad-salvar"]')); }
  // o nome da categoria: um campo de uma linha só, o Enter salva
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.id === 'cat-nome') { ev.preventDefault(); ACOES['cat-salvar']($('[data-a="cat-salvar"]')); }
  // No Escrever à mão também, menos na Sinopse, que tem linhas
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.dataset && ev.target.dataset.mao && ev.target.id !== 'mao-sinopse') { ev.preventDefault(); ACOES['mao-salvar']($('[data-a="mao-salvar"]')); }
});
document.addEventListener('input', ev => {
  const id = ev.target.id;
  if (ev.target.dataset && ev.target.dataset.bqCampo) {  // A busca rápida
    const k = ev.target.dataset.bqCampo, antes = !!semAcento(bq(k));
    S.bq = Object.assign({}, S.bq, { [k]: ev.target.value });
    if (k === 'config' && antes !== !!semAcento(ev.target.value)) render(); else aplicarBuscas();
    return;
  }
  if (ev.target.dataset && ev.target.dataset.cada) { cadaEscreveu(ev.target); return; }  // O Outro do Conferir a cada
  if (id === 'sorte-min') {  // O Outro do Tempo, em minutos
    const o = S.sorte;
    o.txt = ev.target.value.replace(/\D/g, '');
    o.min = sorteVale(o.txt) ? +o.txt : 0;
    sorteMudou();
    return;
  }
  if (id === 'lado-q') { setLADO_Q(ev.target.value); filtrarLado(); }  // O Procurar das Categorias, na barra do lado
  if (id === 'b-texto') { S.busca.texto = ev.target.value; render(); }
  if (id === 'v-texto') { S.vtexto = ev.target.value; render(); }
  if (id === 'f-notas') { const t = S.folha && S.e.titulos.find(x => x.id === S.folha.id); if (t) escreverNota(t, ev.target.value); }
  if (id === 'add-q') { S.add.q = ev.target.value; buscarTMDB(); }
  if (id === 'add-colar-txt' && S.add) S.add.colar = ev.target.value;
  if (id === 'ass-texto') S.ass.texto = ev.target.value;
  if (id === 'cat-nome' && S.catf) S.catf.nome = ev.target.value;
  if (ev.target.dataset.mao && S.mao) S.mao[ev.target.dataset.mao] = ev.target.value;
  if (id === 'perg-nova' && S.ch.editando) S.ch.editando.rascunho = ev.target.value;
  if (ev.target.dataset && ev.target.dataset.edI != null && S.ch.editando) S.ch.editando.lista[Number(ev.target.dataset.edI)] = ev.target.value;
  if (id === 'conv-texto') {  // o botão troca entre o Falar e o Enviar quando o campo fica vazio ou não
    const antes = !S.ch.texto.trim();
    S.ch.texto = ev.target.value;
    if (antes !== !S.ch.texto.trim()) pintarJanela();
  }
});
// Ao sair do número do Outro. Um instante depois, para o toque numa das prontas vir antes; a tela desenhada de novo com a pessoa escrevendo devolve
// o foco ao campo, e aí ela não saiu
document.addEventListener('focusout', ev => {
  const k = ev.target.dataset && ev.target.dataset.cada;
  if (k) setTimeout(() => { const c = $('#cada-' + k); if (S.cada[k] && !(c && c === document.activeElement)) cadaGravar(k, true); }, 200);
});
/* A tela desenhada de novo enquanto a pessoa escolhe o arquivo (a lista acabou de abrir, outro aparelho mudou algo) troca o <input>, e o «change» do
   antigo não chegava ao documento: a foto escolhida se perdia. O próprio <input> avisa */
export const escolherArquivo = i => { if (!i) return; i.onchange = () => { if (!i.isConnected) mudouCampo({ target: i }); }; i.click(); };
document.addEventListener('change', mudouCampo);
function mudouCampo(ev) {
  const id = ev.target.id, t = S.folha && S.e.titulos.find(x => x.id === S.folha.id);
  if (ev.target.dataset.assCol) {  // A coluna de cada coisa, na planilha que ninguém reconheceu
    const e = S.ass.colunas.escolha, k = ev.target.dataset.assCol, v = ev.target.value;
    if (v === '') delete e[k]; else e[k] = +v;
    render();
    return;
  }
  if (id === 'cod-foto' && ev.target.files && ev.target.files[0]) { lerFoto(ev.target.files[0]); ev.target.value = ''; return; }
  if ((id === 'add-ler-foto' || id === 'mao-foto-arquivo') && ev.target.files && ev.target.files[0]) {  // A foto diminuída, como na Conversa
    const arq = ev.target.files[0], url = URL.createObjectURL(arq), img = new Image();
    ev.target.value = '';
    img.onload = () => {
      const b = encolher(img, id === 'mao-foto-arquivo' ? 720 : 1600, 0.85).split(',')[1];
      URL.revokeObjectURL(url);
      if (id !== 'mao-foto-arquivo') return lerComIA({ anexos: [{ tipo: 'image/jpeg', b64: b }] }, 'foto');
      if (S.mao) { Object.assign(S.mao, { foto: b, sem_foto: false }); render(); }  // A da capa do Escrever à mão
    };
    img.onerror = () => { URL.revokeObjectURL(url); toast('Não consegui abrir a foto.'); };
    img.src = url;
    return;
  }
  if (id === 'f-temp' && t) {
    const n = +ev.target.value;
    if (!n) { delete S.tempEsc[t.id]; mudar(t.id, { temp: 0, ep: 0, pessoa: deQuem(t) }, x => `${x.nome}: nenhum episódio visto.`).then(foi => { if (!foi) render(); }); return; }
    S.tempEsc[t.id] = n;
    render();
  }
  if (id === 'f-ep' && t && ev.target.value) {
    const de = deQuem(t), temp = S.tempEsc[t.id] != null ? S.tempEsc[t.id] : parou(t, de).temp;
    delete S.tempEsc[t.id];
    mudar(t.id, { temp, ep: +ev.target.value, pessoa: de }, x => `${x.nome}: ${de && de !== S.e.eu ? nomeDe(de) + ' ' : ''}parou em ${ep(parou(x, de).temp, parou(x, de).ep)}.`).then(foi => { if (!foi) render(); });  // não gravou: a caixa volta ao que está guardado
  }
  if (id === 'f-notas' && t) salvarNota(t.id);
  if (id === 'nov-hora' || id === 'pre-hora' || id === 'sai-hora' || id === 'ser-hora') {  // O Horário das Novidades dos jogos; O dos preços
    api.post('ajustes', { [id.replace('-', '_')]: ev.target.value }).then(r => { S.e.ajustes = r.ajustes; render(); }).catch(err => toast(err.message));
    return;
  }
  const k = ev.target.dataset && ev.target.dataset.ajSel;  // A IA de cada uso
  if (k) {
    api.post('ajustes', { [k]: ev.target.value }).then(r => {
      S.e.ajustes = r.ajustes;
      if (k !== 'fala') S.ia = Object.assign({}, S.ia, { [k.slice(3)]: ev.target.value });
      // o Falar diz com qual vai transcrever; Se a IA está pronta (e o que saiu) depende da escolhida (o CorrerIA)
      if (k !== 'ia_pesquisa') carregarIA();
      render();
    }).catch(err => toast(err.message));
  }
  if (id === 'conv-foto-arquivo' && ev.target.files[0]) { lerFotos(Array.from(ev.target.files)); ev.target.value = ''; }
  if (id === 'ass-arquivo' && ev.target.files[0]) {
    const r = new FileReader();
    r.onload = () => lerAss({ arquivo: String(r.result).split(',')[1] || '' });
    r.onerror = () => toast('Não consegui ler o arquivo.');
    r.readAsDataURL(ev.target.files[0]);
    ev.target.value = '';
  }
  if (id === 'dados-arquivo' && ev.target.files[0]) {
    const f = ev.target.files[0], r = new FileReader();
    r.onload = () => { S.importar = { nome: f.name, b64: String(r.result).split(',')[1] || '' }; render(); };
    r.readAsDataURL(f);
    ev.target.value = '';
  }
}
