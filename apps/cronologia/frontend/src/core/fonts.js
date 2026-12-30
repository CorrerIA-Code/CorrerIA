// The letters of the family (shared/fonts.js) and the Caveat, the handwriting of the notebook pages.
import caveat from "../../fonts/caveat-var.woff2";
import { ensureFonts as common } from "../shared/fonts.js";

export { FONT_BODY, FONT_DISPLAY, FONT_HAND } from "../shared/fonts.js";
export const ensureFonts = () => common([["Caveat", caveat, "400 700"]]);
