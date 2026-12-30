/* As notas do IMDb, do Rotten Tomatoes e do Metacritic, na ficha do filme e da série. */
import { lbl } from "../components/header.js";
import { render } from "../core/render.js";
import { site } from "../shared/ai-usage.js";
import { S, api, isTV } from "../core/state.js";
import { html } from "../shared/lit.js";

// Pede uma vez por título com o app aberto: o servidor guarda por dias
function load(id) {
  const box = (S.ratings = S.ratings || {});
  if (box[id]) return box[id];
  box[id] = { waiting: true };
  api.get(`ratings?id=${encodeURIComponent(id)}`).then(r => { box[id] = r; }).catch(err => { box[id] = { notas: [], erro: err.message }; setTimeout(() => { delete box[id]; }, 60000); }).finally(render);
  return box[id];
}

export function ratingsField(t) {
  if (!(S.e.omdb && S.e.omdb.chave) || !isTV(t.tipo) || !t.tmdb) return '';
  const r = load(t.id), list = r.notas || [];
  const summary = r.waiting ? 'buscando…' : list.map(x => `${x.fonte} ${x.valor}`).join(' · ') || 'sem nota';
  return html`<div class="form-field" data-resumo="${summary}">${lbl('star', 'Notas do público e da crítica')}${r.waiting ? html`<p class="empty-text">Buscando as notas…</p>`
    : list.length ? html`<dl class="where-to rates">${list.map(x => html`<div><dt>${site(x.link, x.fonte)}</dt><dd>${x.valor}${x.detalhe ? ` · ${x.detalhe}` : ''}</dd></div>`)}</dl>`
      : r.erro ? '' : html`<p class="empty-text">Nenhum dos três tem nota deste título.</p>`}${r.erro ? html`<p class="help-text">${r.erro}</p>` : ''}${list.length ? html`<p class="credit">Notas pela ${site('https://www.omdbapi.com/', 'OMDb')}.</p>` : ''}</div>`;
}
