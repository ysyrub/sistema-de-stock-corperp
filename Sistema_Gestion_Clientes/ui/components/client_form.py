# Conservamos anotaciones de tipos sin crear dependencias circulares con las vistas.
from __future__ import annotations
# Tipamos datos mixtos provenientes de SQLite y propietarios gráficos reutilizables.
from typing import Any
# Construimos el formulario con desplazamiento nativo para pantallas pequeñas.
import customtkinter as ctk
# Compartimos las categorías, estados y tokens de diseño del sistema.
from ui.theme import ACCENT_PRIMARY, BG_CARD, BG_INPUT, BORDER, CATEGORIES, STATUSES, TEXT_PRIMARY, TEXT_SECONDARY, font
# Reutilizamos el mismo formulario para altas y modificaciones para evitar diferencias de validación.
class ClientForm(ctk.CTkScrollableFrame):
    # Creamos campos equilibrados en dos columnas dentro de un panel desplazable.
    def __init__(self, master: Any) -> None:
        # El panel redondeado y su scrollbar conservan el acceso a todos los campos al reducir la ventana.
        super().__init__(master, fg_color=BG_CARD, corner_radius=15, scrollbar_button_color=BORDER, scrollbar_button_hover_color=ACCENT_PRIMARY)
        # Ambas columnas reciben el mismo ancho al expandir la pantalla.
        self.grid_columnconfigure((0, 1), weight=1, uniform="form")
        # Conservamos variables independientes de los widgets para leer y restablecer datos fácilmente.
        self.variables: dict[str, ctk.StringVar] = {}
        # Guardamos los controles para controlar foco y bloquearlos durante el guardado.
        self.controls: dict[str, Any] = {}
        # Definimos una sola vez las etiquetas, claves de datos y textos orientativos.
        fields: tuple[tuple[str, str, str], ...] = (("nombre", "Nombre *", "Ej.: María"), ("apellido", "Apellido *", "Ej.: González"), ("correo", "Correo electrónico *", "nombre@empresa.com"), ("telefono", "Teléfono *", "+595 981 123 456"), ("empresa", "Empresa", "Particular"), ("categoria", "Categoría", "Standard"), ("presupuesto_estimado", "Presupuesto estimado", "0.00"), ("estado", "Estado", "Activo"))
        # Declaramos el índice que determina la fila y columna de cada campo.
        index: int
        # Declaramos cada conjunto de metadatos del formulario antes de recorrerlo.
        field: tuple[str, str, str]
        # Generamos campos repetibles manteniendo una única fuente de definición visual.
        for index, field in enumerate(fields):
            # Agrupamos etiqueta y control para que conserven su distancia interna.
            group: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
            # Alternamos columnas y dejamos espacio suficiente entre filas.
            group.grid(row=index // 2, column=index % 2, sticky="ew", padx=(20, 12) if index % 2 == 0 else (12, 20), pady=(18, 0))
            # Permitimos que cada entrada use el ancho completo de su columna.
            group.grid_columnconfigure(0, weight=1)
            # Situamos una etiqueta persistente para que el significado no desaparezca al escribir.
            ctk.CTkLabel(group, text=field[1], font=font(12, True), text_color=TEXT_PRIMARY, anchor="w").grid(row=0, column=0, sticky="w", pady=(0, 5))
            # Inicializamos el valor del campo según las reglas visuales del formulario.
            self.variables[field[0]] = ctk.StringVar(value=field[2] if field[0] in ("categoria", "estado", "presupuesto_estimado") else "")
            # Las categorías y estados requieren listas cerradas en lugar de texto libre.
            if field[0] in ("categoria", "estado"):
                # Elegimos las opciones admitidas por el esquema de datos.
                values: list[str] = list(CATEGORIES if field[0] == "categoria" else STATUSES)
                # Construimos un desplegable temático enlazado a la variable del campo.
                self.controls[field[0]] = ctk.CTkOptionMenu(group, values=values, variable=self.variables[field[0]], height=40, fg_color=BG_INPUT, button_color=BORDER, button_hover_color=ACCENT_PRIMARY, dropdown_fg_color=BG_INPUT, text_color=TEXT_PRIMARY, dropdown_text_color=TEXT_PRIMARY, font=font(12), dropdown_font=font(12), dynamic_resizing=False)
            # El resto de los campos permite introducir texto conservado hasta completar el guardado.
            else:
                # Creamos una entrada con borde de contraste y texto orientativo.
                self.controls[field[0]] = ctk.CTkEntry(group, textvariable=self.variables[field[0]], placeholder_text=field[2], height=40, corner_radius=8, fg_color=BG_INPUT, border_color=BORDER, text_color=TEXT_PRIMARY, font=font(12))
            # Expandimos el control manteniendo sus márgenes dentro de la celda.
            self.controls[field[0]].grid(row=1, column=0, sticky="ew")
        # Mostramos la etiqueta del único campo que ocupa las dos columnas.
        ctk.CTkLabel(self, text="Dirección", font=font(12, True), text_color=TEXT_PRIMARY, anchor="w").grid(row=4, column=0, columnspan=2, sticky="w", padx=20, pady=(18, 5))
        # Conservamos una dirección multilínea sin limitar innecesariamente el formato postal.
        self.address: ctk.CTkTextbox = ctk.CTkTextbox(self, height=78, fg_color=BG_INPUT, border_width=1, border_color=BORDER, corner_radius=8, text_color=TEXT_PRIMARY, font=font(12), wrap="word")
        # La dirección ocupa todo el ancho del panel para aprovechar mejor el espacio.
        self.address.grid(row=5, column=0, columnspan=2, sticky="ew", padx=20)
        # Explicamos campos obligatorios y formato decimal junto al formulario.
        ctk.CTkLabel(self, text="* Campos obligatorios  ·  Presupuesto: 1500.50 o 1500,50", font=font(11), text_color=TEXT_SECONDARY, anchor="w").grid(row=6, column=0, columnspan=2, sticky="w", padx=20, pady=(12, 18))
    # Recogemos una copia de los valores en el hilo de Tk antes de iniciar trabajo de fondo.
    def form_data(self) -> dict[str, str]:
        # Inicializamos un resultado independiente para que el hilo trabajador no acceda a StringVar.
        data: dict[str, str] = {}
        # Declaramos la clave de cada campo que copiamos.
        key: str
        # Declaramos la variable de Tk que solamente se consulta desde su hilo propietario.
        variable: ctk.StringVar
        # Copiamos las entradas al contrato plano que espera el controlador.
        for key, variable in self.variables.items():
            # El controlador realizará después la limpieza y validación definitiva.
            data[key] = variable.get()
        # Obtenemos la dirección excluyendo el salto de línea final añadido por Tk.
        data["direccion"] = self.address.get("1.0", "end-1c")
        # Entregamos únicamente datos, sin referencias a controles gráficos.
        return data
    # Cargamos información existente en el mismo componente que usa el registro inicial.
    def fill(self, data: dict[str, Any]) -> None:
        # Declaramos la clave que identifica cada entrada del cliente.
        key: str
        # Declaramos la variable que recibirá el texto procedente del modelo.
        variable: ctk.StringVar
        # Actualizamos las entradas sin ejecutar lógica de persistencia desde la vista.
        for key, variable in self.variables.items():
            # Convertimos nulos y números a representaciones seguras para los controles de texto.
            variable.set(str(data.get(key, "") or ("0.00" if key == "presupuesto_estimado" else "")))
        # Limpiamos el contenido anterior de la dirección antes de cargar otro cliente.
        self.address.delete("1.0", "end")
        # Insertamos la dirección recibida conservando sus saltos de línea internos.
        self.address.insert("1.0", str(data.get("direccion", "") or ""))
    # Restablecemos valores iniciales después de una creación exitosa o limpieza explícita.
    def reset(self) -> None:
        # Cargamos un registro vacío con los valores predeterminados de negocio.
        self.fill({"categoria": "Standard", "estado": "Activo", "presupuesto_estimado": "0.00"})
        # Devolvemos el foco al primer campo para agilizar el siguiente registro.
        self.controls["nombre"].focus_set()
    # Bloqueamos campos mientras se guarda para evitar que los datos visibles cambien durante la operación.
    def set_enabled(self, enabled: bool) -> None:
        # Traducimos el estado lógico al vocabulario reconocido por Tk.
        state: str = "normal" if enabled else "disabled"
        # Declaramos cada control antes de actualizar su estado.
        widget: Any
        # Aplicamos la misma política a entradas y listas desplegables.
        for widget in self.controls.values():
            # El bloqueo conserva el contenido sin permitir cambios hasta recibir el resultado.
            widget.configure(state=state)
        # Incluimos el campo multilínea en el bloqueo de guardado.
        self.address.configure(state=state)
