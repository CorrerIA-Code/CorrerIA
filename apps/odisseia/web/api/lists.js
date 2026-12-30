/* Buscar títulos e gravar as listas no servidor. */
import { stash } from "../components/icons.js";
import { openAdder } from "../components/voice.js";
import { replace } from "../core/changes.js";
import { render } from "../core/render.js";
import { S, api, ref, statusN } from "../core/state.js";
import { enabled, hasSource } from "../helpers/format.js";
import { toast } from "../shared/toast.js";

// O caminho /novo/<tipo> (o link /app/<slug>/novo/<tipo> do CorrerIA, quando ele não sabe o endereço da tela): o app abre como sempre, com o
// Adicionar daquele tipo já aberto (e a entrada no histórico de sempre)
export function openNew(kind) {
  S.novoPend = S.e ? '' : kind;
  if (S.e) openAdder(enabled().includes(kind) ? kind : '');
}
export function loadList(more) {
  const a = S.add, k = a.lista + ':' + a.tipo, L = a.listas[k] || (a.listas[k] = { itens: [], pagina: 0, mais: false, carregando: false, erro: '' });
  if (L.carregando || !hasSource(a.tipo)) return;
  L.carregando = true;
  api.get(`lista?nome=${a.lista}&tipo=${a.tipo}&pagina=${L.pagina + 1}`).then(r => {
    const seenItems = new Set(L.itens.map(x => x.tipo + ref(x)));
    L.itens.push(...r.resultados.filter(x => !seenItems.has(x.tipo + ref(x))));
    L.pagina += 1; L.mais = r.mais; L.erro = ''; L.falhas = r.falhas || [];
  }).catch(err => { L.erro = err.message; }).then(() => { L.carregando = false; render(); });
  if (more) render();
}
let searchT = 0, searchN = 0;
export function searchTMDB() {
  clearTimeout(searchT);
  const q = S.add.q.trim();
  if (q.length < 2) { S.add.res = null; S.add.erro = ''; S.add.buscando = false; render(); return; }
  searchT = setTimeout(async () => {
    const n = ++searchN;
    S.add.buscando = true;
    render();
    try {
      const r = await api.get(`busca?q=${encodeURIComponent(q)}&tipo=${S.add.tipo}`);
      if (n !== searchN) return;
      S.add.res = r.resultados;
      S.add.falhas = r.falhas || [];
      S.add.erro = '';
    } catch (err) {
      if (n !== searchN) return;
      S.add.erro = err.message;
      S.add.res = null;
    }
    S.add.buscando = false;
    render();
  }, 400);
}
// o item de uma capa: da busca, da lista pronta ou da coleção aberta
export function itemOf(el) {
  const i = +el.dataset.i, o = el.dataset.o;
  return o === 'col' ? S.col.dados.itens[i] : o === 'busca' ? S.add.res[i] : o === 'lidos' ? S.add.lidos.res[i] : S.add.listas[S.add.lista + ':' + S.add.tipo].itens[i];
}
export const sagaOf = el => (S.e.sagas || []).find(x => x.tipo === el.dataset.t && x.id === +el.dataset.id);
export async function changeSaga(action, kind, id) {
  try {
    Object.assign(S.e, await api.post('sagas', { acao: action, tipo: kind, id }));
    render();
    toast(action === 'parar' ? 'Continuações desta saga: desligadas.' : 'Continuações desta saga: ligadas.', { rotulo: 'Desfazer', fazer: () => changeSaga(action === 'parar' ? 'voltar' : 'parar', kind, id) });
  } catch (err) { toast(err.message); }
}
export async function addOne(r, situation) {
  const kind = r.tipo || (S.col && S.col.jogo ? 'jogo' : 'filme');
  const src = kind === 'livro' ? { ol: r.ol, gb: r.gb, isbn: r.isbn } : { [kind === 'jogo' ? 'igdb' : 'tmdb']: ref(Object.assign({ tipo: kind }, r)) };
  const x = await api.post('titulo', Object.assign({ acao: 'adicionar', tipo: kind, situacao: situation }, src));
  replace(x.titulo);
  r.ja = x.titulo.id;
  r.situacao = x.titulo.situacao;
  if (!x.novo) toast('Já estava na lista.');
  return x;
}
// o mesmo texto do ferramentas.texto_colecao (o CorrerIA)
export function collectionText(r, situation) {
  const jg = r.tipo === 'jogo', p = [];
  if (r.novos) p.push(`${r.novos} ${r.novos === 1 ? (jg ? 'jogo posto' : 'filme posto') : (jg ? 'jogos postos' : 'filmes postos')} na lista como ${statusN(r.tipo, situation)}`);
  if (r.marcados) p.push(`${r.marcados} ${r.marcados === 1 ? 'marcado' : 'marcados'} como ${statusN(r.tipo, 'visto')}`);
  if (r.ja) p.push(`${r.ja} já ${r.ja === 1 ? 'estava' : 'estavam'} na lista`);
  if (r.fora) p.push(`${r.fora} ainda não ${r.fora === 1 ? 'saiu' : 'saíram'}`);
  return `${r.nome}: ${p.length ? p.join(', ') : 'nada a mudar'}.` + ('categoria' in r ? ` Categoria de todos: ${r.categoria || 'nenhuma'}.` : '');
}
export const saveSearch = () => stash('odisseia-busca', JSON.stringify({ tipo: S.busca.tipo, situacao: S.busca.situacao, quem: S.busca.quem, categoria: S.busca.categoria, agora: S.busca.agora, ate: S.busca.ate }));
