// Modelos (remédio, conta a pagar, rotina da casa, manutenção) on the screens:
// the Agora panels, the forms, the event sheet facts, the bills of the GerencIA
// app and the "Avisos" settings. Mixed into <cronologia-app>.
import { MarksMixin } from "./marks.js";
import { RoutinePanels } from "./panels.js";
import { CatalogScreen } from "./catalog.js";
import { KindSheet } from "./kind-sheet.js";
import { KindForm } from "./kind-form.js";
import { PeopleMixin } from "../family/people.js";
import { IntegrationsPanels } from "../settings/integrations.js";

export const ModelsMixin = (Base) => MarksMixin(RoutinePanels(CatalogScreen(KindSheet(KindForm(PeopleMixin(IntegrationsPanels(Base)))))));
