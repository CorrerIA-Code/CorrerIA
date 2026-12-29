package br.com.correria.app

import android.webkit.PermissionRequest

/** A música protegida (o Spotify da Tela cheia): o WebView pergunta ao aplicativo antes de abrir o módulo de proteção do aparelho. */
object ProtectedMedia {
    // quem pede é o quadro do tocador, que mora no endereço do Spotify, dentro da página do site
    private const val SPOTIFY_PLAYER = "https://sdk.scdn.co"

    /** site: a origem do site da pessoa; page: a página aberta; origin: quem pediu. Só com a página do site aberta, para ela ou para o tocador. */
    fun isAllowed(site: String, page: String, origin: String, resources: Array<String>) =
        resources.contentEquals(arrayOf(PermissionRequest.RESOURCE_PROTECTED_MEDIA_ID)) &&
            SiteAddress.isFromSite(site, page) && (SiteAddress.isFromSite(site, origin) || SiteAddress.isFromSite(SPOTIFY_PLAYER, origin))
}
