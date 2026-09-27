# Habilitamos anotaciones diferidas para los resultados de los procesos de comprobación.
from __future__ import annotations
import json  # Leemos la evidencia escrita por aplicaciones sin consola.
import os  # Preparamos un entorno aislado para las rutas persistentes de cada ejecución.
import shutil  # Copiamos únicamente el monolito o ejecutable para comprobar su independencia.
import subprocess  # Abrimos el producto real como proceso separado y comprobamos su terminación.
import sys  # Reutilizamos el intérprete que contiene las dependencias verificadas.
import tempfile  # Aislamos cada primer arranque de las carpetas del usuario.
from pathlib import Path  # Modelamos fuentes, binarios y carpetas temporales de comprobación.
from typing import Any  # Representamos informes con resultados y listas de vistas.

def verify_distribution(include_executable: bool = True) -> list[dict[str, Any]]:  # Comprobamos que las tres entregas abran todas las vistas desde una base vacía.
    root: Path = Path(__file__).resolve().parents[1]  # Resolvemos la raíz del producto independientemente de la terminal.
    variants: list[str] = ["app.py", "main.py"] + (["NexusCRM_Enterprise.exe"] if include_executable else [])  # Seleccionamos las formas de ejecución que deben verificarse.
    reports: list[dict[str, Any]] = []  # Acumulamos evidencia de cada proceso independiente.
    variant: str  # Declaramos el nombre de cada variante de distribución.
    for variant in variants:  # Ejecutamos cada comprobación con datos y directorio de trabajo distintos.
        with tempfile.TemporaryDirectory(prefix="nexus_distribution_") as temporary:  # Limpiamos las bases generadas al terminar cada proceso.
            directory: Path = Path(temporary)  # Fijamos una carpeta que no contiene paquetes del proyecto.
            environment: dict[str, str] = dict(os.environ)  # Conservamos variables del sistema necesarias para ejecutar Tk.
            environment["NEXUS_DATA_DIR"] = str(directory / "data")  # Impedimos tocar la cartera del usuario durante el diagnóstico.
            environment.pop("PYTHONPATH", None)  # Evitamos que una ruta externa oculte dependencias locales no resueltas.
            command: list[str]  # Definimos el comando concreto después de preparar la variante elegida.
            if variant.endswith(".exe"):  # Verificamos el binario desde una carpeta sin Python ni archivos de la aplicación.
                shutil.copy2(root / "dist" / variant, directory / variant)  # Copiamos únicamente el ejecutable standalone que recibirá el usuario.
                command = [str(directory / variant), "--smoke-test"]  # Solicitamos el recorrido real de las cuatro vistas sin consola.
            elif variant == "main.py":  # Comprobamos que el monolito no dependa de core, ui ni assets locales.
                shutil.copy2(root / variant, directory / variant)  # Dejamos un único archivo fuente en la carpeta aislada.
                command = [sys.executable, str(directory / variant), "--smoke-test"]  # Utilizamos solo las dependencias Python instaladas en el entorno.
            else:  # Verificamos también el punto de entrada modular desde un directorio de trabajo ajeno.
                command = [sys.executable, str(root / variant), "--smoke-test"]  # Confirmamos que todas las rutas se resuelven desde el proyecto.
            completed: subprocess.CompletedProcess[str] = subprocess.run(command, cwd=directory, env=environment, capture_output=True, text=True, timeout=45, check=False)  # Detectamos fallos de arranque y bloqueos con un límite explícito.
            if completed.returncode != 0:  # Rechazamos variantes cuyo proceso terminó con error.
                raise RuntimeError(f"{variant}: código {completed.returncode}\n{completed.stderr}")  # Conservamos la causa devuelta por el proceso fallido.
            report: dict[str, Any] = json.loads((directory / "data" / "smoke_result.json").read_text(encoding="utf-8"))  # Exigimos evidencia generada por la propia aplicación.
            if not report["ok"] or set(report["pages"]) != {"dashboard", "register", "manage", "settings"}:  # Comprobamos todas las pantallas y ausencia de errores internos.
                raise RuntimeError(f"{variant}: comprobación incompleta: {report}")  # Evitamos anunciar éxito basándonos solo en el código de salida.
            report["variant"] = variant  # Identificamos la entrega que produjo esta evidencia.
            report.pop("database", None)  # Excluimos rutas temporales que ya no existirán al leer el informe.
            reports.append(report)  # Conservamos únicamente hechos comprobados sobre cada variante.
    return reports  # Permitimos archivar la evidencia en la documentación de entrega.

if __name__ == "__main__":  # Ofrecemos una comprobación reproducible desde la terminal del proyecto.
    print(json.dumps(verify_distribution(include_executable="--source-only" not in sys.argv), ensure_ascii=False, indent=2))  # Emitimos evidencia legible del recorrido modular, monolítico y compilado.
