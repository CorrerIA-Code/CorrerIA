// Todo o CSS do app, na ordem em que vale: primeiro o que é igual nos apps em Lit, depois o deste app.
import { unsafeCSS } from "../../vendor/lit-all.min.js";
import { usageStyles } from "../shared/usage-panel.js";
import { equipPickerStyles } from "../shared/equip-picker.js";
import { lookStyles } from "../shared/look.js";
import { calendarStyles } from "../shared/calendar.js";
import { estilosMarca } from "../shared/data-no-nome.js";
import { memoriaIaStyles } from "../shared/memoria-ia.js";
import { buscaStyles } from "../shared/busca.js";
import { guardaStyles } from "../shared/guarda.js";
import { dadosAvisoStyles } from "../shared/dados-aviso.js";
import { acessoStyles } from "../shared/acesso.js";
import { comecoStyles } from "../shared/comeco.js";
import { chatStyles } from "../shared/chat.js";
import { memoriaStyles } from "../screens/now/memoria-card.js";
import { agoraResumoStyles } from "../screens/now/agora-resumo.js";
import { anexosStyles } from "../screens/routines/anexos-ui.js";
import { medInfoStyles } from "../screens/routines/medinfo-ui.js";
import { comoSeFazStyles } from "../shared/como-se-faz.js";
import { aboutStyles } from "../shared/about.js";
import { baseStyles } from "../shared/styles/base.js";
import { shellStyles } from "../shared/styles/shell.js";
import { cardsStyles } from "../shared/styles/cards.js";
import { sheetsStyles } from "../shared/styles/sheets.js";
import { cameraVoiceStyles } from "../shared/styles/camera-voice.js";
import { tasksCalendarStyles } from "../shared/styles/tasks-calendar.js";
import { calendarNotesStyles } from "../shared/styles/calendar-notes.js";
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
  baseStyles,
  shellStyles,
  cardsStyles,
  sheetsStyles,
  cameraVoiceStyles,
  tasksCalendarStyles,
  calendarNotesStyles,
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
  unsafeCSS(estilosMarca({ cor: "var(--rv-accent-soft)", fundo: "var(--rv-bg)", canto: "var(--rv-r-ctl)", letra: "18px", peso: 600 })),
  unsafeCSS(equipPickerStyles),
  unsafeCSS(comoSeFazStyles),
  unsafeCSS(chatStyles),
  memoriaStyles,
  panelStyles,
  panelCardsStyles,
  panelLinesStyles,
  panelWideStyles,
  unsafeCSS(memoriaIaStyles),
  unsafeCSS(buscaStyles),
  unsafeCSS(guardaStyles),
  unsafeCSS(dadosAvisoStyles),
  unsafeCSS(acessoStyles),
  unsafeCSS(comecoStyles),
  agoraResumoStyles,
  anexosStyles,
  unsafeCSS(medInfoStyles),
];
