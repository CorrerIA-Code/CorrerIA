package br.com.correria.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class EnderecoTest {
    @Test
    fun `o que a pessoa escreve vira a origem do site`() {
        for ((escrito, certo) in listOf(
            "casa.exemplo" to "https://casa.exemplo", " https://Casa.Exemplo/correria/admin?x=1#y " to "https://casa.exemplo", "casa.exemplo:8443" to "https://casa.exemplo:8443",
            "https://casa.exemplo:443/" to "https://casa.exemplo", "localhost:8123" to "http://localhost:8123", "http://localhost" to "http://localhost", "https://localhost:8123" to "https://localhost:8123",
        )) assertEquals(escrito, certo, Endereco.limpar(escrito))
    }

    @Test
    fun `o que não serve`() {
        for (t in listOf("", "  ", "casa", "http://casa.exemplo", "ftp://casa.exemplo", "file:///etc/hosts", "javascript:alert(1)", "https://ana:senha@casa.exemplo", "casa exemplo.com", "http://localhost.casa.exemplo")) assertNull(t, Endereco.limpar(t))
    }

    @Test
    fun `só o endereço do site é do site`() {
        val s = "https://casa.exemplo"
        for (u in listOf("https://casa.exemplo", "https://casa.exemplo/correria?a=1", "https://CASA.exemplo:443/x", "https://casa.exemplo?x", "https://casa.exemplo#x")) assertTrue(u, Endereco.doSite(s, u))
        for (u in listOf("http://casa.exemplo/", "https://casa.exemplo.fora.exemplo/", "https://casa.exemplo@fora.exemplo/", "https://casa.exemplo:8443/", "https://fora.exemplo/https://casa.exemplo", "https://casa.exemplo\\@fora.exemplo/", "blob:https://casa.exemplo/1", "about:blank", ""))
            assertFalse(u, Endereco.doSite(s, u))
        assertFalse("sem endereço, nada é do site", Endereco.doSite("", ""))
    }
}
