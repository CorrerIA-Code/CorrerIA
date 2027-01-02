"""Um nome em japonês, russo, ucraniano, grego ou coreano nas letras comuns, para o PDF, que só tem as nossas. O que não dá para ler letra por letra (o chinês e o japonês
escrito com ideogramas, o árabe) diz em que língua está. Só biblioteca padrão. O par em Node: other-letters.js."""
import re
import unicodedata


def _table(pairs):
    return {pair[0]: pair[1:].replace("-", "") for pair in pairs.split()}


KANA = _table("アa イi ウu エe オo カka ガga キki ギgi クku グgu ケke ゲge コko ゴgo サsa ザza シshi ジji スsu ズzu セse ゼze ソso ゾzo タta ダda チchi ヂji ツtsu ヅzu テte デde トto ドdo ナna ニni ヌnu ネne ノno ハha バba パpa ヒhi ビbi ピpi フfu ブbu プpu ヘhe ベbe ペpe ホho ボbo ポpo マma ミmi ムmu メme モmo ヤya ユyu ヨyo ラra リri ルru レre ロro ワwa ヰi ヱe ヲo ンn ヴvu")
LETTERS = _table("аa бb вv гg дd еe ёyo жzh зz иi йy кk лl мm нn оo пp рr сs тt уu фf хkh цts чch шsh щshch ъ- ыy ь- эe юyu яya іi їyi єye ґg ўu "
                 "αa βv γg δd εe ζz ηi θth ιi κk λl μm νn ξx οo πp ρr σs ςs τt υy φf χch ψps ωo")
FIRST, VOWEL, LAST = ([x.replace("-", "") for x in row.split()] for row in (
    "g kk n d tt r m b pp s ss - j jj ch k t p h", "a ae ya yae eo e yeo ye o wa wae oe yo u wo we wi yu eu ui i",
    "- k k k n n n t l k m l l l p l m p p t t ng t t k t p t"))
_KANA, _HAN = "\u3040-\u30ff", "\u3005\u3400-\u9fff\uf900-\ufaff"
_ASIAN = re.compile(rf"[{_KANA}{_HAN}]+(?:[ ・]+[{_KANA}{_HAN}]+)*")
_SMALL = {"ャ": "ya", "ュ": "yu", "ョ": "yo", "ァ": "a", "ィ": "i", "ゥ": "u", "ェ": "e", "ォ": "o"}
_OTHER = re.compile("(?:\0[\0 ]*)?\0")


def _sounds(word):
    """«ポケモン» vira «Pokemon»."""
    out, twice = "", False
    for c in word:
        c = chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c
        if c == "ッ":
            twice = True
        elif c in _SMALL:
            base = out[:-1] if out[-1:] in ("i", "u", "e", "o") else out
            out = base + (_SMALL[c][1:] if len(_SMALL[c]) == 2 and base.endswith(("sh", "ch", "j")) else _SMALL[c])
        else:
            sound = KANA.get(c, " " if c in "・ " else "")
            out, twice = out + (sound[:1] if twice else "") + sound, False
    return " ".join(w[:1].upper() + w[1:] for w in out.split())


def _asian(m):
    word = m[0]
    if re.search(f"[{_HAN}]", word):
        return "(em japonês)" if re.search(f"[{_KANA}]", word) else "(em chinês)"
    return _sounds(word)


def _letter(c):
    low = c.lower()
    low = low if low in LETTERS else unicodedata.normalize("NFD", low)[:1]  # o acento grego
    if low in LETTERS:
        t = LETTERS[low]
        return t if c == c.lower() else t[:1].upper() + t[1:]
    n = ord(c) - 0xAC00
    if 0 <= n < 11172:
        return FIRST[n // 588] + VOWEL[n % 588 // 28] + LAST[n % 28]
    return c


def spell(text, has):
    """O texto com as letras de fora trocadas. has: as letras que o PDF tem."""
    t = _ASIAN.sub(_asian, text)
    t = "".join(c if c in has else _letter(c) for c in t)
    return _OTHER.sub("(em outro alfabeto)", "".join("\0" if c not in has and _unknown(c, has) else c for c in t))


def _unknown(c, has):
    """Uma letra que nem sem o acento o PDF tem."""
    return unicodedata.category(c)[0] == "L" and not has.issuperset(x for x in unicodedata.normalize("NFKD", c) if not unicodedata.combining(x))
