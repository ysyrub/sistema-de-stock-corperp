# Posponemos referencias de tipos para que las vistas no necesiten importar la ventana raíz.
from __future__ import annotations
# Encapsulamos llamadas parametrizadas sin ejecutar Tk desde el hilo trabajador.
from functools import partial
# Representamos destinos de exportación mediante rutas independientes del sistema operativo.
from pathlib import Path
# Tipamos datos heterogéneos, callbacks y selección opcional.
from typing import Any, Callable, Optional
# Abrimos el explorador nativo para elegir el destino del archivo exportado.
from tkinter import filedialog
# Construimos la pantalla y el modal de edición con controles nativos modernos.
import customtkinter as ctk
# Reutilizamos exactamente los mismos campos de captura en alta y edición.
from ui.components.client_form import ClientForm
# Delegamos representación y selección de registros a una tabla especializada.
from ui.components.custom_table import CustomTable
# Requerimos confirmación explícita antes de eliminar información persistida.
from ui.components.dialogs import confirm, show_info
# Compartimos paleta, categorías y componentes visuales de alto nivel.
from ui.theme import ACCENT_PRIMARY, BG_CARD, BG_INPUT, BG_MAIN, BORDER, CATEGORIES, TEXT_PRIMARY, TEXT_SECONDARY, button, font, page_header
# Implementamos la modificación en una ventana modal sin bloquear el procesamiento de eventos.
class EditClientDialog(ctk.CTkToplevel):
    # Recibimos un registro completo ya consultado y una acción para refrescar la tabla al guardar.
    def __init__(self, master: Any, app: Any, client: dict[str, Any], on_saved: Callable[[], None]) -> None:
        # Creamos una ventana propiedad de la gestión de clientes.
        super().__init__(master)
        # Conservamos los servicios asíncronos y de notificación de la aplicación.
        self.app: Any = app
        # Guardamos la clave primaria aparte para que nunca pueda modificarse desde los campos.
        self.client_id: int = int(client["id_cliente"])
        # Conservamos el callback que sincronizará la lista después de confirmar el guardado.
        self.on_saved: Callable[[], None] = on_saved
        # Evitamos dobles guardados y cierres mientras una modificación está pendiente.
        self.saving: bool = False
        # Identificamos el cliente mediante su código visible en el título del sistema.
        self.title(f"Editar cliente · {client['codigo_cliente']}")
        # Asignamos un tamaño cómodo que cabe en pantallas de escritorio convencionales.
        self.geometry("820x700")
        # Conservamos acceso a campos y botones en tamaños menores mediante el formulario desplazable.
        self.minsize(680, 500)
        # Aplicamos el mismo fondo que las pantallas principales.
        self.configure(fg_color=BG_MAIN)
        # Agrupamos el modal con la ventana raíz para evitar que quede perdido detrás de ella.
        self.transient(master.winfo_toplevel())
        # El formulario ocupa la altura flexible entre título y acciones.
        self.grid_rowconfigure(1, weight=1)
        # Todos los componentes aprovechan el ancho disponible.
        self.grid_columnconfigure(0, weight=1)
        # Mostramos el código inmutable y explicamos el efecto de guardar cambios.
        page_header(self, str(client["codigo_cliente"]), "Editar información", "Los cambios quedarán registrados en el historial.").grid(row=0, column=0, sticky="ew", padx=24, pady=20)
        # Creamos el formulario compartido para garantizar paridad con el alta.
        self.form: ClientForm = ClientForm(self)
        # Extendemos los campos dentro del cuerpo del modal.
        self.form.grid(row=1, column=0, sticky="nsew", padx=24)
        # Cargamos el registro consultado antes de permitir interacción.
        self.form.fill(client)
        # Agrupamos las acciones fuera del área desplazable.
        actions: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        # Alineamos los botones al borde derecho de la ventana.
        actions.grid(row=2, column=0, sticky="e", padx=24, pady=20)
        # Cancelar cierra la edición sin escribir ningún cambio.
        self.cancel_button: ctk.CTkButton = button(actions, "Cancelar", self.close, secondary=True, width=115)
        # Colocamos la cancelación a la izquierda de la acción primaria.
        self.cancel_button.pack(side="left", padx=(0, 10))
        # Guardar cambios envía todos los campos al controlador para validación transaccional.
        self.save_button: ctk.CTkButton = button(actions, "Guardar cambios", self.save, width=160)
        # Mantenemos visible la acción principal al pie del modal.
        self.save_button.pack(side="left")
        # La cruz de Windows sigue las mismas restricciones que cancelar.
        self.protocol("WM_DELETE_WINDOW", self.close)
        # Escape permite abandonar la edición antes de guardar.
        self.bind("<Escape>", self._escape)
        # Activamos el bloqueo modal cuando la ventana esté materializada.
        self.after(80, self._activate)
    # Damos foco al formulario después de presentar correctamente la ventana.
    def _activate(self) -> None:
        # Verificamos que no haya sido cerrada antes del callback programado.
        if self.winfo_exists():
            # Evitamos operar la lista principal mientras se edita un registro.
            self.grab_set()
            # Llevamos el foco al primer campo para permitir edición inmediata con teclado.
            self.form.controls["nombre"].focus_set()
    # Convertimos Escape en una cancelación normal del modal.
    def _escape(self, event: Any) -> None:
        # Reutilizamos las comprobaciones de cierre para no abandonar una escritura pendiente.
        self.close()
    # Cerramos el modal solamente cuando no existe una escritura en curso.
    def close(self) -> None:
        # Un guardado pendiente debe terminar antes de destruir los controles de su resultado.
        if not self.saving:
            # Liberamos el bloqueo para volver a interactuar con la lista.
            self.grab_release()
            # Destruimos la ventana y el borrador de edición no guardado.
            self.destroy()
    # Guardamos una instantánea validable sin compartir variables de Tk con el trabajador.
    def save(self) -> None:
        # Ignoramos eventos duplicados mientras el controlador procesa la misma modificación.
        if self.saving:
            # Detenemos el flujo antes de iniciar una segunda escritura.
            return
        # Copiamos los campos en el hilo propietario de la interfaz.
        data: dict[str, str] = self.form.form_data()
        # Bloqueamos entradas y acciones hasta obtener el resultado de la operación.
        self._set_saving(True)
        # El controlador valida y actualiza en el ejecutor de tareas de la aplicación.
        self.app.run_task(partial(self.app.controller.update_client, self.client_id, data), self._saved, self._failed)
    # Mantenemos el estado visual de edición sincronizado con el estado de la solicitud.
    def _set_saving(self, saving: bool) -> None:
        # Guardamos el estado para proteger el cierre y los eventos de guardado repetidos.
        self.saving = saving
        # Bloqueamos los campos sin perder su contenido.
        self.form.set_enabled(not saving)
        # El texto del botón informa de la operación pendiente.
        self.save_button.configure(state="disabled" if saving else "normal", text="Guardando…" if saving else "Guardar cambios")
        # Cancelar permanece deshabilitado hasta conocer el resultado de la escritura.
        self.cancel_button.configure(state="disabled" if saving else "normal")
    # Cerramos la edición y actualizamos la lista después de una transacción exitosa.
    def _saved(self, client: dict[str, Any]) -> None:
        # Marcamos la escritura terminada para permitir el cierre del modal.
        self._set_saving(False)
        # Cerramos antes de refrescar para devolver el foco al flujo de gestión.
        self.close()
        # Solicitamos una lectura actualizada de la lista y sus filtros vigentes.
        self.on_saved()
        # Confirmamos el resultado mediante el aviso animado compartido.
        self.app.notify(f"Datos de {client['nombre']} actualizados.")
    # Conservamos el borrador si la actualización no pudo validarse o persistirse.
    def _failed(self, error: Exception) -> None:
        # Permitimos corregir los campos antes de un nuevo intento.
        self._set_saving(False)
        # Centralizamos log y mensaje amigable en el manejador de errores de la aplicación.
        self.app.handle_error(error)
# Implementamos búsquedas, paginación y operaciones sobre clientes desde una vista desacoplada.
class ManageView(ctk.CTkFrame):
    # Creamos la pantalla sin realizar consultas antes de que la aplicación solicite refresh.
    def __init__(self, master: ctk.CTkFrame, app: Any) -> None:
        # Inicializamos la superficie de trabajo con el fondo principal.
        super().__init__(master, fg_color=BG_MAIN, corner_radius=0)
        # Conservamos los servicios del controlador y la ejecución asíncrona.
        self.app: Any = app
        # Almacenamos resultados planos para paginar sin repetir consultas innecesarias.
        self.rows: list[dict[str, Any]] = []
        # Limitamos cada renderizado a cien filas para conservar fluidez en Tk.
        self.page_size: int = 100
        # La primera página utiliza índice cero dentro de la vista.
        self.page: int = 0
        # Invalidamos respuestas obsoletas mediante un contador monotónico.
        self.request_version: int = 0
        # Conservamos el temporizador de búsqueda para aplicar debounce.
        self.search_job: Optional[str] = None
        # Protegemos operaciones de edición, borrado y exportación contra dobles clics.
        self.busy: bool = False
        # Conservamos referencia al modal para enfocar una edición ya abierta.
        self.edit_dialog: Optional[EditClientDialog] = None
        # Conservamos el término de búsqueda en el hilo gráfico.
        self.search_variable: ctk.StringVar = ctk.StringVar(value="")
        # El filtro inicial incluye todas las categorías admitidas.
        self.category_variable: ctk.StringVar = ctk.StringVar(value="Todas")
        # La única columna principal ocupa todo el ancho del contenedor.
        self.grid_columnconfigure(0, weight=1)
        # La tabla recibe el espacio vertical sobrante entre los controles superiores e inferiores.
        self.grid_rowconfigure(2, weight=1)
        # Orientamos al usuario antes de presentar los controles de búsqueda.
        page_header(self, "RELACIONES / DIRECTORIO", "Gestión de clientes", "Encuentra, actualiza y organiza cada relación en un solo lugar.").grid(row=0, column=0, sticky="ew", padx=30, pady=(28, 22))
        # Agrupamos búsqueda, categoría y exportación en una barra compacta.
        toolbar: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        # Ajustamos la barra al mismo ancho que la tabla.
        toolbar.grid(row=1, column=0, sticky="ew", padx=30, pady=(0, 16))
        # La búsqueda ocupa el espacio flexible restante.
        toolbar.grid_columnconfigure(0, weight=1)
        # Usamos un campo enlazado para detectar también pegado y cambios programáticos.
        self.search_entry: ctk.CTkEntry = ctk.CTkEntry(toolbar, textvariable=self.search_variable, placeholder_text="Buscar nombre, correo, empresa o código…", height=42, corner_radius=9, fg_color=BG_INPUT, border_color=BORDER, text_color=TEXT_PRIMARY, font=font(12))
        # Expandimos la búsqueda sin desplazar los filtros y acciones.
        self.search_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        # Ofrecemos un filtro con todas las categorías definidas por el modelo.
        self.category_menu: ctk.CTkOptionMenu = ctk.CTkOptionMenu(toolbar, values=["Todas", *CATEGORIES], variable=self.category_variable, command=self._category_changed, width=145, height=42, fg_color=BG_CARD, button_color=BORDER, button_hover_color=ACCENT_PRIMARY, text_color=TEXT_PRIMARY, dropdown_fg_color=BG_CARD, dropdown_text_color=TEXT_PRIMARY, font=font(12), dropdown_font=font(12), dynamic_resizing=False)
        # Situamos el filtro a continuación de la búsqueda.
        self.category_menu.grid(row=0, column=1, padx=(0, 10))
        # La exportación incluye todos los resultados del filtro actual.
        self.export_button: ctk.CTkButton = button(toolbar, "Exportar ↗", self.export, secondary=True, width=115)
        # Reservamos el extremo derecho para la salida de archivos.
        self.export_button.grid(row=0, column=2)
        # Creamos una tabla con selección única y apertura accesible mediante doble clic o Enter.
        self.table: CustomTable = CustomTable(self, on_open=self.edit_selected)
        # La tabla es la región que absorbe el crecimiento de la ventana.
        self.table.grid(row=2, column=0, sticky="nsew", padx=30)
        # Mostramos un mensaje real de carga antes de la primera consulta.
        self.table.set_rows([], "Cargando tu directorio…")
        # Creamos una franja independiente para recuento y controles de página.
        pagination: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        # Situamos la paginación justo debajo del área desplazable.
        pagination.grid(row=3, column=0, sticky="ew", padx=30, pady=(12, 4))
        # El recuento usa el espacio flexible entre el borde y los botones.
        pagination.grid_columnconfigure(0, weight=1)
        # Informamos cuántos resultados contiene la búsqueda completa.
        self.count_label: ctk.CTkLabel = ctk.CTkLabel(pagination, text="Consultando clientes…", text_color=TEXT_SECONDARY, font=font(11), anchor="w")
        # El recuento permanece visible en el extremo izquierdo.
        self.count_label.grid(row=0, column=0, sticky="w")
        # Permitimos retroceder una página sin consultar de nuevo la base de datos.
        self.previous_button: ctk.CTkButton = button(pagination, "‹", partial(self._change_page, -1), secondary=True, width=34)
        # Colocamos anterior antes del indicador de página.
        self.previous_button.grid(row=0, column=1)
        # Mostramos la página actual y el total calculado a partir de resultados reales.
        self.page_label: ctk.CTkLabel = ctk.CTkLabel(pagination, text="1 / 1", width=62, text_color=TEXT_SECONDARY, font=font(11))
        # Centramos el indicador entre los dos controles de navegación.
        self.page_label.grid(row=0, column=2, padx=4)
        # Permitimos avanzar mientras existan filas fuera de la página actual.
        self.next_button: ctk.CTkButton = button(pagination, "›", partial(self._change_page, 1), secondary=True, width=34)
        # Colocamos siguiente en el extremo derecho de la paginación.
        self.next_button.grid(row=0, column=3)
        # Agrupamos las acciones sobre la selección en una franja siempre visible.
        actions: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        # Situamos las acciones bajo el recuento con margen inferior suficiente.
        actions.grid(row=4, column=0, sticky="ew", padx=30, pady=(10, 22))
        # El consejo de teclado ocupa el espacio libre a la izquierda.
        actions.grid_columnconfigure(0, weight=1)
        # Explicamos la interacción de la tabla sin requerir un tutorial aparte.
        ctk.CTkLabel(actions, text="Doble clic o Enter para editar", text_color=TEXT_SECONDARY, font=font(11), anchor="w").grid(row=0, column=0, sticky="w")
        # La edición funciona tanto desde este botón como desde la tabla.
        self.edit_button: ctk.CTkButton = button(actions, "Editar seleccionado", self.edit_selected, secondary=True, width=165)
        # Colocamos edición antes de la acción destructiva.
        self.edit_button.grid(row=0, column=1, padx=(8, 10))
        # Diferenciamos la eliminación mediante el estilo semántico de peligro.
        self.delete_button: ctk.CTkButton = button(actions, "Eliminar cliente", self.delete_selected, danger=True, width=145)
        # Mantenemos la eliminación visible pero separada de la edición.
        self.delete_button.grid(row=0, column=2)
        # Escuchamos modificaciones del texto para admitir escritura, pegado y limpieza.
        self.search_variable.trace_add("write", self._search_changed)
    # Programamos una búsqueda breve después de la última modificación del texto.
    def _search_changed(self, *args: str) -> None:
        # Invalidamos respuestas pendientes desde el primer cambio visible del filtro.
        self.request_version += 1
        # Cancelamos la búsqueda aún no ejecutada para no consultar por cada pulsación.
        if self.search_job is not None:
            # Sustituimos el temporizador anterior por uno asociado al término más reciente.
            self.after_cancel(self.search_job)
        # Esperamos un cuarto de segundo de inactividad antes de consultar.
        self.search_job = self.after(250, self.refresh)
    # Consultamos inmediatamente cuando se elige una categoría explícita.
    def _category_changed(self, value: str) -> None:
        # Reutilizamos el flujo de actualización para reiniciar página y proteger versiones.
        self.refresh()
    # Actualizamos resultados usando una copia de búsqueda y categoría tomada en Tk.
    def refresh(self) -> None:
        # Cancelamos cualquier temporizador previo al refresco explícito.
        if self.search_job is not None:
            # Evitamos que una búsqueda programada duplique la consulta actual.
            self.after_cancel(self.search_job)
            # Limpiamos la referencia porque el temporizador ya no está pendiente.
            self.search_job = None
        # Asignamos un identificador nuevo a esta solicitud concreta.
        self.request_version += 1
        # Capturamos la versión que acompañará el resultado asíncrono.
        version: int = self.request_version
        # Copiamos el término para evitar leer variables de Tk desde el trabajador.
        search: str = self.search_variable.get()
        # Copiamos la categoría seleccionada con el mismo criterio de aislamiento.
        category: str = self.category_variable.get()
        # Indicamos que los resultados se están actualizando.
        self.count_label.configure(text="Buscando clientes…")
        # La consulta parametrizada se ejecuta en el controlador fuera del hilo gráfico.
        self.app.run_task(partial(self.app.controller.list_clients, search, category), partial(self._loaded, version), partial(self._load_failed, version))
    # Sustituimos resultados sólo si pertenecen a la búsqueda todavía vigente.
    def _loaded(self, version: int, rows: list[dict[str, Any]]) -> None:
        # Impedimos que una consulta antigua sobrescriba resultados más recientes.
        if version != self.request_version:
            # Descartamos la respuesta sin tocar tabla ni contadores.
            return
        # Conservamos el conjunto completo para paginación y selección verificable.
        self.rows = rows
        # Cada búsqueda nueva comienza en la primera página disponible.
        self.page = 0
        # Representamos sólo las primeras cien filas para mantener la interfaz fluida.
        self._render_page()
    # Dibujamos una página y sincronizamos los controles de navegación.
    def _render_page(self) -> None:
        # Calculamos el número real de páginas y conservamos al menos una para la base vacía.
        pages: int = max(1, (len(self.rows) + self.page_size - 1) // self.page_size)
        # Ajustamos el índice si se eliminaron registros de la última página.
        self.page = min(max(0, self.page), pages - 1)
        # Calculamos el índice inicial del segmento que debe representar la tabla.
        start: int = self.page * self.page_size
        # Entregamos sólo una copia corta de los resultados al componente visual.
        self.table.set_rows(self.rows[start:start + self.page_size])
        # Mostramos recuento completo y alcance de las filas visibles.
        self.count_label.configure(text=f"{len(self.rows)} clientes · {start + 1 if self.rows else 0}–{min(start + self.page_size, len(self.rows))} visibles")
        # Convertimos el índice interno a una página comprensible para el usuario.
        self.page_label.configure(text=f"{self.page + 1} / {pages}")
        # Anterior sólo está disponible cuando existe una página precedente.
        self.previous_button.configure(state="normal" if self.page > 0 else "disabled")
        # Siguiente sólo está disponible cuando quedan resultados sin mostrar.
        self.next_button.configure(state="normal" if self.page < pages - 1 else "disabled")
    # Desplazamos el índice de página usando el conjunto de resultados ya consultado.
    def _change_page(self, offset: int) -> None:
        # Aplicamos el avance o retroceso solicitado desde los botones.
        self.page += offset
        # El renderizado ajusta límites y actualiza todos los indicadores.
        self._render_page()
    # Traducimos la selección de tabla a un registro real del conjunto actual.
    def _selected(self) -> Optional[dict[str, Any]]:
        # Leemos la clave primaria elegida mediante ratón o teclado.
        selected_id: Optional[int] = self.table.selected_id()
        # Declaramos cada registro consultado antes de buscar su clave.
        row: dict[str, Any]
        # Buscamos la fila real para utilizar nombre y clave sin interpretar texto de presentación.
        for row in self.rows:
            # Comparamos únicamente identificadores inmutables.
            if row["id_cliente"] == selected_id:
                # Entregamos el registro que corresponde a la selección visible.
                return row
        # Explicamos la acción necesaria cuando no se seleccionó un cliente válido.
        show_info(self, "Selecciona un cliente", "Haz clic en una fila de la tabla y vuelve a elegir la acción.")
        # La ausencia impide que el llamador ejecute una operación sin destino.
        return None
    # Consultamos el registro completo antes de abrir su edición modal.
    def edit_selected(self) -> None:
        # No iniciamos otra operación mientras se procesa una acción sobre datos.
        if self.busy:
            # Evitamos duplicar ventanas o consultas por dobles clics rápidos.
            return
        # Recuperamos la fila seleccionada o informamos cómo elegirla.
        client: Optional[dict[str, Any]] = self._selected()
        # Interrumpimos la edición cuando no existe un cliente seleccionado.
        if client is None:
            # No se consulta el controlador sin una clave primaria válida.
            return
        # Bloqueamos acciones repetidas mientras obtenemos datos completos.
        self._set_busy(True)
        # Leemos los datos actuales para no editar una copia obsoleta de la tabla.
        self.app.run_task(partial(self.app.controller.get_client, int(client["id_cliente"])), self._open_editor, self._action_failed)
    # Presentamos la edición después de recibir los datos completos desde el trabajador.
    def _open_editor(self, client: dict[str, Any]) -> None:
        # La consulta terminó y la ventana modal pasará a controlar la interacción.
        self._set_busy(False)
        # Evitamos dejar dos editores abiertos si llega un evento repetido.
        if self.edit_dialog is not None and self.edit_dialog.winfo_exists():
            # Llevamos la edición existente al frente en lugar de crear otra.
            self.edit_dialog.lift()
            # Conservamos un único contexto de edición por vista.
            return
        # Creamos el modal con un callback que volverá a consultar los filtros vigentes.
        self.edit_dialog = EditClientDialog(self, self.app, client, self.refresh)
    # Solicitamos confirmación con el nombre real del cliente antes de eliminarlo.
    def delete_selected(self) -> None:
        # Protegemos la operación de clics repetidos mientras existe otra tarea pendiente.
        if self.busy:
            # No abrimos confirmaciones superpuestas sobre una misma operación.
            return
        # Obtenemos el registro seleccionado para explicar exactamente qué se eliminará.
        client: Optional[dict[str, Any]] = self._selected()
        # Una selección ausente nunca produce una llamada destructiva al controlador.
        if client is None:
            # Terminamos después de la explicación ofrecida por el selector.
            return
        # Mostramos una confirmación explícita sin ejecutar el borrado todavía.
        confirm(self, "Eliminar cliente permanentemente", f"¿Está seguro de eliminar de forma permanente a {client['nombre']} {client['apellido']} ({client['codigo_cliente']})?\n\nEsta acción no se puede deshacer. Un respaldo previo permite recuperar la información.", partial(self._delete, int(client["id_cliente"])))
    # Ejecutamos el borrado únicamente desde el callback de confirmación.
    def _delete(self, client_id: int) -> None:
        # Impedimos que una confirmación tardía duplique una acción ya iniciada.
        if self.busy:
            # Conservamos una sola operación de modificación pendiente por vista.
            return
        # Bloqueamos los botones hasta completar la transacción de borrado.
        self._set_busy(True)
        # El controlador elimina de forma transaccional y gestiona el registro de auditoría.
        self.app.run_task(partial(self.app.controller.delete_client, client_id), self._deleted, self._action_failed)
    # Refrescamos datos y notificamos cuando el borrado se confirmó en SQLite.
    def _deleted(self, result: Any) -> None:
        # Rehabilitamos operaciones después de finalizar el trabajo.
        self._set_busy(False)
        # Consultamos nuevamente para actualizar tabla, recuento y paginación.
        self.refresh()
        # Informamos del éxito mediante una notificación animada breve.
        self.app.notify("Cliente eliminado correctamente.")
    # Exportamos la consulta completa usando el formato seleccionado por la extensión del archivo.
    def export(self) -> None:
        # Evitamos exportaciones simultáneas iniciadas desde el mismo botón.
        if self.busy:
            # Conservamos el estado actual hasta terminar la acción previa.
            return
        # Ofrecemos formatos abiertos que pueden utilizarse con otras herramientas.
        destination: str = filedialog.asksaveasfilename(parent=self, title="Exportar clientes filtrados", defaultextension=".csv", initialfile="clientes.csv", filetypes=[("Archivo CSV", "*.csv"), ("Archivo JSON", "*.json")])
        # Cancelar el explorador no modifica archivos ni necesita mostrar un error.
        if not destination:
            # Volvemos a la tabla manteniendo filtros y selección.
            return
        # Copiamos filtros actuales antes de iniciar la operación en segundo plano.
        search: str = self.search_variable.get()
        # Capturamos la categoría junto al término para exportar una consulta consistente.
        category: str = self.category_variable.get()
        # Bloqueamos acciones repetidas mientras el archivo se escribe.
        self._set_busy(True)
        # El controlador exporta todas las coincidencias aunque sólo se visualicen cien filas.
        self.app.run_task(partial(self.app.controller.export_clients, Path(destination), search, category), self._exported, self._action_failed)
    # Confirmamos la cantidad de registros escritos después de terminar la exportación.
    def _exported(self, count: int) -> None:
        # Volvemos a permitir acciones sobre la lista.
        self._set_busy(False)
        # Mostramos un recuento verificable de los clientes incluidos en el archivo.
        self.app.notify(f"Exportación lista: {count} clientes guardados.")
    # Sincronizamos el bloqueo de las acciones de datos durante un trabajo pendiente.
    def _set_busy(self, busy: bool) -> None:
        # Conservamos el estado para proteger también eventos programáticos.
        self.busy = busy
        # Declaramos cada botón afectado por la política de operación única.
        widget: ctk.CTkButton
        # Aplicamos el bloqueo a exportación, edición y eliminación.
        for widget in (self.export_button, self.edit_button, self.delete_button):
            # Conservamos el texto y cambiamos únicamente la disponibilidad temporal.
            widget.configure(state="disabled" if busy else "normal")
    # Procesamos errores de consulta únicamente si la búsqueda todavía es la vigente.
    def _load_failed(self, version: int, error: Exception) -> None:
        # Una respuesta obsoleta no debe interrumpir una búsqueda más reciente.
        if version == self.request_version:
            # Dejamos claro que la consulta no terminó correctamente.
            self.count_label.configure(text="No se pudo actualizar la búsqueda")
            # Centralizamos registro técnico y explicación amigable del fallo.
            self.app.handle_error(error)
    # Rehabilitamos los controles cuando falla una acción de edición, borrado o exportación.
    def _action_failed(self, error: Exception) -> None:
        # Evitamos dejar la interfaz bloqueada después de una excepción recuperable.
        self._set_busy(False)
        # Entregamos el error al servicio central de log y mensajes.
        self.app.handle_error(error)
