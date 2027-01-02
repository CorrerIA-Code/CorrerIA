/** A name in Japanese, Russian, Ukrainian, Greek or Korean in common letters, for the PDF, which only has ours. What cannot be read letter by
 * letter (Chinese, Japanese with ideograms, Arabic) says its language. The same as other_letters.py. */
const table = (pairs) => Object.fromEntries(pairs.split(" ").map((p) => [p[0], p.slice(1).replace("-", "")]));
const KANA = table("アa イi ウu エe オo カka ガga キki ギgi クku グgu ケke ゲge コko ゴgo サsa ザza シshi ジji スsu ズzu セse ゼze ソso ゾzo タta ダda チchi ヂji ツtsu ヅzu テte デde トto ドdo ナna ニni ヌnu ネne ノno ハha バba パpa ヒhi ビbi ピpi フfu ブbu プpu ヘhe ベbe ペpe ホho ボbo ポpo マma ミmi ムmu メme モmo ヤya ユyu ヨyo ラra リri ルru レre ロro ワwa ヰi ヱe ヲo ンn ヴvu");
const LETTERS = table(
  "аa бb вv гg дd еe ёyo жzh зz иi йy кk лl мm нn оo пp рr сs тt уu фf хkh цts чch шsh щshch ъ- ыy ь- эe юyu яya іi їyi єye ґg ўu " +
    "αa βv γg δd εe ζz ηi θth ιi κk λl μm νn ξx οo πp ρr σs ςs τt υy φf χch ψps ωo",
);
const [FIRST, VOWEL, LAST] = [
  "g kk n d tt r m b pp s ss - j jj ch k t p h",
  "a ae ya yae eo e yeo ye o wa wae oe yo u wo we wi yu eu ui i",
  "- k k k n n n t l k m l l l p l m p p t t ng t t k t p t",
].map((row) => row.split(" ").map((x) => x.replace("-", "")));
const ASIAN = /[\u3040-\u30ff\u3005\u3400-\u9fff\uf900-\ufaff]+(?:[ ・]+[\u3040-\u30ff\u3005\u3400-\u9fff\uf900-\ufaff]+)*/g;
const IDEOGRAM = /[\u3005\u3400-\u9fff\uf900-\ufaff]/;
const SMALL = { ャ: "ya", ュ: "yu", ョ: "yo", ァ: "a", ィ: "i", ゥ: "u", ェ: "e", ォ: "o" };
const capital = (w) => w.slice(0, 1).toUpperCase() + w.slice(1);

/** «ポケモン» becomes «Pokemon». */
function sounds(word) {
  let out = "";
  let twice = false;
  for (let c of word) {
    if (c >= "ぁ" && c <= "ゖ") c = String.fromCodePoint(c.codePointAt(0) + 0x60);
    if (c === "ッ") twice = true;
    else if (SMALL[c]) {
      const base = /[iueo]$/.test(out) ? out.slice(0, -1) : out;
      out = base + (SMALL[c].length === 2 && /(sh|ch|j)$/.test(base) ? SMALL[c].slice(1) : SMALL[c]);
    } else {
      const sound = KANA[c] ?? (c === "・" || c === " " ? " " : "");
      out += (twice ? sound.slice(0, 1) : "") + sound;
      twice = false;
    }
  }
  return out.split(" ").filter(Boolean).map(capital).join(" ");
}

function letter(c) {
  const small = c.toLowerCase();
  const low = small in LETTERS ? small : small.normalize("NFD")[0]; // the Greek accent
  if (low in LETTERS) return c === small ? LETTERS[low] : capital(LETTERS[low]);
  const n = c.codePointAt(0) - 0xac00;
  return n >= 0 && n < 11172 ? FIRST[Math.floor(n / 588)] + VOWEL[Math.floor((n % 588) / 28)] + LAST[n % 28] : c;
}

/** The text with the letters from outside changed. has(ch): does the PDF have this letter? */
export function spell(text, has) {
  const t = text.replace(ASIAN, (word) => (IDEOGRAM.test(word) ? (/[\u3040-\u30ff]/.test(word) ? "(em japonês)" : "(em chinês)") : sounds(word)));
  const unknown = (c) => /\p{L}/u.test(c) && ![...c.normalize("NFKD")].filter((x) => !/\p{M}/u.test(x)).every(has);
  return [...t]
    .map((c) => (has(c) ? c : letter(c)))
    .join("")
    .replace(/./gsu, (c) => (!has(c) && unknown(c) ? "\0" : c))
    .replace(/(?:\0[\0 ]*)?\0/g, "(em outro alfabeto)");
}
