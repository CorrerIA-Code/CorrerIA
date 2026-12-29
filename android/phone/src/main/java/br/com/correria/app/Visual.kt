package br.com.correria.app

import android.app.Activity
import android.content.res.ColorStateList
import android.content.res.Configuration
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.InsetDrawable
import android.graphics.drawable.RippleDrawable
import android.graphics.drawable.StateListDrawable
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import kotlin.math.roundToInt

/** As peças das telas do próprio aplicativo, com as cores e as medidas do site (site/app/www/site.css). */
class Visual(private val tela: Activity) {
    fun dp(n: Number) = (n.toFloat() * tela.resources.displayMetrics.density).roundToInt()
    fun cor(c: Int) = tela.getColor(c)

    fun texto(t: String, tamanho: Float = 15f, c: Int = R.color.texto2, peso: Int = 400) = TextView(tela).apply {
        text = t
        textSize = tamanho
        setTextColor(cor(c))
        setLineSpacing(0f, 1.15f)
        typeface = Typeface.create(Typeface.SANS_SERIF, peso, false)
    }

    fun titulo(t: String, tamanho: Float = 34f) = texto(t, tamanho, R.color.texto).apply {
        typeface = Typeface.create("sans-serif-condensed", Typeface.BOLD)
        setLineSpacing(0f, 1.05f)
        isAccessibilityHeading = true
    }

    fun caixa(fundo: Int, borda: Int = 0, canto: Int = 12) = GradientDrawable().apply {
        setColor(fundo)
        cornerRadius = dp(canto).toFloat()
        if (borda != 0) setStroke(dp(1.5), borda)
    }

    fun icone(i: Int, c: Int, tamanho: Int = 20) = ImageView(tela).apply {
        setImageResource(i)
        imageTintList = ColorStateList.valueOf(cor(c))
        layoutParams = LinearLayout.LayoutParams(dp(tamanho), dp(tamanho))
        importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    /** O ícone de um título: no quadrado claro da cor do app. */
    fun quadro(i: Int, lado: Int = 38, canto: Int = 10) = LinearLayout(tela).apply {
        gravity = Gravity.CENTER
        background = caixa(cor(R.color.marca) and 0x00FFFFFF or 0x33000000, canto = canto)
        layoutParams = LinearLayout.LayoutParams(dp(lado), dp(lado))
        addView(icone(i, R.color.marca_texto))
    }

    /** 50 por 30, na cor do app quando ligada, como a do site. */
    fun chave(nome: String, ligada: Boolean) = Switch(tela).apply {
        fun trilho(c: Int) = GradientDrawable().apply {
            setColor(cor(c))
            cornerRadius = dp(15).toFloat()
            setSize(dp(50), dp(30))
            setPadding(dp(3), dp(4), dp(3), dp(4)) // com menos em cima e embaixo que a bola, o Android encolhe o trilho
        }
        val bola = GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            setColor(cor(android.R.color.white))
            setSize(dp(22), dp(22))
        }
        thumbTintList = null
        trackTintList = null
        thumbDrawable = InsetDrawable(bola, 0, dp(4), 0, dp(4))
        trackDrawable = StateListDrawable().apply {
            addState(intArrayOf(android.R.attr.state_checked), trilho(R.color.marca))
            addState(intArrayOf(), trilho(R.color.borda))
        }
        switchMinWidth = dp(50)
        background = null
        minHeight = dp(48)
        contentDescription = nome
        isChecked = ligada
    }

    fun botao(t: String, i: Int, principal: Boolean = false, fazer: () -> Unit) = LinearLayout(tela).apply {
        gravity = Gravity.CENTER
        minimumHeight = dp(50)
        setPadding(dp(18), dp(10), dp(18), dp(10))
        val base = if (principal) caixa(cor(R.color.acao)) else caixa(cor(R.color.cartao), cor(R.color.borda))
        background = RippleDrawable(ColorStateList.valueOf(0x22808080), base, null)
        val c = if (principal) android.R.color.white else R.color.texto
        addView(icone(i, c, 18))
        addView(texto(t, 15f, c, if (principal) 600 else 500).apply {
            setPadding(dp(8), 0, 0, 0)
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT)
        })
        papelDeBotao(this, t)
        setOnClickListener { fazer() }
    }

    fun papelDeBotao(v: View, nome: String) {
        v.isFocusable = true
        v.contentDescription = nome
        v.accessibilityDelegate = object : View.AccessibilityDelegate() {
            override fun onInitializeAccessibilityNodeInfo(host: View, info: android.view.accessibility.AccessibilityNodeInfo) {
                super.onInitializeAccessibilityNodeInfo(host, info)
                info.className = android.widget.Button::class.java.name
            }
        }
    }

    /** O Voltar redondo do alto: o círculo tem 44 dp e o toque, 48. */
    fun voltar(fazer: () -> Unit) = LinearLayout(tela).apply {
        gravity = Gravity.CENTER
        val circulo = InsetDrawable(caixa(cor(R.color.marca) and 0x00FFFFFF or 0x33000000, canto = 22), dp(2))
        background = RippleDrawable(ColorStateList.valueOf(0x22808080), circulo, null)
        layoutParams = LinearLayout.LayoutParams(dp(48), dp(48)).apply { setMargins(-dp(2), 0, -dp(2), 0) }
        addView(icone(R.drawable.ic_voltar, R.color.marca_texto))
        papelDeBotao(this, "Voltar")
        setOnClickListener { fazer() }
    }

    fun coluna(vararg v: View, vao: Int = 0) = LinearLayout(tela).apply {
        orientation = LinearLayout.VERTICAL
        for (x in v) por(this, x, vao)
    }

    fun por(onde: LinearLayout, v: View, vao: Int = 0) {
        val p = (v.layoutParams as? LinearLayout.LayoutParams) ?: LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
        if (onde.childCount > 0 && p.topMargin == 0) p.topMargin = dp(vao)
        onde.addView(v, p)
    }

    fun cartao(vararg v: View, vao: Int = 14) = coluna(*v, vao = vao).apply {
        setPadding(dp(18), dp(20), dp(18), dp(20))
        background = caixa(cor(R.color.cartao), cor(R.color.linha), 20)
    }

    /** Uma tela inteira que rola, com a largura do site e fora das barras do Android. */
    fun pagina(dentro: LinearLayout, noMeio: Boolean = false) = ScrollView(tela).apply {
        isFillViewport = true
        setBackgroundColor(cor(R.color.fundo))
        clipToPadding = false
        dentro.setPadding(dp(16), dp(22), dp(16), dp(40))
        if (noMeio) dentro.gravity = Gravity.CENTER_VERTICAL
        val largura = minOf(resources.displayMetrics.widthPixels, dp(640))
        addView(dentro, android.widget.FrameLayout.LayoutParams(largura, android.widget.FrameLayout.LayoutParams.MATCH_PARENT, Gravity.CENTER_HORIZONTAL))
    }

    /** O conteúdo fica fora das barras do Android, do recorte da câmera e do teclado. */
    fun foraDasBarras(raiz: View) {
        raiz.setBackgroundColor(cor(R.color.fundo))
        raiz.setOnApplyWindowInsetsListener { v, i ->
            val b = i.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime())
            v.setPadding(b.left, b.top, b.right, b.bottom)
            WindowInsets.CONSUMED
        }
        val claro = tela.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK != Configuration.UI_MODE_NIGHT_YES
        val barras = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
        tela.window.insetsController?.setSystemBarsAppearance(if (claro) barras else 0, barras)
    }
}
