/* Escolher, encolher e mandar fotos. */
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { MAX_PHOTO_COUNT } from "../screens/chat.js";
import { toast } from "../shared/toast.js";
import { $ } from "./icons.js";

// a foto: diminuída para 1600 px em JPEG (o que a IA lê bem), e a miniatura de 96 px para a conversa
export function shrink(img, max, q) {
  const k = Math.min(1, max / Math.max(img.naturalWidth || img.width, img.naturalHeight || img.height));
  const cv = document.createElement('canvas');
  cv.width = Math.max(1, Math.round((img.naturalWidth || img.width) * k)); cv.height = Math.max(1, Math.round((img.naturalHeight || img.height) * k));
  cv.getContext('2d').drawImage(img, 0, 0, cv.width, cv.height);
  return cv.toDataURL('image/jpeg', q);
}
// Várias de uma vez, até MAX_PHOTO_COUNT, uma depois da outra
export function readPhotoList(files) {
  const file = files.shift();
  if (!file) return;
  if (S.ch.anexos.length >= MAX_PHOTO_COUNT) { toast(`Até ${MAX_PHOTO_COUNT} fotos por mensagem.`); return render(); }
  if (!/^image\//.test(file.type)) { toast('Escolha uma foto.'); return readPhotoList(files); }
  const url = URL.createObjectURL(file), img = new Image();
  img.onload = () => {
    const big = shrink(img, 1600, 0.85), mini = shrink(img, 96, 0.7);
    URL.revokeObjectURL(url);
    S.ch.anexos.push({ tipo: 'image/jpeg', b64: big.split(',')[1], mini, nome: file.name });
    render();
    readPhotoList(files);
  };
  img.onerror = () => { URL.revokeObjectURL(url); toast('Não consegui abrir a foto.'); readPhotoList(files); };
  img.src = url;
}
// Com a caixa da Conversa à vista e livre, as fotos coladas vão junto da próxima mensagem (como o Escolher fotos); o texto colado vai para a caixa
document.addEventListener('paste', ev => {
  const t = $('#conv-texto');
  if (!t || t.disabled || S.ch.enviando) return;
  const photos = Array.from((ev.clipboardData && ev.clipboardData.files) || []).filter(f => /^image\//.test(f.type));
  if (!photos.length) return;
  ev.preventDefault();
  readPhotoList(photos);
});
