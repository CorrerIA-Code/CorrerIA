// Todo o CSS do app, na ordem em que vale: primeiro o que é igual nos apps em Lit, depois o deste app.
import { unsafeCSS } from "../../vendor/lit-all.min.js";
import { usageStyles } from "../shared/usage-panel.js";
import { equipPickerStyles } from "../shared/equip-picker.js";
import { lookStyles } from "../shared/look.js";
import { calendarStyles } from "../shared/calendar.js";
import { brandStyles } from "../shared/date-in-name.js";
import { aiMemoryStyles } from "../shared/ai-memory.js";
import { searchStyles } from "../shared/search.js";
import { storeStyles } from "../shared/unsaved-changes.js";
import { noticeDataStyles } from "../shared/data-notice.js";
import { accessStyles } from "../shared/access.js";
import { beginningStyles } from "../shared/first-steps.js";
import { chatStyles } from "../shared/chat.js";
import { memoriaStyles } from "../screens/now/memoria-card.js";
import { nowSummaryStyles } from "../screens/now/now-summary.js";
import { attachmentsStyles } from "../screens/routines/attachments-ui.js";
import { medInfoStyles } from "../screens/routines/medicine-info-ui.js";
import { howToStyles } from "../shared/how-to.js";
import { aboutStyles } from "../shared/about.js";
import { tonesStyles } from "../shared/styles/tones.js";
import { baseStyles } from "../shared/styles/base.js";
import { shellStyles } from "../shared/styles/shell.js";
import { cardsStyles } from "../shared/styles/cards.js";
import { sheetsStyles } from "../shared/styles/sheets.js";
import { cameraVoiceStyles } from "../shared/styles/camera-voice.js";
import { tasksCalendarStyles } from "../shared/styles/tasks-calendar.js";
import { calendarNotesStyles } from "../shared/styles/calendar-notes.js";
import { partsStyles } from "../shared/styles/parts.js";
import { themeStyles } from "./theme.js";
import { windowsStyles } from "./windows.js";
import { settingsStyles } from "./settings.js";
import { wideScreensStyles } from "./wide-screens.js";
import { nowEventsStyles } from "./now-events.js";
import { ticketsStyles } from "./tickets.js";
import { calendarPageStyles } from "./calendar-page.js";
import { eventSheetStyles } from "./event-sheet.js";
import { routinesStyles } from "./routines.js";
import { billsStockStyles } from "./bills-stock.js";
import { healthStyles } from "./health.js";
import { choresStyles } from "./chores.js";
import { awayStyles } from "./away.js";
import { catalogStyles } from "./catalog.js";
import { peopleStyles } from "./people.js";
import { rewardsStyles } from "./rewards.js";
import { historyStyles } from "./history.js";
import { scoreSettingsStyles } from "./score-settings.js";
import { detailsStyles } from "./details.js";
import { panelStyles } from "./panel.js";
import { panelCardsStyles } from "./panel-cards.js";
import { panelLinesStyles } from "./panel-lines.js";
import { panelWideStyles } from "./panel-wide.js";
import { chartsStyles } from "./charts.js";

export const appStyles = [
  tonesStyles,
  baseStyles,
  shellStyles,
  cardsStyles,
  sheetsStyles,
  cameraVoiceStyles,
  tasksCalendarStyles,
  calendarNotesStyles,
  partsStyles,
  themeStyles,
  windowsStyles,
  settingsStyles,
  wideScreensStyles,
  nowEventsStyles,
  ticketsStyles,
  calendarPageStyles,
  eventSheetStyles,
  routinesStyles,
  billsStockStyles,
  healthStyles,
  choresStyles,
  awayStyles,
  catalogStyles,
  peopleStyles,
  rewardsStyles,
  historyStyles,
  scoreSettingsStyles,
  detailsStyles,
  aboutStyles,
  chartsStyles,
  unsafeCSS(usageStyles),
  unsafeCSS(lookStyles),
  unsafeCSS(calendarStyles),
  unsafeCSS(brandStyles({ cor: "var(--rv-accent-soft)", fundo: "var(--rv-bg)", canto: "var(--rv-r-ctl)" })),
  unsafeCSS(equipPickerStyles),
  unsafeCSS(howToStyles),
  unsafeCSS(chatStyles),
  memoriaStyles,
  panelStyles,
  panelCardsStyles,
  panelLinesStyles,
  panelWideStyles,
  unsafeCSS(aiMemoryStyles),
  unsafeCSS(searchStyles),
  unsafeCSS(storeStyles),
  unsafeCSS(noticeDataStyles),
  unsafeCSS(accessStyles),
  unsafeCSS(beginningStyles),
  nowSummaryStyles,
  attachmentsStyles,
  unsafeCSS(medInfoStyles),
];
