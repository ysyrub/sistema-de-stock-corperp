# Conservamos anotaciones de tipos sin acoplar la tabla a sus vistas consumidoras.
from __future__ import annotations
# Importamos las estructuras necesarias para filas heterogéneas y acciones sobre la selección.
from typing import Any, Callable, Optional
# Usamos los controles de tabla y desplazamiento incluidos con Python.
from tkinter import ttk
# Integramos la tabla nativa dentro de un panel CustomTkinter.
import customtkinter as ctk
# Aplicamos los mismos colores y tipografía que en el resto de la aplicación.
from ui.theme import ACCENT_PRIMARY, BG_CARD, BG_INPUT, BG_SELECTED, BORDER, COLOR_SUCCESS, COLOR_WARNING, FONT_FAMILY, TEXT_PRIMARY, TEXT_SECONDARY, display_datetime
# Encapsulamos estilo, selección y representación de filas en un componente reutilizable.
class CustomTable(ctk.CTkFrame):
    # Recibimos una acción de doble clic opcional sin conocer la lógica de edición.
    def __init__(self, master: Any, on_open: Optional[Callable[[], None]] = None) -> None:
        # Creamos un panel rectangular que se integra con la cabecera y pie de gestión.
        super().__init__(master, fg_color=BG_CARD, corner_radius=10)
        # Guardamos la acción que abrirá la fila seleccionada desde la vista propietaria.
        self.on_open: Optional[Callable[[], None]] = on_open
        # La tabla recibe todo el espacio horizontal disponible.
        self.grid_columnconfigure(0, weight=1)
        # La tabla recibe todo el espacio vertical disponible salvo sus barras de desplazamiento.
        self.grid_rowconfigure(0, weight=1)
        # Ajustamos el motor nativo para que acepte colores oscuros de manera consistente en Windows.
        style: ttk.Style = ttk.Style(self)
        # El tema clam respeta las propiedades visuales que el tema nativo de Windows suele ignorar.
        style.theme_use("clam")
        # Configuramos altura cómoda, fuente legible y ausencia de bordes claros en las filas.
        style.configure("Nexus.Treeview", background=BG_INPUT, foreground=TEXT_PRIMARY, fieldbackground=BG_INPUT, borderwidth=0, relief="flat", bordercolor=BG_INPUT, lightcolor=BG_INPUT, darkcolor=BG_INPUT, rowheight=42, font=(FONT_FAMILY, 11))
        # Diferenciamos la cabecera con peso tipográfico y mayor contraste.
        style.configure("Nexus.Treeview.Heading", background=BG_CARD, foreground=TEXT_SECONDARY, relief="flat", bordercolor=BG_CARD, lightcolor=BG_CARD, darkcolor=BG_CARD, padding=(10, 12), font=(FONT_FAMILY, 10, "bold"))
        # La selección conserva texto claro sobre violeta para funcionar con teclado y ratón.
        style.map("Nexus.Treeview", background=[("selected", BG_SELECTED)], foreground=[("selected", TEXT_PRIMARY)])
        # Evitamos que la cabecera cambie a un fondo claro al pasar el ratón.
        style.map("Nexus.Treeview.Heading", background=[("active", BORDER)])
        # Estilizamos ambas barras de desplazamiento para integrarlas en el panel oscuro.
        style.configure("Nexus.Vertical.TScrollbar", background=BORDER, troughcolor=BG_INPUT, bordercolor=BG_INPUT, lightcolor=BORDER, darkcolor=BORDER, arrowcolor=TEXT_SECONDARY, relief="flat", borderwidth=0, gripcount=0)
        # Repetimos el estilo para la orientación horizontal que permite consultar columnas extensas.
        style.configure("Nexus.Horizontal.TScrollbar", background=BORDER, troughcolor=BG_INPUT, bordercolor=BG_INPUT, lightcolor=BORDER, darkcolor=BORDER, arrowcolor=TEXT_SECONDARY, relief="flat", borderwidth=0, gripcount=0)
        # Evitamos colores claros heredados del tema clam al deshabilitar o activar scrollbars.
        style.map("Nexus.Vertical.TScrollbar", background=[("disabled", BG_INPUT), ("active", ACCENT_PRIMARY), ("!active", BORDER)], lightcolor=[("disabled", BG_INPUT), ("!disabled", BORDER)], darkcolor=[("disabled", BG_INPUT), ("!disabled", BORDER)], bordercolor=[("disabled", BG_INPUT), ("!disabled", BG_INPUT)], arrowcolor=[("disabled", BORDER), ("!disabled", TEXT_SECONDARY)])
        # Aplicamos el mismo tratamiento a la barra que desplaza las columnas.
        style.map("Nexus.Horizontal.TScrollbar", background=[("disabled", BG_INPUT), ("active", ACCENT_PRIMARY), ("!active", BORDER)], lightcolor=[("disabled", BG_INPUT), ("!disabled", BORDER)], darkcolor=[("disabled", BG_INPUT), ("!disabled", BORDER)], bordercolor=[("disabled", BG_INPUT), ("!disabled", BG_INPUT)], arrowcolor=[("disabled", BORDER), ("!disabled", TEXT_SECONDARY)])
        # Conservamos el borde oscuro incluso cuando la tabla recibe foco mediante teclado.
        style.map("Nexus.Treeview", bordercolor=[("focus", BG_INPUT), ("!focus", BG_INPUT)], lightcolor=[("focus", BG_INPUT), ("!focus", BG_INPUT)], darkcolor=[("focus", BG_INPUT), ("!focus", BG_INPUT)])
        # Definimos las nueve columnas solicitadas y sus identificadores estables.
        self.columns: tuple[str, ...] = ("id", "codigo", "nombre", "correo", "telefono", "empresa", "categoria", "estado", "registrado")
        # Creamos una tabla con selección única para reducir ambigüedad en operaciones destructivas.
        self.tree: ttk.Treeview = ttk.Treeview(self, columns=self.columns, show="headings", selectmode="browse", style="Nexus.Treeview", takefocus=True)
        # Expandimos la tabla conservando espacio para los scrollbars.
        self.tree.grid(row=0, column=0, sticky="nsew")
        # Configuramos títulos cortos y anchos adecuados al contenido habitual.
        definitions: tuple[tuple[str, str, int], ...] = (("id", "ID", 55), ("codigo", "CÓDIGO", 200), ("nombre", "NOMBRE COMPLETO", 210), ("correo", "CORREO", 230), ("telefono", "TELÉFONO", 145), ("empresa", "EMPRESA", 170), ("categoria", "CATEGORÍA", 120), ("estado", "ESTADO", 110), ("registrado", "REGISTRADO · LOCAL", 175))
        # Declaramos cada definición antes de aplicar su estilo a la tabla.
        definition: tuple[str, str, int]
        # Construimos cabeceras y restricciones de ancho de las columnas visibles.
        for definition in definitions:
            # Alineamos los títulos a la izquierda como sus datos correspondientes.
            self.tree.heading(definition[0], text=definition[1], anchor="w")
            # Permitimos redimensionar columnas con el ratón y desplazarlas horizontalmente.
            self.tree.column(definition[0], width=definition[2], minwidth=45, anchor="w", stretch=False)
        # Conectamos el scrollbar vertical con el desplazamiento de filas de Treeview.
        vertical: ttk.Scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview, style="Nexus.Vertical.TScrollbar")
        # La barra vertical ocupa toda la altura del cuerpo de la tabla.
        vertical.grid(row=0, column=1, sticky="ns")
        # Conectamos el scrollbar horizontal con el desplazamiento de columnas de Treeview.
        horizontal: ttk.Scrollbar = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview, style="Nexus.Horizontal.TScrollbar")
        # La barra horizontal permanece disponible incluso cuando se reduce la ventana.
        horizontal.grid(row=1, column=0, sticky="ew")
        # Sincronizamos la posición de las barras cuando se desplaza la tabla desde el teclado.
        self.tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        # Alternamos tonos de fila para seguir visualmente los datos de un mismo cliente.
        self.tree.tag_configure("even", background=BG_INPUT)
        # Aplicamos un segundo tono apenas elevado a las filas alternas.
        self.tree.tag_configure("odd", background="#202029")
        # Creamos un estado vacío centrado sin insertar filas ficticias en los datos.
        self.empty_label: ctk.CTkLabel = ctk.CTkLabel(self, text="No hay clientes para mostrar.\nRegistra un cliente o ajusta los filtros.", text_color=TEXT_SECONDARY, fg_color=BG_INPUT, font=(FONT_FAMILY, 13), justify="center")
        # Abrimos una fila únicamente cuando el doble clic sucede sobre datos reales.
        self.tree.bind("<Double-1>", self._double_click)
        # Permitimos editar la selección presionando Enter sin necesitar ratón.
        self.tree.bind("<Return>", self._enter)
    # Sustituimos la página visible por datos ya obtenidos en segundo plano.
    def set_rows(self, rows: list[dict[str, Any]], message: str = "No se encontraron clientes.\nPrueba con otra búsqueda o registra el primero.") -> None:
        # Conservamos la selección cuando el cliente sigue presente tras actualizar.
        selected: Optional[int] = self.selected_id()
        # Recuperamos las filas actuales antes de eliminarlas en una sola operación.
        children: tuple[str, ...] = self.tree.get_children()
        # No llamamos a delete sin argumentos para evitar depender de diferencias de Tk.
        if children:
            # Quitamos únicamente los datos visibles y conservamos cabeceras y estilo.
            self.tree.delete(*children)
        # Declaramos el índice de fila para calcular el sombreado alterno.
        index: int
        # Declaramos el registro que se representa en cada fila.
        row: dict[str, Any]
        # Insertamos únicamente la página solicitada para no bloquear la interfaz con miles de widgets.
        for index, row in enumerate(rows):
            # Construimos una tupla de valores planos en el orden de las columnas.
            values: tuple[Any, ...] = (row["id_cliente"], row["codigo_cliente"], f"{row['nombre']} {row['apellido']}", row["correo"], row["telefono"], row["empresa"], row["categoria"], row["estado"], display_datetime(row["fecha_registro"]))
            # Usamos la clave primaria como identificador estable de la fila.
            self.tree.insert("", "end", iid=str(row["id_cliente"]), values=values, tags=("even" if index % 2 == 0 else "odd",))
        # Restauramos la selección si todavía pertenece al conjunto representado.
        if selected is not None and self.tree.exists(str(selected)):
            # La selección estable permite revisar un cliente después de una modificación.
            self.tree.selection_set(str(selected))
        # Ocultamos el aviso vacío cuando tenemos datos reales.
        if rows:
            # Liberamos completamente el área central para que las filas reciban eventos.
            self.empty_label.place_forget()
        # Mostramos una explicación útil cuando la página no tiene clientes.
        else:
            # Permitimos que la vista distinga entre carga y búsqueda sin resultados.
            self.empty_label.configure(text=message)
            # Centramos la explicación en el cuerpo sin alterar la cabecera.
            self.empty_label.place(relx=0.5, rely=0.5, anchor="center")
    # Entregamos la clave primaria seleccionada sin exponer valores de presentación.
    def selected_id(self) -> Optional[int]:
        # Consultamos la selección única configurada para la tabla.
        selection: tuple[str, ...] = self.tree.selection()
        # Devolvemos ausencia explícita cuando no existe una fila seleccionada.
        return int(selection[0]) if selection else None
    # Traducimos un doble clic sobre una fila a la acción de apertura del propietario.
    def _double_click(self, event: Any) -> None:
        # Ignoramos dobles clics sobre cabeceras o zonas vacías de la tabla.
        if self.tree.identify_region(event.x, event.y) == "cell" and self.on_open is not None:
            # Delegamos la consulta y el modal de edición a la vista de gestión.
            self.on_open()
    # Traducimos Enter a la misma acción que el doble clic.
    def _enter(self, event: Any) -> None:
        # Exigimos una selección real antes de intentar editar.
        if self.selected_id() is not None and self.on_open is not None:
            # Reutilizamos el flujo de edición para mantener las mismas validaciones.
            self.on_open()
