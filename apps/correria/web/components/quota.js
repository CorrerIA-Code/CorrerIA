/* A cota do Google e o cartão da central. */
import { S } from "../core/state.js";
import { cab, rotulo, tituloLinha } from "../core/theme.js";
import { juntarE } from "../screens/boards.js";
import { quando } from "../screens/conversations.js";
import { administra } from "../shared/home-assistant.js";
import { emTexto, html, live, pedacos } from "../shared/lit.js";
import { CH, CH_SERV } from "./ai-card.js";
import { maiuscula } from "./ai-usage.js";
import { ic } from "./icons.js";

// O login do Google que não vale mais: o que dele parou, e a pessoa vai direto ao cartão. Os e-mails do governo param também sem a permissão do
// Gmail; quem nunca a deu não ganha o aviso (o cartão diz)
export const linhaGoogle = e => {
  const g = e.google || {}, m = e.emails || {}, A = e.agendas || {}, venceu = !!(g.conta || {}).vencido, tem = (k, sem = venceu) => sem && (A[k] || {}).on && A[k].itens.some(i => i.sim);
  const parou = [g.ligado && venceu ? 'as planilhas do Google' : '', m.on && (venceu || (m.ultima && (m.erro || {}).login)) ? 'os e-mails do governo' : '',
    tem('google_agenda') ? 'as agendas do Google' : '', tem('google_tarefas') ? 'as listas do Google Tasks' : ''].filter(Boolean);
  const linha = (onde, nome, quais) => html`<button class="aviso-topo" data-a="ir-google" data-v="${onde}">${ic('cloud', 'ic-s')}<span>${maiuscula(juntarE(quais))} pararam: entre com o ${nome} de novo.</span>${ic('chev', 'ic-s')}</button>`;
  return pedacos([parou.length ? linha('google', 'Google', parou) : '', tem('outlook', !!(e.outlook || {}).vencido) ? linha('outlook', 'Outlook', ['as agendas do Outlook']) : '']);  // E a do Outlook
};
// O último backup do Home Assistant só em casa, ou que não chegou ao lugar de fora. O cartão Casa em dia só mostra; o caminho é esta linha, para
// quem administra (é quem abre os Backups do Home Assistant)
export const backupFora = () => (administra() ? ((S.ag || {}).paginas || []).flatMap(p => p.linhas || []).map(l => l.backup).find(Boolean) : null);
export const linhaBackup = () => {
  const b = backupFora();
  return b ? html`<button class="aviso-topo" data-a="backup-fora">${ic('archive', 'ic-s')}<span>${b.tipo === 'envio' ? `O envio do backup para ${emTexto(b.lugar)} falhou.` : 'O último backup está só em casa.'}</span>${ic('chev', 'ic-s')}</button>` : '';
};
// A correção urgente do Home Assistant, que o Casa em dia mostra em vermelho: um toque abre as Atualizações dele
export const linhaUrgente = () => {
  const u = administra() && ((S.ag || {}).paginas || []).flatMap(p => p.linhas || []).map(l => l.urgente).find(Boolean);
  return u ? html`<a class="aviso-topo grave" data-a="abrir-app" href="/config/updates" target="_top">${ic('alert', 'ic-s')}<span>Atualize o Home Assistant hoje: a ${u.corrigido} corrige ${u.seguranca ? 'uma falha de segurança' : 'um problema'} grave.</span>${ic('chev', 'ic-s')}</a>` : '';
};
export const passosBackup = b => html`<p class="lead">${b.tipo === 'envio' ? `${emTexto(b.motivo)}.` : 'Se o aparelho do Home Assistant estragar ou for levado, a cópia vai junto.'}</p>
      <ol class="passos"><li>No Home Assistant, abra <b>Configurações › Dispositivos e serviços</b> e ${b.tipo === 'envio' ? `confira ${emTexto(b.lugar)}` : 'adicione o Google Drive, o OneDrive ou outro lugar'}.</li>
        <li>Em <b>Configurações › Sistema › Backups</b>, toque em <b>Ajustar configurações de backup</b> e ligue o lugar em <b>Locais</b>.</li>
        <li>Na mesma tela, em <b>Chave de criptografia</b>, baixe o kit de emergência e guarde fora do Home Assistant. Sem ele, a cópia não abre.</li></ol>
      <div class="jn-pe"><div class="dados-acoes"><a class="btn pri" data-a="abrir-app" href="/config/backup" target="_top">${ic('archive', 'ic-s')}Abrir os backups</a></div></div>`;
const resta = n => (n > 0 ? `${n === 1 ? 'Resta' : 'Restam'} ${n}` : 'Acabou');
// Faixa colorida de uso/cota (mesmo visual do YouTube: verde < 70%, amarelo 70–89%, vermelho >= 90% ou cheio) o limite é sempre maior que zero;
// cheio: quem oferece disse que acabou, mesmo com menos que o limite
export function faixaCota(rotulo, usado, limite, unidade, cheio) {
  const u = Math.max(0, Number(usado) || 0), pct = cheio ? 100 : Math.min(100, Math.round((u / limite) * 100));
  return html`<div class="yt-cota${pct >= 90 ? ' erro' : pct >= 70 ? ' aviso' : ' ok'}">
      <div class="yt-cota-top"><span class="yt-cota-k">${rotulo}</span><b class="yt-cota-v">${u} de ${limite} ${unidade}</b><span class="yt-cota-r">${cheio ? 'Cheio' : resta(limite - u)}</span></div>
      <div class="yt-cota-bar" aria-hidden="true"><i style="width:${pct}%"></i></div>
    </div>`;
}
export function cardCentral(e) {
  const C = e.central || {};
  if (!Object.keys(CH).some(p => (C[p] || {}).chave)) return '';  // sem chave nenhuma, não há o que dar aos apps
  const on = C.apps !== false, L = C.limites || {}, O = C.opcoes || {};
  const sel = (k, titulo, icone, un) => html`<div class="campo">${rotulo('f-lim-' + k, icone, titulo)}<select id="f-lim-${k}" class="inp" data-ch-limite="${k}" aria-label="${titulo}">${(O[k] || []).map(n => html`<option value="${n}" .selected=${live(n === L[k])}>${n} ${un}</option>`)}</select></div>`;
  const U = (C.usado || []).filter(u => u.servico !== 'pagina'), usados = pedacos(U.map(u => html`<li><b>${u.nome}</b><span>${CH_SERV[u.servico] || u.servico}</span><span class="t">${quando(u.quando)}${u.hoje ? ` · ${u.hoje} ${u.hoje === 1 ? 'vez' : 'vezes'} hoje` : ''}</span></li>`));
  // Faixas coloridas do maior uso hoje por app frente ao limite configurado (perguntas e pesquisas)
  const cotaCentral = (srv, rot, un) => {
    const lim = Number(L[srv]) || 0;
    if (!lim) return '';
    const top = U.filter(u => u.servico === srv && (u.hoje || 0) > 0).sort((a, b) => b.hoje - a.hoje)[0];
    return top ? faixaCota(rot, top.hoje, lim, `${un} (${top.nome})`) : faixaCota(rot, 0, lim, un);
  };
  const cotas = pedacos([cotaCentral('gerar', 'Perguntas hoje', 'perguntas'), cotaCentral('buscar', 'Pesquisas hoje', 'pesquisas')]);
  return html`<section class="card" id="central">${cab('plug', 'Chaves para os módulos')}
      <div class="linha-sw" id="central-chave"><div>${tituloLinha('plug', 'Dividir com os outros módulos')}<span>Eles usam o Claude, o Gemini, o ChatGPT e o OpenRouter daqui, sem colar a chave em cada um.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="central-ligar" role="switch" aria-checked="${on}" aria-label="Dividir com os outros módulos"></button></div>
      ${on ? html`<div class="sub-op"><div class="sub-box">${cotas}<div class="como">${tituloLinha('gauge', 'Limite de cada módulo')}</div>${sel('gerar', 'Perguntas por dia', 'spark', 'perguntas')}${sel('buscar', 'Pesquisas por dia', 'globe', 'pesquisas')}${sel('transcrever', 'Falas por dia', 'mic', 'falas')}${sel('embeddings', 'Comparações de produto por minuto', 'gauge', 'vezes')}
        <details class="uso-ult ch-usado" ?open=${live(!!S.chUsado)}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}Quem usou${U.length ? ` (${U.length})` : ''}</summary><ul>${usados || html`<li>Nenhum módulo usou.</li>`}</ul></details></div></div>` : ''}
    </section>`;
}
