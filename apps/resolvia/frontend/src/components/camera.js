// O que a câmera dentro do app (shared/camera.js) tem só no ResolvIA. Mixed into <resolvia-panel>.
import { CameraBase } from "../shared/camera.js";

export const CameraMixin = (Base) =>
  class extends CameraBase(Base) {
    get _camText() {
      return ["página", "páginas", "Enquadre a lista e toque no botão"];
    }

    /** O Tirar foto das fotos da tarefa. */
    _camOther({ fotos: photos }) {
      return photos ? { usa: (shots) => this._addTaskShots(shots), escolhe: () => this._taskPhotoInput() } : null;
    }

    _camAgain() {
      return this._sheet === "item" && this._form && this._form.mode === "add" && history.state && history.state.rvCam;
    }

    _camFromHere() {
      return (this._sheet === "item" && this._form && this._form.mode === "add") || (this._sheet === "import" && !this._parentSheet);
    }

    _openIA(how) {
      return how === "daqui" ? this._importFromHere() : this._openImport(null, "pick");
    }
  };
