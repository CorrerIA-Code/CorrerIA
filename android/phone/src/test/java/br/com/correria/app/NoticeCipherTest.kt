package br.com.correria.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class NoticeCipherTest {
    // o exemplo do RFC 8291 (apêndice A)
    private val rfcKeys = NoticeKeys(
        NoticeCipher.fromBase64("BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"), NoticeCipher.fromBase64("q1dXpw3UpT5VOmu_cf_v6ih07Aems3njxI-JWgLcM94"), NoticeCipher.fromBase64("BTBZMqHH6r4Tts7J_aSIgg"),
    )
    private val body = NoticeCipher.fromBase64("DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN")

    @Test
    fun `abre o exemplo do padrão`() = assertEquals("When I grow up, I want to be a watermelon", NoticeCipher.decrypt(body, rfcKeys).decodeToString())

    @Test
    fun `o que veio mexido ou é de outro celular não abre`() {
        assertThrows(Exception::class.java) { NoticeCipher.decrypt(body.copyOf().also { it[100] = (it[100] + 1).toByte() }, rfcKeys) }
        assertThrows(Exception::class.java) { NoticeCipher.decrypt(body, NoticeCipher.newKeys()) }
        assertThrows(Exception::class.java) { NoticeCipher.decrypt(ByteArray(10), rfcKeys) }
        assertThrows(Exception::class.java) { NoticeCipher.decrypt(body.copyOf().also { it[21] = 3 }, rfcKeys) }
    }

    @Test
    fun `as chaves novas têm o tamanho que o site espera`() = repeat(50) {
        val keys = NoticeCipher.newKeys()
        assertEquals(listOf(65, 32, 16, 4), listOf(keys.publicKey.size, keys.privateKey.size, keys.secret.size, keys.publicKey[0].toInt()))
        assertEquals(87, NoticeCipher.toBase64(keys.publicKey).length)
        assertEquals(22, NoticeCipher.toBase64(keys.secret).length)
    }
}
