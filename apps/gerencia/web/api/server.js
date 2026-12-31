/* Os pedidos ao servidor. */
import { ic } from "../components/date-field.js";
import { S } from "../core/state.js";
import { attrs, html } from "../shared/lit.js";

/* ------------------------------------------------------------------ API */
/* Todo pedido ao servidor sai daqui. Sem rede, o fetch dá um erro do navegador, em inglês («Failed to fetch»), e com o app parado ou reiniciando o
   Home Assistant responde 502: a pessoa lê o que houve e o que fazer. semRede: a tela que não carregou diz só o começo (curto), com o Tentar de
   novo, e carrega sozinha na volta (o whenToReturn). O GerencIA responde em JSON (só o relatório vem numa página, com 200): um erro numa página, ou
   uma página no lugar dos dados («Unexpected token '<'»), é do Home Assistant ou do endereço de fora da casa */
export const OFFLINE = { rede: [`Sem conexão com o ${globalThis.appsDoSite?.casa().onde || "Home Assistant"}.`, 'Tente de novo.'], app: ['O GerencIA não respondeu.', 'Espere um pouco e tente de novo.'],
  sessao: [`A sessão do ${globalThis.appsDoSite?.casa().onde || "Home Assistant"} expirou.`, 'Recarregue a página.'] };
export const offline = k => Object.assign(new Error(OFFLINE[k].join(' ')), { semRede: true, curto: OFFLINE[k][0] });
export async function askFor(url, op) {
  let r;
  try { r = await fetch(url, op); } catch (e) { throw e && e.name === 'AbortError' ? e : offline('rede'); }
  if (!r.ok && !/json/.test(r.headers.get('Content-Type') || '')) throw offline(r.status === 401 || r.status === 403 ? 'sessao' : 'app');
  return r;
}
// o que não deu certo (antes) e o porquê; sem conexão ou com os dados que não abriram, a frase do porquê já diz tudo
export const failedMsg = (before, e) => e && (e.semRede || e.codigo === 'nao_abriu' || e.codigo === 'so_adm') ? e.message : before + ' ' + ((e && e.message) || '');
// o que falhou sem conexão se refaz sozinho: a cada 5 segundos, com a tela à vista, e quando o aparelho diz que a rede voltou
export const NO_NETWORK = { fazer: new Map(), t: null };
export function whenToReturn(name, make) {
  NO_NETWORK.fazer.set(name, make);
  if (!NO_NETWORK.t) NO_NETWORK.t = setInterval(checkReturn, 5000);
}
function checkReturn() {
  if (document.hidden || !NO_NETWORK.fazer.size) return;
  askFor('api/rev', { cache: 'no-store' }).then(r => {
    if (!r.ok) return;
    const make = [...NO_NETWORK.fazer.values()];
    NO_NETWORK.fazer.clear(); clearInterval(NO_NETWORK.t); NO_NETWORK.t = null;
    make.forEach(f => f());
  }).catch(() => {});
}
window.addEventListener('online', checkReturn);
document.addEventListener('visibilitychange', checkReturn);
// A busca que não acha nada diz o mesmo em toda tela (a frase dos 8 apps), com o Limpar embaixo (o que o X do campo faz)
export const nothingFound = (action, where = '') => html`Nada com esse nome${where}. Tente outra palavra.<br><br><button type="button" class="btn out" ${attrs(action)}>${ic('x')}Limpar</button>`;
export const failureHtml = (text, action) => html`<div class="empty-text">${text}<br><br><button type="button" class="btn out" ${attrs(action)}>${ic('refresh')}Tentar de novo</button></div>`;
/* o que um cartão ou uma janela pede sozinho e não chegou fica em FALTA, com a frase. Antes, um dizia «Nenhuma senha cadastrada.», outro
   ficava em Carregando… para sempre. O lugar dele mostra a frase com o Tentar de novo, não pede de novo a cada desenho e, sem conexão,
   se completa sozinho na volta. */
export const MISSING = new Map();  // o nome do pedido -> { texto, pedir }
export function wasMissing(name, e, askFor) {
  MISSING.set(name, { texto: e.semRede ? e.curto : e.message, pedir: askFor });
  if (e.semRede) whenToReturn(name, () => requestAgain(name));
}
export function requestAgain(name) {
  const x = MISSING.get(name);
  MISSING.delete(name);
  NO_NETWORK.fazer.delete(name);
  if (x) x.pedir();
}
const again = name => ({ 'data-a': 'falta-de-novo', 'data-v': name });
export const missingCard = name => MISSING.has(name) ? html`<div class="status manual">${MISSING.get(name).texto}</div>
    <button class="btn out" ${attrs(again(name))}>${ic('refresh')}Tentar de novo</button>` : '';
export const missingDialog = name => MISSING.has(name) ? failureHtml(MISSING.get(name).texto, again(name)) : '';
export async function jsonOk(r) {
  if (r.ok) return r.json().catch(e => { throw e && e.name === 'AbortError' ? e : offline('app'); });
  let msg = `Erro ${r.status}`, code = '';
  try { const j = await r.json(); msg = j.erro || msg; code = j.codigo || ''; } catch { /* sem corpo */ }
  throw Object.assign(new Error(msg), { codigo: code });
}
// O arquivo grande do Importar vai em partes: o Home Assistant corta o pedido de mais de 16 MB. Uma parte que falha pela conexão vai de novo
const WHOLE_FILE = 8 << 20;
const pause = ms => new Promise(done => setTimeout(done, ms));
async function inParts(file, progress = () => {}) {
  const post = (route, c) => askFor(`api/importar/${route}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk);
  const { id, parte: size } = await post('comecar', { tamanho: file.size });
  try {
    for (let from = 0, failed = 0; from < file.size;) {
      progress(from, file.size);
      try {
        const r = await askFor(`api/importar/parte?id=${id}&de=${from}`, { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file.slice(from, from + size) }).then(jsonOk);
        from = r.recebido;
        failed = 0;
      } catch (e) {
        if (++failed > 3) throw e;
        await pause(1500 * failed);
      }
    }
    progress(file.size, file.size);
  } catch (e) { post('desistir', { id }).catch(() => {}); throw e; }
  return post('fim', { id, tamanho: file.size, nome: file.name });
}
export const apiServer = {
  state: () => askFor('api/state', { cache: 'no-store' }).then(jsonOk),
  previsao: () => askFor('api/previsao', { cache: 'no-store', priority: 'low' }).then(jsonOk),
  pix: c => askFor('api/pix', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  cambio: () => askFor('api/cambio', { cache: 'no-store', priority: 'low' }).then(jsonOk),
  banksList: () => askFor('api/bancos/lista', { priority: 'low' }).then(jsonOk),
  energia: () => askFor('api/energia', { cache: 'no-store', priority: 'low' }).then(jsonOk),
  changeEnergy: c => askFor('api/energia', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  cotacoes: () => askFor('api/cotacoes', { cache: 'no-store', priority: 'low' }).then(jsonOk),
  changeQuotes: c => askFor('api/cotacoes', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  fundos: () => askFor('api/fundos', { cache: 'no-store', priority: 'low' }).then(jsonOk),
  fundosMudar: c => askFor('api/fundos', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  banksChange: c => askFor('api/bancos', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  async save(body) {
    const r = await askFor('api/state', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (r.status === 409) { const e = new Error('conflito'); e.conflito = true; e.d = await r.json(); throw e; }
    return jsonOk(r);
  },
  indices: v => askFor('api/indices', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(v) }).then(jsonOk),
  refreshIndices: () => askFor('api/indices/atualizar', { method: 'POST' }).then(jsonOk),
  backup: () => askFor('api/backup', { method: 'POST' }).then(jsonOk),
  importar: (f, progress) => f.size > WHOLE_FILE ? inParts(f, progress) : askFor('api/importar', { method: 'POST', headers: { 'X-Nome-Arquivo': encodeURIComponent(f.name) }, body: f }).then(jsonOk),
  versoes: () => askFor('api/versoes', { cache: 'no-store' }).then(jsonOk),
  novidades: () => askFor('api/novidades', { cache: 'no-store' }).then(jsonOk),  // O Sobre › Novidades da versão
  restaurar: name => askFor('api/versoes/restaurar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nome: name }) }).then(jsonOk),
  foto: jpg => askFor('api/fotos', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ jpg }) }).then(jsonOk),
  iaStatus: () => askFor('api/ia/status', { cache: 'no-store' }).then(jsonOk),
  extrato: body => askFor('api/extrato', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(jsonOk),
  aiRead: body => askFor('api/ia/ler', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(jsonOk).finally(() => { S.usoEm = 0; }),
  benefitsExplain: body => askFor('api/beneficios/explicar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(jsonOk).finally(() => { S.usoEm = 0; }),
  benefitsRead: body => askFor('api/beneficios/ler', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(jsonOk).finally(() => { S.usoEm = 0; }),
  // O Procurar de todos (Benefícios de Cartões e Benefícios Gerais) e o que ele achou para conferir
  benefitsBatch: () => askFor('api/beneficios/lote', { cache: 'no-store' }).then(jsonOk),
  benefitsBatchStart: body => askFor('api/beneficios/lote', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(jsonOk),
  benefitsBatchStop: () => askFor('api/beneficios/lote/parar', { method: 'POST' }).then(jsonOk),
  benefitsRemoveFind: origin => askFor('api/beneficios/achados/tirar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ origem: origin }) }).then(jsonOk),
  readMiles: body => askFor('api/milhas/ler', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(jsonOk).finally(() => { S.usoEm = 0; }),
  dicas: () => askFor('api/dicas', { cache: 'no-store' }).then(jsonOk),
  bens: () => askFor('api/bens', { cache: 'no-store' }).then(jsonOk),
  usoCartoes: () => askFor('api/graficos/uso', { cache: 'no-store' }).then(jsonOk),
  refreshTables: () => askFor('api/tables/refresh', { method: 'POST' }).then(jsonOk),
  assetsRefresh: () => askFor('api/bens/atualizar', { method: 'POST' }).then(jsonOk),
  aiUsage: () => askFor('api/ia/uso', { cache: 'no-store' }).then(jsonOk),
  spokenStatus: newItem => askFor(`api/voz/status${newItem ? '?novo=1' : ''}`, { cache: 'no-store' }).then(jsonOk),
  memoria: () => askFor('api/memoria-ia', { cache: 'no-store' }).then(jsonOk),
  memoryChange: c => askFor('api/memoria-ia', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  spokenText: pcm => askFor('api/voz', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: pcm }).then(jsonOk),
  backups: () => askFor('api/backups', { cache: 'no-store' }).then(jsonOk),
  restoreBackup: name => askFor('api/backups/restaurar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nome: name }) }).then(jsonOk),
  checkTips: () => askFor('api/dicas/conferir', { method: 'POST' }).then(jsonOk),
  oportunidades: () => askFor('api/oportunidades', { cache: 'no-store' }).then(jsonOk),
  oportCheck: force => askFor('api/oportunidades/conferir', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ forcar: force !== false }) }).then(jsonOk),
  oportTest: () => askFor('api/oportunidades/testar', { method: 'POST' }).then(jsonOk),
  promocoes: () => askFor('api/promocoes', { cache: 'no-store' }).then(jsonOk),
  promosCheck: () => askFor('api/promocoes/conferir', { method: 'POST' }).then(jsonOk),
  avisoPessoas: () => askFor('api/avisos/pessoas', { cache: 'no-store' }).then(jsonOk),
  acesso: body => askFor('api/acesso', body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : { cache: 'no-store' }).then(jsonOk),
  senhas: () => askFor('api/senhas', { cache: 'no-store' }).then(jsonOk),
  passwordNew: (name, password) => askFor('api/senhas', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nome: name, senha: password }) }).then(jsonOk),
  passwordDelete: id => askFor('api/senhas/apagar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id }) }).then(jsonOk),
  testNotice: (kind = '') => askFor('api/avisos/testar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(kind ? { tipo: kind } : {}) }).then(jsonOk),
  emails: force => askFor('api/emails' + (force ? '?forcar=1' : ''), { cache: 'no-store' }).then(jsonOk),
  emailPdf: id => askFor('api/emails/pdf?id=' + encodeURIComponent(id), { cache: 'no-store' }).then(jsonOk),
  emailAction: (action, id, sights) => askFor('api/emails/' + action, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, vistas: sights }) }).then(jsonOk),
  emailRest: (id, rest) => askFor('api/emails/resto', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(Object.assign({ id }, rest)) }).then(jsonOk),
  emailAccount: c => askFor('api/emails/conta', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }).then(jsonOk),
  bankNotice: body => askFor('api/avisos/banco', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(jsonOk),
  emailSearch: () => askFor('api/emails/procurar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }).then(jsonOk),
  chat: n => askFor(`api/chat${n ? `?n=${n}` : ''}`, { cache: 'no-store' }).then(jsonOk),
  chatSend: body => askFor('api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(jsonOk).finally(() => { S.usoEm = 0; }),
  chatDoAction: (id, group, state) => askFor('api/chat/acao', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, grupo: group, estado: state }) }).then(jsonOk),
  chatClear: () => askFor('api/chat/limpar', { method: 'POST' }).then(jsonOk),
  dadosEntendi: () => askFor('api/dados/entendi', { method: 'POST' }).then(jsonOk),
};
