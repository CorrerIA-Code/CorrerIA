// O que a câmera dentro do app (shared/camera.js) tem só no MemorIA. Mixed into <memoria-app>.
import { CameraBase } from "../shared/camera.js";
import { HouseNumbers } from "../shared/number-options.js";

export const CameraMixin = (Base) =>
  class extends HouseNumbers(CameraBase(Base)) {
    get _camText() {
      return ["página", "páginas", "Enquadre a anotação e toque no botão"];
    }

    /** As fotos vão para dentro de uma folha (photos.js). */
    _camOther({ folha: sheet }) {
      return sheet ? { usa: (shots) => this._putPhotosOnSheet(shots, sheet), escolhe: () => this._chooseSheetPhoto(sheet) } : null;
    }
    _camSide({ folha: sheet }) {
      return sheet ? this._photoSide() : 0;
    }

    /** O navegador não deixa usar a câmera: direto para a escolha da foto. */
    _camWithoutCamera(another, chat) {
      if (another) return another.escolhe();
      if (chat) return this._chatAttach("fotos");
      this._pickFiles("scan");
    }

    _camFromHere() {
      return this._sheet === "new";
    }

    _openIA() {
      return this._openNew("pick");
    }
  };
