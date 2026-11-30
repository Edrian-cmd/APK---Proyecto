# Comparación con herramientas conocidas: MobSF y Exodus Privacy

Fecha: 2026-11-30. Proyecto en la rama `proyecto-completo`, después de las Fases 1 a 3 de la auditoría (`AUDITORIA.md`).

## Método

1. **Los mismos archivos para todas las herramientas**: 9 APKs, identificados por su SHA-256
   (`comparacion/resultados.json`).
   - **Comerciales** (sacadas del celular): TikTok 48.0.3, WhatsApp 2.26.46.82, Facebook 588.0.0.42.55, X 12.46.1 y
     Telegram 13.3.1. De cada una se analizó su `base.apk`.
   - **De código abierto:** Simple Flashlight 5.10.1 (F-Droid).
   - **Vulnerables a propósito**, con fallas documentadas por sus autores: InsecureBankv2 2.3.1, OVAA 1.0.0 y AndroGoat 2.0.1.
2. **Herramientas**, todas en local y sin subir los APKs a ningún servicio:
   - **MobSF** 4.6.9 (Docker `opensecurity/mobile-security-framework-mobsf`), usada por su API REST.
   - **Exodus Privacy** `exodus-standalone` (Docker; exodus-core 1.3.14), con las **432 firmas** de rastreadores
     publicadas el día del análisis.
   - **Este proyecto**, con `FACTS_VERSION 3`.
   - **Android** (`dumpsys package`) para los permisos de las apps del celular.
3. **Arbitraje.** Cuando las herramientas no coinciden, **ninguna se toma como verdad por ser conocida**. Cada
   diferencia se resolvió revisando el APK: con el lector independiente `backend/tests/indep_apk.py` (Manifest y
   clases, sin androguard), con las firmas oficiales de Exodus y con la lista de vulnerabilidades que documenta cada
   autor (`comparacion/verdad_referencia.json`).
4. **Reproducir:** `python -m backend.scripts.comparar_herramientas analizar | mobsf | exodus | tabla`. Los informes
   crudos quedan en `comparacion/crudo/`, que git ignora: son grandes y contienen cadenas de apps comerciales.

## 1. Permisos declarados

| | TikTok | WhatsApp | Facebook | X | Telegram | Linterna | InsecureBankv2 | OVAA | AndroGoat |
|---|---|---|---|---|---|---|---|---|---|
| Nosotros | 64 | 91 | 98 | 55 | 70 | 3 | 9 | 4 | 7 |
| MobSF | 64 | 91 | 98 | 55 | 70 | 3 | 9 | 4 | 7 |
| Exodus | 64 | **88** | **93** | 55 | 70 | 3 | 9 | 4 | 7 |

- **Nosotros y MobSF: coincidencia exacta** en los 400 permisos de las 9 apps.
- **Exodus omite 8 permisos** (WhatsApp: `ANSWER_PHONE_CALLS`, `CALL_PHONE`, `READ_CALL_LOG`; Facebook: 5). Están en
  el Manifest, como confirman el lector independiente y MobSF: es una **omisión de Exodus**.
- Además, nuestra herramienta es la única que interpreta `maxSdkVersion`. Por ejemplo, `READ_CALL_LOG` en Facebook
  solo se pide hasta Android 9: lo listamos como declarado, pero no lo contamos como capacidad actual.

## 2. Rastreadores

| App | Coinciden | Solo nosotros | Solo Exodus/MobSF | Arbitraje (revisando las clases del APK) |
|---|---|---|---|---|
| TikTok | AppsFlyer, Firebase Analytics | — | Pangle | **Falso positivo de Exodus.** Su firma `com.bytedance` coincide con cualquier código de ByteDance, la dueña de TikTok. No hay clases del SDK de anuncios (`com.bytedance.sdk.openadsdk`, `com.pgl`) |
| X | AdMob, Crashlytics, Firebase Analytics | **Braze** | — | **Acierto nuestro.** X trae 456 clases `com.braze.*`; la firma de Exodus solo busca el nombre antiguo, `com.appboy` |
| Facebook | Meta Audience Network / Facebook Ads | — | Facebook Analytics | **Falso positivo de Exodus.** En la firma `com.facebook.marketing.` el punto es un comodín de expresión regular y coincide con `com.facebook.marketingdeeplinks…`, una pantalla de enlaces |
| Facebook | — | — | Places, Share, Notifications | Son **funciones de la propia app de Facebook** (registrar visitas, compartir, notificaciones). En otra app serían SDKs de Meta; en Facebook no son de terceros |
| Facebook | — | — | Flipper | Herramienta de depuración de Meta (213 clases), incluida en la app. Exodus la clasifica como analítica. **No la tenemos** |
| Facebook | — | — | **Mapbox** | **Acierto de Exodus.** Están las clases de telemetría de Mapbox (`TelemetryImpl`, `TelemetryDefinition`). **Nos falta la firma** |
| InsecureBankv2 | AdMob, Google Analytics | — | **Google Tag Manager** | **Acierto de Exodus**: 193 clases `gms.tagmanager`. **Nos falta la firma** |
| WhatsApp, Telegram, Linterna, OVAA, AndroGoat | ninguno | — | — | Coinciden |

**Métricas** sobre los 11 rastreadores de terceros confirmados en el arbitraje. Las funciones propias de Facebook y
Flipper se reportan aparte, porque su clasificación es discutible.

| | Encontró (correctos) | Falsos positivos | Precisión | Cobertura |
|---|---|---|---|---|
| **Este proyecto** (16 firmas) | 9 | **0** | **100 %** | 82 % (le faltan Tag Manager y Mapbox) |
| **Exodus / MobSF** (432 firmas) | 10 | 2 (Pangle en TikTok, Analytics en Facebook) | 83 % | 91 % (le falta Braze) |

Conclusión: **lo que reportamos es correcto, pero cubrimos menos**. Exodus cubre más gracias a sus 432 firmas,
pero su método de expresiones regulares produce falsos positivos y algunas firmas están desactualizadas. Una mejora
de alto impacto sería ampliar nuestras firmas con las de Exodus, revisándolas y conservando nuestro método por
prefijo de paquete y las exclusiones.

## 3. Configuración de seguridad

**Comparación con las fallas documentadas** por los autores de las apps vulnerables (✓ = lo reporta):

| Falla documentada | App | Nosotros | MobSF |
|---|---|---|---|
| App depurable | InsecureBankv2, OVAA (compilación de depuración), AndroGoat | ✓ ✓ ✓ | ✓ ✓ ✓ |
| Copias de seguridad | InsecureBankv2, AndroGoat | ✓ ✓ | ✓ ✓ |
| Tráfico HTTP sin cifrar | InsecureBankv2 (targetSdk 22: permitido por defecto) | **✓** | **✗** |
| `network_security_config` mal configurado + certificados del usuario | AndroGoat | ✓ | ✓ |
| Componentes exportados (pantallas, servicio, receptor, proveedor) | InsecureBankv2, AndroGoat | ✓ ✓ | ✓ ✓ |
| Deep links vulnerables (`oversecured://ovaa/…`) | OVAA | **parcial**: los contamos como "esperables" y no se muestran | **✓** |

**En las apps comerciales**, las dos herramientas coinciden en las copias de seguridad, en el texto plano (por
`network_security_config` en TikTok, WhatsApp y Facebook; por `usesCleartextTraffic` en X y Telegram) y en
los certificados del usuario (WhatsApp).

**MobSF revisa cosas que nosotros no:**

| Revisión de MobSF | Casos en las apps comerciales | Valoración |
|---|---|---|
| Componente protegido por un permiso que la app **no define** (otra app puede definirlo y obtener acceso) | Facebook 24, WhatsApp 17, TikTok 15, X 9, Telegram 8 | **Importante: hoy lo damos por protegido** |
| `overridePins` en `base-config` (anula el *pinning*) | TikTok, WhatsApp | Lo mostramos solo con certificados del usuario; falta para los del sistema |
| Secuestro de tareas (StrandHogg, `taskAffinity`) | Facebook 24, WhatsApp 4, Telegram 3… | Útil, menor |
| `minSdkVersion` antiguo (Android sin parches) | casi todas | Informativo |

**Componentes exportados:** MobSF cuenta todos los exportados (Facebook 121, linterna 26). Nosotros separamos los
esperables (lanzador, widgets, eventos del sistema, enlaces) y así la linterna pasa de 26 a 1. El caso de OVAA
muestra el costo de esa decisión: **ocultar los deep links esconde una superficie de ataque real**. Deberían
mostrarse aparte, como información, en lugar de no contarse.

## 4. Datos expuestos (secretos)

| App | Documentado por el autor | Nosotros | MobSF |
|---|---|---|---|
| OVAA | Clave AES fija; credenciales en `strings.xml` (`test_url`) | ✗ | La regla de código `android_hardcoded` señala 3 archivos; la lista de "secretos" tiene 3 cadenas, ninguna es la documentada |
| AndroGoat | Credenciales y claves de servicios en el código | ✗ | `android_hardcoded` en 4 archivos; la lista tiene 5 cadenas (2 son *pins* `sha256/…`, 1 es la constante de WebSocket) |
| InsecureBankv2 | Secretos y "puerta trasera" de desarrollador | ✗ | 25 cadenas en Base64 sin relación clara con lo documentado |
| Comerciales | — | 2 a 6 hallazgos de gravedad baja o media | **247 a 1349 "secretos"** por app (Facebook 1349, X 623), en su mayoría constantes, *hashes* y Base64 |

Conclusión: **ninguna herramienta resuelve bien esta categoría**. La nuestra es precisa en lo que busca (claves de
Google, tokens de pago, URLs e IPs), pero **no detecta credenciales escritas a mano**. MobSF tiene más cobertura con
su regla de código, pero su lista de "secretos" es ruido en apps reales. La mejora razonable es buscar nombres de
recurso y variables sospechosos (`password`, `secret`, `api_key`, `token` en `strings.xml` y en asignaciones de
código), con los mismos filtros de falsos positivos de la Fase 1.

## 5. Puntajes

| App | Nosotros: total (privacidad / seguridad), 0 = mejor | MobSF *security score*, 100 = mejor |
|---|---|---|
| Linterna | 2 (0 / 6) | 33 |
| OVAA | 18 (0 / 45) | 48 |
| AndroGoat | 33 (0 / 83) | 39 |
| Telegram | 43 (26 / 69) | 27 |
| TikTok | 44 (44 / 45) | 21 |
| WhatsApp | 46 (37 / 60) | 20 |
| X | 50 (56 / 42) | 24 |
| InsecureBankv2 | 51 (30 / 83) | 40 |
| Facebook | 59 (52 / 69) | 16 |

Las escalas no son comparables: MobSF mide **seguridad del código**, con decenas de reglas que no implementamos, y
nosotros medimos **privacidad y seguridad para el usuario**. Aun así, **coinciden en los extremos de las apps comerciales**:
en ambas Facebook es la más riesgosa y Telegram la menos riesgosa. El orden intermedio difiere (MobSF: WhatsApp,
TikTok, X; nosotros: X, WhatsApp, TikTok), porque X pesa más en privacidad por sus 4 rastreadores. La diferencia más clara está en
las apps de práctica: nuestra **dimensión de seguridad** las pone entre las peores (AndroGoat e InsecureBankv2 con
83/100), como corresponde a apps hechas para ser vulnerables, pero su **privacidad** es 0 o baja porque casi no
tienen rastreadores ni permisos sensibles. MobSF las puntúa mejor que a TikTok o Facebook porque las apps grandes
tienen muchos más componentes y reglas que fallan.

## 6. Conclusiones para la exposición

1. **Permisos:** exactitud verificada con dos herramientas y con Android. Coincidencia del 100 % con MobSF.
2. **Rastreadores:** **100 % de precisión** (todo lo que reportamos es real) frente al 83 % de Exodus, con **82 % de
   cobertura** frente al 91 % de Exodus. En el arbitraje encontramos dos falsos positivos y una firma desactualizada de
   Exodus que nuestro método no comete.
3. **Configuración:** acertamos en todas las fallas documentadas de esta categoría, salvo los deep links de OVAA;
   MobSF no detecta el texto plano de InsecureBankv2.
4. **Lo que hay que reconocer:** cubrimos menos rastreadores, no detectamos credenciales escritas a mano y no
   revisamos los permisos que la app usa para protegerse pero no define.

## 7. Mejoras propuestas (por impacto)

1. **Firmas de rastreadores:** importar las de Exodus revisándolas una por una. Mantener prefijos de paquete (no
   expresiones regulares), corregir las desactualizadas (Braze, Pangle) y marcar los SDKs de la propia empresa de la
   app (Meta en Facebook, ByteDance en TikTok). Esto cubriría Mapbox, Tag Manager y Flipper.
2. **Permisos de protección no definidos:** si un componente exige un permiso que nadie define con nivel
   `signature`, no se considera protegido.
3. **Deep links:** mostrarlos como "entradas públicas por enlace", con su esquema, en lugar de ocultarlos.
4. **Credenciales escritas a mano:** nombres sospechosos en `strings.xml` y en el código, con filtros.
5. **`overridePins` en certificados del sistema** y `minSdkVersion` antiguo, como hallazgos de gravedad baja.

## 8. Después de las mejoras (reanálisis de las 9 APKs)

Se implementaron las mejoras 1, 2, 3, 5 (`overridePins`) y parte de la 4 (credenciales en formatos inequívocos), y se
volvieron a analizar las 9 APKs con la versión 4 de los hechos. Detalle de cada decisión en `DECISIONES.md`.

**Permisos.** Ahora leemos también las etiquetas escritas con espacio de nombres (`<android:uses-permission>`), igual
que Android. En InsecureBankv2 aparecen 3 permisos que **MobSF y Exodus también pierden**: `READ_PHONE_STATE`,
`READ_EXTERNAL_STORAGE` y `READ_CALL_LOG` (12 permisos frente a 9). En las otras 8 apps coincidimos al 100 % con MobSF.

**Rastreadores** (mismos 11 rastreadores de terceros confirmados en el arbitraje):

| | Encontró (correctos) | Falsos positivos | Precisión | Cobertura |
|---|---|---|---|---|
| Este proyecto, antes (16 firmas) | 9 | 0 | 100 % | 82 % |
| **Este proyecto, ahora** (16 propias + 408 de Exodus convertidas a prefijos) | **11** | **0** | **100 %** | **100 %** |
| Exodus / MobSF (432 firmas) | 10 | 2 | 83 % | 91 % |

- Detectamos Tag Manager (InsecureBankv2) y Mapbox (Facebook), y mantenemos Braze en X, que Exodus pierde.
- En TikTok **no** reportamos Pangle: las firmas importadas usan el paquete del SDK de anuncios, no `com.bytedance`.
- En Facebook, los SDKs de Meta (Audience Network, Places, Share, Notifications, Flipper) se muestran marcados como
  **de la misma empresa** y no suman al puntaje de privacidad. *Facebook Analytics* ya no aparece.
- **Advertencia honesta:** las 9 APKs son las mismas con las que se encontraron los fallos, así que el 100 % es sobre
  el conjunto de entrenamiento. Para una cifra justa habría que medir con apps nuevas.

**Configuración.** Los deep links de OVAA (`oversecured://ovaa/…`) se muestran como entrada pública informativa
(no suman puntos). Los componentes protegidos por un permiso débil o no definido se cuentan aparte: Facebook,
WhatsApp, TikTok y Telegram tienen alguno. TikTok declara `overridePins` en los certificados del sistema.

**Datos expuestos.** Encontramos las credenciales de `test_url` de OVAA (`url_credentials`, gravedad alta) y la clave
de AWS de AndroGoat (documentada como *Cloud Service*), sin mostrar nunca la contraseña ni la clave completa. Al revisar
los resultados apareció un falso positivo en WhatsApp: una «clave privada» que era solo el encabezado PEM, una
constante para dar formato. El patrón ahora exige el cuerpo de la clave. La URL de Firebase que documenta AndroGoat
no está en ningún archivo de su APK publicada. InsecureBankv2 sigue sin hallazgos de credenciales: las suyas no
tienen un formato reconocible.

**Puntajes nuevos** (0 = mejor):

| App | Antes | Ahora (privacidad / seguridad) | MobSF (100 = mejor) |
|---|---|---|---|
| Linterna | 2 | 2 (0 / 6) | 33 |
| OVAA | 18 | 28 (0 / 70) | 48 |
| AndroGoat | 33 | 40 (0 / 100) | 39 |
| Telegram | 43 | 44 (26 / 72) | 27 |
| X | 50 | 50 (56 / 42) | 24 |
| TikTok | 44 | 51 (44 / 62) | 21 |
| WhatsApp | 46 | 52 (37 / 75) | 20 |
| InsecureBankv2 | 51 | 57 (39 / 83) | 40 |
| Facebook | 59 | 62 (48 / 84) | 16 |

Con las mejoras, el **orden de las cinco apps comerciales coincide exactamente con el de MobSF** (Facebook, WhatsApp,
TikTok, X, Telegram, de más a menos riesgo). Antes solo coincidían los extremos. La seguridad subió en las apps grandes
porque ahora se cuentan los componentes con permisos débiles; la privacidad de Facebook bajó porque sus SDKs de Meta
ya no se cuentan como de terceros.

**Lo que sigue pendiente:** credenciales escritas a mano sin formato reconocible (InsecureBankv2, la clave AES de
OVAA) y `minSdkVersion` antiguo.
