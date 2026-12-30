/* O quadro Fotos: de onde vêm as fotos, um álbum do Google Fotos ou a pasta da casa. */
import { api } from "../api/server.js";
import { ic } from "../components/icons.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { label, rowTitle } from "../core/theme.js";
import { html, nothing, valorVivo } from "../shared/lit.js";

const SOURCES = [['', 'cloud', 'Google Fotos'], ['pasta', 'folder', 'Pasta da casa']];
const onSite = () => !!(window.appsDoSite && window.appsDoSite.site && window.appsDoSite.site());
const photosFolder = () => (onSite() ? 'dados/media/correria/fotos' : 'media/correria/fotos');
const saved = () => (S.e.quadro || {}).fotos || {};
const many = (n, one, more) => `${n.toLocaleString('pt-BR')} ${n === 1 ? one : more}`;

/** Quantas fotos há na pasta e por que alguma ficou de fora. */
export function folderCount({ n = 0, fora: outside = {} }) {
  const out = [n ? `${many(n, 'foto', 'fotos')} na pasta.` : 'Nenhuma foto na pasta.'];
  if (outside.formato) out.push(`${many(outside.formato, 'foto em HEIC ou outro formato ficou', 'fotos em HEIC ou outro formato ficaram')} de fora: salve em JPEG.`);
  if (outside.tamanho) out.push(`${many(outside.tamanho, 'foto grande demais ficou', 'fotos grandes demais ficaram')} de fora.`);
  if (outside.estragadas) out.push(`${many(outside.estragadas, 'arquivo não abriu', 'arquivos não abriram')}.`);
  return out.join(' ');
}

/** O que houve com o álbum: as cópias ficam e, quando foi o Google que parou, há outro caminho. */
export const albumProblem = F => `${F.erro}${F.n ? ` ${F.n === 1 ? 'A foto guardada continua' : `As ${F.n} fotos guardadas continuam`} na Tela cheia.` : ''}${F.parou ? ' Se o Google Fotos não voltar, use a Pasta da casa.' : ''}`;

/** A pasta passa a existir, e a janela diz quantas fotos há nela. */
export async function lookInFolder() {
  const qd = S.qd;
  qd.pasta = null;
  render();
  try {
    qd.pasta = await api.post('fotos/pasta', {});
  } catch (e) {
    qd.pasta = { erro: e.message };
  }
  if (S.qd === qd) render();
}

function albumField(qd) {
  const F = saved();
  return html`<div class="form-field">${label('qd-album', 'image', 'Link do álbum')}<input id="qd-album" class="inp" inputmode="url" maxlength="700" aria-required="true" aria-invalid=${qd.falta ? 'true' : nothing} autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="https://photos.app.goo.gl/…" .value=${valorVivo(qd.album || '')}>
    <span class="tip-text">No Google Fotos, abra o álbum, toque em Compartilhar e em Criar link. Copie o link e cole aqui.</span>
    ${qd.id && F.erro && !F.origem ? html`<span class="tip-text" id="qd-photos-problem" role="status">${albumProblem(F)}</span>` : ''}</div>`;
}

function folderField(qd) {
  const F = saved(), copies = F.origem ? F.copiadas : F.n, P = qd.pasta;
  return html`<div class="form-field" id="qd-pasta">${rowTitle('folder', 'Pasta das fotos')}
    <span class="tip-text">Ponha as fotos na pasta <b>${photosFolder()}</b>${onSite() ? ', no computador do site' : ' do Home Assistant'}. Valem JPEG, PNG e WebP, também nas pastas de dentro. A Tela cheia não recebe onde a foto foi tirada.</span>
    <span class="tip-text" id="qd-pasta-tem" role="status">${!P ? 'Procurando as fotos…' : P.erro || folderCount(P)}</span>
    ${copies ? html`<span class="tip-text">${many(copies, 'foto copiada do Google Fotos continua guardada', 'fotos copiadas do Google Fotos continuam guardadas')}. Para usar de novo, escolha Google Fotos.</span>` : ''}</div>
    <div class="form-field"><button class="btn out" data-a="qd-photos-again" ?disabled=${!P}>${ic('refresh', 'ic-s')}Verificar de novo</button></div>`;
}

export const photosSource = qd => html`<div class="form-field" id="qd-photos-from">${rowTitle('image', 'De onde vêm as fotos')}
    <div class="chips-time" role="radiogroup" aria-label="De onde vêm as fotos">${SOURCES.map(([v, icon, name]) => { const on = (qd.origem || '') === v; return html`<button role="radio" aria-checked="${on}" class="chip${on ? ' on' : ''}" data-a="qd-photos-from" data-v="${v}">${ic(icon, 'ic-s')}${name}</button>`; })}</div></div>
  ${qd.origem ? folderField(qd) : albumField(qd)}`;
