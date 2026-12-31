// As ferramentas das Configurações: ver e mudar as opções, o backup e apagar as repetidas.
import { line, json, err } from "./tool-values.js";
import { STALE_RANGE, staleAfter, staleOk } from "../services/per-task.js";
import { all as allNumbers, changes as numberChanges } from "../shared/house-numbers.js";
import { WITH_PHOTOS as COPY_NUMBERS } from "../shared/kept-copies.js";
import { personWritten } from "../shared/people-colors.js";

export const OptionTools = (Base) => class extends Base {
  async homePeople() {
    return this.c.recipients ? await this.c.recipients() : [];
  }

  async opcoes(on = {}) {
    const app = this.c.prefs ? this.c.prefs() : {};
    const peopleList = await this.homePeople();
    const to = Array.isArray(app.due_alert_people) ? app.due_alert_people.map((id) => (peopleList.find((p) => p.id === id) || { name: id }).name) : "todas";
    return json({
      controlar_prazos: app.due_off !== true,
      pontos: !!app.points_on,
      repeticao: !!on.repeat,
      comodos: !!app.rooms_on,
      equipamentos: !!app.equips_on,
      bens: app.bens_on === true,
      de_quem_e: !!app.owners_on,
      servicos_externos: app.ext_off !== true,
      quem_consertou: app.consertos_on === true,
      tenho_um_tempinho: app.tempo_on === true,
      rever_as_paradas: app.rever_on === true,
      parada_depois_de: staleAfter(app),
      dividir_as_tarefas: app.dividir_on === true,
      como_se_faz: app.folhas_on === true,
      notas: app.notes_off !== true,
      concluidos_abertos: !!app.show_done,
      agrupar_por_dispositivo: app.group_by_device !== false,
      sensores: app.sensors_on === true,
      usar_ia: !app.ai_off,
      aviso_do_que_vence_hoje: { ligado: app.due_alert === true, horario: app.due_alert_time || "08:00", dias_antes: app.due_alert_days || 0, para: to },
      backup_sozinho: app.backup_auto !== false,
      ...allNumbers(COPY_NUMBERS, app),
      pessoas: peopleList.map((p) => p.name),
    });
  }

  async changeOptions(a) {
    const CH = [
      ["controlar_prazos", "due_off", (v) => (v ? null : true), "controlar prazos"],
      ["pontos", "points_on", (v) => v, "pontos"],
      ["repeticao", "repeat_on", (v) => v, "Repetir tarefas"],
      ["comodos", "rooms_on", (v) => v, "cômodos"],
      ["equipamentos", "equips_on", (v) => v, "equipamentos"],
      ["bens", "bens_on", (v) => v, "bens"],
      ["de_quem_e", "owners_on", (v) => v, "De quem é"],
      ["servicos_externos", "ext_off", (v) => (v ? null : true), "serviços externos"],
      ["quem_consertou", "consertos_on", (v) => (v ? true : null), "Quem consertou"],
      ["tenho_um_tempinho", "tempo_on", (v) => (v ? true : null), "Tenho um tempinho"],
      ["rever_as_paradas", "rever_on", (v) => (v ? true : null), "Rever as paradas"],
      ["dividir_as_tarefas", "dividir_on", (v) => (v ? true : null), "Dividir as tarefas"],
      ["como_se_faz", "folhas_on", (v) => (v ? true : null), "Como se faz"],
      ["notas", "notes_off", (v) => (v ? null : true), "notas"],
      ["concluidos_abertos", "show_done", (v) => v, "concluídos abertos"],
      ["agrupar_por_dispositivo", "group_by_device", (v) => v, "agrupar por dispositivo"],
      ["sensores", "sensors_on", (v) => v, "sensores no Home Assistant"],
      ["avisar_vencimentos", "due_alert", (v) => v, "aviso do que vence hoje"],
      ["backup_sozinho", "backup_auto", (v) => (v ? null : false), "backup sozinho"],
    ];
    const p = {};
    const mud = [];
    for (const [k, key, val, labelText] of CH) {
      if (a[k] === undefined) continue;
      if (typeof a[k] !== "boolean") throw err(`${k}: true ou false.`);
      p[key] = val(a[k]);
      mud.push(`${labelText} ${a[k] ? "ligado" : "desligado"}`);
    }
    for (const c of numberChanges(COPY_NUMBERS, a, err)) {
      p[c.key] = c.value;
      mud.push(c.text);
    }
    if (a.horario_aviso !== undefined) {
      const h = line(a.horario_aviso, 5);
      if (!/^([01]\d|2[0-3]):(00|30)$/.test(h)) throw err("horario_aviso: HH:MM, de meia em meia hora (como 07:30).");
      p.due_alert_time = h;
      mud.push(`aviso às ${h}`);
    }
    if (a.parada_depois_de !== undefined && !(p.paradas_dias = staleOk(a.parada_depois_de))) throw err(`parada_depois_de: de ${STALE_RANGE[0]} a ${STALE_RANGE[1]} dias.`);
    if (p.paradas_dias) mud.push(`parada depois de ${p.paradas_dias} dias`);
    if (a.aviso_dias_antes !== undefined) {
      const n = a.aviso_dias_antes;
      if (!Number.isInteger(n) || n < 0 || n > 30) throw err("aviso_dias_antes: de 0 a 30.");
      p.due_alert_days = n || null;
      mud.push(n ? `aviso também ${n === 1 ? "na véspera" : `${n} dias antes`}` : "aviso só no dia");
    }
    if (a.aviso_para !== undefined) {
      if (!Array.isArray(a.aviso_para)) throw err("aviso_para: a lista das pessoas (vazia: todas).");
      const peopleList = await this.homePeople();
      const ids = [];
      for (const v of a.aviso_para) {
        const foot = personWritten(peopleList, v);
        if (!foot) throw err(`aviso_para: ${line(v, 40) || "(vazio)"} não é uma pessoa da casa. As pessoas: ${peopleList.map((x) => x.name).join(", ") || "nenhuma"}.`);
        if (!ids.includes(foot.id)) ids.push(foot.id);
      }
      p.due_alert_people = ids.length ? ids : null;
      mud.push(ids.length ? `o aviso vai para ${ids.map((id) => peopleList.find((x) => x.id === id).name).join(", ")}` : "o aviso vai para todas as pessoas");
    }
    if (!mud.length) throw err("Nada a mudar: mande ao menos uma opção. As de agora estão em resolvia_opcoes.");
    this.c.setApp(p);
    return `Opções mudadas: ${mud.join("; ")}.`;
  }

  async deleteRepeats(on) {
    if (!on.repeat) throw err("Repetir tarefas está desligado no ResolvIA.");
    const n = this.c.clearRules();
    return n ? `${n === 1 ? "1 repetição apagada" : `${n} repetições apagadas`}: as tarefas ficam, só não voltam mais sozinhas.` : "Não havia repetições.";
  }

  async makeBackup() {
    if (!this.c.backup) throw err("O backup não está disponível agora.");
    const out = await this.c.backup();
    const outside = out.fora || [];
    return `Backup salvo em ${out.folder}/${out.name}.${outside.length ? ` Sem as tarefas de ${outside.join(", ")}, que ${outside.length === 1 ? "não respondeu" : "não responderam"}: tente de novo mais tarde.` : ""}`;
  }
};
