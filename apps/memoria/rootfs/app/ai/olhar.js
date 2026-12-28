// A IA escreve em poucas palavras o que há em cada foto das folhas, e o Procurar olha isso também. O que ela escreveu fica na própria folha
// (page.fotos: {id da foto: texto}), então segue a folha no backup, nos Apagados e no Só eu vejo; "" é uma foto que não deu para descrever, ou que a
// pessoa quis sem nada. Uma leitura por foto, uma por vez. As fotos de um bloco Só eu vejo nunca vão à IA (o armazém daqui é o de fora,
// services/privado.js).
import { fotosDe } from "../helpers/links.js";
import { resultOf } from "../shared/usage.js";

const FALHAS = 3; // a foto que a IA não consegue ler: depois disto, fica sem descrição
const JUNTO = 1000; // a foto e a folha gravadas juntas: os dois relógios não batem no milésimo
export const ESPERA_MS = 20000; // a foto posta por engano sai da folha antes de ir à IA
export const CASOS_DA_IA = ["invalid_format", "grande", "no_ai", "no_vision", "gone", "unavailable", "no_media", "ai_off"];

export class Olhar {
  /** store: sem os blocos Só eu vejo; chave: () => {desde, ate} ou null (desligado); ler: async (Buffer) -> o texto; mudou: (folha). */
  constructor({ store, fotos, chave, ler, mudou, log }) {
    Object.assign(this, { store, fotos, chave, ler, mudou, log });
    this.falhas = new Map();
    this.indo = false;
  }

  /** Daqui a pouco, uma passada (outra mudança no meio recomeça a espera). */
  logo(ms = ESPERA_MS) {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.passa(), ms);
    this.timer.unref();
  }

  /** As folhas que têm esta foto sem nada escrito sobre ela. */
  _folhas(id) {
    return this.store.data.pages.filter((p) => !(id in (p.fotos || {})) && fotosDe(p.text).includes(id));
  }

  /** As fotos que faltam: as postas numa folha depois que a chave foi ligada e, com o «Ler as de antes», as que já estavam. A foto que
   *  voltou de um backup é mais nova que a folha dela: fica para o «Ler as de antes». */
  faltam() {
    const k = this.chave();
    const ids = new Set();
    if (!k) return [];
    for (const p of this.store.data.pages) {
      for (const id of fotosDe(p.text)) {
        if (id in (p.fotos || {}) || ids.has(id)) continue;
        const em = this.fotos.quando(id);
        if (em <= (k.ate || 0) || (em && em >= k.desde && p.updated + JUNTO >= em)) ids.add(id);
      }
    }
    return [...ids];
  }

  async passa() {
    if (this.indo) return;
    this.indo = true;
    try {
      let id;
      while ((id = this.faltam()[0]) && (await this._uma(id)));
    } catch (err) {
      this.log.warn(`Fotos das folhas: ${err.message}`);
    } finally {
      this.indo = false;
    }
  }

  /** Uma foto; false: a IA não respondeu, e o resto fica para a próxima passada. */
  async _uma(id) {
    const outra = this.store.data.pages.find((p) => (p.fotos || {})[id] && p.text.includes(id)); // a mesma foto em outra folha
    const d = outra ? null : this.fotos.ler(id);
    let texto = outra ? outra.fotos[id] : "";
    if (d) {
      try {
        texto = await this.ler(d);
      } catch (err) {
        const n = (this.falhas.get(id) || 0) + 1;
        const espera = CASOS_DA_IA.includes(err.code) || resultOf(err) === "cota";
        this.log.warn(`Foto da folha: a IA não descreveu (${err.message})`);
        if (espera || n < FALHAS) {
          if (!espera) this.falhas.set(id, n);
          return false;
        }
      }
    }
    this.falhas.delete(id);
    for (const p of this._folhas(id)) this.mudou(this.store.saveFoto(p.id, id, texto)); // a que ficou Só eu vejo no meio da leitura não está aqui
    return true;
  }
}
