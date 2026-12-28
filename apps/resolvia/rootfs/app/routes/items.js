// Os itens das listas e as repetições.
import { log } from "../shared/http.js";
import { pedidos, ha, appDueIds, appDescIds, itemWatchers, buscarFeriados, historico } from "../services/context.js";
import { itemsWithDue, appSend, recurring, isTodo } from "../services/lists.js";
import { pessoaDoUsuario } from "../services/snapshots.js";
import { publishPresence } from "../integrations/presence.js";

const SERVICES = new Set(["add_item", "update_item", "remove_item", "remove_completed_items"]);

/** Os itens das listas e as repetições. */
export const itemRoutes = {
  "resolvia/recurring/clear"(id) {
    const n = recurring.clearAll();
    log.info(`Repetições apagadas: ${n}`);
    publishPresence();
    return this.result(id, { removed: n });
  },

  "resolvia/recurring/set"(id, type, msg) {
    const rule = recurring.setRule({ entity_id: msg.entity_id, uid: msg.uid, summary: msg.summary, days: msg.days, tipo: msg.tipo, dias: msg.dias, dia: msg.dia, mes: msg.mes, cada: msg.cada, desde: msg.desde, uteis: msg.uteis });
    if (msg.uteis === true) buscarFeriados(); // A primeira em dia útil traz os feriados da BrasilAPI
    return this.result(id, rule);
  },

  async "todo/item/subscribe"(id, type, msg) {
    if (!isTodo(msg.entity_id)) return this.recusar(id, "invalid_format", "not a to-do entity");
    const entity = msg.entity_id;
    const w = { session: this, id, entity };
    const sub = ha.subscribe(
      { type: "todo/item/subscribe", entity_id: entity },
      (ev) => this.event(id, ev && (appDueIds.has(entity) || appDescIds.has(entity)) ? { ...ev, items: itemsWithDue(entity, ev.items) } : ev),
      () => {
        this.subs.delete(id);
        itemWatchers.delete(w);
      },
    );
    itemWatchers.add(w);
    this.subs.set(id, {
      ready: sub.ready,
      unsubscribe: () => {
        itemWatchers.delete(w);
        sub.unsubscribe();
      },
    });
    await sub.ready;
    return this.result(id);
  },

  async "todo/item/list"(id, type, msg) {
    if (!isTodo(msg.entity_id)) return this.recusar(id, "invalid_format", "not a to-do entity");
    return this.result(id, await appSend({ type, entity_id: msg.entity_id }));
  },

  async "todo/item/move"(id, type, msg) {
    if (!isTodo(msg.entity_id)) return this.recusar(id, "invalid_format", "not a to-do entity");
    const out = { type, entity_id: msg.entity_id, uid: String(msg.uid) };
    if (msg.previous_uid) out.previous_uid = String(msg.previous_uid);
    return this.result(id, await ha.send(out));
  },

  async call_service(id, type, msg) {
    const target = msg.target || {};
    const ids = [].concat(target.entity_id || []);
    if (msg.domain !== "todo" || !SERVICES.has(msg.service) || !ids.length || !ids.every(isTodo)) {
      return this.recusar(id, "unauthorized", "only to-do lists");
    }
    // Quem concluiu pela tela do app (o usuário do Home Assistant que abriu o painel), para o Concluídas por pessoa
    const sd = msg.service_data || {};
    if (msg.service === "update_item" && sd.status === "completed" && sd.item && this.user.id) {
      const quem = pessoaDoUsuario(this.user.id) || String(this.user.name || "").slice(0, 40);
      for (const e of ids) historico.quem(e, String(sd.item), quem);
    }
    const vai = () =>
      appSend({
        type,
        domain: "todo",
        service: msg.service,
        service_data: msg.service_data || {},
        target: { entity_id: ids },
        ...(msg.fica === true ? { fica: true } : {}), // It only changes lists: not in Apagados
      });
    // The same new item sent again (the first answer was lost on the way) goes in once
    return this.result(id, await (msg.service === "add_item" ? pedidos.faz(msg.pedido, vai) : vai()));
  },
};
