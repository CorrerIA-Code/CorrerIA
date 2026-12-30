// Todo o CSS do app, na ordem em que vale: primeiro o que é igual nos apps em Lit, depois o deste app.
import { unsafeCSS } from "../../vendor/lit-all.min.js";
import { chartsStyles } from "../screens/charts.js";
import { accessStyles } from "../shared/access.js";
import { aiMemoryStyles } from "../shared/ai-memory.js";
import { searchStyles } from "../shared/search.js";
import { storeStyles } from "../shared/unsaved-changes.js";
import { shoppingStyles } from "../screens/shopping-list.js";
import { mealPlanStyles } from "../screens/week-menu.js";
import { recordStyles } from "../screens/record.js";
import { photosStyles } from "../components/photos.js";
import { wifiStyles } from "../screens/wifi.js";
import { noticeDataStyles } from "../shared/data-notice.js";
import { beginningStyles } from "../shared/first-steps.js";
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
import { partsStyles } from "../shared/styles/parts.js";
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
  partsStyles,
  themeStyles,
  shelfStyles,
  windowsStyles,
  editStyles,
  notebookStyles,
  writingToolsStyles,
  coversStyles,
  detailsStyles,
  aboutStyles,
  chartsStyles,
  unsafeCSS(lookStyles),
  unsafeCSS(chatStyles),
  unsafeCSS(usageStyles),
  unsafeCSS(aiMemoryStyles),
  unsafeCSS(accessStyles),
  unsafeCSS(searchStyles),
  unsafeCSS(shoppingStyles),
  unsafeCSS(mealPlanStyles),
  unsafeCSS(recordStyles),
  unsafeCSS(photosStyles),
  unsafeCSS(wifiStyles),
  unsafeCSS(storeStyles),
  unsafeCSS(noticeDataStyles),
  unsafeCSS(beginningStyles),
  unsafeCSS(equipPickerStyles),
];
