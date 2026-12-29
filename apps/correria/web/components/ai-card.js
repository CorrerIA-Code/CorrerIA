/* O cartão da IA, a Memória da IA e o Falar nas Configurações. */
import { api, mudou } from "../api/server.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { cab, rotulo, soDono, tituloLinha } from "../core/theme.js";
import { quando } from "../screens/conversations.js";
import { site, usdCurto } from "../shared/ai-usage.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { attrs, desenhar, emTexto, html, live, pedacos, valorVivo } from "../shared/lit.js";
import { ic } from "./icons.js";
import { openRouterOptions, openRouterToday } from "./openrouter-card.js";
import { VOZ, vozAlta } from "./voice.js";

export function cardIA(e) {
  const i = e.ia || {}, L = (e.ias || {}).lista || [], sel = (e.ias || {}).escolhida || '', pesq = (e.ias || {}).pesquisa || '';
  if (!e.apps.some(a => a.ferramentas) && !L.length) return '';
  // como nos outros apps: o estado (verde quando está tudo certo), a caixa de seleção da IA e o Verificar de novo
  const saiu = sel && !L.some(x => x.id === sel), nome = i.nome || (L.find(x => x.id === sel) || {}).nome || (!sel && L.length === 1 ? L[0].nome : '');
  const st = i.ok === false ? html`<div class="status erro"><span><b>${nome || 'IA do Home Assistant'}</b> · ${i.erro}</span></div>`
      : !L.length && !daCasa().ha ? html`<div class="status manual"><span><b>Nenhuma IA</b> · ${((e.conversa_ia || {}).opcoes || []).some(o => o.id !== 'ha') ? 'Escolha uma na lista abaixo.' : 'Cole a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter mais abaixo.'}</span></div>`
      : !L.length ? html`<div class="status manual"><span><b>Nenhuma IA</b> · Cole a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter mais abaixo, ou adicione uma IA no Home Assistant.</span></div>`
        : saiu ? html`<div class="status manual"><span><b>A IA escolhida não está mais no Home Assistant</b> · Usando a padrão. Escolha outra abaixo.</span></div>`
          : html`<div class="status"><span><b>Pronta para conversar</b> · ${nome ? `Usando ${emTexto(nome)}` : 'Usando a IA padrão do Home Assistant'}${i.simulada ? ' (simulada, fora do Home Assistant)' : i.ok ? `, que respondeu ${quando(i.em)}` : ''}.</span></div>`;
  /* Quem responde na Conversa (aqui e no WhatsApp): a IA do Home Assistant ou uma das que têm a chave aqui (o Claude, o Gemini, o
     ChatGPT e o OpenRouter) */
  const Q = e.conversa_ia || {}, QO = Q.opcoes || [], quem = QO.find(o => o.id === Q.escolhida && o.id !== 'ha');
  // Na IA do Home Assistant, com a chave do Gemini: escolher as ferramentas pelo sentido (a pergunta vai ao Google)
  const SN = Q.sentido || {};
  const swSentido = SN.pode && !quem && daCasa().ha ? html`<div class="linha-sw" id="ia-sentido"><div>${tituloLinha('gauge', 'Entender de qual módulo é cada pergunta')}<span>O Gemini ajuda a IA do Home Assistant a usar o módulo do assunto em cada pergunta. Cada pergunta também vai para o Google.</span></div>
        <button class="sw${SN.ligado ? ' on' : ''}" data-a="ia-sentido" role="switch" aria-checked="${!!SN.ligado}" aria-label="Entender de qual módulo é cada pergunta"></button></div>` : '';
  const stQuem = quem ? html`<div class="status"><span><b>Pronta para conversar</b> · ${quem.nome}${quem.modelo ? `, com o ${emTexto(quem.modelo)}` : ''}.</span></div>` : '';
  /* As três escolhas dos outros apps. Para conversar: as IAs do Home Assistant e, com a chave, o Claude API, o Gemini API e o ChatGPT API (o Resumo
     e as Rondas vão por ela). Para ler fotos e PDFs e Para pesquisar na internet: vazias, iguais à de conversar; a de fotos só com as que leem foto. */
  const diretas = QO.filter(o => o.id !== 'ha'), fotos = (e.ias || {}).fotos || '', conv = quem ? quem.id : sel;
  // soImagem e soPesquisa: o que o OpenRouter não faz (pesquisar e, em alguns modelos, ler fotos)
  const opD = (v, soImagem, soPesquisa) => pedacos(diretas.filter(o => !(soPesquisa && o.pesquisa === false)).map(o => {
    const nao = soImagem && o.imagens === false;
    return html`<option value="${o.id}" .selected=${live(o.id === v)} ?disabled=${nao}>${o.nome}${nao ? ' (só texto)' : ''}</option>`;
  }));
  const opH = (v, soImagem) => pedacos(L.map(x => {
    const nao = soImagem && x.imagens === false;
    return html`<option value="${x.id}" .selected=${live(x.id === v)} ?disabled=${nao}>${x.nome}${nao ? ' (só texto)' : ''}</option>`;
  }));
  const caixa = (id, icone, rot, attr, primeira, v, { soImagem, soPesquisa, note } = {}) => html`<div class="campo">${rotulo(id, icone, rot)}<select id="${id}" class="inp" ${attrs(attr)} aria-label="IA ${rot[0].toLowerCase() + rot.slice(1)}">
        <option value="" .selected=${live(!v)}>${primeira}</option>${opH(v, soImagem)}${opD(v, soImagem, soPesquisa)}</select>${note ? html`<span class="dica">${note}</span>` : ''}</div>`;
  // Com «Igual à de conversar», o que a de conversar não faz fica dito aqui, antes de a pessoa pedir
  const reader = diretas.find(o => o.id === (fotos || conv)) || {};
  const photosNote = reader.id !== 'openrouter' ? '' : reader.imagens === false ? 'O modelo escolhido no OpenRouter só lê texto. Escolha outra IA para as fotos.' : 'O OpenRouter lê fotos, mas não lê PDF.';
  const tavilyOn = !!(e.tavily || {}).on, noSearch = !pesq && conv === 'openrouter';
  const searchNote = noSearch ? (tavilyOn ? 'O Tavily pesquisa. Quando os créditos dele acabam, falta quem pesquise: o OpenRouter não faz isso. Escolha outra IA.' : 'O OpenRouter não pesquisa na internet. Escolha outra IA.') : '';
  // como nos outros apps: a pesquisa pela IA do Home Assistant precisa da busca na web ligada lá
  const pesqHA = pesq ? pesq.startsWith('ai_task.') : !quem;
  // A chave Usar IA; desligada, some o resto deste cartão, a Memória da IA, o Falar, o Uso da IA, o Resumo, as Rondas e a Conversa
  const on = e.ia_on !== false;
  // Cada frase embaixo de uma chave diz o que a pessoa ganha ao ligar, como no ResolvIA
  const chave = html`<div class="linha-sw" id="ia-chave"><div>${tituloLinha('sparkles', 'Usar IA')}<span>Você conversa com os módulos aqui, no WhatsApp e no Telegram, e usa o Resumo e as Rondas.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="ia-ligar" role="switch" aria-checked="${on}" aria-label="Usar IA"></button></div>`;
  if (!on) return html`<section class="card" id="ia">${cab('sparkles', 'IA')}${chave}</section>`;
  return html`<section class="card" id="ia">${cab('sparkles', 'IA')}${chave}<div class="sub-op"><div class="sub-box">${stQuem || st}
      ${L.length || diretas.length ? pedacos([caixa('f-ia', 'chat', 'Para conversar', { 'data-ia-conversa': '' }, daCasa().ha ? 'Padrão do Home Assistant' : 'Escolha uma', conv), swSentido, caixa('f-ia-fotos', 'image', 'Para ler fotos e PDFs', { 'data-ia-fotos': '' }, 'Igual à de conversar', fotos, { soImagem: true, note: photosNote }), caixa('f-ia-pesquisa', 'globe', 'Para pesquisar na internet', { 'data-ia-pesq': '' }, 'Igual à de conversar', pesq, { soPesquisa: true, note: searchNote }), pesqHA && daCasa().ha ? html`<small class="ia-nota">Para pesquisar, a IA precisa da busca na web ligada no Home Assistant.</small>` : '', tavilyOn && !noSearch ? html`<small class="ia-nota">Com o Tavily ligado, esta IA só pesquisa quando os créditos dele acabam.</small>` : '']) : swSentido}
      </div></div>
      <div class="dados-acoes"><button class="btn out" data-a="ia-verificar">${ic('refresh', 'ic-s')}Verificar de novo</button></div></section>`;
}

// O nome de uma escolha de IA (uma do Home Assistant ou uma das que têm a chave aqui); "" na padrão
export function nomeIA(v) {
  const x = ((S.e.conversa_ia || {}).opcoes || []).find(o => o.id === v && v !== 'ha') || ((S.e.ias || {}).lista || []).find(o => o.id === v);
  return x ? x.nome : '';
}

/* Configurações › Integrações › Gemini, Claude, ChatGPT e OpenRouter: a chave de cada um (só o fim volta), o Salvar e testar, os passos com os
   links, o modelo e a nota do provedor. E Chaves para os apps: a chave «Os apps podem usar estas chaves», os limites de cada app e quem
   usou. */
export const CH = {
  gemini: { nome: 'Gemini', ic: 'sparkles', lead: 'Com a chave, o Gemini pode responder na Conversa.',
    passos: () => html`<div class="yt-saiba"><ol>
        <li>Entre no ${site('https://aistudio.google.com/apikey', 'Google AI Studio')} com a sua conta do Google.</li>
        <li>Toque em <b>Criar chave de API</b> e escolha um projeto (ou crie um).</li>
        <li>Ligue o faturamento do projeto em ${site('https://aistudio.google.com/billing', 'Billing')}: sem ele, a pesquisa na internet não funciona.</li>
        <li>Copie a chave (começa com AIza), cole aqui e toque em <b>Salvar e testar</b>.</li></ol></div>` },
  claude: { nome: 'Claude', ic: 'spark', lead: 'Com a chave, o Claude pode responder na Conversa.',
    passos: () => html`<div class="yt-saiba"><ol>
        <li>Entre no ${site('https://platform.claude.com/', 'Claude Console')}.</li>
        <li>Em ${site('https://platform.claude.com/settings/billing', 'Billing')}, ponha créditos.</li>
        <li>Em ${site('https://platform.claude.com/settings/keys', 'API Keys')}, toque em <b>Create Key</b>.</li>
        <li>Copie a chave (começa com sk-ant-), cole aqui e toque em <b>Salvar e testar</b>.</li></ol></div>` },
  chatgpt: { nome: 'ChatGPT', ic: 'aperture', lead: 'Com a chave, o ChatGPT pode responder na Conversa.',
    passos: () => html`<div class="yt-saiba"><ol>
        <li>Entre na ${site('https://platform.openai.com/', 'OpenAI Platform')} com a sua conta do ChatGPT.</li>
        <li>Em ${site('https://platform.openai.com/settings/organization/billing', 'Billing')}, ponha créditos.</li>
        <li>Em ${site('https://platform.openai.com/settings/organization/api-keys', 'API keys')}, toque em <b>Create new secret key</b>.</li>
        <li>Copie a chave (começa com sk-), cole aqui e toque em <b>Salvar e testar</b>.</li></ol></div>` },
  // fixedModel: os modelos dele mudam toda semana, então não há O mais novo
  openrouter: { nome: 'OpenRouter', ic: 'route', fixedModel: true, today: openRouterToday, options: openRouterOptions,
    lead: 'É grátis, com limite de pedidos por dia. A resposta pode ser pior que a do Claude e a do Gemini. O que você escreve passa pelo OpenRouter e pela empresa do modelo. Para saúde, documentos e senhas, use outra IA.',
    passos: () => html`<div class="yt-saiba"><ol>
        <li>Entre no ${site('https://openrouter.ai/', 'OpenRouter')} ou crie uma conta. Não precisa pôr crédito.</li>
        <li>Em ${site('https://openrouter.ai/keys', 'API Keys')}, crie uma chave e dê um nome a ela.</li>
        <li>Copie a chave na hora (começa com sk-\u2060or-\u2060): ela só aparece uma vez.</li>
        <li>Cole aqui e toque em <b>Salvar e testar</b>.</li></ol></div>` },
};
export function cardChave(e, prov) {
  const C = (e.central || {})[prov] || {}, X = CH[prov], M = C.modelos || [];
  // As opções são as que o provedor serve hoje. O escolhido só fica depois de responder a um teste (o campo espera), e o app diz quando o
  // de antes saiu do ar e qual entrou no lugar. O mais novo: o app troca sozinho para o do mesmo tipo do escolhido, depois do mesmo teste.
  // O campo fechado diz qual é (Opus 5.6 · o mais novo); a frase e a etiqueta entram ao abrir (arrumarLista)
  const testa = S.chTesta[prov], vale = testa || (C.novo ? NOVO : C.modelo), nomeDe = id => (M.find(m => m.id === id) || { nome: id }).nome;
  const newest = X.fixedModel ? '' : html`<option value="${NOVO}" .selected=${live(vale === NOVO)}>${vale === NOVO ? `${emTexto(soNome(nomeDe(testa ? C.mais_novo : C.modelo)))} · o mais novo` : 'O mais novo'}</option>`;
  const ops = html`${newest}${M.map(m => html`<option value="${m.id}" .selected=${live(m.id === vale)}>${soModelo(m)}</option>`)}`;
  const dica = testa ? `Testando o ${nomeDe(testa === NOVO ? C.mais_novo : testa)}…` : C.saiu ? `O ${C.saiu.de} saiu do ar, e o ${C.saiu.para} entrou no lugar.` : C.vai_sair || (C.novo ? TROCA_SOZINHO : ''), price = testa ? '' : modelPrice(M.find(m => m.id === C.modelo));
  return html`<section class="card" id="ch-${prov}">${cab(X.ic, X.nome)}<p class="lead">${X.lead}</p>
      ${C.chave ? html`<div class="status">Chave ${C.chave} · funcionando</div>` : ''}${C.chave && X.today ? X.today(C) : ''}
      ${soDono(html`<div class="campo">${rotulo('f-ch-' + prov, 'key', 'Chave da API')}
        <input id="f-ch-${prov}" class="inp" type="password" autocomplete="off" spellcheck="false" placeholder="${C.chave ? emTexto(C.chave) + ' · cole outra para trocar' : 'Cole aqui'}" .value=${valorVivo('')}></div>`)}
      ${C.chave && M.length ? html`<div class="campo">${rotulo('f-ch-' + prov + '-modelo', X.ic, 'Modelo')}<select id="f-ch-${prov}-modelo" class="inp" data-ch-modelo="${prov}" aria-label="Modelo do ${X.nome}" ?disabled=${testa}>${ops}</select>${dica ? html`<span class="dica">${dica}</span>` : ''}${price ? html`<span class="dica price">${price}</span>` : ''}</div>` : ''}${C.chave && X.options ? X.options(C) : ''}
      ${!administra() ? '' : html`${C.chave ? html`<details class="uso-ult ch-como" data-v="${prov}" ?open=${live(!!((S.chComo || {})[prov]))}><summary>${ic('chev', 'ic-s')}${ic('key', 'ic-s')}Como criar outra chave</summary>${X.passos()}</details>` : X.passos()}
      <div class="dados-acoes${C.chave ? ' dois' : ''}">${C.chave ? html`<button class="btn perigo" data-a="ch-apagar" data-v="${prov}">${ic('trash', 'ic-s')}Apagar</button>` : ''}<button class="btn pri" data-a="ch-salvar" data-v="${prov}">${ic('check', 'ic-s')}Salvar e testar</button></div>`}</section>`;
}
export const CH_SERV = { gerar: 'perguntas à IA', buscar: 'pesquisa na internet', embeddings: 'reconhecer o mesmo produto', transcrever: 'passar a fala para texto' };
// No Modelo, a palavra que compara («o mais capaz», «o mais barato»), que vem do servidor. Sem o nome da IA, que é o do cartão: inteiro, a
// caixa do celular cortaria a comparação
const soNome = nome => nome.replace(/^(Claude|Gemini) /, '');
const modelPrice = m => (m && m.preco ? `Entrada ${usdCurto(m.preco[0])} e saída ${usdCurto(m.preco[1])}, por milhão de tokens.` : '');
const soModelo = m => [soNome(m.nome), m.compara].filter(Boolean).join(' · ');
/* A lista de modelos é a folha de opções da família (o select-sheet.js, igual nos 8 apps, que só conhece o nome de cada opção). Assim que ela abre,
   entram a frase do O mais novo, o preço de cada um e a etiqueta Melhor custo-benefício, e o que saiu já foi visto: a linha do alto some */
export const NOVO = 'novo', TROCA_SOZINHO = 'Troca sozinho quando sai um novo do mesmo tipo.';
function arrumarLista(folha) {
  const prov = Object.keys(CH).find(p => folha.querySelector(`.ss-sheet[aria-label="Modelo do ${CH[p].nome}"]`)), C = prov && (S.e.central || {})[prov];
  if (!C) return;
  const newest = CH[prov].fixedModel ? 0 : 1;
  folha.querySelectorAll('.ss-opt > span').forEach((x, i) => {
    const m = C.modelos[i - newest];
    if (i < newest) desenhar(html`O mais novo<small class="ss-frase">${TROCA_SOZINHO}</small>`, x);
    else if (m && (m.indicado || m.preco)) desenhar(html`${soModelo(m)}${m.indicado ? html` <em class="ss-selo">Melhor custo-benefício</em>` : ''}${m.preco ? html`<small class="ss-frase">${modelPrice(m)}</small>` : ''}`, x);
  });
  if (C.linhas) api.post('central/vistos', { provedor: prov }).then(e => { mudou(e); render(); }).catch(() => { /* fica para a próxima vez */ });
}
/* Com uma caixa de escolha aberta, a tela só é refeita depois de ela fechar: refeita por baixo, a escolha iria para um campo que já saiu
   da página */
export let refazer = false;
export function setRefazer(v) { return (refazer = v); }
export const folhaAberta = () => !!(window.__selectSheet && window.__selectSheet.isOpen());
new MutationObserver(ms => ms.forEach(m => {
  const folha = nos => [...nos].find(n => n.classList && n.classList.contains('ss-wrap')), abriu = folha(m.addedNodes);
  if (abriu) arrumarLista(abriu);
  if (folha(m.removedNodes) && refazer) render();
})).observe(document.body, { childList: true });
// O que saiu, no alto dos Gráficos e da Conversa, até alguém abrir a lista. Só conta uma novidade: não entra no número
export const linhasModelos = e => pedacos(Object.keys(CH).flatMap(p => (((e.central || {})[p] || {}).linhas || []).map(t => html`<button class="aviso-topo novo" data-a="ir-modelos" data-v="${p}">${ic('sparkles', 'ic-s')}<span>${t}</span>${ic('chev', 'ic-s')}</button>`)));

/* o Falar, com os textos dos outros apps: Pronto para ouvir · Transcreve com…, a Fala para texto (Automático: nome, ou um motor do Home
   Assistant), Verificar de novo e, sem fala para texto, Como configurar. A escolhida vale para o microfone da Conversa e para os áudios
   do WhatsApp. */
// O Gemini, com a chave daqui, como mais um motor da lista; a frase aparece com ele escolhido, igual nos 8 apps. E o ChatGPT
const FALA_FORA = { 'correria.gemini': 'O áudio vai para o Google. No nível grátis, o Google usa o áudio para melhorar os produtos dele.', 'correria.chatgpt': 'O áudio vai para a OpenAI.' };
export function cardFalar(e) {
  const f = e.fala_tela || {}, w = e.fala || {}, escolha = e.fala_escolha || '', ops = f.opcoes || [];
  const st = f.pronta ? ['', 'Pronto para ouvir', `Transcreve com ${emTexto(f.nome || 'a fala para texto do Home Assistant')}.${f.escolha_sumiu ? ' O escolhido não foi encontrado: usando o automático.' : ''}`]
    : ['erro', 'Sem fala para texto', f.sem_motor ? 'Veja abaixo como ligar.' : f.motivo || ''];
  // os áudios do WhatsApp e do Telegram (OGG) podem não servir no motor do microfone: só diz quando um deles está ligado e não dá
  const from = [(e.config || {}).whatsapp && 'do WhatsApp', (e.telegram || {}).on && 'do Telegram'].filter(Boolean).join(' e ');
  const wa = from && f.pronta && w.pronta === false ? html`<div class="status manual"><span><b>Áudios ${from}</b> · ${w.motivo || ''}</span></div>` : '';
  const auto = f.automatico ? `: ${emTexto(f.automatico)}` : '';
  return html`<section class="card" id="falar">${cab('mic', 'Falar')}
      <p class="lead">Quem transforma a fala em texto, no microfone da Conversa e nos áudios do WhatsApp e do Telegram.</p>
      <div class="status ${st[0]}"><span><b>${st[1]}</b>${st[2] ? ` · ${st[2]}` : ''}</span></div>${wa}
      ${ops.length ? html`<div class="campo">${rotulo('f-fala', 'mic', 'Fala para texto')}<select id="f-fala" class="inp" data-fala aria-label="Fala para texto">
        <option value="" .selected=${live(!escolha)}>Automático${auto}</option>${ops.map(o => html`<option value="${o.id}" .selected=${live(o.id === escolha)}>${o.nome}</option>`)}</select>${FALA_FORA[escolha] && !f.escolha_sumiu ? html`<span class="dica">${FALA_FORA[escolha]}</span>` : ''}</div>` : ''}
      ${f.pronta && VOZ.tem() ? html`<div class="linha-sw" id="voz-alta"><div>${tituloLinha('speaker', 'Responder em voz alta')}<span>Quando você pergunta falando, este aparelho lê a resposta.</span></div>
        <button class="sw${vozAlta() ? ' on' : ''}" data-a="voz-alta" role="switch" aria-checked="${vozAlta()}" aria-label="Responder em voz alta"></button></div>` : ''}
      <button class="btn out larga" data-a="fala-verificar">${ic('refresh', 'ic-s')}Verificar de novo</button>
      ${f.pronta || f.fora ? '' : html`<div class="como">${tituloLinha('info', 'Como configurar')}</div><ol class="passos">${!daCasa().ha ? html`<li>Cole a chave do Gemini ou do ChatGPT mais abaixo.</li><li>Toque em Verificar de novo e escolha essa IA na lista.</li>` : html`
        <li>Com o ${site('https://www.nabucasa.com/', 'Home Assistant Cloud')}, a fala para texto já vem pronta.</li>
        <li>Sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer. Ele é de graça e roda em casa.</li>
        <li>Volte aqui, toque em Verificar de novo e escolha o motor na lista.</li>`}</ol>`}
    </section>`;
}
