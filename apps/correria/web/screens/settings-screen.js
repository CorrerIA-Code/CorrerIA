/* Configurações: a Tela cheia, o YouTube e o notebook. */
import { ic } from "../components/icons.js";
import { faixaCota } from "../components/quota.js";
import { S } from "../core/state.js";
import { SO_ADM, cab, rotulo, soDono, tituloLinha } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { PRODUTOS } from "../shared/about.js";
import { administra } from "../shared/home-assistant.js";
import { emTexto, html, live, pedacos, valorVivo } from "../shared/lit.js";
import { quadrosOn } from "./find-things.js";
import { quandoCurto } from "./settings-house.js";
import { escolhaTempo } from "./settings-messages.js";
import { spotifySwitch } from "./spotify-settings.js";
import { SAIBA } from "./youtube.js";

/* A chave, desligada de início; ligada, o Recolher no quadro embaixo e o Quadro de sensores */
export function cardTelaCheia(e) {
  if (!e.painel) return '';
  const on = !!e.cheia, yt = !!(e.youtube && e.youtube.ligado), vis = e.visita || {};
  return html`<section class="card" id="tela-cheia">${cab('maximize', 'Tela cheia')}
      <div class="linha-sw" id="cheia-chave"><div>${tituloLinha('maximize', 'Usar a Tela cheia')}<span>Num monitor, o painel do CronologIA fica sempre à vista, com a Conversa ao lado.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="cheia-ligar" role="switch" aria-checked="${on}" aria-label="Usar a Tela cheia"></button></div>
      ${/* Sem a dica embaixo do Recolher */ ''}
      ${on ? html`<div class="sub-op"><div class="sub-box"><div class="campo" id="recolher">${tituloLinha('hourglass', 'Recolher a Conversa sozinha')}
        ${escolhaTempo('recolher')}</div>
        ${quadrosOn(e) ? html`<div class="linha-sw" id="quadro-cheia"><div>${tituloLinha('gauge', 'Quadro no painel')}<span>Os seus quadros aparecem nos blocos do painel e se revezam sozinhos, para ver tudo de longe.</span></div>
          <button class="sw${e.quadro.ligado ? ' on' : ''}" data-a="qd-ligar" role="switch" aria-checked="${!!e.quadro.ligado}" aria-label="Quadro no painel"></button></div>` : ''}
        ${/* O botão é da CronologIA; o que some a mais, na janela de cada quadro */ ''}
        ${vis.pode ? html`<div class="linha-sw" id="visita-op"><div>${tituloLinha('eye-off', 'Visita em casa')}<span>Um botão tira do painel o dinheiro, os remédios e as contas até a meia-noite.</span></div>
          <button class="sw${vis.ligada ? ' on' : ''}" data-a="visita-ligar" role="switch" aria-checked="${!!vis.ligada}" aria-label="Visita em casa"></button></div>` : ''}
        ${e.painel_cabecalho ? html`<div class="linha-sw" id="yt-op"><div>${tituloLinha('youtube', 'YouTube')}<span>Um botão abre o YouTube no lugar da Conversa, para assistir sem sair da Tela cheia.</span></div>
          <button class="sw${yt ? ' on' : ''}" data-a="yt-ligar" role="switch" aria-checked="${yt}" aria-label="YouTube"></button></div>` : ''}
        ${e.painel_cabecalho && yt ? opChrome(e.chrome || {}) : ''}
        ${spotifySwitch(e)}</div></div>` : ''}</section>`;
}
/* O Chrome virtual, embaixo do YouTube. Desligado (o padrão), nada dele roda; fora do amd64 não existe (a imagem do neko é só Intel/AMD). Aí a linha
   some, em vez de dizer o porquê (que fica no registro e na Documentação). */
function opChrome(c) {
  if (!c.disponivel) return '';
  const on = !!c.ligado;
  return html`<div class="linha-sw" id="chrome-op"><div>${tituloLinha('chrome', 'Chrome virtual')}<span>Veja o YouTube com a sua conta, as inscrições e o histórico, e qualquer outro site.</span></div>
      <button class="sw${on ? ' on' : ''}" data-a="chrome-ligar" role="switch" aria-checked="${on}" aria-label="Chrome virtual"></button></div>`;
}
/* Configurações › Integrações › YouTube (com o YouTube da Tela cheia ligado): a chave grátis da YouTube Data API v3, para procurar pelo nome. Só o
   fim dela volta para a tela; Salvar e testar confere com o YouTube antes de guardar. */
export function cardYouTube(e) {
  const y = e.youtube || {};
  const c = y.chave && y.cota ? y.cota : null;
  const cota = c ? faixaCota('Usado hoje', c.usadas || 0, c.limite, 'buscas') : '';
  return html`<section class="card" id="youtube">${cab('youtube', 'YouTube')}<p class="lead">Para procurar vídeos pelo nome na Tela cheia. Sem a chave, cole o link do vídeo.</p>
      ${y.chave ? html`<div class="status">Chave ${y.chave} · funcionando</div>` : ''}
      ${cota}
      ${soDono(html`<div class="campo">${rotulo('f-yt-chave', 'key', 'Chave da API do YouTube')}
        <input id="f-yt-chave" class="inp" type="password" autocomplete="off" spellcheck="false" placeholder="${y.chave ? emTexto(y.chave) + ' · cole outra para trocar' : 'Cole aqui'}" .value=${valorVivo('')}></div>
      ${c ? html`<div class="campo">${rotulo('f-yt-limit', 'gauge', 'Limite de buscas por dia')}<input id="f-yt-limit" class="inp" type="text" inputmode="numeric" data-digitos maxlength="7" autocomplete="off" placeholder="${String(c.padrao)}" .value=${c.proprio ? String(c.proprio) : ''}>
        <p class="dica">Sem um número aqui, vale o limite da tabela do Google. Mude só se o Google aumentou o da sua chave.</p></div>` : ''}
      ${y.chave ? html`<details class="uso-ult yt-como" ?open=${live(!!S.ytComoAberto)}><summary>${ic('chev', 'ic-s')}${ic('key', 'ic-s')}Como criar outra chave</summary>${SAIBA.chave(true)}</details>` : SAIBA.chave(true)}
      <div class="dados-acoes${y.chave ? ' dois' : ''}">${y.chave ? html`<button class="btn perigo" data-a="yt-chave-apagar">${ic('trash', 'ic-s')}Apagar</button>` : ''}<button class="btn pri" data-a="yt-chave-salvar">${ic('check', 'ic-s')}Salvar e testar</button></div>`)}</section>`;
}
/* Configurações › Integrações › Gemini Notebook, desligado de início. Só manda: o Resumo do mês, o que a pessoa pede na Conversa e o que os apps
   deixam na pasta deles. O login é com o cliente do Google Cloud do próprio dono; do cliente só volta o fim (••••.com), e nenhum token. */
const NB_ESTADO = { enviado: 'Enviado', repetido: 'Já estava', erro: 'Não enviado' };
const NB_ORIGEM = o => { // «memoria/bloco 3» é do MemorIA
  const from = String(o || '').split('/')[0];
  return from === 'resumo' ? 'Resumo do mês' : from.startsWith('conversa') ? 'Conversa' : (PRODUTOS.find(([, app]) => app === from) || [from])[0];
};
// O Modo pessoal do Google em primeiro (uma página só cria o projeto e o ID, e o acesso não vence); o caminho de quem já tem um projeto, numa frase
// embaixo. Os mesmos passos no Gemini Notebook e na Conta do Google
export const ativarApi = (api, nome) => site(`https://console.cloud.google.com/flows/enableapi?apiid=${api}.googleapis.com`, nome);
export const passosGoogle = (antes = '') => html`<div class="yt-saiba"><p>Uma vez só, com a sua conta pessoal do Google:</p><ol>${antes}
      <li>No ${site('https://console.cloud.google.com/auth/overview/personal', 'Modo pessoal')} do Google Cloud, escolha <b>App para computador</b>, aceite os termos e toque em <b>Continuar</b>.</li>
      <li>Cole aqui o ID e a chave secreta que aparecem.</li></ol>
      <p>Já tem um projeto? Crie nele, em ${site('https://console.cloud.google.com/apis/credentials', 'Credenciais')}, um <b>ID do cliente OAuth</b> do tipo <b>App para computador</b>. Em ${site('https://console.cloud.google.com/auth/audience', 'Público-alvo')}, deixe o app <b>Em produção</b>, para o login não vencer.</p></div>`;
const NB_PASSOS = () => passosGoogle(html`
      <li>Abra o ${site('https://notebook.google.com', 'notebook.google.com')} uma vez, para a conta passar a ter o Gemini Notebook.</li>`);
export function cardNotebook(e) {
  const n = e.notebook || {}, on = !!n.ligado;
  const chave = html`<div class="linha-sw" id="nb-chave"><div>${tituloLinha('notebook', 'Usar o Gemini Notebook')}<span>Um notebook seu do Google recebe o resumo do mês e o que você pedir.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="nb-ligar" role="switch" aria-checked="${on}" aria-label="Usar o Gemini Notebook"></button></div>`;
  return html`<section class="card" id="notebook">${cab('notebook', 'Gemini Notebook')}${chave}${on ? html`<div class="sub-op"><div class="sub-box">${corpoNotebook(n)}</div></div>` : ''}</section>`;
}
function corpoNotebook(n) {
  if (!administra() && !(n.cliente && n.conectado)) return html`<div class="status manual">Falta entrar com o Google</div>${n.erro ? html`<div class="status erro">${n.erro}</div>` : ''}${SO_ADM}`;
  if (!n.cliente) {
    return html`${NB_PASSOS()}
        <div class="campo">${rotulo('f-nb-id', 'key', 'ID do cliente')}<input id="f-nb-id" class="inp" type="text" autocomplete="off" spellcheck="false" placeholder="…apps.googleusercontent.com" .value=${valorVivo('')}></div>
        <div class="campo">${rotulo('f-nb-seg', 'lock', 'Chave secreta do cliente')}<input id="f-nb-seg" class="inp" type="password" autocomplete="off" spellcheck="false" placeholder="Cole aqui" .value=${valorVivo('')}></div>
        <div class="dados-acoes"><button class="btn pri" data-a="nb-cliente">${ic('check', 'ic-s')}Salvar</button></div>`;
  }
  if (!n.conectado) {
    return html`<div class="status manual">Falta entrar com o Google</div>
        <div class="yt-saiba"><ol><li>Ative a ${ativarApi('notebook', 'API do Gemini Notebook')} no mesmo projeto.</li>
          <li>Toque em <b>Entrar com o Google</b>, escolha a conta e toque em <b>Continuar</b>.</li>
          <li>No fim, a página não abre, e tudo bem: copie o endereço inteiro da barra (começa com http://127.0.0.1) e cole aqui.</li></ol>
          <p>Se aparecer <b>redirect_uri_mismatch</b>: o cliente não é do tipo App para computador. Toque em <b>Apagar o ID do cliente</b>, crie outro, do tipo <b>App para computador</b>, e cole o ID e a chave novos.</p></div>
        <div class="campo">${rotulo('f-nb-end', 'link', 'Endereço copiado')}<input id="f-nb-end" class="inp" type="text" autocomplete="off" spellcheck="false" placeholder="http://127.0.0.1…" .value=${valorVivo('')}></div>
        ${n.erro ? html`<div class="status erro">${n.erro}</div>` : ''}
        <div class="dados-acoes dois"><button class="btn out" data-a="nb-login">${ic('external-link', 'ic-s')}Entrar com o Google</button><button class="btn pri" data-a="nb-concluir">${ic('check', 'ic-s')}Concluir</button></div>
        <div class="dados-acoes"><button class="btn perigo" data-a="nb-esquecer">${ic('trash', 'ic-s')}Apagar o ID do cliente</button></div>`;
  }
  const nb = n.notebook || {};
  const lista = S.nbLista ? html`<div class="campo" id="nb-lista">${tituloLinha('notebook', 'Escolha o notebook')}
        <div class="chips-tempo" role="radiogroup" aria-label="Escolha o notebook">${S.nbLista.map(x => html`<button role="radio" aria-checked="${x.id === nb.id}" class="chip${x.id === nb.id ? ' on' : ''}" data-a="nb-escolher" data-v="${x.id}">${ic('notebook', 'ic-s')}${x.nome}</button>`)}</div>
        ${S.nbLista.length ? '' : html`<p class="uso-nota">Nenhum notebook seu.</p>`}</div>` : '';
  if (!nb.id) {
    return html`<div class="status">Conectado · escolha o notebook</div>${lista}
        ${S.nbNegou ? html`<div class="yt-saiba"><ol><li>Ative a ${ativarApi('notebook', 'API do Gemini Notebook')} no mesmo projeto.</li><li>Toque em <b>Ver meus notebooks</b>.</li></ol></div>` : ''}
        <div class="dados-acoes dois"><button class="btn out" data-a="nb-lista">${ic('refresh', 'ic-s')}Ver meus notebooks</button><button class="btn nova" data-a="nb-criar" data-v="Casa">${ic('plus', 'ic-s')}Criar notebook</button></div>`;
  }
  const sw = (k, icone, t, sub) => html`<div class="linha-sw" id="nb-${k}"><div>${tituloLinha(icone, t)}<span>${sub}</span></div>
        <button class="sw${n.enviar && n.enviar[k] ? ' on' : ''}" data-a="nb-enviar" data-v="${k}" role="switch" aria-checked="${!!(n.enviar && n.enviar[k])}" aria-label="${t}"></button></div>`;
  const ult = pedacos((n.ultimos || []).map(u => html`<li><b>${u.titulo}</b>${u.estado === 'erro' ? html`<span class="r-erro">${NB_ESTADO.erro}</span>` : html`<span>${NB_ESTADO[u.estado] || ''}</span>`}
        <span class="t">${NB_ORIGEM(u.origem)} · ${quandoCurto(u.em)}</span>${u.estado === 'erro' && u.motivo ? html`<span class="uso-motivo">${u.motivo}</span>` : ''}</li>`));
  const novo = `Casa ${Math.max(2, (S.nbLista || []).length + 1)}`;
  /* Sem o Plano do Google; quem diz que está cheio é o Google, e o cartão diz com quantas fontes foi. Faixa colorida de fontes no notebook (mesmo
     visual do YouTube; usa cheio_em quando o Google informou o teto, ou a referência padrão 50/300/600 conforme a quantidade de fontes já aceitas). */
  const nbFontes = Number(n.fontes) || 0;
  const nbLim = n.cheio_em > 0 ? n.cheio_em : (nbFontes > 300 ? 600 : nbFontes > 50 ? 300 : 50);
  const nbCota = faixaCota('Fontes no notebook', nbFontes, nbLim, 'fontes', n.cheio || nbFontes >= nbLim);
  return html`<div class="status">Conectado · ${nb.nome} · ${n.fontes} ${n.fontes === 1 ? 'fonte' : 'fontes'}</div>
      ${nbCota}
      ${n.cheio ? html`<div class="status erro">O notebook está cheio com ${n.cheio_em} ${n.cheio_em === 1 ? 'fonte' : 'fontes'}: apague fontes antigas em notebook.google.com ou crie um notebook novo.</div>` : ''}
      ${n.erro ? html`<div class="status erro">${n.erro}</div>` : ''}
      ${n.cheio ? html`<div class="dados-acoes"><button class="btn nova" data-a="nb-criar" data-v="${novo}">${ic('plus', 'ic-s')}Criar notebook novo</button></div>` : ''}
      ${lista}
      ${sw('resumo', 'calendar-days', 'Resumo do mês', 'Todo dia 1, manda o que aconteceu no mês nos módulos.')}
      ${sw('guardar', 'chat', 'Guardar pela Conversa', 'Quando você pede, como "guarda isso no notebook".')}
      ${sw('pasta', 'inbox', 'O que os módulos mandam', 'O que você manda ao notebook dentro de cada módulo, como os blocos do MemorIA.')}
      <details class="uso-ult nb-ult" ?open=${live(!!S.nbAberto)}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}Últimos envios${(n.ultimos || []).length ? ` (${n.ultimos.length})` : ''}</summary><ul>${ult || html`<li>Nada enviado.</li>`}</ul></details>
      ${administra() ? '' : SO_ADM}
      <div class="dados-acoes${administra() ? ' dois' : ''}"><button class="btn out" data-a="nb-lista">${ic('notebook', 'ic-s')}Trocar notebook</button>${administra() ? html`<button class="btn perigo" data-a="nb-desconectar">${ic('unlink', 'ic-s')}Desconectar</button>` : ''}</div>`;
}
