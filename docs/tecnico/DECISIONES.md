# Decisiones y puntos sin verificar

Registro de lo que la especificación no fijaba (o que hubo que ajustar) y de lo que no se pudo comprobar.
La fuente de verdad es `docs/especificacion/SPEC.md`.

## Cambios pedidos por el equipo (captura de la conversación) — todos aplicados

| Punto | Cómo quedó |
|---|---|
| Quinto punto del informe: "Configuración insegura" | Sección 5 del informe, sale del mismo recorrido del árbol del Manifest (`config_checks.py`) |
| "Cómo se calculó" fuera del informe | No existe en la interfaz. Modo exposición oculto con la tecla **M** (fórmulas con los valores de la app) |
| Regla lógica como botón pequeño al final del panel | "＋ Ver regla lógica" / "＋ Ver nombre técnico", cerrado por defecto, en los 4 estados de nodo, también en los predichos |
| Predicciones encadenadas | Actualización 1 → tarjeta "Y después de esa actualización…" → actualización 2; arista q₁ → q₂ y resaltado conjunto |
| Comparar con panel a la derecha + líneas a los 8 vecinos | Implementado así (clic en otro punto abre el panel sin salir de la vista) |

## Dos bases de comparación (pedido del equipo, después de la primera versión)

- **Demostración** (807 apps simuladas, fija) y **Mis apps** (APKs reales, empieza vacía y crece). Un selector en el
  inicio y en Comparar elige la activa; se recuerda en el navegador (`localStorage`, con la demostración por defecto).
- **Toda APK subida entra a Mis apps**, esté activa la base que esté, para no perderla. Las bases nunca se mezclan:
  mezclar apps simuladas con reales contaminaría las frecuencias.
- **Mis apps se recalcula en cada cambio** (agregar, quitar, cambiar categoría): `stats.json` y `galaxy.json` en
  `backend/data/mine/`. El layout de la galaxia pasó a `analysis/galaxy_layout.py` para usarlo también aquí.
  Con unos cientos de apps tarda unos segundos; si se vuelve lento, habría que recalcular solo al cambiar de base.
- **Categoría de una app nueva**: se sugiere por k-vecinos con la demostración mientras Mis apps tenga menos de
  30 apps (antes no hay vecinos suficientes); después, con Mis apps. Queda marcada "sugerida" hasta que alguien la
  confirme o la corrija en el encabezado del informe. Así subir no se interrumpe con una pregunta.
- **Pocos datos** (`min_category_apps` = 10 en `config.json`): si la categoría tiene menos apps en la base activa,
  no se calculan T, excesivos ni predicciones estadísticas, y la interfaz lo explica. La app cuenta a sí misma
  dentro de su categoría (igual que en la demostración).
- Una app simulada no se compara contra Mis apps: si se cambia a Mis apps mientras se ve una, se vuelve al inicio.
- `build_dataset.py` ahora agrega el lote a Mis apps (antes reemplazaba la demostración).
- Las pruebas usan una Mis apps y una caché temporales (`QSTA_MINE_DIR`, `QSTA_CACHE_DIR` en `tests/conftest.py`).
- Al terminar las pruebas en el navegador se quitó de Mis apps la linterna de F-Droid usada para probar: la base
  queda vacía para el equipo.

## Categoría de las apps subidas (corrección después de probar Briar y Tusky)

- Problema: solo con k-vecinos de permisos y rastreadores, las apps limpias de F-Droid caían en la categoría
  equivocada (Briar → Linternas, Tusky → Fotos), porque piden pocos permisos y se parecen a las apps simuladas.
- Solución (`analysis/category_hint.py`): primero se intersecan las palabras del paquete, del nombre y de las
  pantallas propias del Manifest con palabras clave por categoría (puntaje 3·nombre + componentes, +3 si
  `android:appCategory` coincide). Si una categoría gana con puntaje ≥ 2, se usa; si no, k-vecinos.
  Además, la categoría se puede **elegir al subir** la APK.
- Para eso el cargador guarda también los componentes, `appCategory` e `isGame` (`FACTS_VERSION` = 2): los
  resultados en caché de la versión anterior se recalculan la próxima vez que se sube esa APK.
- Briar y Tusky, que ya estaban en Mis apps, se corrigieron a Mensajería y Redes sociales.
- Una app nueva se ubica en la galaxia junto a sus apps más parecidas **de su misma categoría** (si hay); las líneas
  blancas siguen yendo a sus 8 apps más parecidas de toda la base, aunque estén en otro grupo.
- Galaxia con pocas categorías: los grupos se acercan (separación 0,22 con 2 categorías, 0,82 con 11) para que no
  queden en esquinas opuestas. La etiqueta de una categoría se corre hacia arriba si tapa el anillo de tu app.

## Mejoras tras la comparación con MobSF y Exodus (ver `COMPARACION.md`)

- **Firmas de rastreadores:** a las 16 propias, revisadas a mano, se suman ~408 de Exodus Privacy
  (`trackers_exodus.json`, generado por `backend/scripts/importar_firmas_exodus.py`). Los datos de Exodus están bajo
  la **Open Database License (ODbL) 1.0**: se cita la fuente y el archivo derivado conserva esa licencia.
  - Sus expresiones regulares se convierten a **prefijos de paquete**; las que no son un paquete simple se descartan.
  - Se quitan las **raíces de empresa** (`com.bytedance`, `com.google`…), porque marcaban como Pangle todo el código
    de TikTok.
  - Se corrigen a mano las firmas desactualizadas (Braze → `com.braze`).
  - Las firmas propias tienen prioridad: una de Exodus se omite si repite su nombre o cae dentro de un prefijo propio.
  - La detección usa un índice de prefijos (O(clases · profundidad)), así que 424 firmas no la vuelven lenta.
- **SDKs de la misma empresa** (`trackers.OWNERS`): en Facebook, el código de Meta se muestra como "de la misma
  empresa". No cuenta como rastreador de terceros en el puntaje ni para "venta a intermediarios", pero sí como
  evidencia de publicidad.
- **Etiquetas con espacio de nombres:** el Manifest se recorre por **nombre local**, como hace Android.
  InsecureBankv2 declara `<android:uses-permission>` y androguard con lxml (y MobSF) perdía 3 permisos. Lo detectó el
  lector independiente.
- **Permisos de protección** (`config_checks.protection`): un componente solo está protegido si el permiso es
  `signature` (definido por la app o por AOSP) o de Google/sistema. Si la app no lo define, o lo define como normal
  o peligroso, se reporta como "permiso débil o no definido" (`weak_permission`).
- **Deep links:** ya no se ocultan como exportaciones esperables. Se muestran como hallazgo **informativo** con sus
  esquemas y hosts, y no suman al puntaje (OVAA los documenta como vulnerabilidad).
- **`overridePins`** en certificados del sistema: hallazgo "fijación de certificados desactivable".
- **Credenciales:** solo formatos inequívocos: URL con `usuario:clave@`, claves AWS `AKIA…`, bloques de clave privada
  y URLs de Firebase (baja). Buscar por **nombre** de recurso (`password`, `secret`) se descartó: en las apps reales
  son casi siempre textos de la interfaz. La clave privada exige el **cuerpo** (≥ 40 caracteres base64): WhatsApp
  contiene solo el encabezado PEM como constante de formato, y se reportaba como clave. Se muestra solo el encabezado.
- `FACTS_VERSION = 4`.

## Auditoría, Fase 3: puntaje y comparación

- El puntaje ya no es `min(100, 15·excesivos + 8·rastreadores + …)`, que se saturaba con apps reales. Ahora es
  `round(0.6·privacidad + 0.4·seguridad)`, con partidas de tope propio (`score.py`, pesos en `config.json → score`).
  El 60/40 da más peso a lo que la app puede saber de la persona, que es el tema del proyecto.
- Los caminos de datos no suman al puntaje. Los datos expuestos solo suman si su gravedad es media o alta. Los
  análisis antiguos sin gravedad la toman del tipo de hallazgo.
- `stats_valid`: los excesivos solo cuentan si la categoría tiene al menos `min_category_apps` apps y, para una app
  real, si la base también es real. Con la demostración se muestran como ilustrativos.
- Las etiquetas de la constelación se colocan sin solaparse, por prioridad.

## Auditoría, Fase 2: solidez de las inferencias

- Cada nodo tiene un **nivel**: hecho (capa 0), capacidad (1), inferencia (2) y riesgo (3). Las reglas de capa 2 dicen
  qué más haría falta (`requires`). Las de capa 3 exigen evidencia del APK (`needs`: `net` = permiso INTERNET,
  `trackers` = algún rastreador, `ads` = SDK de publicidad o atribución, o permiso AD_ID) y se filtran **antes**
  del encadenamiento (`report.active_rules`), así que un riesgo sin evidencia no se deduce.
- Si BLUETOOTH_SCAN tiene `neverForLocation`, las reglas de capa ≥ 2 que usan Bluetooth no se aplican.
- Los riesgos alcanzables con un solo permiso están fijados en `test_auditoria_fase2.SINGLE_PERMISSION_RISKS`, con
  su justificación. Ampliar esa lista exige justificarlo con una fuente.
- Se quitaron `precio` y `supl`. Las fuentes de las reglas no pueden decir "a verificar" (lo comprueba una prueba).
- Las predicciones ignoran los permisos limitados por `maxSdkVersion`, y la actualización 2 lleva `joint`.

## Auditoría, Fase 1: exactitud de la interpretación (ver `AUDITORIA.md`)

La extracción cruda se validó con un **lector independiente** (`backend/tests/indep_apk.py`, sin androguard) y quedó
como prueba automática (`test_validacion_independiente.py`). Las correcciones son de **interpretación**:

- **Permisos según la versión de Android.** Se leen `maxSdkVersion` y `usesPermissionFlags`. Un permiso con
  `maxSdkVersion` menor que `reference_api` (34, en `config.json`) no entra en P y se muestra aparte como "solo en
  versiones antiguas". Caso real: Flashlight pide CAMERA solo hasta API 23.
- **Mapeo ampliado:** ubicación aproximada (`LOC_COARSE`), identificador publicitario (`ADID`) y ubicación de las
  fotos (`MEDIA_LOC`). Todos los permisos declarados se clasifican por nivel de protección según la lista oficial de
  AOSP que trae androguard (la versión más nueva disponible): pide autorización, normal, especial, de sistema, de
  Google, de otra empresa y propio.
- **Capa 1 corregida según Android:** redes Wi-Fi cercanas = Wi-Fi **y** ubicación precisa (Android 10+); la
  ubicación de las fotos exige `ACCESS_MEDIA_LOCATION` (nodo `galgeo`); GET_ACCOUNTS ya no da todas las cuentas
  (Android 8+). Los textos de los permisos dicen "puede…, si le das el permiso": declarar no es conceder.
- **Latentes:** se guarda qué clases usan la API. Se descartan si todo el código viene de librerías conocidas
  (Glide, AppCompat…) o si, para su targetSdk, la API ya no depende del permiso (cuentas desde API 26 y apps
  instaladas desde API 30). Se quitó Axplorer, porque androguard solo trae mapeos hasta la API 25 y fallaba en
  silencio. Un latente solo **desempata** predicciones que ya superan el umbral; nunca se predice con probabilidad 0.
- **Datos expuestos:** solo cuentan cadenas que son exactamente una URL o una IP. Se excluyen vocabularios
  (IPTC, XMP), documentación, dominios de prueba, expresiones regulares y esquemas propios. También se excluyen las
  IPs con el primer octeto menor que 10 (en WhatsApp eran OIDs X.509 y versiones) y los DNS públicos. Cada hallazgo
  tiene gravedad: las claves `AIza` y las IPs de servidor son "baja" y no suman al puntaje. Se guardan los totales
  por tipo.
- **Configuración de red:** se interpreta `network_security_config`, que en Android 7+ manda sobre
  `usesCleartextTraffic`. Las URLs http:// hacia dominios que la app obliga a usar con https no se cuentan. Se agrega
  el hallazgo "confía en certificados del usuario". Casos reales: WhatsApp permite http:// en `base-config` (antes
  no se detectaba) y TikTok permite http:// salvo en sus dominios.
- **Componentes exportados:** no se cuentan los esperables (lanzador, widgets, eventos que solo envía el sistema,
  enlaces BROWSABLE, compartir, ajustes). Flashlight pasa de 26 exportaciones a 1.
- **Rastreadores:** las firmas aceptan `exclude`. AdMob ya no se detecta por `gms.ads.identifier` (falso positivo
  en TikTok). Cada detección guarda cuántas clases la respaldan.
- **Caminos de datos:** se renombraron (antes "posibles fugas") y ya no repiten métodos. Los sumideros de librerías
  empaquetadas (OkHttp, Retrofit, Cronet/TTNet) ahora se reconocen: antes solo coincidían los del framework, así
  que nunca se detectaban. Se guarda la cobertura; si no hay ningún sumidero, el informe dice "no se pudo evaluar".
- `FACTS_VERSION = 3`: los análisis anteriores se recalculan al volver a subir el APK. Los datos de demostración y
  los análisis viejos se leen igual (los campos nuevos son opcionales).

## Apps del celular por adb (`backend/device.py`)

- Sacar una APK del celular a mano (`adb shell pm path`, copiar la ruta, `adb pull`) era demasiado para un usuario.
  La sección "O analiza una app instalada en tu celular" del inicio lo automatiza: el **servidor** (que corre en la
  PC donde está conectado el celular) ejecuta adb, lista las apps instaladas por el usuario (`pm list packages -3`),
  copia el `base.apk` de la elegida a una carpeta temporal, lo analiza con el mismo pipeline que una subida
  (`_analyze_file` en `main.py`) y borra la carpeta. El resultado entra a Mis apps como cualquier APK subida.
- De las APKs partidas (split APKs) se toma **solo `base.apk`**: tiene el Manifest y el código. Los
  `split_config.*` traen librerías nativas, idiomas y densidades de imagen, que el análisis no usa.
- **Nombres de las apps**: Android no da el nombre visible por adb sin abrir cada APK (sería lentísimo con 100 apps).
  Se usa un diccionario de apps comunes (`KNOWN`), luego el nombre real si la app ya está en Mis apps y, si no, un
  nombre armado desde el paquete (`guess_label`). Al analizarla se obtiene el nombre real del Manifest.
- **Seguridad**: adb se llama con una lista de argumentos (sin shell en la PC). `adb shell` sí pasa el texto al
  shell del celular, por eso el paquete y el número de serie se validan con expresiones regulares antes de usarlos
  (hay pruebas con `com.x; rm -rf /`, `$(id)`, etc.).
- adb no se incluye en el repositorio (son binarios de Google con su propia licencia): se busca en `QSTA_ADB`, el
  PATH, `tools/platform-tools/` (ignorado por git), `C:\platform-tools`, el SDK de Android Studio y Descargas/Escritorio.
- Las pruebas simulan adb (`test_device.py`); la de punta a punta "copia" desde el celular falso el APK real de
  `apks/fdroid/`. **No se probó con un celular físico** desde el entorno de desarrollo.

## Arquitectura

- Se agregaron módulos que la estructura de la sección 4.1 no listaba, para no repetir código:
  `analysis/sets.py` (operaciones de conjuntos a mano), `analysis/relations.py` (Warshall, propiedades, clases de
  equivalencia; lo usan `callgraph.py` y `similarity.py`), `analysis/knowledge.py` (carga de los JSON),
  `analysis/report.py` (arma el `AnalysisResult`), `backend/store.py` (dataset y caché) y `data/config.json`,
  `data/categories.json`.
- **Hechos base vs. resultado**: el análisis del APK produce "hechos base" que no dependen de la categoría
  (permisos, rastreadores, secretos, fugas, configuración, latentes). `report.assemble()` calcula todo lo que sí
  depende de ella. Así el cambio de categoría (`POST /api/app/{id}/category`) no vuelve a abrir el APK.
- **Progreso**: el cliente genera el `job_id` y lo manda en el mismo `POST /api/analyze`, mientras consulta
  `GET /api/analyze/{job_id}/progress` cada 0,5 s. Así `POST` puede devolver el `AnalysisResult` como dice la SPEC.
- Endpoints extra: `GET /api/knowledge` (base de conocimiento para el frontend: los textos no se inventan en JS),
  `GET /api/demos` (las 4 apps de ejemplo) y `GET /api/compare` (Jaccard y P∩Q, P\Q, Q\P calculados en Python).
- Los archivos estáticos se sirven con `Cache-Control: no-cache` para que el navegador no use versiones viejas.

## androguard (versión instalada: 4.1.4)

- Verificado: `androguard.core.apk.APK`, `androguard.core.dex.DEX`, `androguard.core.analysis.analysis.Analysis`
  (`add`, `create_xref`, `get_methods`, `get_classes`, `get_strings`, `get_permissions(apilevel)`),
  `APK.get_android_manifest_xml()` (lxml), `get_all_dex()`, `get_effective_target_sdk_version()`,
  `get_app_name()`, `get_androidversion_name()`, `get_android_resources().get_string_resources()`.
- androguard **no crea referencias a campos de clases externas** (p. ej. `ContactsContract.Contacts.CONTENT_URI`).
  Para esas fuentes se buscan instrucciones `sget*` en los métodos, solo si el tipo aparece en la tabla de cadenas
  del dex, y con un límite de 25 s.
- Permisos latentes: unión de (a) la tabla propia `sources_sinks.json` y (b) el mapeo Axplorer que trae androguard
  (`Analysis.get_permissions`). Si el mapeo no existe para el nivel de API, se ignora.
- El registro de androguard (loguru) se silencia durante el análisis.

## Análisis

- **Permisos**: se agregaron nombres Android equivalentes al mismo id (`READ_MEDIA_VIDEO` y `READ_EXTERNAL_STORAGE`
  → MEDIA, `RECEIVE_SMS` → SMS, el `ACTIVITY_RECOGNITION` de Google Play → SENS). `ACCESS_COARSE_LOCATION` **no**
  se mapea (no está en los 14 de la SPEC 6.1).
- **Rastreadores**: la regla "∃ c ∈ C que empieza con un prefijo" se implementa como intersección
  Pref(C) ∩ Firma(r) ≠ ∅, que respeta los límites de paquete (`com.google.firebase.analyticsfoo` no cuenta).
  Se agregaron 9 firmas más con el criterio de Exodus Privacy; **falta revisar su licencia y citarla** si se
  importan sus firmas.
- **Datos expuestos**: máximo 3 hallazgos por tipo. Las URL http:// excluyen espacios de nombres XML conocidos
  (w3.org, apache.org, etc.). Las IP excluyen privadas/reservadas, DNS públicos conocidos y las que parecen versiones
  (todos los octetos < 10); solo cuentan si la cadena es la IP completa o va tras `://`. Las URL http:// se muestran
  sin parámetros (no son secretas); las claves siempre enmascaradas (7 + … + 3).
- **Fugas**: el BFS parte del método que lee el dato **y de sus llamadores (hasta 2 niveles)**, porque el patrón
  habitual es `onCreate → leer dato` y `onCreate → enviar`; solo desde el método lector casi nunca se encuentra camino.
  Warshall se aplica al grafo **de clases** alcanzable desde esas clases (≤ 600 nodos) y sirve de filtro: si la clase
  no alcanza ninguna clase sumidero en el cierre, no se hace el BFS. Solo se reporta la fuga si la app tiene el
  permiso del dato. Una fuga por par (dato, sumidero).
- **Configuración insegura**: los componentes exportados se agrupan en **un** hallazgo (con hasta 3 nombres) para no
  inflar el puntaje. Los `provider` solo cuentan si `exported="true"` explícito. Se excluye la actividad MAIN/LAUNCHER.
  Limitación conocida: las pantallas de configuración de widgets y los receptores de eventos del sistema suelen estar
  exportados por necesidad y aparecen igual.
- **Categoría sugerida**: k = 7 vecinos por Jaccard; empate de votos → mayor suma de similitudes.
- **Predicción con latentes**: si hay varios latentes, q₁ es el más frecuente en la categoría. Se muestra
  "El código para usarlo ya está dentro de la app" y, además, el % de la categoría.
- **Puntaje**: pesos en `data/config.json`; la fórmula no se muestra (solo en modo exposición).

## Dataset y galaxia

- **Dataset sintético** (`build_demo_dataset.py`, semilla 20261121): 807 apps con las probabilidades por categoría
  del prototipo. Guarda el mismo formato de "hechos base" que el dataset real, con `"synthetic": true`. Las fugas
  sintéticas siguen la regla del prototipo (cada dato con fuente se asigna a un rastreador de la app).
- **θ = 0,8 en lugar de 0,6**: con el dataset sintético, θ = 0,6 deja una sola clase con 792 de 807 apps. Es el
  efecto de "encadenamiento" del cierre transitivo (si a~b y b~c, a y c quedan en la misma clase aunque J(a,c) sea
  bajo): buen ejemplo para la exposición. Con 0,8 hay 450 clases (la mayor de 241). **Recalibrar con el dataset real.**
  Los clústeres se guardan en `galaxy.json` (`cluster`) pero el color de cada punto es la categoría, como pide la SPEC.
- **Layout en dos niveles**: un solo Fruchterman-Reingold sobre ~800 apps llena el cuadrado de forma uniforme y los
  grupos no se leen. Se hace FR entre categorías (peso = Jaccard medio entre sus apps, punto inicial = el mapa del
  prototipo) y FR dentro de cada categoría (10 vecinos, peso = J). Consecuencia: los vecinos de otra categoría pueden
  quedar lejos (la línea blanca cruza la galaxia), lo cual es información real ("se parece a apps de compras").
- Etiqueta de cada categoría: sobre el punto más alto del 80 % de puntos más cercanos a su mediana (evita que un
  punto aislado la mande lejos).
- Apps de ejemplo del inicio: linterna con más excesivos **y con predicciones** (para el guion de la demo), préstamos
  con mayor puntaje, juegos de riesgo medio, fotos con menor puntaje.

## Interfaz

- Se copió el prototipo (estilos, geometría, animación y textos). Añadidos: zona de arrastrar y soltar real,
  progreso por pasos, tarjeta de error con "Intentar de nuevo", selector de categoría (el propio nombre de la
  categoría en el encabezado es un `<select>`, con la etiqueta "sugerida"), nota de datos de demostración, pie de
  ética, camino completo de cada fuga en un desplegable, navegación por teclado en la constelación (Tab/flechas,
  Enter, Escape).
- Corrección respecto del prototipo: `[hidden]{display:none!important}` (en el prototipo `.drop{display:grid}` y
  `nav{display:flex}` anulaban el atributo `hidden`).
- Las etiquetas de la constelación se limitan al área visible (no se cortan en el borde ni quedan bajo el panel).
- Errores del prototipo revisados: progreso de la animación limitado a [0, 1] (y radios ≥ 0,01); galaxia centrada en
  el espacio libre (360 px izquierda si W > 1100, 380 px derecha si W > 760) y centrada en tu app con zoom 1,4 al
  entrar; el panel derecho se llena antes de mostrarse y la petición de comparación descarta respuestas viejas.
- Las bases de conocimiento de datos (capa 1) no tenían descripción en el prototipo; se escribió una frase simple
  para cada una (aparece en "Qué significa").

## Base de conocimiento

- Sembrada exactamente con los 46 nodos de la SPEC 6. Cada regla tiene `source`; las de capa 2 y 3 citan estudios
  (Krumm 2007, de Montjoye 2013, Seneviratne 2014, Kosinski 2013, Matz 2017, FTC 2014…). **El equipo debe verificar
  cada cita** y ampliar la base a 50–100 reglas. Dos fuentes están marcadas "a verificar" (`precio`, `supl`).

## No verificado

- Solo se analizó **un** APK real (Simple Flashlight 5.10.1 de F-Droid, 9,5 MB: 14 s fuera del servidor, ~30 s
  subiéndolo por la interfaz). Faltan: un APK comercial con rastreadores (para ver fugas y rastreadores reales),
  APKs grandes (> 50 MB) y apps ofuscadas. La SPEC pide 3 APKs de F-Droid para la regresión: hay 1.
- El tiempo de la búsqueda de instrucciones `sget` en APKs muy grandes (tiene un tope de 25 s).
- La comparación visual se hizo a ojo contra `referencias/*.png` en 1440×900 y 390×844 con el navegador integrado;
  no se probó en Safari ni en un celular físico.
- La licencia de las firmas de Exodus Privacy.

## Qué datos lee el código de cada SDK (sdk_access)

- **Idea:** en Android todo el código de un APK comparte los permisos de la app. Si le das la ubicación a TikTok,
  también la tiene el SDK de AppsFlyer que va dentro. Exodus y MobSF dicen *qué* SDKs hay; aquí se dice **qué dato
  lee cada uno**, con la evidencia del código: Lee(r) = { p : alguna clase del SDK r llama a la API que exige p }.
- **Cómo:** el grafo de llamadas ya registraba qué clases llaman a cada API protegida; cada clase se atribuye a su
  rastreador con el mismo índice de prefijos de la detección (`trackers.sdk_data_access`).
- **Corrección de paso:** las fuentes de Google Play Services (`FusedLocationProviderClient`, `GeofencingClient`,
  `ActivityRecognitionClient`) van empaquetadas en el APK y solo se buscaban llamadas a clases externas, así que
  nunca se detectaban. Ahora se busca la clase llamada sea externa o no (excepto la propia clase fuente).
- **Nueva fuente:** `AdvertisingIdClient.getAdvertisingIdInfo` (identificador publicitario). `AD_ID` solo se exige
  con targetSdk ≥ 33: antes el identificador se entrega sin permiso, así que no se marca como latente y, si un SDK lo
  lee, el dato aparece en el grafo con esa explicación (InsecureBankv2: AdMob, Analytics y Tag Manager lo leen).
- **Qué se muestra:** en la constelación, un nodo naranja por SDK en la capa de riesgos, unido a los datos que lee,
  **solo si la app puede obtenerlos** (sin el permiso, Android también bloquea al SDK; eso se lista aparte en el
  informe). En la lista de rastreadores, "Su código lee: …". Los SDK de la misma empresa se muestran en gris.
- **Qué no se afirma:** que la llamada se ejecute siempre o que el dato se envíe; eso depende de la configuración
  del SDK. Por eso no suma al puntaje (los rastreadores ya cuentan) y el panel lo dice.
- **Por qué no la historia de versiones de Exodus para las predicciones:** su API sí tiene los permisos de cada
  versión de Play Store, pero exige una clave que se pide por correo (api@exodus-privacy.eu.org) y no se entrega
  para uso en productos finales. Queda como trabajo futuro, junto con AndroZoo.
- **Mis apps** dejó de versionarse: es de cada PC (`backend/data/mine/` en `.gitignore`).
- `FACTS_VERSION = 5`.
- **Resultado con las 9 APKs (reanálisis con la versión 5):** los puntajes no cambiaron. Solo InsecureBankv2 muestra
  SDKs de terceros que leen un dato (AdMob, Analytics y Tag Manager, el identificador publicitario). En Facebook, solo
  Flipper (de Meta) lee el Wi-Fi; en X y TikTok ningún SDK llama directamente a una API protegida. Lo más probable es
  que los SDK modernos reciban los datos de la propia app en lugar de pedirlos a Android, algo que el análisis
  estático por alcanzabilidad no sigue. Se informa así, sin exagerar el alcance del aporte.

## Organización del repositorio y arranque para exponer

- La documentación vive en `docs/`: informe, presentación, guías de exposición y de estudio, manual de uso,
  documentos técnicos (este archivo, la auditoría y la comparación) y la especificación.
- `scripts/iniciar.ps1` contiene la lógica del arranque; en la raíz quedan solo `Iniciar.bat` y `Exposicion.bat`.
  `Exposicion.bat` no hace preguntas (omite la descarga de adb) y abre la app con Edge o Chrome en modo aplicación.
