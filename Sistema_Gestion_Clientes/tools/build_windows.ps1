# Detenemos la compilación ante un error de PowerShell para no anunciar un resultado incompleto.
$ErrorActionPreference = 'Stop'
# Localizamos el proyecto desde esta herramienta, incluso cuando se invoca desde otra carpeta.
$ProjectRoot = Split-Path -Parent $PSScriptRoot
# Conservamos la carpeta del usuario y trabajamos temporalmente dentro del proyecto.
Push-Location -LiteralPath $ProjectRoot
# Garantizamos que la carpeta original se recupere al finalizar o fallar la compilación.
try {
    # Utilizamos el intérprete aislado que contiene exactamente las dependencias verificadas.
    $PythonExe = Join-Path $ProjectRoot 'venv\Scripts\python.exe'
    # Regeneramos el icono a partir de su geometría versionada.
    & $PythonExe tools\make_assets.py
    # Detenemos el proceso si no se generaron correctamente los recursos.
    if ($LASTEXITCODE -ne 0) { throw 'No se pudieron generar los recursos.' }
    # Sincronizamos la alternativa de un archivo con los mismos módulos que se distribuirán.
    & $PythonExe tools\build_monolith.py
    # Evitamos compilar si se detectaron dependencias incompatibles o sintaxis incorrecta.
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo generar main.py.' }
    # Incluimos fuentes, temas y recursos de CustomTkinter en un ejecutable nativo sin consola.
    & $PythonExe -m PyInstaller --noconfirm --onefile --windowed --name NexusCRM_Enterprise --icon assets/icon.ico --collect-all customtkinter --add-data 'assets;assets' app.py
    # Comunicamos explícitamente el fallo de la herramienta de empaquetado.
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller no pudo completar la compilación.' }
    # Mostramos la ubicación concreta del producto listo para comprobar y distribuir.
    Write-Output (Join-Path $ProjectRoot 'dist\NexusCRM_Enterprise.exe')
# Restauramos siempre el entorno de trabajo de quien ejecutó el script.
} finally {
    # Retornamos a la carpeta anterior sin modificar variables persistentes de la sesión.
    Pop-Location
# Cerramos el bloque de limpieza garantizada.
}
