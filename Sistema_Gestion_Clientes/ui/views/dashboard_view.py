# Posponemos las anotaciones para evitar importar la aplicación propietaria desde las vistas.
from __future__ import annotations
# Creamos callbacks de navegación que conservan una página fija.
from functools import partial
# Permitimos que las métricas combinen números, categorías y actividades.
from typing import Any
# Dibujamos tarjetas y gráficos sencillos con controles nativos escalables.
import customtkinter as ctk
# Mostramos fallos reales de consulta mediante el mismo modal que el resto del sistema.
from ui.components.dialogs import show_error
# Reutilizamos tokens visuales y formato de importes en todas las métricas.
from ui.theme import ACCENT_PRIMARY, BG_CARD, BG_MAIN, BORDER, CATEGORIES, COLOR_SUCCESS, COLOR_WARNING, TEXT_PRIMARY, TEXT_SECONDARY, amount, button, display_datetime, font, page_header
# Representamos indicadores sin incorporar lógica de consultas en la capa visual.
class DashboardView(ctk.CTkFrame):
    # Creamos un tablero que permanece utilizable en el tamaño mínimo de ventana.
    def __init__(self, master: ctk.CTkFrame, app: Any) -> None:
        # El marco exterior conserva el fondo principal sin esquinas añadidas.
        super().__init__(master, fg_color=BG_MAIN, corner_radius=0)
        # Conservamos el contrato de la aplicación para navegar y pedir datos.
        self.app: Any = app
        # Identificamos la consulta más reciente para descartar respuestas atrasadas.
        self.request_version: int = 0
        # Registramos el número actual de columnas para evitar redistribuciones innecesarias.
        self.card_columns: int = 0
        # El contenido desplazable utiliza todo el ancho del contenedor.
        self.grid_columnconfigure(0, weight=1)
        # La región de trabajo se expande al maximizar la ventana.
        self.grid_rowconfigure(0, weight=1)
        # Habilitamos desplazamiento vertical para conservar todo el tablero a 1024 por 600.
        scroll: ctk.CTkScrollableFrame = ctk.CTkScrollableFrame(self, fg_color=BG_MAIN, corner_radius=0, scrollbar_button_color=BORDER)
        # El área desplazable cubre la vista completa.
        scroll.grid(row=0, column=0, sticky="nsew")
        # Permitimos que las secciones del tablero crezcan juntas.
        scroll.grid_columnconfigure(0, weight=1)
        # Introducimos el estado de la cartera antes de las cifras.
        page_header(scroll, "VISTA GENERAL", "Tu negocio, en perspectiva", "Cada relación cuenta. Aquí tienes el pulso de tu cartera.").grid(row=0, column=0, sticky="ew", padx=24, pady=(24, 20))
        # Agrupamos el indicador de privacidad y la acción de alta en una franja breve.
        welcome: ctk.CTkFrame = ctk.CTkFrame(scroll, fg_color="transparent")
        # Situamos la franja entre el encabezado y las tarjetas.
        welcome.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 20))
        # El texto explicativo toma el espacio libre entre el borde y la acción.
        welcome.grid_columnconfigure(0, weight=1)
        # Indicamos que el tablero muestra información persistida en el propio equipo.
        self.overview_label: ctk.CTkLabel = ctk.CTkLabel(welcome, text="●  Datos locales · información actualizada al abrir", text_color=COLOR_SUCCESS, font=font(11), anchor="w")
        # Alineamos el indicador con el resto del contenido.
        self.overview_label.grid(row=0, column=0, sticky="w")
        # Facilitamos el paso de revisar métricas a registrar una nueva relación.
        button(welcome, "+  Nuevo cliente", partial(app.navigate, "register"), width=150).grid(row=0, column=1)
        # Creamos un contenedor que adaptará sus columnas al ancho real disponible.
        self.metrics_frame: ctk.CTkFrame = ctk.CTkFrame(scroll, fg_color="transparent")
        # Las tarjetas se expanden sin imponer un ancho mínimo artificial.
        self.metrics_frame.grid(row=2, column=0, sticky="ew", padx=19, pady=(0, 18))
        # Conservamos cada tarjeta para reubicarla sin reconstruir controles.
        self.cards: list[ctk.CTkFrame] = []
        # Conservamos etiquetas numéricas separadas de sus descripciones.
        self.values: dict[str, ctk.CTkLabel] = {}
        # Conservamos subtítulos para mostrar desglose de estados y presupuesto.
        self.notes: dict[str, ctk.CTkLabel] = {}
        # Definimos las métricas pedidas y un acento visual semántico para cada una.
        specs: tuple[tuple[str, str, str, str], ...] = (("total", "CLIENTES TOTALES", "Tu cartera completa", ACCENT_PRIMARY), ("active", "CLIENTES ACTIVOS", "0 inactivos · 0 en espera", COLOR_SUCCESS), ("premium_budget", "PRESUPUESTO PREMIUM", "VIP + Corporativo", COLOR_WARNING), ("recent_count", "NUEVAS CONEXIONES", "En los últimos 30 días", "#74B9FF"))
        # Declaramos cada especificación antes de construir la tarjeta correspondiente.
        spec: tuple[str, str, str, str]
        # Creamos una tarjeta completa por cada indicador.
        for spec in specs:
            # El panel elevado usa el mismo radio que los formularios.
            card: ctk.CTkFrame = ctk.CTkFrame(self.metrics_frame, fg_color=BG_CARD, corner_radius=13, height=140)
            # El ancho se establece mediante grid y el alto mantiene las tarjetas uniformes.
            card.grid_propagate(False)
            # Permitimos que textos y cifras se adapten al espacio de la tarjeta.
            card.grid_columnconfigure(0, weight=1)
            # Una línea de color identifica la naturaleza del indicador sin recargar el diseño.
            ctk.CTkFrame(card, height=3, fg_color=spec[3], corner_radius=1).grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 10))
            # Mostramos un título breve en mayúsculas para mejorar la lectura por exploración.
            ctk.CTkLabel(card, text=spec[1], text_color=TEXT_SECONDARY, font=font(10, True), anchor="w").grid(row=1, column=0, sticky="w", padx=18)
            # Inicializamos la cifra con un indicador de carga que nunca aparenta ser un dato real.
            self.values[spec[0]] = ctk.CTkLabel(card, text="—", text_color=TEXT_PRIMARY, font=font(27 if spec[0] != "premium_budget" else 22, True), anchor="w")
            # Destacamos la cifra principal con espacio suficiente sobre su explicación.
            self.values[spec[0]].grid(row=2, column=0, sticky="w", padx=18, pady=(2, 0))
            # Añadimos contexto para interpretar correctamente el valor.
            self.notes[spec[0]] = ctk.CTkLabel(card, text=spec[2], text_color=TEXT_SECONDARY, font=font(10), anchor="w")
            # Situamos la explicación bajo el valor y mantenemos un margen inferior estable.
            self.notes[spec[0]].grid(row=3, column=0, sticky="w", padx=18, pady=(0, 12))
            # Registramos la tarjeta para el ajuste automático de columnas.
            self.cards.append(card)
        # Escuchamos cambios reales de tamaño para mostrar cuatro o dos tarjetas por fila.
        self.metrics_frame.bind("<Configure>", self._layout_cards)
        # Construimos dos paneles inferiores con proporción favorable al historial.
        lower: ctk.CTkFrame = ctk.CTkFrame(scroll, fg_color="transparent")
        # Extendemos la sección inferior bajo las métricas.
        lower.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 24))
        # El historial recibe mayor proporción del ancho que la distribución por categoría.
        lower.grid_columnconfigure(0, weight=3, uniform="lower")
        # La distribución conserva un ancho suficiente para sus nombres completos.
        lower.grid_columnconfigure(1, weight=2, uniform="lower")
        # Creamos el panel de las cinco actividades más recientes.
        activity_panel: ctk.CTkFrame = ctk.CTkFrame(lower, fg_color=BG_CARD, corner_radius=13)
        # Alineamos el panel de actividad con su panel vecino.
        activity_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        # Permitimos que las filas de actividad ocupen todo su panel.
        activity_panel.grid_columnconfigure(0, weight=1)
        # Mostramos el título de la sección de auditoría.
        ctk.CTkLabel(activity_panel, text="Actividad reciente", text_color=TEXT_PRIMARY, font=font(16, True), anchor="w").grid(row=0, column=0, sticky="w", padx=20, pady=(19, 0))
        # Aclaramos el alcance del historial mostrado.
        ctk.CTkLabel(activity_panel, text="Los últimos 5 movimientos · hora local", text_color=TEXT_SECONDARY, font=font(11), anchor="w").grid(row=1, column=0, sticky="w", padx=20, pady=(2, 12))
        # Conservamos un contenedor reemplazable para actualizar las acciones recientes.
        self.activity_body: ctk.CTkFrame = ctk.CTkFrame(activity_panel, fg_color="transparent", height=245)
        # Extendemos el cuerpo de actividad con márgenes internos uniformes.
        self.activity_body.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 20))
        # Hacemos que los mensajes individuales ocupen todo el ancho disponible.
        self.activity_body.grid_columnconfigure(0, weight=1)
        # Creamos el panel visual de distribución de la cartera.
        categories_panel: ctk.CTkFrame = ctk.CTkFrame(lower, fg_color=BG_CARD, corner_radius=13)
        # Ubicamos la distribución a la derecha del historial.
        categories_panel.grid(row=0, column=1, sticky="nsew")
        # Las barras de categoría crecen con el ancho de su panel.
        categories_panel.grid_columnconfigure(0, weight=1)
        # Titulamos el gráfico para indicar qué cuentan sus barras.
        ctk.CTkLabel(categories_panel, text="Tu cartera", text_color=TEXT_PRIMARY, font=font(16, True), anchor="w").grid(row=0, column=0, sticky="w", padx=20, pady=(19, 0))
        # Aclaramos que el gráfico distribuye clientes por categoría.
        ctk.CTkLabel(categories_panel, text="Distribución por categoría", text_color=TEXT_SECONDARY, font=font(11), anchor="w").grid(row=1, column=0, sticky="w", padx=20, pady=(2, 12))
        # Conservamos barras y etiquetas para modificar datos sin reconstruir el gráfico.
        self.category_widgets: dict[str, tuple[ctk.CTkLabel, ctk.CTkProgressBar]] = {}
        # Declaramos el índice que determina la posición vertical de cada categoría.
        index: int
        # Declaramos el nombre de categoría procedente de la configuración compartida.
        category: str
        # Construimos cuatro barras de distribución siempre presentes, incluso con la base vacía.
        for index, category in enumerate(CATEGORIES):
            # Mostramos el nombre y el recuento en una sola línea legible.
            label: ctk.CTkLabel = ctk.CTkLabel(categories_panel, text=f"{category}   0", text_color=TEXT_PRIMARY, font=font(12), anchor="w")
            # Espaciamos las etiquetas para agrupar cada una con su barra.
            label.grid(row=index * 2 + 2, column=0, sticky="ew", padx=20, pady=(10, 2))
            # La barra horizontal expresa una proporción sin depender de una biblioteca de gráficos.
            bar: ctk.CTkProgressBar = ctk.CTkProgressBar(categories_panel, height=5, fg_color=BORDER, progress_color=ACCENT_PRIMARY if index % 2 == 0 else COLOR_SUCCESS)
            # Extendemos cada barra a todo el ancho útil del panel.
            bar.grid(row=index * 2 + 3, column=0, sticky="ew", padx=20, pady=(0, 10))
            # Una base todavía no consultada comienza sin relleno.
            bar.set(0)
            # Registramos ambos widgets para futuras actualizaciones de datos.
            self.category_widgets[category] = (label, bar)
        # Mostramos un mensaje temporal hasta completar la primera lectura real.
        self._render_activity([])
    # Adaptamos las tarjetas al ancho de pantalla sin comprimir números o títulos.
    def _layout_cards(self, event: Any) -> None:
        # Las ventanas estrechas utilizan dos filas para mantener legibilidad.
        columns: int = 4 if event.width >= 830 else 2
        # Evitamos recalcular la cuadrícula si no cambia la distribución necesaria.
        if columns == self.card_columns:
            # Ajustamos cifras largas cuando cambia el ancho aunque se conserve el número de columnas.
            self._fit_metric_values()
            # Terminamos sin provocar nuevos eventos de geometría innecesarios.
            return
        # Guardamos el número de columnas para posteriores cambios de tamaño.
        self.card_columns = columns
        # Declaramos el índice de columna que configuramos.
        index: int
        # Reiniciamos pesos para que las columnas de una distribución anterior no consuman espacio.
        for index in range(4):
            # Sólo las columnas utilizadas reciben peso flexible.
            self.metrics_frame.grid_columnconfigure(index, weight=1 if index < columns else 0, uniform="metrics" if index < columns else "")
        # Declaramos la tarjeta que vamos a recolocar.
        card: ctk.CTkFrame
        # Recolocamos widgets existentes conservando sus datos y propiedades.
        for index, card in enumerate(self.cards):
            # Calculamos fila y columna a partir de la distribución actual.
            card.grid(row=index // columns, column=index % columns, sticky="ew", padx=5, pady=5)
        # Ajustamos también la tipografía al pasar entre distribuciones de dos y cuatro columnas.
        self._fit_metric_values()
    # Reducimos sólo las cifras que exceden el ancho útil para preservar importes completos sin recorte.
    def _fit_metric_values(self) -> None:
        # Calculamos el espacio interior considerando separación entre tarjetas y sus márgenes.
        available: int = max(100, self.metrics_frame.winfo_width() // max(1, self.card_columns) - 46)
        # Declaramos la clave de la métrica que vamos a medir.
        key: str
        # Declaramos la etiqueta numérica que puede necesitar una fuente menor.
        label: ctk.CTkLabel
        # Medimos todas las cifras para admitir también carteras con grandes recuentos.
        for key, label in self.values.items():
            # Partimos del tamaño previsto por la jerarquía visual de la tarjeta.
            size: int = 22 if key == "premium_budget" else 27
            # Creamos una fuente escalable cuya medición corresponde al texto realmente mostrado.
            candidate: ctk.CTkFont = font(size, True)
            # Leemos el texto ya formateado con separadores locales y decimales completos.
            value: str = str(label.cget("text"))
            # Reducimos el tamaño hasta que el contenido quepa sin alterar su precisión.
            while size > 11 and candidate.measure(value) > available:
                # Reducimos gradualmente para mantener la cifra tan legible como permita el espacio.
                size -= 1
                # Actualizamos la fuente antes de volver a medir el texto.
                candidate.configure(size=size)
            # Aplicamos la fuente ajustada sin abreviar el presupuesto ni ocultar decimales.
            label.configure(font=candidate)
    # Solicitamos métricas actualizadas al abrir la pantalla o después de restaurar un respaldo.
    def refresh(self) -> None:
        # Incrementamos el identificador para invalidar consultas anteriores todavía pendientes.
        self.request_version += 1
        # Conservamos una copia del identificador asociado a esta solicitud concreta.
        version: int = self.request_version
        # Informamos de la lectura sin ocultar datos previos mientras se actualizan.
        self.overview_label.configure(text="●  Actualizando información…", text_color=TEXT_SECONDARY)
        # Ejecutamos la agregación fuera del hilo de interfaz y recibimos el resultado en Tk.
        self.app.run_task(self.app.controller.dashboard, partial(self._render, version), partial(self._failed, version))
    # Aplicamos únicamente el resultado de la solicitud más reciente.
    def _render(self, version: int, data: dict[str, Any]) -> None:
        # Rechazamos respuestas antiguas cuando una actualización más nueva ya fue pedida.
        if version != self.request_version:
            # Evitamos que el tablero retroceda a un estado anterior de los datos.
            return
        # Declaramos cada clave de indicador almacenada en los widgets.
        key: str
        # Declaramos la etiqueta numérica que recibe el valor actualizado.
        label: ctk.CTkLabel
        # Actualizamos todas las cifras con datos procedentes del controlador.
        for key, label in self.values.items():
            # Los presupuestos requieren decimales y los recuentos necesitan enteros legibles.
            label.configure(text=amount(float(data.get(key, 0))) if key == "premium_budget" else f"{int(data.get(key, 0)):,}".replace(",", "."))
        # Añadimos el desglose complementario al indicador de clientes activos.
        self.notes["active"].configure(text=f"{data.get('inactive', 0)} inactivos · {data.get('waiting', 0)} en espera")
        # Verificamos que las cifras recién recibidas quepan completas en sus tarjetas.
        self._fit_metric_values()
        # Actualizamos las cinco acciones más recientes usando datos de auditoría.
        self._render_activity(data.get("activities", []))
        # Evitamos dividir por cero cuando todavía no se registraron clientes.
        total: int = max(1, int(data.get("total", 0)))
        # Leemos el recuento por categoría preparado por el controlador.
        categories: dict[str, int] = data.get("categories", {})
        # Declaramos la categoría que representa cada conjunto de widgets.
        category: str
        # Declaramos la pareja de etiqueta y barra que vamos a actualizar.
        widgets: tuple[ctk.CTkLabel, ctk.CTkProgressBar]
        # Actualizamos todas las categorías para reflejar también valores que volvieron a cero.
        for category, widgets in self.category_widgets.items():
            # Mostramos recuento exacto junto al nombre de categoría.
            widgets[0].configure(text=f"{category}   {categories.get(category, 0)}")
            # Rellenamos la barra proporcionalmente al tamaño total de la cartera.
            widgets[1].set(categories.get(category, 0) / total)
        # Confirmamos visualmente que la información ya corresponde a una lectura completada.
        self.overview_label.configure(text="●  Datos locales · información actualizada", text_color=COLOR_SUCCESS)
    # Reconstruimos solamente las cinco filas breves de auditoría que cambian al refrescar.
    def _render_activity(self, activities: list[dict[str, Any]]) -> None:
        # Declaramos los controles anteriores antes de retirarlos del contenedor.
        child: Any
        # Eliminamos filas previas para evitar duplicar eventos visuales después de refrescar.
        for child in self.activity_body.winfo_children():
            # Destruimos únicamente controles de actividad y conservamos el panel exterior.
            child.destroy()
        # Una base vacía recibe una explicación útil y una invitación a comenzar.
        if not activities:
            # Mostramos una bienvenida sin fabricar registros de auditoría inexistentes.
            ctk.CTkLabel(self.activity_body, text="Tu historia comienza aquí", font=font(16, True), text_color=TEXT_PRIMARY, anchor="w").grid(row=0, column=0, sticky="w", pady=(42, 8))
            # Indicamos qué acción hará aparecer contenido real en este panel.
            ctk.CTkLabel(self.activity_body, text="Registra tu primer cliente y sus movimientos\naparecerán en este espacio.", justify="left", font=font(12), text_color=TEXT_SECONDARY, anchor="w").grid(row=1, column=0, sticky="w", pady=(0, 44))
            # Terminamos porque no existen actividades que representar.
            return
        # Declaramos el número de fila que corresponde a cada actividad.
        index: int
        # Declaramos el registro heterogéneo procedente del historial.
        activity: dict[str, Any]
        # Respetamos el límite de cinco movimientos solicitado para el tablero.
        for index, activity in enumerate(activities[:5]):
            # Creamos una fila visual independiente para separar acciones consecutivas.
            row: ctk.CTkFrame = ctk.CTkFrame(self.activity_body, fg_color="transparent")
            # Extendemos la fila y mantenemos una separación vertical discreta.
            row.grid(row=index, column=0, sticky="ew", pady=(0, 8))
            # El texto descriptivo dispone del ancho completo de su fila.
            row.grid_columnconfigure(0, weight=1)
            # Traducimos el tipo de auditoría a una etiqueta amigable y predecible.
            action: str = {"CREACION": "Nuevo cliente", "ACTUALIZACION": "Datos actualizados", "ELIMINACION": "Cliente eliminado"}.get(str(activity.get("tipo_accion", "")), "Movimiento")
            # Mostramos acción y fecha en una línea con jerarquía superior.
            ctk.CTkLabel(row, text=f"{action}  ·  {display_datetime(activity.get('fecha', ''))}", text_color=TEXT_PRIMARY, font=font(11, True), anchor="w").grid(row=0, column=0, sticky="w")
            # Limitamos el ancho del detalle para que nunca ensanche el panel por texto largo.
            ctk.CTkLabel(row, text=str(activity.get("descripcion", "")), text_color=TEXT_SECONDARY, font=font(11), anchor="w", justify="left", wraplength=320).grid(row=1, column=0, sticky="w")
    # Informamos un fallo de consulta sin presentar cifras incompletas como actualizadas.
    def _failed(self, version: int, error: Exception) -> None:
        # Ignoramos fallos de solicitudes superadas por una actualización posterior.
        if version == self.request_version:
            # Indicamos que los valores previos pueden requerir una nueva lectura.
            self.overview_label.configure(text="●  No se pudo actualizar el panel", text_color=COLOR_WARNING)
            # Mostramos la explicación concreta del controlador de datos.
            self.app.handle_error(error)
