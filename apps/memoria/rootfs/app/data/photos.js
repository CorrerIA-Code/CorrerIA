// As fotos das folhas, um JPEG por arquivo em /data/fotos. No texto da folha fica só a marca «[Foto ab12cd3h]» (helpers/links.js), no lugar em que a
// foto aparece; a tela reduz cada uma antes de mandar. A letra do fim diz a forma (h deitada, v em pé, q quadrada): a folha guarda o espaço da foto
// antes de ela chegar.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { photosOf, PHOTO_ID } from "../helpers/links.js";

export const MAX_PHOTO = 6 * 1024 * 1024; // a tela manda uns 500 KB
const WAITING = 86400000; // uma foto que nenhuma folha usa sai um dia depois de chegar (o Desfazer, uma folha ainda sem salvar)
const FILE_PATH = /^([a-z0-9]{8})\.jpg$/;

/** {w, h, cores} de um JPEG, pelo cabeçalho; null no que não é um JPEG que a tela e o PDF abrem. */
export function jpegSize(d) {
  if (!Buffer.isBuffer(d) || d.length < 24 || d[0] !== 0xff || d[1] !== 0xd8) return null;
  let p = 2;
  while (p + 9 < d.length && d[p] === 0xff) {
    const m = d[p + 1];
    if (m >= 0xc0 && m <= 0xc2) {
      const [h, w, colors] = [d.readUInt16BE(p + 5), d.readUInt16BE(p + 7), d[p + 9]];
      return w && h && (colors === 1 || colors === 3) ? { w, h, cores: colors } : null;
    }
    p += m === 0xff ? 1 : 2 + d.readUInt16BE(p + 2);
  }
  return null;
}

const shapeOf = ({ w, h }) => (w > h * 1.12 ? "h" : h > w * 1.12 ? "v" : "q");

export class Photos {
  /** dir: a pasta das fotos; agora: o relógio (os testes trocam). */
  constructor(dir, log, { agora: now = () => Date.now() } = {}) {
    this.dir = dir;
    this.log = log;
    this.agora = now;
  }

  caminho(id) {
    return path.join(this.dir, `${id}.jpg`);
  }

  /** Guarda uma foto (os bytes de um JPEG) e devolve o id dela. */
  guardar(d) {
    const t = jpegSize(d);
    if (!t) throw Object.assign(new Error("O MemorIA não abre esse arquivo como foto. Escolha uma foto JPG ou PNG."), { code: "invalid_format" });
    fs.mkdirSync(this.dir, { recursive: true });
    let id;
    do id = `${crypto.randomBytes(4).toString("hex").slice(0, 7)}${shapeOf(t)}`;
    while (fs.existsSync(this.caminho(id)));
    this._writes(id, d);
    return id;
  }

  _writes(id, d) {
    const tmp = `${this.caminho(id)}.tmp`;
    try {
      fs.writeFileSync(tmp, d, { mode: 0o600 });
      fs.renameSync(tmp, this.caminho(id));
    } catch (err) {
      fs.rmSync(tmp, { force: true });
      throw err;
    }
  }

  /** Os bytes da foto; null: não está mais guardada. */
  ler(id) {
    try {
      return PHOTO_ID.test(id) ? fs.readFileSync(this.caminho(id)) : null;
    } catch {
      return null;
    }
  }

  /** Quando a foto chegou a este app; 0: não está mais guardada. */
  quando(id) {
    const st = PHOTO_ID.test(id) && fs.statSync(this.caminho(id), { throwIfNoEntry: false });
    return st ? Math.floor(st.mtimeMs) : 0; // no milésimo inteiro, como o Date.now da folha
  }

  /** Para o PDF: {w, h, cores, data}, ou null. */
  toPdf(id) {
    const data = this.ler(id);
    const t = jpegSize(data);
    return t && { ...t, data };
  }

  /** As fotos das folhas da casa, para o .zip (shared/zip.js): cada uma só é lida na vez dela. */
  doZip(data) {
    const out = [];
    for (const id of new Set(data.pages.flatMap((p) => photosOf(p.text)))) {
      const st = fs.statSync(this.caminho(id), { throwIfNoEntry: false });
      if (st) out.push({ name: `fotos/${id}.jpg`, path: this.caminho(id), size: st.size });
    }
    return out;
  }

  /** As que vieram num .zip (parseImport): cada uma volta para a pasta, sem trocar as que já estão nela. */
  bring(photos = []) {
    for (const { id, ler: read } of photos) {
      if (fs.existsSync(this.caminho(id))) continue;
      const d = read();
      if (!jpegSize(d)) continue;
      fs.mkdirSync(this.dir, { recursive: true });
      this._writes(id, d);
    }
  }

  /** Tira da pasta as que nenhum destes textos usa (as folhas, os apagados, as versões), se já têm um dia. */
  limpa(texts) {
    try {
      const names = fs.existsSync(this.dir) ? fs.readdirSync(this.dir) : [];
      if (!names.length) return;
      const used = new Set(texts().flatMap(photosOf));
      for (const name of names) {
        const m = FILE_PATH.exec(name);
        if ((m && used.has(m[1])) || this.agora() - fs.statSync(path.join(this.dir, name)).mtimeMs < WAITING) continue;
        fs.rmSync(path.join(this.dir, name), { force: true });
      }
    } catch (err) {
      this.log.warn(`Fotos: ${err.message}`);
    }
  }
}
