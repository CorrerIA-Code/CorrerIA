// Todo o CSS do app, na ordem em que vale: primeiro o que é igual nos apps em Lit, depois o deste app.
import { unsafeCSS } from "../../vendor/lit-all.min.js";
import { graficosStyles } from "../screens/charts.js";
import { acessoStyles } from "../shared/access.js";
import { memoriaIaStyles } from "../shared/ai-memory.js";
import { buscaStyles } from "../shared/search.js";
import { guardaStyles } from "../shared/unsaved-changes.js";
import { comprasStyles } from "../screens/shopping-list.js";
import { cardapioStyles } from "../screens/week-menu.js";
import { gravarStyles } from "../screens/record.js";
import { fotosStyles } from "../components/photos.js";
import { wifiStyles } from "../screens/wifi.js";
import { dadosAvisoStyles } from "../shared/data-notice.js";
import { comecoStyles } from "../shared/first-steps.js";
import { aboutStyles } from "../shared/about.js";
import { lookStyles } from "../shared/look.js";
import { chatStyles } from "../shared/chat.js";
import { usageStyles } from "../shared/usage-panel.js";
import { equipPickerStyles } from "../shared/equip-picker.js";
import { tonesStyles } from "../shared/styles/tones.js";
import { baseStyles } from "../shared/styles/base.js";
import { shellStyles } from "../shared/styles/shell.js";
import { cardsStyles } from "../shared/styles/cards.js";
import { sheetsStyles } from "../shared/styles/sheets.js";
import { cameraVoiceStyles } from "../shared/styles/camera-voice.js";
import { tasksNotesStyles } from "../shared/styles/tasks-notes.js";
import { calendarNotesStyles } from "../shared/styles/calendar-notes.js";
import { themeStyles } from "./theme.js";
import { shelfStyles } from "./shelf.js";
import { windowsStyles } from "./windows.js";
import { editStyles } from "./edit.js";
import { notebookStyles } from "./notebook.js";
import { writingToolsStyles } from "./writing-tools.js";
import { coversStyles } from "./covers.js";
import { detailsStyles } from "./details.js";

export const appStyles = [
  tonesStyles,
  baseStyles,
  shellStyles,
  cardsStyles,
  sheetsStyles,
  cameraVoiceStyles,
  tasksNotesStyles,
  calendarNotesStyles,
  themeStyles,
  shelfStyles,
  windowsStyles,
  editStyles,
  notebookStyles,
  writingToolsStyles,
  coversStyles,
  detailsStyles,
  aboutStyles,
  graficosStyles,
  unsafeCSS(lookStyles),
  unsafeCSS(chatStyles),
  unsafeCSS(usageStyles),
  unsafeCSS(memoriaIaStyles),
  unsafeCSS(acessoStyles),
  unsafeCSS(buscaStyles),
  unsafeCSS(comprasStyles),
  unsafeCSS(cardapioStyles),
  unsafeCSS(gravarStyles),
  unsafeCSS(fotosStyles),
  unsafeCSS(wifiStyles),
  unsafeCSS(guardaStyles),
  unsafeCSS(dadosAvisoStyles),
  unsafeCSS(comecoStyles),
  unsafeCSS(equipPickerStyles),
];
