// O primeiro import do server.js: recebe os dados do app antigo antes de qualquer módulo abrir os daqui.
import path from "node:path";
import { receber } from "./shared/moved-app.js";

receber(process.env.DATA_DIR || "/data", path.join(process.env.SHARE_DIR || "/share", "cronologia"), "cronologia");
