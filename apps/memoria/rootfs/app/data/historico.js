// O histórico que os Gráficos
// precisam e os dados não guardam (ele só sabe quando cada folha foi criada e mudada por último).
// - historico_edicoes: a cada dia, as folhas escritas ou mudadas em cada bloco por pessoa ({"bloco|pessoa": n}; cada
//   folha conta uma vez por dia e pessoa) e os blocos marcados no Agora. Fica 400 dias.
// - historico_checks: cada item aberto das caixas de marcar, pela chave (o id da folha e um resumo do texto: o texto
//   não vai), com o dia desde quando está aberto e, quando vira ☑, o dia em que foi feito. Os feitos ficam 400 dias; um
//   item que já estava aberto antes do registro conta da primeira vez em que se vê (a última mudança da folha).
// Os dois no banco (1.146.0; data/tabelas.js), gravados meio segundo depois da última mudança. Um erro ao ler ou gravar só vai para o log:
// o histórico nunca segura nem derruba um pedido. O que não deu para ler nunca é gravado por cima.
import { diaDe, diasEntre, itensDe, chaveItem } from "../services/graficos.js";

export const EDICOES = "historico_edicoes";
export const CHECKS = "historico_checks";
export const GUARDA_DIAS = 400;
const DIA_RE = /^\d{4}-\d{2}-\d{2}$/;
const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const dia = (v) => (typeof v === "string" && DIA_RE.test(v) ? v : "");
const nomeCurto = (pessoa) => String(pessoa || "").replace(/[|\s]+/g, " ").trim().slice(0, 80);

export class Historico {
  /** banco: o shared/banco.js; agora: o relógio (os testes trocam). */
  constructor(banco, log, { agora = () => Date.now() } = {}) {
    this.banco = banco;
    this.log = log;
    this.agora = agora;
    this.timer = null;
    this.sujos = new Set();
    this._vazio();
    this.faltaLer = new Set([EDICOES, CHECKS]);
    banco.aoRefazer.push(() => {
      this.sujos = new Set([EDICOES, CHECKS]);
      this.gravar();
    });
    for (const doc of [EDICOES, CHECKS]) {
      try {
        this._ler(doc);
      } catch (err) {
        log.warn(`Não consegui ler ${doc}: ${err.message}. Tento de novo antes de gravar.`);
      }
    }
  }

  _vazio() {
    const hoje = this._hoje();
    this.ed = { versao: 1, desde: hoje, dias: {}, marcas: {}, vistos: { dia: "", lista: [] } };
    this.ck = { versao: 1, desde: hoje, itens: {} };
  }

  /** O que está no banco entra na memória, uma vez, junto com o que já estiver nela. */
  _ler(doc) {
    if (!this.faltaLer.has(doc)) return;
    const l = this.banco.lerSe(doc);
    const { ed, ck } = this;
    const desde = dia(l.desde) || this._hoje();
    if (doc === EDICOES) {
      const v = obj(l.vistos);
      const lista = Array.isArray(v.lista) ? v.lista.filter((x) => typeof x === "string") : [];
      this.ed = { versao: 1, desde, dias: { ...obj(l.dias), ...ed.dias }, marcas: { ...obj(l.marcas), ...ed.marcas }, vistos: ed.vistos.dia ? ed.vistos : { dia: dia(v.dia), lista } };
    } else this.ck = { versao: 1, desde, itens: { ...ck.itens, ...obj(l.itens) } };
    if (!dia(l.desde)) this.sujos.add(doc);
    this.faltaLer.delete(doc);
  }

  _hoje() {
    return diaDe(this.agora());
  }

  /**
   * Uma folha escrita ou mudada (a tela, a Conversa ou o CorrerIA): page é a folha como ficou; antes, {text, updated} de
   * antes (null: folha nova); pessoa, quem escreveu ("" sem saber).
   */
  escreveu(page, antes, pessoa = "") {
    if (!page || !page.id || !page.block) return;
    const hoje = this._hoje();
    const quem = nomeCurto(pessoa);
    if (String(page.text || "").trim() || (antes && String(antes.text || "").trim())) {
      const v = this.ed.vistos;
      if (v.dia !== hoje) Object.assign(v, { dia: hoje, lista: [] });
      const k = `${page.id}|${quem}`;
      const i = v.lista.indexOf(k);
      if (i >= 0 && i < v.lista.length - 1) {
        // A última escrita fica no fim da lista (o Continuar da Nova folha)
        v.lista.push(...v.lista.splice(i, 1));
        this._sujo(EDICOES);
      }
      if (i < 0) {
        v.lista.push(k);
        const d = (this.ed.dias[hoje] = obj(this.ed.dias[hoje]));
        const chave = `${page.block}|${quem}`;
        d[chave] = (Number(d[chave]) || 0) + 1;
        this._sujo(EDICOES);
      }
    }
    this._checks(page, antes, hoje);
  }

  /** As folhas que a pessoa escreveu hoje (os ids), da última para a primeira. */
  deHoje(pessoa = "") {
    const quem = nomeCurto(pessoa);
    const v = this.ed.vistos;
    if (v.dia !== this._hoje()) return [];
    return v.lista.map((k) => [k.slice(0, k.indexOf("|")), k.slice(k.indexOf("|") + 1)]).filter(([, q]) => q === quem).map(([id]) => id).reverse();
  }

  /** As caixas de marcar da folha: o item novo aberto entra; o que virou ☑ ganha o dia; o que saiu da folha sai. */
  _checks(page, antes, hoje) {
    const itens = this.ck.itens;
    const de = itensDe(antes ? antes.text : "");
    const para = itensDe(page.text);
    const abertosAntes = new Set(de.filter((x) => !x.feito).map((x) => x.texto));
    const abertos = new Set(para.filter((x) => !x.feito).map((x) => x.texto));
    const feitos = new Set(para.filter((x) => x.feito).map((x) => x.texto));
    // o item que já estava aberto antes de haver registro: desde a última mudança da folha
    const visto = antes && Number(antes.updated) > 0 ? diaDe(Number(antes.updated)) : hoje;
    let mudou = false;
    for (const t of abertos) {
      const k = chaveItem(page.id, t);
      const e = itens[k];
      if (!e) itens[k] = { b: page.block, d: abertosAntes.has(t) ? visto : hoje };
      else if (e.f || e.b !== page.block) {
        delete e.f;
        e.b = page.block;
      } else continue;
      mudou = true;
    }
    for (const t of feitos) {
      if (!abertosAntes.has(t)) continue;
      const k = chaveItem(page.id, t);
      const e = itens[k];
      if (e && e.f) continue;
      itens[k] = { b: page.block, d: (e && dia(e.d)) || visto, f: hoje };
      mudou = true;
    }
    for (const t of abertosAntes) {
      if (abertos.has(t) || feitos.has(t)) continue;
      const k = chaveItem(page.id, t);
      if (itens[k] && !itens[k].f) {
        delete itens[k];
        mudou = true;
      }
    }
    if (mudou) this._sujo(CHECKS);
  }

  /** Um bloco usado no Agora (uma caixa marcada só para aquela vez): ele abriu e alguém usou. */
  marcou(blockId) {
    if (!blockId) return;
    const hoje = this._hoje();
    const l = Array.isArray(this.ed.marcas[hoje]) ? this.ed.marcas[hoje] : [];
    if (l.includes(blockId)) return;
    this.ed.marcas[hoje] = [...l, blockId];
    this._sujo(EDICOES);
  }

  /**
   * Ao abrir (e depois de restaurar ou importar): os itens abertos que o registro ainda não tem entram, desde a última
   * mudança da folha; os abertos de folhas ou itens que não existem mais saem.
   */
  semear(data) {
    const itens = this.ck.itens;
    const vivos = new Set();
    let mudou = false;
    for (const p of (data && data.pages) || []) {
      for (const it of itensDe(p.text)) {
        if (it.feito) continue;
        const k = chaveItem(p.id, it.texto);
        vivos.add(k);
        if (!itens[k]) {
          itens[k] = { b: p.block, d: diaDe(Number(p.updated) || Number(p.created) || this.agora()) };
          mudou = true;
        }
      }
    }
    for (const [k, e] of Object.entries(itens)) {
      if (!e || typeof e !== "object" || !dia(e.d) || (!e.f && !vivos.has(k))) {
        delete itens[k];
        mudou = true;
      }
    }
    if (mudou) this._sujo(CHECKS);
  }

  /** Começar do zero: o histórico também recomeça. */
  zerar() {
    this._vazio();
    this.faltaLer.clear();
    this._sujo(EDICOES);
    this._sujo(CHECKS);
  }

  /** O histórico como as contas usam (services/graficos.js histOk): pequeno, sem texto nenhum das folhas. */
  estado() {
    const edicoes = [];
    for (const [d, m] of Object.entries(this.ed.dias)) {
      for (const [k, n] of Object.entries(obj(m))) {
        const i = k.indexOf("|");
        edicoes.push([d, i < 0 ? k : k.slice(0, i), i < 0 ? "" : k.slice(i + 1), Number(n) || 1]);
      }
    }
    edicoes.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
    const marcas = [];
    for (const [d, l] of Object.entries(this.ed.marcas)) for (const b of Array.isArray(l) ? l : []) marcas.push([d, b]);
    const checks = {};
    for (const [k, e] of Object.entries(this.ck.itens)) if (e && dia(e.d)) checks[k] = e.f ? [e.d, e.f] : [e.d];
    return { desde: this.ed.desde < this.ck.desde ? this.ed.desde : this.ck.desde, edicoes, marcas, checks };
  }

  /** Tira o que passou dos 400 dias. */
  _podar() {
    const hoje = this._hoje();
    const velho = (d) => !dia(d) || diasEntre(d, hoje) > GUARDA_DIAS;
    for (const d of Object.keys(this.ed.dias)) if (velho(d)) delete this.ed.dias[d];
    for (const d of Object.keys(this.ed.marcas)) if (velho(d)) delete this.ed.marcas[d];
    for (const [k, e] of Object.entries(this.ck.itens)) if (e && e.f && velho(e.f)) delete this.ck.itens[k];
  }

  _sujo(doc) {
    this.sujos.add(doc);
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.gravar(), 500);
    if (this.timer.unref) this.timer.unref();
  }

  /** Grava o que mudou agora (também ao sair). */
  gravar() {
    clearTimeout(this.timer);
    this.timer = null;
    if (!this.sujos.size) return;
    for (const doc of [...this.sujos]) {
      try {
        this._ler(doc);
        this._podar();
        this.banco.gravar(doc, doc === EDICOES ? this.ed : this.ck);
        this.sujos.delete(doc);
      } catch (err) {
        this.log.warn(`Não consegui gravar ${doc}: ${err.message}`);
      }
    }
  }
}
