/* Configurações › Dados: exportar, importar, backups e versões. */
import { guarda } from "../components/fields.js";
import { card, lbl } from "../components/header.js";
import { esc, ic } from "../components/icons.js";
import { barraAbas } from "../components/list-blocks.js";
import { dataBR } from "../components/title-row.js";
import { carregar } from "../core/changes.js";
import { fecharFolha } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S, TIPO, api, ehTV } from "../core/state.js";
import { ep, ligados, pickPessoa } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { toast } from "../shared/toast.js";
import { deNovo, naoAbriu } from "./home.js";
import { SKEL } from "./research.js";

const tamanho = n => n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB';
// a data «às» a hora, como nos outros apps («28/11/2026 às 15:37»)
const quando = iso => `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)} às ${iso.slice(11, 16)}`;
export const dataHora = iso => quando(iso).replace(' às ', ', ');  // No meio de uma frase
export const confirma = (texto, a, icone, rotulo, extra = '', classe = 'pri') => `<div class="conf-box"><p>${esc(texto)}</p><div class="acoes dois"><button class="btn out" data-a="conf-nao">${ic('x', 'ic-s')}Cancelar</button><button class="btn ${classe}" data-a="${a}" ${extra}>${ic(icone, 'ic-s')}${rotulo}</button></div></div>`;
function zips(origem, l) {
  return `<ul class="zips">${l.map(x => {
    const k = `${origem}:${x.nome}`;
    return `<li><span><b>${esc(quando(x.em))}</b><small>${origem === 'backup' ? `${esc(tamanho(x.tamanho))} · ${esc(x.nome)}` : esc(x.motivo || 'automática')}</small></span>
        ${S.conf === k ? confirma(origem === 'backup' ? 'Restaurar este backup?' : 'Restaurar esta versão?', 'restaurar', 'refresh', 'Restaurar', `data-origem="${origem}" data-nome="${esc(x.nome)}"`)
        : `<button class="btn out" data-a="conf" data-v="${esc(k)}">${ic('refresh', 'ic-s')}Restaurar</button>`}</li>`;
  }).join('')}</ul>`;
}
// Sem conexão, a janela dizia Carregando… para sempre
const pedirDados = () => { if (!S.dados) { S.dados = { backups: [], versoes: [], carregando: true }; api.get('dados').then(r => { S.dados = r; render(); }).catch(err => { S.dados = { backups: [], versoes: [], erro: err.message }; render(); }); } };
// As listas na janela
export function folhaZips(f) {
  pedirDados();
  const d = S.dados, backup = f.tipo === 'backups', l = backup ? d.backups : d.versoes;
  const corpo = d.carregando ? '<p class="lead">Carregando…</p>' : d.erro ? deNovo(d.erro, 'dados-de-novo') : l.length ? zips(backup ? 'backup' : 'versao', l)
    : `<p class="lead">${backup ? 'Nenhum backup. Toque em Criar backup.' : 'Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.'}</p>`;
  return { titulo: backup ? 'Backups' : 'Versões anteriores', icone: backup ? 'archive' : 'archive-restore', corpo };
}
// Com os dados sem abrir, o Exportar e o Criar backup guardariam uma casa vazia: ficam apagados, com o motivo em cima
/* Dados › Importar o que já vi. A janela tem os passos de cada serviço, a procura (no servidor, com a janela aberta ou não) e a conferência: Certos
   (marcados), Dúvidas (a pessoa escolhe) e Não achei. Nada entra antes de ela tocar em Importar */
const EXPORTADOR = 'https://github.com/caret-collective/watch-history-exporter-for-amazon-prime-video';
// Estes não têm arquivo para baixar. O nosso programa (o ja-vi.js) é colado no Console do site deles, com a conta já aberta, e baixa a planilha
const SITE_ASS = { disney: 'https://www.disneyplus.com/', hbo: 'https://play.hbomax.com/', globoplay: 'https://globoplay.globo.com/', apple: 'https://tv.apple.com/' };
const FONTES_ASS = { netflix: ['Netflix', 'Importar da Netflix'], prime: ['Prime Video', 'Importar do Prime Video'],
  disney: ['Disney+', 'Importar do Disney+'], hbo: ['HBO Max', 'Importar da HBO Max'], globoplay: ['Globoplay', 'Importar do Globoplay'], apple: ['Apple TV', 'Importar da Apple TV'], outro: ['Outro', 'Importar uma lista'] };
const podeAss = () => guarda() && ligados().some(ehTV);
const mil = n => n.toLocaleString('pt-BR');
export const titulosN = n => `${mil(n)} ${n === 1 ? 'título' : 'títulos'}`;
export const procuraAss = () => S.ass.r && S.ass.r.procura;
const andaAss = p => !!p && (p.estado === 'procurando' || p.estado === 'gravando');
function pedirAss() {
  const A = S.ass;
  if (A.r || A.pedindo) return;
  A.pedindo = true;
  api.get('assistidos').then(porAss).catch(() => { A.r = { procura: null, ultima: null }; }).finally(() => { A.pedindo = false; render(); });
}
/** O que o servidor disse. Uma procura nova começa com os certos marcados; a que gravou fecha a janela e diz quantos entraram. */
export function porAss(r) {
  const A = S.ass, p = r.procura, era = procuraAss();
  A.r = r;
  if (p && p.id !== A.id) Object.assign(A, { id: p.id, aba: '', g: {}, certos: true, marcas: {}, erro: '', texto: '' });
  if (!p || (era && era.estado !== p.estado) || !era) A.g = {};
  if (era && !p && r.ultima && r.ultima.id === era.id) {
    toast(`${feitosAss(r.ultima)}.`);
    S.dados = null;  // as Versões anteriores ganharam a de antes
    if (S.folha && S.folha.tipo === 'assistidos') fecharFolha();
    carregar().catch(() => {});
  }
  clearTimeout(A.timer);
  if (andaAss(p)) A.timer = setTimeout(olharAss, 1500);
}
const olharAss = () => api.get('assistidos').then(porAss).then(render).catch(() => { S.ass.timer = setTimeout(olharAss, 5000); });
const feitosAss = u => [u.novos ? `${titulosN(u.novos)} ${u.novos === 1 ? 'entrou' : 'entraram'}` : '', u.mudados ? `${titulosN(u.mudados)} da lista ${u.mudados === 1 ? 'mudou' : 'mudaram'}` : ''].filter(Boolean).join(' e ') || 'Nada mudou';
const andamentoAss = p => p.estado === 'gravando' ? `Guardando… ${mil(p.gravados)} de ${mil(p.gravar)}` : `Procurando… ${mil(p.feitos)} de ${mil(p.total)}`;
const statusAss = p => andaAss(p) ? `<p class="status manual" role="status">${andamentoAss(p)}</p>` : p.erro ? `<p class="status erro" role="status">${esc(p.erro)}</p>`
  : p.estado === 'parado' ? `<p class="status manual">Parei em ${mil(p.feitos)} de ${mil(p.total)}.</p>` : `<p class="status">${titulosN(p.certo + p.duvida)} para conferir.</p>`;
function cardAssistidos() {
  if (!podeAss()) return '';
  pedirAss();
  const p = procuraAss(), u = S.ass.r && S.ass.r.ultima;
  const corpo = !S.e.tmdb.chave ? `<p class="lead">Falta a chave do TMDB.</p><div class="acoes"><button class="btn out" data-a="ir-config" data-v="integracoes">${ic('key', 'ic-s')}Pôr a chave</button></div>`
    : p ? `${statusAss(p)}<div class="acoes"><button class="btn pri" data-a="ass-abrir" data-v="${esc(p.fonte)}">${ic(andaAss(p) ? 'search' : 'visto', 'ic-s')}${andaAss(p) ? 'Ver o andamento' : 'Conferir'}</button></div>`
      : `<div class="escolhas c4">${Object.entries(FONTES_ASS).map(([k, [n]]) => `<button class="escolha" data-a="ass-abrir" data-v="${k}">${ic(k === 'outro' ? 'list' : 'tv', 'ic-s')}${n}</button>`).join('')}</div>`;
  return card('assistidos', 'visto', 'Importar o que já vi', `<p class="lead">Traz o que a casa viu nos streamings, com o dia de cada título.</p>${corpo}
      ${u && !p ? `<div class="ass-ultima">${S.conf === 'ass-desfazer' ? confirma(`Desfazer a importação? ${u.novos ? `${titulosN(u.novos)} ${u.novos === 1 ? 'sai' : 'saem'} da lista.` : 'O que mudou volta ao que era.'}`, 'ass-desfazer', 'back', 'Desfazer')
  : `<p class="lead">${FONTES_ASS[u.fonte][0]}, ${dataBR(u.em)}: ${feitosAss(u)}.</p><div class="acoes"><button class="btn out" data-a="conf" data-v="ass-desfazer">${ic('back', 'ic-s')}Desfazer</button></div>`}</div>` : ''}`);
}
export function folhaAssistidos() {
  pedirAss();
  const A = S.ass, p = procuraAss(), titulo = FONTES_ASS[p ? p.fonte : A.fonte][1], j = (corpo, pe) => ({ titulo, icone: 'visto', corpo, pe });
  if (!p) return A.pergunta ? j(perguntaAss(A.pergunta)) : j(passosAss(), pePassosAss());
  if (andaAss(p)) {
    const [n, t] = p.estado === 'gravando' ? [p.gravados, p.gravar] : [p.feitos, p.total];
    return j(`${statusAss(p)}<div class="rel-track" role="progressbar" aria-label="Andamento" aria-valuemin="0" aria-valuemax="${t}" aria-valuenow="${n}"><i class="rel-fill" style="width:${t ? Math.round(n / t * 100) : 0}%"></i></div>
        <p class="nota">A janela pode ficar fechada.</p>`, p.estado === 'gravando' ? '' : `<button class="btn out" data-a="ass-ir" data-v="parar">${ic('x', 'ic-s')}Parar</button>`);
  }
  return j(conferirAss(p), peConferirAss(p));
}
function passosAss() {
  const A = S.ass, f = A.fonte, caixa = (t, ls) => `<div class="passos-box"><b>${t}</b><ol class="passos">${ls.map(l => `<li>${l}</li>`).join('')}</ol></div>`;
  const colar = (nome, ph, nota = '') => `<div class="campo">${lbl('texto', nome, 'ass-texto')}<textarea class="inp" id="ass-texto" rows="5" placeholder="${ph}">${esc(A.texto)}</textarea>${nota}</div>`;
  return (A.lendo ? '<p class="status manual" role="status">Lendo o histórico…</p>' : A.erro ? `<p class="status erro" role="status">${esc(A.erro)}</p>` : '')
    + (f === 'netflix' ? caixa('Como baixar o arquivo', [`Abra o ${site('https://www.netflix.com/settings/viewed', 'Histórico de títulos assistidos')} no perfil certo.`, 'No fim da página, toque em Baixar tudo.', 'Escolha aqui o arquivo que baixou.'])
      : f === 'prime' ? caixa('Na hora, pelo computador', [`Abra o ${site(EXPORTADOR, 'exportador no GitHub')} e siga os passos de lá. É da comunidade, não da Amazon.`, 'Escolha aqui o arquivo que baixou.'])
        + caixa('Pela Amazon, de 1 a 3 dias', ['Na conta da Amazon, abra Dados e privacidade › Solicitar meus dados.', 'Peça os do Prime Video e espere o aviso.', 'Escolha aqui o .zip que baixou.'])
        : SITE_ASS[f] ? caixa('Pelo computador', [`Abra ${f === 'hbo' || f === 'apple' ? 'a' : 'o'} ${site(SITE_ASS[f], FONTES_ASS[f][0])} no Chrome ou no Edge, no perfil certo.`, 'Toque em Copiar o programa, aqui embaixo.',
          'No site, aperte F12 e escolha a aba Console.', 'Cole e aperte Enter. Se o navegador não deixar colar, escreva o que ele pede e cole de novo.',
          'Abra as séries e os filmes que já viu. O que não entrar sozinho, marque em Escolher uma fileira da página.', 'Toque em Baixar a lista e escolha aqui o arquivo.'])
          + `<div class="acoes"><button class="btn out" data-a="ass-programa">${ic('copy', 'ic-s')}Copiar o programa</button></div><p class="nota">O programa só lê o que o site mostra. Ele não vê a sua senha nem manda nada para fora.</p>`
          : '<p class="lead">Uma planilha CSV ou uma lista colada, com um título por linha. O dia é opcional.</p>')
    + (S.e.ajustes.quem && S.e.pessoas.length ? `<div class="campo">${lbl('users', 'De quem é o histórico')}<div class="escolhas" role="group" aria-label="De quem é o histórico">${S.e.pessoas.map(x => pickPessoa('ass-quem', x, A.quem.includes(x.id), ` aria-pressed="${A.quem.includes(x.id)}"`)).join('')}</div></div>` : '')
    + (f === 'netflix' || SITE_ASS[f] ? '' : f === 'prime' ? colar('Colar o histórico', 'Cole aqui', `<p class="nota">Copie a página ${site('https://www.primevideo.com/settings/watch-history', 'Histórico de exibição')} inteira.</p>`) : colar('Colar a lista', '25/12/2026 Cidade Azul&#10;Vale Cinza T1E5'));
}
const pePassosAss = () => {
  const A = S.ass, dis = A.lendo ? ' disabled' : '', so = A.fonte === 'netflix' || !!SITE_ASS[A.fonte];
  return `<button class="btn ${so ? 'pri' : 'out'}" data-a="ass-arquivo"${dis}>${ic('subir', 'ic-s')}Escolher arquivo</button>${so ? '' : `<button class="btn pri" data-a="ass-ler"${dis}>${ic('search', 'ic-s')}Ler o que colei</button>`}`;
};
const perguntaAss = q => `<p class="lead">No arquivo, «${esc(q.nome)}» foi visto em <b>${esc(q.texto)}</b>. Que dia é esse?</p>
    <div class="escolhas">${['dma', 'mda'].map(o => `<button class="escolha" data-a="ass-ordem" data-v="${o}">${ic('calendar', 'ic-s')}${new Date(q[o] + 'T12:00:00').toLocaleDateString('pt-BR', { day: 'numeric', month: 'long', year: 'numeric' })}</button>`).join('')}</div>`;

// a conferência
const ABAS_ASS = [['certo', 'Certos', 'check'], ['duvida', 'Dúvidas', 'info'], ['nada', 'Não achei', 'search']];
const abaAss = p => S.ass.aba && p[S.ass.aba] ? S.ass.aba : (ABAS_ASS.find(([k]) => p[k]) || ['certo'])[0];
/** O que está marcado: a opção do título (0, a primeira) ou -1. Nas Dúvidas, nenhuma até a pessoa escolher. */
const marcaAss = (k, g) => S.ass.marcas[k] != null ? S.ass.marcas[k] : g === 'certo' && S.ass.certos ? 0 : -1;
function contaAss(p) {
  const A = S.ass, vs = Object.values(A.marcas), sim = vs.filter(v => v >= 0).length;
  return A.certos ? p.certo + sim - vs.filter(v => v < 0).length : sim;  // marcar de novo apaga a marca: só fica o que difere
}
export function pedirGrupoAss(k) {
  const g = S.ass.g[k] || (S.ass.g[k] = { itens: [], total: null, pedindo: false, erro: '' });
  if (g.pedindo) return;
  Object.assign(g, { pedindo: true, erro: '' });
  api.get(`assistidos?grupo=${k}&de=${g.itens.length}`).then(r => { g.itens = g.itens.concat(r.itens); g.total = r.total; }).catch(err => { g.erro = err.message; }).finally(() => { g.pedindo = false; render(); });
}
const capaAss = o => o.capa ? `<img class="capa" src="api/img/w92${esc(o.capa)}" data-ic="${TIPO[o.tipo][1]}" alt="" width="46" height="69" loading="lazy" decoding="async">` : `<span class="capa">${ic(TIPO[o.tipo][1])}</span>`;
const linhaAss = (acao, on, o, linhas) => `<li class="linha-tit"><button class="tit" ${acao} aria-pressed="${on}"><span class="marca${on ? ' on' : ''}">${ic('check', 'ic-s')}</span>${capaAss(o)}<span class="t-txt"><b>${esc(o.nome)}</b>${linhas.filter(Boolean).join('')}</span></button></li>`;
const p1 = (...xs) => `<small>${esc(xs.filter(Boolean).join(' · '))}</small>`;
function ganhaAss(x) {
  const onde = x.ops[0].tipo !== 'serie' || !x.parou ? '' : x.parou[2] ? 'Série inteira' : x.parou[0] ? `Parou em ${ep(x.parou[0], x.parou[1])}` : '';
  const ja = { dia: 'Na lista: ganha o dia', quem: 'Na lista: ganha quem viu', visto: 'Na lista: passa a Visto', ep: `Na lista: ${onde.toLowerCase().replace(/^parou em t/, 'parou em T')}` }[x.muda];
  return ja ? `<small class="dest">${ja}</small>` : onde ? p1(onde) : '';
}
function conferirAss(p) {
  const A = S.ass, k = abaAss(p), g = A.g[k];
  if (!g && p[k]) setTimeout(() => pedirGrupoAss(k));
  const dia = x => x.dia ? dataBR(x.dia) : 'sem o dia', achado = o => [TIPO[o.tipo][0], o.ano];
  const linhas = !g ? '' : k === 'certo' ? `<ul class="titulos">${g.itens.map(x => { const o = x.ops[0]; return linhaAss(`data-a="ass-marcar" data-k="${x.k}"`, marcaAss(x.k, k) >= 0, o, [p1(...achado(o), dia(x)), ganhaAss(x)]); }).join('')}</ul>`
    : k === 'duvida' ? g.itens.map(x => `<div class="ass-duvida"><p class="lead"><b>${esc(x.nome)}</b> · ${dia(x)}</p><ul class="titulos">${x.ops.map((o, i) => linhaAss(`data-a="ass-opcao" data-k="${x.k}" data-i="${i}"`, marcaAss(x.k, k) === i, o, [p1(...achado(o), o.original !== o.nome ? o.original : '')])).join('')}</ul></div>`).join('')
      : `<ul class="mem-lista">${g.itens.map(x => `<li><span><b>${esc(x.nome)}</b><small>${dia(x)}</small></span></li>`).join('')}</ul>`;
  const fica = [p.iguais ? `${titulosN(p.iguais)} já ${p.iguais === 1 ? 'está' : 'estão'} na lista, sem nada a mudar.` : '',
    p.fora ? `${titulosN(p.fora)} ${p.fora === 1 ? 'ficou' : 'ficaram'} de fora: o tipo está desligado em Opções.` : '', p.passou ? `O arquivo é grande: li os ${mil(p.total)} títulos vistos por último.` : ''].filter(Boolean);
  const abas = ABAS_ASS.filter(([a]) => p[a]);
  return `${p.erro || p.estado === 'parado' ? statusAss(p) : ''}${p.estado === 'parado' ? `<div class="acoes"><button class="btn out" data-a="ass-ir" data-v="continuar">${ic('play', 'ic-s')}Continuar a procura</button></div>` : ''}
      ${fica.length ? `<p class="lead">${fica.join(' ')}</p>` : ''}
      ${abas.length > 1 ? barraAbas(abas.map(([a, n, i]) => `<button role="tab" aria-selected="${a === k}" class="${a === k ? 'on' : ''}" data-a="ass-aba" data-v="${a}">${ic(i, 'ic-s')}${n} ${mil(p[a])}</button>`).join(''), 'cfg ass-abas', 'O que achei') : ''}
      ${!p[k] ? (p.iguais ? '' : '<p class="vazio">Nenhum título para importar.</p>') : k === 'certo' ? `<div class="acoes ass-todos"><button class="btn out" data-a="ass-todos">${ic(A.certos ? 'x' : 'check', 'ic-s')}${A.certos ? 'Desmarcar todos' : 'Marcar todos'}</button></div>`
  : `<p class="lead ass-frase">${k === 'duvida' ? 'Marque o título certo. Os que ficarem sem marca não entram.' : 'O TMDB não tem estes nomes. Procure no Adicionar com outro nome.'}</p>`}
      ${linhas}${g && g.erro ? deNovo(g.erro, 'ass-mais', k) : g && g.total > g.itens.length ? `<div class="acoes ver-todos"><button class="btn out" data-a="ass-mais" data-v="${k}"${g.pedindo ? ' disabled' : ''}>${ic('chev', 'ic-s abaixo')}Ver mais (${mil(g.total - g.itens.length)})</button></div>` : p[k] && (!g || g.total == null) ? SKEL : ''}`;
}
function peConferirAss(p) {
  const n = contaAss(p);
  return S.conf === 'ass-cancelar' ? `<p class="conf">Descartar o que achei neste histórico?</p><button class="btn out" data-a="conf-nao">${ic('x', 'ic-s')}Cancelar</button><button class="btn perigo" data-a="ass-ir" data-v="cancelar">${ic('trash', 'ic-s')}Descartar</button>`
    : `<button class="btn perigo so-ic" data-a="conf" data-v="ass-cancelar" aria-label="Descartar" title="Descartar">${ic('trash', 'ic-s')}</button><button class="btn pri" data-a="ass-gravar"${n ? '' : ' disabled'}>${ic('check', 'ic-s')}Importar ${titulosN(n)}</button>`;
}
export async function lerAss(corpo) {
  const A = S.ass;
  Object.assign(A, { lendo: true, erro: '', pergunta: null });
  render();
  try {
    const r = await api.post('assistidos', Object.assign({ acao: 'ler', fonte: A.fonte, quem: A.quem }, corpo));
    if (r.pergunta) A.pergunta = Object.assign(r.pergunta, { corpo });
    else porAss(r);
  } catch (err) { A.erro = err.message; }
  A.lendo = false;
  render();
}
export function abaDados() {
  pedirDados();
  const ruim = S.e.nao_abriu, zip = ic('baixar', 'ic-s') + 'Baixar ZIP', dono = administra();
  const baixar = (rota, rot) => ruim ? `<button type="button" class="btn out" disabled>${rot}</button>` : `<a class="btn out" href="api/dados/${rota}" download>${rot}</a>`;
  const linha = (icone, nome, txt, botao) => `<div class="exp-linha"><div><b>${ic(icone, 'ic-s')}${nome}</b><span>${txt}</span></div>${botao}</div>`;
  // Os dados não passaram para o banco (sem espaço, por exemplo): o app segue nos arquivos de antes
  const semBanco = S.e.sem_banco && !ruim ? card('sem-banco', 'alert', 'Os dados não mudaram de lugar', '<p class="lead">Não consegui passar os dados para o banco. Nada se perdeu: o app continua com os arquivos de antes. Confira o espaço livre e reinicie o OdisseIA.</p>') : '';
  return semBanco + (ruim ? card('nao-abriu', 'alert', 'Os dados não abriram', `<p class="lead">${naoAbriu()}</p><p class="lead">Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma lista vazia.</p>`) : '')
    + card('exportar', 'baixar', 'Exportar', `<p class="lead">Um arquivo para guardar ou levar para outra casa.</p>
        ${linha('package', 'Tudo (ZIP)', 'A lista, as categorias e as capas. As chaves e as contas das lojas não vão junto.', baixar('exportar', zip))}
        ${linha('tabela', 'Planilha (Excel)', 'A lista, com a situação, quem, a categoria e a data em que viu.', baixar('planilha', ic('baixar', 'ic-s') + 'Baixar Excel'))}
        ${dono ? linha('database', 'Banco de dados (SQLite)', 'Para consultar num programa de banco de dados, como o DB Browser. O Importar não lê este arquivo.', baixar('banco', ic('baixar', 'ic-s') + 'Baixar banco')) : ''}`)
    + card('backup', 'archive', 'Backup na pasta share', `<p class="lead">Cópia completa em <code>share/odisseia/backups</code>. ${daCasa().backups('OdisseIA')}</p>
        <div class="acoes${dono ? ' dois' : ''}"><button class="btn pri" data-a="backup"${ruim ? ' disabled' : ''}>${ic('archive', 'ic-s')}Criar backup</button>${dono ? `<button class="btn out" data-a="ver-zips" data-v="backups">${ic('archive-restore', 'ic-s')}Ver backups</button>` : ''}</div>
        ${S.dados.sem_espaco && S.e.ajustes.backup_auto ? '<p class="status erro" role="status">O backup sozinho está parado: há menos de 2&nbsp;GB livres no ' + daCasa().maquina + '. Libere espaço.</p>' : ''}
        <div class="linha-sw"><div><b>${ic('calendar-clock', 'ic-s')}Criar backup sozinho</b><span>Um por semana. Ficam os 10 últimos.</span></div>
          <button class="sw${S.e.ajustes.backup_auto ? ' on' : ''}" data-a="aj" data-k="backup_auto" role="switch" aria-checked="${S.e.ajustes.backup_auto}" aria-label="Criar backup sozinho"${ruim ? ' disabled' : ''}></button></div>`)
    + cardAssistidos()
    + (dono ? card('importar', 'subir', 'Importar', `<p class="lead">O arquivo de um Exportar ou de um backup. Troca tudo o que há agora.</p>
        ${S.importar ? confirma(`Trocar tudo pelo arquivo ${S.importar.nome}?`, 'importar', 'subir', 'Importar') : `<div class="acoes"><button class="btn out" data-a="escolher">${ic('subir', 'ic-s')}Escolher arquivo</button></div>`}`)
    + card('versoes', 'archive-restore', 'Versões anteriores', `<p class="lead">O app guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou começar do zero.</p>
        <div class="acoes"><button class="btn out" data-a="ver-zips" data-v="versoes">${ic('archive-restore', 'ic-s')}Ver versões</button></div>`) : '')
    + card('onde', 'database', 'Onde ficam os dados', `<p class="lead">${daCasa().dados('odisseia', 'Na pasta <code>/data</code> do app, que entra no backup do Home Assistant.')}</p>
        <p class="lead">A Memória da IA é de todos os apps e fica na pasta share (<code>share/familia</code>).</p>`)
    + (dono ? card('zerar', 'trash', 'Começar do zero', `<p class="lead">Apaga os títulos, as capas e a Conversa. As configurações ficam. Antes, o app guarda uma cópia em Versões anteriores.</p>
        ${S.conf === 'zerar' ? confirma('Apagar tudo agora?', 'zerar', 'trash', 'Apagar tudo', '', 'perigo') : `<div class="acoes"><button class="btn perigo" data-a="conf" data-v="zerar">${ic('trash', 'ic-s')}Apagar tudo</button></div>`}`) : '');
}
