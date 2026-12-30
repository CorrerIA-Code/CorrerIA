/* O arquivo do Importar vai em partes: o Home Assistant corta o pedido de mais de 16 MB. Uma parte que falha pela conexão vai de novo. */
import { api, askFor } from "../core/state.js";

const TRIES = 4;
const pause = ms => new Promise(done => setTimeout(done, ms));

/** progress(enviado, total), em bytes. */
export async function importFile(file, progress) {
  const { id, parte: size } = await api.post('dados/importar/comecar', { tamanho: file.size });
  try {
    for (let from = 0, failed = 0; from < file.size;) {
      progress(from, file.size);
      try {
        const r = await askFor(`dados/importar/parte?id=${id}&de=${from}`, { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file.slice(from, from + size) });
        from = r.recebido;
        failed = 0;
      } catch (err) {
        if (!err.semRede || ++failed >= TRIES) throw err;
        await pause(1500 * failed);
      }
    }
    progress(file.size, file.size);
  } catch (err) {
    api.post('dados/importar/desistir', { id }).catch(() => {}); // sem conexão, sai sozinho em um dia
    throw err;
  }
  return api.post('dados/importar/fim', { id, tamanho: file.size });
}
