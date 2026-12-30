/* A cota do Google e o cartão da central. */
import { S } from "../core/state.js";
import { hdr, label, rowTitle } from "../core/theme.js";
import { joinAnd } from "../screens/boards.js";
import { when } from "../screens/conversations.js";
import { manages } from "../shared/home-assistant.js";
import { asText, html, live, chunks } from "../shared/lit.js";
import { CH, CH_SERV } from "./ai-card.js";
import { capitalize } from "./ai-usage.js";
import { ic } from "./icons.js";

// O login do Google que não vale mais: o que dele parou, e a pessoa vai direto ao cartão. Os e-mails do governo param também sem a permissão do
// Gmail; quem nunca a deu não ganha o aviso (o cartão diz)
export const googleLine = e => {
  const g = e.google || {}, m = e.emails || {}, A = e.agendas || {}, isExpired = !!(g.conta || {}).vencido, has = (k, without = isExpired) => without && (A[k] || {}).on && A[k].itens.some(i => i.sim);
  const hasStopped = [g.ligado && isExpired ? 'as planilhas do Google' : '', m.on && (isExpired || (m.ultima && (m.erro || {}).login)) ? 'os e-mails do governo' : '',
    has('google_agenda') ? 'as agendas do Google' : '', has('google_tarefas') ? 'as listas do Google Tasks' : ''].filter(Boolean);
  const row = (where, name, whichOnes) => html`<button class="notice-top" data-a="ir-google" data-v="${where}">${ic('cloud', 'ic-s')}<span>${capitalize(joinAnd(whichOnes))} pararam: entre com o ${name} de novo.</span>${ic('chev', 'ic-s')}</button>`;
  return chunks([hasStopped.length ? row('google', 'Google', hasStopped) : '', has('outlook', !!(e.outlook || {}).vencido) ? row('outlook', 'Outlook', ['as agendas do Outlook']) : '']);  // E a do Outlook
};
// O último backup do Home Assistant só em casa, ou que não chegou ao lugar de fora. O cartão Casa em dia só mostra; o caminho é esta linha, para
// quem administra (é quem abre os Backups do Home Assistant)
export const externalBackup = () => (manages() ? ((S.ag || {}).paginas || []).flatMap(p => p.linhas || []).map(l => l.backup).find(Boolean) : null);
export const backupRow = () => {
  const b = externalBackup();
  return b ? html`<button class="notice-top" data-a="backup-fora">${ic('archive', 'ic-s')}<span>${b.tipo === 'envio' ? `O envio do backup para ${asText(b.lugar)} falhou.` : 'O último backup está só em casa.'}</span>${ic('chev', 'ic-s')}</button>` : '';
};
// A correção urgente do Home Assistant, que o Casa em dia mostra em vermelho: um toque abre as Atualizações dele
export const urgentRow = () => {
  const u = manages() && ((S.ag || {}).paginas || []).flatMap(p => p.linhas || []).map(l => l.urgente).find(Boolean);
  return u ? html`<a class="notice-top serious" data-a="abrir-app" href="/config/updates" target="_top">${ic('alert', 'ic-s')}<span>Atualize o Home Assistant hoje: a ${u.corrigido} corrige ${u.seguranca ? 'uma falha de segurança' : 'um problema'} grave.</span>${ic('chev', 'ic-s')}</a>` : '';
};
export const backupSteps = b => html`<p class="lead">${b.tipo === 'envio' ? `${asText(b.motivo)}.` : 'Se o aparelho do Home Assistant estragar ou for levado, a cópia vai junto.'}</p>
      <ol class="instructions"><li>No Home Assistant, abra <b>Configurações › Dispositivos e serviços</b> e ${b.tipo === 'envio' ? `confira ${asText(b.lugar)}` : 'adicione o Google Drive, o OneDrive ou outro lugar'}.</li>
        <li>Em <b>Configurações › Sistema › Backups</b>, toque em <b>Ajustar configurações de backup</b> e ligue o lugar em <b>Locais</b>.</li>
        <li>Na mesma tela, em <b>Chave de criptografia</b>, baixe o kit de emergência e guarde fora do Home Assistant. Sem ele, a cópia não abre.</li></ol>
      <div class="window-footer"><div class="data-actions"><a class="btn pri" data-a="abrir-app" href="/config/backup" target="_top">${ic('archive', 'ic-s')}Abrir os backups</a></div></div>`;
const remains = n => (n > 0 ? `${n === 1 ? 'Resta' : 'Restam'} ${n}` : 'Acabou');
// Faixa colorida de uso/cota (mesmo visual do YouTube: verde < 70%, amarelo 70–89%, vermelho >= 90% ou cheio) o limite é sempre maior que zero;
// cheio: quem oferece disse que acabou, mesmo com menos que o limite
export function quotaRange(label, used, limit, measureUnit, full) {
  const u = Math.max(0, Number(used) || 0), pct = full ? 100 : Math.min(100, Math.round((u / limit) * 100));
  return html`<div class="yt-quota${pct >= 90 ? ' error' : pct >= 70 ? ' notice' : ' ok'}">
      <div class="yt-quota-top"><span class="yt-quota-k">${label}</span><b class="yt-quota-v">${u} de ${limit} ${measureUnit}</b><span class="yt-quota-r">${full ? 'Cheio' : remains(limit - u)}</span></div>
      <div class="yt-quota-bar" aria-hidden="true"><i style="width:${pct}%"></i></div>
    </div>`;
}
export function hubCard(e) {
  const C = e.central || {};
  if (!Object.keys(CH).some(p => (C[p] || {}).chave)) return '';  // sem chave nenhuma, não há o que dar aos apps
  const on = C.apps !== false, L = C.limites || {}, O = C.opcoes || {};
  const sel = (k, title, iconName, unit) => html`<div class="form-field">${label('f-lim-' + k, iconName, title)}<select id="f-lim-${k}" class="inp" data-ch-limite="${k}" aria-label="${title}">${(O[k] || []).map(n => html`<option value="${n}" .selected=${live(n === L[k])}>${n} ${unit}</option>`)}</select></div>`;
  const U = (C.usado || []).filter(u => u.servico !== 'pagina'), usedItems = chunks(U.map(u => html`<li><b>${u.nome}</b><span>${CH_SERV[u.servico] || u.servico}</span><span class="t">${when(u.quando)}${u.hoje ? ` · ${u.hoje} ${u.hoje === 1 ? 'vez' : 'vezes'} hoje` : ''}</span></li>`));
  // Faixas coloridas do maior uso hoje por app frente ao limite configurado (perguntas e pesquisas)
  const centralQuota = (srv, labelText, unit) => {
    const lim = Number(L[srv]) || 0;
    if (!lim) return '';
    const top = U.filter(u => u.servico === srv && (u.hoje || 0) > 0).sort((a, b) => b.hoje - a.hoje)[0];
    return top ? quotaRange(labelText, top.hoje, lim, `${unit} (${top.nome})`) : quotaRange(labelText, 0, lim, unit);
  };
  const quotas = chunks([centralQuota('gerar', 'Perguntas hoje', 'perguntas'), centralQuota('buscar', 'Pesquisas hoje', 'pesquisas')]);
  return html`<section class="card" id="central">${hdr('plug', 'Chaves para os módulos')}
      <div class="line-sw" id="hub-key"><div>${rowTitle('plug', 'Dividir com os outros módulos')}<span>Eles usam o Claude, o Gemini, o ChatGPT e o OpenRouter daqui, sem colar a chave em cada um.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="central-ligar" role="switch" aria-checked="${on}" aria-label="Dividir com os outros módulos"></button></div>
      ${on ? html`<div class="sub-op"><div class="sub-box">${quotas}<div class="how-to">${rowTitle('gauge', 'Limite de cada módulo')}</div>${sel('gerar', 'Perguntas por dia', 'spark', 'perguntas')}${sel('buscar', 'Pesquisas por dia', 'globe', 'pesquisas')}${sel('transcrever', 'Falas por dia', 'mic', 'falas')}${sel('embeddings', 'Comparações de produto por minuto', 'gauge', 'vezes')}
        <details class="usage-last ch-used" ?open=${live(!!S.chUsado)}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}Quem usou${U.length ? ` (${U.length})` : ''}</summary><ul>${usedItems || html`<li>Nenhum módulo usou.</li>`}</ul></details></div></div>` : ''}
    </section>`;
}
