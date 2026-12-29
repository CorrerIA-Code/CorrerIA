#!/usr/bin/env bash
# O aplicativo do relógio no emulador já ligado, contra o site de verdade (house.mjs) e o CorrerIA de verdade (correria.py), com a casa inventada. Usado
# pela ação do GitHub (.github/workflows/android.yml). As fotos da tela e os registros ficam em android/shots.
set -uo pipefail
cd "$(dirname "$0")/../.."
APP=br.com.correria.app
SAIDA=android/watch/build/outputs/apk
mkdir -p android/shots
python3 tools/sync_shared.py > /dev/null # as cópias de shared/ que o CorrerIA usa não estão no git
python3 android/tests/correria.py 8125 8126 > android/shots/correria.log 2>&1 &
CORRERIA_PID=$!
CORRERIA=http://127.0.0.1:8125 node android/tests/house.mjs "$(mktemp -d)" > android/shots/casa.log 2>&1 &
CASA=$!
trap 'kill $CASA $CORRERIA_PID 2>/dev/null' EXIT
for _ in $(seq 150); do grep -q PRONTO android/shots/casa.log && grep -q PRONTO android/shots/correria.log && break; sleep 0.2; done
grep -q PRONTO android/shots/correria.log || { tail -n 5 android/shots/correria.log; echo "::error::o CorrerIA do teste não abriu"; exit 1; }
for p in 8123 8124 8126; do adb reverse tcp:$p tcp:$p; done
adb shell settings put global hide_error_dialogs 1
adb shell settings put global stay_on_while_plugged_in 7 # o relógio apaga a tela em segundos
adb shell wm size; adb shell wm density; adb shell getprop ro.build.version.release

FALHOU=0
adb install -r -t $SAIDA/debug/watch-debug.apk && adb install -r -t $SAIDA/androidTest/debug/watch-debug-androidTest.apk || exit 1
# o relógio que acabou de ligar fica um tempo em «Starting…», por cima do aplicativo
for _ in $(seq 60); do adb shell uiautomator dump /sdcard/tela.xml > /dev/null 2>&1; adb shell cat /sdcard/tela.xml | grep -qE 'Starting|Iniciando' || break; sleep 2; done
adb logcat -c
adb shell am instrument -w -r -e class br.com.correria.relogio.RelogioTest "$APP.test/androidx.test.runner.AndroidJUnitRunner" > android/shots/RelogioTest.log 2>&1
grep -vE '^INSTRUMENTATION_STATUS(_CODE)?: (numtests|current|id|class|[-0-9])' android/shots/RelogioTest.log | grep -vE '^\s+at (org\.junit|androidx\.test|java\.lang|android\.)' | head -n 200
adb logcat -d -v time '*:W' > android/shots/RelogioTest.logcat.txt
grep -q '^OK (' android/shots/RelogioTest.log || FALHOU=1
# o registro do relógio não pode dizer nada da pessoa: o endereço, a chave, o dia dela nem a pergunta
if grep -hE "CorrerIA *\(" android/shots/RelogioTest.logcat.txt | sed -E 's/^.*CorrerIA *\([^)]*\)://' | grep -iE "localhost|Bearer|codigo|Dentista|Colírio|Arroz|lâmpada|Ana|Beto"; then echo "::error::o registro do relógio diz o que não pode"; FALHOU=1; fi

# o APK que a pessoa instala abre na tela de ligar
adb uninstall $APP.test > /dev/null; adb uninstall $APP > /dev/null
adb install signed/CorrerIA-watch.apk && adb shell am start -W -n $APP/br.com.correria.relogio.Principal | tail -n 3
for _ in $(seq 10); do sleep 2; adb shell uiautomator dump /sdcard/tela.xml > /dev/null && adb shell cat /sdcard/tela.xml | grep -q "Ligar o relógio" && ABRIU=1 && break; done
[ "${ABRIU:-}" = 1 ] || { echo "::error::o APK do relógio não abriu"; FALHOU=1; }
adb shell screencap -p /sdcard/Pictures/relogio-18-instalado.png
adb pull /sdcard/Pictures android/shots/ > /dev/null
exit $FALHOU
