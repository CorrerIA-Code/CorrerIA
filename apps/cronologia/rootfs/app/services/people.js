// As pessoas e os pets da casa: quem é o usuário do Home Assistant, os celulares de cada um, quem cuida e a cor.
import { foldText } from "./kinds.js";
import { scoreSettings } from "./score.js";
import { trackerDevices, trackerPhones } from "../shared/phones.js";
import { calendarsWithColor, peopleColors } from "../helpers/colors.js";

export const People = (Base) => class extends Base {
  /** People (person.*) and the phones that can get alerts (notify.mobile_app_*). */
  async loadPeople() {
    const [states, services] = await Promise.all([this.ha.send({ type: "get_states" }), this.ha.send({ type: "get_services" })]);
    this.persons.clear();
    for (const st of states || []) {
      if (!/^person\.[a-z0-9_]+$/.test(st.entity_id)) continue;
      const a = st.attributes || {};
      this.persons.set(st.entity_id, { id: st.entity_id, name: a.friendly_name || st.entity_id.slice(7), user_id: a.user_id || null, trackers: Array.isArray(a.device_trackers) ? a.device_trackers : [] });
    }
    this.tempo.estados(states);
    this.targets = new Set(Object.keys((services && services.notify) || {}).filter((s) => /^mobile_app_[a-z0-9_]+$/.test(s)));
    // the device of each tracker (its phone is named after the device, not after the tracker)
    this.trackerDevices = await trackerDevices(this.ha);
    this.migratePhones();
    this.changed();
  }

  /**
   * Before 1.54.0 a phone was picked here (each person's, and those of Quem cuida). The apps look at the person,
   * never at a device: a phone picked for someone becomes the person whose phone it is (Quem cuida of that one,
   * or nothing when it was their own), once, with the people of Home Assistant known.
   */
  migratePhones() {
    if (!this.persons.size) return;
    const app = this.store.data.app;
    const a = app.alerts || {};
    const legacy = (v) => /^mobile_app_[a-z0-9_]+$/.test(v || "");
    const care = Array.isArray(a.caregivers) ? a.caregivers : [];
    const people = app.people || {};
    if (!care.some(legacy) && !Object.values(people).some((v) => v && v.notify)) return;
    const owner = (target) => {
      const p = [...this.persons.values()].find((x) => this.ownPhones(x.name).includes(target));
      return p ? p.name : null;
    };
    const names = [];
    for (const c of care) {
      const n = legacy(c) ? owner(c) : c;
      if (n && !names.some((x) => foldText(x) === foldText(n))) names.push(n);
    }
    const next = {};
    for (const [n, v] of Object.entries(people)) {
      const { notify, ...rest } = v || {};
      const who = notify && !this.ownPhones(n).includes(notify) ? owner(notify) : null;
      next[n] = who && foldText(who) !== foldText(n) ? { ...rest, care: who } : rest;
    }
    this.store.setApp({ alerts: { ...a, caregivers: names }, people: next });
    this.log.info("Avisos: os celulares escolhidos viraram as pessoas donas deles");
    if (this.onPrefs) this.onPrefs();
  }

  /** Name of the person using the app (by the Home Assistant user behind ingress). */
  personOfUser(userId, displayName) {
    const byId = userId && [...this.persons.values()].find((p) => p.user_id === userId);
    if (byId) return byId.name;
    const first = foldText(displayName).split(" ")[0];
    const byName = first && [...this.persons.values()].find((p) => foldText(p.name).split(" ")[0] === first);
    return byName ? byName.name : (displayName || "").trim().split(/\s+/)[0] || "";
  }

  /** Quem encostou o celular na etiqueta: a pessoa do aparelho ou, sem ela, a do usuário do Home Assistant; "" não sei. */
  whoTouched(device, userId) {
    const folks = [...this.persons.values()];
    const ofDevice = (t) => ((this.trackerDevices && this.trackerDevices.get(t)) || {}).id === device;
    const p = (device && folks.find((x) => x.trackers.some(ofDevice))) || (userId && folks.find((x) => x.user_id === userId));
    return p ? p.name : "";
  }

  /** Marked as a pet in Mais › Avisos. */
  isPet(name) {
    const people = this.store.data.app.people || {};
    const key = Object.keys(people).find((n) => foldText(n) === foldText(name));
    return !!(key && people[key].pet);
  }

  /** O perfil guardado para a pessoa ou o pet (mulher, homem, criança, cachorro, gato, outro). */
  profileOf(name) {
    const people = this.store.data.app.people || {};
    const key = Object.keys(people).find((n) => foldText(n) === foldText(name));
    return (key && people[key].perfil) || "";
  }

  /** The phones of a person: the mobile apps among the device trackers of their person in Home Assistant. */
  ownPhones(name) {
    if (!name) return [];
    const p = [...this.persons.values()].find((x) => foldText(x.name) === foldText(name) || foldText(x.name).split(" ")[0] === foldText(name));
    return p ? this.phonesOfPerson(p) : [];
  }

  /** Os celulares de uma pessoa do Home Assistant, sem passar pelo nome. */
  phonesOfPerson(p) {
    return trackerPhones(p.trackers, this.targets, this.trackerDevices);
  }

  /** Who gets the alerts of one without a phone (a pet, a child), chosen in Mais › Avisos: a person, or "" (Quem cuida). */
  careOf(name) {
    const people = this.store.data.app.people || {};
    const key = Object.keys(people).find((n) => foldText(n) === foldText(name));
    return (key && people[key].care) || "";
  }

  /** Where the alerts of a person go: their phones; without one, the phones of the person chosen to get them. */
  phonesOf(name) {
    const own = this.ownPhones(name);
    if (own.length || !name) return own;
    const care = this.careOf(name);
    return care && foldText(care) !== foldText(name) ? this.ownPhones(care) : [];
  }

  /** Quem cuida (Mais › Avisos): people; their phones get the late alerts and those of whoever has no phone. */
  carePhones() {
    return [...new Set(this.settings().caregivers.flatMap((n) => this.ownPhones(n)))];
  }

  /** The people of Mais › Avisos: no device here, only whether a phone gets their alerts (phone: their own). */
  peopleInfo(names) {
    const all = new Map();
    for (const p of this.persons.values()) all.set(foldText(p.name), { name: p.name, person: p.id });
    for (const n of Object.keys(this.store.data.app.people || {})) if (!all.has(foldText(n))) all.set(foldText(n), { name: n, person: null });
    for (const n of names) if (n && !all.has(foldText(n))) all.set(foldText(n), { name: n, person: null });
    const list = [...all.values()]
      .map((p) => ({ ...p, pet: !p.person && this.isPet(p.name), perfil: this.profileOf(p.name) || null, phone: this.ownPhones(p.name).length > 0, care: this.careOf(p.name) || null, reach: this.phonesOf(p.name).length > 0 }))
      .sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
    // A cor de cada um (a escolhida em Mais › Família; sem ela, a do calendário; sem calendário, a livre)
    const colors = this.peopleColors(list.map((p) => p.name));
    return list.map((p) => ({ ...p, cor: colors.get(foldText(p.name)) }));
  }

  /** Map nome dobrado → id da paleta (helpers/colors.js), com os calendários visíveis e quem joga o placar primeiro. */
  peopleColors(names) {
    const app = this.store.data.app;
    const states = typeof this.calState === "function" ? this.calState() : null;
    const cals = calendarsWithColor(states || new Map(), this.calReg() || {}, this.store.data.calendars).filter((c) => !c.hidden);
    return peopleColors({ nomes: names, people: app.people || {}, cals, primeiro: scoreSettings(app).participants });
  }

  /** As pessoas e os pets de Mais › Família com a cor, para o `pessoas` do share/cronologia/integracao.json. */
  peopleWithColor() {
    return ((this.index && this.index.people) || []).map((p) => ({ nome: p.name, pet: !!p.pet, cor: p.cor }));
  }
};
