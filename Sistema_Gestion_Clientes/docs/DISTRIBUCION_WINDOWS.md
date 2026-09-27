# Instalación y distribución · Nexus CRM Enterprise

Esta guía parte de la carpeta `Sistema_Gestion_Clientes`, donde están `app.py` y `requirements.txt`. Los comandos deben ejecutarse allí. La instalación desde código requiere Python con Tkinter. El ejecutable de Windows incluye el intérprete y sus dependencias y no requiere que el destinatario instale Python.

El entorno de esta entrega utiliza **Python 3.12.10**. Utilice Python 3.12 con Tkinter para reproducir la preparación descrita; consulte el [informe de validación](VALIDACION.md) para el sistema y las pruebas efectivamente realizadas.

## 1. Preparar el entorno en Windows

Abra una terminal en la carpeta del proyecto. Compruebe que Python está disponible y cree un entorno aislado para las dependencias.

### PowerShell

```powershell
# Comprueba la versión del intérprete que se utilizará para instalar y ejecutar el proyecto.
python --version
# Crea un entorno privado llamado venv dentro del proyecto sin modificar otras instalaciones.
python -m venv venv
# Activa el entorno para que los comandos posteriores usen sus ejecutables y bibliotecas.
.\venv\Scripts\Activate.ps1
# Instala exactamente las versiones registradas en el archivo de dependencias del proyecto.
python -m pip install -r requirements.txt
# Comprueba que las dependencias instaladas no tienen requisitos incompatibles.
python -m pip check
```

Si PowerShell impide ejecutar `Activate.ps1`, no necesita cambiar la política del equipo. Puede utilizar directamente el intérprete del entorno:

```powershell
# Instala las dependencias con el intérprete aislado sin activar scripts de PowerShell.
.\venv\Scripts\python.exe -m pip install -r requirements.txt
# Abre la aplicación con ese mismo entorno para verificar la instalación.
.\venv\Scripts\python.exe app.py
```

### CMD

CMD usa `REM` para los comentarios; `#` no es un comentario válido en ese intérprete. Las líneas explicativas siguientes usan la sintaxis propia de CMD para que pueda copiar el bloque completo.

```bat
REM Comprueba que Python está accesible desde esta terminal antes de crear el entorno.
python --version
REM Crea un entorno aislado en la carpeta del proyecto para fijar sus dependencias.
python -m venv venv
REM Activa las herramientas del entorno en la terminal actual de Windows CMD.
venv\Scripts\activate
REM Instala las versiones exactas que necesita esta entrega desde requirements.txt.
python -m pip install -r requirements.txt
REM Revisa que las dependencias instaladas sean compatibles entre sí.
python -m pip check
```

`pip install customtkinter Pillow pyinstaller` instala esas tres herramientas, pero deja que se elijan sus versiones en ese momento. Para reproducir esta entrega utilice `python -m pip install -r requirements.txt`, que conserva las versiones fijadas. `python -m pip` evita instalar accidentalmente en otro Python que esté en el equipo.

## 2. Dependencias y finalidad

| Dependencia directa | Versión de esta entrega | Uso |
| --- | --- | --- |
| CustomTkinter | 5.2.2 | Ventanas, formularios, paneles y navegación en modo oscuro. |
| Pillow | 12.1.1 | Lectura y manejo de los recursos gráficos de la interfaz. |
| PyInstaller | 6.19.0 | Generación del ejecutable independiente para distribución. |

`requirements.txt` es la referencia ejecutable para instalar versiones. SQLite, `csv`, `json`, `logging`, `pathlib` y las demás utilidades de Python usadas por el proyecto forman parte de su biblioteca estándar. Tkinter debe estar disponible en la instalación de Python utilizada para construir y ejecutar desde fuente.

El archivo fija también las dependencias transitivas del entorno: darkdetect, packaging, altgraph, pyinstaller-hooks-contrib y setuptools. pefile y pywin32-ctypes llevan marcadores de plataforma para instalarse únicamente en Windows. Consulte sus números exactos en `requirements.txt` antes de actualizar el entorno.

## 3. Validar antes de compilar

Con el entorno activado, abra la edición modular:

```powershell
# Inicia la aplicación modular desde la raíz del proyecto y crea la base de datos si falta.
python app.py
```

Compruebe que abre la ventana oscura, que puede registrar un cliente de prueba, localizarlo, editarlo y eliminarlo tras confirmar. Cree un respaldo y verifique su restauración usando exclusivamente datos de prueba. Revise también la exportación CSV y JSON. Cierre la ventana antes de compilar.

La alternativa monolítica conserva las mismas capas mediante clases y funciones dentro de un solo archivo:

```powershell
# Ejecuta la alternativa de un único archivo con las mismas dependencias visuales instaladas.
python main.py
```

`main.py` se entrega generado a partir del proyecto modular. Cuando cambie los módulos, regenérelo con la herramienta incluida y vuelva a verificar ambos puntos de entrada. La edición modular es el lugar recomendado para mantener el código; editar las dos copias a mano introduce divergencias.

```powershell
# Reconstruye main.py con las clases y funciones completas de los módulos actuales.
python tools/build_monolith.py
```

## 4. Crear el ejecutable de Windows

Ejecute el siguiente comando desde la raíz del proyecto con el entorno activado. El icono suministrado está en `assets/icon.ico`.

```powershell
# Construye un ejecutable gráfico único e incluye los recursos de CustomTkinter y de la aplicación.
python -m PyInstaller --onefile --windowed --collect-all customtkinter --add-data "assets;assets" --icon "assets/icon.ico" --name "NexusCRM_Enterprise" app.py
```

El mismo comando funciona en CMD; en ese caso omita la línea que empieza por `#` o sustitúyala por un comentario `REM`.

También se incluye una herramienta de PowerShell que genera los iconos, actualiza `main.py` y compila con el Python de `venv`:

```powershell
# Ejecuta la secuencia de recursos, monolito y empaquetado desde la herramienta del proyecto.
.\tools\build_windows.ps1
```

Si la política de PowerShell no permite ejecutar ese archivo, utilice los comandos individuales de esta guía.

| Opción | Efecto |
| --- | --- |
| `--onefile` | Produce un único ejecutable distribuible. Los recursos se extraen temporalmente al iniciarlo. |
| `--windowed` / `--noconsole` | Oculta la consola en Windows; son nombres alternativos de la misma opción. |
| `--collect-all customtkinter` | Incluye módulos, datos y binarios del paquete, también sus temas y fuentes. |
| `--add-data "assets;assets"` | Incorpora la carpeta visual del proyecto bajo `assets` dentro del paquete. |
| `--icon "assets/icon.ico"` | Asigna el icono de marca al ejecutable de Windows. |
| `--name "NexusCRM_Enterprise"` | Establece el nombre del producto generado. |

La sintaxis y el efecto de estas opciones se describen en el [manual oficial de PyInstaller 6.19.0](https://pyinstaller.org/en/v6.19.0/usage.html). El punto y coma del ejemplo está admitido en Windows; el separador portable documentado es dos puntos.

La [guía de empaquetado de CustomTkinter](https://customtkinter.tomschimansky.com/documentation/packaging/) presenta una estrategia con `--onedir` y copia explícita de recursos. Este proyecto utiliza `--onefile` con recopilación explícita de esos recursos. No basta con añadir `--onefile` si se omiten los temas y fuentes que necesita el paquete.

### Variante con la ruta explícita solicitada

Si el entorno se llama exactamente `venv` y está en la raíz del proyecto, puede incluir la carpeta de CustomTkinter de forma explícita:

```powershell
# Incluye el paquete visual desde su ruta concreta en venv y añade los iconos del proyecto al ejecutable.
pyinstaller --noconsole --onefile --windowed --name="NexusCRM_Enterprise" --icon="assets/icon.ico" --add-data="venv/Lib/site-packages/customtkinter;customtkinter/" --add-data="assets;assets" app.py
```

`--noconsole` y `--windowed` aparecen juntos aquí para conservar la forma del comando solicitado; uno solo tiene el mismo efecto. Si cambia el nombre del entorno o su ubicación, debe actualizar la ruta explícita. La variante principal con `--collect-all` evita esa dependencia del nombre de carpeta.

### Alternativa de una carpeta y diagnóstico

Para entregar un directorio completo, o para inspeccionar con facilidad los archivos incluidos, use:

```powershell
# Genera una carpeta distribuible con el ejecutable y sus recursos recopilados de forma explícita.
python -m PyInstaller --onedir --windowed --collect-all customtkinter --add-data "assets;assets" --icon "assets/icon.ico" --name "NexusCRM_Enterprise_Carpeta" app.py
```

Si investiga un fallo de arranque, genere temporalmente una compilación con consola:

```powershell
# Genera una edición de diagnóstico que conserva la consola para mostrar errores de arranque.
python -m PyInstaller --onedir --console --collect-all customtkinter --add-data "assets;assets" --name "NexusCRM_Diagnostico" app.py
```

## 5. Ubicación y entrega del producto

La compilación principal deja el archivo en `dist/NexusCRM_Enterprise.exe`. `build/` contiene los resultados intermedios y el archivo `.spec` registra la configuración de empaquetado. En la modalidad de una carpeta debe distribuir **toda** la carpeta de `dist`, con sus archivos internos.

Antes de distribuir una nueva versión:

1. Abra el ejecutable generado, sin depender de la terminal de desarrollo.
2. Repita el recorrido de alta, búsqueda, edición, exportación, respaldo y eliminación con datos de prueba.
3. Compruebe el arranque desde una ruta con espacios y desde una cuenta sin permisos de administrador.
4. Verifique la versión de Windows y arquitectura de los equipos destinatarios en un equipo de prueba adecuado.
5. Entregue el ejecutable junto con el manual. Guarde los fuentes, las versiones fijadas y los resultados de verificación de esa entrega.

El empaquetado genera una aplicación, no un instalador con actualizaciones automáticas. Esta entrega tampoco incorpora firma digital comercial. Si su distribución exige firma, instalador o despliegue corporativo, esos procesos deben incorporarse a su canal de publicación.

## 6. Datos permanentes y actualizaciones

El ejecutable guarda los datos fuera del archivo `.exe`, en una carpeta que el usuario puede escribir. Nunca utiliza la carpeta temporal de extracción como almacén permanente.

| Modo | Base de datos |
| --- | --- |
| Ejecución desde fuente | `Sistema_Gestion_Clientes/database/clientes.db` |
| Ejecutable de Windows | `%LOCALAPPDATA%/NexusCRM/database/clientes.db` |
| Ejecutable de macOS | Carpeta personal de datos de NexusCRM en Application Support. |
| Ejecutable de Linux | Carpeta personal de datos de NexusCRM bajo XDG o `.local/share`. |
| Ruta personalizada | `NEXUS_DATA_DIR/database/clientes.db` |

`error_log.txt` se guarda en la carpeta de datos elegida. La pantalla de mantenimiento muestra la ubicación activa. Reemplazar el ejecutable no copia ni borra automáticamente los datos del usuario. Haga un respaldo antes de actualizar.

Para usar una carpeta concreta durante una prueba aislada:

```powershell
# Define una carpeta de datos propia para esta sesión sin mezclarla con la instalación habitual.
$env:NEXUS_DATA_DIR = Join-Path $env:TEMP 'NexusCRM_Prueba'
# Ejecuta la aplicación con la carpeta personalizada de la variable de entorno anterior.
python app.py
# Elimina solo la variable de esta terminal después de cerrar la aplicación; no borra archivos.
Remove-Item Env:NEXUS_DATA_DIR
```

No incluya una base de datos con información de clientes dentro del ejecutable para distribuir el programa. Para trasladar información de una instalación a otra, use los botones de respaldo y restauración.

## 7. macOS y Linux

La aplicación fuente también puede ejecutarse en un Python que incluya Tkinter. En algunas distribuciones de Linux, Tkinter se instala mediante el gestor de paquetes del sistema; compruebe su disponibilidad antes de crear el entorno.

```bash
# Crea un entorno aislado para las dependencias del proyecto usando Python 3.
python3 -m venv venv
# Activa el entorno en la sesión actual de una terminal compatible con bash o zsh.
source venv/bin/activate
# Instala las mismas versiones fijadas en requirements.txt para reproducir el entorno.
python -m pip install -r requirements.txt
# Abre la aplicación modular para comprobar la disponibilidad de Tk y los recursos gráficos.
python app.py
```

Para empaquetar en esos sistemas, use `:` como separador en `--add-data`. Construya y pruebe el producto en el sistema destinatario; la compilación realizada en Windows produce el ejecutable de Windows.

```bash
# Construye en macOS una aplicación de ventana con recursos incluidos y nombre propio.
python -m PyInstaller --onedir --windowed --collect-all customtkinter --add-data "assets:assets" --name "NexusCRM_Enterprise" app.py
# Construye en Linux una carpeta con el ejecutable nativo y sus recursos gráficos.
python -m PyInstaller --onedir --collect-all customtkinter --add-data "assets:assets" --name "NexusCRM_Enterprise" app.py
```

Los dos comandos son alternativas por sistema operativo; ejecute únicamente el que corresponde al suyo. En macOS puede añadir un icono `.icns` y su proceso de firma cuando disponga de esos recursos. La entrega binaria y la verificación local de este proyecto corresponden a Windows; no equivalen a pruebas de distribución en macOS o Linux.
