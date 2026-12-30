// As ferramentas dos carros: ver, anotar os quilômetros e a manutenção de tantos em tantos quilômetros.
import { foldText } from "../services/kinds.js";
import { findCar, EVERY_KM_MAX, EVERY_KM_MIN, withReading, kmOnDay, kmText, readKm } from "../services/car-rules.js";
import { error, ymd, startOfDay, addDays, json, row, parseDay } from "./tool-values.js";

export const CarTools = (Base) => class extends Base {
  _enabledCars() {
    const c = this.home.carros;
    if (!c.ligado()) throw error("O carro pelos quilômetros está desligado no CronologIA (ligue com cronologia_mudar_opcoes, carro_pelos_quilometros true).");
    return c;
  }

  _carSaid(name) {
    const { todos: allItems } = this._enabledCars();
    const spoken = row(name, 40);
    const c = spoken ? allItems.find((x) => x.id === spoken) || findCar(allItems, spoken) : allItems.length === 1 ? allItems[0] : null;
    if (!c) throw error(allItems.length ? `Qual carro? Os da casa: ${allItems.map((x) => x.nome).join(", ")}.` : "Nenhum carro cadastrado: anote os quilômetros com novo true e o nome dele.");
    return c;
  }

  /** O a_cada_km, o carro e o km_ultima_vez de uma manutenção: {km, carro, kmFeita}, ou {} sem eles. dia: o da última vez. */
  _kmRequest(a, was, day) {
    const km = "a_cada_km" in a ? Number(a.a_cada_km) : was.km || 0;
    if (!km) {
      if ("carro" in a || "km_ultima_vez" in a) throw error("carro e km_ultima_vez vão com o a_cada_km.");
      return {};
    }
    if (!Number.isInteger(km) || km < EVERY_KM_MIN || km > EVERY_KM_MAX) throw error(`a_cada_km: de ${EVERY_KM_MIN} a ${EVERY_KM_MAX}.`);
    const c = this._carSaid("carro" in a ? a.carro : was.carro);
    const kmDone = "km_ultima_vez" in a ? readKm(a.km_ultima_vez) : was.kmFeita ?? kmOnDay(c, day);
    if (kmDone === null) throw error(`Quantos quilômetros o ${c.nome} tinha na última vez? Mande km_ultima_vez.`);
    return { km, carro: c.nome, kmFeita: kmDone };
  }

  /** Os carros, as leituras e as manutenções de cada um (services/cars.js). */
  async _carros(a, ctx, now) {
    const { todos: allItems } = this._enabledCars();
    const l = row(a.carro, 40) ? [this._carSaid(a.carro)] : allItems;
    const ix = this.home.carros.publicItem((this.home.index && this.home.index.maint) || []);
    const today = ymd(now);
    return json({
      carros: l.map((c) => {
        const p = ix.find((x) => x.nome === c.nome);
        const now = kmOnDay(c, today);
        return {
          nome: c.nome,
          ...(p.km === null ? { quilometros: null } : { quilometros: p.km, lidos_em: p.em, hoje_cerca_de: now }),
          anda_por_mes: p.por_mes,
          ...(c.sensor ? { le_sozinho: true } : {}),
          manutencoes: p.manutencoes.map((m) => ({ nome: m.nome, proxima: m.data, a_cada: m.cada.replace("\u00a0", " "), ...(m.limite_km === null ? {} : { ate_km: m.limite_km, faltam_km: m.limite_km - now }), vence_pelos: m.por === "km" ? "quilômetros" : "dias" })),
        };
      }),
    });
  }

  async _anotar_quilometros(a, ctx, now) {
    const cars = this._enabledCars();
    const today = startOfDay(now);
    const at = ymd(a.dia ? parseDay(a.dia, today, "dia", { limite: today, desde: addDays(today, -3650) }) : today);
    const dm2 = (s) => s.split("-").reverse().join("/");
    try {
      if (a.novo === true) {
        if (!row(a.carro, 40)) throw new Error("Diga o nome do carro novo.");
        if (a.km == null) throw new Error("Diga os quilômetros do painel do carro novo.");
        withReading({ leituras: [] }, { em: ymd(today), km: a.km }, ymd(today));
        const c = await cars.salva({ nome: row(a.carro, 40), km: a.km }, +now);
        return `${c.nome}: carro novo, com ${kmText(a.km)}.`;
      }
      // O carro vendido (o Vendeu? do InventarIA) sai da lista com as leituras, e volta por 30 dias
      if (a.voltar_carro === true) {
        const gone = cars.gone(+now);
        const spoken = row(a.carro, 40);
        const l = [(s) => !spoken || s.id === spoken, (s) => foldText(s.nome) === foldText(spoken), (s) => findCar([s], spoken)].map((ok) => gone.filter(ok)).find((x) => x.length) || [];
        if (!l.length) throw new Error(`${spoken ? `Não achei ${spoken} entre os carros` : "Nenhum carro"} que ${spoken ? "saíram" : "saiu"} da lista nos últimos 30 dias. Cadastre de novo com novo true.`);
        if (l.length > 1) throw new Error(`Qual deles volta? ${l.map((s) => `${s.nome}, que saiu em ${dm2(ymd(new Date(s.saiu)))} (id ${s.id})`).join("; ")}. Mande o id em carro.`);
        return `${cars.volta(l[0].id, +now).nome}: de volta na lista, com as leituras.`;
      }
      if (a.tirar_carro === true) {
        if (!row(a.carro, 40)) throw new Error(`Diga qual carro sai${cars.todos.length ? `: ${cars.todos.map((x) => x.nome).join(", ")}` : ""}.`);
        const c = cars.apaga(this._carSaid(a.carro).id, +now);
        const dele = ((this.home.index && this.home.index.maint) || []).filter((m) => m.km && findCar([c], m.carro)).map((m) => m.summary);
        return `${c.nome}: fora da lista.${dele.length ? ` ${dele.length === 1 ? "A manutenção dele continua" : "As manutenções dele continuam"} na agenda, só pelo tempo: ${dele.join(", ")}.` : ""} Para desfazer: cronologia_anotar_quilometros, carro ${c.id}, voltar_carro true.`;
      }
      const c = this._carSaid(a.carro);
      if (a.apagar === true) return `${c.nome}: apagada a leitura de ${dm2(at)}, ${kmText((await cars.tira(c.id, at, +now)).km)}.`;
      const r = await cars.notesDown(c.id, { km: a.km, em: at }, +now);
      const m = r.mudaram.map((x) => `${x.nome} agora é em ${dm2(x.dia)}`).join("; ");
      return `${c.nome}: ${kmText(r.leitura.km)} em ${dm2(at)}.${m ? ` ${m}.` : ""}`;
    } catch (err) {
      throw error(err.message);
    }
  }
};
