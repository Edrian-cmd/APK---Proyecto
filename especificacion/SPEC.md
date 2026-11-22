# Qué sabe tu APK — Documento maestro del proyecto

> **Para Claude Code:** este documento es la especificación completa del proyecto. Léelo entero antes de escribir código.
> En la carpeta hay tres cosas:
>
> | Archivo | Qué es | Cómo usarlo |
> |---|---|---|
> | `SPEC.md` | Este documento | La fuente de verdad sobre **qué** construir y **por qué** |
> | `prototipo/prototipo.html` | Prototipo navegable, un solo archivo | La fuente de verdad **visual**: colores, tamaños, textos, interacciones. Ábrelo en el navegador. Sus datos son **inventados**: hay que reemplazarlos por análisis real |
> | `referencias/*.png` | 12 capturas del prototipo | Lo que el resultado final debe parecerse, pantalla por pantalla |
>
> Si este documento y el prototipo se contradicen, **gana este documento**. Si algo no está especificado, copia el comportamiento del prototipo.
>
> **Modo de trabajo: construye el proyecto COMPLETO en una sola pasada** (todas las secciones, backend + frontend + pruebas + scripts), sin detenerte a pedir confirmación entre módulos. El equipo no tiene tiempo de guiarte módulo por módulo. Las instrucciones exactas están en la **sección 15**.

---

## 1. Contexto

- **Curso:** Matemática Discreta (202SW0404), E.P. de Ingeniería de Software, UNMSM, 2026-I. Profesor: Ciro Rodríguez Rodríguez.
- **Equipo:** 2 integrantes. **Duración:** 14 semanas. **Lenguaje del curso:** Python.
- **Requisito del curso:** aplicar **mínimo 5 temas del sílabo**. Este proyecto aplica **7**, todos de forma natural (sección 10). No se debe forzar ningún tema que no encaje.
- **Cómo se evalúa (rúbrica):**

  | Criterio | Peso | Qué significa para el código |
  |---|---|---|
  | Definición del proyecto | 20% | El problema debe ser claro y la matemática discreta tiene que verse como parte central de la solución |
  | Planificación y diseño | 20% | Arquitectura clara, módulos separados, plan por semanas |
  | Desarrollo e implementación | 30% | Que **funcione de verdad** con APKs reales |
  | Presentación final | 30% | Demo en vivo impactante: la interfaz visual es clave |

- **Origen de la idea:** ingeniería inversa de apps móviles (el caso de un ingeniero que auditó la app de TikTok) y el escándalo de **Cambridge Analytica**. En ese caso, una app de test de personalidad en Facebook obtenía datos de los usuarios **y de todos sus amigos**, y esos datos terminaron en otra empresa. Una herramienta como esta habría marcado que un simple test pedía permisos excesivos, en particular los datos de los amigos. No habría podido ver la venta posterior de los datos, que ocurrió en servidores ajenos. El proyecto es honesto con ese límite.

---

## 2. Qué es el producto

Una aplicación web a la que el usuario **sube un archivo `.apk`** (una app de Android). El sistema la abre por dentro **sin ejecutarla** (análisis estático, ingeniería inversa) y responde tres preguntas en lenguaje simple:

| Pestaña | Pregunta que responde | Captura de referencia |
|---|---|---|
| **1 · Informe** | ¿Qué tiene de malo esta app? | `02`, `03`, `04` |
| **2 · Qué sabe de ti** | ¿Qué puede saber de mí por eso, y qué podría saber después? | `05` a `08` |
| **3 · Comparar** | ¿Es normal o rara frente a apps parecidas? | `09`, `10` |

**Flujo del usuario:** Inicio (subir APK) → análisis con barra de progreso → Informe → (opcional) Qué sabe de ti → (opcional) Comparar.

**El usuario objetivo es una persona común**, no un experto en seguridad. Todo texto visible debe entenderse sin saber programación. Los nombres técnicos, como `ACCESS_FINE_LOCATION`, aparecen solo como etiqueta pequeña o dentro de un desplegable.

### 2.1 Regla de oro: tres niveles de certeza

Cada afirmación de la interfaz pertenece a uno de estos niveles, y **siempre debe quedar claro cuál**:

| Nivel | Significado | Ejemplo | Cómo se ve |
|---|---|---|---|
| **Confirmado** | Está escrito en el APK | "Pide ubicación precisa" (está en el Manifest) | Círculo relleno, texto normal |
| **Deducible** | Una regla dice que con eso *podría* inferir algo | "Podría saber dónde vives" | Círculo relleno + "la app ya podría saberlo" |
| **Predicho** | Todavía no lo pide, pero probablemente lo pedirá | "Su próxima actualización podría pedir Wi-Fi" | Círculo **hueco punteado violeta**, texto en cursiva |

Nunca se afirma que la app **hace** algo. Se afirma lo que **puede** hacer. Esto protege al proyecto de ser alarmista, y el profesor lo valorará como pensamiento crítico.

---

## 3. Alcance

**Sí incluye:**
- Análisis estático de APKs: Manifest, código `classes.dex` descompilado y cadenas de texto.
- Detección de: permisos excesivos, rastreadores, datos expuestos en el código, posibles fugas de datos y configuración insegura.
- Motor de inferencias basado en reglas lógicas.
- Predicción de permisos futuros basada en estadística de un dataset propio.
- Comparación con un dataset de 300 a 1000 APKs ya analizados.

**No incluye (y no se debe prometer):**
- Ejecutar la app ni interceptar su tráfico (análisis dinámico).
- Detectar malware ni vulnerabilidades complejas de código.
- Confirmar que la app **realmente** envía o vende datos.
- Analizar Android App Bundles divididos (`.apks`, `.xapk`). En la primera versión, solo `.apk` único. Si sobra tiempo, se pueden aceptar descomprimiendo y tomando el `base.apk`.

---

## 4. Arquitectura

```
┌────────────────────────┐   POST /api/analyze (archivo .apk)   ┌─────────────────────────────┐
│  Frontend (navegador)  │ ───────────────────────────────────▶ │  Backend Python (FastAPI)   │
│  HTML + CSS + JS puro  │ ◀─────────────────────────────────── │  androguard + módulos       │
│  Canvas 2D             │        JSON AnalysisResult           │  de matemática discreta     │
└────────────────────────┘                                      └──────────────┬──────────────┘
                                                                               │
                                                               ┌───────────────▼──────────────┐
                                                               │ data/ (dataset precalculado) │
                                                               │ apps.json, stats.json,       │
                                                               │ galaxy.json, rules.json …    │
                                                               └──────────────────────────────┘
```

- **Backend:** Python 3.11+, **FastAPI** + **uvicorn**, **androguard** (versión 4.x; verificar la API exacta instalada). **networkx** solo para el layout de la galaxia (cálculo offline). **pytest** para pruebas.
- **Frontend:** HTML/CSS/JS **sin framework**, igual que el prototipo. Se sirve como archivos estáticos desde FastAPI. Gráficos en `<canvas>` 2D. Fuente **Inter** de Google Fonts.
- **Importante:** los algoritmos de matemática discreta (conjuntos, Jaccard, cierre transitivo, encadenamiento hacia adelante, BFS, autómata, probabilidades) **se implementan a mano en Python**, en módulos propios y con pruebas. No se usan como caja negra de una librería: ese es el corazón del curso. networkx solo se permite para el layout visual.

### 4.1 Estructura de carpetas

```
que-sabe-tu-apk/
├── backend/
│   ├── main.py                 # FastAPI: rutas y archivos estáticos
│   ├── analysis/
│   │   ├── loader.py           # abrir el APK con androguard
│   │   ├── manifest_tree.py    # ÁRBOLES: recorrido del Manifest
│   │   ├── permissions.py      # CONJUNTOS: P, T, P\T, Jaccard
│   │   ├── trackers.py         # CONJUNTOS: intersección con firmas
│   │   ├── secrets_fsm.py      # AUTÓMATAS: AFD propio + patrones
│   │   ├── callgraph.py        # GRAFOS + RELACIONES: fuentes→sumideros, cierre
│   │   ├── config_checks.py    # ÁRBOLES: banderas del Manifest
│   │   ├── inference.py        # LÓGICA: encadenamiento hacia adelante
│   │   ├── prediction.py       # PROBABILIDAD: P(q|cat), P(r|cat,q)
│   │   ├── similarity.py       # CONJUNTOS + RELACIONES: Jaccard, kNN, clústeres
│   │   └── score.py            # puntaje de riesgo
│   ├── data/
│   │   ├── rules.json          # base de conocimiento (sección 6)
│   │   ├── permissions.json    # textos de cada permiso
│   │   ├── trackers.json       # firmas de rastreadores
│   │   ├── secret_patterns.json
│   │   ├── sources_sinks.json  # APIs fuente (datos) y sumidero (red)
│   │   ├── apps.json           # dataset analizado (sección 7)
│   │   ├── stats.json          # frecuencias por categoría
│   │   └── galaxy.json         # posiciones x,y precalculadas
│   ├── scripts/
│   │   ├── build_dataset.py    # analiza una carpeta de APKs en lote
│   │   └── build_galaxy.py     # calcula clústeres y layout
│   └── tests/                  # una prueba por módulo matemático
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── js/ (app.js, report.js, constellation.js, galaxy.js, api.js)
├── apks/                       # APKs de prueba (NO subir al repositorio)
└── README.md
```

---

## 5. Pipeline de análisis (backend)

Cada paso indica entrada, algoritmo, tema del sílabo y salida. Todos los pasos aportan al `AnalysisResult` (sección 8).

### 5.1 Carga del APK
- Validar: la extensión es `.apk`, el archivo es un ZIP válido, contiene `AndroidManifest.xml` y pesa menos de 200 MB.
- Abrir con androguard (`APK`, y `DalvikVMFormat`/`Analysis` para el código). Se puede usar `androguard.misc.AnalyzeAPK`, verificando cómo se llama en la versión instalada.
- Calcular el SHA-256 para cachear resultados: si el mismo APK ya se analizó, se devuelve el resultado guardado.
- Extraer: nombre de la app, nombre de paquete y versión.

### 5.2 Manifest como árbol — **Árboles**
- El `AndroidManifest.xml` es un árbol XML (`manifest → application → activity/service/receiver/provider → intent-filter …`).
- Implementar un **recorrido en preorden recursivo propio** sobre el árbol (el XML ya decodificado por androguard), que reúna:
  - `uses-permission` → conjunto **P** de permisos.
  - Atributos de `<application>`: `debuggable`, `allowBackup`, `usesCleartextTraffic`.
  - Componentes con `exported="true"` y sin `android:permission`. Desde Android 12, un componente con `intent-filter` y sin `exported` explícito también cuenta.
- Solo interesan los **permisos peligrosos o sensibles**. La lista de la sección 6.1 es la base; los permisos normales (INTERNET, VIBRATE…) no se muestran como hallazgo.

### 5.3 Permisos excesivos — **Teoría de conjuntos**
- **Categoría de la app:** al subirla, el sistema **sugiere** una categoría por k-vecinos más cercanos (k=7, voto mayoritario de los vecinos según Jaccard, ver 5.11). El usuario puede corregirla con un selector pequeño en el encabezado del informe. Las categorías son las 11 del prototipo (sección 7.2).
- `freq[cat][p]` = proporción de apps de la categoría que piden `p` (sale de `stats.json`).
- **T** (permisos típicos de la categoría) = { p : freq[cat][p] ≥ 0.5 }.
- **Excesivos** = **P \ T** (diferencia de conjuntos).
- Para cada permiso excesivo, el informe muestra: nombre simple, nombre técnico, qué significa y "Solo X% de las apps de su categoría lo pide".

### 5.4 Rastreadores — **Conjuntos**
- **C** = conjunto de nombres de paquete/clase presentes en el código.
- Firmas = prefijos de paquete por rastreador (`trackers.json`), por ejemplo:

  | Rastreador | Prefijo | Tipo |
  |---|---|---|
  | Google AdMob | `com.google.android.gms.ads` | Publicidad |
  | Meta Audience Network | `com.facebook.ads` | Publicidad |
  | AppsFlyer | `com.appsflyer` | Atribución de anuncios |
  | Firebase Analytics | `com.google.firebase.analytics` | Analítica |
  | Adjust | `com.adjust.sdk` | Atribución de anuncios |
  | Unity Ads | `com.unity3d.ads` | Publicidad |
  | OneSignal | `com.onesignal` | Notificaciones y perfilado |

- Rastreadores detectados = { r : ∃ c ∈ C que empieza con un prefijo de r }.
- Fuente recomendada para ampliar la lista: las firmas públicas de **Exodus Privacy**. Revisar su licencia y citarla.
- Cada rastreador tiene una frase simple de qué hace (ver textos del prototipo).

### 5.5 Datos expuestos en el código — **Máquinas de estado finito**
- Buscar en las cadenas de texto del `dex` y en los recursos:

  | Hallazgo | Patrón (expresión regular) |
  |---|---|
  | Clave de API de Google | `AIza[0-9A-Za-z_\-]{35}` |
  | Conexión sin cifrar | `http://[^\s"']+` (excluir `http://schemas.android.com`, `localhost`, `127.0.0.1`) |
  | Token de pagos | `sk_live_[0-9A-Za-z]{10,}` |
  | IP fija de servidor | IPv4 `\b(\d{1,3}\.){3}\d{1,3}(:\d+)?\b` (validar que cada octeto ≤ 255 y excluir IPs privadas o reservadas comunes) |

- **Requisito del curso:** implementar **a mano al menos un AFD (autómata finito determinista)** como tabla de transiciones, por ejemplo para `AIza` + 35 caracteres o para el prefijo `http://`. Debe tener pruebas que demuestren que acepta y rechaza las mismas cadenas que la expresión regular. Las demás reglas pueden usar `re`.
- En pantalla, el valor encontrado se **enmascara**: se muestran los primeros 7 caracteres + `…` + los últimos 3.

### 5.6 Posibles fugas de datos — **Teoría de grafos + Relaciones (cierre transitivo)**
- Construir el **grafo de llamadas** dirigido (método A → método B si A llama a B) con androguard.
- **Fuentes** (`sources_sinks.json`): APIs que leen datos sensibles, ligadas a su permiso. Por ejemplo `LocationManager.getLastKnownLocation` → LOC, `ContactsContract` → CONTACTS, `Telephony.Sms` → SMS, `CallLog.Calls` → CALLLOG, `PackageManager.getInstalledPackages` → PKGS, `MediaStore.Images` → MEDIA.
- **Sumideros:** APIs de red (`HttpURLConnection`, `okhttp3.Call.execute/enqueue`, `java.net.Socket`) y cualquier método dentro de un paquete de rastreador.
- Algoritmo: **BFS** desde los métodos que llaman a una fuente hasta alcanzar un sumidero. Guardar **el camino** (lista de métodos) para mostrarlo.
- **Cierre transitivo:** implementar **Warshall** propio para la relación "llama a". Como el grafo completo puede tener decenas de miles de métodos, Warshall (O(n³)) se aplica al **grafo reducido a nivel de clase** o al subgrafo alcanzable desde las fuentes. Para el grafo completo se usa BFS. Ambos deben coincidir en los casos de prueba.
- Una fuga reportada = (dato, rastreador o red, camino). El texto siempre aclara: *"Es una posibilidad, no una prueba de que ocurra."*
- Límite: llamadas por reflexión o código nativo no aparecen. Mencionarlo en la exposición como limitación.

### 5.7 Configuración insegura — **Árboles** (mismo recorrido de 5.2)

| Hallazgo | Condición | Texto para el usuario |
|---|---|---|
| La app se puede depurar | `android:debuggable="true"` | Cualquiera con tu celular conectado a una computadora puede inspeccionar la app mientras funciona y ver sus datos. |
| Copias de seguridad sin restricción | `android:allowBackup="true"` (o ausente en `targetSdk` < 31) | Los datos que guardas dentro de la app pueden copiarse a otro equipo con una copia de seguridad. |
| Acepta conexiones sin cifrar | `android:usesCleartextTraffic="true"`, o `targetSdk` < 28 sin `networkSecurityConfig` | La app permite enviar información por http:// sin protección. |
| Pantalla interna abierta a otras apps | componente `exported="true"` sin `android:permission` (excluir la actividad `MAIN/LAUNCHER`) | Cualquier otra app de tu celular puede abrir una pantalla interna de esta app y saltarse pasos de seguridad. |

### 5.8 Puntaje de riesgo
```
puntaje = min(100, 15·|excesivos| + 8·|rastreadores| + 10·|datos expuestos| + 10·|fugas| + 8·|config. insegura|)
```
- Niveles: **0–29 bajo** (verde `#7CFF6B`), **30–59 medio** (ámbar `#FFC857`), **60–100 alto** (rosa `#FF5C8A`).
- Los pesos van en un archivo de configuración. **La fórmula no se muestra al usuario** (decisión del equipo); va en el informe Word y en la exposición.

### 5.9 Motor de inferencias — **Lógica proposicional y reglas de inferencia**
- Base de conocimiento en `rules.json` (sección 6): cada nodo derivado tiene una regla `conclusión ⇐ premisa₁ op premisa₂ …`, con `op` ∈ {`or` (∨), `and` (∧)}.
- **Encadenamiento hacia adelante (modus ponens repetido) hasta el punto fijo:**
  ```
  K ← P (permisos confirmados)
  repetir:
     para cada regla r cuyo consecuente ∉ K:
        si (r.op = or y alguna premisa ∈ K) o (r.op = and y todas ∈ K):
            K ← K ∪ {consecuente};  justificación[consecuente] ← premisas usadas
  hasta que K no cambie
  ```
  El resultado **K** es el **cierre** de P bajo las reglas. Hay que guardar la **justificación** de cada nodo para poder explicar el "por qué".
- **Cadena de deducción** (panel de un nodo): recorrer las justificaciones hacia atrás hasta un permiso. Es un **camino en el grafo** de deducción. Si hay varias premisas, se prefieren las confirmadas antes que las predichas.
- El grafo de la constelación = nodos de K + aristas (premisa → conclusión) + aristas (APP → permiso).

### 5.10 Predicción de próximas actualizaciones — **Probabilidad discreta (condicional)**
Se predicen **dos actualizaciones encadenadas**, igual que en el prototipo:
- **Actualización 1:** q₁ = argmax_{q ∉ P} P(q | categoría), siempre que la probabilidad sea ≥ 0.20.
- **Actualización 2:** q₂ = argmax_{r ∉ P∪{q₁}} P(r | categoría, ya pide q₁) = |apps de la categoría con q₁ y r| / |apps de la categoría con q₁|, siempre que la probabilidad sea ≥ 0.25 y haya **al menos 10 apps** con q₁ (soporte mínimo).
- **Evidencia más fuerte: permisos latentes** (es ingeniería inversa real). Si el código **ya llama** a una API que necesita un permiso que el Manifest **no declara** (mapeo API→permiso de androguard o de tablas públicas tipo Axplorer/PScout; verificar disponibilidad), ese permiso pasa a ser la actualización 1 con el texto: *"El código para usarlo ya está dentro de la app."*
- Nodos derivados predichos: lo que se desbloquea con q₁ = cierre(P ∪ {q₁}) \ cierre(P), y lo que se desbloquea con q₂ = cierre(P ∪ {q₁, q₂}) \ cierre(P ∪ {q₁}). Cada nodo predicho guarda `step` = 1 o 2.
- Aristas especiales: APP → q₁ y **q₁ → q₂** (la segunda actualización depende de la primera).
- Nota para la exposición: es la definición de probabilidad condicional, P(B|A) = P(A∩B)/P(A), calculada por frecuencias. Si quieren profundizar, P(q | categoría) se puede mejorar con Bayes usando también los rastreadores; es opcional.

### 5.11 Comparación y galaxia — **Conjuntos + Relaciones (equivalencia por cierre transitivo) + Grafos**
- Fichas de cada app: **F(a) = P(a) ∪ {rastreadores de a}**.
- Similitud: **J(a,b) = |F(a)∩F(b)| / |F(a)∪F(b)|** (Jaccard).
- **Vecinos:** las 8 apps con mayor J. Son las líneas blancas en "Comparar".
- **Clústeres de la galaxia:** relación S_θ = { (a,b) : J(a,b) ≥ θ }, con θ≈0.6 a calibrar. S_θ es reflexiva y simétrica, pero **no transitiva**. Su **cierre transitivo** es una relación de **equivalencia**, y sus **clases de equivalencia** son los clústeres (equivalen a las componentes conexas del grafo G_θ). Demostrar las tres propiedades en el informe.
- **Posiciones x,y:** layout por fuerzas (Fruchterman-Reingold, `networkx.spring_layout` con pesos = J) calculado **offline** en `build_galaxy.py` y guardado en `galaxy.json`. Así las apps parecidas quedan cerca de verdad. En el prototipo los vecinos a veces quedan lejos porque las posiciones son inventadas; en el proyecto real eso no debe pasar.
- **Color de cada punto = categoría.** La etiqueta de cada grupo es el nombre de la categoría, sobre el punto más alto del grupo.
- Para ubicar el APK recién subido (que no está en `galaxy.json`): promedio de las posiciones de sus 8 vecinos más un pequeño desplazamiento aleatorio.

---

## 6. Base de conocimiento (`rules.json`)

Sembrar **exactamente** con estos nodos (son los del prototipo). Después, el equipo la amplía a **50–100 reglas**, cada una con una **fuente** (documentación de Android o un estudio académico) en el campo `source`.

```json
{
  "id": "casa",
  "label": "Dónde vives",
  "layer": 2,
  "op": "or",
  "from": ["gpsh", "gal", "wifi"],
  "desc": "Los lugares donde pasas la noche, la ubicación en tus fotos o la red Wi-Fi de casa delatan tu domicilio.",
  "source": "…"
}
```
Capas: `0` permiso, `1` dato, `2` inferencia, `3` consecuencia.

### 6.1 Capa 0 — Permisos (14) y capa 1 — Datos que obtiene

| id | Permiso (texto usuario) | Nombre Android | Qué significa | → Dato (id: texto) |
|---|---|---|---|---|
| LOC | Ubicación precisa | ACCESS_FINE_LOCATION | Sabe dónde estás con un margen de pocos metros. | gps: Coordenadas actuales |
| LOC_BG | Ubicación en segundo plano | ACCESS_BACKGROUND_LOCATION | Sigue tu ubicación aunque no tengas la app abierta. | gpsh: Historial de lugares |
| CONTACTS | Leer contactos | READ_CONTACTS | Ve los nombres y números de toda tu agenda. | cont: Agenda de contactos |
| CAMERA | Cámara | CAMERA | Puede tomar fotos y video. | foto: Fotos que tomas |
| MEDIA | Leer fotos y videos | READ_MEDIA_IMAGES (+ READ_EXTERNAL_STORAGE en Android antiguo) | Accede a tu galería, incluida la ubicación guardada en cada foto. | gal: Galería + ubicación de cada foto |
| MIC | Micrófono | RECORD_AUDIO | Puede grabar audio. | aud: Audio del entorno |
| CALLLOG | Registro de llamadas | READ_CALL_LOG | Ve a quién llamas, cuándo y por cuánto tiempo. | llam: Con quién hablas y cuánto |
| SMS | Leer SMS | READ_SMS | Lee tus mensajes de texto, incluidos códigos de verificación. | sms: Mensajes y códigos SMS |
| PKGS | Ver apps instaladas | QUERY_ALL_PACKAGES | Conoce todas las demás apps de tu celular. | apps: Lista de apps instaladas |
| WIFI | Estado del Wi-Fi | ACCESS_WIFI_STATE | Ve las redes Wi-Fi a tu alrededor. | wifi: Redes Wi-Fi cercanas |
| BT | Buscar Bluetooth | BLUETOOTH_SCAN | Detecta dispositivos Bluetooth cercanos. | bt: Dispositivos Bluetooth cerca |
| SENS | Actividad física | ACTIVITY_RECOGNITION | Sabe si caminas, corres o vas en vehículo. | act: Pasos y movimiento |
| ACCOUNTS | Cuentas del equipo | GET_ACCOUNTS | Ve los correos de las cuentas configuradas. | cue: Correos de tus cuentas |
| CAL | Leer calendario | READ_CALENDAR | Lee tus eventos y citas. | age: Eventos de tu agenda |

> ACCESS_WIFI_STATE es técnicamente un permiso "normal" de Android, pero se incluye por su valor para inferir el domicilio. Si se agregan más permisos (ACCESS_COARSE_LOCATION, READ_PHONE_STATE, BODY_SENSORS, NEARBY_WIFI_DEVICES…), hay que seguir el mismo formato.

### 6.2 Capa 2 — Inferencias (11)

| id | Inferencia | Regla | Descripción |
|---|---|---|---|
| casa | Dónde vives | gpsh ∨ gal ∨ wifi | Los lugares donde pasas la noche, la ubicación en tus fotos o la red Wi-Fi de casa delatan tu domicilio. |
| trab | Dónde trabajas o estudias | gpsh ∨ age | El lugar donde estás de lunes a viernes de día. |
| rut | Tu rutina diaria | gpsh ∨ act ∨ age | A qué hora sales, cuándo vuelves, cuándo duermes. |
| circ | Tu círculo cercano | llam ∨ cont | Las personas con las que más hablas. |
| sal | Indicios de salud | apps ∨ act | Una app de diabetes o de embarazo instalada, o tu nivel de actividad. |
| fin | Situación financiera | apps ∨ sms | Apps de préstamos o SMS de tu banco revelan si tienes deudas. |
| cre | Religión o postura política | gpsh ∨ apps | Visitas frecuentes a un templo o a un local partidario, o las apps que usas. |
| amor | Vida sentimental | apps ∨ llam | Apps de citas o una llamada nocturna diaria al mismo número. |
| iden | Tu identidad real | cue ∨ sms | Tu correo y los códigos SMS vinculan el teléfono a tu nombre. |
| cara | Tu rostro y quienes te rodean | foto ∨ gal | Las fotos permiten reconocer tu cara y la de otras personas. |
| conv | Con quién convives | bt ∨ wifi | Los dispositivos que ves cada noche revelan con quién vives. |

### 6.3 Capa 3 — Consecuencias (7)

| id | Consecuencia | Regla | Descripción |
|---|---|---|---|
| pub | Perfil publicitario detallado | rut ∨ sal ∨ fin ∨ amor ∨ cre | Anuncios basados en rasgos que nunca declaraste. |
| broker | Venta a intermediarios de datos | iden **∧** casa | Con nombre y dirección, el perfil puede revenderse. |
| precio | Precios o créditos a tu medida | fin | Ofertas o tasas ajustadas a lo que creen que puedes pagar. |
| track | Seguimiento fuera del celular | casa **∧** trab | Sabiendo dónde vives y trabajas, cualquiera puede encontrarte. |
| supl | Riesgo de suplantación | iden **∧** circ | Identidad más contactos cercanos: lo que necesita un estafador. |
| terc | Exposición de personas que no instalaron la app | circ ∨ cara | Tus contactos y las caras en tus fotos quedan expuestos sin haber aceptado nada (como en el caso Cambridge Analytica). |
| psico | Mensajes dirigidos a tu perfil psicológico | pub **∧** cre | Contenido pensado para convencer a alguien exactamente como tú. |

---

## 7. Dataset

### 7.1 Cómo conseguir los APKs (solo fuentes legales)
1. **F-Droid** (apps de código abierto): descargar 200–500 APKs de varias categorías.
2. **Los propios celulares del equipo** (apps instaladas por ustedes mismos):
   ```bash
   adb shell pm list packages -3                # apps instaladas por el usuario
   adb shell pm path com.ejemplo.app            # ruta del APK
   adb pull /data/app/.../base.apk ejemplo.apk
   ```
3. Las apps de F-Droid casi no tienen rastreadores, así que la mezcla con apps comerciales de sus celulares es necesaria para que la galaxia y las estadísticas sean realistas.
4. **No redistribuir** APKs comerciales: la carpeta `apks/` va en `.gitignore`. Solo se guardan los **resultados del análisis** (`apps.json`).

### 7.2 Categorías (11) y colores
Etiquetado **manual** (la categoría de la tienda), guardado en un CSV `apk_file,category`.

| Categoría | Color |
|---|---|
| Linternas y utilidades | `#7CFF6B` |
| Juegos casuales | `#FFD84D` |
| Redes sociales | `#4FD1FF` |
| Mensajería | `#3D8BFF` |
| Banca | `#2EE6B8` |
| Préstamos rápidos | `#FF8A3D` |
| Salud y fitness | `#FF5CA8` |
| Mapas y transporte | `#B6F24B` |
| Fotos y edición | `#E58CFF` |
| Citas | `#FF5470` |
| Compras | `#9AA7FF` |

Mínimo recomendado: **25 apps por categoría**, para que las frecuencias tengan sentido.

### 7.3 Scripts
- `build_dataset.py carpeta/ etiquetas.csv` → ejecuta los pasos 5.1–5.8 sobre cada APK (sin inferencias) → `apps.json`. Debe poder reanudarse si se interrumpe y registrar los APKs que fallen.
- Calcula `stats.json`: `freq[cat][perm]` y los conteos conjuntos necesarios para P(r | cat, q).
- `build_galaxy.py` → aplica 5.11 → `galaxy.json` con `{id, x, y, cat, cluster}` normalizado a [-1, 1].

---

## 8. API (contrato backend ↔ frontend)

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/analyze` | `multipart/form-data` con `file` (.apk). Devuelve `AnalysisResult`. Puede tardar entre 10 y 60 s |
| `GET` | `/api/analyze/{job_id}/progress` | (Recomendado) progreso del análisis para la barra: `{step, total, label}` |
| `GET` | `/api/app/{id}` | `AnalysisResult` de una app del dataset (para "Ver informe completo") |
| `GET` | `/api/galaxy` | Puntos de la galaxia: `[{id, name, cat, x, y, perms_count, trackers_count}]` |
| `GET` | `/api/categories` | Las 11 categorías con su color |
| `POST` | `/api/app/{id}/category` | Cambia la categoría sugerida y recalcula excesivos, puntaje y predicciones |

### 8.1 `AnalysisResult` (ejemplo)
```json
{
  "id": "sha256…",
  "name": "Faro Pro",
  "package": "com.faro.linterna",
  "version": "3.2.1",
  "category": { "id": "linternas", "name": "Linternas y utilidades", "suggested": true },
  "score": { "value": 100, "level": "alto" },
  "permissions": {
    "all": ["LOC", "CAMERA", "MIC", "BT", "ACCOUNTS"],
    "typical": ["CAMERA", "WIFI"],
    "excessive": [
      { "id": "LOC", "label": "Ubicación precisa", "api": "ACCESS_FINE_LOCATION",
        "desc": "Sabe dónde estás con un margen de pocos metros.", "category_freq": 0.35 }
    ]
  },
  "trackers": [ { "name": "Google AdMob", "type": "Publicidad", "desc": "…", "matched_prefix": "com.google.android.gms.ads" } ],
  "secrets":  [ { "kind": "google_api_key", "title": "Clave de API de Google escrita en el código",
                  "masked": "AIzaSyD…x9Q", "desc": "…", "location": "res/values/strings.xml" } ],
  "leaks":    [ { "data": "LOC", "data_label": "Tu ubicación", "sink": "Google AdMob",
                  "path": ["com.faro.Main.onCreate", "com.faro.Loc.get", "LocationManager.getLastKnownLocation", "…", "com.google.android.gms.ads…"] } ],
  "config":   [ { "id": "cleartext", "title": "Acepta conexiones sin cifrar",
                  "evidence": "android:usesCleartextTraffic=\"true\"", "desc": "…" } ],
  "graph": {
    "nodes": [ { "id": "LOC", "layer": 0, "status": "confirmed" },
               { "id": "casa", "layer": 2, "status": "deducible", "because": ["gpsh"] },
               { "id": "WIFI", "layer": 0, "status": "predicted", "step": 1, "prob": 0.59, "latent": false },
               { "id": "PKGS", "layer": 0, "status": "predicted", "step": 2, "prob": 0.44, "given": "WIFI" } ],
    "edges": [ ["APP", "LOC"], ["LOC", "gps"], ["WIFI", "PKGS"] ]
  },
  "predictions": [ { "perm": "WIFI", "step": 1, "prob": 0.59, "unlocks": ["wifi", "casa", "broker"] },
                   { "perm": "PKGS", "step": 2, "prob": 0.44, "given": "WIFI", "unlocks": ["apps", "sal", "fin"] } ],
  "neighbors": [ { "id": "…", "similarity": 0.8 } ]
}
```
Los textos (label, desc) los pone el backend desde los JSON de datos. El frontend no inventa textos.

---

## 9. Especificación visual (frontend)

> **La identidad visual del prototipo es obligatoria**, sobre todo la pestaña **2 · Qué sabe de ti**: fondo casi negro, puntos y líneas luminosos, anillos concéntricos y animación de "explosión" desde el centro. Se debe sentir como el *Movie Vector Map* (mikeyguinness.com/movies), que fue la inspiración del equipo.

### 9.1 Tokens de diseño

| Token | Valor | Uso |
|---|---|---|
| `--bg` | `#05060a` | Fondo de toda la app (siempre oscuro, sin modo claro) |
| `--ink` | `#e9ecf5` | Texto principal |
| `--mute` | `#8f95ab` | Texto secundario |
| `--line` | `#1c2030` | Bordes de tarjetas |
| `--card` | `#0b0e18` | Fondo de tarjetas |
| `--panel` | `#0c0e16` (opaco) | Paneles flotantes y bloques superpuestos |
| Botón | fondo `#151a2a`, borde `#2a3150`, radio 10px, alto mínimo 44px | |
| Rosa | `#FF5C8A` | Permisos excesivos, consecuencias, riesgo alto |
| Ámbar | `#FFC857` | Rastreadores, inferencias, riesgo medio |
| Naranja claro | `#ffb36b` | Datos expuestos |
| Violeta | `#C792FF` | Posibles fugas y **todo lo predicho** |
| Cian | `#4FD1FF` | Configuración insegura, permisos en la constelación |
| Verde | `#7CFF6B` | Datos en la constelación, riesgo bajo, "sin problemas" |
| Fuente | **Inter** 400/500/700/800 | Títulos 28–46px (peso 800), cuerpo 15–16px, etiquetas 12–13px |

Barra superior fija de 60px: marca "Qué sabe tu APK" a la izquierda, pestañas `1 · Informe`, `2 · Qué sabe de ti`, `3 · Comparar` (la activa con fondo `#151a2a`) y el botón "Analizar otra" a la derecha. Las pestañas no aparecen en el inicio.

### 9.2 Inicio — ver `referencias/01-inicio.png`
- Título: "Sube una app y descubre qué puede saber de ti". Debajo, el párrafo explicativo del prototipo.
- **Zona de arrastrar y soltar real** (borde punteado 2px, radio 16px) con un botón "Elegir archivo". Acepta `.apk`.
- Fila de flujo: `APK → Manifest + código → Informe de hallazgos → Qué puede saber de ti → Comparación con otras apps`.
- **Apps de ejemplo:** 4 botones con apps reales ya analizadas del dataset (se elige una de cada nivel de riesgo), para la demo sin conexión.
- **Durante el análisis:** reemplazar la zona por una barra de progreso con los pasos en texto: "Descomprimiendo el APK…", "Leyendo el AndroidManifest.xml…", "Buscando rastreadores…", "Buscando datos expuestos…", "Recorriendo el grafo de llamadas…", "Deduciendo qué puede saber de ti…".
- **Errores** (en una tarjeta con borde rosa): "Ese archivo no es un APK válido", "El archivo pesa más de 200 MB", "No pudimos analizar esta app (puede estar protegida u ofuscada)". Debe haber un botón para intentar de nuevo.

### 9.3 Pestaña 1 · Informe — ver `02`, `03`, `04`
- Columna centrada de 900px como máximo.
- **Encabezado:** "Informe de auditoría · {categoría}" (más un pequeño selector para corregir la categoría), nombre `{app}.apk` grande (peso 800) y la línea "Se analizaron el AndroidManifest.xml y el código descompilado (classes.dex)". A la derecha, un **círculo de puntaje** de 128px con borde de 3px del color del nivel, número de 40px y "Riesgo alto/medio/bajo de 100".
- **Fila de 5 tarjetas resumen** (clic → desplazamiento suave a su sección): Permisos excesivos (rosa), Rastreadores (ámbar), Datos expuestos en el código (naranja claro), Posibles fugas de datos (violeta), Configuración insegura (cian). En móvil: 2 columnas y la quinta ocupa todo el ancho.
- **5 secciones**, cada una con: punto de color + título de 21px, subtítulo gris explicativo (textos del prototipo) y tarjetas con **borde izquierdo de 4px del color de la sección**. Cada tarjeta lleva título en negrita, etiqueta técnica pequeña tipo píldora y descripción gris. Los valores técnicos van en `<code>` (texto `#ffd7a8`, fondo `#1a1410`).
  - **Sin hallazgos:** texto verde. Por ejemplo: "No se encontraron rastreadores conocidos."
  - Bajo "Permisos excesivos": un desplegable "Ver todos sus permisos (n)".
  - En "Posibles fugas": título `Tu ubicación → Google AdMob → internet` y debajo el camino resumido en `<code>`.
- **Al final**, dos botones: "Ver qué puede saber de ti →" y "Compararla con otras apps →".
- **NO incluir la sección "Cómo se calculó"** (decisión del equipo: el usuario no necesita la matemática). La matemática va en el informe Word y en la exposición. Opcional: un "modo exposición" oculto (por ejemplo, con la tecla `M`) que muestre las fórmulas durante la demo para el profesor. Apagado por defecto.

### 9.4 Pestaña 2 · Qué sabe de ti (la más importante visualmente) — ver `05`, `06`, `07`, `08`
**Lienzo (canvas a pantalla completa bajo la barra):**
- Arriba a la izquierda, un bloque superpuesto: título "Qué puede saber de ti", explicación corta y leyenda (Permiso cian, Dato verde, Inferencia ámbar, Consecuencia rosa, Predicho = círculo hueco punteado violeta).
- **Centro:** la app, un círculo de 14px del color de su categoría con resplandor (`shadowBlur` 24) y su nombre debajo.
- **4 anillos concéntricos** (trazo `#161a28`) con radios 0.30 / 0.55 / 0.78 / 1.00 × R: permisos, datos, inferencias y consecuencias.
- **Orden angular:** los permisos van en orden fijo y cada nodo de las demás capas se coloca en el **ángulo promedio (baricentro) de sus premisas**, para reducir cruces. Cada capa tiene un pequeño desfase de giro (0.35 rad × capa).
- **Nodos:** radio 6.5px (consecuencias 8px), relleno de color con resplandor. **Predichos:** solo contorno punteado violeta de 2px, sin relleno.
- **Aristas:** curvas cuadráticas levemente arqueadas, del color de la capa destino, con opacidad 0.35. Las predichas, punteadas en violeta. Hay arista **q₁ → q₂** entre los dos permisos predichos.
- **Etiquetas:** 12px, hacia afuera del círculo (alineadas a la izquierda o derecha según el ángulo). Las consecuencias en negrita y las predichas en cursiva violeta claro `#ddc4ff`.
- **Animación de entrada:** los nodos salen del centro hacia su posición en 700ms con *ease-out cubic*. Las etiquetas aparecen al final. Desactivada si `prefers-reduced-motion`.
  - ⚠️ **Error que ya ocurrió en el prototipo:** el progreso de la animación debe calcularse con `performance.now()` y **limitarse a [0, 1]**. Un valor negativo da un radio negativo en `ctx.arc`, que lanza una excepción y deja el lienzo vacío.
- **Al pasar el cursor o seleccionar un nodo:** se resaltan sus **ancestros y descendientes** (cierre hacia arriba y hacia abajo en el grafo) con líneas más gruesas (1.8px) y opacidad 0.9. Todo lo demás baja a 0.15 (nodos) y 0.05 (aristas). Seleccionar un permiso predicho q₁ resalta también q₂ y todo lo que desbloquean.
- Para que el lienzo no tape a los paneles, el centro del grafo se desplaza dentro del espacio libre (ver la función `layout()` del prototipo).

**Panel derecho** (340px, flotante, con scroll). Tiene 4 estados:

1. **Resumen** (`05`): nombre de la app; "Haz clic en cualquier círculo para ver por qué la app podría saberlo."; bloque "Con los permisos que ya tiene: n permisos → n datos → n inferencias → n consecuencias"; "Lo que podría pedirte en próximas actualizaciones" con una tarjeta violeta por actualización ("Actualización 1: {permiso}", probabilidad en lenguaje simple, "Le permitiría saber N cosas nuevas sobre ti" y un botón "Ver en el mapa").

2. **Permiso predicho** (`06` actualización 1, `07` actualización 2):
   - Insignia punteada: "Predicho · posible actualización 1" (o 2).
   - Actualización 1: "Esta app **todavía no** te pide este permiso. Es lo que podría pedirte en su próxima actualización: el 59% de las apps de su categoría ya lo pide." Si es latente: "El código para usarlo ya está dentro de la app."
   - Actualización 2: "Podría llegar en una actualización posterior, después de conseguir **{q₁}**: el 44% de las apps de su categoría que piden ese permiso también piden este."
   - "Qué significa": la descripción del permiso.
   - "Qué podría saber de ti con él": botones-píldora punteados con cada nodo que desbloquea. Al hacer clic, se selecciona ese nodo.
   - Solo en q₁: **"Y después de esa actualización…"**, una tarjeta con "Actualización 2: {q₂}", su explicación y el botón "Ver actualización 2". Así se ve la relación entre las dos actualizaciones encadenadas.
   - Solo en q₂: "Antes tendría que llegar: {q₁}" (botón).

3. **Nodo derivado predicho** (dato, inferencia o consecuencia):
   - Insignia "Predicho · llegaría con la actualización N".
   - "Hoy la app **no puede** saber esto. Podría saberlo si en una próxima actualización consigue:" + botones con los permisos predichos de los que depende.
   - "Qué significa" + "Cómo lo deduciría" (cadena numerada).

4. **Nodo confirmado o deducible** (`08`): línea gris "{Tipo} · confirmado en el AndroidManifest.xml" o "· la app ya podría saberlo con los permisos que tiene"; "Qué significa"; "Cómo lo deduce" (lista numerada de la cadena, del permiso hasta el nodo).

**En los 4 estados de nodo**, al **final del panel** y separado por una línea, va un **pequeño botón plegable** "＋ Ver regla lógica" ("＋ Ver nombre técnico" para permisos). Cerrado por defecto. Al abrirlo muestra, en una caja:
- La regla con símbolos, por ejemplo: `Tu identidad real ⇐ Correos de tus cuentas ∨ Mensajes y códigos SMS`, con los operadores ∧/∨ resaltados en cian.
- Una línea explicativa: "Basta con una de las condiciones (∨ = "o")." o "Se necesitan todas las condiciones a la vez (∧ = "y")."

Botón "← Resumen" arriba del panel para volver al estado 1. Clic en un área vacía del lienzo también vuelve al resumen.

### 9.5 Pestaña 3 · Comparar — ver `09`, `10`
- **Galaxia:** cada app del dataset es un punto de 2.2px (crece con el zoom) del color de su categoría, dibujado con `globalCompositeOperation='lighter'` para el efecto luminoso. Encima de cada grupo va el nombre de la categoría en blanco, negrita, 13px, con sombra.
- **Zoom** con la rueda (centrado en el cursor, entre 0.6× y 12×) y **arrastre** para moverse. Al pasar el cursor: punto agrandado y tooltip con "{nombre} / {categoría} · n permisos · n rastreadores".
- **Tu app:** anillo blanco de 11px con la etiqueta "Tu app: {nombre}".
- **Uniones:** **líneas blancas semitransparentes (opacidad 0.35, 1.2px) desde tu app hasta sus 8 apps más parecidas**. Esos 8 vecinos se dibujan 1.9× más grandes, como en la vista de "similares" del Movie Vector Map.
- **Clic en otro punto** → **panel de comparación a la derecha** (sin salir de la vista) y **línea gruesa (2.5px) del color de esa app** entre ambas. El panel muestra:
  - "Comparación · {tu app} frente a {otra} · {categoría}".
  - "Se parecen en un X%" (Jaccard).
  - Tabla de 3 columnas (concepto · Tu app · Esta app): Puntaje de riesgo, Permisos excesivos, Rastreadores, Datos expuestos, Posibles fugas, Config. insegura. **El valor mayor de cada fila va en rosa.**
  - Chips: "Permisos que comparten" (P∩Q), "Solo los pide tu app" (P\Q), "Solo los pide esta app" (Q\P).
  - Botones: "Ver informe completo de {otra}" (carga su informe en la pestaña 1) y "Cerrar comparación".
- Clic en tu propia app no hace nada. Clic en el vacío cierra la comparación.
- Bloque superpuesto arriba a la izquierda (con fondo opaco `--panel`, borde y radio de 14px, para que **nunca** se encime con las etiquetas de la galaxia): "¿Dónde está tu app frente a otras?", el botón **"Centrar en mi app"** y la explicación del prototipo.
- **Geometría (errores que ya ocurrieron en el prototipo):**
  - La galaxia se centra en el **espacio libre** entre el bloque izquierdo (360px, solo si el ancho es > 1100px) y una reserva de 380px a la derecha para el panel, no en el centro de la ventana. Si no, los paneles tapan los puntos.
  - Al entrar a "Comparar" con una app nueva, la cámara **se centra automáticamente en tu app** con zoom 1.4×, para que el anillo y las líneas siempre estén a la vista.
  - El zoom con la rueda se calcula respecto a ese mismo centro.
  - El panel derecho **nunca se muestra vacío**: se llena primero y solo se hace visible si tiene contenido. Si ocurre un error al llenarlo, queda oculto y el error se registra en la consola. Al cambiar de contenido, el scroll vuelve arriba.

### 9.6 Móvil (< 760px) — ver `11`, `12`
- La marca de la barra se oculta y las pestañas se desplazan horizontalmente.
- El panel lateral se convierte en una **hoja inferior** (44% de la altura, con márgenes de 8px).
- En la constelación, el grafo ocupa el espacio entre la leyenda (arriba) y la hoja inferior. Se ocultan los párrafos explicativos superpuestos y solo queda el título y la leyenda. **Etiquetas:** solo las de las consecuencias, o solo las del linaje del nodo seleccionado. Si se muestran todas, se enciman.
- Las pestañas no se encogen (`flex: none`) y se desplazan horizontalmente.
- Ninguna pantalla debe tener scroll horizontal en 360px de ancho.

### 9.7 Accesibilidad y calidad
- Botones de 44px de alto como mínimo, foco visible (contorno cian de 2px) y `aria-live` en el panel.
- Navegación por teclado en la constelación (opcional pero valorado): Tab recorre los nodos y Enter abre el panel.
- Todo el texto en español. Nunca se muestran claves completas, solo enmascaradas.

---

## 10. Temas del sílabo aplicados (7)

| # | Tema (semana del sílabo) | Dónde se aplica | Módulo |
|---|---|---|---|
| 1 | **Lógica proposicional y reglas de inferencia** (sem. 1) | Reglas ∧/∨, modus ponens en cadena hasta el punto fijo, cadena de deducción | `inference.py` |
| 2 | **Teoría de conjuntos** (sem. 2) | P, T, P\T, intersecciones con firmas de rastreadores, P∩Q y P\Q en la comparación, Jaccard | `permissions.py`, `trackers.py`, `similarity.py` |
| 3 | **Probabilidad discreta** (sem. 4) | P(q \| categoría), P(r \| categoría, q₁), soporte mínimo | `prediction.py` |
| 4 | **Relaciones y cierres** (sem. 5) | Cierre transitivo (Warshall) de "llama a"; cierre de la relación de similitud → relación de equivalencia → clústeres; cierre de P bajo las reglas | `callgraph.py`, `similarity.py` |
| 5 | **Teoría de grafos** (sem. 9) | Grafo de llamadas, BFS fuente → sumidero, grafo de deducción, ancestros/descendientes, grafo de similitud G_θ | `callgraph.py`, `inference.py` |
| 6 | **Árboles** (sem. 10) | Recorrido recursivo en preorden del árbol del Manifest | `manifest_tree.py`, `config_checks.py` |
| 7 | **Máquinas de estado finito** (sem. 11) | AFD propio para detectar claves y URLs | `secrets_fsm.py` |

**No se usan, a propósito** (no encajan y forzarlos se vería mal): conteo combinatorio, funciones como tema propio, teoría de codificación, estructuras algebraicas y redes neuronales.

---

## 11. Plan de 14 semanas (2 integrantes)

Claude Code construye **todo el software en la semana 1** (sección 15). Las semanas siguientes son para lo que la IA no puede hacer por el equipo: conseguir el dataset real, verificar, **entender cada módulo para poder explicarlo** y preparar la exposición. El profesor evaluará si ustedes dominan la matemática, no solo si el programa funciona.

**Integrante A:** análisis y matemática del backend. **Integrante B:** interfaz, base de conocimiento y presentación.

| Sem. | Integrante A | Integrante B | Hito |
|---|---|---|---|
| 1 | Ejecutar Claude Code con el prompt de la sección 15; instalar y correr el proyecto | Revisar cada pantalla contra `referencias/`; anotar diferencias y pedir correcciones | **Proyecto completo funcionando con datos de demostración** |
| 2 | Probar con 5 APKs reales de F-Droid; anotar errores | Leer y entender `rules.json`; buscar una fuente para cada regla | Primeras pruebas reales |
| 3 | Estudiar `manifest_tree.py` y `permissions.py` (árboles, conjuntos); resolver un ejemplo a mano | Ampliar `rules.json` a 40+ reglas con fuentes | |
| 4 | Estudiar `secrets_fsm.py` (dibujar el AFD) y `trackers.py` | Ampliar `trackers.json` (firmas de Exodus Privacy) | |
| 5–6 | Recolectar APKs: F-Droid + celulares propios con `adb`; etiquetar categorías | Recolectar y etiquetar; ejecutar `build_dataset.py` y `build_galaxy.py` | **Dataset real ≥ 300 APKs; apagar el modo demostración** |
| 7 | Estudiar `callgraph.py` (BFS, Warshall); resolver un ejemplo a mano | Estudiar `inference.py` (encadenamiento); resolver un ejemplo a mano | |
| 8 | (Semana de parcial) | (Semana de parcial) | |
| 9 | Estudiar `prediction.py` (probabilidad condicional) con el dataset real | Estudiar `similarity.py` (Jaccard, cierre, equivalencia) | |
| 10 | Calibrar umbrales (θ, soporte mínimo, pesos del puntaje) con datos reales | Pulido visual y móvil | |
| 11 | Pruebas con APKs grandes y ofuscados; documentar limitaciones | Probar la interfaz con 3 personas ajenas al curso; mejorar textos | |
| 12 | Informe Word: la matemática de cada módulo, con ejemplos resueltos | Informe Word: diseño, interfaz, resultados | **Informe listo** |
| 13 | PPT + guion de la demo | PPT + video de respaldo de la demo | |
| 14 | Ensayos y correcciones finales | Ensayos y correcciones finales | **Exposición** |

---

## 12. Pruebas obligatorias

Cada módulo matemático tiene pruebas con ejemplos pequeños que se pueden verificar a mano. Estas mismas pruebas sirven para el informe Word.
- **Conjuntos:** J({a,b},{b,c}) = 1/3; P\T correcto con conjuntos vacíos.
- **Warshall:** grafo 1→2→3, 4 aislado ⇒ el cierre contiene (1,3) y no (1,4). Debe coincidir con BFS en 20 grafos aleatorios.
- **Encadenamiento:** con la regla `broker ⇐ iden ∧ casa`, P={ACCOUNTS} no deduce `broker`, y P={ACCOUNTS, LOC_BG} sí. El punto fijo termina siempre.
- **AFD:** acepta `AIza` + 35 caracteres válidos; rechaza 34 caracteres, un carácter inválido o el prefijo `AIzb`. Mismo resultado que la expresión regular en 1000 cadenas aleatorias.
- **Probabilidad:** con un mini-dataset de 10 apps, P(q|cat) y P(r|cat,q₁) dan exactamente las fracciones esperadas; sin soporte mínimo no hay q₂.
- **Similitud/clústeres:** el cierre transitivo de S_θ es reflexivo, simétrico y transitivo; las clases coinciden con las componentes conexas.
- **Integración:** 3 APKs reales de F-Droid con resultados guardados (pruebas de regresión).
- **Visual:** comparar a ojo cada pantalla con `referencias/*.png` en 1440×900 y 390×844.

---

## 13. Ética y límites (decirlo en la app y en la exposición)
- Analizar solo apps **propias, de código abierto o instaladas por ustedes**, con fines educativos. Algunas apps comerciales prohíben la ingeniería inversa en sus términos de uso.
- Pie de página del informe: *"Este análisis muestra lo que la app **puede** hacer según su código y sus permisos. No prueba que lo haga."*
- No guardar los APKs subidos por usuarios: borrarlos después del análisis. Solo se guarda el resultado, identificado por su hash.
- Limitaciones técnicas a declarar: ofuscación, reflexión y código nativo pueden ocultar fugas; las predicciones dependen del tamaño del dataset.

---

## 14. Entregables del curso (semana 15 del sílabo)
1. **Software funcionando** (este proyecto).
2. **Presentación PPT.**
3. **Informe en Word:** problema, diseño, cada tema matemático con su definición formal, el algoritmo y un ejemplo resuelto a mano, resultados y limitaciones.
4. **Guion sugerido de la demo (5 min):**
   1. Cambridge Analytica en 30 segundos: "¿y si hubiéramos podido verlo antes?".
   2. Subir en vivo una linterna con permisos excesivos → el informe y su puntaje alto.
   3. Pestaña 2: la constelación se despliega. Clic en "Dónde vives" → la cadena de deducción → abrir "Ver regla lógica" (aquí aparece la lógica).
   4. Clic en el permiso predicho → "Y después de esa actualización…" (aquí aparece la probabilidad).
   5. Pestaña 3: las líneas a sus vecinos → comparar con una linterna limpia (aquí aparecen los conjuntos y Jaccard).
   6. Cierre: los 7 temas en una diapositiva.

---

## 15. Instrucciones para Claude Code: construir TODO de una vez

Construye el proyecto **completo en una sola pasada**. No te detengas entre módulos a pedir confirmación; si algo no está especificado, decide lo más razonable, déjalo anotado en `DECISIONES.md` y sigue.

### 15.1 Qué entregar al terminar (todo, en la misma sesión)
1. **Toda la estructura de la sección 4.1**, con todos los módulos de la sección 5 implementados (incluidos Warshall, el AFD propio, el encadenamiento hacia adelante, las predicciones encadenadas y la similitud con clústeres).
2. **Todos los JSON de `backend/data/`**, sembrados con los textos, reglas, colores y firmas de este documento y del prototipo.
3. **Todo el frontend** de la sección 9: inicio con subida real y progreso, informe de 5 secciones, constelación con los 4 estados del panel y la regla plegable, galaxia con vecinos y panel de comparación, versión móvil. Hay que separar el prototipo en `index.html`, `styles.css` y `js/*` y conservar idénticos los estilos, la geometría y las animaciones.
4. **Todas las pruebas** de la sección 12 (pytest), pasando.
5. **Los scripts** `build_dataset.py` y `build_galaxy.py`.
6. **Modo demostración (imprescindible):** el equipo todavía no tiene los 300 APKs. Incluye `scripts/build_demo_dataset.py`, que genere un dataset **sintético** con la misma lógica del prototipo (11 categorías, unas 800 apps, probabilidades de permisos y rastreadores por categoría, semilla fija) y lo guarde en `data/` con el campo `"synthetic": true`. Con él, la app debe funcionar completa desde el primer momento: stats, galaxia, predicciones y apps de ejemplo. Subir un APK **real** también debe funcionar desde el inicio: el análisis es real y solo se compara contra el dataset sintético. Cuando exista el dataset real, `build_dataset.py` lo reemplaza. Mientras el dataset sea sintético, la interfaz muestra una nota pequeña: "Comparación con datos de demostración".
7. `README.md` con: instalación, cómo correr (`uvicorn backend.main:app --reload`), cómo correr las pruebas, cómo generar el dataset de demostración y el real, y la tabla de temas del sílabo → archivo (sección 10).
8. `DECISIONES.md` con cada decisión que tomaste y cada punto que no pudiste verificar (por ejemplo, nombres de funciones de androguard que cambian entre versiones).

### 15.2 Orden interno sugerido (dentro de la misma pasada, sin pausas)
Estructura y datos → módulos del backend con sus pruebas → dataset de demostración → API → frontend → verificación final.

### 15.3 Verificación antes de declarar terminado
- `pytest` pasa completo.
- El servidor levanta y `GET /api/galaxy` devuelve puntos.
- Analizar al menos un APK real (si no hay ninguno a mano, descargar uno pequeño de F-Droid, por ejemplo una app de linterna o de notas) produce un `AnalysisResult` válido.
- Cada pantalla se parece a su captura en `referencias/`, en 1440×900 y en 390×844, y la consola del navegador no muestra errores.
- Revisar en especial los tres errores que ya ocurrieron en el prototipo: animación con progreso negativo (9.4), galaxia mal centrada o tapada por los paneles y panel derecho vacío (9.5).

**Definición de terminado:** con el dataset de demostración, la app completa funciona de punta a punta; subir un APK real produce las 3 pestañas con su análisis real; todas las pruebas pasan; las pantallas coinciden con las referencias.
