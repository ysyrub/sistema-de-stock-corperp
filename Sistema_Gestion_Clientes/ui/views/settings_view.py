# Posponemos referencias de tipos para mantener la presentación separada de la aplicación propietaria.
from __future__ import annotations
# Asociamos datos inmutables a operaciones que se ejecutarán fuera del hilo gráfico.
from functools import partial
# Utilizamos rutas multiplataforma en los contratos de respaldo y restauración.
from pathlib import Path
# Tipamos el contrato público de la aplicación sin introducir importaciones circulares.
from typing import Any
# Abrimos los exploradores nativos del sistema para elegir carpetas y respaldos.
from tkinter import filedialog
# Construimos el mantenimiento con los mismos controles oscuros que el resto del CRM.
import customtkinter as ctk
# Reutilizamos confirmaciones explícitas y mensajes informativos con rutas copiables.
from ui.components.dialogs import confirm, show_info
# Compartimos tokens de diseño y constructores para que las acciones sean consistentes.
from ui.theme import ACCENT_PRIMARY, BG_CARD, BG_INPUT, BG_MAIN, BORDER, COLOR_SUCCESS, COLOR_WARNING, TEXT_PRIMARY, TEXT_SECONDARY, button, font, page_header
# Encapsulamos mantenimiento sin permitir que la vista copie archivos SQLite directamente.
class SettingsView(ctk.CTkFrame):
    # Construimos la pantalla sin tocar disco hasta recibir refresh desde la navegación.
    def __init__(self, master: ctk.CTkFrame, app: Any) -> None:
        # Inicializamos una superficie que conserva el fondo de la ventana principal.
        super().__init__(master, fg_color=BG_MAIN, corner_radius=0)
        # Guardamos los servicios de ejecución, controlador y notificaciones.
        self.app: Any = app
        # Impedimos iniciar operaciones de mantenimiento repetidas mientras una está pendiente.
        self.busy: bool = False
        # Identificamos las lecturas de estado para descartar resultados atrasados.
        self.request_version: int = 0
        # Conservamos la configuración consultada para explicar las ubicaciones reales.
        self.current_settings: dict[str, str] = {}
        # El contenido principal utiliza todo el ancho disponible.
        self.grid_columnconfigure(0, weight=1)
        # La región desplazable absorbe la altura restante bajo el encabezado.
        self.grid_rowconfigure(1, weight=1)
        # Introducimos las tareas de protección y recuperación con lenguaje claro.
        page_header(self, "SISTEMA / ALMACENAMIENTO", "Tus datos, bajo control", "Protege tu cartera con respaldos y administra su almacenamiento local.").grid(row=0, column=0, sticky="ew", padx=30, pady=(28, 22))
        # El desplazamiento mantiene accesibles todas las acciones en el tamaño mínimo de ventana.
        body: ctk.CTkScrollableFrame = ctk.CTkScrollableFrame(self, fg_color=BG_MAIN, corner_radius=0, scrollbar_button_color=BORDER)
        # Colocamos el contenido desplazable con márgenes equivalentes a las otras pantallas.
        body.grid(row=1, column=0, sticky="nsew", padx=(24, 18), pady=(0, 18))
        # Todos los paneles de mantenimiento se expanden conjuntamente.
        body.grid_columnconfigure(0, weight=1)
        # Construimos una tarjeta que presenta el estado real del motor de datos.
        status: ctk.CTkFrame = ctk.CTkFrame(body, fg_color=BG_CARD, corner_radius=15)
        # Extendemos el estado por todo el ancho superior del contenido.
        status.grid(row=0, column=0, sticky="ew", pady=(0, 18))
        # Permitimos que las rutas y descripciones usen el ancho completo de la tarjeta.
        status.grid_columnconfigure(0, weight=1)
        # Mostramos una marca discreta del estado pendiente antes de recibir datos reales.
        self.connection_label: ctk.CTkLabel = ctk.CTkLabel(status, text="●  Consultando almacenamiento", text_color=TEXT_SECONDARY, font=font(14, True), anchor="w")
        # Ubicamos el indicador al inicio de la tarjeta para reconocer rápidamente su estado.
        self.connection_label.grid(row=0, column=0, sticky="w", padx=22, pady=(20, 10))
        # Explicamos qué contiene la ruta para que pueda localizarse una instalación existente.
        ctk.CTkLabel(status, text="UBICACIÓN DE LA BASE DE DATOS", text_color=TEXT_SECONDARY, font=font(10, True), anchor="w").grid(row=1, column=0, sticky="w", padx=22, pady=(4, 6))
        # Usamos una variable para actualizar una ruta seleccionable sin reconstruir el control.
        self.path_variable: ctk.StringVar = ctk.StringVar(value="Consultando…")
        # Permitimos seleccionar y copiar la ruta, pero no alterarla desde la presentación.
        self.path_entry: ctk.CTkEntry = ctk.CTkEntry(status, textvariable=self.path_variable, state="readonly", height=36, fg_color=BG_INPUT, border_color=BORDER, text_color=TEXT_PRIMARY, font=font(11))
        # Extendemos el campo para mostrar tanto como sea posible de rutas largas.
        self.path_entry.grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 18))
        # Distribuimos metadatos de almacenamiento en columnas de igual proporción.
        details: ctk.CTkFrame = ctk.CTkFrame(status, fg_color="transparent")
        # Situamos el resumen técnico debajo de la ruta, dentro del mismo panel.
        details.grid(row=3, column=0, sticky="ew", padx=22, pady=(0, 21))
        # Tres columnas permiten leer las cifras sin competir con la ruta principal.
        details.grid_columnconfigure((0, 1, 2), weight=1, uniform="storage")
        # Conservamos etiquetas que recibirán el estado real del motor y sus datos.
        self.detail_labels: dict[str, ctk.CTkLabel] = {}
        # Definimos los tres indicadores que resultan útiles para mantenimiento cotidiano.
        specs: tuple[tuple[str, str], ...] = (("total_clients", "CLIENTES"), ("size_mb", "ESPACIO UTILIZADO"), ("journal_mode", "MODO DE ESCRITURA"))
        # Declaramos el índice que determina la posición del metadato.
        index: int
        # Declaramos cada clave y etiqueta de metadato.
        spec: tuple[str, str]
        # Construimos una columna compacta para cada indicador de almacenamiento.
        for index, spec in enumerate(specs):
            # Mostramos la etiqueta en un tono secundario antes de su valor.
            ctk.CTkLabel(details, text=spec[1], text_color=TEXT_SECONDARY, font=font(10, True), anchor="w").grid(row=0, column=index, sticky="w")
            # El marcador inicial indica que todavía no se completó la lectura.
            self.detail_labels[spec[0]] = ctk.CTkLabel(details, text="—", text_color=TEXT_PRIMARY, font=font(20, True), anchor="w")
            # Reservamos espacio debajo de la etiqueta para el valor actualizado.
            self.detail_labels[spec[0]].grid(row=1, column=index, sticky="w", pady=(5, 0))
        # Agrupamos respaldo y restauración en dos paneles equilibrados.
        maintenance: ctk.CTkFrame = ctk.CTkFrame(body, fg_color="transparent")
        # Extendemos las operaciones por todo el ancho del contenido.
        maintenance.grid(row=1, column=0, sticky="ew", pady=(0, 18))
        # Ambos paneles reciben el mismo ancho al redimensionar.
        maintenance.grid_columnconfigure((0, 1), weight=1, uniform="maintenance")
        # La copia de seguridad recibe un panel propio separado de la operación de reemplazo.
        backup_panel: ctk.CTkFrame = ctk.CTkFrame(maintenance, fg_color=BG_CARD, corner_radius=15)
        # Colocamos el respaldo a la izquierda con separación central discreta.
        backup_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 9))
        # Permitimos que su texto y botón utilicen el ancho disponible.
        backup_panel.grid_columnconfigure(0, weight=1)
        # Identificamos el flujo de protección mediante una etiqueta semántica verde.
        ctk.CTkLabel(backup_panel, text="01 / PROTEGER", text_color=COLOR_SUCCESS, font=font(10, True), anchor="w").grid(row=0, column=0, sticky="w", padx=22, pady=(21, 10))
        # Mostramos el nombre de la operación en lenguaje cotidiano.
        ctk.CTkLabel(backup_panel, text="Copia de seguridad", text_color=TEXT_PRIMARY, font=font(18, True), anchor="w").grid(row=1, column=0, sticky="w", padx=22)
        # Explicamos el alcance de una copia completa antes de solicitar la carpeta de destino.
        ctk.CTkLabel(backup_panel, text="Guarda una copia completa de tu cartera. Elige una carpeta de este equipo o una unidad externa.", text_color=TEXT_SECONDARY, font=font(12), justify="left", anchor="nw", wraplength=260, height=90).grid(row=2, column=0, sticky="ew", padx=22, pady=(10, 16))
        # El respaldo se ejecutará mediante la API segura de SQLite desde el controlador.
        self.backup_button: ctk.CTkButton = button(backup_panel, "Crear respaldo", self.create_backup, width=190)
        # Conservamos la acción alineada con el texto de su tarjeta.
        self.backup_button.grid(row=3, column=0, sticky="w", padx=22, pady=(0, 22))
        # Separamos la recuperación en una tarjeta con acento de advertencia.
        restore_panel: ctk.CTkFrame = ctk.CTkFrame(maintenance, fg_color=BG_CARD, corner_radius=15)
        # Colocamos la restauración a la derecha con el mismo tamaño visual.
        restore_panel.grid(row=0, column=1, sticky="nsew", padx=(9, 0))
        # Permitimos que su contenido mantenga márgenes estables al expandirse.
        restore_panel.grid_columnconfigure(0, weight=1)
        # Distinguimos la operación que reemplaza datos mediante color y texto explícito.
        ctk.CTkLabel(restore_panel, text="02 / RECUPERAR", text_color=COLOR_WARNING, font=font(10, True), anchor="w").grid(row=0, column=0, sticky="w", padx=22, pady=(21, 10))
        # Titulamos la operación con el mismo nivel jerárquico que la copia.
        ctk.CTkLabel(restore_panel, text="Restaurar tu cartera", text_color=TEXT_PRIMARY, font=font(18, True), anchor="w").grid(row=1, column=0, sticky="w", padx=22)
        # Informamos del reemplazo y la validación antes de elegir un archivo.
        ctk.CTkLabel(restore_panel, text="Recupera un respaldo .db validado. Reemplaza la cartera actual y conserva una copia previa de seguridad.", text_color=TEXT_SECONDARY, font=font(12), justify="left", anchor="nw", wraplength=260, height=90).grid(row=2, column=0, sticky="ew", padx=22, pady=(10, 16))
        # Requerimos una confirmación adicional después de elegir el respaldo concreto.
        self.restore_button: ctk.CTkButton = button(restore_panel, "Restaurar respaldo", self.choose_restore, secondary=True, width=190)
        # Alineamos la acción con el botón de la tarjeta vecina.
        self.restore_button.grid(row=3, column=0, sticky="w", padx=22, pady=(0, 22))
        # Un panel final ofrece recomendaciones breves y el resultado del último trabajo.
        advice: ctk.CTkFrame = ctk.CTkFrame(body, fg_color=BG_INPUT, border_width=1, border_color=BORDER, corner_radius=12)
        # Colocamos la información adicional debajo de las operaciones principales.
        advice.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        # Permitimos que la explicación ocupe toda la tarjeta.
        advice.grid_columnconfigure(0, weight=1)
        # Explicamos una política simple de copia que no necesita conocimientos técnicos.
        ctk.CTkLabel(advice, text="Un buen hábito: conserva una copia fuera de este equipo.", text_color=TEXT_PRIMARY, font=font(12, True), anchor="w").grid(row=0, column=0, sticky="w", padx=20, pady=(17, 5))
        # Aclaramos la diferencia entre exportación de clientes y respaldo completo.
        ctk.CTkLabel(advice, text="CSV y JSON sirven para compartir listados. El respaldo .db conserva también la configuración y el historial.", text_color=TEXT_SECONDARY, font=font(11), wraplength=600, justify="left", anchor="w").grid(row=1, column=0, sticky="w", padx=20, pady=(0, 12))
        # Conservamos un indicador de mantenimiento separado de los mensajes emergentes.
        self.operation_label: ctk.CTkLabel = ctk.CTkLabel(advice, text="Listo para realizar mantenimiento.", text_color=TEXT_SECONDARY, font=font(11), anchor="w", wraplength=600, justify="left")
        # Mantenemos el resultado visible durante el resto de la sesión de mantenimiento.
        self.operation_label.grid(row=2, column=0, sticky="w", padx=20, pady=(0, 17))
    # Consultamos estado real de archivos y SQLite desde el trabajador de la aplicación.
    def refresh(self) -> None:
        # Una nueva solicitud invalida lecturas antiguas que todavía pudieran estar pendientes.
        self.request_version += 1
        # Capturamos la versión que debe acompañar el resultado.
        version: int = self.request_version
        # Delegamos toda la E/S al controlador sin bloquear la ventana.
        self.app.run_task(self.app.controller.settings, partial(self._loaded, version), partial(self._load_failed, version))
    # Mostramos el estado recibido sólo cuando corresponde a la lectura vigente.
    def _loaded(self, version: int, settings: dict[str, str]) -> None:
        # Descartamos resultados anteriores a una actualización o restauración más reciente.
        if version != self.request_version:
            # No reemplazamos información actual con una lectura atrasada.
            return
        # Conservamos la configuración real para posteriores explicaciones de mantenimiento.
        self.current_settings = settings
        # Actualizamos el campo seleccionable con la ubicación exacta del archivo activo.
        self.path_variable.set(settings.get("database_path", "Ubicación no disponible"))
        # Indicamos la versión real del motor embebido y el estado de integridad relacional.
        self.connection_label.configure(text=f"●  SQLite {settings.get('sqlite_version', '')} · Integridad relacional {settings.get('foreign_keys', '')}", text_color=COLOR_SUCCESS)
        # Mostramos el número de registros presentes al momento de la consulta.
        self.detail_labels["total_clients"].configure(text=settings.get("total_clients", "—"))
        # Acompañamos el tamaño con su unidad real para evitar interpretaciones incorrectas.
        self.detail_labels["size_mb"].configure(text=f"{settings.get('size_mb', '—')} MiB")
        # Mostramos el modo efectivo de escritura en lugar de asumir su configuración.
        self.detail_labels["journal_mode"].configure(text=settings.get("journal_mode", "—"))
    # Solicitamos la carpeta de destino antes de iniciar una copia consistente.
    def create_backup(self) -> None:
        # Evitamos solicitudes duplicadas durante otra operación de mantenimiento.
        if self.busy:
            # Conservamos una única tarea de respaldo o recuperación por vista.
            return
        # El explorador nativo permite seleccionar también unidades externas conectadas.
        directory: str = filedialog.askdirectory(parent=self, title="Elegir carpeta para el respaldo", mustexist=True)
        # Una cancelación no inicia escrituras ni muestra errores innecesarios.
        if not directory:
            # Dejamos intacta la cartera y el estado de mantenimiento.
            return
        # Bloqueamos las acciones mientras el controlador copia una instantánea consistente.
        self._set_busy(True, "Creando respaldo completo…")
        # El trabajador utiliza la API de backup de SQLite para incluir correctamente datos en WAL.
        self.app.run_task(partial(self.app.controller.backup, Path(directory)), self._backed_up, self._failed)
    # Confirmamos una copia terminada e indicamos dónde fue guardada.
    def _backed_up(self, path: Path) -> None:
        # Rehabilitamos las operaciones una vez terminada la copia de seguridad.
        self._set_busy(False, f"Respaldo creado: {path.name}")
        # Actualizamos la información de tamaño y configuración desde el controlador.
        self.refresh()
        # Ofrecemos una confirmación breve visible sin apartar al usuario de la pantalla.
        self.app.notify("Copia de seguridad creada correctamente.")
        # Presentamos la ruta completa para poder localizar o copiar el respaldo recién generado.
        show_info(self, "Tu respaldo está listo", f"La copia completa se guardó en:\n\n{path}\n\nConserva otra copia en una unidad externa para protegerla ante fallos del equipo.")
    # Pedimos un archivo de respaldo y presentamos una confirmación antes de reemplazar datos.
    def choose_restore(self) -> None:
        # No abrimos un selector mientras existe otro mantenimiento pendiente.
        if self.busy:
            # La operación actual debe terminar antes de iniciar una recuperación.
            return
        # Limitamos el selector visual a bases SQLite sin confiar en la extensión como validación.
        source: str = filedialog.askopenfilename(parent=self, title="Seleccionar respaldo para restaurar", filetypes=[("Respaldo SQLite", "*.db"), ("Todos los archivos", "*.*")])
        # Cancelar el explorador conserva todos los datos actuales.
        if not source:
            # No mostramos confirmación cuando no se eligió un archivo.
            return
        # Explicamos exactamente qué archivo reemplazará la cartera y cómo se protege el estado previo.
        confirm(self, "Restaurar base de datos", f"Se reemplazará la cartera actual con el respaldo:\n\n{source}\n\nAntes de continuar, el sistema validará su estructura y conservará una copia de seguridad de los datos actuales. Los cambios posteriores a este respaldo dejarán de estar en la cartera activa.", partial(self._restore, Path(source)))
    # Ejecutamos la restauración exclusivamente después de la confirmación explícita.
    def _restore(self, source: Path) -> None:
        # Impedimos que un evento de confirmación duplicado repita el reemplazo.
        if self.busy:
            # Conservamos la exclusividad de la tarea de mantenimiento en curso.
            return
        # Invalidamos lecturas de estado realizadas antes de comenzar la restauración.
        self.request_version += 1
        # Bloqueamos las acciones e informamos del trabajo de validación y recuperación.
        self._set_busy(True, "Validando y restaurando el respaldo…")
        # El controlador valida, respalda y sustituye datos de forma protegida fuera de Tk.
        self.app.restore_database(source, self._restored, self._failed)
    # Informamos de la recuperación completada y mostramos la ubicación de la copia previa.
    def _restored(self, safety_backup: Path) -> None:
        # Rehabilitamos las acciones cuando el nuevo estado ya está confirmado en disco.
        self._set_busy(False, "Restauración completada. Tu cartera ya está actualizada.")
        # Leemos metadatos del archivo restaurado para actualizar recuento y tamaño.
        self.refresh()
        # Confirmamos el resultado con el aviso animado común.
        self.app.notify("Base de datos restaurada correctamente.")
        # Explicamos cómo recuperar el estado anterior si fuera necesario.
        show_info(self, "Restauración completada", f"El respaldo seleccionado ya es tu cartera activa.\n\nLa copia del estado anterior se conservó en:\n\n{safety_backup}\n\nAbre Dashboard o Gestión de clientes para consultar los datos restaurados.")
    # Sincronizamos disponibilidad de acciones y texto de progreso durante el mantenimiento.
    def _set_busy(self, busy: bool, message: str) -> None:
        # Conservamos el bloqueo lógico para proteger también llamadas programáticas.
        self.busy = busy
        # El respaldo no se puede repetir mientras otra operación está pendiente.
        self.backup_button.configure(state="disabled" if busy else "normal")
        # Restaurar tampoco puede ejecutarse simultáneamente desde esta pantalla.
        self.restore_button.configure(state="disabled" if busy else "normal")
        # El mensaje explica el estado actual sin depender únicamente de botones deshabilitados.
        self.operation_label.configure(text=message, text_color=TEXT_SECONDARY if busy else COLOR_SUCCESS)
    # Mostramos fallos de lectura únicamente cuando pertenecen a la consulta vigente.
    def _load_failed(self, version: int, error: Exception) -> None:
        # Ignoramos respuestas superadas por una nueva lectura del estado.
        if version == self.request_version:
            # Indicamos que no se pudo verificar el estado actual del almacenamiento.
            self.connection_label.configure(text="●  No se pudo consultar el almacenamiento", text_color=COLOR_WARNING)
            # Centralizamos log y explicación amigable del fallo en la aplicación.
            self.app.handle_error(error)
    # Conservamos la interfaz operativa cuando una copia o restauración falla.
    def _failed(self, error: Exception) -> None:
        # Liberamos el bloqueo de controles después de recibir una excepción recuperable.
        self._set_busy(False, "La operación no se completó. Revisa el mensaje e inténtalo nuevamente.")
        # Diferenciamos el fallo del estado de éxito con un color de advertencia.
        self.operation_label.configure(text_color=COLOR_WARNING)
        # El controlador y el manejador central preservan diagnóstico técnico y mensaje amigable.
        self.app.handle_error(error)
