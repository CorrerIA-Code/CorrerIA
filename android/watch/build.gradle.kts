plugins {
    id("com.android.application")
}

android {
    namespace = "br.com.correria.relogio"
    compileSdk {
        version = release(37)
    }
    defaultConfig {
        applicationId = "br.com.correria.app" // o mesmo do celular, e a mesma chave: é o que deixa um falar com o outro
        minSdk = 30
        targetSdk = 36
        versionCode = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()
        versionName = "1.0.$versionCode"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("debug") // a ação do GitHub assina de novo, com a chave do dono (android/README.md)
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    sourceSets.named("main") {
        kotlin.directories += "../shared/java"
        res.directories += "../shared/res"
    }
    lint {
        abortOnError = true
        disable += "OldTargetApi" // o mesmo do celular
    }
}

dependencies {
    implementation("com.google.android.gms:play-services-wearable:20.0.1") // o celular e o relógio
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20261213") // o do Android não roda fora dele
    androidTestImplementation("androidx.test:runner:1.7.0")
    androidTestImplementation("androidx.test.ext:junit:1.3.0")
    androidTestImplementation("androidx.test.uiautomator:uiautomator:2.4.1")
}
