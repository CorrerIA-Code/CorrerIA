// A IA escreve em poucas palavras o que há em cada foto das folhas, e o Procurar olha isso também. O que ela escreveu fica na própria folha
// (page.fotos: {id da foto: texto}), então segue a folha no backup, nos Apagados e no Só eu vejo; "" é uma foto que não deu para descrever, ou que a
// pessoa quis sem nada. Uma leitura por foto, uma por vez. As fotos de um bloco Só eu vejo nunca vão à IA (o armazém daqui é o de fora,
// services/private.js).
import { photosOf } from "../helpers/links.js";
import { resultOf } from "../shared/usage.js";

const FAILURES = 3; // a foto que a IA não consegue ler: depois disto, fica sem descrição
const TOGETHER_MS = 1000; // a foto e a folha gravadas juntas: os dois relógios não batem no milésimo
export const WAIT_MS = 20000; // a foto posta por engano sai da folha antes de ir à IA
export const AI_CASES = ["invalid_format", "grande", "no_ai", "no_vision", "gone", "unavailable", "no_media", "ai_off"];

export class PhotoReader {
  /** store: sem os blocos Só eu vejo; chave: () => {desde, ate} ou null (desligado); ler: async (Buffer) -> o texto; mudou: (folha). */
  constructor({ store, fotos: photos, chave: key, ler: read, mudou: changed, log }) {
    Object.assign(this, { store, fotos: photos, chave: key, ler: read, mudou: changed, log });
    this.falhas = new Map();
    this.indo = false;
  }

  /** Daqui a pouco, uma passada (outra mudança no meio recomeça a espera). */
  logo(ms = WAIT_MS) {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.passes(), ms);
    this.timer.unref();
  }

  /** As folhas que têm esta foto sem nada escrito sobre ela. */
  _folhas(id) {
    return this.store.data.pages.filter((p) => !(id in (p.fotos || {})) && photosOf(p.text).includes(id));
  }

  /** As fotos que faltam: as postas numa folha depois que a chave foi ligada e, com o «Ler as de antes», as que já estavam. A foto que
   *  voltou de um backup é mais nova que a folha dela: fica para o «Ler as de antes». */
  faltam() {
    const k = this.chave();
    const ids = new Set();
    if (!k) return [];
    for (const p of this.store.data.pages) {
      for (const id of photosOf(p.text)) {
        if (id in (p.fotos || {}) || ids.has(id)) continue;
        const at = this.fotos.quando(id);
        if (at <= (k.ate || 0) || (at && at >= k.desde && p.updated + TOGETHER_MS >= at)) ids.add(id);
      }
    }
    return [...ids];
  }

  async passes() {
    if (this.indo) return;
    this.indo = true;
    try {
      let id;
      while ((id = this.faltam()[0]) && (await this._aSingle(id)));
    } catch (err) {
      this.log.warn(`Fotos das folhas: ${err.message}`);
    } finally {
      this.indo = false;
    }
  }

  /** Uma foto; false: a IA não respondeu, e o resto fica para a próxima passada. */
  async _aSingle(id) {
    const another = this.store.data.pages.find((p) => (p.fotos || {})[id] && p.text.includes(id)); // a mesma foto em outra folha
    const d = another ? null : this.fotos.ler(id);
    let text = another ? another.fotos[id] : "";
    if (d) {
      try {
        text = await this.ler(d);
      } catch (err) {
        const n = (this.falhas.get(id) || 0) + 1;
        const waits = AI_CASES.includes(err.code) || resultOf(err) === "cota";
        this.log.warn(`Foto da folha: a IA não descreveu (${err.message})`);
        if (waits || n < FAILURES) {
          if (!waits) this.falhas.set(id, n);
          return false;
        }
      }
    }
    this.falhas.delete(id);
    for (const p of this._folhas(id)) this.mudou(this.store.saveFoto(p.id, id, text)); // a que ficou Só eu vejo no meio da leitura não está aqui
    return true;
  }
}
