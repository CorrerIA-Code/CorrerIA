package br.com.correria.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SiteAddressTest {
    @Test
    fun `o que a pessoa escreve vira a origem do site`() {
        for ((typed, expected) in listOf(
            "casa.exemplo" to "https://casa.exemplo", " https://Casa.Exemplo/correria/admin?x=1#y " to "https://casa.exemplo", "casa.exemplo:8443" to "https://casa.exemplo:8443",
            "https://casa.exemplo:443/" to "https://casa.exemplo", "localhost:8123" to "http://localhost:8123", "http://localhost" to "http://localhost", "https://localhost:8123" to "https://localhost:8123",
        )) assertEquals(typed, expected, SiteAddress.normalize(typed))
    }

    @Test
    fun `o que não serve`() {
        for (text in listOf("", "  ", "casa", "http://casa.exemplo", "ftp://casa.exemplo", "file:///etc/hosts", "javascript:alert(1)", "https://ana:senha@casa.exemplo", "casa exemplo.com", "http://localhost.casa.exemplo")) assertNull(text, SiteAddress.normalize(text))
    }

    @Test
    fun `só o endereço do site é do site`() {
        val site = "https://casa.exemplo"
        for (url in listOf("https://casa.exemplo", "https://casa.exemplo/correria?a=1", "https://CASA.exemplo:443/x", "https://casa.exemplo?x", "https://casa.exemplo#x")) assertTrue(url, SiteAddress.isFromSite(site, url))
        for (url in listOf("http://casa.exemplo/", "https://casa.exemplo.fora.exemplo/", "https://casa.exemplo@fora.exemplo/", "https://casa.exemplo:8443/", "https://fora.exemplo/https://casa.exemplo", "https://casa.exemplo\\@fora.exemplo/", "blob:https://casa.exemplo/1", "about:blank", ""))
            assertFalse(url, SiteAddress.isFromSite(site, url))
        assertFalse("sem endereço, nada é do site", SiteAddress.isFromSite("", ""))
    }
}
