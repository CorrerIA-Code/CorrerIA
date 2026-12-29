/* Os pedidos ao servidor. */
import { ic } from "../components/date-field.js";
import { S } from "../core/state.js";
import { attrs, html } from "../shared/lit.js";

/* ------------------------------------------------------------------ API */
/* Todo pedido ao servidor sai daqui. Sem rede, o fetch dá um erro do navegador, em inglês («Failed to fetch»), e com o app parado ou reiniciando o
   Home Assistant responde 502: a pessoa lê o que houve e o que fazer. semRede: a tela que não carregou diz só o começo (curto), com o Tentar de
   novo, e carrega sozinha na volta (o quandoVoltar). O GerencIA responde em JSON (só o relatório vem numa página, com 200): um erro numa página, ou
   uma página no lugar dos dados («Unexpected token '<'»), é do Home Assistant ou do endereço de fora da casa */
export const FORA_DO_AR = { rede: [`Sem conexão com o ${globalThis.appsDoSite?.casa().onde || "Home Assistant"}.`, 'Tente de novo.'], app: ['O GerencIA não respondeu.', 'Espere um pouco e tente de novo.'],
  sessao: [`A sessão do ${globalThis.appsDoSite?.casa().onde || "Home Assistant"} expirou.`, 'Recarregue a página.'] };
export const foraDoAr = k => Object.assign(new Error(FORA_DO_AR[k].join(' ')), { semRede: true, curto: FORA_DO_AR[k][0] });
export async function pedir(url, op) {
  let r;
  try { r = await fetch(url, op); } catch (e) { throw e && e.name === 'AbortError' ? e : foraDoAr('rede'); }
  if (!r.ok && !/json/.test(r.headers.get('Content-Type') || '')) throw foraDoAr(r.status === 401 || r.status === 403 ? 'sessao' : 'app');
  return r;
}
// o que não deu certo (antes) e o porquê; sem conexão ou com os dados que não abriram, a frase do porquê já diz tudo
export const naoDeu = (antes, e) => e && (e.semRede || e.codigo === 'nao_abriu' || e.codigo === 'so_adm') ? e.message : antes + ' ' + ((e && e.message) || '');
// o que falhou sem conexão se refaz sozinho: a cada 5 segundos, com a tela à vista, e quando o aparelho diz que a rede voltou
export const SEM_REDE = { fazer: new Map(), t: null };
export function quandoVoltar(nome, fazer) {
  SEM_REDE.fazer.set(nome, fazer);
  if (!SEM_REDE.t) SEM_REDE.t = setInterval(conferirVolta, 5000);
}
function conferirVolta() {
  if (document.hidden || !SEM_REDE.fazer.size) return;
  pedir('api/rev', { cache: 'no-store' }).then(r => {
    if (!r.ok) return;
    const fazer = [...SEM_REDE.fazer.values()];
    SEM_REDE.fazer.clear(); clearInterval(SEM_REDE.t); SEM_REDE.t = null;
    fazer.forEach(f => f());
  }).catch(() => {});
}
window.addEventListener('online', conferirVolta);
document.addEventListener('visibilitychange', conferirVolta);
// A busca que não acha nada diz o mesmo em toda tela (a frase dos 8 apps), com o Limpar embaixo (o que o X do campo faz)
export const nadaAchado = (acao, onde = '') => html`Nada com esse nome${onde}. Tente outra palavra.<br><br><button type="button" class="btn out" ${attrs(acao)}>${ic('x')}Limpar</button>`;
export const falhaHtml = (texto, acao) => html`<div class="vazio">${texto}<br><br><button type="button" class="btn out" ${attrs(acao)}>${ic('refresh')}Tentar de novo</button></div>`;
/* o que um cartão ou uma janela pede sozinho e não chegou fica em FALTA, com a frase. Antes, um dizia «Nenhuma senha cadastrada.», outro
   ficava em Carregando… para sempre. O lugar dele mostra a frase com o Tentar de novo, não pede de novo a cada desenho e, sem conexão,
   se completa sozinho na volta. */
export const FALTA = new Map();  // o nome do pedido -> { texto, pedir }
export function faltou(nome, e, pedir) {
  FALTA.set(nome, { texto: e.semRede ? e.curto : e.message, pedir });
  if (e.semRede) quandoVoltar(nome, () => pedirDeNovo(nome));
}
export function pedirDeNovo(nome) {
  const x = FALTA.get(nome);
  FALTA.delete(nome);
  SEM_REDE.fazer.delete(nome);
  if (x) x.pedir();
}
const deNovo = nome => ({ 'data-a': 'falta-de-novo', 'data-v': nome });
export const faltaCartao = nome => FALTA.has(nome) ? html`<div class="status manual">${FALTA.get(nome).texto}</div>
    <button class="btn out" ${attrs(deNovo(nome))}>${ic('refresh')}Tentar de novo</button>` : '';
export const faltaJanela = nome => FALTA.has(nome) ? falhaHtml(FALTA.get(nome).texto, deNovo(nome)) : '';
export async function jsonOk(r) {
  if (r.ok) return r.json().catch(e => { throw e && e.name === 'AbortError' ? e : foraDoAr('app'); });
  let msg = `Erro ${r.status}`, codigo = '';
  try { const j = await r.json(); msg = j.erro || msg; codigo = j.codigo || ''; } catch { /* sem corpo */ }
  throw Object.assign(new Error(msg), { codigo });
}
export const apiServidor = {
  state: () => pedir('api/state', { cache: 'no-store' }).then(jsonOk),
  previsao: () => pedir('api/previsao', { cache: 'no-store', priority: 'low' }).then(jsonOk),
  pix: c => pedir('api/pix', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  cambio: () => pedir('api/cambio', { cache: 'no-store', priority: 'low' }).then(jsonOk),
  bancosLista: () => pedir('api/bancos/lista', { priority: 'low' }).then(jsonOk),
  energia: () => pedir('api/energia', { cache: 'no-store', priority: 'low' }).then(jsonOk),
  energiaMudar: c => pedir('api/energia', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  cotacoes: () => pedir('api/cotacoes', { cache: 'no-store', priority: 'low' }).then(jsonOk),
  cotacoesMudar: c => pedir('api/cotacoes', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  fundos: () => pedir('api/fundos', { cache: 'no-store', priority: 'low' }).then(jsonOk),
  fundosMudar: c => pedir('api/fundos', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  bancosMudar: c => pedir('api/bancos', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  async save(corpo) {
    const r = await pedir('api/state', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });
    if (r.status === 409) { const e = new Error('conflito'); e.conflito = true; e.d = await r.json(); throw e; }
    return jsonOk(r);
  },
  indices: v => pedir('api/indices', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(v) }).then(jsonOk),
  atualizarIndices: () => pedir('api/indices/atualizar', { method: 'POST' }).then(jsonOk),
  backup: () => pedir('api/backup', { method: 'POST' }).then(jsonOk),
  importar: f => pedir('api/importar', { method: 'POST', headers: { 'X-Nome-Arquivo': encodeURIComponent(f.name) }, body: f }).then(jsonOk),
  versoes: () => pedir('api/versoes', { cache: 'no-store' }).then(jsonOk),
  novidades: () => pedir('api/novidades', { cache: 'no-store' }).then(jsonOk),  // O Sobre › Novidades da versão
  restaurar: nome => pedir('api/versoes/restaurar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nome }) }).then(jsonOk),
  foto: jpg => pedir('api/fotos', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ jpg }) }).then(jsonOk),
  iaStatus: () => pedir('api/ia/status', { cache: 'no-store' }).then(jsonOk),
  extrato: corpo => pedir('api/extrato', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }).then(jsonOk),
  iaLer: corpo => pedir('api/ia/ler', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }).then(jsonOk).finally(() => { S.usoEm = 0; }),
  beneficiosExplicar: corpo => pedir('api/beneficios/explicar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }).then(jsonOk).finally(() => { S.usoEm = 0; }),
  beneficiosLer: corpo => pedir('api/beneficios/ler', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }).then(jsonOk).finally(() => { S.usoEm = 0; }),
  // O Procurar de todos (Benefícios de Cartões e Benefícios Gerais) e o que ele achou para conferir
  beneficiosLote: () => pedir('api/beneficios/lote', { cache: 'no-store' }).then(jsonOk),
  beneficiosLoteComecar: corpo => pedir('api/beneficios/lote', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }).then(jsonOk),
  beneficiosLoteParar: () => pedir('api/beneficios/lote/parar', { method: 'POST' }).then(jsonOk),
  beneficiosAchadoTirar: origem => pedir('api/beneficios/achados/tirar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ origem }) }).then(jsonOk),
  milhasLer: corpo => pedir('api/milhas/ler', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }).then(jsonOk).finally(() => { S.usoEm = 0; }),
  dicas: () => pedir('api/dicas', { cache: 'no-store' }).then(jsonOk),
  bens: () => pedir('api/bens', { cache: 'no-store' }).then(jsonOk),
  usoCartoes: () => pedir('api/graficos/uso', { cache: 'no-store' }).then(jsonOk),
  refreshTables: () => pedir('api/tables/refresh', { method: 'POST' }).then(jsonOk),
  bensAtualizar: () => pedir('api/bens/atualizar', { method: 'POST' }).then(jsonOk),
  iaUso: () => pedir('api/ia/uso', { cache: 'no-store' }).then(jsonOk),
  vozStatus: novo => pedir(`api/voz/status${novo ? '?novo=1' : ''}`, { cache: 'no-store' }).then(jsonOk),
  memoria: () => pedir('api/memoria-ia', { cache: 'no-store' }).then(jsonOk),
  memoriaMudar: c => pedir('api/memoria-ia', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  vozTexto: pcm => pedir('api/voz', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: pcm }).then(jsonOk),
  backups: () => pedir('api/backups', { cache: 'no-store' }).then(jsonOk),
  restaurarBackup: nome => pedir('api/backups/restaurar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nome }) }).then(jsonOk),
  dicasConferir: () => pedir('api/dicas/conferir', { method: 'POST' }).then(jsonOk),
  oportunidades: () => pedir('api/oportunidades', { cache: 'no-store' }).then(jsonOk),
  oportConferir: forcar => pedir('api/oportunidades/conferir', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ forcar: forcar !== false }) }).then(jsonOk),
  oportTestar: () => pedir('api/oportunidades/testar', { method: 'POST' }).then(jsonOk),
  promocoes: () => pedir('api/promocoes', { cache: 'no-store' }).then(jsonOk),
  promosConferir: () => pedir('api/promocoes/conferir', { method: 'POST' }).then(jsonOk),
  avisoPessoas: () => pedir('api/avisos/pessoas', { cache: 'no-store' }).then(jsonOk),
  acesso: corpo => pedir('api/acesso', corpo ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) } : { cache: 'no-store' }).then(jsonOk),
  senhas: () => pedir('api/senhas', { cache: 'no-store' }).then(jsonOk),
  senhaNova: (nome, senha) => pedir('api/senhas', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nome, senha }) }).then(jsonOk),
  senhaApagar: id => pedir('api/senhas/apagar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id }) }).then(jsonOk),
  avisoTestar: (tipo = '') => pedir('api/avisos/testar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(tipo ? { tipo } : {}) }).then(jsonOk),
  emails: forcar => pedir('api/emails' + (forcar ? '?forcar=1' : ''), { cache: 'no-store' }).then(jsonOk),
  emailPdf: id => pedir('api/emails/pdf?id=' + encodeURIComponent(id), { cache: 'no-store' }).then(jsonOk),
  emailAcao: (acao, id, vistas) => pedir('api/emails/' + acao, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, vistas }) }).then(jsonOk),
  emailResto: (id, resto) => pedir('api/emails/resto', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(Object.assign({ id }, resto)) }).then(jsonOk),
  emailConta: c => pedir('api/emails/conta', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  bankNotice: body => pedir('api/avisos/banco', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(jsonOk),
  emailProcurar: () => pedir('api/emails/procurar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }).then(jsonOk),
  chat: () => pedir('api/chat', { cache: 'no-store' }).then(jsonOk),
  chatEnviar: corpo => pedir('api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }).then(jsonOk).finally(() => { S.usoEm = 0; }),
  chatAcao: (id, grupo, estado) => pedir('api/chat/acao', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, grupo, estado }) }).then(jsonOk),
  chatLimpar: () => pedir('api/chat/limpar', { method: 'POST' }).then(jsonOk),
  dadosEntendi: () => pedir('api/dados/entendi', { method: 'POST' }).then(jsonOk),
};
