/* Escolher, encolher e mandar fotos. */
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { MAX_FOTOS } from "../screens/chat.js";
import { toast } from "../shared/toast.js";
import { $ } from "./icons.js";

// a foto: diminuída para 1600 px em JPEG (o que a IA lê bem), e a miniatura de 96 px para a conversa
export function encolher(img, max, q) {
  const k = Math.min(1, max / Math.max(img.naturalWidth || img.width, img.naturalHeight || img.height));
  const cv = document.createElement('canvas');
  cv.width = Math.max(1, Math.round((img.naturalWidth || img.width) * k)); cv.height = Math.max(1, Math.round((img.naturalHeight || img.height) * k));
  cv.getContext('2d').drawImage(img, 0, 0, cv.width, cv.height);
  return cv.toDataURL('image/jpeg', q);
}
// Várias de uma vez, até MAX_FOTOS, uma depois da outra
export function lerFotos(arquivos) {
  const arquivo = arquivos.shift();
  if (!arquivo) return;
  if (S.ch.anexos.length >= MAX_FOTOS) { toast(`Até ${MAX_FOTOS} fotos por mensagem.`); return render(); }
  if (!/^image\//.test(arquivo.type)) { toast('Escolha uma foto.'); return lerFotos(arquivos); }
  const url = URL.createObjectURL(arquivo), img = new Image();
  img.onload = () => {
    const grande = encolher(img, 1600, 0.85), mini = encolher(img, 96, 0.7);
    URL.revokeObjectURL(url);
    S.ch.anexos.push({ tipo: 'image/jpeg', b64: grande.split(',')[1], mini, nome: arquivo.name });
    render();
    lerFotos(arquivos);
  };
  img.onerror = () => { URL.revokeObjectURL(url); toast('Não consegui abrir a foto.'); lerFotos(arquivos); };
  img.src = url;
}
// Com a caixa da Conversa à vista e livre, as fotos coladas vão junto da próxima mensagem (como o Escolher fotos); o texto colado vai para a caixa
document.addEventListener('paste', ev => {
  const t = $('#conv-texto');
  if (!t || t.disabled || S.ch.enviando) return;
  const fotos = Array.from((ev.clipboardData && ev.clipboardData.files) || []).filter(f => /^image\//.test(f.type));
  if (!fotos.length) return;
  ev.preventDefault();
  lerFotos(fotos);
});
