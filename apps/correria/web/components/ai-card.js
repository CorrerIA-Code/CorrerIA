/* O cartão da IA, a Memória da IA e o Falar nas Configurações. */
import { action, api, changed } from "../api/server.js";
import { numberFields, VOICE_NUMBERS, WAIT_NUMBERS } from "../shared/number-field.js";
import { COPIES, numberLook } from "../screens/settings-data.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, label, ownerOnly, rowTitle } from "../core/theme.js";
import { when } from "../screens/conversations.js";
import { iaOn, roundsOn, talkPlaces } from "../screens/rounds-ask.js";
import { typed } from "../screens/settings-messages.js";
import { site, shortUsd } from "../shared/ai-usage.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { attrs, draw, asText, html, live, chunks, valorVivo } from "../shared/lit.js";
import { ic } from "./icons.js";
import { openRouterOptions, openRouterToday } from "./openrouter-card.js";
import { VOICE_PT, aloud } from "./voice.js";
import { aiMore } from "./more-options.js";

// Ligada, só o que está em uso; desligada, tudo o que volta com ela, para a pessoa achar o WhatsApp e o Telegram
function whatAiGives(e) {
  if (!iaOn(e)) return 'Você conversa com os módulos aqui, no WhatsApp e no Telegram, e usa o Resumo e as Rondas.';
  const summary = e.resumo || {}, uses = [...(summary.dia || summary.semana ? ['o Resumo'] : []), ...(roundsOn(e) ? ['as Rondas'] : [])], places = talkPlaces(e, 'aqui', 'no');
  return `Você conversa com os módulos ${places}${uses.length ? `${places === 'aqui' ? '' : ','} e usa ${uses.join(' e ')}` : ''}.`;
}
export function iaCard(e) {
  const i = e.ia || {}, L = (e.ias || {}).lista || [], sel = (e.ias || {}).escolhida || '', research = (e.ias || {}).pesquisa || '';
  if (iaOn(e) && !e.apps.some(a => a.ferramentas) && !L.length) return '';  // desligada, a chave fica sempre: é por ela que se liga
  // como nos outros apps: o estado (verde quando está tudo certo), a caixa de seleção da IA e o Verificar de novo
  const hasLeft = sel && !L.some(x => x.id === sel), name = i.nome || (L.find(x => x.id === sel) || {}).nome || (!sel && L.length === 1 ? L[0].nome : '');
  const st = i.ok === false ? html`<div class="status error"><span><b>${name || 'IA do Home Assistant'}</b> · ${i.erro}</span></div>`
      : !L.length && !ofHome().ha ? html`<div class="status manual"><span><b>Nenhuma IA</b> · ${((e.conversa_ia || {}).opcoes || []).some(o => o.id !== 'ha') ? 'Escolha uma na lista abaixo.' : 'Cole a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter mais abaixo.'}</span></div>`
      : !L.length ? html`<div class="status manual"><span><b>Nenhuma IA</b> · Cole a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter mais abaixo, ou adicione uma IA no Home Assistant.</span></div>`
        : hasLeft ? html`<div class="status manual"><span><b>A IA escolhida não está mais no Home Assistant</b> · Usando a padrão. Escolha outra abaixo.</span></div>`
          : html`<div class="status"><span><b>Pronta para conversar</b> · ${name ? `Usando ${asText(name)}` : 'Usando a IA padrão do Home Assistant'}${i.simulada ? ' (simulada, fora do Home Assistant)' : i.ok ? `, que respondeu ${when(i.em)}` : ''}.</span></div>`;
  /* Quem responde na Conversa (aqui e no WhatsApp): a IA do Home Assistant ou uma das que têm a chave aqui (o Claude, o Gemini, o
     ChatGPT e o OpenRouter) */
  const Q = e.conversa_ia || {}, QO = Q.opcoes || [], who = QO.find(o => o.id === Q.escolhida && o.id !== 'ha');
  // Na IA do Home Assistant, com a chave do Gemini: escolher as ferramentas pelo sentido (a pergunta vai ao Google)
  const SN = Q.sentido || {};
  const swMeaning = SN.pode && !who && ofHome().ha ? html`<div class="line-sw" id="ai-direction"><div>${rowTitle('gauge', 'Entender de qual módulo é cada pergunta')}<span>O Gemini ajuda a IA do Home Assistant a usar o módulo do assunto em cada pergunta. Cada pergunta também vai para o Google.</span></div>
        <button class="sw${SN.ligado ? ' on' : ''}" data-a="ia-sentido" role="switch" aria-checked="${!!SN.ligado}" aria-label="Entender de qual módulo é cada pergunta"></button></div>` : '';
  const stWho = who ? html`<div class="status"><span><b>Pronta para conversar</b> · ${who.nome}${who.modelo ? `, com o ${asText(who.modelo)}` : ''}.</span></div>` : '';
  /* As três escolhas dos outros apps. Para conversar: as IAs do Home Assistant e, com a chave, o Claude API, o Gemini API e o ChatGPT API (o Resumo
     e as Rondas vão por ela). Para ler fotos e PDFs e Para pesquisar na internet: vazias, iguais à de conversar; a de fotos só com as que leem foto. */
  const direct = QO.filter(o => o.id !== 'ha'), photos = (e.ias || {}).fotos || '', conv = who ? who.id : sel;
  // soImagem e soPesquisa: o que o OpenRouter não faz (pesquisar e, em alguns modelos, ler fotos)
  const opD = (v, imageOnly, soPesquisa) => chunks(direct.filter(o => !(soPesquisa && o.pesquisa === false)).map(o => {
    const no = imageOnly && o.imagens === false;
    return html`<option value="${o.id}" .selected=${live(o.id === v)} ?disabled=${no}>${o.nome}${no ? ' (só texto)' : ''}</option>`;
  }));
  const opH = (v, imageOnly) => chunks(L.map(x => {
    const no = imageOnly && x.imagens === false;
    return html`<option value="${x.id}" .selected=${live(x.id === v)} ?disabled=${no}>${x.nome}${no ? ' (só texto)' : ''}</option>`;
  }));
  const box = (id, iconName, labelText, attr, first, v, { soImagem: imageOnly, soPesquisa, note } = {}) => html`<div class="form-field">${label(id, iconName, labelText)}<select id="${id}" class="inp" ${attrs(attr)} aria-label="IA ${labelText[0].toLowerCase() + labelText.slice(1)}">
        <option value="" .selected=${live(!v)}>${first}</option>${opH(v, imageOnly)}${opD(v, imageOnly, soPesquisa)}</select>${note ? html`<span class="tip-text">${note}</span>` : ''}</div>`;
  // Com «Igual à de conversar», o que a de conversar não faz fica dito aqui, antes de a pessoa pedir
  const reader = direct.find(o => o.id === (photos || conv)) || {};
  const photosNote = reader.id !== 'openrouter' ? '' : reader.imagens === false ? 'O modelo escolhido no OpenRouter só lê texto. Escolha outra IA para as fotos.' : 'O OpenRouter lê fotos, mas não lê PDF.';
  const tavilyOn = !!(e.tavily || {}).on, noSearch = !research && conv === 'openrouter';
  const searchNote = noSearch ? (tavilyOn ? 'O OpenRouter não pesquisa na internet. Sem créditos no Tavily, a pesquisa para: escolha outra IA.' : 'O OpenRouter não pesquisa na internet. Escolha outra IA.') : '';
  // como nos outros apps: a pesquisa pela IA do Home Assistant precisa da busca na web ligada lá
  const researchHA = research ? research.startsWith('ai_task.') : !who;
  // A chave Usar IA; desligada, some o resto deste cartão, a Memória da IA, o Falar, o Uso da IA, o Resumo, as Rondas e a Conversa
  const on = e.ia_on !== false;
  // Cada frase embaixo de uma chave diz o que a pessoa ganha ao ligar, como no ResolvIA
  const key = html`<div class="line-sw" id="ai-key"><div>${rowTitle('sparkles', 'Usar IA')}<span>${whatAiGives(e)}</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="ia-ligar" role="switch" aria-checked="${on}" aria-label="Usar IA"></button></div>`;
  if (!on) return html`<section class="card" id="ia">${hdr('sparkles', 'IA')}${key}</section>`;
  return html`<section class="card" id="ia">${hdr('sparkles', 'IA')}${key}<div class="sub-op"><div class="sub-box">${stWho || st}
      ${L.length || direct.length ? chunks([box('f-ia', 'chat', 'Para conversar', { 'data-ia-conversa': '' }, ofHome().ha ? 'Padrão do Home Assistant' : 'Escolha uma', conv), swMeaning, box('f-ia-fotos', 'scan-text', 'Para ler fotos e PDFs', { 'data-ia-fotos': '' }, 'Igual à de conversar', photos, { soImagem: true, note: photosNote }), box('f-ia-pesquisa', 'busca', 'Para pesquisar na internet', { 'data-ia-pesq': '' }, 'Igual à de conversar', research, { soPesquisa: true, note: searchNote }), researchHA && ofHome().ha ? html`<small class="ai-note">Para pesquisar, a IA precisa da busca na web ligada no Home Assistant.</small>` : '', tavilyOn && !noSearch ? html`<small class="ai-note">Com o Tavily ligado, esta IA só pesquisa quando os créditos dele acabam.</small>` : '']) : swMeaning}
      ${aiMore(e, houseNumbers().field('ia_espera', WAIT_NUMBERS.ia_espera, (e.numeros || {}).ia_espera))}
      </div></div>
      <div class="data-actions"><button class="btn out" data-a="ia-verificar">${ic('refresh', 'ic-s')}Verificar de novo</button></div></section>`;
}

// os números que valem para a casa toda (services/number_options.py): quanto esperar a IA
let wait;
const houseNumbers = () => (wait ||= numberFields({ html, live: valorVivo, save: (key, n) => action('config', { numeros: { [key]: n } }, 'Salvo'), look: numberLook }));

// O nome de uma escolha de IA (uma do Home Assistant ou uma das que têm a chave aqui); "" na padrão
export function aiName(v) {
  const x = ((S.e.conversa_ia || {}).opcoes || []).find(o => o.id === v && v !== 'ha') || ((S.e.ias || {}).lista || []).find(o => o.id === v);
  return x ? x.nome : '';
}

/* Configurações › Integrações › Gemini, Claude, ChatGPT e OpenRouter: a chave de cada um (só o fim volta), o Salvar e testar, os passos com os
   links, o modelo e a nota do provedor. E Chaves para os apps: a chave «Os apps podem usar estas chaves», os limites de cada app e quem
   usou. */
const canAnswer = who => e => (iaOn(e) ? `Com a chave, ${who} pode responder na Conversa.` : `Com a chave, os módulos podem usar ${who}.`);
export const CH = {
  gemini: { nome: 'Gemini', ic: 'sparkles', lead: canAnswer('o Gemini'),
    passos: () => html`<div class="yt-learn-more"><ol>
        <li>Entre no ${site('https://aistudio.google.com/apikey', 'Google AI Studio')} com a sua conta do Google.</li>
        <li>Toque em <b>Criar chave de API</b> e escolha um projeto (ou crie um).</li>
        <li>Ligue o faturamento do projeto em ${site('https://aistudio.google.com/billing', 'Billing')}: sem ele, a pesquisa na internet não funciona.</li>
        <li>Copie a chave (começa com AIza), cole aqui e toque em <b>Salvar e testar</b>.</li></ol></div>` },
  claude: { nome: 'Claude', ic: 'spark', lead: canAnswer('o Claude'),
    passos: () => html`<div class="yt-learn-more"><ol>
        <li>Entre no ${site('https://platform.claude.com/', 'Claude Console')}.</li>
        <li>Em ${site('https://platform.claude.com/settings/billing', 'Billing')}, ponha créditos.</li>
        <li>Em ${site('https://platform.claude.com/settings/keys', 'API Keys')}, toque em <b>Create Key</b>.</li>
        <li>Copie a chave (começa com sk-ant-), cole aqui e toque em <b>Salvar e testar</b>.</li></ol></div>` },
  chatgpt: { nome: 'ChatGPT', ic: 'aperture', lead: canAnswer('o ChatGPT'),
    passos: () => html`<div class="yt-learn-more"><ol>
        <li>Entre na ${site('https://platform.openai.com/', 'OpenAI Platform')} com a sua conta do ChatGPT.</li>
        <li>Em ${site('https://platform.openai.com/settings/organization/billing', 'Billing')}, ponha créditos.</li>
        <li>Em ${site('https://platform.openai.com/settings/organization/api-keys', 'API keys')}, toque em <b>Create new secret key</b>.</li>
        <li>Copie a chave (começa com sk-), cole aqui e toque em <b>Salvar e testar</b>.</li></ol></div>` },
  // fixedModel: os modelos dele mudam toda semana, então não há O mais novo
  openrouter: { nome: 'OpenRouter', ic: 'route', fixedModel: true, today: openRouterToday, options: openRouterOptions,
    lead: () => 'É grátis, com limite de pedidos por dia. A resposta pode ser pior que a do Claude e a do Gemini. O que você escreve passa pelo OpenRouter e pela empresa do modelo. Para saúde, documentos e senhas, use outra IA.',
    passos: () => html`<div class="yt-learn-more"><ol>
        <li>Entre no ${site('https://openrouter.ai/', 'OpenRouter')} ou crie uma conta. Não precisa pôr crédito.</li>
        <li>Em ${site('https://openrouter.ai/keys', 'API Keys')}, crie uma chave e dê um nome a ela.</li>
        <li>Copie a chave na hora (começa com sk-\u2060or-\u2060): ela só aparece uma vez.</li>
        <li>Cole aqui e toque em <b>Salvar e testar</b>.</li></ol></div>` },
};
export function keyCard(e, prov) {
  const C = (e.central || {})[prov] || {}, X = CH[prov], M = C.modelos || [];
  // As opções são as que o provedor serve hoje. O escolhido só fica depois de responder a um teste (o campo espera), e o app diz quando o
  // de antes saiu do ar e qual entrou no lugar. O mais novo: o app troca sozinho para o do mesmo tipo do escolhido, depois do mesmo teste.
  // O campo fechado diz qual é (Opus 5.6 · o mais novo); a frase e a etiqueta entram ao abrir (tidyList)
  const testa = S.chTesta[prov], isValid = testa || (C.novo ? NEW : C.modelo), nameOf = id => (M.find(m => m.id === id) || { nome: id }).nome;
  const newest = X.fixedModel ? '' : html`<option value="${NEW}" .selected=${live(isValid === NEW)}>${isValid === NEW ? `${asText(nameOnly(nameOf(testa ? C.mais_novo : C.modelo)))} · o mais novo` : 'O mais novo'}</option>`;
  const ops = html`${newest}${M.map(m => html`<option value="${m.id}" .selected=${live(m.id === isValid)}>${modelOnly(m)}</option>`)}`;
  const hint = testa ? `Testando o ${nameOf(testa === NEW ? C.mais_novo : testa)}…` : C.saiu ? `O ${C.saiu.de} saiu do ar, e o ${C.saiu.para} entrou no lugar.` : C.vai_sair || (C.novo ? AUTO_SWAP : ''), price = testa ? '' : modelPrice(M.find(m => m.id === C.modelo));
  return html`<section class="card" id="ch-${prov}">${hdr(X.ic, X.nome)}<p class="lead">${X.lead(e)}</p>
      ${C.chave ? html`<div class="status">Chave ${C.chave} · funcionando</div>` : ''}${X.today ? X.today(C) : ''}
      ${ownerOnly(html`<div class="form-field">${label('f-ch-' + prov, 'key', 'Chave da API')}
        <input id="f-ch-${prov}" class="inp" type="password" data-escrito autocomplete="off" spellcheck="false" placeholder="${C.chave ? asText(C.chave) + ' · cole outra para trocar' : 'Cole aqui'}" .value=${valorVivo(typed('f-ch-' + prov, ''))}></div>`)}
      ${C.chave && M.length ? html`<div class="form-field">${label('f-ch-' + prov + '-model', X.ic, 'Modelo')}<select id="f-ch-${prov}-model" class="inp" data-ch-modelo="${prov}" aria-label="Modelo do ${X.nome}" ?disabled=${testa}>${ops}</select>${hint ? html`<span class="tip-text">${hint}</span>` : ''}${price ? html`<span class="tip-text price">${price}</span>` : ''}</div>` : ''}${C.chave && X.options ? X.options(C) : ''}
      ${!manages() ? '' : html`${C.chave ? html`<details class="usage-last ch-how-to" data-v="${prov}" ?open=${live(!!((S.chComo || {})[prov]))}><summary>${ic('chev', 'ic-s')}${ic('key', 'ic-s')}Como criar outra chave</summary>${X.passos()}</details>` : X.passos()}
      <div class="data-actions${C.chave ? ' two-cols' : ''}">${C.chave ? html`<button class="btn risk" data-a="ch-apagar" data-v="${prov}">${ic('trash', 'ic-s')}Apagar</button>` : ''}<button class="btn pri" data-a="ch-salvar" data-v="${prov}">${ic('check', 'ic-s')}Salvar e testar</button></div>`}</section>`;
}
export const CH_SERV = { gerar: 'perguntas à IA', buscar: 'pesquisa na internet', embeddings: 'reconhecer o mesmo produto', transcrever: 'passar a fala para texto' };
// No Modelo, a palavra que compara («o mais capaz», «o mais barato»), que vem do servidor. Sem o nome da IA, que é o do cartão: inteiro, a
// caixa do celular cortaria a comparação
const nameOnly = name => name.replace(/^(Claude|Gemini) /, '');
const modelPrice = m => (m && m.preco ? `Preço por milhão de tokens: ${shortUsd(m.preco[0])} para ler e ${shortUsd(m.preco[1])} para responder.` : '');
const modelOnly = m => [nameOnly(m.nome), m.compara].filter(Boolean).join(' · ');
/* A lista de modelos é a folha de opções da família (o select-sheet.js, igual nos 8 apps, que só conhece o nome de cada opção). Assim que ela abre,
   entram a frase do O mais novo, o preço de cada um e a etiqueta Melhor custo-benefício, e o que saiu já foi visto: a linha do alto some */
export const NEW = 'novo', AUTO_SWAP = 'Troca sozinho quando sai um novo do mesmo tipo.';
function tidyList(sheet) {
  const prov = Object.keys(CH).find(p => sheet.querySelector(`.ss-sheet[aria-label="Modelo do ${CH[p].nome}"]`)), C = prov && (S.e.central || {})[prov];
  if (!C) return;
  const newest = CH[prov].fixedModel ? 0 : 1;
  sheet.querySelectorAll('.ss-opt > span').forEach((x, i) => {
    const m = C.modelos[i - newest];
    if (i < newest) draw(html`O mais novo<small class="ss-phrase">${AUTO_SWAP}</small>`, x);
    else if (m && (m.indicado || m.preco)) draw(html`${modelOnly(m)}${m.indicado ? html` <em class="ss-seal">Melhor custo-benefício</em>` : ''}${m.preco ? html`<small class="ss-phrase">${modelPrice(m)}</small>` : ''}`, x);
  });
  if (C.linhas) api.post('central/vistos', { provedor: prov }).then(e => { changed(e); render(); }).catch(() => { /* fica para a próxima vez */ });
}
/* Com uma caixa de escolha aberta, a tela só é refeita depois de ela fechar: refeita por baixo, a escolha iria para um campo que já saiu
   da página */
export let redo = false;
export function setRedo(v) { return (redo = v); }
export const openSheet = () => !!(window.__selectSheet && window.__selectSheet.isOpen());
new MutationObserver(ms => ms.forEach(m => {
  const sheet = nos => [...nos].find(n => n.classList && n.classList.contains('ss-wrap')), didOpen = sheet(m.addedNodes);
  if (didOpen) tidyList(didOpen);
  if (sheet(m.removedNodes) && redo) render();
})).observe(document.body, { childList: true });
// O que saiu, no alto dos Gráficos e da Conversa, até alguém abrir a lista. Só conta uma novidade: não entra no número
export const modelRows = e => chunks(Object.keys(CH).flatMap(p => (((e.central || {})[p] || {}).linhas || []).map(t => html`<button class="notice-top is-new" data-a="ir-modelos" data-v="${p}">${ic('sparkles', 'ic-s')}<span>${t}</span>${ic('chev', 'ic-s')}</button>`)));

/* o Falar, com os textos dos outros apps: Pronto para ouvir · Transcreve com…, a fala para texto (Automático: nome, ou um motor do Home
   Assistant), Verificar de novo e, sem fala para texto, Como configurar. A escolhida vale para o microfone da Conversa e para os áudios
   do WhatsApp. */
export function speakCard(e) {
  const f = e.fala_tela || {}, w = e.fala || {}, choice = e.fala_escolha || '', ops = f.opcoes || [];
  const st = f.pronta ? ['', 'Pronto para ouvir', `Transcreve com ${asText(f.nome || 'a fala para texto do Home Assistant')}.${f.escolha_sumiu ? ' O escolhido não foi encontrado: usando o automático.' : ''}`]
    : ['error', 'Sem fala para texto', f.sem_motor ? 'Veja abaixo como ligar.' : f.motivo || ''];
  // os áudios do WhatsApp e do Telegram (OGG) podem não servir no motor do microfone: só diz quando um deles está ligado e não dá
  const from = [(e.config || {}).whatsapp && 'do WhatsApp', (e.telegram || {}).on && 'do Telegram'].filter(Boolean).join(' e ');
  const wa = from && f.pronta && w.pronta === false ? html`<div class="status manual"><span><b>Áudios ${from}</b> · ${w.motivo || ''}</span></div>` : '';
  const notice = (ops.find(o => o.id === choice) || {}).aviso;  // para onde o áudio vai, no Gemini e no ChatGPT
  const auto = f.automatico ? `: ${asText(f.automatico)}` : '';
  return html`<section class="card" id="falar">${hdr('mic', 'Falar')}
      <p class="lead">Quem transforma a fala em texto, no microfone da Conversa${from ? ` e nos áudios ${from}` : ''}.</p>
      <div class="status ${st[0]}"><span><b>${st[1]}</b>${st[2] ? ` · ${st[2]}` : ''}</span></div>${wa}
      ${ops.length ? html`<div class="form-field">${label('f-talk', 'mic', 'Passar a fala para texto')}<select id="f-talk" class="inp" data-fala aria-label="Passar a fala para texto">
        <option value="" .selected=${live(!choice)}>Automático${auto}</option>${ops.map(o => html`<option value="${o.id}" .selected=${live(o.id === choice)}>${o.nome}</option>`)}</select>${notice && !f.escolha_sumiu ? html`<span class="tip-text">${notice}</span>` : ''}</div>` : ''}
      ${f.pronta && VOICE_PT.tem() ? html`<div class="line-sw" id="speech-high"><div>${rowTitle('speaker', 'Responder em voz alta')}<span>Quando você pergunta falando, este aparelho lê a resposta.</span></div>
        <button class="sw${aloud() ? ' on' : ''}" data-a="voz-alta" role="switch" aria-checked="${aloud()}" aria-label="Responder em voz alta"></button></div>` : ''}
      ${COPIES.of('speak', VOICE_NUMBERS, e)}
      <button class="btn out is-wide" data-a="fala-verificar">${ic('refresh', 'ic-s')}Verificar de novo</button>
      ${f.pronta || f.fora ? '' : html`<div class="how-to">${rowTitle('info', 'Como configurar')}</div><ol class="instructions">${!ofHome().ha ? html`<li>Cole a chave do Gemini ou do ChatGPT mais abaixo.</li><li>Toque em Verificar de novo e escolha essa IA na lista.</li>` : html`
        <li>Com o ${site('https://www.nabucasa.com/', 'Home Assistant Cloud')}, a fala para texto já vem pronta.</li>
        <li>Sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer. Ele é de graça e roda em casa.</li>
        <li>Volte aqui, toque em Verificar de novo e escolha o motor na lista.</li>`}</ol>`}
    </section>`;
}
