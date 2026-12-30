// As pessoas cadastradas só no site ([{id, nome, admin}]) entram no que o Home Assistant responde aos apps: para eles, são pessoas da casa
// como as outras. Os aparelhos que recebem os avisos do site (notices.js) entram como celulares de cada pessoa, a do site ou a de lá.
export const personOf = (p) => `person.site_${p.id.slice(0, 8)}`;

const BY = {
  "config/auth/list": (l, folks) => [...l, ...folks.map((p) => ({ id: p.id, username: null, name: p.nome, is_owner: false, is_active: true, local_only: false, system_generated: false, group_ids: [p.admin ? "system-admin" : "system-users"], credentials: [] }))],
  "person/list": (d, folks) => ({ ...d, storage: [...(d.storage || []), ...folks.map((p) => ({ id: personOf(p).slice(7), name: p.nome, user_id: p.id, device_trackers: [] }))] }),
  get_states: (l, folks) => [...l, ...folks.map((p) => ({ entity_id: personOf(p), state: "unknown", attributes: { friendly_name: p.nome, user_id: p.id, id: personOf(p).slice(7), device_trackers: [], editable: false }, last_changed: "2026-01-01T00:00:00+00:00", last_updated: "2026-01-01T00:00:00+00:00" }))],
};

export const withPeople = (kind, result, folks) => (folks.length && result && BY[kind] ? BY[kind](result, folks) : result);

/** O estado de uma pessoa com os rastreadores do site. rastreadores: login → [device_tracker.site_…]. */
export function withDevices(e, trackers) {
  const its = e && String(e.entity_id).startsWith("person.") && e.attributes && trackers.get(e.attributes.user_id);
  return its ? { ...e, attributes: { ...e.attributes, device_trackers: [...(e.attributes.device_trackers || []), ...its] } } : e;
}
