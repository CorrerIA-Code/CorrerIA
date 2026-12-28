// O que a câmera dentro do app (shared/camera.js) tem só no ResolvIA. Mixed into <resolvia-panel>.
import { CameraBase } from "../shared/camera.js";

export const CameraMixin = (Base) =>
  class extends CameraBase(Base) {
    get _sheetIA() {
      return "import";
    }
    get _idArquivo() {
      return "rv";
    }
    get _camTexto() {
      return ["página", "páginas", "Enquadre a lista e toque no botão"];
    }

    /** O Tirar foto das fotos da tarefa. */
    _camOutra({ fotos }) {
      return fotos ? { usa: (shots) => this._addTaskShots(shots), escolhe: () => this._taskPhotoInput() } : null;
    }

    _camDoNovo() {
      return this._sheet === "item" && this._form && this._form.mode === "add" && history.state && history.state.rvCam;
    }

    _camDaqui() {
      return (this._sheet === "item" && this._form && this._form.mode === "add") || (this._sheet === "import" && !this._parentSheet);
    }

    _abreIA(como) {
      return como === "daqui" ? this._importDaqui() : this._openImport(null, "pick");
    }
  };
