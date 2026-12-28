/* O estado da tela e o que se guarda no aparelho. */
import { guardada } from "../components/icons.js";

export const lerJSON = (k, padrao) => { try { return JSON.parse(guardada(k) || '') || padrao; } catch { return padrao; } };

/* Com ?novo=<tipo>&janela=1, a página é só a janela do + (o Adicionar, já no tipo), dentro de um quadro do CorrerIA, que põe a moldura e cuida do
   Voltar. Os avisos vão para a página em volta ({novo: pronto | salvo | fechou, tipo}); a ordem {novo: fechar} é o X. */
const PARAMS = new URLSearchParams(location.search);
export const JANELA = PARAMS.get('janela') === '1' && PARAMS.has('novo') ? { tipo: PARAMS.get('novo'), aberta: false, fim: false, criado: null } : null;
// Nesse modo, nenhuma entrada no histórico do navegador (quem cuida do Voltar é o CorrerIA): as do app e as das caixas
// de seleção (o selectsheet.js) vão para uma pilha na memória, e o voltar delas (o X, o Esc, o código lido) chega como o
// popstate de sempre, depois, como no navegador
if (JANELA) {
  const H = window.history, pilha = [H.state], at = { i: 0 };
  const andar = n => setTimeout(() => {
    const j = Math.max(0, Math.min(pilha.length - 1, at.i + n));
    if (j === at.i) return;
    at.i = j;
    window.dispatchEvent(new PopStateEvent('popstate', { state: pilha[j] }));
  }, 0);
  Object.defineProperty(H, 'state', { configurable: true, get: () => pilha[at.i] });
  H.pushState = s => { pilha.splice(at.i + 1, pilha.length, s); at.i++; };
  H.replaceState = s => { pilha[at.i] = s; };
  H.back = () => andar(-1);
  H.forward = () => andar(1);
  H.go = n => andar(n);  // o app sempre diz o passo
  document.documentElement.classList.add('janela');
}
// os avisos só para a página em volta, na mesma origem
export function avisar(novo, extra) {
  if (window.parent !== window) window.parent.postMessage(Object.assign({ novo, tipo: JANELA.tipo }, extra), location.origin);
}

export const SIT = { quero: ['Quero ver', 'bookmark'], visto: ['Visto', 'visto'] };
export const TIPO = { filme: ['Filme', 'film'], serie: ['Série', 'tv'], jogo: ['Jogo', 'gamepad'], livro: ['Livro', 'book-open'], colecao: ['Coleção de filmes', 'layers'], colecao_jogos: ['Coleção de jogos', 'layers'] };
export const NOMES = { filme: 'Filmes', serie: 'Séries', jogo: 'Jogos', livro: 'Livros' };
export const IC_TIPO = { filme: 'film', serie: 'tv', jogo: 'gamepad', livro: 'book-open' };
export const ehTV = k => k === 'filme' || k === 'serie';
// Num jogo, as mesmas duas situações com os nomes de jogo
export const ehJogo = r => r.tipo === 'jogo' || r.tipo === 'colecao_jogos';
// Um livro vem da Open Library (ol), do Google Books (gb) ou só do ISBN (a BrasilAPI)
export const ref = r => ehJogo(r) ? r.igdb : r.tipo === 'livro' ? r.ol || (r.gb ? 'gb:' + r.gb : r.isbn ? 'isbn:' + r.isbn : 0) : r.tmdb;
// Num livro, Quero ler e Lido
export const sitN = (tipo, k) => tipo === 'jogo' || tipo === 'colecao_jogos' ? { quero: 'Quero jogar', visto: 'Jogado' }[k] : tipo === 'livro' ? { quero: 'Quero ler', visto: 'Lido' }[k] : SIT[k][0];
// A situação de vários tipos juntos (o Filtros e a barra lateral): o nome que serve para todos (Quero ver, Vistos) ou, com tipos de nomes
// diferentes, Quero e Concluídos
const VARIOS = { jogo: 'Jogados', livro: 'Lidos' };
export const nomeSit = (k, tipos) => { const n = [...new Set(tipos.map(t => k === 'quero' ? sitN(t, k) : VARIOS[t] || 'Vistos'))]; return n.length === 1 ? n[0] : k === 'quero' ? 'Quero' : 'Concluídos'; };
export const ABAS = [['integracoes', 'Integrações', 'blocks'], ['dados', 'Dados', 'archive'], ['aparencia', 'Aparência', 'palette'], ['opcoes', 'Opções', 'toggle']];
// O período dos Gráficos e do Relatório (o aparelho lembra; No Outro, também o De e o Até)
function G_PER0() {
  const v = guardada('odisseia-g-periodo'), d = lerJSON('odisseia-g-datas', {}), boa = x => /^\d{4}-\d{2}-\d{2}$/.test(x || '');
  if (v === 'outro' && boa(d.de) && boa(d.ate)) return { periodo: v, de: d.de, ate: d.ate };
  return { periodo: ['mes', 'mes-passado', '90d', 'ano', '12m'].includes(v) ? v : 'tudo', de: '', ate: '' };
}
export const S = {
  e: null, tela: 'agora', aba: guardada('odisseia-aba') || 'integracoes', tema: guardada('odisseia-tema') || 'auto',
  folha: null, folhas: [], col: null, hist: guardada('odisseia-vistos') || 'filme', vcat: lerJSON('odisseia-vistos-cat', {}), sel: null, lote: null, catf: null, busca: Object.assign({ texto: '', tipo: '', situacao: '', quem: '', categoria: '', agora: '', ate: '' }, lerJSON('odisseia-busca', {})),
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
// Sem rede, o navegador responde em inglês («Failed to fetch»); a frase da família, num lugar só. O app reiniciando e a sessão que acabou chegam
// numa página do Home Assistant, e não em JSON: cada um diz o que houve (antes, «Erro 502», ou a tela quebrava com a página no lugar dos dados)
export const FORA_DO_AR = { rede: `Sem conexão com o ${globalThis.appsDoSite?.casa().onde || "Home Assistant"}. Tente de novo.`, app: 'O OdisseIA não respondeu. Espere um pouco e tente de novo.',
  sessao: `A sessão do ${globalThis.appsDoSite?.casa().onde || "Home Assistant"} expirou. Recarregue a página.` };
const foraDoAr = k => Object.assign(new Error(FORA_DO_AR[k]), { semRede: true });
export const daRede = txt => Object.values(FORA_DO_AR).includes(txt);
export const pedir = (rota, op) => fetch('api/' + rota, op).catch(() => { throw foraDoAr('rede'); }).then(ok);
export const api = {
  get: rota => pedir(rota, { cache: 'no-store' }),
  post: (rota, corpo) => pedir(rota, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo || {}) }),
};
async function ok(r) {
  let j = null;
  try { j = await r.json(); } catch { /* uma página, e não os dados */ }
  if (!j) throw foraDoAr(r.status === 401 || r.status === 403 ? 'sessao' : 'app');
  if (!r.ok) throw new Error(j.erro || `Erro ${r.status}`);
  return j;
}
