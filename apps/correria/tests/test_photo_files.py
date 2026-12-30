"""A foto da pasta da casa sai sem o local, o aparelho e o dia gravados nela (helpers/photo_files.py), e virada para o lado certo. Fotos inventadas."""
import importlib
import random
import unittest
import unittest.mock as mock

importlib.import_module("tests.base")  # o caminho do app
from tests.photo_samples import PLACE, exif, jpeg, jpeg_part, png, webp
from helpers import photo_files as P


class CleanTest(unittest.TestCase):
    def test_nothing_of_the_camera_goes_out(self):
        for photo, kind in ((jpeg(), "image/jpeg"), (jpeg(6, more=jpeg() + PLACE), "image/jpeg"), (png(), "image/png"), (webp(), "image/webp"), (webp(image=b"VP8 "), "image/webp")):
            with self.subTest(kind=kind):
                self.assertIn(PLACE, photo)
                clean, said = P.clean(photo)
                self.assertEqual(said, kind)
                self.assertNotIn(PLACE, clean)
                self.assertEqual(P.clean(clean), (clean, kind), "a foto limpa continua uma foto")

    def test_the_drawing_and_the_colors_stay(self):
        clean = P.clean(jpeg())[0]
        self.assertEqual((clean.count(b"\x12\xff\x00\x34\xff\xd0\x56"), clean.count(b"\xff\xda")), (2, 2), "as duas partes de um JPEG que chega aos poucos")
        for kept in (b"JFIF\0", b"ICC_PROFILE\0", b"Adobe"):
            self.assertIn(kept, clean)
        for gone in (b"MPF\0", b"Photoshop", b"xap/1.0"):
            self.assertNotIn(gone, clean)
        self.assertTrue(clean.endswith(b"\xff\xd9"))
        self.assertIn(b"pontos", P.clean(png())[0])
        cleaned = P.clean(webp())[0]
        self.assertIn(b"pontos!", cleaned)
        self.assertEqual((cleaned[20], int.from_bytes(cleaned[4:8], "little")), (0x20, len(cleaned) - 8), "sem as marcas do Exif e do XMP; a da cor fica")

    def test_the_side_stays(self):
        for order in ("little", "big"):
            for turn in (3, 6, 8):
                clean = P.clean(jpeg(turn, order=order))[0]
                part = clean[2:2 + 2 + int.from_bytes(clean[4:6], "big")]
                self.assertEqual((part[4:10], P._read_orientation(part[10:])), (b"Exif\0\0", turn))
        for photo in (jpeg(1), jpeg(9), jpeg().replace(exif(), jpeg_part(0xE1, b"Exif\0\0XX")), jpeg().replace(exif(), jpeg_part(0xE1, b"Exif\0\0II*\0\xff\xff\xff\xff"))):
            self.assertNotIn(b"Exif", P.clean(photo)[0])

    def test_what_is_not_a_photo_does_not_go_out(self):
        whole = jpeg()
        for data in (b"", b"GIF89a", b"<html>", b"\xff\xd8\xff", b"\xff\xd8" + b"\xff" * 5000, whole[:300], whole[:whole.index(b"\xff\xda")], whole.replace(b"\xff\xc2", b"\xff\xc4"), png()[:40], png()[:-40], b"\x89PNG\r\n\x1a\n" + b"\0" * 40,
                     webp()[:30], b"RIFF\0\0\0\0WEBP", webp(image=b"NADA")):
            with self.subTest(data=data[:20]), self.assertRaises(P.NotAPhoto):
                P.clean(data)

    def test_a_photo_too_big_to_show(self):
        for make in (jpeg, png, webp):
            with self.subTest(make=make.__name__):
                with self.assertRaises(P.NotAPhoto):
                    P.clean(make(width=12000, height=9000))
                with mock.patch.object(P, "MAX_PIXELS", 400 * 300 - 1), self.assertRaises(P.NotAPhoto):
                    P.clean(make())

    def test_a_damaged_file_never_breaks(self):
        chance = random.Random(7)
        for photo in (jpeg(6), png(), webp()):
            for _ in range(400):
                data = bytearray(photo)
                for _ in range(chance.randint(1, 5)):
                    data[chance.randrange(len(data))] = chance.randrange(256)
                try:
                    P.clean(bytes(data[:chance.randrange(1, len(data) + 1)]))
                except P.NotAPhoto:
                    continue


if __name__ == "__main__":
    unittest.main()
