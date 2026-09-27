# Utilizamos rutas explícitas para preparar una entrega que no incluya información de clientes.
from pathlib import Path
import hashlib  # Calculamos huellas de los productos para comprobar su integridad al copiarlos.
import zipfile  # Creamos un archivo distribuible que conserva la estructura del proyecto.

def package_release() -> Path:  # Agrupamos únicamente fuentes, documentación, recursos y el ejecutable verificado.
    root: Path = Path(__file__).resolve().parents[1]  # Localizamos los productos desde la herramienta de entrega.
    destination: Path = root / "dist" / "NexusCRM_Enterprise_Entrega.zip"  # Situamos el paquete junto al ejecutable de Windows.
    files: list[Path] = [root / "app.py", root / "main.py", root / "README.md", root / "requirements.txt", root / ".gitignore", root / "dist" / "NexusCRM_Enterprise.exe"]  # Enumeramos explícitamente los archivos de la raíz que forman parte de la entrega.
    folder: str  # Declaramos el nombre de cada directorio permitido dentro del paquete.
    for folder in ("core", "ui", "tools", "tests", "docs", "assets"):  # Excluimos base de datos, entorno virtual, temporales y registros del usuario.
        files.extend(path for path in (root / folder).rglob("*") if path.is_file() and path.suffix in (".py", ".ps1", ".md", ".txt", ".png", ".ico") and "__pycache__" not in path.parts)  # Admitimos solamente formatos propios del proyecto revisado.
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:  # Cerramos correctamente la estructura ZIP antes de calcular su huella.
        path: Path  # Declaramos cada archivo que se copiará a la entrega.
        for path in sorted(files):  # Conservamos un orden estable para facilitar inspección y comparación.
            archive.write(path, Path("Sistema_Gestion_Clientes") / path.relative_to(root))  # Mantenemos las rutas que utilizan módulos, guías y herramientas.
    checksums: list[str] = []  # Reunimos huellas de los tres productos que puede copiar el usuario.
    for path in (root / "dist" / "NexusCRM_Enterprise.exe", root / "main.py", destination):  # Comprobamos el binario, los fuentes autónomos y el paquete completo.
        checksums.append(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name)  # Asociamos cada huella al nombre exacto del producto entregado.
    (root / "dist" / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n", encoding="utf-8")  # Permitimos verificar integridad después de descargar o trasladar los archivos.
    return destination  # Devolvemos una ruta concreta que puede abrirse o compartirse.

if __name__ == "__main__":  # Generamos el paquete solamente mediante una invocación explícita.
    print(package_release())  # Mostramos el archivo de entrega que acaba de cerrarse correctamente.
