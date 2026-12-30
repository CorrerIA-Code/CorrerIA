// O primeiro import do server.js: recebe os dados do app antigo antes de qualquer módulo abrir os daqui.
import { receive } from "./shared/moved-app.js";

receive(process.env.DATA_DIR || "/data", process.env.SHARE_DIR || "/share/memoria", "memoria");
