// O que a câmera dentro do app (shared/camera.js) tem só no CronologIA. Mixed into <cronologia-app>.
import { CameraBase } from "../shared/camera.js";

export const CameraMixin = (Base) =>
  class extends CameraBase(Base) {
    get _camText() {
      return ["foto", "fotos", "Enquadre o convite ou o cartão e toque no botão"];
    }

    _camAgain() {
      return this._brings() && (this._dialog || (history.state && history.state.rvCam));
    }

    _camFromHere() {
      return this._brings() || (this._sheet === "import" && !this._parentSheet);
    }

    _openIA(how) {
      return how === "daqui" ? this._importFromHere() : this._openImport("pick");
    }

    /**
     * The entry of the camera in the history. From the clip of the Conversa, the entry of the menu of the clip (rvOver, put on the tap that opened
     * it) becomes the camera's: before, the camera went on top of it, and on Pronto the Voltar of the camera and then the one of the menu took the
     * Conversa along (the photo was lost with it).
     */
    _camEntry(chat) {
      if (this._dialog) return; // The window of the CorrerIA puts no entries (the X of the camera closes it)
      try {
        const st = history.state || {};
        if (chat && st.rvOver) {
          const { rvOver, ...rest } = st;
          history.replaceState({ ...rest, rvCam: true }, "");
        } else history.pushState({ ...st, rvCam: true }, "");
      } catch {
        /* ignore */
      }
    }
  };
