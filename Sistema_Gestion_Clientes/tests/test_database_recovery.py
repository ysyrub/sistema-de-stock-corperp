"""Pruebas de restauración, versiones de esquema y respaldos con WAL pendiente."""  # Cubrimos riesgos físicos que las pruebas de formularios no ejercitan.
from __future__ import annotations  # Posponemos anotaciones para mantener flexibles los auxiliares de prueba.
import logging  # Registramos cualquier error del motor durante inspecciones independientes.
import sqlite3  # Abrimos conexiones externas para simular consumidores y respaldos antiguos.
import tempfile  # Aislamos cada escenario en una carpeta desechable creada por el sistema.
import unittest  # Ejecutamos verificaciones con la biblioteca estándar de Python.
from contextlib import contextmanager  # Garantizamos cierre de las conexiones auxiliares ante cualquier aserción fallida.
from pathlib import Path  # Identificamos bases activas, diarios y copias dentro de la carpeta temporal.
from typing import Any, Iterator  # Anotamos filas heterogéneas y contextos de conexión.
from core.controller import CRMController  # Ejercemos la misma interfaz de negocio que utiliza la aplicación.
from core.database import Database  # Construimos almacenamiento real para verificar efectos persistentes.
from core.errors import CRMError  # Exigimos que los rechazos se comuniquen mediante errores de aplicación.

def recovery_client(index: int) -> dict[str, str]:  # Generamos registros completos con correos distintos para las pruebas de identidad.
    return {"nombre": "Ana", "apellido": "Núñez", "correo": f"ana{index}@example.com", "telefono": "+595981123456", "empresa": "Particular", "categoria": "VIP", "presupuesto_estimado": "25.50", "estado": "Activo", "direccion": "Asunción"}  # Proporcionamos datos válidos sin introducir ejemplos en la base distribuida.

@contextmanager  # Convertimos el auxiliar en un contexto que libera siempre sus recursos.
def recovery_connection(path: Path) -> Iterator[sqlite3.Connection]:  # Permitimos inspecciones independientes sin alterar la configuración de Database.
    connection: sqlite3.Connection | None = None  # Recordamos si la apertura llegó a completarse para cerrar correctamente.
    try:  # Protegemos cada llamada SQLite del bloque consumidor.
        connection = sqlite3.connect(path, timeout=2.0)  # Abrimos un consumidor externo con espera acotada para evitar pruebas colgadas.
        with connection:  # Revertimos automáticamente cualquier cambio si una aserción falla.
            yield connection  # Entregamos el recurso a cada escenario de recuperación.
    except sqlite3.Error:  # Conservamos diagnósticos de fallos inesperados en las comprobaciones.
        logging.getLogger("nexus.recovery_tests").exception("Falló una inspección independiente de recuperación")  # Registramos el problema antes de propagarlo al ejecutor de pruebas.
        raise  # Dejamos que unittest marque la comprobación como fallida.
    finally:  # Cerramos conexiones aunque el bloque termine por excepción o retorno.
        if connection is not None:  # Omitimos recursos que nunca pudieron abrirse.
            try:  # Protegemos también la liberación del recurso SQLite.
                connection.close()  # Liberamos bloqueos para permitir limpiar la carpeta temporal en Windows.
            except sqlite3.Error:  # Registramos problemas de cierre sin ocultar el resultado original de la prueba.
                logging.getLogger("nexus.recovery_tests").exception("No se pudo cerrar una inspección de recuperación")  # Dejamos trazabilidad de la liberación fallida.

class DatabaseRecoveryTests(unittest.TestCase):  # Agrupamos verificaciones de seguridad e integridad de recuperación.
    def setUp(self) -> None:  # Inicializamos una base aislada para cada prueba sin compartir estado entre escenarios.
        self.temporary: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="nexus_recovery_")  # Reservamos una carpeta que no coincide con datos reales del usuario.
        self.directory: Path = Path(self.temporary.name)  # Conservamos una raíz explícita para todos los archivos del escenario.
        self.database: Database = Database(self.directory / "datos" / "clientes.db")  # Utilizamos el mismo gestor de persistencia del producto.
        self.database.initialize()  # Creamos el esquema real antes de simular respaldos y modificaciones.
        self.controller: CRMController = CRMController(self.database)  # Accedemos a casos de negocio mediante la fachada pública.

    def tearDown(self) -> None:  # Retiramos únicamente archivos creados por esta prueba.
        self.temporary.cleanup()  # Delegamos en TemporaryDirectory la eliminación de su directorio exclusivo.

    def test_restore_preserves_deleted_autoincrement_high_water_marks(self) -> None:  # Impedimos reutilizar identidades históricas aunque no queden registros vivos.
        first: dict[str, Any] = self.controller.create_client(recovery_client(1))  # Asignamos el primer identificador de cliente e historial.
        second: dict[str, Any] = self.controller.create_client(recovery_client(2))  # Asignamos identificadores mayores que luego desaparecerán por cascada.
        self.controller.delete_client(first["id_cliente"])  # Borramos un cliente manteniendo su constancia independiente.
        self.controller.delete_client(second["id_cliente"])  # Dejamos vacías las tablas de clientes e historial, pero no sus contadores.
        backup: Path = self.controller.backup(self.directory)  # Capturamos la base vacía con sus máximos históricos de AUTOINCREMENT.
        self.controller.restore(backup)  # Reconstruimos la base para comprobar que los contadores no se derivan solo de filas existentes.
        created: dict[str, Any] = self.controller.create_client(recovery_client(3))  # Solicitamos una identidad nueva después de la restauración.
        self.assertGreater(created["id_cliente"], second["id_cliente"])  # Exigimos que no reaparezca el ID de ningún cliente eliminado.
        with recovery_connection(self.database.path) as connection:  # Inspeccionamos también la identidad del historial que fue vaciado por cascada.
            self.assertGreater(connection.execute("SELECT id_log FROM historial_actividades").fetchone()[0], 2)  # Conservamos el máximo histórico de la tabla dependiente.
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM auditoria_eliminaciones").fetchone()[0], 2)  # Mantenemos ambos eventos independientes de eliminación.

    def test_initialize_rejects_future_version_without_schema_changes(self) -> None:  # Evitamos que una aplicación antigua degrade una base de una versión nueva.
        with recovery_connection(self.database.path) as connection:  # Simulamos una actualización realizada por una versión posterior del producto.
            connection.execute("PRAGMA user_version = 7")  # Marcamos una versión que el programa actual no sabe interpretar.
            connection.execute("CREATE TABLE datos_futuros (id INTEGER PRIMARY KEY, valor TEXT NOT NULL)")  # Añadimos datos estructurales que deben conservarse tras el rechazo.
            connection.execute("INSERT INTO datos_futuros VALUES (1, 'preservar')")  # Guardamos un valor centinela para detectar modificaciones indebidas.
        with self.assertRaises(CRMError):  # Exigimos un rechazo explicado antes de ejecutar el esquema antiguo.
            self.database.initialize()  # Intentamos abrir la estructura nueva con la versión actual.
        with recovery_connection(self.database.path) as connection:  # Volvemos a inspeccionar el archivo después del intento rechazado.
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 7)  # Confirmamos que no se redujo el número de versión del archivo.
            self.assertEqual(connection.execute("SELECT valor FROM datos_futuros WHERE id = 1").fetchone()[0], "preservar")  # Conservamos tabla y contenido de la aplicación futura.

    def test_restore_rejects_future_version_and_keeps_current_data(self) -> None:  # Protegemos también la ruta de importación frente a versiones desconocidas.
        self.controller.create_client(recovery_client(1))  # Establecemos el estado que tendrá la copia antes de marcarla como futura.
        backup: Path = self.controller.backup(self.directory)  # Creamos un archivo estructuralmente compatible para aislar el control de versión.
        self.controller.create_client(recovery_client(2))  # Añadimos datos activos que se perderían si el respaldo fuera aplicado indebidamente.
        with recovery_connection(backup) as connection:  # Modificamos exclusivamente los metadatos de la copia de prueba.
            connection.execute("PRAGMA user_version = 7")  # Simulamos que el archivo requiere un formato de aplicación posterior.
        with self.assertRaises(CRMError):  # Exigimos rechazo sin reemplazar el estado activo.
            self.controller.restore(backup)  # Intentamos restaurar una copia cuya versión no se admite.
        self.assertEqual(self.controller.dashboard()["total"], 2)  # Confirmamos que ambos clientes activos siguen disponibles.
        with recovery_connection(self.database.path) as connection:  # Verificamos que la base activa tampoco cambió su versión.
            self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 1)  # Conservamos los metadatos de la versión vigente.

    def test_restore_rejects_foreign_trigger_before_replacing_data(self) -> None:  # Impedimos introducir lógica ejecutable almacenada dentro de un respaldo externo.
        self.controller.create_client(recovery_client(1))  # Preparamos una copia válida sobre la que añadiremos un objeto no autorizado.
        backup: Path = self.controller.backup(self.directory)  # Guardamos el estado original por la API pública de respaldo.
        self.controller.create_client(recovery_client(2))  # Diferenciamos el estado activo del contenido del respaldo.
        with recovery_connection(backup) as connection:  # Simulamos una manipulación externa del archivo seleccionado para restaurar.
            connection.execute("CREATE TRIGGER trigger_externo BEFORE INSERT ON clientes BEGIN SELECT RAISE(ABORT, 'no ejecutar'); END")  # Añadimos un disparador que la aplicación no debe importar ni ejecutar.
        with self.assertRaises(CRMError):  # Exigimos detectar la estructura ajena antes de sustituir datos.
            self.controller.restore(backup)  # Ejercemos la restauración real contra el archivo manipulado.
        self.assertEqual(self.controller.dashboard()["total"], 2)  # Conservamos la cartera vigente después de rechazar el respaldo.
        created: dict[str, Any] = self.controller.create_client(recovery_client(3))  # Comprobamos que el disparador rechazado no afecte posteriores altas.
        self.assertTrue(created["id_cliente"])  # Exigimos que la base activa siga operativa tras el rechazo.

    def test_backup_includes_committed_pages_still_in_wal(self) -> None:  # Probamos el caso en que copiar únicamente clientes.db perdería altas confirmadas.
        with recovery_connection(self.database.path) as reader:  # Mantenemos un consumidor externo abierto para impedir retirar automáticamente el diario WAL.
            reader.execute("PRAGMA wal_autocheckpoint = 0")  # Desactivamos puntos de consolidación automáticos en este consumidor de prueba.
            reader.execute("BEGIN")  # Fijamos una instantánea anterior al alta que escribirá la aplicación.
            self.assertEqual(reader.execute("SELECT COUNT(*) FROM clientes").fetchone()[0], 0)  # Establecemos efectivamente la lectura de la base vacía.
            self.controller.create_client(recovery_client(1))  # Confirmamos una escritura nueva mientras el lector conserva su instantánea previa.
            wal: Path = Path(str(self.database.path) + "-wal")  # Identificamos el diario asociado al archivo principal.
            self.assertTrue(wal.is_file() and wal.stat().st_size > 0)  # Demostramos que hay páginas pendientes en un WAL real.
            self.assertEqual(reader.execute("SELECT COUNT(*) FROM clientes").fetchone()[0], 0)  # Confirmamos que el consumidor antiguo continúa leyendo su instantánea vacía.
            backup: Path = self.controller.backup(self.directory)  # Capturamos una copia nueva que debe incorporar el alta confirmada en WAL.
            with recovery_connection(backup) as copied:  # Abrimos la copia independiente sin acceder al diario del origen.
                self.assertEqual(copied.execute("SELECT COUNT(*) FROM clientes").fetchone()[0], 1)  # Exigimos que el cliente confirmado forme parte del respaldo resultante.
                self.assertEqual(copied.execute("PRAGMA integrity_check").fetchone()[0], "ok")  # Verificamos que la copia también conserve estructura e índices coherentes.

if __name__ == "__main__":  # Permitimos ejecutar directamente las pruebas adicionales de recuperación.
    unittest.main(verbosity=2)  # Mostramos resultados individuales útiles para revisar integridad del almacenamiento.
