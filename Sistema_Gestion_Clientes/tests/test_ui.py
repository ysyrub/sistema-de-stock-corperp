# Diferimos las anotaciones para verificar la aplicación real sin dependencias circulares.
from __future__ import annotations
import json  # Inspeccionamos los archivos escritos por las acciones de la interfaz.
import os  # Activamos pruebas gráficas y capturas solo cuando se solicitan explícitamente.
import tempfile  # Aislamos la cartera de comprobación de los datos de producción.
import threading  # Coordinamos una restauración detenida para comprobar barreras ante eventos simultáneos.
import time  # Acotamos las esperas del bucle gráfico con un reloj monotónico.
import unittest  # Describimos un recorrido verificable mediante aserciones estándar.
from pathlib import Path  # Administramos destinos temporales y capturas de evidencia.
from typing import Any, Callable  # Expresamos condiciones de espera y widgets heterogéneos.
from unittest.mock import patch  # Sustituimos exclusivamente los selectores de archivo que requieren interacción humana.
from PIL import ImageGrab  # Capturamos la ventana construida por la aplicación para revisar su composición.
from app import InstanceLock, NexusApplication  # Ejercemos las clases de producción en lugar de una interfaz simulada.
from core.errors import CRMError  # Comprobamos el bloqueo exclusivo entre sesiones del mismo directorio.
from core.controller import CRMController  # Preparamos una cartera distinta con identificadores coincidentes para probar restauraciones.
from core.database import Database  # Construimos el respaldo alternativo mediante el esquema real del producto.
from ui.components.dialogs import MessageDialog  # Identificamos confirmaciones reales antes de aceptar o cancelar.
from test_core import sample_client  # Compartimos los datos ficticios ya empleados en las pruebas del núcleo.

@unittest.skipUnless(os.environ.get("NEXUS_GUI_TEST") == "1", "Active NEXUS_GUI_TEST=1 para verificar las ventanas nativas")  # Evitamos abrir ventanas durante pruebas ordinarias sin escritorio.
class NativeInterfaceTests(unittest.TestCase):  # Verificamos formularios, selección, modales y callbacks sobre Tk real.
    def setUp(self) -> None:  # Creamos una única aplicación por recorrido sobre datos temporales.
        self.temporary: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="nexus_ui_")  # Reservamos almacenamiento que se retirará al terminar.
        self.directory: Path = Path(self.temporary.name)  # Compartimos una ubicación para datos y exportaciones de prueba.
        self.app: NexusApplication = NexusApplication(self.directory)  # Construimos todos los servicios reales con la base aislada.
        self.app.geometry("1280x768+10+10")  # Colocamos la ventana en una zona visible para revisar capturas reproducibles.
        self.pump(lambda: self.app.current_page == "dashboard" and self.app._pending == 0)  # Esperamos inicialización y primera consulta sin bloquear los eventos.
        self.app.smoke_test = True  # Registramos errores esperados sin abrir modales que requieran intervención externa.

    def tearDown(self) -> None:  # Cerramos trabajos y ventanas aun si una aserción interrumpe el recorrido.
        self.app._closing = True  # Impedimos que callbacks pendientes encolen consultas nuevas.
        self.app._executor.shutdown(wait=True)  # Permitimos terminar las escrituras ya iniciadas.
        if self.app.winfo_exists():  # Destruimos solamente una raíz que aún tenga recursos nativos.
            self.app.destroy()  # Liberamos Tk antes de eliminar el directorio de datos.
        self.temporary.cleanup()  # Retiramos exclusivamente los archivos ficticios de la prueba.

    def pump(self, condition: Callable[[], bool], timeout: float = 12.0) -> None:  # Esperamos una condición ejecutando el motor real de eventos.
        deadline: float = time.monotonic() + timeout  # Establecemos un límite para detectar bloqueos o callbacks perdidos.
        while time.monotonic() < deadline:  # Cedemos tiempo a Tk y al trabajador hasta obtener el resultado esperado.
            self.app.update()  # Procesamos dibujos, temporizadores y resultados de la cola en el hilo correcto.
            if condition():  # Finalizamos inmediatamente después de observar la condición verificable.
                return  # Evitamos esperas fijas que volverían lenta o frágil la comprobación.
            time.sleep(0.01)  # Cedemos brevemente el procesador al trabajador de base de datos.
        self.fail("La interfaz no alcanzó el estado esperado; errores: " + repr(self.app.errors))  # Presentamos evidencia útil si una acción no termina.

    def snapshot(self, name: str) -> None:  # Conservamos evidencias visuales solo cuando se configuró un destino.
        target: str | None = os.environ.get("NEXUS_CAPTURE_DIR")  # Leemos el directorio explícito solicitado por la verificación.
        if target is None:  # Mantenemos las pruebas ordinarias libres de nuevos artefactos gráficos.
            return  # La comprobación funcional continúa sin depender de capturas.
        directory: Path = Path(target)  # Convertimos el destino a una ruta portable.
        directory.mkdir(parents=True, exist_ok=True)  # Preparamos el contenedor de evidencia visual.
        self.app._hide_toast()  # Dejamos visibles los controles que debe evaluar la captura.
        self.app.lift()  # Situamos la aplicación comprobada sobre otras ventanas durante la captura.
        settled: float = time.monotonic() + 0.3  # Permitimos que termine la animación nativa de cierre de ventanas de Windows.
        self.pump(lambda: time.monotonic() >= settled)  # Procesamos eventos durante la espera para evitar capturas con restos del modal anterior.
        bounds: tuple[int, int, int, int] = (self.app.winfo_rootx(), self.app.winfo_rooty(), self.app.winfo_rootx() + self.app.winfo_width(), self.app.winfo_rooty() + self.app.winfo_height())  # Limitamos la imagen al área cliente de la aplicación.
        ImageGrab.grab(bbox=bounds).save(directory / f"{name}.png")  # Guardamos solamente la ventana con los datos ficticios de prueba.

    def dialogs(self, widget: Any) -> list[MessageDialog]:  # Localizamos confirmaciones independientemente de la vista que las haya creado.
        result: list[MessageDialog] = []  # Acumulamos ventanas de confirmación aún existentes.
        child: Any  # Declaramos cada elemento de la jerarquía gráfica que inspeccionaremos.
        for child in widget.winfo_children():  # Recorremos widgets reales del árbol de Tk.
            if isinstance(child, MessageDialog):  # Reconocemos los diálogos que protegen acciones destructivas.
                result.append(child)  # Conservamos su instancia para aceptar o cancelar de manera explícita.
            result.extend(self.dialogs(child))  # Incluimos diálogos creados dentro de paneles anidados.
        return result  # Devolvemos objetos reales sin sustituir la lógica de confirmación.

    def test_complete_native_customer_workflow(self) -> None:  # Recorremos alta, errores, búsqueda, edición, exportación y eliminación confirmada.
        self.assertEqual(self.app.errors, [])  # Exigimos un arranque sin errores técnicos ocultos.
        self.app.navigate("register")  # Abrimos la misma pantalla que selecciona el menú lateral.
        register: Any = self.app._views["register"]  # Recuperamos el formulario construido por la aplicación.
        register.form.fill(sample_client())  # Introducimos datos ficticios mediante las variables de los controles.
        self.snapshot("registro")  # Documentamos la maquetación del formulario completo.
        register.save_button.invoke()  # Ejercemos el botón real de guardado y su puente asíncrono.
        self.pump(lambda: not register.saving and self.app._pending == 0)  # Esperamos la transacción y su callback de éxito.
        self.assertEqual(register.form.form_data()["nombre"], "")  # Confirmamos que un alta exitosa limpia el formulario.
        clients: list[dict[str, Any]] = self.app.controller.list_clients()  # Contrastamos la acción visual con su resultado persistido.
        self.assertEqual(len(clients), 1)  # Detectamos duplicados por callbacks o clics repetidos.
        client_id: int = clients[0]["id_cliente"]  # Conservamos la identidad para el resto del recorrido.
        register.form.fill(sample_client())  # Repetimos deliberadamente el correo para comprobar la recuperación del formulario.
        register.save_button.invoke()  # Solicitamos un alta que debe rechazarse sin bloquear la ventana.
        self.pump(lambda: not register.saving and self.app._pending == 0)  # Esperamos el callback de error y la rehabilitación de controles.
        self.assertEqual(len(self.app.errors), 1)  # Exigimos que el error llegue al canal común de diagnóstico.
        self.assertEqual(register.form.form_data()["nombre"], "María")  # Conservamos el borrador para permitir corregirlo.
        self.assertEqual(register.save_button.cget("state"), "normal")  # Evitamos dejar el formulario inutilizable después de un error.
        self.app.errors.clear()  # Retiramos el fallo esperado antes de comprobar las siguientes operaciones.
        self.app.navigate("manage")  # Abrimos el directorio y su consulta inicial.
        self.pump(lambda: self.app._pending == 0)  # Esperamos el conjunto que alimenta la tabla nativa.
        manage: Any = self.app._views["manage"]  # Recuperamos la vista con filtros y selección.
        self.assertEqual(len(manage.table.tree.get_children()), 1)  # Comprobamos que la fila creada aparece realmente en Treeview.
        manage.search_variable.set("sin coincidencias")  # Ejercemos el debounce activado por una modificación textual.
        self.pump(lambda: manage.search_job is None and self.app._pending == 0 and not manage.rows)  # Esperamos una búsqueda sin resultados sin reutilizar la tabla anterior.
        manage.search_variable.set("María")  # Restablecemos una búsqueda que contiene Unicode.
        self.pump(lambda: manage.search_job is None and self.app._pending == 0 and len(manage.rows) == 1)  # Verificamos recuperación tras un estado vacío.
        manage.table.tree.selection_set(str(client_id))  # Seleccionamos una fila real por su identidad estable.
        manage.edit_button.invoke()  # Abrimos la edición mediante su acción visible.
        self.pump(lambda: manage.edit_dialog is not None and self.app._pending == 0)  # Esperamos la consulta individual y la creación del modal.
        editor: Any = manage.edit_dialog  # Conservamos el modal que realmente recibió la información.
        editor.form.variables["empresa"].set("Estudio Prisma")  # Cambiamos un campo sin modificar la identidad del registro.
        editor.save_button.invoke()  # Ejercemos el guardado transaccional de la ventana modal.
        self.pump(lambda: not editor.winfo_exists() and self.app._pending == 0)  # Esperamos el cierre exitoso y la actualización de la tabla.
        self.assertEqual(manage.rows[0]["empresa"], "Estudio Prisma")  # Exigimos que el resultado visible refleje la edición.
        destination: Path = self.directory / "seleccion.json"  # Reservamos una salida temporal para la exportación visual.
        with patch("ui.views.manage_view.filedialog.asksaveasfilename", return_value=str(destination)):  # Elegimos un destino sin automatizar el explorador del sistema.
            manage.export_button.invoke()  # Ejecutamos toda la lógica real de filtros, escritura y notificación.
        self.pump(lambda: not manage.busy and self.app._pending == 0)  # Esperamos que el archivo quede publicado de forma atómica.
        self.assertEqual(json.loads(destination.read_text(encoding="utf-8"))[0]["empresa"], "Estudio Prisma")  # Verificamos el contenido real exportado desde la vista.
        self.snapshot("gestion")  # Conservamos evidencia del directorio con su fila y filtros.
        self.app.navigate("dashboard")  # Actualizamos métricas después del alta y la edición.
        self.pump(lambda: self.app._pending == 0)  # Esperamos la instantánea que alimenta las tarjetas.
        self.snapshot("dashboard")  # Guardamos la composición del tablero con datos ficticios identificables.
        self.app.navigate("settings")  # Construimos el panel de mantenimiento y consultamos el estado del motor.
        self.pump(lambda: self.app._pending == 0)  # Esperamos tamaño, ruta y parámetros reales de SQLite.
        settings: Any = self.app._views["settings"]  # Recuperamos los botones de mantenimiento que utiliza el usuario.
        backup_directory: Path = self.directory / "respaldos"  # Elegimos un contenedor exclusivo para las copias de esta comprobación.
        backup_directory.mkdir()  # Creamos la carpeta que simulará la selección del explorador nativo.
        with patch("ui.views.settings_view.filedialog.askdirectory", return_value=str(backup_directory)):  # Sustituimos solo la elección manual de una carpeta.
            settings.backup_button.invoke()  # Iniciamos el respaldo mediante el botón y su trabajador reales.
        self.pump(lambda: not settings.busy and self.app._pending == 0)  # Esperamos copia, validación e información de resultado.
        self.dialogs(self.app)[0].dismiss()  # Cerramos el aviso que informa la ruta del respaldo generado.
        backup: Path = next(backup_directory.glob("*.db"))  # Recuperamos el archivo real que creó la acción gráfica.
        self.app.controller.create_client(sample_client(1))  # Añadimos un cambio posterior para distinguir la cartera del respaldo.
        with patch("ui.views.settings_view.filedialog.askopenfilename", return_value=str(backup)):  # Elegimos la copia creada sin intervenir en el explorador del sistema.
            settings.restore_button.invoke()  # Solicitamos restaurar y esperamos la barrera explícita de confirmación.
        self.dialogs(self.app)[0].dismiss()  # Cancelamos la primera solicitud para verificar que no sustituya datos.
        self.assertEqual(len(self.app.controller.list_clients()), 2)  # Exigimos que cancelar conserve el cliente agregado después del respaldo.
        with patch("ui.views.settings_view.filedialog.askopenfilename", return_value=str(backup)):  # Volvemos a elegir la misma copia validable.
            settings.restore_button.invoke()  # Abrimos una segunda confirmación independiente.
        self.dialogs(self.app)[0].accept()  # Autorizamos el reemplazo de la cartera ficticia mediante el diálogo real.
        self.pump(lambda: not settings.busy and self.app._pending == 0)  # Esperamos validación, copia preventiva, sustitución y actualización de metadatos.
        self.dialogs(self.app)[0].dismiss()  # Cerramos el aviso que muestra dónde recuperar el estado anterior.
        self.assertEqual(len(self.app.controller.list_clients()), 1)  # Verificamos el estado realmente restaurado desde la interfaz.
        self.snapshot("mantenimiento")  # Documentamos el panel que permite proteger y recuperar los datos.
        self.app.geometry("1024x600+10+10")  # Repetimos la maquetación en el tamaño mínimo solicitado.
        self.app.navigate("register")  # Verificamos accesibilidad de las acciones del formulario reducido.
        self.app.update()  # Aplicamos inmediatamente las nuevas dimensiones a los widgets.
        self.assertLessEqual(register.save_button.winfo_rootx() + register.save_button.winfo_width(), self.app.winfo_rootx() + self.app.winfo_width())  # Detectamos botones que queden fuera del borde derecho.
        self.assertLessEqual(register.save_button.winfo_rooty() + register.save_button.winfo_height(), self.app.winfo_rooty() + self.app.winfo_height())  # Detectamos acciones ocultas bajo el borde inferior.
        self.snapshot("minimo")  # Conservamos evidencia del formulario accesible a resolución mínima.
        self.app.navigate("manage")  # Volvemos a la tabla para probar la barrera de eliminación.
        self.pump(lambda: self.app._pending == 0)  # Esperamos la consulta de la ficha editada.
        manage = self.app._views["manage"]  # Recuperamos la vista nueva que descarta identidades anteriores a la restauración.
        manage.table.tree.selection_set(str(client_id))  # Elegimos el mismo cliente cuyo borrado comprobaremos.
        manage.delete_button.invoke()  # Solicitamos eliminar sin aceptar todavía la confirmación.
        self.assertEqual(len(self.app.controller.list_clients()), 1)  # Confirmamos que abrir el diálogo no borra nada.
        confirmation: MessageDialog = self.dialogs(self.app)[0]  # Localizamos la confirmación nativa creada por la acción.
        confirmation.dismiss()  # Ejercemos la cancelación real del diálogo.
        self.assertEqual(len(self.app.controller.list_clients()), 1)  # Exigimos que cancelar conserve el registro.
        manage.delete_button.invoke()  # Solicitamos nuevamente la eliminación del cliente seleccionado.
        self.dialogs(self.app)[0].accept()  # Aceptamos explícitamente el diálogo del cliente ficticio.
        self.pump(lambda: not manage.busy and self.app._pending == 0)  # Esperamos borrado, auditoría y refresco de la tabla.
        self.assertEqual(manage.rows, [])  # Exigimos que la vista quede vacía después de la confirmación.
        self.assertEqual(self.app.errors, [])  # Detectamos fallos de callbacks o widgets durante todo el recorrido.

    def test_restore_blocks_stale_customer_actions(self) -> None:  # Impedimos que una selección anterior al respaldo borre un cliente distinto con el mismo ID.
        previous: dict[str, Any] = self.app.controller.create_client(sample_client())  # Creamos la identidad que aparecerá en la tabla antes del reemplazo.
        self.app.navigate("manage")  # Materializamos una vista con una fila y una selección reales.
        self.pump(lambda: self.app._pending == 0)  # Esperamos que la tabla termine de consultar el estado anterior.
        old_view: Any = self.app._views["manage"]  # Conservamos la referencia que quedaría obsoleta tras restaurar.
        old_view.table.tree.selection_set(str(previous["id_cliente"]))  # Seleccionamos una identidad que también existirá en la otra cartera.
        replacement_database: Database = Database(self.directory / "otra_cartera.db")  # Preparamos una base distinta con su propia secuencia de IDs.
        replacement_database.initialize()  # Creamos el esquema canónico antes de guardar el cliente alternativo.
        replacement: CRMController = CRMController(replacement_database)  # Utilizamos las mismas reglas del negocio para la segunda cartera.
        other: dict[str, Any] = replacement.create_client(sample_client(10, nombre="Lucía"))  # Creamos un cliente diferente cuyo ID vuelve a comenzar en uno.
        self.assertEqual(previous["id_cliente"], other["id_cliente"])  # Confirmamos que el escenario realmente reproduce la colisión de identidad.
        self.app.navigate("settings")  # Situamos al usuario en la única pantalla permitida para restaurar.
        self.pump(lambda: self.app._pending == 0)  # Esperamos las lecturas previas antes de solicitar exclusividad.
        entered: threading.Event = threading.Event()  # Señalamos cuándo el trabajador inició la restauración.
        release: threading.Event = threading.Event()  # Permitimos mantener el reemplazo pendiente mientras probamos eventos de interfaz.
        real_restore: Callable[[Path], Path] = self.app.controller.restore  # Conservamos la implementación real que ejecutará el reemplazo al liberar la prueba.
        restored: list[Path] = []  # Capturamos la copia preventiva devuelta al completar la restauración.
        rejected: list[Exception] = []  # Registramos las acciones rechazadas antes de alcanzar SQLite.

        def paused_restore(source: Path) -> Path:  # Detenemos el trabajador sin bloquear el hilo gráfico de la prueba.
            entered.set()  # Comunicamos que la barrera global ya debe estar activa.
            if not release.wait(5):  # Acotamos la espera para no dejar un proceso colgado si falla la prueba.
                raise RuntimeError("La prueba no liberó la restauración")  # Exponemos un fallo claro de coordinación del escenario.
            return real_restore(source)  # Ejecutamos la reconstrucción real después de probar las solicitudes simultáneas.

        with patch.object(self.app.controller, "restore", side_effect=paused_restore):  # Sustituimos únicamente el momento de inicio del reemplazo.
            try:  # Liberamos siempre al trabajador aunque una aserción falle.
                self.app.restore_database(replacement_database.path, restored.append, rejected.append)  # Iniciamos la operación exclusiva desde el coordinador real.
                self.pump(entered.is_set)  # Esperamos a que el trabajador confirme que recibió la solicitud.
                self.app.navigate("manage")  # Simulamos un intento de volver a la fila seleccionada antes de restaurar.
                self.assertEqual(self.app.current_page, "settings")  # Exigimos que la navegación permanezca bloqueada.
                self.app.run_task(lambda: self.app.controller.delete_client(previous["id_cliente"]), lambda result: self.fail("Se ejecutó un borrado obsoleto"), rejected.append)  # Intentamos encolar una acción tardía que afectaría al ID reutilizado.
                self.assertEqual(len(rejected), 1)  # Comprobamos que se rechaza antes de llegar al trabajador.
                self.assertTrue(all(widget.cget("state") == "disabled" for widget in self.app.sidebar.buttons.values()))  # Exigimos también el bloqueo visual de todos los destinos.
            finally:  # Garantizamos que el trabajador pueda terminar para liberar archivos temporales.
                release.set()  # Dejamos continuar la restauración que estaba detenida por la prueba.
            self.pump(lambda: self.app._pending == 0)  # Esperamos el reemplazo real y la invalidación de vistas.
        self.assertEqual(len(restored), 1)  # Confirmamos que el respaldo se publicó correctamente pese al intento de acción tardía.
        self.assertNotIn("manage", self.app._views)  # Impedimos conservar filas o selección de la cartera anterior.
        self.assertFalse(old_view.winfo_exists())  # Comprobamos que tampoco queda una ventana antigua operativa.
        self.assertEqual(self.app.controller.get_client(other["id_cliente"])["correo"], "maria10@example.com")  # Verificamos que el cliente restaurado no sufrió el borrado obsoleto.
        self.app.navigate("manage")  # Permitimos navegar nuevamente después de terminar la operación exclusiva.
        self.pump(lambda: self.app._pending == 0)  # Esperamos una consulta nueva sobre la cartera restaurada.
        self.assertEqual(self.app._views["manage"].rows[0]["nombre"], "Lucía")  # Mostramos únicamente la identidad nueva después del reemplazo.

    def test_failed_initialization_keeps_operations_disabled(self) -> None:  # Impedimos modificar una base rechazada por incompatibilidad de esquema.
        self.app._executor.shutdown(wait=True)  # Terminamos el trabajador de la instancia creada por la preparación común.
        self.app.destroy()  # Liberamos su ventana antes de construir un arranque deliberadamente fallido.
        with patch("app.Database.initialize", side_effect=CRMError("Versión de esquema no compatible")), patch.object(NexusApplication, "handle_error") as error_handler:  # Simulamos el rechazo real que ya prueban las comprobaciones de persistencia.
            self.app = NexusApplication(self.directory)  # Construimos una aplicación nueva que aún no ha habilitado acciones.
            self.pump(lambda: self.app._pending == 0)  # Esperamos el callback que procesa el fallo de inicialización.
            self.assertTrue(error_handler.called)  # Exigimos que el fallo se comunique al canal común de diagnóstico.
            self.app.navigate("register")  # Intentamos abrir un formulario después de recibir el rechazo.
            self.assertEqual(self.app.current_page, "")  # Impedimos construir vistas que podrían modificar el archivo incompatible.
            attempted: list[bool] = []  # Detectamos si una solicitud directa llega al trabajador a pesar del rechazo.
            rejected: list[Exception] = []  # Conservamos los errores de barrera esperados sin mostrar modales.
            self.app.run_task(lambda: attempted.append(True), lambda result: None, rejected.append)  # Ejercemos el contrato público incluso sin pasar por el menú deshabilitado.
            self.assertEqual(attempted, [])  # Confirmamos que la función de trabajo nunca se ejecuta.
            self.assertEqual(len(rejected), 1)  # Exigimos una explicación recuperable de la solicitud bloqueada.
            self.assertFalse(self.app._ready)  # Conservamos la barrera hasta que otra ejecución valide correctamente la base.
            self.assertTrue(all(widget.cget("state") == "disabled" for widget in self.app.sidebar.buttons.values()))  # Verificamos que todos los destinos reflejen el bloqueo real.

class SessionLockTests(unittest.TestCase):  # Verificamos la protección entre app.py, main.py y el ejecutable de una misma cartera.
    def test_second_session_is_rejected_and_lock_releases(self) -> None:  # Evitamos dos restauraciones concurrentes sin dejar bloqueos permanentes.
        with tempfile.TemporaryDirectory(prefix="nexus_lock_") as temporary:  # Aislamos el marcador de bloqueo de cualquier sesión del usuario.
            first: InstanceLock = InstanceLock(Path(temporary))  # Preparamos la primera sesión sobre el directorio ficticio.
            second: InstanceLock = InstanceLock(Path(temporary))  # Preparamos una sesión competidora sobre la misma ubicación.
            try:  # Garantizamos liberar los descriptores aunque falle una aserción.
                first.acquire()  # Reservamos el acceso exclusivo para la primera sesión.
                with self.assertRaises(CRMError):  # Exigimos un mensaje comprensible ante una apertura repetida.
                    second.acquire()  # Intentamos adquirir el mismo rango de bloqueo desde otro descriptor.
                first.release()  # Simulamos la salida ordenada de la primera sesión.
                second.acquire()  # Confirmamos que el marcador existente no impide una nueva apertura legítima.
            finally:  # Cerramos todos los recursos antes de retirar la carpeta temporal.
                first.release()  # Toleramos llamadas repetidas de limpieza del primer descriptor.
                second.release()  # Liberamos el bloqueo adquirido por la segunda sesión.

if __name__ == "__main__":  # Permitimos ejecutar el recorrido gráfico de manera explícita.
    unittest.main(verbosity=2)  # Mostramos las aserciones y el resultado general en la terminal.
