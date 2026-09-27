# Utilizamos rutas estables para generar recursos sin depender del directorio actual.
from pathlib import Path
from PIL import Image, ImageDraw  # Dibujamos el isotipo geométrico y exportamos formatos nativos de Windows.

def make_assets() -> None:  # Creamos un icono reproducible sin archivos gráficos descargados.
    root: Path = Path(__file__).resolve().parents[1] / "assets"  # Elegimos el directorio de recursos del proyecto.
    root.mkdir(parents=True, exist_ok=True)  # Garantizamos la existencia del contenedor antes de escribir.
    (root / "icons").mkdir(exist_ok=True)  # Conservamos la estructura de iconos solicitada.
    logo: Image.Image = Image.new("RGBA", (256, 256), (0, 0, 0, 0))  # Preparamos un lienzo transparente de alta resolución.
    drawing: ImageDraw.ImageDraw = ImageDraw.Draw(logo)  # Asociamos las primitivas geométricas al recurso.
    drawing.rounded_rectangle((8, 8, 248, 248), radius=56, fill="#16161A")  # Construimos un fondo oscuro adecuado al escritorio.
    drawing.rounded_rectangle((24, 24, 232, 232), radius=44, fill="#6C5CE7")  # Aplicamos el acento de marca con un contorno limpio.
    drawing.line([(72, 183), (72, 73), (184, 183), (184, 73)], fill="#FFFFF0", width=23, joint="curve")  # Dibujamos una N reconocible incluso en tamaños pequeños.
    logo.save(root / "icons" / "nexus.png")  # Conservamos el isotipo PNG para documentación y accesos visuales.
    logo.save(root / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])  # Generamos todas las escalas que Windows necesita para el ejecutable.

if __name__ == "__main__":  # Ofrecemos una regeneración explícita durante el desarrollo.
    make_assets()  # Escribimos los recursos desde su definición geométrica reproducible.
