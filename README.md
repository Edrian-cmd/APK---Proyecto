# Qué sabe tu APK

Aplicación web que abre un archivo `.apk` **sin ejecutarlo** (análisis estático) y responde en lenguaje simple:

1. **Informe**: ¿qué tiene de malo esta app? (permisos excesivos, rastreadores, datos expuestos, posibles fugas, configuración insegura)
2. **Qué sabe de ti**: ¿qué puede saber de mí y qué podría saber después? (constelación de deducciones + predicciones)
3. **Comparar**: ¿es normal o rara frente a apps parecidas? (galaxia de apps)

Proyecto del curso Matemática Discreta (202SW0404), UNMSM, 2026-I.

## Documentos del proyecto

| Carpeta | Contenido |
|---|---|
| [`docs/informe/`](docs/informe/) | Informe final según la rúbrica (PDF y Word editable) |
| [`docs/presentacion/`](docs/presentacion/) | Diapositivas de la exposición (`.pptx`, importable en Canva) |
| [`docs/exposicion/`](docs/exposicion/) | Guía de exposición de cada integrante, diapositiva por diapositiva |
| [`docs/estudio/`](docs/estudio/) | Guía de estudio de cada integrante |
| [`docs/manual/`](docs/manual/) | Manual de uso: qué significa cada parte del programa |
| [`docs/tecnico/`](docs/tecnico/) | Decisiones de diseño, auditoría técnica y comparación con MobSF y Exodus Privacy |
| [`docs/especificacion/`](docs/especificacion/) | Especificación, prototipo y capturas de referencia |

## Inicio rápido (cualquier PC con Windows): doble clic

1. **Descarga el proyecto.** En GitHub, botón verde **Code → Download ZIP**, y descomprímelo. Con Git:
   `git clone https://github.com/Edrian-cmd/APK---Proyecto.git`.
2. **Doble clic en `Iniciar.bat`** (o en `Exposicion.bat` para exponer: no hace preguntas y abre la app en una
   ventana propia, sin barras del navegador).

La **primera vez** (unos 2 minutos, necesita internet) el script:
- busca Python 3.11 o superior; si no hay, ofrece instalarlo **solo para tu usuario** con `winget`, sin pedir
  administrador;
- crea el entorno `.venv` e instala las dependencias;
- si no encuentra `adb`, ofrece descargar las [platform-tools](https://developer.android.com/tools/releases/platform-tools)
  oficiales de Google (8 MB) en `tools\platform-tools`. Sin adb puedes subir archivos `.apk`, pero no leer apps del
  celular.

Al final abre el navegador. **Las siguientes veces** solo arranca (unos segundos). Para detenerlo, cierra la ventana.

Opciones: `Iniciar.bat -Red` (para abrirlo también desde otros equipos de la misma red) y `Iniciar.bat -Puerto 8080`.
Si el puerto está ocupado, usa el siguiente libre.

### Usarlo en otra PC (por ejemplo, en la universidad)

**Antes (en casa)**
- Comprueba que la versión que quieres usar esté en la rama `main` (PR aceptado) o descarga el ZIP de la rama
  `proyecto-completo`.
- Si es posible, prueba `Iniciar.bat` una vez en una PC distinta.
- **Plan B:** lleva tu laptop, ya preparada, con su cargador y un cable USB de datos. Es lo más seguro si la red
  de la universidad bloquea descargas o la PC no deja instalar programas.

**En la PC de la universidad**
1. Descarga el ZIP, descomprímelo **en una carpeta local** (Escritorio o Documentos, no dentro del ZIP ni en una
   unidad de red) y haz doble clic en `Iniciar.bat`.
2. Si Windows muestra "Windows protegió su PC", pulsa **Más información → Ejecutar de todas formas** (pasa con
   todo archivo `.bat` descargado).
3. Si la red exige proxy o bloquea `pip`, la instalación falla con un aviso: usa el plan B.

**Para conectar el celular de cada compañero**
1. En su celular: **Ajustes → Acerca del teléfono** → tocar 7 veces **Número de compilación**. Luego
   **Opciones de desarrollador → Depuración USB**.
2. Conectarlo con un **cable de datos** (algunos solo cargan), elegir **Transferencia de archivos** y aceptar
   **"¿Permitir depuración USB?"**.
3. En la página, **Buscar mi celular** → elegir la app → se analiza. Para analizar otro celular, desconecta el
   anterior y vuelve a buscar.
4. Al terminar, cada uno puede desactivar la Depuración USB y quitar la autorización (Opciones de desarrollador →
   **Revocar autorizaciones de depuración USB**).

Notas:
- Algunas marcas (Samsung, Xiaomi) pueden necesitar su controlador USB en Windows. Si el celular no aparece, prueba
  otro cable o puerto, o la **depuración inalámbrica** (Android 11+, misma red Wi-Fi o el punto de acceso de tu
  celular): ver "Analizar apps de tu celular".
- Las apps grandes (TikTok, WhatsApp) tardan entre 10 y 20 minutos y usan varios GB de RAM. Para una demostración
  en vivo conviene empezar por una app pequeña.
- **Privacidad de tus compañeros:** el proyecto nunca guarda el APK, solo el resultado (permisos, rastreadores,
  hallazgos), y **no lee mensajes, fotos ni datos personales**. Aun así, cada app analizada queda en "Mis apps" de esa
  PC: pídeles permiso antes y, al final, quítalas con "Quitar de mi base" o borra la carpeta del proyecto.

### Instalación manual (alternativa, Windows PowerShell)

Necesitas **Python 3.11 o superior** (probado con 3.13: <https://www.python.org/downloads/>; marca "Add python.exe
to PATH" al instalar).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn backend.main:app --reload --reload-dir backend
```

Si PowerShell no deja ejecutar `Activate.ps1`, corre antes `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
Luego abre <http://localhost:8000>. Para detenerla: `Ctrl + C`. En macOS o Linux los pasos son los mismos, con
`source .venv/bin/activate`.

**4. Probarla**

1. En el inicio, haz clic en una de las **apps de ejemplo** (simuladas): verás el informe, la constelación
   "Qué sabe de ti" y la galaxia "Comparar".
2. **Sube una APK real**: arrástrala a la zona punteada o usa "Elegir archivo". En "Categoría de la app" puedes
   elegir su categoría o dejar "Detectar automáticamente". Una app pequeña tarda menos de un minuto; una grande, 10 minutos o más.
3. **O analiza una app de tu celular sin sacar el APK a mano**: ver la sección siguiente.
4. Con el selector **Comparar contra: Demostración | Mis apps** eliges contra qué grupo se compara.
   Toda APK que analices queda guardada en "Mis apps".

### Analizar apps de tu celular (un clic)

En el inicio, la sección **"O analiza una app instalada en tu celular"** lista las apps instaladas en el celular
conectado a la PC (TikTok, WhatsApp, Yape…). Eliges una y se copia, se analiza y se borra sola.

Preparación, **solo la primera vez**:

1. En el celular: **Ajustes → Acerca del teléfono** → toca 7 veces **Número de compilación**. Luego
   **Ajustes → Opciones de desarrollador** → activa **Depuración USB**.
2. En la PC: descarga las [platform-tools](https://developer.android.com/tools/releases/platform-tools) de Android y
   descomprímelas en `C:\platform-tools` (o en `tools\platform-tools` dentro del proyecto, que está en `.gitignore`).
   El proyecto encuentra `adb` solo; si lo pusiste en otro lugar, indica la ruta antes de arrancar:
   `$env:QSTA_ADB="D:
utadb.exe"`.
3. Conecta el celular por cable, acepta el aviso **"¿Permitir depuración USB?"** y pulsa **Buscar mi celular**.

Sin cable (Android 11+): Opciones de desarrollador → **Depuración inalámbrica** → "Vincular dispositivo con código de
vinculación", y en la PC `adb pair IP:puerto` (pide el código) y `adb connect IP:puerto`.

- Se analiza el `base.apk` de la app (Manifest y código); los `split_config.*.apk` no hacen falta.
- El límite es de **1 GB** por APK (`backend/data/config.json` → `max_upload_mb`; reinicia el servidor si lo cambias).
  Las apps grandes (TikTok, WhatsApp) tardan entre 10 y 20 minutos y usan mucha memoria RAM: TikTok (150 MB)
  llegó a ocupar unos 7,5 GB. Con APKs cercanos a 1 GB hace falta una PC con 16 GB de RAM o más.
- **Alternativa sin PC conectada**: en el celular, extrae la app con **ML Manager** (F-Droid) y súbela desde el
  navegador del celular (ver "Usarla desde el celular").

### ¿De dónde saco APKs para probar?

- **F-Droid** (apps de código abierto, legales): en la página de cada app, sección "Paquetes", enlace
  **"Descargar APK"** (no el botón grande "Descargar F-Droid"). Por ejemplo:
  [Simple Flashlight](https://f-droid.org/packages/com.simplemobiletools.flashlight/),
  [Open Camera](https://f-droid.org/packages/net.sourceforge.opencamera/),
  [Briar](https://f-droid.org/packages/org.briarproject.briar.android/),
  [Tusky](https://f-droid.org/packages/com.keylesspalace.tusky/),
  [OpenTracks](https://f-droid.org/packages/de.dennisguse.opentracks/),
  [Frozen Bubble](https://f-droid.org/packages/org.jfedor.frozenbubble/).
  Casi no tienen rastreadores.
- **Tu propio celular**, con `adb` (las apps comerciales sí tienen rastreadores). Activa "Depuración USB" en
  Opciones de desarrollador, instala las [platform-tools](https://developer.android.com/tools/releases/platform-tools) y:

  ```powershell
  adb shell pm list packages -3
  adb shell pm path com.ejemplo.app
  adb pull /data/app/.../base.apk ejemplo.apk
  ```
- Solo se aceptan archivos `.apk` (no `.apks`, `.xapk` ni `.apkm`). Analiza solo apps propias, de código abierto o
  instaladas por ti, con fines educativos, y **no subas APKs comerciales al repositorio** (`apks/` está en `.gitignore`).

### Usarla desde el celular (misma red Wi-Fi)

Arranca con `Iniciar.bat -Red`: la ventana muestra la dirección que hay que abrir en el celular
(`http://<IP-de-tu-PC>:8000`). Si Windows pregunta por el firewall, permite el acceso en **redes privadas**. Las redes de
universidades a veces aíslan los equipos entre sí; en ese caso usa el punto de acceso de tu celular.

## Pruebas

```powershell
pytest backend/tests
```

- Una prueba por módulo matemático (sección 12 de la especificación), más pruebas de la API y de "Mis apps".
- **Regresión con APKs reales**: coloca APKs de F-Droid en `apks/fdroid/`. La primera ejecución guarda el resultado
  esperado en `backend/tests/regression/`; las siguientes lo comparan. Para regenerarlo:

```powershell
$env:REGRESSION_UPDATE=1; pytest backend/tests/test_integration.py; Remove-Item Env:REGRESSION_UPDATE
```

## Las dos bases de comparación

En el inicio y en la pestaña Comparar hay un selector **"Comparar contra: Demostración | Mis apps"**.
El análisis de cada APK es siempre el mismo y es real. Lo que cambia es **contra qué grupo** se compara:
qué permisos son normales en la categoría, el puntaje, las predicciones, los vecinos y la galaxia.

| | Demostración | Mis apps |
|---|---|---|
| Contenido | 807 apps simuladas (semilla fija) | Las APKs reales que suben ustedes |
| Al empezar | Llena | Vacía |
| Cambia | Nunca | Con cada APK que se sube, se quita o se recategoriza (frecuencias y galaxia se recalculan solas) |
| Archivos | `backend/data/apps.json`, `stats.json`, `galaxy.json` | `backend/data/mine/` |

- **Toda APK que subas se guarda en Mis apps**, esté activa la base que esté. Si estás en Demostración, la app se
  compara con las simuladas y aparece como "Tu app" en su galaxia, pero no se mezcla con ellas.
- Las dos bases **nunca se mezclan**: así las frecuencias de cada una son coherentes.
- **Categoría**: se puede elegir al subir la APK. Si se deja en "Detectar automáticamente", se sugiere primero por
  los nombres de la app (paquete, nombre, pantallas internas y `android:appCategory`) y, si no dicen nada, por
  k-vecinos de permisos y rastreadores. Revísala en el encabezado del informe: la corrección se guarda en Mis apps.
- **Pocos datos**: si una categoría tiene menos de 10 apps en la base activa, el informe no marca permisos excesivos
  ni predice permisos por estadística, y lo dice. Los permisos latentes sí se muestran, porque son evidencia del código.
- Para quitar una app de Mis apps: botón "Quitar de mi base" al final de su informe.
- Mis apps guarda solo el resultado del análisis (nunca el APK) y **es de cada PC**: `backend/data/mine/` no se sube
  al repositorio, así que quien descarga el código empieza con Mis apps vacía y no ve las apps de nadie más. Para
  pasarla a otra PC, copien esa carpeta.

### Regenerar la demostración

```powershell
python -m backend.scripts.build_demo_dataset
python -m backend.scripts.build_galaxy
```

### Agregar muchas APKs de una vez a Mis apps

Lo mismo que subirlas una por una, pero desde la consola y con la categoría puesta a mano.

1. Junta los APKs en `apks/` (F-Droid y apps de sus propios celulares con `adb`, ver SPEC 7.1). **No se suben al repositorio.**
2. Crea `etiquetas.csv` con dos columnas (`category` es un id de `backend/data/categories.json`):

   ```
   apk_file,category
   com.simplemobiletools.flashlight_66.apk,linternas
   ```
3. Ejecuta (se puede interrumpir y reanudar; los fallos quedan en `backend/data/failed.csv`) y reinicia el servidor:

```powershell
python -m backend.scripts.build_dataset apks etiquetas.csv
```

## Modo exposición

- `Exposicion.bat`: arranca sin preguntas y abre la app en una ventana propia (Edge o Chrome en modo aplicación).
- En el informe, la tecla **M** muestra u oculta las fórmulas (P, T, P \ T, puntaje). Apagado por defecto.
- **F11** pantalla completa; **Ctrl +** / **Ctrl −** para ajustar el tamaño al proyector.
- Las apps grandes tardan en analizarse: llévalas ya analizadas en «Mis apps» y sube en vivo solo apps pequeñas.

## Temas del sílabo → archivo

| # | Tema (semana) | Dónde se aplica | Módulo |
|---|---|---|---|
| 1 | Lógica proposicional y reglas de inferencia (sem. 1) | Reglas ∧/∨, modus ponens en cadena hasta el punto fijo, cadena de deducción | `backend/analysis/inference.py` |
| 2 | Teoría de conjuntos (sem. 2) | P, T, P \ T, intersección con firmas de rastreadores, P∩Q y P\Q al comparar, Jaccard | `sets.py`, `permissions.py`, `trackers.py`, `similarity.py` |
| 3 | Probabilidad discreta (sem. 4) | P(q \| cat), P(r \| cat, q₁), soporte mínimo | `prediction.py` |
| 4 | Relaciones y cierres (sem. 5) | Warshall para "llama a" (grafo de clases); cierre de S_θ → equivalencia → clústeres; cierre de P bajo las reglas | `relations.py`, `callgraph.py`, `similarity.py` |
| 5 | Teoría de grafos (sem. 9) | Grafo de llamadas, BFS fuente → sumidero, grafo de deducción, ancestros/descendientes, grafo G_θ | `callgraph.py`, `inference.py`, `frontend/js/constellation.js` |
| 6 | Árboles (sem. 10) | Recorrido recursivo en preorden del árbol del Manifest | `manifest_tree.py`, `config_checks.py` |
| 7 | Máquinas de estado finito (sem. 11) | AFD propios (tabla de transiciones) para claves de Google y URLs http:// | `secrets_fsm.py` |

Los algoritmos se implementan a mano (sin librerías que los resuelvan). `networkx` se usa **solo** para el layout
visual de la galaxia (`build_galaxy.py`).

## Estructura

```
Iniciar.bat            instalación y arranque con doble clic
Exposicion.bat         arranque para exponer (ventana propia, sin preguntas)
scripts/iniciar.ps1    lógica del arranque (Python, dependencias, adb, servidor)
backend/
  main.py              rutas FastAPI + archivos estáticos
  store.py             dataset precalculado y caché por SHA-256
  device.py            apps del celular por adb
  analysis/            un módulo por paso del pipeline (SPEC 5)
  data/                base de conocimiento, firmas, dataset, galaxia
  scripts/             datasets, galaxia, firmas de Exodus y comparación con MobSF/Exodus
  tests/               pytest
frontend/              index.html, styles.css, js/ (api, report, constellation, galaxy, app)
docs/                  informe, presentación, guías, manual, documentos técnicos y especificación
apks/                  APKs de prueba (ignorado por git)
```

## API

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/analyze` | `multipart/form-data` con `file` (.apk) y `job_id` opcional. Devuelve `AnalysisResult` |
| GET | `/api/analyze/{job_id}/progress` | `{step, total, label, done}` para la barra de progreso |
| GET | `/api/app/{id}` | `AnalysisResult` de una app del dataset o ya analizada |
| POST | `/api/app/{id}/category` | `{"category": "linternas"}` → recalcula excesivos, puntaje y predicciones |
| GET | `/api/galaxy` | puntos y etiquetas de la galaxia |
| GET | `/api/compare?a=&b=` | Jaccard, P∩Q, P\Q, Q\P y resúmenes de las dos apps |
| DELETE | `/api/mine/{id}` | quita una app de Mis apps (y la recalcula) |
| GET | `/api/bases` | tamaño de cada base y apps por categoría |
| GET | `/api/device/status` | ¿hay `adb` y un celular conectado y autorizado? |
| GET | `/api/device/apps?serial=` | apps instaladas por el usuario en ese celular |
| POST | `/api/device/analyze` | `{serial, package, job_id, base, category}`: copia el `base.apk` y lo analiza |
| GET | `/api/categories`, `/api/knowledge`, `/api/demos` | categorías, base de conocimiento, apps de ejemplo (o tus apps) |

Las rutas que comparan aceptan `?base=demo` (por defecto) o `?base=mine`; `POST /api/analyze` lo recibe como campo
del formulario.

## Ética y límites

Este análisis muestra lo que la app **puede** hacer según su código y sus permisos; no prueba que lo haga.
Analiza solo apps propias, de código abierto o instaladas por ti, con fines educativos. Los APKs subidos se borran
al terminar el análisis; solo se guarda el resultado, identificado por su SHA-256. La ofuscación, la reflexión y el
código nativo pueden ocultar fugas, y las predicciones dependen del tamaño del dataset.

## Créditos y licencias de datos

- **Firmas de rastreadores:** además de las 16 propias, el proyecto usa unas 400 firmas derivadas de
  [Exodus Privacy](https://reports.exodus-privacy.eu.org/), publicadas bajo la
  [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). El archivo derivado
  `backend/data/trackers_exodus.json` conserva esa licencia. Para regenerarlo:
  `python -m backend.scripts.importar_firmas_exodus`.
- **Comparación con otras herramientas:** ver [docs/tecnico/COMPARACION.md](docs/tecnico/COMPARACION.md) (MobSF y Exodus Privacy).
