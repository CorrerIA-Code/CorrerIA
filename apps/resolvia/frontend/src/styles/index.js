// Todo o CSS do app, na ordem em que vale: primeiro o que é igual nos apps em Lit, depois o deste app.
import { aboutStyles } from "../shared/about.js";
import { acessoStyles } from "../shared/access.js";
import { memoriaIaStyles } from "../shared/ai-memory.js";
import { buscaStyles } from "../shared/search.js";
import { guardaStyles } from "../shared/unsaved-changes.js";
import { dadosAvisoStyles } from "../shared/data-notice.js";
import { comecoStyles } from "../shared/first-steps.js";
import { cronoStyles } from "../core/cronologia-tasks.js";
import { comoSeFazStyles } from "../shared/how-to.js";
import { usageStyles } from "../shared/usage-panel.js";
import { equipPickerStyles } from "../shared/equip-picker.js";
import { lookStyles } from "../shared/look.js";
import { unsafeCSS } from "../../vendor/lit-all.min.js";
import { chartStyles } from "../screens/charts.js";
import { chatStyles } from "../shared/chat.js";
import { calendarStyles } from "../shared/calendar.js";
import { estilosMarca } from "../shared/date-in-name.js";
import { tonesStyles } from "../shared/styles/tones.js";
import { baseStyles } from "../shared/styles/base.js";
import { shellStyles } from "../shared/styles/shell.js";
import { cardsStyles } from "../shared/styles/cards.js";
import { sheetsStyles } from "../shared/styles/sheets.js";
import { cameraVoiceStyles } from "../shared/styles/camera-voice.js";
import { tasksCalendarStyles } from "../shared/styles/tasks-calendar.js";
import { tasksNotesStyles } from "../shared/styles/tasks-notes.js";
import { themeStyles } from "./theme.js";
import { listsStyles } from "./lists.js";
import { listDetailStyles } from "./list-detail.js";
import { itemsStyles } from "./items.js";
import { editItemStyles } from "./edit-item.js";
import { importStyles } from "./import.js";
import { settingsStyles } from "./settings.js";
import { wideScreensStyles } from "./wide-screens.js";
import { detailsStyles } from "./details.js";

export const appStyles = [
  tonesStyles,
  baseStyles,
  shellStyles,
  cardsStyles,
  sheetsStyles,
  cameraVoiceStyles,
  tasksCalendarStyles,
  tasksNotesStyles,
  themeStyles,
  listsStyles,
  listDetailStyles,
  itemsStyles,
  editItemStyles,
  importStyles,
  settingsStyles,
  wideScreensStyles,
  detailsStyles,
  aboutStyles,
  unsafeCSS(usageStyles),
  unsafeCSS(lookStyles),
  unsafeCSS(equipPickerStyles),
  unsafeCSS(chatStyles),
  unsafeCSS(chartStyles),
  unsafeCSS(calendarStyles),
  unsafeCSS(estilosMarca({ cor: "var(--rv-accent-soft)", fundo: "var(--rv-bg)", canto: "var(--rv-r-ctl)" })),
  unsafeCSS(memoriaIaStyles),
  unsafeCSS(acessoStyles),
  unsafeCSS(buscaStyles),
  unsafeCSS(guardaStyles),
  unsafeCSS(dadosAvisoStyles),
  unsafeCSS(comecoStyles),
  unsafeCSS(cronoStyles),
  unsafeCSS(comoSeFazStyles),
];
