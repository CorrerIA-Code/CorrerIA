/* Buscar títulos e gravar as listas no servidor. */
import { guardar } from "../components/icons.js";
import { abrirAdicionar } from "../components/voice.js";
import { trocar } from "../core/changes.js";
import { render } from "../core/render.js";
import { S, api, ref, sitN } from "../core/state.js";
import { ligados, temFonte } from "../helpers/format.js";
import { toast } from "../shared/toast.js";

// O caminho /novo/<tipo> (o link /app/<slug>/novo/<tipo> do CorrerIA, quando ele não sabe o endereço da tela): o app abre como sempre, com o
// Adicionar daquele tipo já aberto (e a entrada no histórico de sempre)
export function abrirNovo(tipo) {
  S.novoPend = S.e ? '' : tipo;
  if (S.e) abrirAdicionar(ligados().includes(tipo) ? tipo : '');
}
export function carregarLista(mais) {
  const a = S.add, k = a.lista + ':' + a.tipo, L = a.listas[k] || (a.listas[k] = { itens: [], pagina: 0, mais: false, carregando: false, erro: '' });
  if (L.carregando || !temFonte(a.tipo)) return;
  L.carregando = true;
  api.get(`lista?nome=${a.lista}&tipo=${a.tipo}&pagina=${L.pagina + 1}`).then(r => {
    const vistos = new Set(L.itens.map(x => x.tipo + ref(x)));
    L.itens.push(...r.resultados.filter(x => !vistos.has(x.tipo + ref(x))));
    L.pagina += 1; L.mais = r.mais; L.erro = ''; L.falhas = r.falhas || [];
  }).catch(err => { L.erro = err.message; }).then(() => { L.carregando = false; render(); });
  if (mais) render();
}
let buscaT = 0, buscaN = 0;
export function buscarTMDB() {
  clearTimeout(buscaT);
  const q = S.add.q.trim();
  if (q.length < 2) { S.add.res = null; S.add.erro = ''; S.add.buscando = false; render(); return; }
  buscaT = setTimeout(async () => {
    const n = ++buscaN;
    S.add.buscando = true;
    render();
    try {
      const r = await api.get(`busca?q=${encodeURIComponent(q)}&tipo=${S.add.tipo}`);
      if (n !== buscaN) return;
      S.add.res = r.resultados;
      S.add.falhas = r.falhas || [];
      S.add.erro = '';
    } catch (err) {
      if (n !== buscaN) return;
      S.add.erro = err.message;
      S.add.res = null;
    }
    S.add.buscando = false;
    render();
  }, 400);
}
// o item de uma capa: da busca, da lista pronta ou da coleção aberta
export function itemDe(el) {
  const i = +el.dataset.i, o = el.dataset.o;
  return o === 'col' ? S.col.dados.itens[i] : o === 'busca' ? S.add.res[i] : o === 'lidos' ? S.add.lidos.res[i] : S.add.listas[S.add.lista + ':' + S.add.tipo].itens[i];
}
export const sagaDe = el => (S.e.sagas || []).find(x => x.tipo === el.dataset.t && x.id === +el.dataset.id);
export async function mudarSaga(acao, tipo, id) {
  try {
    Object.assign(S.e, await api.post('sagas', { acao, tipo, id }));
    render();
    toast(acao === 'parar' ? 'Continuações desta saga: desligadas.' : 'Continuações desta saga: ligadas.', { rotulo: 'Desfazer', fazer: () => mudarSaga(acao === 'parar' ? 'voltar' : 'parar', tipo, id) });
  } catch (err) { toast(err.message); }
}
export async function adicionarUm(r, situacao) {
  const tipo = r.tipo || (S.col && S.col.jogo ? 'jogo' : 'filme');
  const de = tipo === 'livro' ? { ol: r.ol, gb: r.gb, isbn: r.isbn } : { [tipo === 'jogo' ? 'igdb' : 'tmdb']: ref(Object.assign({ tipo }, r)) };
  const x = await api.post('titulo', Object.assign({ acao: 'adicionar', tipo, situacao }, de));
  trocar(x.titulo);
  r.ja = x.titulo.id;
  r.situacao = x.titulo.situacao;
  if (!x.novo) toast('Já estava na lista.');
  return x;
}
// o mesmo texto do ferramentas.texto_colecao (o CorrerIA)
export function textoColecao(r, situacao) {
  const jg = r.tipo === 'jogo', p = [];
  if (r.novos) p.push(`${r.novos} ${r.novos === 1 ? (jg ? 'jogo posto' : 'filme posto') : (jg ? 'jogos postos' : 'filmes postos')} na lista como ${sitN(r.tipo, situacao)}`);
  if (r.marcados) p.push(`${r.marcados} ${r.marcados === 1 ? 'marcado' : 'marcados'} como ${sitN(r.tipo, 'visto')}`);
  if (r.ja) p.push(`${r.ja} já ${r.ja === 1 ? 'estava' : 'estavam'} na lista`);
  if (r.fora) p.push(`${r.fora} ainda não ${r.fora === 1 ? 'saiu' : 'saíram'}`);
  return `${r.nome}: ${p.length ? p.join(', ') : 'nada a mudar'}.` + ('categoria' in r ? ` Categoria de todos: ${r.categoria || 'nenhuma'}.` : '');
}
export const salvarBusca = () => guardar('odisseia-busca', JSON.stringify({ tipo: S.busca.tipo, situacao: S.busca.situacao, quem: S.busca.quem, categoria: S.busca.categoria, agora: S.busca.agora, ate: S.busca.ate }));
