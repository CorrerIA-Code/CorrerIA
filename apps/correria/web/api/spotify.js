/* Os pedidos ao Spotify da Tela cheia e o endereço para onde ele devolve a pessoa depois do login. */
import { SEM_REDE, SEM_RESPOSTA } from "../core/state.js";

export const SPOTIFY_RETURN = '/spotify';
/* Um erro do servidor traz o código (codigo): é por ele, e não pela frase, que a tela decide o que mostrar. O pedir() comum só guarda a frase */
export async function askSpotify(route, body) {
  const options = body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : { cache: 'no-store' };
  let response, data = null;
  try { response = await fetch('api/spotify/' + route, options); } catch { throw Object.assign(new Error(SEM_REDE), { code: 'offline', wait: 0 }); }
  try { data = await response.json(); } catch { /* sem corpo: o app reiniciando */ }
  if (response.ok && data) return data;
  throw Object.assign(new Error((data && data.erro) || SEM_RESPOSTA), { code: (data && data.codigo) || (data && data.erro ? 'refused' : 'offline'), wait: (data && data.wait) || 0 });
}
/* O endereço exato para pôr no Spotify: o desta casa, em https. "" quando a tela abriu pelo endereço da rede, que ele não aceita. No Home
   Assistant, sempre o /app/<slug>: o mesmo app aberto pela barra lateral tem outro caminho, e o Spotify compara letra por letra */
export function spotifyReturnAddress(shortcut) {
  const page = window.abaNova && window.abaNova.endereco(SPOTIFY_RETURN);
  if (!page || !page.startsWith('https://')) return '';
  return shortcut ? new URL(page).origin + shortcut + SPOTIFY_RETURN : page;
}
export const formatTime = ms => {
  const seconds = Math.max(0, Math.floor(ms / 1000)), minutes = Math.floor(seconds / 60), pad = n => String(n).padStart(2, '0');
  return minutes < 60 ? `${minutes}:${pad(seconds % 60)}` : `${Math.floor(minutes / 60)}:${pad(minutes % 60)}:${pad(seconds % 60)}`;
};
