// Marcar o que foi feito, e o que acompanha uma rotina.
import { payWith } from "../integrations/gerencia.js";
import { gerencia, home, tools } from "../services/wiring.js";
import { isCal } from "../services/calendars.js";
import { NAME } from "../shared/text-sizes.js";

const GERENCIA_CLOSED = "O GerencIA não está liberado para você."; // As contas de lá

/** Marcar o que foi feito: as rotinas, os remédios, as contas e as manutenções. */
export const checkRoutes = {
  async "cronologia/check/set"(id, type, msg) {
    if (typeof msg.key !== "string" || !msg.key) return this.error(id, "invalid_format", "Item inválido");
    // Pular: not done this time (a routine)
    if (msg.skip) return this.result(id, await home.skip(msg.key, this.user.name || ""));
    // frac: Concluir com 25, 50 or 75% (a routine done with only that part, no rest for tomorrow) 1.220.1: the answer says when it was already done
    // today (`ja`): the screen can't say Feito, nor its points 1.222.1: and the key the mark got, when the event was on another day than the screen
    // had
    return this.result(id, await home.check(msg.key, !!msg.done, this.user.name || "", String(msg.kind || ""), String(msg.who || home.personOfUser(this.user.id, this.user.name) || ""), Number(msg.frac) || 0));
  },

  // O Ler agora da Etiqueta de encostar: a próxima que a pessoa encostar; {} quando ninguém encostou em 1 minuto
  ...Object.fromEntries(
    ["cronologia/etiqueta/ler", "cronologia/etiqueta/parar"].map((kind) => [
      kind,
      async function (id, type, msg) {
        if (typeof msg.pedido !== "string" || !/^[a-z0-9]{6,40}$/.test(msg.pedido)) return this.error(id, "invalid_format", "Pedido inválido");
        if (type === "cronologia/etiqueta/parar") return this.result(id, home.etiquetas.para(msg.pedido) || {});
        return this.result(id, await home.etiquetas.ler(msg.pedido, home.personOfUser(this.user.id, this.user.name)));
      },
    ]),
  ),

  // a etiqueta de um item que já existe: na hora, sem o Salvar; "" tira
  "cronologia/etiqueta/guardar"(id, type, msg) {
    const raw = isCal(msg.entity_id) && typeof msg.uid === "string" && home.findRaw(msg.entity_id, msg.uid);
    if (!raw) return this.error(id, "not_found", "Não achei na agenda. Feche e abra de novo.");
    home.etiquetas.guarda(raw, String(msg.etiqueta || ""));
    return this.result(id, {});
  },

  // Os aparelhos da casa que sabem dizer quando terminam, abrem ou desligam; e o de uma rotina, na hora (null tira)
  async "cronologia/aparelho/lista"(id, type, msg) {
    return this.result(id, { aparelhos: await home.aparelhos.lista(msg.palavras === true) });
  },

  // Os estados que um deles já teve, para a pessoa dizer qual quer dizer «terminou»
  async "cronologia/aparelho/estados"(id, type, msg) {
    return this.result(id, { estados: await home.aparelhos.estados(String(msg.sensor || "")) });
  },

  "cronologia/aparelho/guardar"(id, type, msg) {
    const raw = isCal(msg.entity_id) && typeof msg.uid === "string" && home.findRaw(msg.entity_id, msg.uid);
    if (!raw) return this.error(id, "not_found", "Não achei na agenda. Feche e abra de novo.");
    home.aparelhos.guarda(raw, msg.aparelho);
    return this.result(id, {});
  },

  // Feito em parte: 25, 50 or 75% of a routine; the rest goes to the next day
  async "cronologia/check/part"(id, type, msg) {
    if (typeof msg.key !== "string" || !msg.key) return this.error(id, "invalid_format", "Item inválido");
    return this.result(id, await home.part(msg.key, Number(msg.frac), this.user.name || "", String(msg.who || home.personOfUser(this.user.id, this.user.name) || "")));
  },

  // Mais › Rotinas › Selecionar: Alterar (quem, pontos, cômodos) ou Apagar vários de uma vez
  async "cronologia/catalog/bulk"(id, type, msg) {
    const name = home.personOfUser(this.user.id, this.user.name) || this.user.name || "";
    return this.result(id, await tools.lote(String(msg.acao || ""), msg.itens, { nome: name }));
  },

  async "cronologia/maint/done"(id, type, msg) {
    if (!isCal(msg.entity_id) || typeof msg.uid !== "string") return this.error(id, "invalid_format", "Item inválido");
    return this.result(id, await home.maintDone(msg.entity_id, msg.uid, this.user.name || "", String(msg.who || home.personOfUser(this.user.id, this.user.name) || ""), 0, msg.km ?? null));
  },

  async "cronologia/maint/skip"(id, type, msg) {
    if (!isCal(msg.entity_id) || typeof msg.uid !== "string") return this.error(id, "invalid_format", "Item inválido");
    return this.result(id, await home.maintSkip(msg.entity_id, msg.uid, this.user.name || ""));
  },

  async "cronologia/event/tomorrow"(id, type, msg) {
    // Amanhã: this time of a routine or a maintenance goes to tomorrow
    if (!isCal(msg.entity_id) || typeof msg.uid !== "string") return this.error(id, "invalid_format", "Item inválido");
    // para: "hoje" (a late one; Also a future one, and recurrence_id: this time of one the calendar repeats)
    const rid = typeof msg.recurrence_id === "string" && msg.recurrence_id ? msg.recurrence_id.slice(0, 200) : null;
    return this.result(id, await home.toTomorrow(msg.entity_id, msg.uid, msg.para === "hoje", rid));
  },

  async "cronologia/maint/undo"(id, type, msg) {
    if (!isCal(msg.entity_id) || typeof msg.uid !== "string") return this.error(id, "invalid_format", "Item inválido");
    await home.maintUndo(msg.entity_id, msg.uid);
    return this.result(id);
  },

  ...Object.fromEntries(
    ["cronologia/contas/pagar", "cronologia/contas/desfazer"].map((kind) => [
      kind,
      async function (id, type, msg) {
        if (!this.abre("gerencia")) return this.error(id, "gerencia_off", GERENCIA_CLOSED);
        if (typeof msg.conta !== "string" || !msg.conta) return this.error(id, "invalid_format", "Conta inválida");
        if (type.endsWith("desfazer")) return this.result(id, await gerencia.act("desfazer", { id: msg.conta }));
        return this.result(id, await gerencia.act("pagar", payWith(gerencia.state, { id: msg.conta, valor: msg.valor, data: msg.data })));
      },
    ]),
  ),

  async "cronologia/contas/nova"(id, type, msg) {
    if (!this.abre("gerencia")) return this.error(id, "gerencia_off", GERENCIA_CLOSED);
    const c = msg.conta || {};
    const body = { descricao: String(c.descricao || "").slice(0, NAME), valor: Number(c.valor), vencimento: String(c.vencimento || ""), repete: ["nao", "mensal", "anual", "meses"].includes(c.repete) ? c.repete : "nao" };
    // O Outro do Repete: de N em N meses (1 ano são 12), que o GerencIA guarda assim
    if (body.repete === "meses") {
      body.cada = Number(c.cada);
      if (!(Number.isInteger(body.cada) && body.cada >= 2 && body.cada <= 120)) return this.error(id, "invalid_format", "A conta se repete de 2 a 120 meses");
    }
    if (c.categoria) body.categoria = String(c.categoria).slice(0, 60);
    // No último dia do mês ou no último dia útil, só com o GerencIA que diz que sabe
    if (["mensal", "meses"].includes(body.repete) && (gerencia.state.no_mes || []).includes(c.no_mes)) body.no_mes = c.no_mes;
    return this.result(id, await gerencia.act("nova", body));
  },
};
