# Habilitamos anotaciones diferidas para separar los tipos de la construcción de ventanas.
from __future__ import annotations
import argparse  # Interpretamos la comprobación opcional del ejecutable sin introducir servicios web.
import json  # Guardamos el resultado de la comprobación automática en un archivo legible.
import logging  # Centralizamos los fallos de aplicación para facilitar su diagnóstico local.
import os  # Leemos la ubicación de datos indicada por el usuario o por Windows.
import sys  # Distinguimos la ejecución desde fuentes del ejecutable distribuido.
import tkinter as tk  # Capturamos errores del motor nativo de ventanas y sus eventos.
from concurrent.futures import Future, ThreadPoolExecutor  # Serializamos la E/S fuera del hilo gráfico.
from logging.handlers import RotatingFileHandler  # Limitamos el tamaño del registro de errores.
from pathlib import Path  # Resolvemos rutas independientemente del directorio de la terminal.
from queue import Empty, Queue  # Comunicamos resultados de trabajo sin invocar Tk desde otro hilo.
from types import TracebackType  # Tipamos los fallos entregados por el motor de eventos.
from typing import Any, BinaryIO, Callable, Optional  # Expresamos los contratos de operaciones, archivos y respuestas.
import customtkinter as ctk  # Construimos una aplicación nativa con widgets oscuros.
from core.controller import CRMController  # Conectamos las vistas con las reglas del negocio.
from core.database import Database  # Delegamos conexiones y transacciones en la capa de datos.
from core.errors import CRMError  # Reconocemos mensajes de error preparados para el usuario.
from ui.components.dialogs import confirm, show_error  # Reutilizamos los diálogos de confirmación y fallo.
from ui.sidebar import Sidebar  # Mantenemos la navegación visible durante toda la sesión.
from ui.theme import BG_MAIN, BG_CARD, TEXT_PRIMARY, COLOR_SUCCESS  # Aplicamos la identidad visual común.
from ui.views.dashboard_view import DashboardView  # Presentamos los indicadores de la cartera.
from ui.views.register_view import RegisterView  # Presentamos el formulario de alta.
from ui.views.manage_view import ManageView  # Presentamos las búsquedas y operaciones sobre clientes.
from ui.views.settings_view import SettingsView  # Presentamos las herramientas de respaldo y restauración.

def resolve_data_dir() -> Path:  # Elegimos una carpeta persistente ajena al directorio temporal de PyInstaller.
    override: Optional[str] = os.environ.get("NEXUS_DATA_DIR")  # Admitimos una ubicación explícita para pruebas o instalaciones portátiles.
    if override:  # Damos prioridad a una elección consciente del administrador.
        return Path(override).expanduser().resolve()  # Convertimos la configuración en una ruta absoluta estable.
    if not getattr(sys, "frozen", False):  # Detectamos la ejecución normal del código fuente.
        return Path(__file__).resolve().parent  # Conservamos la estructura database/clientes.db solicitada en desarrollo.
    if sys.platform == "win32":  # Utilizamos la carpeta personal escribible incluso al instalar en Program Files.
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "NexusCRM"  # Aislamos los datos de cada cuenta de Windows.
    if sys.platform == "darwin":  # Respetamos la ubicación habitual de datos de aplicaciones en macOS.
        return Path.home() / "Library" / "Application Support" / "NexusCRM"  # Separamos documentos persistentes de recursos empaquetados.
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "NexusCRM"  # Respetamos la convención XDG en Linux.

def configure_logging(data_dir: Path) -> None:  # Preparamos diagnósticos antes de abrir la base de datos.
    data_dir.mkdir(parents=True, exist_ok=True)  # Creamos la ubicación local sin depender de intervención manual.
    handler: RotatingFileHandler = RotatingFileHandler(data_dir / "error_log.txt", maxBytes=2_000_000, backupCount=3, encoding="utf-8")  # Conservamos hasta cuatro archivos de diagnóstico acotados.
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))  # Asociamos cada fallo a su momento y módulo.
    logging.getLogger().setLevel(logging.WARNING)  # Evitamos registrar datos de clientes durante el uso normal.
    logging.getLogger().addHandler(handler)  # Hacemos que también los módulos internos escriban en el registro común.

class InstanceLock:  # Evitamos dos sesiones de Nexus sobre el mismo archivo durante una restauración.
    def __init__(self, data_dir: Path) -> None:  # Asociamos el bloqueo a la ubicación persistente elegida para la cartera.
        self.path: Path = data_dir / ".nexus.lock"  # Utilizamos una ruta común para el ejecutable y las dos versiones fuente.
        self.stream: Optional[BinaryIO] = None  # Conservamos el descriptor cuyo bloqueo liberará el sistema al salir.

    def acquire(self) -> None:  # Solicitamos exclusividad sin dejar archivos de bloqueo obsoletos tras un apagado.
        try:  # Capturamos tanto permisos como la presencia de otra instancia activa.
            self.stream = self.path.open("a+b")  # Abrimos un marcador reutilizable cuyo contenido no contiene datos personales.
            self.stream.seek(0, 2)  # Medimos el marcador sin modificar los datos de una instancia existente.
            if self.stream.tell() == 0:  # Garantizamos un byte que pueda bloquear Windows.
                self.stream.write(b"0")  # Materializamos el rango mínimo requerido por msvcrt.
                self.stream.flush()  # Hacemos visible el byte antes de solicitar su bloqueo.
            self.stream.seek(0)  # Establecemos el mismo rango de bloqueo en todas las instancias.
            if sys.platform == "win32":  # Utilizamos el mecanismo de bloqueo de archivos del sistema Windows.
                import msvcrt  # Importamos la API disponible exclusivamente en esta plataforma.
                msvcrt.locking(self.stream.fileno(), msvcrt.LK_NBLCK, 1)  # Fallamos inmediatamente si Nexus ya mantiene esta cartera abierta.
            else:  # Utilizamos el bloqueo consultivo equivalente en macOS y Linux.
                import fcntl  # Cargamos la API POSIX solo cuando está disponible.
                fcntl.flock(self.stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)  # Conservamos exclusividad hasta cerrar el descriptor.
        except OSError as error:  # Traducimos bloqueo ocupado o permisos insuficientes a una instrucción comprensible.
            self.release()  # Cerramos el descriptor de una solicitud que no llegó a adquirir el bloqueo.
            raise CRMError("Nexus CRM ya está abierto con esta carpeta de datos, o no se puede escribir en ella. Revisa la otra ventana y los permisos.") from error  # Evitamos carreras al reemplazar la base durante mantenimiento.

    def release(self) -> None:  # Liberamos el bloqueo por cierre del descriptor, sin borrar un marcador usado por otro proceso.
        if self.stream is not None:  # Solo cerramos un recurso previamente abierto.
            self.stream.close()  # Dejamos que el sistema operativo libere automáticamente el bloqueo asociado.
            self.stream = None  # Evitamos reutilizar una referencia de archivo cerrada.

class NexusApplication(ctk.CTk):  # Coordinamos el ciclo de vida sin mezclar consultas SQL con widgets.
    def __init__(self, data_dir: Optional[Path] = None, smoke_test: bool = False) -> None:  # Permitimos datos aislados para verificar el mismo programa que se distribuye.
        ctk.set_appearance_mode("Dark")  # Forzamos el contraste oscuro en todos los componentes.
        ctk.set_default_color_theme("blue")  # Cargamos la base oficial y aplicamos después el acento púrpura.
        super().__init__()  # Inicializamos el intérprete Tcl/Tk y la ventana nativa principal.
        self.data_dir: Path = data_dir if data_dir is not None else resolve_data_dir()  # Fijamos la ubicación persistente de esta sesión.
        self.smoke_test: bool = smoke_test  # Activamos recorridos de diagnóstico solo mediante una opción explícita.
        self.errors: list[str] = []  # Conservamos fallos observados para las comprobaciones automáticas.
        self._closing: bool = False  # Impedimos nuevas operaciones al iniciar el cierre.
        self._ready: bool = False  # Impedimos usar una base que aún no superó la validación de arranque.
        self._maintenance: bool = False  # Bloqueamos acciones y navegación mientras cambia la identidad completa de la cartera.
        self._pending: int = 0  # Contamos trabajos para esperar transacciones antes de salir.
        self._executor: ThreadPoolExecutor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="nexus-db")  # Serializamos consultas y mantenimiento fuera de Tk.
        self._results: Queue[tuple[Future[Any], Callable[[Any], None], Optional[Callable[[Exception], None]]]] = Queue()  # Transportamos resultados y sus receptores al hilo gráfico.
        self._views: dict[str, ctk.CTkFrame] = {}  # Guardamos formularios para conservar entradas al navegar.
        self.current_page: str = ""  # Identificamos la pantalla activa para pruebas y navegación.
        self._toast: Optional[ctk.CTkFrame] = None  # Conservamos la notificación actual para reemplazarla de forma segura.
        self._toast_job: Optional[str] = None  # Registramos el temporizador de retirada para cancelarlo al renovar avisos.
        self.title("Nexus CRM Enterprise - Sistema de Gestión de Clientes v2.4.0")  # Identificamos la aplicación en la barra del sistema operativo.
        self.geometry("1280x768")  # Ofrecemos el área inicial de trabajo solicitada.
        self.minsize(1024, 600)  # Conservamos espacio suficiente para controles y formularios.
        icon_path: Path = Path(__file__).resolve().parent / "assets" / "icon.ico"  # Buscamos el recurso tanto en fuentes como dentro del paquete de PyInstaller.
        if sys.platform == "win32" and icon_path.is_file():  # Permitimos que main.py funcione solo aunque no se copien recursos opcionales.
            try:  # Un icono ausente o incompatible no debe impedir acceder a los clientes.
                self.iconbitmap(str(icon_path))  # Asociamos la marca al título y la barra de tareas nativa.
            except tk.TclError:  # Toleramos únicamente fallos cosméticos del motor de ventanas.
                logging.getLogger("nexus.app").warning("No se pudo aplicar el icono de la ventana", exc_info=True)  # Conservamos el diagnóstico sin interrumpir la sesión.
        self.configure(fg_color=BG_MAIN)  # Extendemos el fondo profundo hasta los bordes del contenido.
        self.grid_rowconfigure(0, weight=1)  # Permitimos que ambos paneles ocupen toda la altura.
        self.grid_columnconfigure(1, weight=1)  # Asignamos el crecimiento horizontal al contenido principal.
        self.controller: CRMController = CRMController(Database(self.data_dir / "database" / "clientes.db"))  # Inyectamos la capa de datos en el mediador del negocio.
        self.sidebar: Sidebar = Sidebar(self, self)  # Construimos navegación y estado de conexión con un ancho estable.
        self.sidebar.grid(row=0, column=0, sticky="ns")  # Anclamos el menú al lateral izquierdo.
        self.sidebar.set_connected(False)  # Evitamos anunciar conexión antes de comprobar SQLite.
        self.sidebar.set_navigation_enabled(False)  # Habilitamos acceso a datos únicamente después de validar el esquema.
        self.content: ctk.CTkFrame = ctk.CTkFrame(self, fg_color=BG_MAIN, corner_radius=0)  # Reservamos el contenedor de las cuatro vistas.
        self.content.grid(row=0, column=1, sticky="nsew")  # Expandimos el área de trabajo con la ventana.
        self.content.grid_rowconfigure(0, weight=1)  # Permitimos que las vistas llenen el contenedor.
        self.content.grid_columnconfigure(0, weight=1)  # Evitamos márgenes vacíos al ampliar horizontalmente.
        self.protocol("WM_DELETE_WINDOW", self.request_close)  # Aplicamos confirmación también al botón nativo de cerrar.
        self.after(40, self._drain_results)  # Iniciamos la entrega periódica de resultados en el hilo principal.
        self._submit_task(self.controller.database.initialize, self._initialized, self._startup_failed)  # Ejecutamos el único trabajo permitido antes de habilitar las operaciones normales.

    def _startup_failed(self, error: Exception) -> None:  # Finalizamos también los diagnósticos cuando no se puede abrir la base local.
        self._ready = False  # Conservamos cerrada la barrera de acceso después de un rechazo de esquema o integridad.
        ctk.CTkLabel(self.content, text="No se pudo abrir la cartera.\nRevisa el mensaje de error y vuelve a iniciar Nexus CRM.", text_color=TEXT_PRIMARY, font=("Segoe UI", 17), wraplength=600).grid(row=0, column=0, padx=35, pady=35)  # Explicamos por qué las acciones permanecen deshabilitadas.
        self.handle_error(error)  # Registramos la causa y explicamos el fallo al usuario interactivo.
        if self.smoke_test:  # Evitamos dejar un diagnóstico esperando una inicialización que ya falló.
            self._smoke_step(4)  # Escribimos el resultado fallido y cerramos la ejecución de comprobación.

    def _initialized(self, result: Any) -> None:  # Abrimos el panel solo después de preparar la base local.
        self._ready = True  # Permitimos operaciones únicamente sobre una estructura validada.
        self.sidebar.set_navigation_enabled(True)  # Activamos los destinos una vez concluido correctamente el arranque.
        self.sidebar.set_connected(True)  # Comunicamos que SQLite está disponible y configurado.
        self.navigate("dashboard")  # Elegimos el resumen como punto de entrada.
        if self.smoke_test:  # Recorremos las vistas únicamente durante una comprobación solicitada.
            self.after(200, lambda: self._smoke_step(0))  # Esperamos al primer dibujo antes de recorrer la interfaz.

    def navigate(self, page: str) -> None:  # Intercambiamos pantallas manteniendo los widgets del menú.
        if self._closing or not self._ready or self._maintenance:  # Conservamos una pantalla estable durante arranque, restauración o cierre.
            return  # Evitamos actuar sobre selecciones de una cartera que ya no representa los datos activos.
        views: dict[str, Any] = {"dashboard": DashboardView, "register": RegisterView, "manage": ManageView, "settings": SettingsView}  # Declaramos la relación entre destinos y pantallas.
        if page not in views:  # Detectamos solicitudes de navegación inválidas durante el desarrollo.
            raise ValueError("Pantalla desconocida")  # Hacemos visible el error en lugar de ignorarlo.
        if page not in self._views:  # Creamos cada vista una sola vez para conservar su estado.
            self._views[page] = views[page](self.content, self)  # Inyectamos los servicios comunes sin consultas directas desde la ventana.
            self._views[page].grid(row=0, column=0, sticky="nsew")  # Superponemos las vistas en el mismo espacio adaptable.
        self.current_page = page  # Actualizamos la referencia del destino visible.
        self._views[page].tkraise()  # Situamos la vista elegida delante de las demás.
        self.sidebar.set_active(page)  # Marcamos el destino actual en el menú.
        self._views[page].refresh()  # Solicitamos los datos vigentes mediante el contrato de cada vista.

    def run_task(self, work: Callable[[], Any], on_success: Callable[[Any], None], on_error: Optional[Callable[[Exception], None]] = None) -> None:  # Proporcionamos un único puente seguro entre la E/S y Tk.
        if self._closing:  # Rechazamos nuevas tareas una vez confirmado el cierre.
            return  # Conservamos el orden de finalización de los trabajos existentes.
        if not self._ready or self._maintenance:  # Aplicamos la barrera también a eventos tardíos y llamadas que no procedan del menú.
            error: CRMError = CRMError("La cartera no está disponible todavía. Espera a que termine la inicialización o la restauración.")  # Explicamos por qué no se ejecutó la solicitud.
            if on_error is not None:  # Permitimos que un formulario restablezca sus controles después del rechazo.
                on_error(error)  # Entregamos el rechazo sin encolar una operación sobre datos incompatibles.
            else:  # Conservamos diagnóstico incluso si la vista no proporcionó tratamiento específico.
                self.handle_error(error)  # Comunicamos que no se hizo ningún cambio.
            return  # Impedimos que el trabajo alcance el ejecutor de base de datos.
        self._submit_task(work, on_success, on_error)  # Encolamos únicamente solicitudes que superaron la barrera global.

    def _submit_task(self, work: Callable[[], Any], on_success: Callable[[Any], None], on_error: Optional[Callable[[Exception], None]] = None) -> None:  # Compartimos el transporte interno con arranque y mantenimiento exclusivos.
        self._pending += 1  # Registramos el trabajo antes de que pueda terminar.
        future: Future[Any] = self._executor.submit(work)  # Ejecutamos la función en el trabajador dedicado.
        future.add_done_callback(lambda completed: self._results.put((completed, on_success, on_error)))  # Encolamos la entrega sin llamar a métodos Tk desde el trabajador.

    def restore_database(self, source: Path, on_success: Callable[[Path], None], on_error: Callable[[Exception], None]) -> None:  # Coordinamos el reemplazo con una barrera que abarca todas las vistas.
        if self._closing or not self._ready or self._maintenance or self._pending:  # Exigimos que ningún resultado anterior pueda aplicarse después del reemplazo.
            on_error(CRMError("Espera a que terminen las operaciones pendientes antes de restaurar el respaldo."))  # Permitimos volver a intentar cuando la cartera esté estable.
            return  # No iniciamos una restauración si ya existe trabajo sobre el estado anterior.
        self._maintenance = True  # Bloqueamos inmediatamente cualquier nueva acción antes de enviar el reemplazo al trabajador.
        self.sidebar.set_navigation_enabled(False)  # Evitamos volver a una selección perteneciente a la cartera anterior.
        manage: Any = self._views.get("manage")  # Consultamos si existe una búsqueda con debounce pendiente.
        if manage is not None and manage.search_job is not None:  # Cancelamos consultas que aún no llegaron a la cola de trabajo.
            manage.after_cancel(manage.search_job)  # Impedimos que el temporizador intente leer durante la restauración.
            manage.search_job = None  # Marcamos que no queda una búsqueda pendiente.

        def succeeded(safety_backup: Path) -> None:  # Invalidamos representaciones del estado anterior antes de permitir nuevas acciones.
            page: str  # Declaramos cada vista que contiene métricas o identidades de clientes consultados.
            for page in ("dashboard", "manage"):  # Recreamos estas pantallas para eliminar filas, selección y editores antiguos.
                view: Optional[ctk.CTkFrame] = self._views.pop(page, None)  # Retiramos la referencia que podría conservar un ID reutilizado en el respaldo.
                if view is not None:  # Destruimos únicamente pantallas que llegaron a construirse.
                    view.destroy()  # Liberamos widgets y posibles modales asociados a la cartera anterior.
            self._maintenance = False  # Reabrimos la barrera solo después de invalidar el estado visual obsoleto.
            self.sidebar.set_navigation_enabled(True)  # Devolvemos acceso a las pantallas que leerán los datos restaurados.
            on_success(safety_backup)  # Permitimos al panel mostrar la copia preventiva y consultar el nuevo estado.

        def failed(error: Exception) -> None:  # Rehabilitamos la aplicación sin invalidar datos cuando la restauración fue rechazada.
            self._maintenance = False  # Retiramos la barrera tras terminar la operación exclusiva.
            self.sidebar.set_navigation_enabled(True)  # Permitimos seguir trabajando con la cartera que continúa activa.
            on_error(error)  # Conservamos el tratamiento visual y diagnóstico de la vista de mantenimiento.

        self._submit_task(lambda: self.controller.restore(source), succeeded, failed)  # Ejecutamos el reemplazo como único trabajo autorizado durante mantenimiento.

    def _drain_results(self) -> None:  # Procesamos exclusivamente desde el hilo de eventos los trabajos terminados.
        future: Future[Any]  # Declaramos el tipo de resultado transportado por el trabajador.
        on_success: Callable[[Any], None]  # Declaramos el receptor de un resultado correcto.
        on_error: Optional[Callable[[Exception], None]]  # Declaramos el tratamiento opcional de errores de una operación.
        while True:  # Vaciamos los resultados disponibles sin bloquear la aplicación.
            try:  # La cola vacía es una condición normal del ciclo gráfico.
                future, on_success, on_error = self._results.get_nowait()  # Extraemos una operación completada y sus receptores.
            except Empty:  # Terminamos el ciclo cuando no quedan respuestas inmediatas.
                break  # Devolvemos tiempo de ejecución al motor de ventanas.
            self._pending -= 1  # Marcamos la operación como terminada antes de invocar su receptor.
            try:  # También capturamos errores de renderizado derivados de una respuesta.
                result: Any = future.result()  # Recuperamos el dato o reproducimos la excepción original.
                if not self._closing:  # Evitamos actualizar formularios durante la salida confirmada.
                    on_success(result)  # Entregamos la respuesta dentro del hilo que creó los widgets.
            except Exception as error:  # Evitamos que un fallo de un trabajo detenga el bucle gráfico.
                if on_error is not None and not self._closing:  # Permitimos que el formulario reactive sus controles y detalle el problema.
                    try:  # Protegemos también el receptor específico contra errores inesperados.
                        on_error(error)  # Delegamos la presentación cuando la vista tiene información adicional.
                    except Exception as callback_error:  # Mantenemos el canal común operativo incluso si falla la vista.
                        self.handle_error(callback_error)  # Informamos del fallo de presentación con diagnóstico local.
                else:  # Presentamos el mensaje común cuando no hay tratamiento específico.
                    self.handle_error(error)  # Conservamos trazabilidad y una explicación visible.
        if self._closing and self._pending == 0:  # Esperamos a que las transacciones acaben antes de destruir Tk.
            self._executor.shutdown(wait=False)  # Liberamos el trabajador ya inactivo.
            self.destroy()  # Cerramos la aplicación sin abandonar una escritura en curso.
            return  # No programamos nuevos eventos sobre una ventana destruida.
        self.after(40, self._drain_results)  # Renovamos el sondeo liviano mientras la aplicación permanece abierta.

    def handle_error(self, error: Exception) -> None:  # Centralizamos la respuesta amigable a fallos inesperados.
        logging.getLogger("nexus.app").error("Operación fallida", exc_info=(type(error), error, error.__traceback__))  # Conservamos el contexto técnico en el registro local.
        message: str = str(error) if isinstance(error, CRMError) else "No se pudo completar la operación. Revise los permisos y el espacio disponible. El detalle está en error_log.txt."  # Evitamos exponer trazas técnicas en la ventana.
        self.errors.append(message)  # Permitimos detectar fallos incluso cuando se ejecuta sin consola.
        if not self.smoke_test and not self._closing:  # Los diagnósticos automáticos deben terminar sin interacción humana.
            show_error(self, message)  # Presentamos un modal visible con instrucciones comprensibles.

    def report_callback_exception(self, exc: type[BaseException], value: BaseException, traceback: Optional[TracebackType]) -> None:  # Interceptamos los fallos de callbacks que Tk normalmente imprimiría en consola.
        self.handle_error(value if isinstance(value, Exception) else RuntimeError(str(value)))  # Unificamos los errores gráficos con el mismo canal de diagnóstico.

    def notify(self, message: str) -> None:  # Mostramos confirmaciones temporales sin interrumpir la tarea del usuario.
        if self._toast_job is not None:  # Retiramos el temporizador correspondiente al aviso anterior.
            self.after_cancel(self._toast_job)  # Evitamos que un aviso viejo cierre uno nuevo.
        if self._toast is not None:  # Sustituimos avisos consecutivos sin acumular widgets invisibles.
            self._toast.destroy()  # Liberamos la tarjeta anterior.
        self._toast = ctk.CTkFrame(self, fg_color=BG_CARD, border_color=COLOR_SUCCESS, border_width=1, corner_radius=12)  # Diferenciamos la confirmación mediante un borde verde suave.
        ctk.CTkLabel(self._toast, text="✓  " + message, text_color=TEXT_PRIMARY, wraplength=430, font=("Segoe UI", 13)).pack(padx=22, pady=14)  # Mostramos una explicación breve y adaptable.
        self._animate_toast(0)  # Deslizamos el aviso hasta su posición final.
        self._toast_job = self.after(4500, self._hide_toast)  # Permitimos leerlo antes de retirarlo automáticamente.

    def _animate_toast(self, step: int) -> None:  # Animamos mediante eventos breves sin pausas bloqueantes.
        if self._toast is None or not self._toast.winfo_exists():  # Comprobamos que el aviso siga siendo válido.
            return  # Abandonamos animaciones correspondientes a un aviso destruido.
        self._toast.place(relx=1, rely=1, x=-26, y=55 - min(step, 8) * 10, anchor="se")  # Movemos la tarjeta desde el borde inferior.
        self._toast.lift()  # Conservamos el aviso por encima de las vistas.
        if step < 8:  # Acotamos la duración a ocho pasos ligeros.
            self.after(16, lambda: self._animate_toast(step + 1))  # Programamos el siguiente fotograma sin detener Tk.

    def _hide_toast(self) -> None:  # Retiramos una notificación cuyo tiempo de lectura terminó.
        if self._toast is not None:  # Evitamos operar sobre una referencia vacía.
            self._toast.destroy()  # Liberamos sus recursos gráficos.
        self._toast = None  # Marcamos que no hay una notificación visible.
        self._toast_job = None  # Limpiamos el identificador del temporizador consumido.

    def request_close(self) -> None:  # Solicitamos una confirmación antes de cerrar la sesión local.
        if not self._closing:  # Evitamos duplicar solicitudes durante el cierre.
            confirm(self, "Salir de Nexus CRM", "¿Desea cerrar el sistema? Los cambios guardados permanecerán en esta computadora.", self._begin_close)  # Explicamos el alcance de salir del programa.

    def _begin_close(self) -> None:  # Iniciamos una salida ordenada tras la confirmación del usuario.
        self._closing = True  # Impedimos nuevas operaciones mientras finalizan las ya encoladas.
        self.title("Nexus CRM · Finalizando operaciones…")  # Informamos si una copia o transacción tarda en terminar.

    def destroy(self) -> None:  # Retiramos temporizadores antes de destruir el único intérprete gráfico de la aplicación.
        timer: str  # Declaramos cada identificador de callback programado dentro de este intérprete Tcl/Tk.
        try:  # Toleramos que una salida anterior ya haya liberado la ventana.
            for timer in self.tk.call("after", "info"):  # Incluimos animaciones, sondeo de resultados y eventos internos de los widgets.
                self.tk.call("after", "cancel", timer)  # Cancelamos el evento sin borrar comandos que cada widget liberará durante su propia destrucción.
        except tk.TclError:  # Una raíz ya destruida no conserva temporizadores que debamos cancelar.
            logging.getLogger("nexus.app").debug("Los temporizadores gráficos ya estaban liberados")  # Conservamos un diagnóstico opcional sin producir un aviso al usuario.
        super().destroy()  # Liberamos las ventanas nativas después de retirar sus eventos diferidos.

    def _smoke_step(self, index: int) -> None:  # Comprobamos todas las pantallas usando el mismo ejecutable distribuido.
        pages: list[str] = ["dashboard", "register", "manage", "settings"]  # Definimos los destinos que deben construirse sin fallos.
        if self._pending:  # Esperamos la respuesta de la vista actual antes de continuar.
            self.after(100, lambda: self._smoke_step(index))  # Cedemos control al bucle gráfico durante la espera.
            return  # Conservamos el índice hasta que termine el trabajo.
        if index < len(pages):  # Abrimos cada pantalla del recorrido de comprobación.
            self.navigate(pages[index])  # Construimos widgets y ejecutamos sus consultas reales.
            self.after(200, lambda: self._smoke_step(index + 1))  # Damos tiempo a la maquetación antes del siguiente destino.
            return  # Aplazamos el informe hasta recorrer todos los destinos.
        report: dict[str, Any] = {"ok": not self.errors, "pages": list(self._views), "errors": self.errors, "database": str(self.controller.database.path)}  # Resumimos hechos observados sin datos personales.
        try:  # Tratamos también la escritura del informe como una operación que puede fallar.
            (self.data_dir / "smoke_result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")  # Dejamos evidencia verificable para pruebas del binario sin consola.
        except OSError as error:  # Registramos un fallo de permisos o disco en el diagnóstico.
            self.handle_error(error)  # Conservamos la evidencia en error_log.txt cuando sea posible.
        finally:  # Terminamos el modo de comprobación tanto con éxito como con fallo.
            self._begin_close()  # Cerramos después de completar los trabajos pendientes.

def main() -> None:  # Ofrecemos el mismo punto de entrada al script y al ejecutable nativo.
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Nexus CRM Enterprise local")  # Documentamos la opción de diagnóstico sin requerir argumentos normales.
    parser.add_argument("--smoke-test", action="store_true", help="Comprueba las cuatro vistas y escribe smoke_result.json")  # Facilitamos validar un ejecutable recién construido.
    arguments: argparse.Namespace = parser.parse_args()  # Leemos las opciones explícitas de esta ejecución.
    application: Optional[NexusApplication] = None  # Permitimos limpiar recursos incluso si falla la inicialización.
    instance_lock: Optional[InstanceLock] = None  # Conservamos la exclusividad durante toda la vida de la aplicación.
    try:  # Protegemos la creación de directorios, registro y ventana desde el inicio.
        data_dir: Path = resolve_data_dir()  # Elegimos una ubicación persistente antes de configurar el registro.
        configure_logging(data_dir)  # Preparamos la evidencia de errores de las capas internas.
        instance_lock = InstanceLock(data_dir)  # Compartimos el mismo bloqueo entre app.py, main.py y el ejecutable.
        instance_lock.acquire()  # Impedimos restauraciones simultáneas desde dos sesiones del producto.
        application = NexusApplication(data_dir, smoke_test=arguments.smoke_test)  # Construimos la aplicación con sus servicios desacoplados.
        application.mainloop()  # Entregamos el control al motor nativo de eventos.
    except Exception as error:  # Cubrimos fallos de arranque que ocurran antes de los callbacks habituales.
        logging.getLogger("nexus.startup").exception("No se pudo iniciar Nexus CRM")  # Registramos la causa cuando el sistema de archivos lo permite.
        if not arguments.smoke_test:  # Evitamos bloquear las verificaciones automáticas con un diálogo.
            from tkinter import messagebox  # Utilizamos el diálogo nativo incluso si no se pudo construir el tema.
            messagebox.showerror("No se pudo iniciar Nexus CRM", "Revise los permisos de la carpeta de datos y las dependencias instaladas.\n\n" + str(error))  # Explicamos por qué no se abrió la ventana.
        raise SystemExit(1) from error  # Comunicamos el fallo a herramientas de instalación o diagnóstico.
    finally:  # Liberamos el trabajador también cuando el bucle termina por un fallo inesperado.
        if application is not None:  # Accedemos solo a una aplicación construida correctamente.
            application._executor.shutdown(wait=True)  # Permitimos concluir operaciones SQLite antes de finalizar Python.
        if instance_lock is not None:  # Liberamos la exclusividad incluso si la construcción de la ventana falló.
            instance_lock.release()  # Permitimos abrir nuevamente la misma cartera desde otra sesión.

if __name__ == "__main__":  # Evitamos abrir ventanas al importar clases desde las pruebas.
    main()  # Iniciamos la sesión únicamente al ejecutar este archivo directamente.
