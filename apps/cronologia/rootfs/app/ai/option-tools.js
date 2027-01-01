// As ferramentas das Configurações: ver e mudar as opções, as pessoas da casa, os avisos de cada uma e o backup.
import { foldText, everyLabel, formatMoney, ymdOf } from "../services/kinds.js";
import { scoreSettings } from "../services/score.js";
import { DIA_MAX, prettyPhone, cleanPhone, guideRule, cleanCleaner, WORD } from "../services/cleaner-rules.js";
import { chooseSensor } from "./health-tools.js";
import { weatherOptions } from "./weather-options.js";
import { askedHour, hourOptions, hoursNow } from "./hour-options.js";
import { SNOOZE, noticeHour, readEvery, snoozeOf, snoozeSaid } from "../services/house-hours.js";
import { LATE_MAX } from "../data/store.js";
import { cleanAllergies, listNamesOf } from "../services/allergies.js";
import { ageMonths, ageWords, brDate } from "../services/vaccine-rules.js";
import { error, json, pastDay, row } from "./tool-values.js";
import { all as allNumbers, changes as numberChanges } from "../shared/house-numbers.js";
import { TEXT } from "../shared/text-sizes.js";
import { COPY_NUMBERS } from "../shared/kept-copies.js";
import { personWritten } from "../shared/people-colors.js";

export const OptionTools = (Base) => class extends Base {
  /** As pessoas da casa: as do Home Assistant e as adicionadas aqui (sem os pets, salvo com `pets`). */
  _pessoas(pets = false) {
    const people = this.store.data.app.people || {};
    const ha = [...(this.home.persons ? this.home.persons.values() : [])].map((p) => p.name).filter(Boolean);
    return [...new Set([...ha, ...Object.keys(people).filter((n) => pets || !people[n].pet)])];
  }

  /** «4 meses», «72 anos»: a idade de uma pessoa ou de um pet, ou "" sem o nascimento em Mais › Família. */
  _ageOf(name, now) {
    const people = this.store.data.app.people || {};
    const key = Object.keys(people).find((n) => foldText(n) === foldText(name));
    const months = ageMonths(key && people[key].nasc, ymdOf(now));
    return months == null ? "" : ageWords(months);
  }

  _pessoa(v, field) {
    const n = foldText(row(v));
    const all = this._pessoas();
    const p = personWritten(all, n);
    if (!p) throw error(`${field}: ${row(v) || "(vazio)"} não é uma pessoa da casa. As pessoas: ${all.join(", ") || "nenhuma"}.`);
    return p;
  }

  /** O como_usar pede sem o now: ali o nascimento e a idade de cada um não entram. */
  async _opcoes(a, ctx, now = null) {
    const di = this.store.data.app.diarista || {};
    const app = this.store.data.app || {};
    const sc = scoreSettings(app);
    const al = app.alerts || {};
    const people = app.people || {};
    const listName = (id) => (id ? (this._listas().find((l) => l.id === id) || { nome: id }).nome : null);
    const m = app.mirror || {};
    const cal = app.default_calendar ? this.calendarios().find((c) => c.id === app.default_calendar) : null;
    const birthOf = (n) => (now && this._ageOf(n, now) ? { nascimento: people[n].nasc, idade: this._ageOf(n, now) } : {});
    return json({
      opcoes: {
        semana_comeca: app.week_start === 0 ? "domingo" : "segunda",
        local_e_notas: !!app.event_details,
        achar_horario_livre: app.horario_livre === true,
        mandar_para_fora: app.mandar_on === true,
        contar_os_dias: app.contagem_on === true,
        remedios_da_viagem: app.mala_on === true,
        como_se_faz: app.folhas_on === true,
        carro_pelos_quilometros: app.carros_on === true,
        esconder_o_que_passou: !!app.hide_past,
        tarefas_sem_prazo: !!app.todo_undated,
        tarefas_fora_do_calendario: !!app.todo_off_calendar,
        preparar_compromissos: app.preparar_on === true,
        listas_de_fora: (app.todo_hidden || []).map(listName),
        esconder_contas: !!app.gerencia_hidden,
        marcar_por_outros: !!app.who_pick,
        placar_na_tela_cheia: app.placar_cheia !== false,
        calendario_padrao: cal ? cal.nome : null,
        sensores: app.sensors_on === true,
        feriados: app.feriados !== false,
        backup_sozinho: app.backup_auto !== false,
        ...allNumbers(COPY_NUMBERS, app),
        dia_da_diarista: di.on === true,
        vacinas: !!(app.vacinas && app.vacinas.on),
        ...(app.vacinas && app.vacinas.on ? { vacinas_avisar: !!app.vacinas.avisar } : {}),
        medidas: !!(app.medidas && app.medidas.on),
        ...(app.medidas && app.medidas.on ? { medidas_do_celular: !!app.medidas.celular } : {}),
        sensores_de_saude: { ...((app.medidas || {}).sensores ? { medidas: app.medidas.sensores } : {}), ...(app.sono_sensores ? { sono: app.sono_sensores } : {}) },
        documentos: !!(app.documentos && app.documentos.on),
        ...(app.documentos && app.documentos.on ? { documentos_avisar: !!app.documentos.avisar } : {}),
        ...hoursNow(app),
        nao_avisar_entre: ((q) => (q.de ? `${q.de}-${q.ate}` : "nunca"))(this.home.naoAvisar()),
        ...(di.on ? { diarista: { nome: di.palavra, hora_do_aviso: noticeHour("diarista", di.hora), whatsapp: prettyPhone(di.fone) || "nao", avisar: di.avisar, valor: di.conta ? di.valor : 0, dia_da_guia: di.dia || guideRule(ymdOf(new Date()).slice(0, 7)).dia } } : {}),
      },
      integracoes: { resolvia: app.resolvia_on === true, gerencia: app.gerencia_on === true, memoria: app.memoria_on === true, odisseia: app.odisseia_on === true, google_health: app.sono_on === true, tempo: app.tempo_on === true, hora_de_sair: app.sair_on === true, futebol: app.football_on === true, usar_ia: !app.ai_off },
      recompensas: { ligado: sc.enabled, participantes: sc.participants, periodo: sc.period, ...(sc.every ? { cada: everyLabel(sc.every) } : {}), avisar_resultado: sc.notify !== false, pontuar_a_mao: !!sc.manual, lembrete: sc.remind || "nao", lembrete_para: sc.remind_to || "todos", mesada: !!(sc.mesada && sc.mesada.on), ...(sc.mesada && sc.mesada.on ? { valores: Object.entries(sc.mesada.pessoas).map(([person, v]) => ({ pessoa: person, por_periodo: v.fixo, por_ponto: v.ponto })) } : {}) },
      avisos: { remedios: al.meds !== false, atraso_minutos: Number.isFinite(al.late) ? al.late : 30, adiar_minutos: snoozeOf(al.snooze), quem_cuida: al.caregivers || [], agenda: app.agenda_mudou === true, chuva: app.chuva_vespera === true, chuva_hora: noticeHour("chuva", app.chuva_hora), leitura_minutos: readEvery(app.tempo_cada), tempestade: app.inmet || "nao", defesa_civil: (app.defesa || {}).nome || "nao" },
      pessoas: this._pessoas(true).map((n) => ({ nome: n, ...(people[n] && people[n].pet ? { pet: true } : {}), ...birthOf(n), ...(people[n] && people[n].care ? { cuida: people[n].care } : {}), ...(people[n] && listNamesOf(people[n]).length ? { nao_pode_comer: listNamesOf(people[n]) } : {}), ...(people[n] ? { adicionada_aqui: true } : {}) })),
      levar_para_resolvia: { manutencoes: listName(m.maint_list), rotinas: listName(m.routine_list) },
      ferias: app.away ? { de: app.away.from, ate: app.away.to } : null,
    });
  }

  async _mudar_opcoes(a) {
    const p = {};
    const changed = [];
    const key = (field, key, yes, no, value = (v) => (v ? true : null)) => {
      if (a[field] === undefined) return;
      if (typeof a[field] !== "boolean") throw error(`${field}: true ou false.`);
      p[key] = value(a[field]);
      changed.push(a[field] ? yes : no);
    };
    if (a.semana_comeca !== undefined) {
      if (!["domingo", "segunda"].includes(a.semana_comeca)) throw error("semana_comeca: domingo ou segunda.");
      p.week_start = a.semana_comeca === "segunda" ? 1 : 0;
      changed.push(`a semana começa ${a.semana_comeca === "segunda" ? "na segunda" : "no domingo"}`);
    }
    key("local_e_notas", "event_details", "Local e observações nos compromissos", "sem Local e observações nos compromissos");
    key("achar_horario_livre", "horario_livre", "Achar um horário livre ligado", "Achar um horário livre desligado");
    key("mandar_para_fora", "mandar_on", "Mandar para quem é de fora ligado", "Mandar para quem é de fora desligado");
    key("contar_os_dias", "contagem_on", "Contar os dias ligado", "Contar os dias desligado");
    key("remedios_da_viagem", "mala_on", "Remédios da viagem ligados", "Remédios da viagem desligados");
    key("como_se_faz", "folhas_on", "Como se faz ligado", "Como se faz desligado");
    key("carro_pelos_quilometros", "carros_on", "o carro pelos quilômetros ligado", "o carro pelos quilômetros desligado");
    key("esconder_o_que_passou", "hide_past", "o que já passou fica escondido", "o que já passou aparece");
    key("tarefas_sem_prazo", "todo_undated", "as tarefas sem prazo aparecem no Agora", "as tarefas sem prazo saem do Agora");
    key("tarefas_fora_do_calendario", "todo_off_calendar", "as tarefas ficam fora do Calendário", "as tarefas aparecem no Calendário");
    key("preparar_compromissos", "preparar_on", "Preparar festas e viagens ligado", "Preparar festas e viagens desligado");
    key("esconder_contas", "gerencia_hidden", "as contas do GerencIA ficam escondidas", "as contas do GerencIA aparecem");
    key("marcar_por_outros", "who_pick", "o Feito pergunta quem fez", "o Feito não pergunta quem fez");
    key("placar_na_tela_cheia", "placar_cheia", "o placar aparece na Tela cheia", "o placar sai da Tela cheia", (v) => (v ? null : false));
    key("sensores", "sensors_on", "Sensores no Home Assistant ligados", "Sensores no Home Assistant desligados");
    key("feriados", "feriados", "os feriados aparecem (e as rotinas podem pular)", "sem os feriados (nem o Pular feriados das rotinas)", (v) => (v ? null : false));
    key("backup_sozinho", "backup_auto", "backup sozinho ligado (um por semana)", "backup sozinho desligado", (v) => (v ? null : false));
    for (const c of numberChanges(COPY_NUMBERS, a, error)) {
      p[c.key] = c.value;
      changed.push(c.text);
    }
    key("resolvia", "resolvia_on", "integração com o ResolvIA ligada", "integração com o ResolvIA desligada");
    key("gerencia", "gerencia_on", "integração com o GerencIA ligada", "integração com o GerencIA desligada");
    key("memoria", "memoria_on", "trechos do MemorIA no Agora", "sem os trechos do MemorIA no Agora");
    key("odisseia", "odisseia_on", "o que sai no OdisseIA aparece na agenda", "a agenda fica sem o que sai no OdisseIA");
    key("futebol", "football_on", "os jogos do time aparecem na agenda", "a agenda fica sem os jogos do time");
    key("google_health", "sono_on", "a noite de cada pessoa aparece no Agora", "sem a noite de cada pessoa no Agora");
    key("tempo", "tempo_on", "o tempo aparece nos compromissos", "sem o tempo nos compromissos");
    key("hora_de_sair", "sair_on", "a hora de sair ligada", "a hora de sair desligada");
    this._changeCleaner(a, p, changed);
    // a opção e a chave de dentro dela (Opções › Família)
    for (const [key, blank, fields] of [
      ["vacinas", { on: false, avisar: false }, [["vacinas", "on", "vacinas"], ["vacinas_avisar", "avisar", "aviso das vacinas"]]],
      ["medidas", { on: false, celular: false }, [["medidas", "on", "peso, pressão e febre"], ["medidas_do_celular", "celular", "medidas do celular"]]],
      ["documentos", { on: false, avisar: false }, [["documentos", "on", "documentos que vencem"], ["documentos_avisar", "avisar", "aviso dos documentos"]]],
    ]) {
      for (const [field, keyName, name] of fields) {
        if (a[field] === undefined) continue;
        if (typeof a[field] !== "boolean") throw error(`${field}: true ou false.`);
        p[key] = { ...blank, ...(p[key] || this.store.data.app[key] || {}), [keyName]: a[field] };
        changed.push(`${name}: ${a[field] ? "sim" : "não"}`);
      }
    }
    if (a.nao_avisar_entre !== undefined && this.home.naoAvisar().correria) throw error("O Não avisar entre é o do CorrerIA: mude lá (correria_mudar_opcoes, nao_avisar_entre).");
    hourOptions(a, p, changed, { app: this.store.data.app, fail: error });
    if (a.sensor_de_saude !== undefined) {
      changed.push(await chooseSensor(a.sensor_de_saude || {}, p, { home: this.home, app: this.store.data.app, person: (v) => this._pessoa(v, "sensor_de_saude.pessoa"), fail: error }));
    }
    if (a.listas_de_fora !== undefined) {
      if (!Array.isArray(a.listas_de_fora)) throw error("listas_de_fora: a lista dos nomes (vazia: todas entram).");
      const ids = [...new Set(a.listas_de_fora.map((v) => this._lista(v, "listas_de_fora").id))];
      p.todo_hidden = ids;
      changed.push(ids.length ? `de fora da agenda: ${ids.map((id) => this._listas().find((l) => l.id === id).nome).join(", ")}` : "todas as listas do ResolvIA entram na agenda");
    }
    if (a.calendario_padrao !== undefined) {
      if (foldText(a.calendario_padrao) === "nenhum" || !row(a.calendario_padrao)) {
        p.default_calendar = null;
        changed.push("sem calendário padrão");
      } else {
        const c = this.calendario(a.calendario_padrao, true);
        p.default_calendar = c.id;
        changed.push(`calendário padrão: ${c.nome}`);
      }
    }
    if (!changed.length) throw error("Nada a mudar: mande ao menos uma opção. As de agora estão em cronologia_opcoes.");
    this.setApp(p);
    return `Opções mudadas: ${changed.join("; ")}.`;
  }

  async _avisos(a) {
    const al = { meds: true, late: 30, caregivers: [], ...(this.store.data.app.alerts || {}) };
    const changed = [];
    if (a.remedios !== undefined) {
      if (typeof a.remedios !== "boolean") throw error("remedios: true ou false.");
      al.meds = a.remedios;
      changed.push(a.remedios ? "os remédios avisam no celular" : "os remédios não avisam no celular");
    }
    if (a.atraso_minutos !== undefined) {
      const n = Number(a.atraso_minutos);
      if (!Number.isInteger(n) || n < 0 || n > LATE_MAX) throw error(`atraso_minutos: de 0 (não avisa) a ${LATE_MAX} (um dia).`);
      al.late = n;
      changed.push(n ? `quem cuida é avisado com ${n} minutos de atraso` : "quem cuida não é avisado do atraso");
    }
    if (a.adiar_minutos !== undefined) {
      if (snoozeOf(a.adiar_minutos) !== a.adiar_minutos) throw error(`adiar_minutos: de ${SNOOZE.min} a ${SNOOZE.max}.`);
      al.snooze = a.adiar_minutos;
      changed.push(`o Adiar avisa de novo em ${snoozeSaid(al.snooze)}`);
    }
    if (a.quem_cuida !== undefined) {
      if (!Array.isArray(a.quem_cuida)) throw error("quem_cuida: a lista das pessoas.");
      al.caregivers = [...new Set(a.quem_cuida.map((v) => this._pessoa(v, "quem_cuida")))];
      changed.push(al.caregivers.length ? `quem cuida: ${al.caregivers.join(", ")}` : "ninguém cuida");
    }
    const about = {};
    if (a.agenda !== undefined) {
      if (typeof a.agenda !== "boolean") throw error("agenda: true ou false.");
      about.agenda_mudou = a.agenda;
      changed.push(a.agenda ? "cada pessoa sabe quando outra muda a agenda dela" : "ninguém é avisado quando outra pessoa muda a agenda");
    }
    const duration = await weatherOptions(a, { app: this.store.data.app, cities: (region) => this.home.tempo.cities(region), fail: error });
    Object.assign(about, duration.change);
    changed.push(...duration.said);
    if (!changed.length) throw error("Nada a mudar: mande remedios, atraso_minutos, adiar_minutos, quem_cuida, agenda, chuva, tempestade ou defesa_civil.");
    if (["remedios", "atraso_minutos", "adiar_minutos", "quem_cuida"].some((k) => a[k] !== undefined)) this.setApp({ alerts: al });
    if (Object.keys(about).length) this.setApp(about);
    return `Avisos: ${changed.join("; ")}.`;
  }

  async _toolPeople(a, ctx, now) {
    const people = JSON.parse(JSON.stringify(this.store.data.app.people || {}));
    const name = row(a.nome);
    if (!name) throw error("Falta o nome.");
    const n = foldText(name);
    const everyOne = this._pessoas(true);
    const exists = everyOne.find((x) => foldText(x) === n);
    // A cor ou quem cuida de uma pessoa do Home Assistant também ficam em people: por ele não se sabe de onde ela é
    const ofHA = !!exists && [...(this.home.persons ? this.home.persons.values() : [])].some((p) => p.name === exists);
    if (a.pet !== undefined && typeof a.pet !== "boolean") throw error("pet: true ou false.");
    const takesCare = a.cuida === undefined ? undefined : row(a.cuida) ? this._pessoa(a.cuida, "cuida") : "";
    if (takesCare && people[takesCare] && people[takesCare].pet) throw error(`${takesCare} é um pet: quem cuida é uma pessoa.`);
    if (a.alergias !== undefined && !Array.isArray(a.alergias)) throw error("alergias: uma lista.");
    const allergy = a.alergias === undefined && a.alergia_outra === undefined ? null : { ...(a.alergias !== undefined ? { alergias: a.alergias } : {}), ...(a.alergia_outra !== undefined ? { alergia_outra: row(a.alergia_outra, TEXT) } : {}) };
    if (allergy && (a.pet === true || (a.pet === undefined && exists && people[exists] && people[exists].pet))) throw error("As alergias são só das pessoas.");
    const birth = a.nascimento === undefined ? undefined : row(a.nascimento) ? pastDay(a.nascimento, "nascimento", ymdOf(now)) : "";
    if (a.acao === "nova") {
      if (exists) throw error(`Já existe ${exists}. Para mudar, acao mudar.`);
      if (Object.keys(people).length >= 40) throw error("Já são 40 pessoas e pets adicionados.");
      people[name] = { ...(a.pet ? { pet: true } : {}), ...(takesCare ? { care: takesCare } : {}), ...(birth ? { nasc: birth } : {}), ...cleanAllergies(allergy) };
      this.setApp({ people });
      const said = [birth ? `nascimento em ${brDate(birth)}` : "", takesCare ? `os avisos vão para ${takesCare}` : ""].filter(Boolean).join("; ");
      return `${a.pet ? "Pet adicionado" : "Pessoa adicionada"}: ${name}${said ? ` (${said})` : ""}.`;
    }
    if (!exists) throw error(`${name} não está na lista. Pessoas e pets: ${everyOne.join(", ") || "ninguém"}.`);
    if (a.acao === "apagar") {
      if (ofHA || !people[exists]) throw error(`${exists} é uma pessoa do Home Assistant: só sai por lá.`);
      delete people[exists];
      for (const v of Object.values(people)) if (v.care === exists) delete v.care;
      this.setApp({ people });
      return `Tirado de Pessoas e pets: ${exists}. O que já foi marcado continua.`;
    }
    if (a.acao !== "mudar") throw error("acao: nova, mudar ou apagar.");
    if (a.pet === undefined && takesCare === undefined && birth === undefined && !allergy) throw error("Diga o que muda: pet, nascimento, cuida ou alergias.");
    const v = { ...(people[exists] || {}) };
    const changed = [];
    if (allergy) {
      const stays = cleanAllergies({ ...v, ...allergy });
      delete v.alergias;
      delete v.alergia_outra;
      Object.assign(v, stays);
      changed.push(listNamesOf(v).length ? `não pode comer: ${listNamesOf(v).join(", ")}` : "sem alergia marcada");
    }
    if (a.pet !== undefined) {
      if (a.pet && (ofHA || !people[exists])) throw error(`${exists} é uma pessoa do Home Assistant: não vira pet.`);
      if (a.pet) v.pet = true;
      else delete v.pet;
      changed.push(a.pet ? "é um pet" : "não é um pet");
    }
    if (birth !== undefined) {
      if (birth) v.nasc = birth;
      else delete v.nasc;
      changed.push(birth ? `nascimento em ${brDate(birth)}` : "sem data de nascimento");
    }
    if (takesCare !== undefined) {
      if (takesCare === exists) throw error("Quem cuida é outra pessoa.");
      if (takesCare) v.care = takesCare;
      else delete v.care;
      changed.push(takesCare ? `os avisos vão para ${takesCare}` : "sem alguém escolhido para os avisos");
    }
    people[exists] = v;
    // o pet sai do placar, como na tela
    const { score } = this.store.data.app;
    const plays = v.pet && score && (score.participants || []).some((p) => foldText(p) === n);
    this.setApp({ people, ...(plays ? { score: { ...score, participants: score.participants.filter((p) => foldText(p) !== n) } } : {}) });
    return `${exists}: ${changed.join("; ")}.`;
  }

  /** O nome como está na lista de Pessoas e pets. */
  _fromHome(spoken) {
    const n = foldText(row(spoken));
    const everyOne = this._pessoas(true);
    const name = personWritten(everyOne, n);
    if (!name) throw error(`${row(spoken) || "Sem nome"} não está na lista. Pessoas e pets: ${everyOne.join(", ") || "ninguém"}.`);
    return name;
  }

  /** As opções do Dia da diarista, no mudar_opcoes. */
  _changeCleaner(a, p, changed) {
    const di = { on: false, palavra: WORD, fone: "", avisar: false, conta: false, valor: 0, ...(this.store.data.app.diarista || {}) };
    const was = changed.length;
    const yes = (field) => {
      if (typeof a[field] !== "boolean") throw error(`${field}: true ou false.`);
      return a[field];
    };
    if (a.dia_da_diarista !== undefined) di.on = yes("dia_da_diarista"), changed.push(di.on ? "o dia da diarista ligado" : "o dia da diarista desligado");
    if (a.diarista_nome !== undefined) changed.push(`na agenda, a diarista é «${(di.palavra = row(a.diarista_nome) || WORD)}»`);
    if (a.diarista_whatsapp !== undefined) {
      di.fone = cleanPhone(a.diarista_whatsapp);
      if (!di.fone && row(a.diarista_whatsapp)) throw error("diarista_whatsapp: o telefone inteiro, com o DDD; o de outro país, com o + e o código dele.");
      changed.push(di.fone ? `WhatsApp da diarista: ${prettyPhone(di.fone)}` : "sem o WhatsApp da diarista");
    }
    if (a.diarista_avisar !== undefined) di.avisar = yes("diarista_avisar"), changed.push(di.avisar ? "aviso na véspera da diarista" : "sem o aviso na véspera da diarista");
    if (a.diarista_hora !== undefined) di.hora = askedHour(a, "diarista_hora", error), changed.push(`o aviso da diarista sai às ${di.hora}`);
    if (a.diarista_valor !== undefined) {
      if (!(Number.isFinite(a.diarista_valor) && a.diarista_valor >= 0 && a.diarista_valor <= 10000)) throw error("diarista_valor: de 0 a 10000.");
      if (a.diarista_valor && this.store.data.app.gerencia_on !== true && p.gerencia_on !== true) throw error("O pagamento precisa da integração com o GerencIA ligada (gerencia true).");
      Object.assign(di, { valor: a.diarista_valor, conta: a.diarista_valor > 0 });
      changed.push(di.conta ? `o pagamento da diarista entra em Contas a pagar: ${formatMoney(di.valor)}` : "o pagamento da diarista não vai para o GerencIA");
    }
    if (a.diarista_dia_da_guia !== undefined) {
      if (!(Number.isInteger(a.diarista_dia_da_guia) && a.diarista_dia_da_guia >= 0 && a.diarista_dia_da_guia <= DIA_MAX)) throw error(`diarista_dia_da_guia: de 1 a ${DIA_MAX}, ou 0.`);
      di.dia = a.diarista_dia_da_guia;
      changed.push(di.dia ? `a guia do eSocial vence no dia ${di.dia}` : "a guia do eSocial vence no dia da lei");
    }
    if (changed.length > was) p.diarista = cleanCleaner(di);
    if (a.diarista_guia_paga !== undefined) {
      const pays = yes("diarista_guia_paga");
      const { mes: month } = pays ? ((this.home.index || {}).diarista || {}).guia || {} : { mes: this.store.data.faxina.guia };
      if (!month) throw error(pays ? "Nenhuma guia do eSocial perto de vencer." : "Nenhuma guia do eSocial marcada como paga.");
      this.home.diarista.guidePaid(month, pays);
      changed.push(`guia do eSocial de ${month.slice(5)}/${month.slice(0, 4)} ${pays ? "paga" : "em aberto"}`);
    }
  }

  async _fazer_backup() {
    if (!this.backup) throw error("O backup não está disponível agora.");
    const out = await this.backup();
    const outside = out.fora || []; // O calendário que não respondeu fica de fora do backup, e a resposta diz qual
    return `Backup salvo em ${out.folder}/${out.name}.${outside.length ? ` Sem os compromissos de ${outside.join(", ")}, que ${outside.length === 1 ? "não respondeu" : "não responderam"}: tente de novo mais tarde.` : ""}`;
  }
};
