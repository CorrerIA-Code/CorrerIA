// As ferramentas das fotos: ler uma lista por foto ou arquivo, e pôr, ver e tirar as fotos de uma tarefa.
import { correriaFiles, inArchive } from "../shared/ai-attachments.js";
import { MAX_PHOTOS } from "../data/store.js";
import { toIsoDay } from "../shared/dates.js";
import { ToolError, err } from "./tool-values.js";

/** As fotos que o CorrerIA mandou (anexos, todas; ou só o anexo): [{jpg}] ou [{erro}] de cada uma, até 6. */
export function photosOf(attachment, attachments) {
  const has = (x) => !!x && typeof x === "object" && typeof x.b64 === "string" && !!x.b64;
  const itemList = (Array.isArray(attachments) && attachments.length ? attachments : [attachment]).filter(has).slice(0, 6);
  return itemList.map((x) => {
    const b64 = x.b64.replace(/^data:[^,]*,/, "");
    const jpg = Buffer.from(b64, "base64");
    if (jpg.length < 100 || jpg[0] !== 0xff || jpg[1] !== 0xd8) return { erro: "A foto precisa ser JPEG. Peça para a pessoa mandar como foto, não como arquivo." };
    if (jpg.length > 4 * 1024 * 1024) return { erro: "A foto é grande demais (até 4 MB). Peça uma foto menor." };
    return { jpg };
  });
}

export const PhotoTools = (Base) => class extends Base {
  /** Os nomes dos anexos de uma tarefa (o tipo, o tamanho e a data); o conteúdo, nunca. */
  async anexos(a) {
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    const files = this.c.store.photosFor(list.id, item.summary);
    const info = (f) => (this.c.anexoInfo ? this.c.anexoInfo(f) : {});
    const kb = (n) => (n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);
    return {
      tarefa: item.summary,
      lista: list.name,
      anexos: files.map((f, k) => {
        const x = info(f);
        const kind = x.tipo || f.split(".").pop().toUpperCase();
        return { numero: k + 1, nome: x.nome || (kind === "PDF" ? `PDF ${k + 1}` : `Foto ${k + 1}`), tipo: kind, tamanho: x.tam ? kb(x.tam) : "", em: x.em ? toIsoDay(x.em) : "" };
      }),
    };
  }

  async removePhotos(a) {
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    const cur = this.c.store.photosFor(list.id, item.summary);
    if (!cur.length) throw err(`${item.summary} não tem fotos.`);
    let stays;
    if (a.todas === true) stays = [];
    else {
      const whichOnes = Array.isArray(a.quais) ? [...new Set(a.quais.map((n) => Math.round(Number(n))))] : [];
      if (!whichOnes.length) throw err(`Diga quais (os números, de 1 a ${cur.length}) ou todas true.`);
      const outside = whichOnes.find((n) => !(n >= 1 && n <= cur.length));
      if (outside !== undefined) throw err(`${item.summary} tem ${cur.length === 1 ? "1 foto" : `${cur.length} fotos`}: a ${outside} não existe.`);
      stays = cur.filter((_, k) => !whichOnes.includes(k + 1));
    }
    this.c.setPhotos(list.id, item.summary, stays);
    this.c.changed();
    const removed = cur.length - stays.length;
    return `${removed === 1 ? "1 foto tirada" : `${removed} fotos tiradas`} de ${item.summary} (${list.name})${stays.length ? `; ${stays.length === 1 ? "fica 1" : `ficam ${stays.length}`}` : ""}.`;
  }

  /** The photo the person sent in the conversation goes to a task: {tipo, nome, b64 (a data URL or plain)}. */
  /** What the AI of this app reads in the file the person sent (the same reading of Fotos e mensagens). */
  async readFile(a, attachment, attachments = null) {
    // All the photos and PDFs of the message (anexos), read together
    const { files, total } = correriaFiles(attachment, attachments);
    if (!total) throw new ToolError("Falta o arquivo: peça para a pessoa mandar a foto ou o PDF na conversa e tente de novo.");
    if (!files.length) throw new ToolError("O ResolvIA lê foto (JPG, PNG ou WebP) ou PDF. Diga isso à pessoa.");
    if (!this.c.ler) throw new ToolError("A leitura por IA não está disponível no ResolvIA.");
    const lists = (await this.lists()).filter((l) => !l.hidden && !l.unavailable);
    let out;
    try {
      out = await this.c.ler({ text: typeof a.dica === "string" ? a.dica.slice(0, 500) : "", images: files, lists: lists.map((l) => ({ id: l.id, name: l.name })) });
    } catch (err) {
      throw new ToolError(`O ResolvIA não conseguiu ler o arquivo: ${err.message} Diga isso à pessoa, sem inventar o que há nele.`);
    }
    const items = (out && out.items) || [];
    if (!items.length) return "A IA do ResolvIA leu o arquivo e não achou nenhuma tarefa nem item nele. Diga isso à pessoa e pergunte o que ela quer fazer.";
    const nameOf = (id) => (lists.find((l) => l.id === id) || {}).name;
    const lines = items.map((t, i) => {
      const itemList = nameOf(out.lists && out.lists[i]);
      return `- ${t}${itemList ? ` (lista sugerida: ${itemList})` : ""}`;
    });
    return `${inArchive(files.length)} (lido pela IA do ResolvIA${out.provider ? `, ${out.provider}` : ""}) ${items.length === 1 ? "há 1 item" : `há ${items.length} itens`}:\n${lines.join("\n")}\nNada foi criado. Mostre à pessoa e crie com resolvia_criar_tarefa os que ela quiser.`;
  }

  async attachPhoto(a, attachment, attachments = null) {
    const photos = photosOf(attachment, attachments);
    if (!photos.length) throw new ToolError("Falta a foto: peça para a pessoa mandar a foto na conversa e tente de novo.");
    const good = photos.filter((f) => !f.erro);
    if (!good.length) throw new ToolError(photos[0].erro);
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    const cur = this.c.store.photosFor(list.id, item.summary);
    if (cur.length >= MAX_PHOTOS) throw new ToolError(`A tarefa já tem ${MAX_PHOTOS} fotos, o máximo. Tire uma pela tela do ResolvIA antes.`);
    return this.storePhotos(list, item.summary, photos);
  }

  /** As fotos da conversa numa tarefa (até MAX_PHOTOS por tarefa); devolve a frase do que ficou. */
  storePhotos(list, summary, photos) {
    const st = this.c.store;
    const cur = st.photosFor(list.id, summary);
    const good = photos.filter((f) => !f.erro);
    const theyFit = good.slice(0, Math.max(0, MAX_PHOTOS - cur.length));
    const files = theyFit.map((f) => this.c.addPhoto(f.jpg));
    if (files.length) {
      st.setPhotos(list.id, summary, [...cur, ...files]);
      this.c.changed();
    }
    const n = cur.length + files.length;
    const parts = [];
    if (files.length) parts.push(`${files.length === 1 ? "Foto guardada" : `${files.length} fotos guardadas`} em ${summary} (${list.name}): agora ${n === 1 ? "tem 1 foto" : `tem ${n} fotos`}.`);
    else if (good.length) parts.push(`Nenhuma foto coube em ${summary}: a tarefa já tem ${MAX_PHOTOS}, o máximo.`);
    if (good.length > theyFit.length && files.length) parts.push(`${good.length - theyFit.length} não ${good.length - theyFit.length === 1 ? "coube" : "couberam"} (até ${MAX_PHOTOS} por tarefa).`);
    const bad = photos.filter((f) => f.erro);
    if (bad.length) parts.push(`${bad.length === 1 ? "Uma foto ficou de fora" : `${bad.length} fotos ficaram de fora`}: ${bad[0].erro}`);
    return parts.join(" ");
  }
};
