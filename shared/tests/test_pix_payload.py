"""O código do Pix copia e cola (shared/python/pix_payload.py), igual no CorrerIA e no GerencIA."""
import unittest

from shared import pix_payload

EXAMPLE = "00020126580014br.gov.bcb.pix0136123e4567-e12b-12d1-a456-4266554400005204000053039865802BR5913Fulano de Tal6008BRASILIA62070503***63041D3D"  # o do manual do Banco Central


class PixPayload(unittest.TestCase):
    def test_the_checksum(self):
        self.assertEqual(pix_payload.checksum("123456789"), "29B1", "o valor de conferência do CRC-16/CCITT-FALSE")
        self.assertEqual(pix_payload.checksum(EXAMPLE[:-4]), "1D3D")
        self.assertNotEqual(pix_payload.checksum(EXAMPLE[:-4].replace("Fulano", "Fulana")), "1D3D")
        self.assertEqual(len(pix_payload.checksum("Pão de açúcar 🍞")), 4)
        self.assertEqual(pix_payload.checksum(""), "FFFF")

    def test_the_fields(self):
        c = pix_payload.fields(EXAMPLE)
        self.assertEqual((c["58"], c["59"], c["60"], c["63"]), ("BR", "Fulano de Tal", "BRASILIA", "1D3D"))
        self.assertEqual(pix_payload.fields(c["26"]), {"00": "br.gov.bcb.pix", "01": "123e4567-e12b-12d1-a456-426655440000"})
        self.assertEqual(pix_payload.fields("0002015405"), {"00": "01", "54": ""}, "cortado no meio: o que deu para ler")
        self.assertEqual((pix_payload.fields(""), pix_payload.fields("não é um Pix")), ({}, {}))


if __name__ == "__main__":
    unittest.main()
