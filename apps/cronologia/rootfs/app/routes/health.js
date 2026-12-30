// Os remédios, o estoque, as medidas, a diarista, os carros, os voos e os avisos.
import { medKey, cleanMedCtx } from "../ai/medicine-info.js";
import { foldText } from "../services/kinds.js";
import { numberOf, HAS_MAX } from "../services/medicine-stock.js";
import { store, ai } from "../services/context.js";
import { purchases, home, flights } from "../services/wiring.js";
import { rememberFor } from "../services/alerts.js";

/** Os avisos no celular e os lembretes. */
export const alertRoutes = {
  // the tests go to a person (on the phones tied to them in Home Assistant), never to a device picked here
  // Lembrar alguém, na ficha: {key, para: "person.x"}
  async "cronologia/lembrar"(id, type, msg) {
    if (typeof msg.key !== "string" || !msg.key) return this.error(id, "invalid_format", "Item inválido");
    return this.result(id, await rememberFor(msg.key, String(msg.para || ""), home.personOfUser(this.user.id, this.user.name)));
  },

  async "cronologia/lembrar/people"(id) {
    await home.loadPeople();
    return this.result(id, [...home.persons.values()].map((p) => ({ id: p.id, name: p.name, phone: home.phonesOfPerson(p).length > 0, me: !!p.user_id && p.user_id === this.user.id })).sort((a, b) => a.name.localeCompare(b.name, "pt-BR")));
  },

  async "cronologia/score/remind_test"(id) {
    await home.testScoreReminder(home.personOfUser(this.user.id, this.user.name));
    return this.result(id);
  },

  async "cronologia/notify/test"(id, type, msg) {
    return this.result(id, await home.testAlert(String(msg.person || "")));
  },
};

/** Os remédios, o estoque, as medidas, a diarista e os carros. */
export const healthRoutes = {
  // Informações médicas dos remédios (pela IA, guardadas por nome e quem toma)
  "cronologia/med_info/list"(id) {
    return this.result(id, { items: store.allMedInfo() });
  },

  async "cronologia/med_info/fetch"(id, type, msg) {
    if (store.data.app.ai_off) return this.error(id, "ai_off", "A IA está desligada em Mais › Configurações › Integrações");
    const who = typeof msg.quem === "string" ? msg.quem.trim() : "";
    const people = store.data.app.people || {};
    const pk = who ? Object.keys(people).find((n) => foldText(n) === foldText(who)) : null;
    const pInfo = pk ? people[pk] : null;
    const ctx = cleanMedCtx({
      nome: msg.nome,
      quem: who,
      dose: msg.dose,
      horarios: msg.horarios,
      frequencia: msg.frequencia,
      perfil: msg.perfil || (pInfo && pInfo.perfil) || "",
      pet: msg.pet !== undefined ? !!msg.pet : !!(pInfo && pInfo.pet),
      observacoes: msg.observacoes,
    });
    const got = await ai.medInfo(ctx);
    const key = medKey(ctx.nome, ctx.quem);
    const saved = { ...got.info, nome: ctx.nome, quem: ctx.quem, perfil: ctx.perfil, em: new Date().toISOString() };
    if (msg.salvar !== false) store.setMedInfo(key, saved);
    return this.result(id, { key, info: saved, provider: got.provider });
  },

  "cronologia/med_info/save"(id, type, msg) {
    const name = typeof msg.nome === "string" ? msg.nome.trim() : "";
    const who = typeof msg.quem === "string" ? msg.quem.trim() : "";
    const key = typeof msg.key === "string" && msg.key ? msg.key : medKey(name, who);
    const saved = store.setMedInfo(key, { ...(msg.info || {}), nome: name || (msg.info && msg.info.nome) || "", quem: who || (msg.info && msg.info.quem) || "", em: new Date().toISOString() });
    return this.result(id, { key, info: saved });
  },

  "cronologia/med_info/delete"(id, type, msg) {
    const key = typeof msg.key === "string" && msg.key ? msg.key : medKey(msg.nome || "", msg.quem || "");
    return this.result(id, { ok: store.deleteMedInfo(key), key });
  },

  // «Quanto resta do remédio»: o que há em casa (sem tem, para de contar), o Comprei mais e a lista do EconomIA
  "cronologia/estoque/save"(id, type, msg) {
    const [name, who] = [msg.nome, msg.quem].map((x) => (typeof x === "string" ? x.trim() : ""));
    const empty = msg.tem == null || msg.tem === "";
    const e = store.setStock(medKey(name, who), empty ? null : { nome: name, quem: who, tem: msg.tem, sai: msg.sai });
    home.changed();
    return this.result(id, { tem: e ? e.tem : null });
  },

  "cronologia/estoque/soma"(id, type, msg) {
    // n menor que zero: o Desfazer do Comprei mais
    const n = numberOf(Math.abs(Number(msg.n)), HAS_MAX, 0.01);
    if (n == null) return this.error(id, "invalid_format", "Escreva quantos você comprou, só o número.");
    const key = medKey(msg.nome || "", msg.quem || "");
    if (!store.allStock()[key]) return this.error(id, "not_found", "Esse remédio não está sendo contado. Preencha Tenho em casa.");
    if (msg.n < 0) store.takeStock(key, n);
    else store.sumStock(key, n);
    home.changed();
    return this.result(id, { tem: store.allStock()[key].tem });
  },

  // A guia do eSocial do mês, paga (ou o Desfazer)
  "cronologia/diarista/guia"(id, type, msg) {
    home.diarista.guidePaid(String(msg.mes || ""), msg.paga !== false);
    return this.result(id);
  },

  // Os carros e as leituras do painel (services/cars.js)
  async "cronologia/carros/salva"(id, type, msg) {
    return this.result(id, { carro: await home.carros.salva(msg.carro || {}) });
  },

  "cronologia/carros/apaga"(id, type, msg) {
    return this.result(id, { carro: home.carros.apaga(String(msg.carro || "")) });
  },

  "cronologia/carros/volta"(id, type, msg) {
    return this.result(id, { carro: home.carros.volta(String(msg.carro || "")) });
  },

  async "cronologia/carros/anota"(id, type, msg) {
    return this.result(id, await home.carros.notesDown(String(msg.carro || ""), { km: msg.km, em: msg.em }));
  },

  async "cronologia/carros/tira"(id, type, msg) {
    return this.result(id, { leitura: await home.carros.tira(String(msg.carro || ""), String(msg.em || "")) });
  },

  async "cronologia/carros/sensores"(id) {
    return this.result(id, { sensores: await home.carros.sensores() });
  },

  // Peso, pressão e temperatura de uma pessoa ou de um pet (services/measures.js)
  "cronologia/medidas/lista"(id, type, msg) {
    return this.result(id, { medidas: home.medidas.de(String(msg.quem || "")) });
  },

  // Os sensores da casa que servem para as medidas ou para o sono, com a sugestão para cada pessoa
  async "cronologia/sensores/lista"(id, type, msg) {
    if (!["medidas", "sono"].includes(msg.grupo)) return this.error(id, "invalid_format", "Grupo inválido");
    return this.result(id, await home.medidas.sensoresPara(msg.grupo));
  },

  "cronologia/medidas/anota"(id, type, msg) {
    const { t, v, w, em: at, id: which } = (msg.medida && typeof msg.medida === "object" && msg.medida) || {};
    return this.result(id, { medida: home.medidas.notesDown(String(msg.quem || ""), { t, v, w, em: at, id: which }) });
  },

  "cronologia/medidas/apaga"(id, type, msg) {
    return this.result(id, { medida: home.medidas.apaga(String(msg.quem || ""), String(msg.medida || "")) });
  },

  async "cronologia/estoque/lista"(id, type, msg) {
    const name = typeof msg.nome === "string" ? msg.nome.trim().slice(0, 120) : "";
    if (!((home.index && home.index.estoque) || []).some((e) => foldText(e.nome) === foldText(name))) return this.error(id, "not_found", "Esse remédio não está sendo contado. Preencha Tenho em casa.");
    return this.result(id, await purchases.muda(name, msg.por !== false, msg.desfazer === true));
  },
};

/** Os voos. */
export const flightRoutes = {
  "cronologia/voos/estado"(id) {
    return this.result(id, flights.estado());
  },

  "cronologia/voos/chave"(id, type, msg) {
    return this.result(id, flights.saveKey(msg.key));
  },

  async "cronologia/voos/testar"(id) {
    return this.result(id, await flights.testar());
  },

  async "cronologia/voos/adicionar"(id, type, msg) {
    const v = flights.adicionar({ codigo: msg.codigo, data: msg.data, nota: msg.nota });
    if (flights.chave() && flights._activeInDialog(v)) await flights.refreshFlight(v.id, { forcar: true }).catch(() => {});
    return this.result(id, flights.estado());
  },

  "cronologia/voos/remover"(id, type, msg) {
    flights.remover(msg.voo_id || msg.codigo);
    return this.result(id, flights.estado());
  },

  async "cronologia/voos/atualizar"(id, type, msg) {
    if (msg.voo_id) await flights.refreshFlight(String(msg.voo_id), { forcar: true });
    else await flights.refreshAll({ forcar: true });
    return this.result(id, flights.estado());
  },
};
