/* Onde o cartão do Spotify fica na Tela cheia: aberto no lugar da Conversa, na barra de baixo com a música tocando, ou fora. */
import { stopHere } from "../api/radio-player.js";
import { $ } from "../components/icons.js";
import { contarAoPainel, esperarLugar, fixa } from "../core/panel-messages.js";
import { S } from "../core/state.js";
import { abrirConversa, recolher } from "./full-screen.js";
import { ytFechar } from "./youtube.js";

/* button: o CronologIA desenha o botão no alto do painel (o pronto dele diz); sem isso, ele fica no alto da Conversa */
export const SPOTIFY_PANEL = { button: false };
export const spotifyReady = e => !!(e && e.spotify && e.spotify.on && e.painel_cabecalho);
const spotifyCard = () => $('spotify-card');
export const isSpotifyOpen = () => document.body.classList.contains('spotify-on');

function place(where) {
  const card = spotifyCard();
  document.body.classList.toggle('spotify-on', where === 'card');
  document.body.classList.toggle('spotify-bar', where === 'bar');
  if (card) card.classList.toggle('bar', where === 'bar');
  contarAoPainel();
}
export function openSpotify() {
  if (!S.cheia || !spotifyReady(S.e)) return;
  ytFechar();
  stopHere();
  if (S.aberta) recolher();
  if (!isSpotifyOpen()) esperarLugar();
  if (!spotifyCard()) document.body.insertBefore(document.createElement('spotify-card'), $('#app'));
  place('card');
}
/* A música tocando continua na barra; sem música, o cartão sai */
export function collapseSpotify() {
  const card = spotifyCard();
  if (!card || !isSpotifyOpen()) return;
  if (card.playback && card.playback.playing) place('bar'); else closeSpotify();
}
/* Foi a pessoa que recolheu: a Conversa fixada volta para o lugar dela */
export function hideSpotify() {
  collapseSpotify();
  if (S.cheia && fixa() && !S.aberta) abrirConversa();
}
/* everywhere: outro som vai começar, e a música para também no aparelho em que ela toca */
export function closeSpotify(everywhere = false) {
  const card = spotifyCard();
  if (!card) return;
  card.quiet(everywhere);
  card.remove();
  place('');
}
export function toggleSpotify() { if (isSpotifyOpen()) hideSpotify(); else openSpotify(); }
/* O que o painel do CronologIA sabe do Spotify; o de antes não tem o botão, e o cartão aberto conta como a Conversa */
export const spotifyForPanel = () => ({ spotify: spotifyReady(S.e), spotify_aberto: isSpotifyOpen() });
