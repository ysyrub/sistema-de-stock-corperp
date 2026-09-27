# Posponemos las anotaciones para que no creen dependencias circulares con la aplicación.
from __future__ import annotations
# Usamos enlaces parciales para transmitir la página sin capturas tardías de variables.
from functools import partial
# Aceptamos la aplicación mediante su contrato público de navegación.
from typing import Any
# Construimos toda la navegación con controles nativos temáticos.
import customtkinter as ctk
# Reutilizamos los colores y fuentes compartidos entre pantallas.
from ui.theme import ACCENT_PRIMARY, BG_SELECTED, BG_SIDEBAR, BORDER, COLOR_DANGER, COLOR_SUCCESS, COLOR_WARNING, TEXT_PRIMARY, TEXT_SECONDARY, font
# Encapsulamos la navegación para conservarla al cambiar las vistas principales.
class Sidebar(ctk.CTkFrame):
    # Recibimos la aplicación propietaria sin introducir conocimiento del controlador de datos.
    def __init__(self, master: Any, app: Any) -> None:
        # Fijamos una barra lateral de 250 píxeles sin esquinas para cubrir el alto de la ventana.
        super().__init__(master, width=250, corner_radius=0, fg_color=BG_SIDEBAR)
        # Conservamos el contrato de navegación y salida de la ventana raíz.
        self.app: Any = app
        # Evitamos que el contenido altere el ancho de navegación establecido.
        self.grid_propagate(False)
        # Permitimos que la columna de botones ocupe todo el ancho interno.
        self.grid_columnconfigure(0, weight=1)
        # Empujamos el estado de conexión y la salida hacia el borde inferior.
        self.grid_rowconfigure(7, weight=1)
        # Dibujamos un isotipo tipográfico independiente de archivos o fuentes externas.
        ctk.CTkLabel(self, text="N", width=38, height=38, corner_radius=11, fg_color=ACCENT_PRIMARY, text_color=TEXT_PRIMARY, font=font(23, True)).grid(row=0, column=0, sticky="w", padx=24, pady=(28, 0))
        # Mostramos la marca principal solicitada con tipografía destacada.
        ctk.CTkLabel(self, text="NEXUS CRM", text_color=TEXT_PRIMARY, font=font(22, True), anchor="w").grid(row=1, column=0, sticky="w", padx=24, pady=(12, 0))
        # Indicamos la versión distribuida bajo la marca.
        ctk.CTkLabel(self, text="v2.4.0  /  ENTERPRISE", text_color=TEXT_SECONDARY, font=font(10), anchor="w").grid(row=2, column=0, sticky="w", padx=24, pady=(2, 23))
        # Separamos visualmente la marca del menú de trabajo.
        ctk.CTkFrame(self, height=1, fg_color=BORDER).grid(row=3, column=0, sticky="ew", padx=24)
        # Nombramos la agrupación de pantallas sin ocupar espacio de navegación.
        ctk.CTkLabel(self, text="ESPACIO DE TRABAJO", text_color=TEXT_SECONDARY, font=font(10, True), anchor="w").grid(row=4, column=0, sticky="w", padx=24, pady=(23, 10))
        # Colocamos los accesos en un contenedor con relleno uniforme.
        navigation: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        # Hacemos que el menú se ajuste al ancho fijo de la barra.
        navigation.grid(row=5, column=0, sticky="ew", padx=14)
        # La columna única extiende cada botón hasta el mismo borde.
        navigation.grid_columnconfigure(0, weight=1)
        # Conservamos referencias para actualizar el estado activo después de cada navegación.
        self.buttons: dict[str, ctk.CTkButton] = {}
        # Declaramos las páginas reconocidas por la aplicación y sus títulos visibles.
        items: tuple[tuple[str, str], ...] = (("dashboard", "▦   Dashboard / Inicio"), ("register", "+   Registrar cliente"), ("manage", "≡   Gestión de clientes"), ("settings", "⚙   Mantenimiento y BD"))
        # Tipamos los valores recorridos antes de crear los controles de navegación.
        index: int
        # Tipamos el identificador interno y el título de cada página.
        item: tuple[str, str]
        # Construimos los botones en el mismo orden que utiliza el flujo habitual de trabajo.
        for index, item in enumerate(items):
            # Guardamos cada control bajo la clave utilizada por la aplicación al navegar.
            self.buttons[item[0]] = ctk.CTkButton(navigation, text=item[1], height=46, anchor="w", font=font(12, True), corner_radius=9, fg_color="transparent", hover_color=BORDER, text_color=TEXT_SECONDARY, command=partial(app.navigate, item[0]))
            # Dejamos separación suficiente para distinguir acciones próximas con el ratón.
            self.buttons[item[0]].grid(row=index, column=0, sticky="ew", pady=4)
        # Colocamos un recordatorio de privacidad en el espacio inferior del menú.
        ctk.CTkLabel(self, text="TU NEGOCIO. TUS DATOS.\nAlmacenamiento local y privado", justify="left", anchor="w", text_color=TEXT_SECONDARY, font=font(10)).grid(row=8, column=0, sticky="w", padx=24, pady=(8, 20))
        # Separamos las acciones generales de la navegación de pantallas.
        ctk.CTkFrame(self, height=1, fg_color=BORDER).grid(row=9, column=0, sticky="ew", padx=24)
        # Mostramos conexión pendiente hasta que la inicialización termine realmente.
        self.connection_label: ctk.CTkLabel = ctk.CTkLabel(self, text="●  DB: conectando…", anchor="w", text_color=COLOR_WARNING, font=font(10))
        # Situamos la conexión por encima de la salida para que permanezca visible.
        self.connection_label.grid(row=10, column=0, sticky="w", padx=24, pady=(16, 8))
        # Delegamos la confirmación de salida a la ventana propietaria.
        ctk.CTkButton(self, text="↪   Salir del sistema", height=36, anchor="w", fg_color="transparent", hover_color=BORDER, text_color=COLOR_DANGER, font=font(12), command=app.request_close).grid(row=11, column=0, sticky="ew", padx=14, pady=(0, 19))
    # Actualizamos únicamente el estilo del menú cuando cambia la pantalla activa.
    def set_active(self, page: str) -> None:
        # Declaramos cada identificador de página antes de recorrer los botones.
        key: str
        # Declaramos el tipo del control que recibe la actualización visual.
        widget: ctk.CTkButton
        # Ajustamos todos los accesos para garantizar una sola selección visible.
        for key, widget in self.buttons.items():
            # Resaltamos la página actual con un violeta tenue y texto blanco cálido.
            widget.configure(fg_color=BG_SELECTED if key == page else "transparent", text_color=TEXT_PRIMARY if key == page else TEXT_SECONDARY)
    # Reflejamos el resultado real de conexión enviado por la aplicación.
    def set_connected(self, connected: bool) -> None:
        # Usamos texto explícito además del color para no depender de percepción cromática.
        self.connection_label.configure(text="●  DB: Connected (WAL Mode)" if connected else "●  DB: sin conexión", text_color=COLOR_SUCCESS if connected else COLOR_DANGER)
    # Cerramos o abrimos todos los destinos mientras la ventana valida o reemplaza la cartera.
    def set_navigation_enabled(self, enabled: bool) -> None:
        # Declaramos cada botón de pantalla sometido a la barrera global de la aplicación.
        widget: ctk.CTkButton
        # Conservamos disponible la salida general mientras impedimos acceder a registros incompatibles.
        for widget in self.buttons.values():
            # El estado deshabilitado también impide eventos de clic durante la restauración.
            widget.configure(state="normal" if enabled else "disabled")
