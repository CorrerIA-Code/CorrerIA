/* O tema (claro, escuro, automático) e a cor do app. */
import { guardada, guardar, ic } from "../components/icons.js";
import { site } from "../shared/ai-usage.js";
import { administra } from "../shared/home-assistant.js";
import { html } from "../shared/lit.js";
import { PALETA, corDoDia } from "../shared/palette.js";
import { pintarCor, pintarTema } from "../shared/theme-paint.js";
import { S } from "./state.js";

export const TOAST = { icone: 'voltar' };

// As chaves e as contas da casa: quem não administra vê o estado e, no lugar dos campos e dos botões, esta dica
export const SO_ADM = html`<p class="dica">Só quem administra muda as chaves e as contas da casa.</p>`;
export const soDono = campos => (administra() ? campos : SO_ADM);
export function aplicarTema() { pintarTema(S.tema); }
// a cor do app é da casa toda (no config.json); o aparelho guarda uma cópia só para abrir já com ela
export function corAtual(e) {
  let ap = (e || S.e || {}).aparencia;
  if (!ap) { try { ap = JSON.parse(guardada('correria-cor') || '{}'); } catch { ap = {}; } }
  return ap.cor_dia !== false ? corDoDia() : (PALETA.some(c => c.id === ap.cor) ? ap.cor : 'ouro');
}
export function aplicarCor() {
  const c = PALETA.find(x => x.id === corAtual());
  pintarCor(c.fill, c.ink);
  if (S.e && S.e.aparencia) guardar('correria-cor', JSON.stringify(S.e.aparencia));
}
aplicarTema();
aplicarCor();
setInterval(aplicarTema, 2000);
setInterval(aplicarCor, 60000);  // passou da meia-noite com o app aberto: a cor do dia novo
try { matchMedia('(prefers-color-scheme: light)').addEventListener('change', aplicarTema); } catch { /* antigo */ }

/* ---------- datas (o quando() fica mais abaixo, com a lista das conversas) */
export const horaCurta = isoTxt => {
  const d = new Date(isoTxt), h = new Date();
  return d.toDateString() === h.toDateString() ? d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
};
export const fone = n => {
  const d = String(n || '').replace(/\D/g, '');
  const m = d.match(/^55(\d{2})(\d{4,5})(\d{4})$/);
  return m ? `+55 ${m[1]} ${m[2]}-${m[3]}` : (d ? '+' + d : '');
};

/* ---------- a tela */
// toda linha com título tem um ícone pequeno antes dele; todo campo também
export const tituloLinha = (icone, titulo) => html`<b>${ic(icone, 'ic-s')}${titulo}</b>`;
// Onde a tela fala de um site (o painel da Meta, o da Cloudflare, o do provedor da IA), o nome abre o site
export const siteFora = site;
// A página de entrar da própria Meta, que depois abre os apps
export const META = 'https://business.facebook.com/business/loginpage/?next=https%3A%2F%2Fdevelopers.facebook.com%2Fapps%2F';
// O Duck DNS (onde se cria o endereço da casa) e a Cloudflare, em todo lugar onde a tela fala deles
export const DUCK = () => site('https://www.duckdns.org/', 'Duck DNS'), NUVEM = () => site('https://dash.cloudflare.com/', 'Cloudflare');
export const rotulo = (para, icone, titulo) => html`<label for="${para}">${ic(icone, 'ic-s')}${titulo}</label>`;
// Na Prévia do quadro (semDobra), o cartão como nos Gráficos, mas o título não fecha (é só para ver)
export let semDobra = false;
export function setSemDobra(v) { return (semDobra = v); }
// A chave do que fica fechado é o título; a chave própria (chave) separa dois cartões com o mesmo título (o Resumo do Agora e o do Relatório de
// rondas)
// outOfSearch: o Procurar da tela não esconde este título
export const cab = (icone, titulo, extra = '', chave = titulo, outOfSearch = false) => (semDobra ? html`<div class="rot"><span class="rot-ic">${ic(icone)}</span><h2>${titulo}</h2>${extra}</div>`
  : html`<div class="rot" ?data-busca-fora=${outOfSearch} role="button" tabindex="-1" data-dobra="${chave}" aria-expanded="${!fechadas().has(chave)}"><span class="rot-ic">${ic(icone)}</span><h2>${titulo}</h2>${extra}<span class="dobra-ic" aria-hidden="true">${ic('chev', 'ic-s')}</span></div>`);
// O botão do dobrartudo.js (o mesmo em todos os apps), à direita
/* O botão nasce à vista, com a altura dele (o dobrartudo.js esconde depois, se não há o que dobrar); escondido, a linha sumia até o dobrartudo.js
   mostrar, a tela ficava 50 px mais curta e, perto do fim, a rolagem era cortada e a tela pulava */
// inHeader: no cabeçalho de uma janela, antes do X; allTabs: também os cartões das outras abas
export const dobrarTudoB = (cabecas, escopo = '#app', { inHeader = false, allTabs = false } = {}) => html`<button type="button" class="dobrar-tudo${inHeader ? ' dt-cab' : ''}" ?data-todas=${allTabs} data-cabecas="${cabecas}" data-escopo="${escopo}"><span class="dt-l">Fechar tudo</span></button>`;
export const dobrarTudoBt = (cabecas, escopo = '#app') => html`<div class="dobrar-linha">${dobrarTudoB(cabecas, escopo)}</div>`;
// toda seção (cartão) contrai e expande num toque no cabeçalho; o aparelho lembra as fechadas
export const fechadas = () => { try { return new Set(JSON.parse(guardada('correria-fechadas') || '[]')); } catch { return new Set(); } };
export const fecharCartoes = el => { const F = fechadas(); el.querySelectorAll('section.card > .rot[data-dobra]').forEach(r => r.parentElement.classList.toggle('fechada', F.has(r.dataset.dobra))); };
