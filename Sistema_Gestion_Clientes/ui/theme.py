# Conservamos las anotaciones como referencias para facilitar el desacoplamiento entre widgets.
from __future__ import annotations
# Interpretamos marcas UTC de SQLite y las presentamos en la zona horaria del equipo.
from datetime import datetime, timezone
# Importamos tipos para describir propietarios de widgets sin acoplarlos a una ventana concreta.
from typing import Any, Callable
# Importamos la biblioteca nativa elegida para todos los controles de la aplicación.
import customtkinter as ctk
# Definimos el fondo profundo solicitado para el área principal de trabajo.
BG_MAIN: str = "#0F0F12"
# Diferenciamos la navegación persistente con un fondo metálico oscuro.
BG_SIDEBAR: str = "#16161A"
# Elevamos visualmente los paneles sobre el fondo principal sin depender de sombras del sistema.
BG_CARD: str = "#24242E"
# Centralizamos el violeta de las acciones principales para mantener coherencia entre vistas.
ACCENT_PRIMARY: str = "#6C5CE7"
# Oscurecemos el acento durante la interacción para ofrecer respuesta visual inmediata.
ACCENT_HOVER: str = "#5B4BC4"
# Elegimos blanco cálido para el contenido prioritario.
TEXT_PRIMARY: str = "#FFFFF0"
# Reservamos el gris claro para explicaciones y metadatos.
TEXT_SECONDARY: str = "#A0A0B2"
# Identificamos operaciones exitosas y estados activos con verde esmeralda.
COLOR_SUCCESS: str = "#00B894"
# Identificamos eliminaciones y errores mediante rojo de alto contraste.
COLOR_DANGER: str = "#FF7675"
# Identificamos estados pendientes y advertencias mediante ámbar.
COLOR_WARNING: str = "#FDCB6E"
# Separamos superficies contiguas mediante un borde discreto.
BORDER: str = "#34343F"
# Unificamos el fondo de los campos para distinguirlos del panel que los contiene.
BG_INPUT: str = "#1A1A22"
# Ofrecemos un violeta tenue para selecciones persistentes de navegación y tabla.
BG_SELECTED: str = "#30294E"
# Compartimos las categorías válidas para evitar valores diferentes entre formularios y filtros.
CATEGORIES: tuple[str, ...] = ("Standard", "VIP", "Corporativo", "Frecuente")
# Compartimos los tres estados admitidos por el modelo relacional.
STATUSES: tuple[str, ...] = ("Activo", "Inactivo", "En Espera")
# Definimos la tipografía del sistema utilizada por todos los controles.
FONT_FAMILY: str = "Segoe UI"
# Creamos fuentes en el hilo gráfico después de inicializar la ventana raíz.
def font(size: int = 13, bold: bool = False) -> ctk.CTkFont:
    # Devolvemos una fuente escalable para respetar el ajuste de pantalla de Windows.
    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight="bold" if bold else "normal")
# Construimos encabezados consistentes con un identificador discreto y una descripción clara.
def page_header(master: Any, section: str, title: str, description: str) -> ctk.CTkFrame:
    # El encabezado transparente hereda el fondo para no añadir paneles innecesarios.
    header: ctk.CTkFrame = ctk.CTkFrame(master, fg_color="transparent")
    # Alineamos las etiquetas a la izquierda y permitimos que el texto use el ancho disponible.
    header.grid_columnconfigure(0, weight=1)
    # Mostramos la sección en mayúsculas para orientar rápidamente al usuario.
    ctk.CTkLabel(header, text=section.upper(), text_color=ACCENT_PRIMARY, font=font(11, True), anchor="w").grid(row=0, column=0, sticky="w")
    # Mostramos el título con jerarquía tipográfica suficiente sin ocupar demasiado espacio.
    ctk.CTkLabel(header, text=title, text_color=TEXT_PRIMARY, font=font(28, True), anchor="w").grid(row=1, column=0, sticky="w", pady=(4, 5))
    # Explicamos brevemente la finalidad de la pantalla antes de los controles.
    ctk.CTkLabel(header, text=description, text_color=TEXT_SECONDARY, font=font(12), anchor="w").grid(row=2, column=0, sticky="w")
    # Entregamos el contenedor para que cada vista decida dónde ubicarlo.
    return header
# Centralizamos los botones para que todos tengan el mismo tamaño y retroalimentación visual.
def button(master: Any, text: str, command: Callable[[], None], secondary: bool = False, danger: bool = False, width: int = 150) -> ctk.CTkButton:
    # Las acciones destructivas emplean un fondo suave y texto rojo para no competir con la acción principal.
    foreground: str = "#392729" if danger else BG_CARD if secondary else ACCENT_PRIMARY
    # El hover respeta la semántica de cada acción y aumenta su visibilidad.
    hover: str = "#513035" if danger else BORDER if secondary else ACCENT_HOVER
    # Devolvemos un botón con área de interacción amplia y bordes suaves.
    return ctk.CTkButton(master, text=text, command=command, width=width, height=40, corner_radius=9, fg_color=foreground, hover_color=hover, text_color=COLOR_DANGER if danger else TEXT_PRIMARY, font=font(12, True), border_width=1 if secondary else 0, border_color=BORDER)
# Damos formato legible a un presupuesto sin asumir una moneda que el usuario no configuró.
def amount(value: float) -> str:
    # Usamos separadores locales visuales y conservamos siempre dos decimales.
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
# Convertimos fechas persistidas en UTC a una representación local legible para el usuario.
def display_datetime(value: Any) -> str:
    # Una fecha vacía se representa explícitamente sin inventar un momento de registro.
    if not value:
        # El guion comunica ausencia de información sin alterar la estructura de las filas.
        return "—"
    # Protegemos el renderizado ante fechas heredadas que no respeten el formato esperado.
    try:
        # Admitimos el formato SQLite y los formatos ISO con zona horaria explícita.
        timestamp: datetime = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        # SQLite CURRENT_TIMESTAMP entrega UTC sin añadir un sufijo de zona.
        if timestamp.tzinfo is None:
            # Asociamos UTC antes de convertir para evitar interpretar la marca como hora local.
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        # Mostramos día, mes, año y hora según la zona configurada en el equipo.
        return timestamp.astimezone().strftime("%d/%m/%Y %H:%M")
    # Las fechas mal formadas no deben impedir que el usuario consulte el resto de su cartera.
    except (TypeError, ValueError, OverflowError):
        # Indicamos la anomalía con un texto claro en el lugar de la fecha.
        return "Fecha no disponible"
