// A tela aberta (o WebSocket): quem é, o que pode pedir e as rotas de cada pedido.
import { pedidoDaTela } from "../shared/ha.js";
import { VERSION } from "../helpers/version.js";
import { ler as lerNovidades } from "../shared/release-notes.js";
import { avisoPara, escondido, historicoPara, vistos } from "../services/private.js";
import { panelOf } from "../integrations/shared-now.js";
import { SessionBase } from "../shared/session.js";
import { store, historico, ha, ai, compras, comprasOn, watchers, usuarioDe, soQuemAdministra, dizer } from "../services/context.js";
import { correria, gravacoes, gravarTela, inventaria, broadcast } from "../services/wiring.js";
import { notebookTela, mandarAoNotebook } from "../integrations/notebook-screen.js";
import { dadosDaTela } from "../integrations/inventory-screen.js";
import { peopleCache, quemEscreve, peopleFor, daPessoa } from "../services/people.js";
import { aiRoutes } from "./ai.js";
import { pageRoutes, blockRoutes } from "./pages.js";
import { dataRoutes } from "./data.js";

const NOVIDADES = lerNovidades(); // o CHANGELOG.md não muda com o app aberto
/**
 * What only who administers Home Assistant does (shared/admin-only.js), with the Importar of handleImport. A child or a guest with a user there
 * opened the app and erased it all.
 */
const SO_QUEM_ADMINISTRA = { "memoria/versions/restore": "restaurar", "memoria/backups/restore": "restaurar", "memoria/data/erase": "zerar" };

export class Session extends SessionBase {
  constructor(ws, headers) {
    super(ws, { id: usuarioDe(headers), name: headers["x-remote-user-display-name"] || headers["x-remote-user-name"] || "" }, [ha, store.arquivo]);
    this.vigias = [watchers];
  }
  pedido(fn) {
    return pedidoDaTela(fn);
  }
  falhou(id, type, err) {
    this.error(id, err.code || "failed", dizer(err), err.page ? { page: err.page } : null);
  }
  /** Grava uma folha e avisa as telas; `quem` só quando o texto mudou: a última folha que a pessoa escreveu. */
  salvaFolha(id, pageId, fn) {
    const quem = quemEscreve(this.user);
    const { updated, block: bloco } = store.page(pageId) || {};
    const page = store.comAutor(quem, fn);
    this.result(id, page);
    broadcast({ kind: "page", page, ...(page.updated === updated ? {} : { quem }) }, { bloco });
    // A folha com o Wi-Fi da visita que mudou de bloco: quem passou a ver a folha recebe o Wi-Fi dela também
    if (page.block !== bloco && store.data.wifi[page.id]) broadcast({ kind: "wifi", id: page.id, wifi: store.data.wifi[page.id] });
  }
  /** Só eu vejo: a tela manda ligado ou desligado, e o servidor põe o login dela; o bloco é sempre de quem ligou. */
  soMeu(bloco, atual) {
    if (!bloco || typeof bloco !== "object") return bloco;
    const { so, ...b } = bloco;
    if (so === true && !this.user.id) throw Object.assign(new Error("Para usar o Só eu vejo, abra o MemorIA pelo Home Assistant, com o seu login."), { code: "invalid_format" });
    if (so !== undefined) b.so = so === true ? this.user.id : "";
    const meu = b.so !== undefined ? b.so : atual && atual.so;
    if (!meu || !peopleCache.list) return b;
    const eu = peopleCache.list.find((p) => p.user_id === this.user.id);
    return { ...b, owner: eu ? eu.name : "" };
  }
  /** O id de uma gravação desta pessoa (a de outra não existe para ela). */
  gravacao(id) {
    const g = gravacoes.lista().find((x) => x.id === id && x.uid === this.user.id);
    if (!g) throw Object.assign(new Error("Esta gravação não existe mais."), { code: "gone" });
    return g.id;
  }

  get rotas() {
    return ROTAS;
  }
  async recusa(type, msg) {
    const nao = Object.hasOwn(SO_QUEM_ADMINISTRA, type) && (await soQuemAdministra(this.user.id, SO_QUEM_ADMINISTRA[type]));
    if (nao) return nao;
    // O bloco Só eu vejo de outra pessoa não existe para este login, nem com o id dele na mão
    const alvos = [msg.page_id, msg.block_id, msg.item_id, (msg.page || {}).id, (msg.page || {}).block, (msg.block || {}).id];
    return alvos.some((x) => escondido(store, x, this.user.id)) ? { code: "invalid_format", message: "Esse bloco não existe mais." } : null;
  }
}

/** Abrir a tela e acompanhar o que muda. */
export const sessionRoutes = {
  ping(id) {
    return this.send({ id, type: "pong" });
  },

  // O Sobre › Novidades da versão, o que o CHANGELOG.md diz
  "memoria/novidades"(id) {
    return this.result(id, { versoes: NOVIDADES });
  },

  async "memoria/bootstrap"(id) {
    const uid = this.user.id;
    // A última leitura do InventarIA falhou: pergunta de novo agora (o que chegar vai para as telas abertas)
    if (inventaria.state.erro) inventaria.refresh().catch(() => {});
    const [aiStatus, who] = await Promise.all([ai.status().catch((err) => ({ ready: false, images: false, entities: [], reason: err.message })), peopleFor(this.user)]);
    // atalho: Opções › Atalho no celular, the path of the panel (null outside Home Assistant)
    return this.result(id, { version: VERSION, atalho: panelOf(), user: { name: this.user.name, person: who.person, login: !!uid }, people: who.people, pessoas: who.pessoas, ai: aiStatus, data: dadosDaTela(vistos(store.data, uid)), escritas: historico.deHoje(quemEscreve(this.user)).slice(0, 10), correria: { ultimo: correria.last }, rooms: inventaria.state, notebook: notebookTela(), compras: comprasOn(), gravar: daPessoa(avisoPara(gravarTela(), store.data, uid), uid) });
  },

  // Integrações › InventarIA: os cômodos e os equipamentos lidos (refresh: lê de novo agora)
  "memoria/rooms/get"(id) {
    return this.result(id, inventaria.state);
  },

  async "memoria/rooms/refresh"(id) {
    return this.result(id, await inventaria.refresh());
  },

  // De quem é (the block's sheet): the people of the house, fresh, and the person of this login
  async "memoria/people"(id) {
    return this.result(id, await peopleFor(this.user, true));
  },

  "memoria/subscribe"(id) {
    const w = { session: this, id };
    watchers.add(w);
    return this.result(id);
  },

  unsubscribe_events(id, type, msg) {
    for (const w of [...watchers]) if (w.session === this && w.id === msg.subscription) watchers.delete(w);
    return this.result(id);
  },

  // Marcar no Agora: the ticked lines of a sheet for one time of it (the text doesn't change)
  // 1.104.0, Gráficos: o histórico (data/history.js), para as contas da tela (services/chart-data.js)
  "memoria/historico"(id) {
    const uid = this.user.id;
    return this.result(id, historicoPara(historico.estado(), store.data, uid));
  },
};

/** Os outros apps da casa: o NotebookLM pelo CorrerIA e a lista de compras do EconomIA. */
export const linkRoutes = {
  // O Gemini Notebook (o status de cada bloco) e o «Mandar ao Gemini Notebook» do Ajustes do bloco
  "memoria/notebook"(id) {
    return this.result(id, notebookTela());
  },

  "memoria/notebook/mandar"(id, type, msg) {
    const block = store.block(String(msg.block_id || ""));
    if (!block) throw Object.assign(new Error("bloco não existe"), { code: "invalid_format" });
    const r = mandarAoNotebook(block);
    this.result(id, r.evento.notebook);
    return broadcast(r.evento);
  },

  // O ⋯ da folha › Pôr na lista de compras: o que o EconomIA sabe de cada nome, o Pôr e o Desfazer dele
  async "memoria/compras/saber"(id, type, msg) {
    return this.result(id, await compras.saber(msg.nomes));
  },

  async "memoria/compras/por"(id, type, msg) {
    return this.result(id, await compras.por(msg.nomes));
  },

  async "memoria/compras/tirar"(id, type, msg) {
    return this.result(id, await compras.tirar(msg.nomes));
  },
};

export const ROTAS = { ...sessionRoutes, ...aiRoutes, ...pageRoutes, ...blockRoutes, ...dataRoutes, ...linkRoutes };
