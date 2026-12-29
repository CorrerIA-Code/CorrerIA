package br.com.correria.app

import android.webkit.PermissionRequest
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ProtectedMediaTest {
    private val site = "https://casa.exemplo"
    private val page = "https://casa.exemplo/correria/correria"
    private val music = arrayOf(PermissionRequest.RESOURCE_PROTECTED_MEDIA_ID)

    @Test
    fun `a música protegida só para o site e para o tocador dentro dele`() {
        assertTrue(ProtectedMedia.isAllowed(site, page, "https://casa.exemplo/", music))
        assertTrue(ProtectedMedia.isAllowed(site, page, "https://sdk.scdn.co/", music))
        for (origin in listOf("https://fora.exemplo/", "http://sdk.scdn.co/", "https://sdk.scdn.co.fora.exemplo/", "https://outro.scdn.co/", "")) assertFalse(origin, ProtectedMedia.isAllowed(site, page, origin, music))
    }

    @Test
    fun `com outra página aberta, nada`() {
        for (other in listOf("https://sdk.scdn.co/", "https://fora.exemplo/", "about:blank", "")) assertFalse(other, ProtectedMedia.isAllowed(site, other, "https://sdk.scdn.co/", music))
        assertFalse("sem o endereço do site", ProtectedMedia.isAllowed("", "", "https://sdk.scdn.co/", music))
    }

    @Test
    fun `o microfone e a câmera seguem pelo pedido do Android`() {
        assertFalse(ProtectedMedia.isAllowed(site, page, site, arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE)))
        assertFalse(ProtectedMedia.isAllowed(site, page, site, music + PermissionRequest.RESOURCE_AUDIO_CAPTURE))
        assertFalse(ProtectedMedia.isAllowed(site, page, site, emptyArray()))
    }
}
