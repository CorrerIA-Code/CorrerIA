"""A rádio pela Conversa, pelo WhatsApp, pelo Telegram e pelo conector MCP: procurar, tocar, parar, o volume e as favoritas, com as funções da tela Rádio."""
import re

import context
from services import radio
from shared.text import fold_keep_spaces

SCREENS = ("tela", "tela cheia", "na tela", "painel", "monitor")
_WHERE = {"type": "string", "description": "O nome da caixa de som, ou «tela» para a Tela cheia que está aberta."}
RADIOS_F = {"nome": "radios", "titulo": "Rádios", "grava": False, "apaga": False, "de_fora": True,
            "descricao": "As rádios favoritas da casa, as caixas de som em que dá para tocar e o que toca em cada uma. Com procurar, as rádios da internet com esse nome, cidade ou gênero.",
            "entrada": {"type": "object", "properties": {"procurar": {"type": "string", "maxLength": 60, "description": "O nome, a cidade ou o gênero: «jazz», «Curitiba»."}}, "additionalProperties": False}}
PLAY_F = {"nome": "tocar_radio", "titulo": "Tocar rádio", "grava": False, "apaga": False, "age": True,
          "descricao": "Toca uma rádio numa caixa de som da casa ou na Tela cheia: «toca a rádio tal na cozinha». Também muda o volume da que está tocando, sem a radio. "
                       "Sem onde, toca na única caixa que há; com mais de uma, pergunte onde.",
          "entrada": {"type": "object", "properties": {
              "radio": {"type": "string", "maxLength": 80, "description": "O nome da rádio, como a pessoa falou, ou o id de correria_radios."}, "onde": _WHERE,
              "volume": {"type": "integer", "minimum": 0, "maximum": 100}}, "additionalProperties": False}}
STOP_F = {"nome": "parar_radio", "titulo": "Parar a rádio", "grava": False, "apaga": False, "age": True,
          "descricao": "Para a rádio que o CorrerIA pôs para tocar: numa caixa, na Tela cheia ou, sem onde, em todo lugar.",
          "entrada": {"type": "object", "properties": {"onde": _WHERE}, "additionalProperties": False}}
FAVORITE_F = {"nome": "favoritar_radio", "titulo": "Favoritar rádio", "grava": True, "apaga": False,
              "descricao": "Põe uma rádio nas favoritas da casa ou, com tirar, tira de lá.",
              "entrada": {"type": "object", "properties": {"radio": {"type": "string", "maxLength": 80, "description": "O nome da rádio ou o id de correria_radios."}, "tirar": {"type": "boolean"}},
                          "required": ["radio"], "additionalProperties": False}}


def safe_name(station):
    """O nome da estação foi escrito por alguém na internet: para a IA vai curto e só com letras, números e o que um nome de rádio tem."""
    return " ".join(re.sub(r"[^\w .,&+'/()-]", " ", station["name"]).split())[:50]


def _line(station):
    return f"- {safe_name(station)}" + (f" · {station['state'][:40]}" if station["state"] else "") + (f" · {', '.join(station['tags'])}" if station["tags"] else "") + f". id: {station['id']}"


def _boxes():
    """As caixas da casa. Sem a resposta do Home Assistant, a Tela cheia aberta ainda pode tocar."""
    try:
        return context.RADIO.speakers()
    except radio.RadioError:
        if context.RADIO.is_screen_open():
            return []
        raise


def _find(said):
    said = str(said or "").strip()
    return context.RADIO.find(said) if radio.radio_browser.UUID_RE.fullmatch(said) else context.RADIO.by_name(said)


def _where(said, boxes):
    """A caixa que a pessoa disse, ou None para a Tela cheia."""
    said = fold_keep_spaces(said or "").strip()
    names = ", ".join(b["name"] for b in boxes)
    if said in SCREENS:
        if not context.RADIO.is_screen_open():
            raise radio.RadioError("Nenhuma Tela cheia está aberta agora." + (f" As caixas da casa: {names}." if names else ""))
        return None
    if said:
        found = [b for b in boxes if fold_keep_spaces(b["name"]) == said] or [b for b in boxes if said in fold_keep_spaces(b["name"]) or fold_keep_spaces(b["name"]) in said]
        if len(found) != 1:
            raise radio.RadioError((f"Mais de uma caixa com «{said}»: {', '.join(b['name'] for b in found)}." if found else f"Não achei a caixa «{said}».") + (f" As da casa: {names}." if names else " A casa não tem caixa que toque rádio."))
        return found[0]
    if len(boxes) == 1 and not context.RADIO.is_screen_open():
        return boxes[0]
    if not boxes and context.RADIO.is_screen_open():
        return None
    raise radio.RadioError(f"Pergunte onde tocar: {names}{' ou na tela' if context.RADIO.is_screen_open() else ''}." if boxes else "A casa não tem caixa que toque rádio, e nenhuma Tela cheia está aberta. Pelo CorrerIA, a pessoa ouve em Mais › Rádio.")


def list_radios(args):
    said = str(args.get("procurar") or "").strip()
    if said:
        found = context.RADIO.search(said)[:15]
        return "\n".join([f"Rádios com «{said[:60]}», das mais ouvidas para as menos:", *map(_line, found)]) if found else f"Não achei nenhuma rádio com «{said[:60]}»."
    now = context.RADIO.screen()
    boxes = [f"- {b['name']}" + (" (sem rede)" if b["off"] else f": tocando {safe_name(b['station'])}" if b["station"] else "") for b in now["boxes"]]
    return "\n".join(["Favoritas da casa:", *(list(map(_line, now["favorites"])) or ["- nenhuma"]), "Caixas de som:", *(boxes or [f"- {now['problem'] or 'nenhuma que toque rádio'}"])])


def play(args):
    boxes, volume = _boxes(), args.get("volume")
    if not args.get("radio"):
        return _volume(args, boxes)
    box = _where(args.get("onde"), boxes)
    played = context.RADIO.play(_find(args["radio"])["id"], box["id"] if box else "")
    if box:
        if volume is not None:
            context.RADIO.volume(box["id"], volume)
        return f"Tocando {safe_name(played['station'])} em {box['name']}."
    context.RADIO.ask_screen(station=played["station"], browser=played["browser"], **({"volume": volume} if volume is not None else {}))
    return f"Pedi para a Tela cheia tocar {safe_name(played['station'])}."


def _volume(args, boxes):
    if args.get("volume") is None:
        raise radio.RadioError("Diga qual rádio tocar.")
    playing = [b for b in boxes if b["station"]]
    box = playing[0] if not args.get("onde") and len(playing) == 1 else _where(args.get("onde"), boxes)
    if not box:
        context.RADIO.ask_screen(volume=args["volume"])
        return f"Volume da Tela cheia em {args['volume']}%."
    context.RADIO.volume(box["id"], args["volume"])
    return f"Volume de {box['name']} em {args['volume']}%."


def stop(args):
    boxes = _boxes()
    if args.get("onde"):
        box = _where(args["onde"], boxes)
        if box:
            context.RADIO.stop(box["id"])
            return f"Parei a rádio em {box['name']}."
        context.RADIO.ask_screen(stop=True)
        return "Pedi para a Tela cheia parar a rádio."
    playing = [b for b in boxes if b["station"]]
    for box in playing:
        context.RADIO.stop(box["id"])
    if context.RADIO.is_screen_open():
        context.RADIO.ask_screen(stop=True)
        playing.append({"name": "Tela cheia"})
    return f"Parei a rádio em {', '.join(b['name'] for b in playing)}." if playing else "Nenhuma rádio está tocando pelo CorrerIA."


def favorite(args):
    station, out = _find(args.get("radio")), args.get("tirar") is True
    context.RADIO.favorite(station["id"], not out)
    return f"{safe_name(station)} {'saiu das' if out else 'está nas'} favoritas da casa."


TOOLS = ((RADIOS_F, list_radios), (PLAY_F, play), (STOP_F, stop), (FAVORITE_F, favorite))
