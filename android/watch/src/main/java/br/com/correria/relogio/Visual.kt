package br.com.correria.relogio

import android.app.Activity
import android.content.res.ColorStateList
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.view.Gravity
import android.view.View
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.Button
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextClock
import android.widget.TextView
import br.com.correria.app.ScreenReader
import kotlin.math.roundToInt

private const val CABE = LinearLayout.LayoutParams.WRAP_CONTENT
private const val TODA = LinearLayout.LayoutParams.MATCH_PARENT

/** As peças das telas do relógio: claro no fundo preto, letra de 14 para cima e nada de tocar com menos de 48 dp. */
class Visual(private val tela: Activity) {
    private val redonda = tela.resources.configuration.isScreenRound

    fun dp(n: Number) = (n.toFloat() * tela.resources.displayMetrics.density).roundToInt()
    private fun cor(c: Int) = tela.getColor(c)

    fun texto(t: String, tamanho: Float = 15f, c: Int = R.color.texto2, peso: Int = 400, noMeio: Boolean = true) = TextView(tela).apply {
        text = t
        textSize = tamanho
        setTextColor(cor(c))
        typeface = Typeface.create(Typeface.SANS_SERIF, peso, false)
        if (noMeio) gravity = Gravity.CENTER_HORIZONTAL
    }

    fun titulo(t: String) = texto(t, 18f, R.color.texto, 700).apply { isAccessibilityHeading = true }

    fun grupo(t: String) = texto(t, 14f, R.color.marca, 600).apply {
        isAccessibilityHeading = true
        layoutParams = LinearLayout.LayoutParams(TODA, CABE).apply { topMargin = dp(10) }
    }

    fun hora() = TextClock(tela).apply {
        format24Hour = "HH:mm"
        format12Hour = "HH:mm"
        textSize = 14f
        setTextColor(cor(R.color.texto2))
        gravity = Gravity.CENTER_HORIZONTAL
    }

    private fun caixa(fundo: Int, canto: Int = 26) = GradientDrawable().apply {
        setColor(cor(fundo))
        cornerRadius = dp(canto).toFloat()
    }

    private fun icone(i: Int, c: Int, lado: Int = 22) = ImageView(tela).apply {
        setImageResource(i)
        imageTintList = ColorStateList.valueOf(cor(c))
        layoutParams = LinearLayout.LayoutParams(dp(lado), dp(lado))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    fun botao(t: String, i: Int, principal: Boolean = false, fazer: () -> Unit) = LinearLayout(tela).apply {
        gravity = Gravity.CENTER
        minimumHeight = dp(52)
        setPadding(dp(14), dp(8), dp(14), dp(8))
        background = RippleDrawable(ColorStateList.valueOf(0x33FFFFFF), caixa(if (principal) R.color.acao else R.color.cartao), null)
        addView(icone(i, if (principal) R.color.texto else R.color.marca, 20))
        addView(texto(t, 16f, R.color.texto, 600, noMeio = false).apply { setPadding(dp(8), 0, 0, 0) }, LinearLayout.LayoutParams(CABE, CABE))
        comoBotao(this, t)
        setOnClickListener { fazer() }
    }

    /** Um item do dia ou da lista. O toque em qualquer parte dele marca, e no que está feito volta atrás. feito: «Feito» ou «Comprado». */
    fun linha(i: Item, feito: String, tocar: () -> Unit) = LinearLayout(tela).apply {
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = dp(52)
        setPadding(dp(14), dp(8), dp(14), dp(8))
        val base = caixa(R.color.cartao, 22)
        background = if (i.pode) RippleDrawable(ColorStateList.valueOf(0x33FFFFFF), base, null) else base
        if (i.pode || i.feito) addView(bola(i.feito))
        val volta = i.feito && i.pode
        val embaixo = when {
            i.espera -> "Vai quando a rede voltar"
            volta -> "Desfazer"
            i.feito -> feito
            else -> i.detalhe
        }
        addView(LinearLayout(tela).apply {
            orientation = LinearLayout.VERTICAL
            if (i.pode || i.feito) setPadding(dp(10), 0, 0, 0)
            addView(texto(i.nome, 16f, if (i.feito) R.color.texto2 else R.color.texto, 500, noMeio = false).apply { if (i.feito) paintFlags = paintFlags or Paint.STRIKE_THRU_TEXT_FLAG })
            if (embaixo.isNotEmpty()) addView(texto(embaixo, 14f, if (volta && !i.espera) R.color.marca else if (i.alerta) R.color.perigo else R.color.texto2, noMeio = false))
        }, LinearLayout.LayoutParams(0, CABE, 1f))
        isScreenReaderFocusable = true // o leitor de tela lê o item de uma vez
        contentDescription = listOf(i.nome, i.detalhe, if (i.feito) feito else "", if (i.espera) embaixo else "").filter { it.isNotEmpty() }.joinToString(", ")
        if (i.pode) {
            comoBotao(this, contentDescription.toString(), if (i.feito) "Desfazer" else feito)
            setOnClickListener { tocar() }
        }
    }

    private fun bola(feito: Boolean) = FrameLayout(tela).apply {
        layoutParams = LinearLayout.LayoutParams(dp(24), dp(24))
        background = GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            if (feito) setColor(cor(R.color.acao)) else setStroke(dp(2), cor(R.color.texto2))
        }
        if (feito) addView(icone(R.drawable.ic_certo, R.color.texto).apply { layoutParams = FrameLayout.LayoutParams(dp(16), dp(16), Gravity.CENTER) })
    }

    private fun comoBotao(v: View, nome: String, toque: String = "") {
        v.isClickable = true
        v.contentDescription = nome
        v.accessibilityDelegate = object : View.AccessibilityDelegate() {
            override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
                super.onInitializeAccessibilityNodeInfo(host, info)
                info.className = Button::class.java.name
                if (toque.isNotEmpty()) info.addAction(AccessibilityNodeInfo.AccessibilityAction(AccessibilityNodeInfo.ACTION_CLICK, toque))
            }
        }
    }

    fun marca() = ImageView(tela).apply {
        setImageResource(R.drawable.marca)
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        layoutParams = LinearLayout.LayoutParams(dp(40), dp(40)).apply { gravity = Gravity.CENTER_HORIZONTAL }
    }

    /** A tela inteira, que rola com o dedo e com a coroa. Na redonda, o começo e o fim ficam onde ela é larga. */
    fun pagina() = ScrollView(tela).apply {
        isFillViewport = true
        isFocusableInTouchMode = true // a coroa fala com quem tem o foco
        isVerticalScrollBarEnabled = true
        val alto = resources.displayMetrics.heightPixels
        val largo = resources.displayMetrics.widthPixels
        addView(LinearLayout(tela).apply {
            orientation = LinearLayout.VERTICAL
            if (redonda) setPadding(largo * 9 / 100, alto * 9 / 100, largo * 9 / 100, alto * 28 / 100) else setPadding(dp(8), dp(8), dp(8), dp(24))
        })
    }

    fun encher(p: ScrollView, filhos: List<View>) = ScreenReader.keepPlace(p) {
        val c = p.getChildAt(0) as LinearLayout
        c.removeAllViews()
        for (f in filhos) {
            val l = (f.layoutParams as? LinearLayout.LayoutParams) ?: LinearLayout.LayoutParams(TODA, CABE)
            if (c.childCount > 0 && l.topMargin == 0) l.topMargin = dp(6)
            c.addView(f, l)
        }
    }
}
