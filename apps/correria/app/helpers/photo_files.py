"""Uma foto (JPEG, PNG ou WebP) sem o que a câmera grava dentro dela: o local, o aparelho, o dia e a miniatura. Só fica o que desenha a imagem, e o lado para onde ela
está virada. Os pontos da foto não mudam: nada é refeito, e o que não se entende não sai daqui."""
import re

MAX_PIXELS = 64_000_000  # uma maior que isto trava a tela de um tablet
# numa parte de JPEG com os pontos, o FF seguido de 00, de FF ou de D0 a D7 ainda é da imagem
NEXT_PART = re.compile(rb"\xff[^\x00\xff\xd0-\xd7]", re.S)
PNG_START = b"\x89PNG\r\n\x1a\n"
PNG_PARTS = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"cICP", b"sBIT", b"pHYs", b"bKGD"}
WEBP_PARTS = {b"VP8 ", b"VP8L", b"ALPH", b"ICCP", b"ANIM", b"ANMF"}
# onde fica o tamanho num JPEG: o começo de cada jeito de guardar os pontos
SIZE_PARTS = {*range(0xC0, 0xD0)} - {0xC4, 0xC8, 0xCC}
ORIENTATION = 0x0112


class NotAPhoto(ValueError):
    """O arquivo não é uma foto que se entenda, ou é grande demais para mostrar."""


def _check_size(width, height):
    if not 0 < width * height <= MAX_PIXELS:
        raise NotAPhoto("o tamanho")


def _read_orientation(exif):
    """Para que lado a foto está virada (1 a 8), do começo do Exif."""
    order = {b"II": "little", b"MM": "big"}.get(exif[:2])
    if not order:
        return 1

    def number(at, size):
        return int.from_bytes(exif[at:at + size], order)
    first = number(4, 4)
    for n in range(min(number(first, 2), 200)):
        at = first + 2 + n * 12
        if number(at, 2) == ORIENTATION:
            turn = number(at + 8, 2)
            return turn if 1 <= turn <= 8 else 1
    return 1


def _orientation_part(turn):
    """Um Exif só com o lado."""
    body = b"Exif\0\0MM\0*\0\0\0\x08\0\x01" + ORIENTATION.to_bytes(2, "big") + b"\0\x03\0\0\0\x01" + bytes((0, turn, 0, 0)) + bytes(4)
    return b"\xff\xe1" + (len(body) + 2).to_bytes(2, "big") + body


def _is_drawing(mark, body):
    """A parte do JPEG que desenha a imagem: as de uso livre (E0 a EF) e o comentário ficam de fora, menos as três que mudam as cores."""
    if 0xE0 <= mark <= 0xEF:
        name = {0xE0: b"JFIF\0", 0xE2: b"ICC_PROFILE\0", 0xEE: b"Adobe"}.get(mark)
        return name is not None and body.startswith(name)
    return mark != 0xFE


def _clean_jpeg(data):
    kept, at, turn, sized = [], 2, 1, False
    while True:
        while data[at:at + 2] == b"\xff\xff":  # os FF de enchimento
            at += 1
        size = int.from_bytes(data[at + 2:at + 4], "big")
        if data[at:at + 1] != b"\xff" or size < 2 or at + 2 + size > len(data):
            raise NotAPhoto("uma parte do JPEG")
        mark, body, end = data[at + 1], data[at + 4:at + 2 + size], at + 2 + size
        if mark == 0xE1 and body.startswith(b"Exif\0\0") and turn == 1:
            turn = _read_orientation(body[6:])
        if mark in SIZE_PARTS:
            _check_size(int.from_bytes(body[3:5], "big"), int.from_bytes(body[1:3], "big"))
            sized = True
        if _is_drawing(mark, body):
            kept.append(data[at:end])
        at = end
        if mark == 0xDA:  # daqui em diante vêm os pontos, até a parte seguinte; o que há depois do fim (outra foto, um vídeo) não sai
            found = NEXT_PART.search(data, at)
            end = found.start() if found else len(data)
            kept.append(data[at:end])
            at = end
            if not found or data[at + 1] == 0xD9:
                if not sized:
                    raise NotAPhoto("um JPEG sem tamanho")
                return b"\xff\xd8" + (_orientation_part(turn) if turn > 1 else b"") + b"".join(kept) + b"\xff\xd9"


def _clean_png(data):
    kept, at = [], len(PNG_START)
    while at + 12 <= len(data):
        kind, end = data[at + 4:at + 8], at + 12 + int.from_bytes(data[at:at + 4], "big")
        if end > len(data) or (not kept and kind != b"IHDR"):
            break
        if not kept:
            _check_size(int.from_bytes(data[at + 8:at + 12], "big"), int.from_bytes(data[at + 12:at + 16], "big"))
        if kind in PNG_PARTS:
            kept.append(data[at:end])
        if kind == b"IEND":
            return PNG_START + b"".join(kept)
        at = end
    raise NotAPhoto("uma parte do PNG")


def _webp_size(kind, body):
    if kind == b"VP8X":
        return int.from_bytes(body[4:7], "little") + 1, int.from_bytes(body[7:10], "little") + 1
    if kind == b"VP8L":
        bits = int.from_bytes(body[1:5], "little")
        return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1
    return int.from_bytes(body[6:8], "little") & 0x3FFF, int.from_bytes(body[8:10], "little") & 0x3FFF


def _clean_webp(data):
    kept, at, sized = [], 12, False
    while at + 8 <= len(data):
        kind, size = data[at:at + 4], int.from_bytes(data[at + 4:at + 8], "little")
        body, end = data[at + 8:at + 8 + size], at + 8 + size + size % 2
        if len(body) < size:
            raise NotAPhoto("uma parte do WebP")
        if not sized and kind in (b"VP8X", b"VP8 ", b"VP8L"):
            _check_size(*_webp_size(kind, body))
            sized = True
        if kind == b"VP8X":  # as marcas de que vêm o Exif e o XMP, apagadas
            kept.append(data[at:at + 8] + bytes((body[0] & ~0x0C,)) + body[1:] + bytes(size % 2))
        elif kind in WEBP_PARTS:
            kept.append(data[at:at + 8] + body + bytes(size % 2))
        at = end
    if not sized or not any(k[:4] in (b"VP8 ", b"VP8L", b"ANMF") for k in kept):
        raise NotAPhoto("um WebP sem imagem")
    inside = b"WEBP" + b"".join(kept)
    return b"RIFF" + len(inside).to_bytes(4, "little") + inside


def clean(data):
    """(a foto limpa, o tipo dela). NotAPhoto: o que não é uma."""
    if data.startswith(b"\xff\xd8\xff"):
        return _clean_jpeg(data), "image/jpeg"
    if data.startswith(PNG_START):
        return _clean_png(data), "image/png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return _clean_webp(data), "image/webp"
    raise NotAPhoto("não é JPEG, PNG nem WebP")
