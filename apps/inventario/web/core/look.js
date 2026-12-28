/* Guardar a aparência escolhida. */
import { API } from "../api/server.js";
import { fail } from "../components/toast.js";
import { $, $$, LS, PREVIEW } from "../helpers/format.js";
import { S } from "./state.js";
import { ACCENT0, HOUSE_LOOK, accentDaily, accentOf, applyAccent, houseSet, nearestAccent, pickedAccent, setHOUSE_LOOK } from "./theme.js";

export function setTheme(t) {
  LS.set("theme", t);
  if (t === "light" || t === "dark") document.documentElement.dataset.theme = t;
  else delete document.documentElement.dataset.theme;
  $$('[data-act="theme"]').forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.theme === t)));
}
// a cor do app vale para a casa toda: grava no servidor e guarda a cópia do aparelho (para pintar antes de carregar)
function keepLook() {
  LS.set("accent", pickedAccent());
  LS.set("accentDaily", accentDaily());
}
async function saveLook(patch) {
  const before = { ...HOUSE_LOOK };
  setHOUSE_LOOK({ ...HOUSE_LOOK, ...patch });
  Object.assign(S.settings, patch);
  keepLook();
  const sw = $('[data-input="accent-daily"]');
  if (sw) sw.checked = accentDaily();
  applyAccent(accentOf());
  try { await API.put("api/settings", patch); }
  catch (e) { setHOUSE_LOOK(before); Object.assign(S.settings, before); keepLook(); if (sw) sw.checked = accentDaily(); applyAccent(accentOf()); fail(e); }
}
// escolher uma cor desliga a Cor do dia e fica com ela
export const setAccent = (a) => saveLook({ accent: nearestAccent(a), accent_daily: false });
// ligada, a cor do dia; desligada, a última cor escolhida (ou o Ouro)
export const setAccentDaily = (on) => saveLook({ accent_daily: !!on, accent: pickedAccent() });
// depois de carregar: vale a da casa. Na primeira vez (a casa ainda sem cor), a escolhida neste aparelho passa para a casa.
export function syncLook() {
  const st = S.settings || {};
  setHOUSE_LOOK({ accent: st.accent ?? null, accent_daily: st.accent_daily ?? null });
  if (HOUSE_LOOK.accent == null && HOUSE_LOOK.accent_daily == null && !PREVIEW) {
    const a = LS.get("accent", null), d = LS.get("accentDaily", null);
    if (a != null || d != null) {
      const patch = { accent: nearestAccent(a || ACCENT0), accent_daily: d !== false };
      setHOUSE_LOOK(patch);
      Object.assign(S.settings, patch);
      API.put("api/settings", patch).catch(() => {});
    }
  }
  if (houseSet("accent") || houseSet("accent_daily")) keepLook();
  applyAccent(accentOf());
}
