// O primeiro import do server.js: recebe os dados do app antigo antes de qualquer módulo abrir os daqui.
import { receber } from "./shared/moved-app.js";

receber(process.env.DATA_DIR || "/data", process.env.SHARE_DIR || "/share/memoria", "memoria");
