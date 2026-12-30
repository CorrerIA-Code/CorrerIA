// As ferramentas dos documentos da família: ver e guardar.
import { ymdOf } from "../services/kinds.js";
import { brDate } from "../services/vaccine-rules.js";
import { findDoc, withName, ofTrip, validDay, inOrder, cleanDocs, MAX_DOCS, docName, newIdFor, situation as situacaoDoc, saidKind, kindsOf } from "../services/document-rules.js";
import { error, json, row } from "./tool-values.js";

export const DocumentTools = (Base) => class extends Base {
  _linkedDocuments() {
    const d = this.store.data.app.documentos;
    if (!d || !d.on) throw error("Os Documentos que vencem estão desligados no CronologIA (ligue com cronologia_mudar_opcoes, documentos true).");
  }

  /** Os documentos de cada um e a validade; a foto só dizemos na tela. */
  async _documentos(a, ctx, now) {
    this._linkedDocuments();
    const app = this.store.data.app;
    const people = app.people || {};
    const today = ymdOf(now);
    const names = row(a.pessoa, 40) ? [this._fromHome(a.pessoa)] : this._pessoas(true);
    const journey = ofTrip(Object.fromEntries(names.map((n) => [n, people[n]])), this.voos ? this.voos.estado(now).voos : [], app.away && app.away.to, today);
    return json({
      pessoas: names.map((name) => ({
        nome: name,
        documentos: inOrder((people[name] || {}).docs).map((d) => ({ id: d.id, documento: docName(d), ...(d.vence ? { vence: d.vence } : {}), situacao: situacaoDoc(d, today).texto })),
      })),
      ...(journey.length ? { na_viagem: journey.map((x) => `${docName(x.d)} de ${x.quem} ${x.texto}`) } : {}),
    });
  }

  async _guardar_documento(a) {
    this._linkedDocuments();
    const name = this._fromHome(a.pessoa);
    const people = JSON.parse(JSON.stringify(this.store.data.app.people || {}));
    const p = people[name] || {};
    const docs = p.docs || [];
    const t = saidKind(a.documento);
    const was = a.novo === true ? null : findDoc(docs, t && t !== "outro" ? t : row(a.documento, 60));
    const writes = (l) => {
      people[name] = { ...p, docs: l };
      this.setApp({ people });
    };
    if (a.apagar === true) {
      if (!was) throw error(`Não achei ${row(a.documento, 60) || "o documento"} entre os de ${name}. Veja com cronologia_documentos.`);
      writes(docs.filter((d) => d.id !== was.id));
      return `${name}: ${docName(was)} apagado.`;
    }
    const due = a.vence === undefined ? was && was.vence : a.vence === "nao_vence" ? "" : row(a.vence);
    if (due !== "" && !validDay(due)) throw error("vence: a validade em AAAA-MM-DD, ou nao_vence.");
    // sem um tipo conhecido, é um «outro» com esse nome
    const kind = was ? was.t : t || "outro";
    if (!kindsOf(!!p.pet).includes(kind)) throw error(`Num pet: ${kindsOf(true).join(", ")}.`);
    if (!was && docs.length >= MAX_DOCS) throw error(`Até ${MAX_DOCS} documentos por pessoa.`);
    const called = row(a.nome, 60) || (was ? was.nome : !t ? row(a.documento, 60) : "");
    const [d] = cleanDocs([{ id: was ? was.id : newIdFor(), t: kind, ...(withName(kind) && called ? { nome: called } : {}), vence: due }]);
    if (!d) throw error("Num outro documento, diga o nome.");
    writes(was ? docs.map((x) => (x.id === was.id ? d : x)) : [...docs, d]);
    return `${name}: ${docName(d)}, ${d.vence ? `vence em ${brDate(d.vence)}` : "não vence"}.`;
  }
};
