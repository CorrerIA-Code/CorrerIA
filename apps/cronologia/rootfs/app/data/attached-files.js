// Os Anexos das contas (boleto, fatura e o comprovante do Paguei), das manutenções (nota, laudo, garantia e manual) e dos remédios (receita e bula).
// Os itens são eventos dos calendários do Home Assistant, sem um lugar daqui para cada um: os arquivos ficam em /data/anexos/<hash da
// série>/<id>.<ext> (o nome no disco nunca tem texto de quem mandou) e o índice em /data/anexos/indice.json. Só deste app (o shared/ai-attachments.js, igual
// nos apps, é o das fotos que vão para a IA, e fica como está).
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

export const MAX_BYTES = 15 * 1024 * 1024;
export const MAX_PER_ITEM = 6;
export const ORPHAN_DAYS = 30;
// o que cada tipo guarda (o rótulo de cada arquivo); nos outros (rotina, tarefa, compromisso), nada
export const LABELS = {
  conta: { boleto: "Boleto", fatura: "Fatura", comprovante: "Comprovante" },
  manutencao: { nota: "Nota", laudo: "Laudo", garantia: "Garantia", manual: "Manual" },
  remedio: { receita: "Receita", bula: "Bula" },
  documento: {}, // A foto de um documento da pessoa («documento|<id>»): fora da IA, do Notebook e dos outros apps
};
const EXT = { "application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp" };
const KEY_RE = /^(calendar\.[a-z0-9_]+\|[^|\n]{1,300}|documento\|d[a-z0-9]{4,12})$/;
const ID_RE = /^[a-f0-9]{12}$/;
const HASH_RE = /^[a-f0-9]{16}$/;
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;
const DAY = 86400000;

const error = (code, msg) => Object.assign(new Error(msg), { code });

/** O tipo pelos primeiros bytes (nunca pelo nome): PDF, JPEG, PNG ou WebP; o resto, null. */
export function fileKind(buf) {
  if (!Buffer.isBuffer(buf) || buf.length < 12) return null;
  if (buf.subarray(0, 5).toString("latin1") === "%PDF-") return "application/pdf";
  if (buf[0] === 0xff && buf[1] === 0xd8 && buf[2] === 0xff) return "image/jpeg";
  if (buf.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]))) return "image/png";
  if (buf.subarray(0, 4).toString("latin1") === "RIFF" && buf.subarray(8, 12).toString("latin1") === "WEBP") return "image/webp";
  return null;
}

/** A pasta de uma série (o calendário e o uid): 16 letras do sha1, nada do nome. */
export const hashOf = (key) => crypto.createHash("sha1").update(String(key)).digest("hex").slice(0, 16);

/** O nome para mostrar (sem pasta, sem controle, até 120); vazio vira «arquivo». */
export function cleanName(name, mime) {
  const base = String(name || "").split(/[\\/]/).pop().replace(/[\u0000-\u001f\u007f"<>|*?:]/g, "").trim().slice(0, 120);
  return base || `arquivo.${EXT[mime] || "bin"}`;
}

export class Files {
  /** dir: /data/anexos. */
  constructor({ dir, log = { info() {}, warn() {} } }) {
    this.dir = dir;
    this.log = log;
    this.arq = path.join(dir, "indice.json");
    this.novos = `${dir}.novos`; // os de um backup, até entrarem no lugar dos de agora
    if (!fs.existsSync(dir)) this.entrar(); // o app parou no meio da troca
  }

  ler() {
    const newItem = { versao: 1, itens: {} };
    let text = "";
    try {
      text = fs.readFileSync(this.arq, "utf8");
    } catch (err) {
      if (err.code === "ENOENT") return newItem; // sem índice ainda
      throw err; // está lá e não deu para ler: a faxina não pode achar que não há anexos
    }
    try {
      const c = JSON.parse(text);
      if (c && typeof c === "object" && c.itens && typeof c.itens === "object") return c;
    } catch {
      /* cortado no meio da gravação */
    }
    // o índice que não abre sai do lugar, guardado ao lado, e a faxina o refaz pelas pastas (antes, ela apagava todas)
    const bad = `${this.arq}.ilegivel-${Date.now()}`;
    fs.renameSync(this.arq, bad);
    this.log.warn(`Anexos: o índice não abre e ficou guardado em ${path.basename(bad)}. Os arquivos continuam lá.`);
    return newItem;
  }

  /** Os arquivos de uma pasta sem índice, pelos nomes e pelos bytes (o nome que cada um tinha se perdeu com o índice). */
  _ofFolder(h) {
    const out = [];
    for (const f of fs.readdirSync(path.join(this.dir, h))) {
      const id = f.split(".")[0];
      const full = path.join(this.dir, h, f);
      const mime = ID_RE.test(id) ? fileKind(fs.readFileSync(full)) : null;
      if (!mime) continue;
      const st = fs.statSync(full);
      out.push({ id, arquivo: f, nome: cleanName("", mime), mime, tamanho: st.size, em: st.mtime.toISOString() });
    }
    return out;
  }

  gravar(c) {
    fs.mkdirSync(this.dir, { recursive: true });
    const tmp = `${this.arq}.${process.pid}.tmp`;
    fs.writeFileSync(tmp, JSON.stringify(c), { mode: 0o600 });
    fs.renameSync(tmp, this.arq);
  }

  /** Os arquivos de uma série, do mais novo para o mais antigo (sem o caminho no disco). */
  lista(key) {
    const it = this.ler().itens[hashOf(key)];
    return it ? [...it.arquivos].sort((a, b) => b.em.localeCompare(a.em)).map((a) => ({ ...a, hash: hashOf(key) })) : [];
  }

  /** Quantos arquivos cada série tem ({chave: n}), para a ferramenta e as contagens. */
  contagens() {
    return Object.fromEntries(Object.values(this.ler().itens).map((it) => [it.chave, it.arquivos.length]));
  }

  /**
   * Guarda um arquivo: tipo pelos bytes, até 15 MB, até 6 por série, só nos tipos com anexos. dia: o dia da vez de onde
   * veio (o comprovante do Paguei de 10/12); titulo: o nome do item (para a faxina seguir o evento recriado).
   */
  adicionar(key, { tipo: kind, rotulo: label = "", dia: day = "", nome: name = "", titulo: title = "", buf }) {
    if (!KEY_RE.test(String(key || ""))) throw error("invalid_format", "Item inválido.");
    if (!LABELS[kind]) throw error("invalid_format", "Esse tipo não tem anexos (só contas, manutenções e remédios).");
    if (label && !LABELS[kind][label]) throw error("invalid_format", `Rótulo inválido: ${Object.keys(LABELS[kind]).join(", ")}.`);
    if (day && !DAY_RE.test(day)) throw error("invalid_format", "Dia inválido.");
    if (!Buffer.isBuffer(buf) || !buf.length) throw error("invalid_format", "Arquivo vazio.");
    if (buf.length > MAX_BYTES) throw error("too_big", "Arquivo grande demais: até 15 MB.");
    const mime = fileKind(buf);
    if (!mime) throw error("invalid_format", "Só PDF, JPG, PNG ou WebP.");
    const c = this.ler();
    const h = hashOf(key);
    const it = c.itens[h] || { chave: key, tipo: kind, arquivos: [] };
    if (it.arquivos.length >= MAX_PER_ITEM) throw error("limit", `Até ${MAX_PER_ITEM} anexos por item: apague um antes.`);
    const id = crypto.randomBytes(6).toString("hex");
    const file = `${id}.${EXT[mime]}`;
    fs.mkdirSync(path.join(this.dir, h), { recursive: true });
    fs.writeFileSync(path.join(this.dir, h, file), buf, { mode: 0o600 });
    const a = { id, arquivo: file, nome: cleanName(name, mime), mime, tamanho: buf.length, em: new Date().toISOString(), ...(label ? { rotulo: label } : {}), ...(day ? { dia: day } : {}) };
    it.arquivos.push(a);
    it.tipo = kind;
    if (title) it.titulo = String(title).slice(0, 200);
    if (day && !(it.ultimo_dia > day)) it.ultimo_dia = day;
    delete it.sumiu_em;
    c.itens[h] = it;
    this.gravar(c);
    return { ...a, hash: h };
  }

  /** {a, it, buf}: um arquivo pelo hash da série e o id. */
  abrir(hash, id) {
    if (!HASH_RE.test(String(hash)) || !ID_RE.test(String(id))) throw error("not_found", "Anexo não encontrado.");
    const it = this.ler().itens[hash];
    const a = it && it.arquivos.find((x) => x.id === id);
    if (!a) throw error("not_found", "Anexo não encontrado.");
    let buf;
    try {
      buf = fs.readFileSync(path.join(this.dir, hash, a.arquivo));
    } catch {
      throw error("not_found", "O arquivo desse anexo sumiu.");
    }
    return { a, it, buf };
  }

  apagar(hash, id) {
    const { a } = this.abrir(hash, id);
    const c = this.ler();
    const it = c.itens[hash];
    it.arquivos = it.arquivos.filter((x) => x.id !== id);
    fs.rmSync(path.join(this.dir, hash, a.arquivo), { force: true });
    if (!it.arquivos.length) {
      delete c.itens[hash];
      fs.rmSync(path.join(this.dir, hash), { recursive: true, force: true });
    }
    this.gravar(c);
    return a;
  }

  /**
   * Os arquivos de uma série vão para outra (o item trocou de uid, ou de calendário). fica: só um dia dela virou outro evento, e ele leva uma cópia.
   * Vão todos, mesmo que passem do limite, e o que já foi numa vez que parou no meio não atrapalha. Devolve quantos.
   */
  mover(src, to, stays = false) {
    if (!KEY_RE.test(String(to || "")) || src === to) return 0;
    const c = this.ler();
    const hd = hashOf(src);
    const it = c.itens[hd];
    if (!it) return 0;
    const n = this._enterAll(c, it, path.join(this.dir, hd), to, stays);
    if (!stays) delete c.itens[hd];
    this.gravar(c);
    if (!stays) fs.rmSync(path.join(this.dir, hd), { recursive: true, force: true });
    return n;
  }

  /** Os arquivos da linha it do índice, que estão na pasta dita, entram na série para (fica: uma cópia deles). Devolve quantos. */
  _enterAll(c, it, folder, to, stays = false) {
    const hp = hashOf(to);
    const target = c.itens[hp] || { chave: to, tipo: it.tipo, arquivos: [] };
    const gap = it.arquivos.filter((a) => !target.arquivos.some((x) => x.id === a.id));
    fs.mkdirSync(path.join(this.dir, hp), { recursive: true });
    for (const a of gap) {
      const [fromHere, la] = [path.join(folder, a.arquivo), path.join(this.dir, hp, a.arquivo)];
      if (fs.existsSync(fromHere)) (stays ? fs.copyFileSync : fs.renameSync)(fromHere, la);
    }
    target.arquivos.push(...gap);
    for (const k of ["titulo", "ultimo_dia"]) if (it[k] && !target[k]) target[k] = it[k];
    delete target.sumiu_em;
    c.itens[hp] = target;
    return gap.length;
  }

  /** 1.231.0 (data/deleted.js): a série apagada (toda): os arquivos dela esperam na pasta dita. Devolve a linha do índice, ou null. */
  tirarPara(key, folder) {
    const c = this.ler();
    const h = hashOf(key);
    const it = c.itens[h];
    if (!it) return null;
    fs.mkdirSync(path.dirname(folder), { recursive: true });
    fs.renameSync(path.join(this.dir, h), folder);
    delete c.itens[h];
    this.gravar(c);
    return it;
  }

  /** E voltam, na série para. */
  porDe(folder, it, to) {
    if (!KEY_RE.test(String(to || ""))) return 0;
    const c = this.ler();
    const n = this._enterAll(c, it, folder, to);
    this.gravar(c);
    fs.rmSync(folder, { recursive: true, force: true });
    return n;
  }

  /** A série apagada (toda): os arquivos dela vão junto. Devolve quantos. */
  deleteItem(key) {
    const c = this.ler();
    const h = hashOf(key);
    const it = c.itens[h];
    if (!it) return 0;
    delete c.itens[h];
    fs.rmSync(path.join(this.dir, h), { recursive: true, force: true });
    this.gravar(c);
    return it.arquivos.length;
  }

  /**
   * A faxina (como o sweepPhotos do ResolvIA): a série que sumiu do calendário (apagada fora daqui) por mais de 30 dias
   * leva os arquivos. vistas: {chave: {dia (o último em que ela aparece), tipo, titulo}}, das séries dos calendários
   * lidos; lidos(cal): o calendário foi lido (sem ele, nada se sabe); desde: o dia mais antigo que os calendários trazem
   * (a que só tinha dias antes dele envelheceu, não sumiu: fica). A que sumiu e tem no mesmo calendário uma série nova
   * do mesmo tipo e nome, sem anexos, vai para ela (o Google não muda um evento: o Feito de uma manutenção apaga e cria
   * outro). Devolve quantas séries saíram.
   */
  varrer({ vistas: sights = {}, lidos: readSet = () => false, desde: since = "", now = Date.now() } = {}) {
    const c = this.ler();
    let changed = false;
    let hasLeft = 0;
    // as pastas sem índice: a de uma série que está no calendário volta para o índice (ele estragou, ou a gravação caiu no
    // meio); as outras são lixo, menos quando o índice já estragou uma vez: aí ninguém sabe de quem são, e ficam
    const folders = fs.existsSync(this.dir) ? fs.readdirSync(this.dir) : [];
    const broke = folders.some((f) => f.startsWith("indice.json.ilegivel-"));
    const byHash = new Map(Object.keys(sights).map((k) => [hashOf(k), k]));
    for (const d of folders) {
      if (!HASH_RE.test(d) || c.itens[d]) continue;
      const key = byHash.get(d);
      const files = key ? this._ofFolder(d) : [];
      if (files.length) {
        c.itens[d] = { chave: key, tipo: sights[key].tipo, titulo: sights[key].titulo, arquivos: files };
        changed = true;
      } else if (!broke) fs.rmSync(path.join(this.dir, d), { recursive: true, force: true });
    }
    const fold = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
    const withAttachments = new Set(Object.values(c.itens).map((it) => it.chave));
    for (const [h, it] of Object.entries(c.itens)) {
      const v = sights[it.chave];
      if (v) {
        if (it.ultimo_dia !== v.dia || it.sumiu_em || (v.titulo && it.titulo !== v.titulo)) changed = true;
        it.ultimo_dia = v.dia;
        if (v.titulo) it.titulo = v.titulo;
        delete it.sumiu_em;
        continue;
      }
      const cal = it.chave.split("|")[0];
      if (!readSet(cal) || (it.ultimo_dia && since && it.ultimo_dia < since)) continue;
      const newOne = it.titulo && Object.entries(sights).find(([k, x]) => k.split("|")[0] === cal && !withAttachments.has(k) && x.tipo === it.tipo && fold(x.titulo) === fold(it.titulo));
      if (newOne) {
        const hp = hashOf(newOne[0]);
        fs.rmSync(path.join(this.dir, hp), { recursive: true, force: true }); // uma pasta sem índice (lixo)
        fs.renameSync(path.join(this.dir, h), path.join(this.dir, hp));
        c.itens[hp] = { ...it, chave: newOne[0], ultimo_dia: newOne[1].dia };
        delete c.itens[hp].sumiu_em;
        delete c.itens[h];
        withAttachments.add(newOne[0]);
        changed = true;
        this.log.info(`Anexos: «${it.titulo}» seguiu o evento recriado`);
        continue;
      }
      if (!it.sumiu_em) {
        it.sumiu_em = new Date(now).toISOString();
        changed = true;
      } else if (now - Date.parse(it.sumiu_em) > ORPHAN_DAYS * DAY) {
        delete c.itens[h];
        fs.rmSync(path.join(this.dir, h), { recursive: true, force: true });
        changed = true;
        hasLeft++;
      }
    }
    if (changed) this.gravar(c);
    if (hasLeft) this.log.info(`Anexos: ${hasLeft} ${hasLeft === 1 ? "item apagado fora do CronologIA saiu" : "itens apagados fora do CronologIA saíram"}`);
    return hasLeft;
  }

  /** As fotos de um documento apagado saem um dia depois (até lá, o Desfazer traz o documento com elas). ids: os que existem. */
  scanDocuments(ids, now = Date.now()) {
    const c = this.ler();
    let changed = false;
    for (const [h, it] of Object.entries(c.itens)) {
      if (it.tipo !== "documento") continue;
      const exists = ids.has(it.chave.split("|")[1]);
      if (exists && !it.sumiu_em) continue;
      if (exists) delete it.sumiu_em;
      else if (!it.sumiu_em) it.sumiu_em = new Date(now).toISOString();
      else if (now - Date.parse(it.sumiu_em) > DAY) {
        delete c.itens[h];
        fs.rmSync(path.join(this.dir, h), { recursive: true, force: true });
      } else continue;
      changed = true;
    }
    if (changed) this.gravar(c);
  }

  /** Para o .zip do backup: anexos/indice.json e anexos/<hash>/<arquivo>. */
  toZip() {
    const c = this.ler();
    const files = [];
    for (const [h, it] of Object.entries(c.itens)) {
      for (const a of it.arquivos) {
        try {
          files.push({ name: `anexos/${h}/${a.arquivo}`, data: fs.readFileSync(path.join(this.dir, h, a.arquivo)) });
        } catch {
          /* o arquivo sumiu: fica de fora */
        }
      }
    }
    return Object.keys(c.itens).length ? [{ name: "anexos/indice.json", data: JSON.stringify(c) }, ...files] : [];
  }

  /**
   * A cópia de antes do Restaurar, do Importar e do Começar do zero (data/store.js) leva os anexos: são os mesmos arquivos do disco (um link; onde
   * não dá, uma cópia), e saem quando ela sai de Versões anteriores. Nada aqui grava por cima de um arquivo.
   */
  copiarPara(folder) {
    const c = this.ler();
    if (!Object.keys(c.itens).length) return;
    for (const [h, it] of Object.entries(c.itens)) {
      fs.mkdirSync(path.join(folder, h), { recursive: true });
      for (const { arquivo: file } of it.arquivos) {
        const [fromHere, la] = [this.dir, folder].map((d) => path.join(d, h, file));
        if (fs.existsSync(la) || !fs.existsSync(fromHere)) continue;
        try {
          fs.linkSync(fromHere, la);
        } catch {
          fs.copyFileSync(fromHere, la);
        }
      }
    }
    fs.writeFileSync(path.join(folder, "indice.json"), JSON.stringify(c), { mode: 0o600 });
  }

  /**
   * Os anexos de um backup, ou da cópia de antes, conferidos e gravados ao lado dos de agora, até o entrar. ler(nome): os bytes de
   * «indice.json» e de «<hash>/<arquivo>», ou nada. Sem o índice (um backup de antes da 1.193.0), os de agora ficam. Só entram os
   * arquivos do índice, com o tipo conferido pelos bytes.
   */
  preparar(read) {
    this.release();
    let c;
    try {
      c = JSON.parse(read("indice.json").toString("utf8"));
    } catch {
      return;
    }
    if (!c || !c.itens || typeof c.itens !== "object") return;
    try {
      this._prep(c, read);
    } catch (err) {
      this.release();
      this.log.warn(`Anexos: não consegui gravar os do backup: ${err.message}`);
      throw error("no_space", "Não consegui guardar os anexos do backup. Confira se há espaço livre e tente de novo.");
    }
  }

  /** Os que o preparar deixou prontos no lugar dos de agora. Devolve quantos. */
  entrar() {
    if (!fs.existsSync(path.join(this.novos, "indice.json"))) return 0;
    fs.rmSync(this.dir, { recursive: true, force: true });
    fs.renameSync(this.novos, this.dir);
    return Object.values(this.contagens()).reduce((a, b) => a + b, 0);
  }

  release() {
    fs.rmSync(this.novos, { recursive: true, force: true });
  }

  _prep(c, read) {
    const newItem = { versao: 1, itens: {} };
    fs.mkdirSync(this.novos, { recursive: true });
    for (const [h, it] of Object.entries(c.itens)) {
      if (!HASH_RE.test(h) || !it || !KEY_RE.test(String(it.chave || "")) || hashOf(it.chave) !== h || !LABELS[it.tipo] || !Array.isArray(it.arquivos)) continue;
      const files = [];
      for (const a of it.arquivos) {
        if (!a || !ID_RE.test(String(a.id)) || a.arquivo !== `${a.id}.${EXT[a.mime]}`) continue;
        const buf = read(`${h}/${a.arquivo}`);
        if (!buf || buf.length > MAX_BYTES || fileKind(buf) !== a.mime) continue;
        fs.mkdirSync(path.join(this.novos, h), { recursive: true });
        fs.writeFileSync(path.join(this.novos, h, a.arquivo), buf, { mode: 0o600 });
        files.push({ id: a.id, arquivo: a.arquivo, nome: cleanName(a.nome, a.mime), mime: a.mime, tamanho: buf.length, em: String(a.em || new Date().toISOString()), ...(a.rotulo && LABELS[it.tipo][a.rotulo] ? { rotulo: a.rotulo } : {}), ...(DAY_RE.test(a.dia || "") ? { dia: a.dia } : {}) });
      }
      // (o nome e o último dia: sem eles, a faxina tomaria por apagado o item que só envelheceu)
      if (files.length) newItem.itens[h] = { chave: it.chave, tipo: it.tipo, arquivos: files, ...(it.titulo ? { titulo: String(it.titulo).slice(0, 200) } : {}), ...(DAY_RE.test(it.ultimo_dia || "") ? { ultimo_dia: it.ultimo_dia } : {}) };
    }
    fs.writeFileSync(path.join(this.novos, "indice.json"), JSON.stringify(newItem), { mode: 0o600 });
  }
}

// ------------------------------------------------------------------ Mandar ao Gemini Notebook (o CorrerIA manda)

/** O estado.json do CorrerIA (share/correria/notebook): {conectado, ultimo}; sem ele, desconectado. */
export function notebookStatus(shareDir) {
  try {
    const e = JSON.parse(fs.readFileSync(path.join(shareDir, "correria", "notebook", "estado.json"), "utf8"));
    return { conectado: e && e.conectado === true, ultimo: e && e.ultimo && typeof e.ultimo === "object" ? e.ultimo : {} };
  } catch {
    return { conectado: false, ultimo: {} };
  }
}

/** O slug de um anexo na pasta de entrada (o mesmo do estado.json: «cronologia/<slug>»). */
export const slugOf = (hash, id) => `${hash}-${id}`;

/** Deixa o arquivo na pasta de entrada daqui (share/cronologia/notebook/entrada), com o <slug>.json; o CorrerIA manda. */
export function leaveOnNotebook(shareDir, { hash, a, buf, titulo: title, agora: now = new Date() }) {
  const dir = path.join(shareDir, "cronologia", "notebook", "entrada");
  fs.mkdirSync(dir, { recursive: true });
  const slug = slugOf(hash, a.id);
  const ext = EXT[a.mime];
  fs.writeFileSync(path.join(dir, `${slug}.${ext}.tmp`), buf);
  fs.renameSync(path.join(dir, `${slug}.${ext}.tmp`), path.join(dir, `${slug}.${ext}`));
  fs.writeFileSync(path.join(dir, `${slug}.json`), JSON.stringify({ titulo: String(title || a.nome).slice(0, 200), app: "cronologia", pedido_em: now.toISOString() }));
  return slug;
}
