# Auditoría técnica — Qué sabe tu APK

Fecha: 2026-11-26. Versión auditada: rama `proyecto-completo` (commit `fb93c60` más los cambios sin confirmar de "Apps del celular").
Casos reales: **TikTok 48.0.3**, **WhatsApp 2.26.46.82** (analizados desde el celular), **Simple Flashlight 5.10.1**,
**Briar 1.5.24** y **Tusky 33.1** (F-Droid).

## Cómo se auditó

| Nivel | Pregunta | Método | Independiente del sistema |
|---|---|---|---|
| 1. Procesar | ¿Termina sin error? | Resultados guardados en caché y en Mis apps | No |
| 2. Extraer | ¿Lo extraído está en el APK? | Lector propio del Manifest binario (AXML) y de la tabla de clases DEX, **sin androguard** (`indep_apk.py`), comparado campo por campo | **Sí** |
| 3. Interpretar | ¿Lo extraído significa lo que decimos? | Contraste con la documentación de Android (cambios de comportamiento por versión) e inspección del código que origina cada hallazgo | Parcial |
| 4. Concluir | ¿Las inferencias se sostienen? | Revisión regla por regla de `rules.json` y de los grafos de TikTok y WhatsApp | Revisión crítica |
| 5. Presentar | ¿Se entiende y respeta la jerarquía? | Informes completos de TikTok y WhatsApp contra las dos bases | Revisión crítica |

**Actualización (Fase 1):** con el celular conectado se copiaron los `base.apk` de TikTok y WhatsApp a `apks/real/`
(ignorado por git). Sus SHA-256 coinciden con los análisis auditados y pasaron la comparación independiente: los
mismos permisos, SDK, componentes y clases (159 251 y 125 277). `dumpsys package` muestra además qué permisos
concediste de verdad: a TikTok solo *Contactos*.

**Fuentes independientes que no se pudieron usar.**
- **Exodus Privacy**: sus páginas devolvieron contenido ajeno al informe, así que no sirvieron como referencia.
- **APKs de TikTok y WhatsApp**: se borraron después del análisis, como está diseñado, y el celular ya no estaba conectado. Por eso el nivel 2 solo se validó con Simple Flashlight.

Etiquetas usadas: **CONFIRMADO** (hay evidencia reproducible), **SOSPECHA** (indicios sin prueba directa) y **NO VERIFICABLE** (faltan datos o fuentes).
Gravedad: **Crítica** (conclusión falsa presentada al usuario), **Alta**, **Media** y **Baja**.

---

## 1. Lo que funciona y tiene evidencia

| Qué | Evidencia |
|---|---|
| Lectura del Manifest: permisos, minSdk y targetSdk, flags de `<application>`, componentes | Flashlight: 3/3 permisos, 40/40 componentes, SDK 23/34 y `allowBackup` **idénticos** a los del lector independiente |
| Enumeración de clases de los DEX (multidex incluido) | Flashlight: 5062 clases con androguard y 5062 con el lector independiente |
| Detección de rastreadores *dada la lista de firmas* | Con las clases del lector independiente se obtiene el mismo resultado que con androguard |
| Algoritmos matemáticos (conjuntos, Warshall, AFD, BFS, encadenamiento hacia adelante) | 74 pruebas unitarias. El AFD es equivalente a la expresión regular en 1000 cadenas |
| Regla de "pocos datos" en Mis apps | TikTok contra Mis apps (4 apps): no marca excesivos y lo dice |

**Conclusión del nivel 2:** la *extracción cruda* es fiable. Los problemas están en la **interpretación** y en las **conclusiones**.

---

## 2. Errores confirmados

### E1 · Crítica · CONFIRMADO — Se ignora `maxSdkVersion` de los permisos
- **Evidencia:** en Flashlight, `<uses-permission android:name="CAMERA" android:maxSdkVersion="23">` (lector independiente). La app solo pide la cámara en Android 6.0; en Android 7 o superior no la tiene. Aun así, el sistema la marca como confirmada y construye la cadena Cámara → Fotos que tomas → Tu rostro → "Exposición de personas que no instalaron la app (como Cambridge Analytica)".
- **Causa:** `manifest_tree.py` solo lee `name` de `uses-permission`.
- **Solución:** leer `maxSdkVersion` y `usesPermissionFlags`. Clasificar cada permiso como vigente o "solo en Android ≤ N" y excluir de P los que no aplican a Android actual.

### E2 · Alta · CONFIRMADO — Los "permisos latentes" vienen de código de librerías y no indican capacidad
- **Evidencia:** los latentes de Flashlight (ubicación, contactos, galería, cuentas) salen de `com.bumptech.glide…` (Glide, que carga URIs de contactos de forma genérica) y de `g.c0` (AppCompat TwilightManager, que consulta la última ubicación para el modo noche). La app no puede usar nada de eso sin el permiso.
- **Evidencia:** TikTok tiene SMS como latente y WhatsApp tiene apps instaladas (PKGS) y calendario como latentes. Desde Android 8, `getAccountsByType` funciona sin GET_ACCOUNTS para cuentas propias. Desde Android 11, `getInstalledPackages` funciona sin QUERY_ALL_PACKAGES (filtrado por `<queries>`). Las APIs de verificación por SMS (SMS Retriever o User Consent) no requieren READ_SMS.
- **Evidencia:** el mapeo de Axplorer de androguard solo existe para API 16–25. Con targetSdk de 34 o 36, `get_permissions` lanza un error que se ignora en silencio: **esa vía no funciona con ninguna app moderna**.
- **Efecto:** en TikTok, contra Mis apps, "SMS" aparece como **predicción con probabilidad 0 %** y "desbloquea" siete consecuencias (finanzas, identidad, venta a intermediarios…).
- **Solución:**
  - Latente = referencia a la API **desde el paquete propio de la app**, no desde librerías conocidas, interpretada según el targetSdk.
  - Presentarla como "posibilidad técnica", nunca como predicción.
  - Quitar Axplorer o usarlo solo cuando corresponda al nivel de API.
  - No mostrar nunca predicciones con probabilidad 0.

### E3 · Alta · CONFIRMADO — Falsos positivos en "Datos expuestos"
| Hallazgo mostrado | Qué es realmente |
|---|---|
| TikTok: `http://cv.iptc.org/newscodes/digitalsourcetype/...` (×2) | Identificadores de vocabulario IPTC (metadatos de imágenes generadas por IA), no conexiones |
| TikTok: `http://test.com` | Cadena de prueba |
| TikTok: IP `149.112.112.112` como "infraestructura interna" | DNS público de Quad9 |
| TikTok: IP `22.7…` | Probablemente un número de versión |
| WhatsApp: IPs `2.23…`, `2.26…` | Números de versión de WhatsApp (2.23.x.y). El filtro solo descarta versiones con todos los octetos menores que 10 |
| WhatsApp: `http://tiny.jio.com/.*$` | Una **expresión regular**, no una URL |
| WhatsApp: `http://www.android.com/` | Constante habitual de librerías |
| Claves `AIza…` en `strings.xml` | Claves de Firebase o Google que **están diseñadas para ir en el APK** y se restringen por paquete y firma. Afirmar "cualquiera puede usarla a nombre de la empresa" exagera |

- **Además:** la descripción "Tus datos viajan sin cifrado" se afirma solo porque existe una cadena `http://`.
- **Solución:**
  - Lista de exclusión: espacios de nombres XML y vocabularios, dominios de ejemplo, patrones regex.
  - Detectar IPs con contexto (que no estén dentro de una versión) y tener una lista de DNS y servicios públicos.
  - Reclasificar las claves `AIza` como "clave pública de Google (normalmente restringida)", con gravedad baja.
  - Redactar como "texto encontrado", no como conexión.

### E4 · Alta · CONFIRMADO — Las "posibles fugas" son alcanzabilidad en el grafo, no flujo de datos, y los caminos tienen errores
- **Evidencia:** en WhatsApp, `AudioRecord.<init> → X.SrV.run → HttpURLConnection.disconnect`. Pasa por un `run()` genérico de un ejecutor, que en una app grande alcanza casi cualquier cosa.
- **Evidencia:** camino con un nodo repetido: `VerifyPhoneNumber.A5q → onCreate → VerifyPhoneNumber.A5q` (el camino hacia los llamadores y el BFS hacia adelante se concatenan sin deduplicar).
- **Evidencia:** la "fuga" de registro de llamadas de WhatsApp está en `registration.verifyphone`: es la verificación por llamada perdida, una función declarada.
- **SOSPECHA:** TikTok da **0 fugas** con 2 millones de aristas. Probablemente es un falso negativo: los sumideros solo cubren `HttpURLConnection`, `URL`, `okhttp3` (sin ofuscar), `Socket`, Volley y Retrofit, y TikTok usa su propia pila de red (TTNet/Cronet). El informe dice "no se encontraron", lo que se lee como "no hay".
- **Solución:**
  - Renombrar a "Caminos de código entre un dato sensible e internet (no prueba que se envíe)".
  - Corregir la construcción del camino.
  - Informar la cobertura: si no se reconoce ningún sumidero de red, mostrar "no se pudo evaluar" en lugar de "0".

### E5 · Media · CONFIRMADO — "Componentes exportados" marca exportaciones obligatorias o por diseño
- **Evidencia en Flashlight:**
  - los 19 `activity-alias` del ícono (selector de color del lanzador);
  - las actividades de configuración de widgets (Android exige que se exporten);
  - los receptores `APPWIDGET_UPDATE`, que solo emite el sistema.
- **Evidencia en TikTok:** `net.openid.appauth.RedirectUriReceiverActivity` (redirección OAuth, que tiene que ser pública).
- **Problema de redacción:** "saltarse pasos de seguridad" se afirma para todos los casos.
- **Solución:** separar las exportaciones esperadas (lanzador, widgets, acciones protegidas del sistema, enlaces BROWSABLE) de las que no lo son. Mostrar el tipo y el motivo; dejar el riesgo solo para servicios y proveedores exportados sin permiso.

### E6 · Media · CONFIRMADO — Permisos relevantes no se interpretan
- **Evidencia:** TikTok declara 64 permisos y solo se interpretan 7. Fuera del mapeo quedan:
  - `ACCESS_COARSE_LOCATION` (una app que solo tenga este permiso aparece "sin ubicación");
  - `com.google.android.gms.permission.AD_ID` (identificador publicitario, clave para el rastreo);
  - `ACCESS_MEDIA_LOCATION` (necesario para leer la ubicación de las fotos);
  - `READ_MEDIA_VISUAL_USER_SELECTED` (acceso parcial a la galería, Android 14);
  - `SYSTEM_ALERT_WINDOW`, `NFC`, `USE_BIOMETRIC`, `FOREGROUND_SERVICE_MICROPHONE`, `MANAGE_OWN_CALLS`…
- **Mapeo cuestionable:** `ACCESS_WIFI_STATE` es un permiso *normal* (se concede sin preguntar) y se trata como sensible.
- **Solución:** ampliar el mapeo con niveles de protección (normal, peligroso, especial, del fabricante) y mostrar los no interpretados agrupados, no ocultos.

### E7 · Media · CONFIRMADO — Otros defectos de presentación y datos
- Componente con nombre vacío (`''`) en TikTok.
- "Puede tardar entre 10 segundos y un minuto", cuando TikTok tardó **602 s** y WhatsApp **658 s**.
- Los secretos se limitan a 3 por tipo sin decirlo.

---

## 3. Lo que funciona pero no tiene la exactitud validada

| Qué | Estado | Por qué |
|---|---|---|
| Rastreadores en TikTok (AdMob, AppsFlyer, Firebase Analytics) | **SOSPECHA** de AdMob | El prefijo `com.google.android.gms.ads` incluye `gms.ads.identifier`, la librería del identificador publicitario que usan AppsFlyer y otros SDKs **sin** AdMob |
| Cobertura de rastreadores | **NO VERIFICABLE** aquí | Hay 16 firmas frente a más de 400 en Exodus. "0 rastreadores" significa "ninguno de estos 16", y el informe no lo dice |
| Texto plano (`usesCleartextTraffic=true`) en TikTok | **SOSPECHA** | Desde Android 7, si existe `networkSecurityConfig`, este prevalece sobre el atributo, y no se lee |
| Copias de seguridad (`allowBackup`) | **SOSPECHA** | No se consideran `dataExtractionRules` ni `fullBackupContent`. Con targetSdk ≥ 31, `adb backup` ya no copia los datos |
| Extracción de TikTok y WhatsApp | **NO VERIFICABLE** | Los APKs se borraron. Solo Flashlight pasó la comparación independiente |
| Prueba de regresión | **No es validación** | `test_integration.py` compara contra un JSON que **generó el mismo sistema**: detecta cambios, no errores |

---

## 4. Dependencia de las simulaciones

### S1 · Alta · CONFIRMADO — "Excesivos", predicciones y vecinos de apps reales se juzgan con frecuencias inventadas
- **Evidencia:** las probabilidades de `build_demo_dataset.py` vienen del prototipo. Por ejemplo, `ACCESS_WIFI_STATE` sale en el 2 % de las apps de mensajería simuladas; en las apps reales está casi siempre, porque lo agregan las librerías de Google.
- **Efecto en WhatsApp:** marca como **excesivos** ubicación, registro de llamadas, SMS, Wi-Fi y cuentas, aunque los SMS y las llamadas son su función (verificación del número, llamadas).
- **Efecto en TikTok:** la predicción "Cuentas: 53 % de las apps de su categoría lo pide" es un número simulado presentado como dato del mundo real.
- **Efecto en la comparación:** los 8 vecinos de TikTok son apps simuladas ("Snap Go 9", "Vibe Max").
- La interfaz sí muestra "Comparación con datos de demostración", pero los textos ("la mayoría de apps de su categoría no lo piden") se leen como hechos.
- **Solución:**
  - Con la base de demostración, no calificar una app real como "excesiva", o rotularlo como simulado en cada afirmación.
  - Construir una base real mínima (F-Droid más APKs propias) antes de emitir juicios estadísticos.

### S2 · Media · CONFIRMADO — Los umbrales y pesos se calibraron con datos simulados
El umbral de típico (0.5), los pesos del puntaje y θ=0.8 se ajustaron para que la demostración "se viera bien". No hay evidencia de que discriminen con apps reales.

---

## 5. Problemas de las inferencias ("Qué sabe de ti")

### B1 · Crítica · CONFIRMADO — Cadenas de un solo eslabón llegan a consecuencias graves
- Todas las reglas de capa 2 usan **OR** sobre un único dato. Basta un permiso para llegar a la capa 3:
  - Cámara → fotos → **tu rostro** → **exposición de terceros (Cambridge Analytica)**;
  - Contactos → **tu círculo cercano** → **exposición de terceros**;
  - Bluetooth o Wi-Fi → **con quién convives** (`conv` = bt OR wifi);
  - Galería → **dónde vives** → (con la identidad) **venta a intermediarios de datos**.
- Las capas 2 y 3 tienen el **mismo estado** (`deducible`) que la capa 1. El panel dice "la app ya podría saberlo con los permisos que tiene" tanto para "Coordenadas actuales" como para "Venta a intermediarios de datos".
- **Solución:** un modelo de cuatro niveles visible en cada nodo:
  1. **Hecho:** declarado en el APK, verificable.
  2. **Capacidad técnica:** puede obtener el dato si el usuario concede el permiso.
  3. **Inferencia posible:** requiere acumular y procesar datos; la apoyan estudios.
  4. **Riesgo:** depende de prácticas de la empresa (venta, publicidad); no se deduce del APK.

  Reescribir las reglas con condiciones mínimas (AND) y el contexto de Android.

### B2 · Alta · CONFIRMADO — Las descripciones de la capa 1 ignoran las restricciones de Android
| Nodo | Dice | Realidad (Android 10–16) |
|---|---|---|
| `gal` "Galería + ubicación de cada foto" | Desde MEDIA | La ubicación EXIF se oculta sin `ACCESS_MEDIA_LOCATION` (desde Android 10). Además existe el acceso parcial (`READ_MEDIA_VISUAL_USER_SELECTED`) |
| `wifi` "Redes Wi-Fi cercanas" | Desde ACCESS_WIFI_STATE | Escanear o leer el SSID exige también permiso de ubicación (desde Android 8.1/10) |
| `cue` "Correos de tus cuentas" | Desde GET_ACCOUNTS | Desde Android 8, solo las cuentas propias o las que el usuario elige |
| `apps` "Todas las apps" | Desde QUERY_ALL_PACKAGES | Es correcto, pero no se considera `<queries>` (visibilidad parcial sin el permiso) |
| `bt` "Dispositivos cercanos" | Desde BLUETOOTH_SCAN | Con `usesPermissionFlags="neverForLocation"`, la app se compromete a no derivar la ubicación (no se lee) |
| Permisos "Sabe dónde estás" | Presente indicativo | Declarar no es conceder ni usar. Debe decir "puede…, si se lo permites" |

### B3 · Media · CONFIRMADO — Las consecuencias de la capa 3 no dependen del APK
`broker` (venta), `precio` y `psico` describen prácticas comerciales. El APK no aporta evidencia de ellas. Dos fuentes siguen "a verificar" (`precio`, `supl`).

### B4 · Media · CONFIRMADO — Predicciones poco fundadas
- Se basan en la co-ocurrencia de permisos en datos simulados.
- Se muestran con probabilidad 0 % cuando son latentes (E2).
- La segunda actualización encadena dos estimaciones sin propagar la incertidumbre.

---

## 6. Organización y presentación

| # | Gravedad | Problema | Evidencia |
|---|---|---|---|
| C1 | Alta | El puntaje se satura: TikTok **100**, WhatsApp **100** | Suma lineal con tope 100, inflada por los falsos positivos E3–E5. No distingue entre apps |
| C2 | Alta | Se mezclan niveles epistémicos en la constelación y el panel | B1 |
| C3 | Media | 57 de los 64 permisos de TikTok sin explicación | E6 |
| C4 | Media | "0 fugas" o "0 rastreadores" se leen como "limpio" | E4, cobertura de firmas |
| C5 | Media | La evidencia no se puede seguir: el rastreador no indica qué clases lo prueban, y el latente no indica qué código lo origina | Estructura de `trackers` y `latent` |
| C6 | Baja | Resúmenes truncados ("y 47 más", 3 secretos por tipo) sin acceso al detalle | `config_checks.py`, `find_secrets` |

---

## 7. Limitaciones para analizar APKs reales (robustez)

| # | Gravedad | Limitación | Estado |
|---|---|---|---|
| D1 | Alta | Apps grandes: 10–11 min en una sola petición HTTP, grafo de 2 millones de aristas en memoria | CONFIRMADO (`stats.seconds`) |
| D2 | Alta | Sin trazabilidad: se borra el APK, no se guarda la evidencia por hallazgo ni la versión de firmas y reglas | CONFIRMADO |
| D3 | Media | Solo `base.apk`: el código de los splits de funciones dinámicas no se analiza; `.apks`/`.xapk` se rechazan | CONFIRMADO por diseño |
| D4 | Media | Ofuscación, reflexión, código nativo y empaquetadores: no se informa qué parte se pudo cubrir | CONFIRMADO (WhatsApp con nombres `X.SrV`) |
| D5 | Media | APK sin `classes.dex` (solo recursos) → error en vez de un informe parcial | CONFIRMADO por código (`loader.py`) |
| D6 | Media | Permisos de fabricante (`com.huawei…`, `com.sec…`, `com.oplus…`) ignorados en silencio | CONFIRMADO |
| D7 | Media | Pruebas: casi todas con datos sintéticos; la única con APK real se compara consigo misma | CONFIRMADO |

---

## 8. Plan de mejoras priorizado

Principio: **no rehacer**. Corregir la interpretación y la honestidad de las conclusiones, conservar la extracción (que está validada) y los algoritmos.

### Fase 1 — Exactitud de la interpretación (lo que hoy produce conclusiones falsas)
1. **Permisos según la versión** (E1, E6, B2): leer `maxSdkVersion` y `usesPermissionFlags`; ampliar el mapeo (COARSE, AD_ID, MEDIA_LOCATION, VISUAL_USER_SELECTED); agregar el nivel de protección; mostrar los no interpretados agrupados.
2. **Latentes honestos** (E2): solo código propio de la app, con la clase y el método como evidencia; interpretación por targetSdk; quitar Axplorer en los niveles sin mapeo; nada de predicciones con probabilidad 0.
3. **Datos expuestos sin ruido** (E3): exclusiones, IPs con contexto, reclasificación de las claves `AIza`, redacción como "texto encontrado".
4. **Configuración** (E5 y las sospechas de texto plano y copias de seguridad): exportaciones esperadas aparte; leer `networkSecurityConfig`, `dataExtractionRules` y el targetSdk.
5. **Caminos de datos** (E4): corregir el camino repetido; renombrar; informar la cobertura de sumideros.

### Fase 2 — Solidez de las inferencias
6. **Modelo de cuatro niveles** (Hecho, Capacidad, Inferencia posible, Riesgo) en el backend y en cada nodo y texto.
7. **Reescribir `rules.json`** con condiciones mínimas (AND), requisitos de Android y fuentes revisadas; eliminar los saltos de B1.
8. **Prueba de propiedad automatizada:** ningún nodo de capa 3 puede depender de un solo permiso; ningún nodo se muestra sin una cadena de evidencia.

### Fase 3 — Presentación y comparación
9. **Puntaje** por dimensiones (privacidad y seguridad), sin saturación y con su desglose.
10. **Juicios estadísticos** ("excesivo", predicciones) solo con una base real suficiente. Con la demostración, rotularlos como simulados en cada frase.
11. **Evidencia visible:** cada hallazgo con su prueba (atributo del Manifest, clase o archivo).

### Fase 4 — Trazabilidad, robustez y validación independiente
12. **Guardar la evidencia** y las versiones de reglas y firmas en el resultado; opción de conservar el APK en `apks/` (ignorado por git) para volver a auditarlo.
13. **Lector independiente como prueba automática** (Manifest y clases) sobre todos los APKs de `apks/`.
14. **Conjunto de validación con expectativas escritas a mano** a partir de fuentes externas (ficha de F-Droid, Manifest), no generadas por el sistema: 5–10 APKs de F-Droid más los de su celular.
15. **Rendimiento:** límite de tiempo por fase con un indicador de cobertura y un mensaje de duración realista.

### Fuera de alcance por ahora
Ampliar las firmas a las de Exodus (requiere revisar su licencia), el análisis de splits y de código nativo, y el flujo de datos real (taint analysis).

---

## 9. Estado después de la Fase 1 (2026-11-27)

Pruebas: **96 pasan** (antes 74). Entre las nuevas:
- `test_auditoria_fase1.py`: 15 pruebas, una por error confirmado, con cadenas reales de TikTok y WhatsApp;
- `test_validacion_independiente.py`: compara androguard con `backend/tests/indep_apk.py` para cada APK de `apks/`.

La regresión de Flashlight se regeneró después de revisar la diferencia: CÁMARA sale de P y ACCOUNTS de los latentes.

### Resuelto

| # | Antes | Ahora (verificado con APKs reales) |
|---|---|---|
| E1 | Flashlight: CÁMARA → … → "exposición de terceros" | CÁMARA figura como "solo Android ≤ 6"; P = ∅ |
| E2 | Latentes de Glide y AppCompat; Axplorer muerto; "SMS 0 %" como predicción | Latentes con clase de evidencia y origen; sin librerías conocidas; nunca predicción con probabilidad 0 |
| E3 | TikTok 7 y WhatsApp 6 datos expuestos, casi todos falsos | TikTok 4 (clave Google e IPs de Google Cloud, gravedad baja); WhatsApp 2 claves (baja). 83 URLs de WhatsApp descartadas por la configuración de red |
| E4 | Camino con método repetido; sumideros de librerías nunca reconocidos | Caminos simples; TikTok: 38 sumideros de red (TTNet/Cronet) y 2058 de rastreadores; cobertura visible |
| E5 | Flashlight 26 exportaciones | 1 (`SharedThemeReceiver`, que sí acepta una acción propia sin protección) |
| E6 | 7 de 64 permisos interpretados | Más ubicación aproximada, identificador publicitario y ubicación de fotos; los 64 clasificados por nivel AOSP |
| AdMob | Detectado en TikTok | Descartado: solo estaba `gms.ads.identifier` |
| Texto plano | WhatsApp sin detectar, TikTok por el motivo equivocado | Ambos por `network_security_config`; además "confía en certificados del usuario" (WhatsApp) |
| B2 | Wi-Fi o galería solos daban "dónde vives" | Wi-Fi cercano = Wi-Fi + ubicación precisa; ubicación de fotos = galería + `ACCESS_MEDIA_LOCATION` |
| D-texto | "10 s a 1 min" | Duración realista (TikTok 817 s, WhatsApp 991 s) |

Puntaje: TikTok **100 → 55**; Flashlight 16 → 16.

### Sigue pendiente (Fases 2 y 3)

- **B1:** las cadenas de un solo eslabón hacia la capa 3 siguen (CÁMARA → rostro → terceros; Bluetooth → con quién convives) y todas las capas tienen el mismo estado. → Fase 2.
- **S1, C1:** WhatsApp sigue en **100** por 5 "excesivos" calculados contra **datos simulados** (texto ya rotulado "datos simulados") y por 5 caminos de código. → Fase 3.
- **E4 (parcial):** los caminos siguen siendo alcanzabilidad por métodos genéricos (`run()`). Están bien rotulados, pero no distinguen un uso normal de uno dudoso. TikTok da 0 caminos aunque sí tiene sumideros: probablemente sus llamadas pasan por interfaces o reflexión.
- **C nuevo, CONFIRMADO:** la constelación de una app real (10 permisos y 10 datos) **se satura**: las etiquetas se enciman alrededor del centro. Se diseñó para los ~5 permisos de los datos simulados. → Fase 3.
- **Latentes ofuscados:** en Flashlight siguen 3 latentes de clases ofuscadas (`c8.f`, `b8.g`, `a8.j`) que probablemente son librerías. Se muestran como "origen no identificado", que es honesto, pero no se puede afinar sin desofuscar.
- **Firebase Analytics en TikTok:** solo 2 clases la respaldan. Puede ser un resto de la librería y no un uso real. SOSPECHA.
- **Trazabilidad (D2):** el APK sigue borrándose tras analizarlo desde la web. Los de `apks/` se conservan a mano.

---

## 10. Estado después de la Fase 2: solidez de las inferencias (2026-11-27)

Pruebas: **108 pasan**. `test_auditoria_fase2.py` (13 pruebas) verifica **propiedades de toda la base de reglas**, no
solo ejemplos: si alguien agrega una regla que vuelve a saltar de un permiso a un riesgo, la suite falla.

### Cambios
- **Modelo de cuatro niveles** en cada nodo del grafo (`level`) y en la interfaz (insignia, color y explicación):
  1. **Hecho:** el permiso está declarado. Declararlo no significa tenerlo concedido.
  2. **Capacidad técnica:** puede obtener el dato si el usuario concede el permiso.
  3. **Inferencia posible:** cada regla dice qué más haría falta (`requires`).
  4. **Riesgo:** depende de la empresa y solo se considera si el APK aporta evidencia (`needs`: internet, rastreadores
     o SDK de anuncios). La evidencia concreta se muestra en el panel.
- **Reglas reescritas** (B1):
  - "con quién convives" exige Bluetooth **y** ubicación en segundo plano, y se anula si la app declara `neverForLocation`;
  - "círculo cercano" sale de llamadas o SMS, no de la agenda;
  - "datos de terceros" sale de la agenda o del registro de llamadas, ya no de "tu rostro";
  - "vida sentimental" solo sale de las apps de citas;
  - "perfil publicitario" ya no sale de la rutina;
  - "venta a intermediarios" exige un rastreador detectado;
  - nueva inferencia "tu actividad en otras apps", a partir del identificador publicitario (Binns et al. 2018).
- **Se eliminaron** `precio` y `supl` (B3): sus fuentes estaban marcadas "a verificar" y nunca se verificaron.
- **Predicciones** (B4):
  - la actualización 2 muestra la probabilidad conjunta P(q₁)·P(q₂|q₁);
  - no se predicen permisos que la app limitó a Android antiguo (la linterna ya no "podría pedir Cámara 90 %").
- **Riesgos alcanzables con un solo permiso**: quedan fijados en una lista explícita, cada uno con su
  justificación (`SINGLE_PERMISSION_RISKS`):
  - ubicación en segundo plano;
  - agenda y registro de llamadas (son datos de terceros);
  - SMS;
  - lista de apps;
  - identificador publicitario.

### Resultado con las apps reales

| App | Antes de la auditoría | Después de la Fase 2 |
|---|---|---|
| Linterna | 1 permiso → … → "exposición de terceros (Cambridge Analytica)" | 0 permisos sensibles en Android actual: ningún dato, inferencia ni riesgo |
| TikTok | 7 riesgos y consecuencias, todos "deducibles" | 2 riesgos con evidencia: perfil publicitario (AppsFlyer + AD_ID) y datos de terceros (agenda + INTERNET) |
| WhatsApp | 6 consecuencias, incluida "precios a tu medida" | 2 riesgos: perfil publicitario (AD_ID) y datos de terceros. Ya no aparece "venta a intermediarios", porque no tiene rastreadores |

### Sigue pendiente (Fase 3)
- Juicios estadísticos contra datos simulados: los "excesivos" de WhatsApp y las predicciones (S1).
- Puntaje saturado: WhatsApp sigue en 100 (C1).
- Constellation saturada con apps reales (C).
- Los caminos de datos siguen siendo alcanzabilidad: están bien rotulados, pero no se distingue la función normal de la dudosa.

---

## 11. Estado después de la Fase 3: presentación y comparación (2026-11-27)

Pruebas: **113 pasan** (`test_auditoria_fase3.py`, 5 nuevas).

### Cambios
- **Puntaje por dimensiones** (C1). Ahora es `round(0.6·privacidad + 0.4·seguridad)`, y cada partida tiene su tope:
  - privacidad: rastreadores (los de anuncios pesan más), riesgos con evidencia, datos sensibles a su alcance y
    permisos excesivos (estos solo con una base válida);
  - seguridad: texto plano, certificados del usuario, depuración, componentes abiertos, copias de seguridad y
    datos expuestos de gravedad media o alta;
  - los caminos de datos no suman, porque no prueban un envío.

  El informe muestra el desglose ("¿De dónde sale el puntaje?") y los pesos están en `config.json`.
- **Juicios estadísticos solo con una base válida** (S1). Una app real comparada con la base de demostración no
  recibe "excesivos" en el puntaje: el informe explica por qué y muestra la lista como ilustrativa ("apps simuladas").
  Lo mismo en la comparación de la galaxia.
- **Constelación legible con apps reales.** Las etiquetas se colocan por prioridad sin solaparse (lo enfocado, luego los
  riesgos, las inferencias, los datos y los permisos); las que no caben aparecen al pasar el cursor. En TikTok: 29 nodos,
  6 etiquetas diferidas y ninguna encimada (antes todas se pisaban alrededor del centro).
- **Evidencia de los latentes** en el informe: clase, número de clases y origen (código propio o no identificable).
- **Aviso de análisis antiguo:** si un resultado es anterior a las correcciones (`facts_version < 3`), el informe pide
  volver a subir la APK.

### Resultado con las apps reales

| App | Antes de la auditoría | Fase 1 | Fase 3 (privacidad / seguridad) |
|---|---|---|---|
| Linterna | 16 | 16 | **2** (0 / 6) |
| TikTok | **100** | 55 | **44** (44 / 45) |
| WhatsApp | **100** | 100 | **46** (37 / 60) |

Los 807 ejemplos de la demostración quedan repartidos así: 378 bajo, 411 medio y 18 alto (mediana 31).

### Lo que sigue pendiente
- **Briar y Tusky** en Mis apps son análisis anteriores a la Fase 1: sus datos expuestos probablemente sean falsos
  positivos ya corregidos. Hay que volver a subirlas (sus APKs no están en la PC) y el informe lo avisa.
- **Base real de comparación:** con menos de 10 apps reales por categoría no hay juicios estadísticos. Es el
  comportamiento correcto, pero limita la comparación hasta que Mis apps crezca.
- **Caminos de datos:** siguen siendo alcanzabilidad en el grafo (por ejemplo, métodos `run()` genéricos). Ya no suman
  al puntaje y están bien rotulados; distinguir el uso normal del dudoso requeriría análisis de flujo de datos (fuera de
  alcance).
- **Pesos del puntaje:** se fijaron por criterio y se comprobó que discriminan en 5 apps reales y en la demostración.
  Con más apps reales convendría recalibrarlos.
- **Firmas de rastreadores:** siguen siendo 16; una app sin rastreadores "de la lista" puede tener otros. El informe
  ya lo dice.
