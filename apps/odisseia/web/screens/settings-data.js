/* Configurações › Dados: exportar, importar, backups e versões. */
import { stashes } from "../components/fields.js";
import { capaAbre, card, lbl } from "../components/header.js";
import { ic } from "../components/icons.js";
import { tabBar } from "../components/list-blocks.js";
import { brDate } from "../components/title-row.js";
import { loadAll } from "../core/changes.js";
import { closeSheet } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S, KIND, api, isTV } from "../core/state.js";
import { ep, enabled, pickPerson, togetherList } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { attrs, asText, html, live, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { backupEvery, HISTORY_NUMBERS, numberFields, USAGE_NUMBERS } from "../shared/number-field.js";
import { again, didNotOpen } from "./home.js";
import { SKEL } from "./research.js";

// quantas cópias guardar, de quanto em quanto tempo e quanto deixar livre
export const COPIES = numberFields({ html, live: valorVivo, look: { field: 'form-field', group: 'choices', choice: 'choice', other: 'page-sel', input: 'inp', error: 'status error', label: (icon, title) => lbl(icon, title), ic: name => ic(name, 'ic-s'), redraw: () => render(),
    arrow: () => ic('chev', 'ic-s arrow'), box: fields => html`<div class="sub-box">${fields}</div>` },
  save: async (key, n) => {
    try { S.e.ajustes = (await api.post('ajustes', { [key]: n })).ajustes; toast('Salvo'); } catch (e) { toast(e.message); }
    render();
  } });

const dimension = n => n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB';
// a data «às» a hora, como nos outros apps («28/11/2026 às 15:37»)
const when = iso => `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)} às ${iso.slice(11, 16)}`;
export const dateTime = iso => when(iso).replace(' às ', ', ');  // No meio de uma frase
export const confirms = (text, a, iconName, label, extra = null, className = 'pri') => html`<div class="confirm-box"><p>${text}</p><div class="actions two-cols"><button class="btn out" data-a="conf-nao">${ic('x', 'ic-s')}Cancelar</button><button class="btn ${className}" data-a="${a}" ${attrs(extra)}>${ic(iconName, 'ic-s')}${label}</button></div></div>`;
function zips(origin, l) {
  return html`<ul class="zips">${l.map(x => {
    const k = `${origin}:${x.nome}`;
    return html`<li><span><b>${when(x.em)}</b><small>${origin === 'backup' ? `${asText(dimension(x.tamanho))} · ${asText(x.nome)}` : x.motivo || 'automática'}</small></span>
        ${S.conf === k ? confirms(origin === 'backup' ? 'Restaurar este backup?' : 'Restaurar esta versão?', 'restaurar', 'archive-restore', 'Restaurar', { 'data-origem': origin, 'data-nome': x.nome })
        : html`<button class="btn out" data-a="conf" data-v="${k}">${ic('archive-restore', 'ic-s')}Restaurar</button>`}</li>`;
  })}</ul>`;
}
// Sem conexão, a janela dizia Carregando… para sempre
const requestData = () => { if (!S.dados) { S.dados = { backups: [], versoes: [], carregando: true }; api.get('dados').then(r => { S.dados = r; render(); }).catch(err => { S.dados = { backups: [], versoes: [], erro: err.message }; render(); }); } };
// As listas na janela
export function zipsSheet(f) {
  requestData();
  const d = S.dados, backup = f.tipo === 'backups', l = backup ? d.backups : d.versoes;
  const body = d.carregando ? html`<p class="lead">Carregando…</p>` : d.erro ? again(d.erro, 'dados-de-novo') : l.length ? zips(backup ? 'backup' : 'versao', l)
    : html`<p class="lead">${backup ? 'Nenhum backup. Toque em Criar backup.' : 'Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.'}</p>`;
  return { titulo: backup ? 'Backups' : 'Versões anteriores', icone: backup ? 'archive' : 'archive-restore', corpo: body };
}
// Com os dados sem abrir, o Exportar e o Criar backup guardariam uma casa vazia: ficam apagados, com o motivo em cima
/* Dados › Importar o que já vi. A janela tem os passos de cada serviço, a procura (no servidor, com a janela aberta ou não) e a conferência: Certos
   (marcados), Dúvidas (a pessoa escolhe) e Não achei. Nada entra antes de ela tocar em Importar */
// Estes não têm arquivo para baixar. O nosso programa (o already-seen.js) é colado no Console do site deles, com a conta já aberta, e baixa a planilha
const BY_PROGRAM = ['disney', 'hbo', 'globoplay', 'apple'];
// o nome e a página da pessoa em cada um vêm da tabela dos streamings; o Outro é nosso
const sourcesAss = () => [...(S.e.historicos || []), { id: 'outro', nome: 'Outro' }];
const sourceAss = id => sourcesAss().find(x => x.id === id) || { id, nome: '', de: 'de' };
const canSignature = () => stashes() && enabled().some(isTV);
const thousand = n => n.toLocaleString('pt-BR');
export const titlesN = n => `${thousand(n)} ${n === 1 ? 'título' : 'títulos'}`;
export const searchSignature = () => S.ass.r && S.ass.r.procura;
const advanceSubscription = p => !!p && (p.estado === 'procurando' || p.estado === 'gravando');
function requestSignature() {
  const A = S.ass;
  if (A.r || A.pedindo) return;
  A.pedindo = true;
  api.get('assistidos').then(bySignature).catch(() => { A.r = { procura: null, ultima: null }; }).finally(() => { A.pedindo = false; render(); });
}
/** O que o servidor disse. Uma procura nova começa com os certos marcados; a que gravou fecha a janela e diz quantos entraram. */
export function bySignature(r) {
  const A = S.ass, p = r.procura, was = searchSignature();
  A.r = r;
  if (p && p.id !== A.id) Object.assign(A, { id: p.id, aba: '', g: {}, certos: true, marcas: {}, erro: '', texto: '' });
  if (!p || (was && was.estado !== p.estado) || !was) A.g = {};
  if (was && !p && r.ultima && r.ultima.id === was.id) {
    toast(`${doneAss(r.ultima)}.`);
    S.dados = null;  // as Versões anteriores ganharam a de antes
    if (S.folha && S.folha.tipo === 'assistidos') closeSheet();
    loadAll().catch(() => {});
  }
  clearTimeout(A.timer);
  if (advanceSubscription(p)) A.timer = setTimeout(lookSignature, 1500);
}
const lookSignature = () => api.get('assistidos').then(bySignature).then(render).catch(() => { S.ass.timer = setTimeout(lookSignature, 5000); });
const doneAss = u => [u.novos ? `${titlesN(u.novos)} ${u.novos === 1 ? 'entrou' : 'entraram'}` : '', u.mudados ? `${titlesN(u.mudados)} da lista ${u.mudados === 1 ? 'mudou' : 'mudaram'}` : ''].filter(Boolean).join(' e ') || 'Nada mudou';
const subscriptionProgress = p => p.estado === 'gravando' ? `Guardando… ${thousand(p.gravados)} de ${thousand(p.gravar)}` : `Procurando… ${thousand(p.feitos)} de ${thousand(p.total)}`;
const statusAss = p => advanceSubscription(p) ? html`<p class="status manual" role="status">${subscriptionProgress(p)}</p>` : p.erro ? html`<p class="status error" role="status">${p.erro}</p>`
  : p.estado === 'parado' ? html`<p class="status manual">Parei em ${thousand(p.feitos)} de ${thousand(p.total)}.</p>` : html`<p class="status">${titlesN(p.certo + p.duvida)} para conferir.</p>`;
function watchedCard() {
  if (!canSignature()) return '';
  requestSignature();
  const p = searchSignature(), u = S.ass.r && S.ass.r.ultima;
  const body = !S.e.tmdb.chave ? html`<p class="lead">Falta a chave do TMDB.</p><div class="actions"><button class="btn out" data-a="ir-config" data-v="integracoes">${ic('key', 'ic-s')}Pôr a chave</button></div>`
    : p ? html`${statusAss(p)}<div class="actions"><button class="btn pri" data-a="ass-abrir" data-v="${p.fonte}">${ic(advanceSubscription(p) ? 'search' : 'visto', 'ic-s')}${advanceSubscription(p) ? 'Ver o andamento' : 'Conferir'}</button></div>`
      : html`<div class="choices c4">${sourcesAss().map(({ id: k, nome: n }) => html`<button class="choice" data-a="ass-abrir" data-v="${k}">${ic(k === 'outro' ? 'pencil' : 'tv', 'ic-s')}${n}</button>`)}</div>`;
  return card('assistidos', 'visto', 'Importar o que já vi', html`<p class="lead">Traz o que a casa viu nos streamings, com o dia de cada título.</p>${body}
      ${u && !p ? html`<div class="watched-last">${S.conf === 'ass-desfazer' ? confirms(`Desfazer a importação? ${u.novos ? `${titlesN(u.novos)} ${u.novos === 1 ? 'sai' : 'saem'} da lista.` : 'O que mudou volta ao que era.'}`, 'ass-desfazer', 'undo-2', 'Desfazer')
  : html`<p class="lead">${sourceAss(u.fonte).nome}, ${brDate(u.em)}: ${doneAss(u)}.</p><div class="actions"><button class="btn out" data-a="conf" data-v="ass-desfazer">${ic('undo-2', 'ic-s')}Desfazer</button></div>`}</div>` : ''}`);
}
export function watchedSheet() {
  requestSignature();
  const A = S.ass, p = searchSignature(), from = sourceAss(p ? p.fonte : A.fonte), title = from.id === 'outro' ? 'Importar uma lista' : `Importar ${from.de} ${from.nome}`, j = (body, foot) => ({ titulo: title, icone: 'visto', corpo: body, pe: foot });
  if (!p && A.colunas) return j(colunasAss(A.colunas), peColunasAss(A.colunas));
  if (!p) return A.pergunta ? j(questionSignature(A.pergunta)) : j(stepsSignature(), footStepsSignature());
  if (advanceSubscription(p)) {
    const [n, t] = p.estado === 'gravando' ? [p.gravados, p.gravar] : [p.feitos, p.total];
    return j(html`${statusAss(p)}<div class="report-track" role="progressbar" aria-label="Andamento" aria-valuemin="0" aria-valuemax="${t}" aria-valuenow="${n}"><i class="report-fill" style="width:${t ? Math.round(n / t * 100) : 0}%"></i></div>
        <p class="note-text">A janela pode ficar fechada.</p>`, p.estado === 'gravando' ? '' : html`<button class="btn out" data-a="ass-ir" data-v="parar">${ic('x', 'ic-s')}Parar</button>`);
  }
  return j(checkSubscriptions(p), footCheckSignature(p));
}
function stepsSignature() {
  const A = S.ass, f = A.fonte, exporter = (S.dados.pages || {}).prime_history, box = (t, ls) => html`<div class="instructions-box"><b>${t}</b><ol class="instructions">${ls.map(l => html`<li>${l}</li>`)}</ol></div>`;
  const paste = (name, ph, note = '') => html`<div class="form-field">${lbl('texto', name, 'ass-texto')}<textarea class="inp" id="ass-texto" rows="5" placeholder="${ph}" .value=${valorVivo(A.texto)}></textarea>${note}</div>`;
  return chunks([A.lendo ? html`<p class="status manual" role="status">Lendo o histórico…</p>` : A.erro ? html`<p class="status error" role="status">${A.erro}</p>` : '', f === 'netflix' ? box('Como baixar o arquivo', [html`Abra o ${site(sourceAss(f).site, 'Histórico de títulos assistidos')} no perfil certo.`, 'No fim da página, toque em Baixar tudo.', 'Escolha aqui o arquivo que baixou.'])
      : f === 'prime' ? chunks([exporter ? box('Na hora, pelo computador', [html`Abra o ${site(exporter, 'exportador no GitHub')} e siga os passos de lá. É da comunidade, não da Amazon.`, 'Escolha aqui o arquivo que baixou.']) : '', box('Pela Amazon, de 1 a 3 dias', ['Na conta da Amazon, abra Dados e privacidade › Solicitar meus dados.', 'Peça os do Prime Video e espere o aviso.', 'Escolha aqui o .zip que baixou.'])])
        : BY_PROGRAM.includes(f) ? html`${box('Pelo computador', [html`Abra ${sourceAss(f).de === 'da' ? 'a' : 'o'} ${site(sourceAss(f).site, sourceAss(f).nome)} no Chrome ou no Edge, no perfil certo.`, 'Toque em Copiar o programa, aqui embaixo.',
          'No site, aperte F12 e escolha a aba Console.', 'Cole e aperte Enter. Se o navegador não deixar colar, escreva o que ele pede e cole de novo.',
          `Abra ${togetherList(['serie', 'filme'].filter(k => enabled().includes(k)).map(k => ({ serie: 'as séries', filme: 'os filmes' })[k]))} que já viu. O que não entrar sozinho, marque em Escolher uma fileira da página.`, 'Toque em Baixar a lista e escolha aqui o arquivo.'])}<div class="actions"><button class="btn out" data-a="ass-programa">${ic('copy', 'ic-s')}Copiar o programa</button></div><p class="note-text">O programa só lê o que o site mostra. Ele não vê a sua senha nem manda nada para fora.</p>`
          : html`<p class="lead">Uma planilha CSV ou uma lista colada, com um título por linha. O dia é opcional.</p>`, S.e.ajustes.quem && S.e.pessoas.length ? html`<div class="form-field">${lbl('users', 'De quem é o histórico')}<div class="choices" role="group" aria-label="De quem é o histórico">${S.e.pessoas.map(x => pickPerson('ass-quem', x, A.quem.includes(x.id), { 'aria-pressed': A.quem.includes(x.id) }))}</div></div>` : '', f === 'netflix' || BY_PROGRAM.includes(f) ? '' : f === 'prime' ? paste('Colar o histórico', 'Cole aqui', html`<p class="note-text">Copie a página ${site(sourceAss(f).site, 'Histórico de exibição')} inteira.</p>`) : paste('Colar a lista', "25/12/2026 Cidade Azul\nVale Cinza T1E5")]);
}
const footStepsSignature = () => {
  const A = S.ass, dis = A.lendo ? { disabled: true } : null, so = A.fonte === 'netflix' || BY_PROGRAM.includes(A.fonte);
  return html`<button class="btn ${so ? 'pri' : 'out'}" data-a="ass-arquivo" ${attrs(dis)}>${ic('subir', 'ic-s')}Escolher arquivo</button>${so ? '' : html`<button class="btn pri" data-a="ass-ler" ${attrs(dis)}>${ic('search', 'ic-s')}Ler o que colei</button>`}`;
};
const questionSignature = q => html`<p class="lead">No arquivo, «${q.nome}» foi visto em <b>${q.texto}</b>. Que dia é esse?</p>
    <div class="choices">${['dma', 'mda'].map(o => html`<button class="choice" data-a="ass-ordem" data-v="${o}">${ic('calendar', 'ic-s')}${new Date(q[o] + 'T12:00:00').toLocaleDateString('pt-BR', { day: 'numeric', month: 'long', year: 'numeric' })}</button>`)}</div>`;

// A planilha que ninguém reconheceu: a pessoa diz qual coluna é qual, ou confere o que a IA sugeriu
const PAPEIS_ASS = [['nome', 'film', 'Título'], ['data', 'calendar', 'Dia em que viu'], ['temp', 'list', 'Temporada'], ['ep', 'play', 'Episódio'], ['perfil', 'users', 'Perfil']];
const exemploAss = (q, i) => (q.linhas.find(l => l[i]) || [])[i] || 'vazia';
const colunasAss = q => html`<p class="lead">${q.ia ? 'Não reconheci as colunas deste arquivo, e a IA sugeriu estas. Confira antes de continuar.' : `Não reconheci as colunas deste arquivo: ${q.nomes.join(', ')}. Diga onde está cada coisa.`}</p>
    ${PAPEIS_ASS.map(([k, iconName, name]) => html`<div class="form-field">${lbl(iconName, name, 'watched-col-' + k)}<select class="inp select" id="watched-col-${k}" data-ass-col="${k}">
      <option value="" .selected=${live(q.escolha[k] == null)}>${k === 'nome' ? 'Escolha a coluna' : 'Não tem'}</option>
      ${q.nomes.map((n, i) => html`<option value="${i}" .selected=${live(q.escolha[k] === i)}>${n} (${exemploAss(q, i)})</option>`)}</select></div>`)}`;
const peColunasAss = q => html`<button class="btn out" data-a="ass-colunas-nao">${ic('back', 'ic-s')}Outro arquivo</button><button class="btn pri" data-a="ass-colunas" ?disabled=${q.escolha.nome == null}>${ic('check', 'ic-s')}Continuar</button>`;

// a conferência
const SUBSCRIPTION_TABS = [['certo', 'Certos', 'check'], ['duvida', 'Dúvidas', 'info'], ['nada', 'Não achei', 'search']];
const subscriptionsTab = p => S.ass.aba && p[S.ass.aba] ? S.ass.aba : (SUBSCRIPTION_TABS.find(([k]) => p[k]) || ['certo'])[0];
/** O que está marcado: a opção do título (0, a primeira) ou -1. Nas Dúvidas, nenhuma até a pessoa escolher. */
const subBrand = (k, g) => S.ass.marcas[k] != null ? S.ass.marcas[k] : g === 'certo' && S.ass.certos ? 0 : -1;
function subscriptionAccount(p) {
  const A = S.ass, vs = Object.values(A.marcas), yes = vs.filter(v => v >= 0).length;
  return A.certos ? p.certo + yes - vs.filter(v => v < 0).length : yes;  // marcar de novo apaga a marca: só fica o que difere
}
export function requestGroupSignature(k) {
  const g = S.ass.g[k] || (S.ass.g[k] = { itens: [], total: null, pedindo: false, erro: '' });
  if (g.pedindo) return;
  Object.assign(g, { pedindo: true, erro: '' });
  api.get(`assistidos?grupo=${k}&de=${g.itens.length}`).then(r => { g.itens = g.itens.concat(r.itens); g.total = r.total; }).catch(err => { g.erro = err.message; }).finally(() => { g.pedindo = false; render(); });
}
const srcAss = o => o.capa ? `api/img/w92${o.capa}` : '';
const subscriptionCover = o => capaAbre(srcAss(o)) ? html`<img class="front-cover" src="${srcAss(o)}" data-ic="${KIND[o.tipo][1]}" alt="" width="46" height="69" loading="lazy" decoding="async">` : html`<span class="front-cover">${ic(KIND[o.tipo][1])}</span>`;
const subRow = (action, on, o, rows) => html`<li class="line-heading"><button class="heading" ${attrs(action)} aria-pressed="${on}"><span class="brand-mark${on ? ' on' : ''}">${ic('check', 'ic-s')}</span>${subscriptionCover(o)}<span class="t-txt"><b>${o.nome}</b>${rows.filter(Boolean)}</span></button></li>`;
const p1 = (...xs) => html`<small>${xs.filter(Boolean).join(' · ')}</small>`;
function winsAss(x) {
  const where = x.ops[0].tipo !== 'serie' || !x.parou ? '' : x.parou[2] ? 'Série inteira' : x.parou[0] ? `Parou em ${ep(x.parou[0], x.parou[1])}` : '';
  const already = { dia: 'Na lista: ganha o dia', quem: 'Na lista: ganha quem viu', visto: 'Na lista: passa a Visto', ep: `Na lista: ${where.toLowerCase().replace(/^parou em t/, 'parou em T')}` }[x.muda];
  return already ? html`<small class="dest">${already}</small>` : where ? p1(where) : '';
}
function checkSubscriptions(p) {
  const A = S.ass, k = subscriptionsTab(p), g = A.g[k];
  if (!g && p[k]) setTimeout(() => requestGroupSignature(k));
  const day = x => x.dia ? brDate(x.dia) : 'sem o dia', found = o => [KIND[o.tipo][0], o.ano];
  const rows = !g ? '' : k === 'certo' ? html`<ul class="headings">${g.itens.map(x => { const o = x.ops[0]; return subRow({ 'data-a': 'ass-marcar', 'data-k': x.k }, subBrand(x.k, k) >= 0, o, [p1(...found(o), day(x)), winsAss(x)]); })}</ul>`
    : k === 'duvida' ? chunks(g.itens.map(x => html`<div class="watched-doubt"><p class="lead"><b>${x.nome}</b> · ${day(x)}</p><ul class="headings">${x.ops.map((o, i) => subRow({ 'data-a': 'ass-opcao', 'data-k': x.k, 'data-i': i }, subBrand(x.k, k) === i, o, [p1(...found(o), o.original !== o.nome ? o.original : '')]))}</ul></div>`))
      : html`<ul class="mem-list">${g.itens.map(x => html`<li><span><b>${x.nome}</b><small>${day(x)}</small></span></li>`)}</ul>`;
  const stays = [p.iguais ? `${titlesN(p.iguais)} já ${p.iguais === 1 ? 'está' : 'estão'} na lista, sem nada a mudar.` : '',
    p.fora ? `${titlesN(p.fora)} ${p.fora === 1 ? 'ficou' : 'ficaram'} de fora: o tipo está desligado em Opções.` : ''].filter(Boolean);
  const tabs = SUBSCRIPTION_TABS.filter(([a]) => p[a]);
  return html`${p.erro || p.estado === 'parado' ? statusAss(p) : ''}${p.estado === 'parado' ? html`<div class="actions"><button class="btn out" data-a="ass-ir" data-v="continuar">${ic('play', 'ic-s')}Continuar a procura</button></div>` : ''}
      ${stays.length ? html`<p class="lead">${stays.join(' ')}</p>` : ''}
      ${tabs.length > 1 ? tabBar(chunks(tabs.map(([a, n, i]) => html`<button role="tab" aria-selected="${a === k}" class="${a === k ? 'on' : ''}" data-a="ass-aba" data-v="${a}">${ic(i, 'ic-s')}${n} ${thousand(p[a])}</button>`)), 'cfg watched-tabs', 'O que achei') : ''}
      ${!p[k] ? (p.iguais ? '' : html`<p class="empty-text">Nenhum título para importar.</p>`) : k === 'certo' ? html`<div class="actions watched-all"><button class="btn out" data-a="ass-todos">${ic(A.certos ? 'x' : 'check', 'ic-s')}${A.certos ? 'Desmarcar todos' : 'Marcar todos'}</button></div>`
  : html`<p class="lead watched-phrase">${k === 'duvida' ? 'Marque o título certo. Os que ficarem sem marca não entram.' : 'O TMDB não tem estes nomes. Procure no Adicionar com outro nome.'}</p>`}
      ${rows}${g && g.erro ? again(g.erro, 'ass-mais', k) : g && g.total > g.itens.length ? html`<div class="actions see-all"><button class="btn out" data-a="ass-mais" data-v="${k}" ?disabled=${g.pedindo}>${ic('chev', 'ic-s below')}Ver mais (${thousand(g.total - g.itens.length)})</button></div>` : p[k] && (!g || g.total == null) ? SKEL : ''}`;
}
function footCheckSignature(p) {
  const n = subscriptionAccount(p);
  return S.conf === 'ass-cancelar' ? html`<p class="confirm">Descartar o que achei neste histórico?</p><button class="btn out" data-a="conf-nao">${ic('x', 'ic-s')}Cancelar</button><button class="btn risk" data-a="ass-ir" data-v="cancelar">${ic('x', 'ic-s')}Descartar</button>`
    : html`<button class="btn risk only-ic" data-a="conf" data-v="ass-cancelar" aria-label="Descartar" title="Descartar">${ic('trash', 'ic-s')}</button><button class="btn pri" data-a="ass-gravar" ?disabled=${!n}>${ic('check', 'ic-s')}Importar ${titlesN(n)}</button>`;
}
export async function readSubs(body) {
  const A = S.ass;
  Object.assign(A, { lendo: true, erro: '', pergunta: null, colunas: null });
  render();
  try {
    const r = await api.post('assistidos', Object.assign({ acao: 'ler', fonte: A.fonte, quem: A.quem }, body));
    if (r.pergunta) A.pergunta = Object.assign(r.pergunta, { corpo: body });
    else if (r.colunas) A.colunas = Object.assign(r.colunas, { corpo: body });
    else bySignature(r);
  } catch (err) { A.erro = err.message; }
  A.lendo = false;
  render();
}
// O que muda por decisão de fora, que o servidor busca sozinho (o data/tables.py)
const tablesCard = () => card('tabelas', 'tabela', 'Tabelas', html`<p class="lead">Preços e outros valores que mudam de fora. O OdisseIA atualiza sozinho.</p>
        ${(S.dados.tables || []).map(t => html`<div class="export-line"><div><b>${ic('tabela', 'ic-s')}${t.nome}</b><span>${t.conferida ? `Conferida em ${t.conferida.split('-').reverse().join('/')}.` : 'O Google não publica este número.'} <a class="site" href=${t.fonte} target="_blank" rel="noopener noreferrer" aria-label="Ver a fonte: ${t.nome}">Ver a fonte</a></span></div></div>`)}
        <div class="actions"><button class="btn out" data-a="tables-refresh" ?disabled=${!!S.tablesBusy}>${ic('refresh', 'ic-s')}${S.tablesBusy ? 'Buscando…' : 'Atualizar agora'}</button></div>`);
export function refreshTables() {
  S.tablesBusy = true;
  render();
  return api.post('tables/refresh', {}).then(({ changed, failed, tables }) => {
    S.dados = { ...S.dados, tables };
    toast(failed ? 'Não consegui buscar agora. Continua valendo a tabela que está aqui.' : changed.length ? `Tabela nova: ${changed.join(', ')}` : 'As tabelas já estão em dia');
  }).catch(err => toast(err.message)).finally(() => { S.tablesBusy = false; render(); });
}
export function dataTab() {
  requestData();
  const bad = S.e.nao_abriu, zip = html`${ic('baixar', 'ic-s')}Baixar ZIP`, owner = manages();
  const download = (route, labelText) => bad ? html`<button type="button" class="btn out" disabled>${labelText}</button>` : html`<a class="btn out" href="api/dados/${route}" download>${labelText}</a>`;
  const row = (iconName, name, txt, button) => html`<div class="export-line"><div><b>${ic(iconName, 'ic-s')}${name}</b><span>${txt}</span></div>${button}</div>`;
  // Os dados não passaram para o banco (sem espaço, por exemplo): o app segue nos arquivos de antes
  const noBank = S.e.sem_banco && !bad ? card('sem-banco', 'alert', 'Os dados não mudaram de lugar', html`<p class="lead">Não consegui atualizar onde os dados ficam guardados. Nada se perdeu. Confira o espaço livre e reinicie o OdisseIA.</p>`) : '';
  return chunks([noBank, bad ? card('nao-abriu', 'alert', 'Os dados não abriram', html`<p class="lead">${didNotOpen()}</p><p class="lead">Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma lista vazia.</p>`) : '', card('exportar', 'baixar', 'Exportar', html`<p class="lead">Um arquivo para guardar ou levar para outra casa.</p>
        ${row('archive', 'Tudo (ZIP)', 'A lista, as categorias e as capas. As chaves e as contas das lojas não vão junto.', download('exportar', zip))}
        ${row('tabela', 'Planilha (Excel)', 'A lista, com a situação, quem, a categoria e a data em que viu.', download('planilha', html`${ic('baixar', 'ic-s')}Baixar Excel`))}
        ${owner ? row('database', 'Banco de dados (SQLite)', 'Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.', download('banco', html`${ic('baixar', 'ic-s')}Baixar banco de dados`)) : ''}`), card('backup', 'archive', 'Backup na pasta share', html`<p class="lead">Cópia completa em <code>share/odisseia/backups</code>. ${ofHome().backups('OdisseIA')}</p>
        <div class="actions${owner ? ' two-cols' : ''}"><button class="btn pri" data-a="backup" ?disabled=${bad}>${ic('archive', 'ic-s')}Criar backup</button>${owner ? html`<button class="btn out" data-a="ver-zips" data-v="backups">${ic('archive-restore', 'ic-s')}Ver backups</button>` : ''}</div>
        ${S.dados.sem_espaco && S.e.ajustes.backup_auto ? html`<p class="status error" role="status">O backup sozinho está parado: falta espaço livre no ${ofHome().maquina}. Libere espaço.</p>` : ''}
        <div class="line-sw"><div><b>${ic('calendar-clock', 'ic-s')}Criar backup sozinho</b><span>${backupEvery(S.e.ajustes.backup_dias)}</span></div>
          <button class="sw${S.e.ajustes.backup_auto ? ' on' : ''}" data-a="aj" data-k="backup_auto" role="switch" aria-checked="${S.e.ajustes.backup_auto}" aria-label="Criar backup sozinho" ?disabled=${bad}></button></div>
        ${COPIES.backup(S.e.ajustes, S.e.ajustes.backup_auto)}`), tablesCard(), watchedCard(), owner ? chunks([card('importar', 'subir', 'Importar', html`<p class="lead">O arquivo de um Exportar ou de um backup. Troca tudo o que há agora.</p>
        ${S.importar && S.importar.sending ? html`<p class="status" role="status">${S.importar.sending}</p>` : S.importar ? confirms(`Trocar tudo pelo arquivo ${S.importar.nome}?`, 'importar', 'subir', 'Importar') : html`<div class="actions"><button class="btn out" data-a="escolher">${ic('subir', 'ic-s')}Escolher arquivo</button></div>`}`), card('versoes', 'archive-restore', 'Versões anteriores', html`<p class="lead">O OdisseIA guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.</p>
        <div class="actions"><button class="btn out" data-a="ver-zips" data-v="versoes">${ic('archive-restore', 'ic-s')}Ver versões</button></div>
        ${COPIES.versions(S.e.ajustes)}`)]) : '', card('onde', 'database', 'Onde ficam os dados', html`<p class="lead">${ofHome().dados('odisseia', html`Dentro do OdisseIA. Entram no backup do Home Assistant.`)}</p>
        ${S.e.ajustes.ia ? html`<p class="lead">A Memória da IA é de todos os módulos e fica na pasta share (<code>share/familia</code>).</p>` : ''}${COPIES.of('where', { ...HISTORY_NUMBERS, ...(S.e.ajustes.ia ? USAGE_NUMBERS : {}) }, S.e.ajustes)}`), owner ? card('zerar', 'trash', 'Começar do zero', html`<p class="lead">Apaga os títulos, as capas e a Conversa. As configurações ficam. Antes, o OdisseIA guarda uma cópia em Versões anteriores.</p>
        ${S.conf === 'zerar' ? confirms('Apagar tudo agora?', 'zerar', 'trash', 'Apagar tudo', null, 'risk') : html`<div class="actions"><button class="btn risk" data-a="conf" data-v="zerar">${ic('trash', 'ic-s')}Apagar tudo</button></div>`}`) : '']);
}
