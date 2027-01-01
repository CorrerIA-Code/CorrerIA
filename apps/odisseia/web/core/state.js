/* O estado da tela e o que se guarda no aparelho. */
import { stored } from "../components/icons.js";

export const readJSON = (k, defaultValue) => { try { return JSON.parse(stored(k) || '') || defaultValue; } catch { return defaultValue; } };

/* Com ?novo=<tipo>&janela=1, a página é só a janela do + (o Adicionar, já no tipo), dentro de um quadro do CorrerIA, que põe a moldura e cuida do
   Voltar. Os avisos vão para a página em volta ({novo: pronto | salvo | fechou, tipo}); a ordem {novo: fechar} é o X. */
const PARAMS = new URLSearchParams(location.search);
export const DIALOG = PARAMS.get('janela') === '1' && PARAMS.has('novo') ? { tipo: PARAMS.get('novo'), aberta: false, fim: false, criado: null } : null;
// Nesse modo, nenhuma entrada no histórico do navegador (quem cuida do Voltar é o CorrerIA): as do app e as das caixas
// de seleção (o select-sheet.js) vão para uma pilha na memória, e o voltar delas (o X, o Esc, o código lido) chega como o
// popstate de sempre, depois, como no navegador
if (DIALOG) {
  const H = window.history, battery = [H.state], at = { i: 0 };
  const floor = n => setTimeout(() => {
    const j = Math.max(0, Math.min(battery.length - 1, at.i + n));
    if (j === at.i) return;
    at.i = j;
    window.dispatchEvent(new PopStateEvent('popstate', { state: battery[j] }));
  }, 0);
  Object.defineProperty(H, 'state', { configurable: true, get: () => battery[at.i] });
  H.pushState = s => { battery.splice(at.i + 1, battery.length, s); at.i++; };
  H.replaceState = s => { battery[at.i] = s; };
  H.back = () => floor(-1);
  H.forward = () => floor(1);
  H.go = n => floor(n);  // o app sempre diz o passo
  document.documentElement.classList.add('window');
}
// os avisos só para a página em volta, na mesma origem
export function notify(newItem, extra) {
  if (window.parent !== window) window.parent.postMessage(Object.assign({ novo: newItem, tipo: DIALOG.tipo }, extra), location.origin);
}

export const STATUS = { quero: ['Quero ver', 'bookmark'], visto: ['Visto', 'visto'] };
export const KIND = { filme: ['Filme', 'film'], serie: ['Série', 'tv'], jogo: ['Jogo', 'gamepad'], livro: ['Livro', 'book-open'], colecao: ['Coleção de filmes', 'layers'], colecao_jogos: ['Coleção de jogos', 'layers'] };
export const NAMES = { filme: 'Filmes', serie: 'Séries', jogo: 'Jogos', livro: 'Livros' };
export const IC_KIND = { filme: 'film', serie: 'tv', jogo: 'gamepad', livro: 'book-open' };
export const isTV = k => k === 'filme' || k === 'serie';
// Num jogo, as mesmas duas situações com os nomes de jogo
export const isGame = r => r.tipo === 'jogo' || r.tipo === 'colecao_jogos';
// Um livro vem da Open Library (ol), do Google Books (gb) ou só do ISBN (a BrasilAPI)
export const ref = r => isGame(r) ? r.igdb : r.tipo === 'livro' ? r.ol || (r.gb ? 'gb:' + r.gb : r.isbn ? 'isbn:' + r.isbn : 0) : r.tmdb;
// Num livro, Quero ler e Lido
export const statusN = (kind, k) => kind === 'jogo' || kind === 'colecao_jogos' ? { quero: 'Quero jogar', visto: 'Jogado' }[k] : kind === 'livro' ? { quero: 'Quero ler', visto: 'Lido' }[k] : STATUS[k][0];
// A situação de vários tipos juntos (o Filtros e a barra lateral): o nome que serve para todos (Quero ver, Vistos) ou, com tipos de nomes
// diferentes, Quero e Concluídos
const SEVERAL = { jogo: 'Jogados', livro: 'Lidos' };
export const statusName = (k, kinds) => { const n = [...new Set(kinds.map(t => k === 'quero' ? statusN(t, k) : SEVERAL[t] || 'Vistos'))]; return n.length === 1 ? n[0] : k === 'quero' ? 'Quero' : 'Concluídos'; };
export const TABS = [['integracoes', 'Integrações', 'blocks'], ['dados', 'Dados', 'archive'], ['aparencia', 'Aparência', 'palette'], ['opcoes', 'Opções', 'toggle']];
// O período dos Gráficos e do Relatório (o aparelho lembra; No Outro, também o De e o Até)
function G_PER0() {
  const v = stored('odisseia-g-periodo'), d = readJSON('odisseia-g-datas', {}), good = x => /^\d{4}-\d{2}-\d{2}$/.test(x || '');
  if (v === 'outro' && good(d.de) && good(d.ate)) return { periodo: v, de: d.de, ate: d.ate };
  return { periodo: ['mes', 'mes-passado', '90d', 'ano', '12m'].includes(v) ? v : 'tudo', de: '', ate: '' };
}
export const S = {
  e: null, tela: 'agora', aba: stored('odisseia-aba') || 'integracoes', tema: stored('odisseia-tema') || 'auto',
  folha: null, folhas: [], col: null, hist: stored('odisseia-vistos') || 'filme', vcat: readJSON('odisseia-vistos-cat', {}), sel: null, lote: null, catf: null, busca: Object.assign({ texto: '', tipo: '', situacao: '', quem: '', categoria: '', agora: '', ate: '' }, readJSON('odisseia-busca', {})),
  vtexto: '', abertos: new Set(),  // O Procurar dos Concluídos e os cartões abertos no Ver mais
  add: { q: '', tipo: '', res: null, erro: '', buscando: false, lista: 'alta', listas: {} }, aband: false, tempEsc: {}, conf: '', dados: null, trocarChave: false,
  gr: Object.assign(G_PER0(), { cal: null, tipo: '', dados: null, qs: '', rev: -1, lendo: false, erro: '' }),  // Os Gráficos e o Relatório; cal: o mês aberto do De ou do Até
  nov: null, novErro: '', novPedindo: false, novBusca: null, novSujo: false, novP: null, novPPedindo: false, novTimer: 0,  // As Novidades dos jogos
  novas: {}, novLidas: new Set(),  // As novidades por ler de cada jogo e as da ficha que acabou de abrir
  bib: null, bibErro: '', bibPedindo: false, bibLoja: '', bibMovendo: false, pre: null, prePedindo: false, lojaTimer: 0, trocarITAD: false,
  cada: {},  // O Outro aberto do Conferir a cada (nov_cada, pre_cada), com o que a pessoa escreveu
  ass: { r: null, id: '', fonte: 'netflix', texto: '', quem: [], lendo: false, erro: '', aba: '', g: {}, certos: true, marcas: {}, timer: 0, pedindo: false },  // Importar o que já vi
  ia: null, conv: null, ch: { texto: '', anexos: [], enviando: false, fala: '', rolar: false, rapidas: false, editando: null }, mem: null, uso: null,
};
// Sem rede, o navegador responde em inglês («Failed to fetch»); a frase da família, num lugar só. O app reiniciando e a sessão que acabou
// chegam numa página do Home Assistant, e não em JSON: cada um diz o que houve
export const OFFLINE = { rede: `Sem conexão com o ${globalThis.appsDoSite?.casa().onde || "Home Assistant"}. Tente de novo.`, app: 'O OdisseIA não respondeu. Espere um pouco e tente de novo.',
  sessao: `A sessão do ${globalThis.appsDoSite?.casa().onde || "Home Assistant"} expirou. Recarregue a página.` };
const offline = k => Object.assign(new Error(OFFLINE[k]), { semRede: true });
export const fromNetwork = txt => Object.values(OFFLINE).includes(txt);
export const askFor = (route, op) => fetch('api/' + route, op).catch(() => { throw offline('rede'); }).then(ok);
/* Uma tarefa do servidor (ler uma loja, o Kindle, as novidades): a tela pergunta como vai a cada 2 s. Sem resposta, o dobro da espera a cada vez seguida,
   até 30 s; a primeira resposta volta aos 2 s. name: quem pergunta */
const unanswered = {};
export const askAgainIn = name => Math.min(30000, 2000 * 2 ** (unanswered[name] || 0));
export const answered = (name, ok) => { unanswered[name] = ok ? 0 : (unanswered[name] || 0) + 1; };
export const api = {
  get: route => askFor(route, { cache: 'no-store' }),
  post: (route, body) => askFor(route, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) }),
};
async function ok(r) {
  let j = null;
  try { j = await r.json(); } catch { /* uma página, e não os dados */ }
  if (!j) throw offline(r.status === 401 || r.status === 403 ? 'sessao' : 'app');
  if (!r.ok) throw new Error(j.erro || `Erro ${r.status}`);
  return j;
}
