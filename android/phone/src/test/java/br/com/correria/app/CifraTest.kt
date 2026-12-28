package br.com.correria.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class CifraTest {
    // o exemplo do RFC 8291 (apêndice A)
    private val doRfc = Chaves(
        Cifra.deB64("BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"), Cifra.deB64("q1dXpw3UpT5VOmu_cf_v6ih07Aems3njxI-JWgLcM94"), Cifra.deB64("BTBZMqHH6r4Tts7J_aSIgg"),
    )
    private val corpo = Cifra.deB64("DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN")

    @Test
    fun `abre o exemplo do padrão`() = assertEquals("When I grow up, I want to be a watermelon", Cifra.abrir(corpo, doRfc).decodeToString())

    @Test
    fun `o que veio mexido ou é de outro celular não abre`() {
        assertThrows(Exception::class.java) { Cifra.abrir(corpo.copyOf().also { it[100] = (it[100] + 1).toByte() }, doRfc) }
        assertThrows(Exception::class.java) { Cifra.abrir(corpo, Cifra.novas()) }
        assertThrows(Exception::class.java) { Cifra.abrir(ByteArray(10), doRfc) }
        assertThrows(Exception::class.java) { Cifra.abrir(corpo.copyOf().also { it[21] = 3 }, doRfc) }
    }

    @Test
    fun `as chaves novas têm o tamanho que o site espera`() = repeat(50) {
        val c = Cifra.novas()
        assertEquals(listOf(65, 32, 16, 4), listOf(c.publica.size, c.privada.size, c.segredo.size, c.publica[0].toInt()))
        assertEquals(87, Cifra.b64(c.publica).length)
        assertEquals(22, Cifra.b64(c.segredo).length)
    }
}
