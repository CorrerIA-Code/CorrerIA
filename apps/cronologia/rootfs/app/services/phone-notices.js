// Os avisos no celular: o remédio na hora e o que atrasou, o placar da semana, o voo e o de teste, com os botões deles.
import { snoozeOf, snoozeSaid } from "./house-hours.js";
import { awayOn } from "./kinds.js";
import { scoreSettings } from "./score.js";
import { appTitle } from "../shared/phones.js";
import { toIsoDay } from "../shared/dates.js";
import { DAY, pad, startOfDay, msOf, hm, hashOf, coded } from "./home-values.js";
import { ingressUrl, rewardsUrl } from "./app-address.js";

// Every alert says which app sent it (on the phone they all arrive as Home Assistant), as in every app of the family:
// the name of the app in front of the title ("CronologIA · 💊 Cálcio") and the icon of the app (the small one, on
// Android). Clearing an alert (clear_notification) has no title.
const APP_ICON = "mdi:calendar-clock";
export const ofApp = (sd) => (sd.message === "clear_notification" ? sd : { ...sd, title: appTitle("CronologIA", sd.title), data: { notification_icon: APP_ICON, ...(sd.data || {}) } });
/** «45 min», «1 h», «2 h 30 min»: há quanto tempo a dose espera. */
const howLongAgo = (ms) => {
  const n = Math.max(1, Math.floor(ms / 60000));
  return n < 60 ? `${n} min` : `${Math.floor(n / 60)} h${n % 60 ? ` ${n % 60} min` : ""}`;
};

export const PhoneNotices = (Base) => class extends Base {
  /** Os minutos do Adiar que a casa escolheu. */
  snooze() {
    return snoozeOf((this.store.data.app.alerts || {}).snooze);
  }

  /**
   * Lembrete do placar: once a day at the chosen time (up to 2 h late, e.g. after a restart), the points
   * and who is ahead, to the phones of the players chosen in Quem recebe (all of them, unless chosen). Not on
   * vacation (the points rest).
   */
  async scoreReminder(now = new Date()) {
    const st = scoreSettings(this.store.data.app);
    if (!st.enabled || !st.remind || !st.participants.length || !this.ha.ready) return;
    const day = toIsoDay(now);
    if (awayOn(this.store.data.app.away, day)) return;
    const [h, m] = st.remind.split(":").map(Number);
    const at = new Date(now);
    at.setHours(h, m, 0, 0);
    if (now < at || now - at > 2 * 3600 * 1000) return;
    const key = `placar|${day}`;
    if (this.store.wasSent(key, "on", now.getTime())) return;
    const to = st.remind_to ? st.participants.filter((n) => st.remind_to.includes(n)) : st.participants;
    const targets = [...new Set(to.flatMap((n) => this.phonesOf(n)))];
    this.store.markSent(key, "on", targets);
    const { title, message } = this.scoreReminderText(now);
    let received = 0;
    for (const target of targets) {
      await this.ha
        .send({ type: "call_service", domain: "notify", service: target, service_data: ofApp({ title, message, data: this.scoreNoteData("cronologia-placar-lembrete") }) })
        .then(() => (received++, this.log.info(`Lembrete do placar para ${target}`)))
        .catch((err) => this.log.warn(`Lembrete do placar para ${target}: ${err.message}`));
    }
    if (targets.length) this.store.received(key, received, "on", now.getTime());
  }

  /** "Davi na frente por 10 pontos: Davi 135 × Aurora 125. Fecha em 5 dias." */
  scoreReminderText(now = new Date()) {
    const s = this.scoreIndex(now.getTime());
    // the most points first; a tie keeps the order of the participants
    const order = (n) => s.participants.indexOf(n);
    const rows = [...s.rows].sort((a, b) => b.points - a.points || order(a.name) - order(b.name));
    const score = rows.map((r) => `${r.name} ${r.points}`).join(" × ");
    const pts = (n) => (n === 1 ? "1 ponto" : `${n} pontos`);
    const left = Math.round((new Date(`${s.current.end}T00:00:00`).getTime() - new Date(toIsoDay(now) + "T00:00:00").getTime()) / 86400000);
    const closes = left <= 1 ? "Fecha hoje à meia-noite." : `Fecha em ${left} dias.`;
    let lead;
    if (!rows.some((r) => r.points)) lead = "Ninguém pontuou.";
    else if (rows.length === 1) lead = `${rows[0].name}: ${pts(rows[0].points)}.`;
    else if (s.leader) lead = `${s.leader} na frente por ${pts(rows[0].points - rows[1].points)}: ${score}.`;
    else lead = `Empate: ${score}.`;
    return { title: "🏆 Placar", message: `${lead} ${closes}` };
  }

  /** The data of a notification of the placar: tapping it opens the app on Recompensas. */
  scoreNoteData(tag) {
    const url = rewardsUrl();
    return { tag, group: "cronologia-placar", channel: "Placar", ...(url ? { url, clickAction: url } : {}) };
  }

  /** Mais › Configurações › Placar › Lembrete diário › Testar: the reminder now, on the phones of the one using the app. */
  async testScoreReminder(person) {
    const phones = this.phonesOf(person);
    if (!phones.length) throw coded("no_phone", "Nenhum celular ligado a você");
    const { title, message } = this.scoreReminderText(new Date());
    return this.sendEach(`Teste do lembrete para ${person}`, phones, (target) => this.ha.send({ type: "call_service", domain: "notify", service: target, service_data: ofApp({ title, message, data: this.scoreNoteData("cronologia-placar-teste") }) }));
  }

  /**
   * A test on each phone of the person: one that fails does not stop the others; fails only when none got it.
   * The log says where it went (the screens never name a device).
   */
  async sendEach(what, phones, send) {
    let sent = 0;
    let last = null;
    for (const target of phones) {
      try {
        await send(target);
        sent++;
        this.log.info(`${what}: enviado para notify.${target}`);
      } catch (err) {
        last = err;
        this.log.warn(`${what}: notify.${target} falhou (${err.message})`);
      }
    }
    if (!sent) throw last;
    return { sent };
  }

  async sendAlerts() {
    if (!this.index || !this.ha.ready) return;
    const { meds: on, late } = this.settings();
    if (!on) return;
    const caregivers = this.carePhones();
    const now = Date.now();
    for (const m of [...(this.ontem || []), ...this.index.meds]) {
      if (m.taken || !m.alert) continue;
      const start = msOf(m.start);
      const sent = this.store.data.sent[m.key] || {};
      const own = this.phonesOf(m.who);
      // CR-N01: o que toca no silencioso avisa de novo mesmo sem o Se não tomar, meia hora depois
      const after = late || (m.alto ? 30 : 0);
      const lateMs = after * 60000;
      if (!this.store.wasSent(m.key, "on", now) && now >= start && now - start < Math.max(Math.min(lateMs, 2 * 3600 * 1000), 30 * 60000)) {
        await this.notify(m, own.length ? own : caregivers, "on");
      } else if (sent.snooze_until && now >= Date.parse(sent.snooze_until)) {
        delete sent.snooze_until;
        const again = await this.notify(m, own.length ? own : caregivers, "snoozed");
        if (again) sent.snooze_until = new Date(now + 60000).toISOString();
      } else if (after > 0 && !this.store.wasSent(m.key, "late", now) && !sent.snooze_until && now >= start + lateMs && now - start < lateMs + 3 * 3600 * 1000) {
        await this.notify(m, [...new Set([...own, ...caregivers])], "late");
      }
    }
  }

  /** Devolve true quando nenhum celular recebeu e ainda vale tentar de novo (o received do store.js). */
  async notify(m, targets, stage) {
    this.store.markSent(m.key, stage, targets);
    if (!targets.length) return false;
    let received = 0;
    const h = hashOf(m.key);
    const late = stage === "late";
    // CR-N01 (Tocar no silencioso): o primeiro aviso vem como sempre; o seguinte, o do Adiar e o do atraso, toca como um despertador. No iPhone é o
    // aviso crítico; no Android, o canal do alarme (cada celular só olha o seu)
    const topEdge = !!m.alto && stage !== "on";
    const who = m.who ? `${m.who} · ` : "";
    const title = late ? `⚠️ ${m.summary} atrasado` : `💊 ${m.summary}`;
    const message = late
      ? `${m.who || "Alguém"} ainda não tomou o das ${m.time} (${howLongAgo(Date.now() - msOf(m.start))}).${m.dose ? ` Dose: ${m.dose}.` : ""}`
      : `${who}${m.dose ? `${m.dose} · ` : ""}${m.time}`;
    const url = ingressUrl();
    const data = {
      tag: `cronologia-${h}`,
      group: "cronologia-remedios",
      channel: topEdge ? "alarm_stream" : "Remédios",
      importance: "high",
      priority: "high",
      ttl: 0,
      sticky: "true",
      actions: [
        { action: `CRONOLOGIA_TOMEI_${h}`, title: "Tomei" },
        { action: `CRONOLOGIA_ADIAR_${h}`, title: `Adiar ${snoozeSaid(this.snooze())}` },
      ],
      push: topEdge ? { "interruption-level": "critical", sound: { name: "default", critical: 1, volume: 1 } } : { "interruption-level": "time-sensitive" },
      ...(url ? { url, clickAction: url } : {}),
    };
    for (const target of targets) {
      try {
        await this.ha.send({ type: "call_service", domain: "notify", service: target, service_data: ofApp({ title, message, data }) });
        received++;
        this.log.info(`Aviso (${stage}) de ${m.summary} ${m.time} para ${target}`);
      } catch (err) {
        this.log.warn(`Aviso para ${target} falhou: ${err.message}`);
      }
    }
    return this.store.received(m.key, received, stage);
  }

  /** Removes the alert of a dose from every phone that got it. */
  async clearAlert(key) {
    const sent = this.store.data.sent[key];
    if (!sent || !sent.targets || !sent.targets.length) return;
    for (const tag of [key, ...(sent.era || [])].map((k) => `cronologia-${hashOf(k)}`)) {
      for (const target of sent.targets) {
        await this.ha.send({ type: "call_service", domain: "notify", service: target, service_data: { message: "clear_notification", data: { tag } } }).catch(() => {});
      }
    }
  }

  /**
   * The test alert looks like a real one, buttons included. Tapping a button
   * comes back here (mobile_app_notification_action) and the phone gets a
   * confirmation, so the whole round trip is tested.
   */
  async testAlert(person) {
    const phones = this.phonesOf(String(person || ""));
    if (!phones.length) throw coded("no_phone", `Sem celular para ${person || "ninguém"}`);
    for (const target of phones) this.testNames.set(target, String(person));
    return this.sendEach(`Teste do aviso para ${person}`, phones, (target) => this.sendTest(target));
  }

  async sendTest(target) {
    const url = ingressUrl();
    await this.ha.send({
      type: "call_service",
      domain: "notify",
      service: target,
      service_data: ofApp({
        title: "💊 Teste do aviso",
        message: "Assim chega o aviso do remédio. Toque em Tomei para conferir se o botão chega ao CronologIA.",
        data: {
          tag: "cronologia-teste",
          channel: "Remédios",
          importance: "high",
          priority: "high",
          ttl: 0,
          actions: [
            { action: `CRONOLOGIA_TESTE_TOMEI_${target}`, title: "Tomei" },
            { action: `CRONOLOGIA_TESTE_ADIAR_${target}`, title: `Adiar ${snoozeSaid(this.snooze())}` },
          ],
          push: { "interruption-level": "time-sensitive" },
          ...(url ? { url, clickAction: url } : {}),
        },
      }),
    });
  }

  /** Avisa nos celulares das pessoas da casa quando um voo acompanhado nas Férias atrasa, cancela ou ganha portão. Falha quando nenhum recebeu. */
  async notifyFlight(title, message, tag = "cronologia-voo") {
    const peopleList = [...new Set([...[...this.persons.values()].map((p) => p.name), ...this.settings().caregivers])].filter(Boolean);
    const targets = [...new Set(peopleList.flatMap((n) => this.ownPhones(n)))];
    if (!targets.length) return 0;
    const url = ingressUrl();
    let [received, last] = [0, null];
    for (const target of targets) {
      await this.ha
        .send({
          type: "call_service",
          domain: "notify",
          service: target,
          service_data: ofApp({
            title,
            message,
            data: {
              tag,
              group: "cronologia-voos",
              channel: "Férias",
              importance: "high",
              priority: "high",
              ttl: 0,
              ...(url ? { url, clickAction: url } : {}),
            },
          }),
        })
        .then(() => received++)
        .catch((err) => ((last = err), this.log.warn(`Aviso de voo para ${target}: ${err.message}`)));
    }
    if (!received) throw last;
    return received;
  }

  /** A button of the test alert was tapped: confirm on that phone and on the app screen. */
  async onTestAction(kind, target) {
    this.log.info(`Teste do aviso: botão ${kind === "TOMEI" ? "Tomei" : "Adiar"} tocado em ${target}`);
    this.lastTest = { person: this.testNames.get(target) || "", action: kind === "TOMEI" ? "tomei" : "adiar", at: Date.now() };
    this.changed();
    const message =
      kind === "TOMEI"
        ? "O botão Tomei chegou ao CronologIA. Os avisos de remédio estão prontos neste celular."
        : `O botão Adiar chegou ao CronologIA. Num aviso de verdade, ele avisa de novo em ${snoozeSaid(this.snooze()).replace(/min$/, "minutos")}.`;
    await this.ha
      .send({ type: "call_service", domain: "notify", service: target, service_data: ofApp({ title: "✅ Funcionou", message, data: { tag: "cronologia-teste", channel: "Remédios", ttl: 0 } }) })
      .catch((err) => this.log.warn(`Confirmação do teste para ${target} falhou: ${err.message}`));
  }

  /**
   * 1.234.0 (Lembrar alguém): a rotina ou manutenção que falta: {nome, mais: «Para hoje às 10:00»}; null, a feita, a pulada e a
   * que saiu da agenda; undefined, com o calendário dela ainda por ler.
   */
  toRemember(key) {
    const o = this.findOccurrence(key);
    if (!o) return this.leu(this.trocas.chave(key).split("|")[0]) ? null : undefined;
    const c = this.marcaDe(o);
    if (!["rotina", "manutencao"].includes(o.k.kind) || (c && !c.part)) return null;
    const today = startOfDay(new Date());
    const day = startOfDay(new Date(o.start));
    const n = Math.round((day - today) / DAY);
    const when = { "-1": "ontem", 0: "hoje", 1: "amanhã" }[n] || `${pad(day.getDate())}/${pad(day.getMonth() + 1)}`;
    return { nome: o.raw.summary || "", mais: `${n < 0 ? "Era para" : "Para"} ${when}${o.allDay || o.k.period ? "" : ` às ${hm(o.start)}`}` };
  }
};
