"""Fotos inventadas para os testes, com o que uma câmera grava dentro delas. Só a armação de cada formato: os pontos são de mentira."""
import zlib

PLACE = b"GPSLatitude -23.55"  # o que nunca pode sair


def jpeg_part(mark, body):
    return b"\xff" + bytes((mark,)) + (len(body) + 2).to_bytes(2, "big") + body


def exif(turn=1, order="little"):
    start, n = (b"II*\0", lambda v, size: v.to_bytes(size, "little")) if order == "little" else (b"MM\0*", lambda v, size: v.to_bytes(size, "big"))
    maker = n(0x010F, 2) + n(2, 2) + n(len(PLACE), 4) + n(38, 4)
    side = n(0x0112, 2) + n(3, 2) + n(1, 4) + n(turn, 2) + b"\0\0"
    return jpeg_part(0xE1, b"Exif\0\0" + start + n(8, 4) + n(2, 2) + maker + side + n(0, 4) + PLACE)


def jpeg(turn=1, width=400, height=300, order="little", points=b"\x12\xff\x00\x34\xff\xd0\x56", more=b""):
    size = b"\x08" + height.to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x01\x01\x11\0"
    return (b"\xff\xd8" + jpeg_part(0xE0, b"JFIF\0\x01\x01\0\0\x01\0\x01\0\0") + exif(turn, order) + jpeg_part(0xE1, b"http://ns.adobe.com/xap/1.0/\0" + PLACE) + jpeg_part(0xE2, b"ICC_PROFILE\0\x01\x01cor")
            + jpeg_part(0xE2, b"MPF\0" + PLACE) + jpeg_part(0xED, b"Photoshop 3.0\0" + PLACE) + jpeg_part(0xEE, b"Adobe\0\x64\0\0\0\0\0") + jpeg_part(0xFE, PLACE) + b"\xff\xff" + jpeg_part(0xC2, size)
            + jpeg_part(0xDA, b"\x01\x01\0\0\x3f\0") + points + jpeg_part(0xC4, b"\0" * 17) + jpeg_part(0xDA, b"\x01\x01\0\0\x3f\0") + points + b"\xff\xd9" + more)


def png(width=400, height=300, more=()):
    def chunk(kind, body):
        return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")
    head = width.to_bytes(4, "big") + height.to_bytes(4, "big") + b"\x08\x02\0\0\0"
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"eXIf", PLACE) + chunk(b"tEXt", b"Comment\0" + PLACE) + chunk(b"iTXt", PLACE) + b"".join(chunk(*x) for x in more) + chunk(b"IDAT", b"pontos") + chunk(b"IEND", b"") + PLACE


def webp(width=400, height=300, image=b"VP8L"):
    def chunk(kind, body):
        return kind + len(body).to_bytes(4, "little") + body + b"\0" * (len(body) % 2)
    size = (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    inside = b"WEBP" + chunk(b"VP8X", b"\x2c\0\0\0" + size) + chunk(b"ICCP", b"cor") + chunk(image, b"pontos!") + chunk(b"EXIF", PLACE) + chunk(b"XMP ", PLACE)
    return b"RIFF" + len(inside).to_bytes(4, "little") + inside
