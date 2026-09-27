# Habilitamos anotaciones diferidas para los auxiliares de pruebas.
from __future__ import annotations
import csv  # Comprobamos el contenido real de las exportaciones tabulares.
import json  # Comprobamos que los reportes JSON conserven Unicode y números.
import logging  # Registramos errores SQLite incluso dentro de las comprobaciones.
import sqlite3  # Inspeccionamos la integridad relacional desde una conexión independiente.
import tempfile  # Aislamos todos los datos de prueba de la cartera del usuario.
import unittest  # Utilizamos pruebas estándar sin añadir dependencias al producto.
from concurrent.futures import ThreadPoolExecutor  # Simulamos altas simultáneas sobre el mismo archivo local.
from contextlib import contextmanager  # Garantizamos cierre y transacciones en las consultas auxiliares.
from pathlib import Path  # Identificamos archivos temporales y resultados de exportación.
from typing import Any, Iterator  # Describimos registros heterogéneos y contextos de conexión.
from core.controller import CRMController  # Probamos la misma fachada que utilizan los formularios.
from core.database import Database  # Construimos una infraestructura real para cada caso de prueba.
from core.errors import CRMError  # Comprobamos que los fallos se expresen con mensajes de negocio.

def sample_client(index: int = 0, **changes: str) -> dict[str, str]:  # Generamos datos ficticios explícitos sin rellenar la base distribuida.
    data: dict[str, str] = {"nombre": "María", "apellido": "Núñez", "correo": f"maria{index}@example.com", "telefono": "+595 981 123456", "empresa": "", "categoria": "VIP", "presupuesto_estimado": "1250,50", "estado": "Activo", "direccion": "Calle Uno\nAsunción"}  # Cubrimos acentos, decimales locales y dirección multilínea.
    data.update(changes)  # Permitimos modificar campos concretos para cada condición comprobada.
    return data  # Entregamos un formulario idéntico al contrato de la interfaz.

@contextmanager  # Convertimos el auxiliar en un contexto que siempre cierra la conexión.
def inspect_database(path: Path) -> Iterator[sqlite3.Connection]:  # Abrimos consultas independientes para verificar efectos persistidos.
    connection: sqlite3.Connection | None = None  # Permitimos limpiar recursos aunque falle la apertura.
    try:  # Protegemos todas las operaciones SQL de las pruebas.
        connection = sqlite3.connect(path)  # Abrimos el archivo aislado del caso actual.
        with connection:  # Confirmamos o revertimos automáticamente las modificaciones de comprobación.
            yield connection  # Entregamos la conexión al bloque de inspección.
    except sqlite3.Error:  # Conservamos el diagnóstico de un fallo relacional inesperado.
        logging.getLogger("nexus.tests").exception("Falló la inspección SQLite de una prueba")  # Registramos la causa antes de propagarla.
        raise  # Hacemos que la prueba falle con evidencia completa.
    finally:  # Liberamos el archivo incluso si una aserción interrumpe el bloque.
        if connection is not None:  # Cerramos solamente conexiones creadas correctamente.
            connection.close()  # Evitamos bloquear restauraciones posteriores en Windows.

class CoreTests(unittest.TestCase):  # Verificamos reglas, persistencia y recuperación mediante archivos reales.
    def setUp(self) -> None:  # Preparamos una base vacía e independiente por prueba.
        self.temporary: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="nexus_test_")  # Reservamos una carpeta que se eliminará al terminar.
        self.directory: Path = Path(self.temporary.name)  # Facilitamos rutas estables de respaldo y exportación.
        self.database: Database = Database(self.directory / "database" / "clientes.db")  # Utilizamos la inicialización automática del producto.
        self.database.initialize()  # Creamos la infraestructura antes de ejercer operaciones de negocio.
        self.controller: CRMController = CRMController(self.database)  # Probamos las validaciones a través de su fachada real.

    def tearDown(self) -> None:  # Retiramos los datos de prueba sin afectar carpetas del usuario.
        self.temporary.cleanup()  # Eliminamos únicamente el directorio reservado por TemporaryDirectory.

    def test_schema_wal_indexes_and_constraints(self) -> None:  # Verificamos configuración persistente y estructura solicitada.
        with inspect_database(self.database.path) as connection:  # Inspeccionamos el archivo por una conexión externa.
            self.assertEqual(connection.execute("PRAGMA journal_mode").fetchone()[0], "wal")  # Confirmamos que WAL está activo en el archivo.
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")  # Detectamos páginas corruptas o índices inconsistentes.
            indexes: set[str] = {row[1] for row in connection.execute("PRAGMA index_list(clientes)")}  # Recogemos los índices realmente creados.
            self.assertTrue({"idx_clientes_correo", "idx_clientes_nombre", "idx_clientes_estado"}.issubset(indexes))  # Exigimos los tres accesos solicitados.
            self.assertEqual(connection.execute("PRAGMA foreign_key_list(historial_actividades)").fetchone()[6], "CASCADE")  # Confirmamos el comportamiento relacional pedido para el historial.

    def test_crud_dashboard_and_deleted_audit(self) -> None:  # Cubrimos el ciclo completo de un cliente y su trazabilidad.
        created: dict[str, Any] = self.controller.create_client(sample_client())  # Guardamos un formulario válido mediante el controlador.
        client_id: int = created["id_cliente"]  # Conservamos la identidad generada por SQLite.
        self.assertEqual(created["empresa"], "Particular")  # Verificamos el valor predeterminado para clientes particulares.
        self.assertAlmostEqual(created["presupuesto_estimado"], 1250.50)  # Verificamos la interpretación de la coma decimal.
        self.assertTrue(created["codigo_cliente"])  # Exigimos un código automático visible y no vacío.
        self.assertEqual(self.controller.get_client(client_id)["nombre"], "María")  # Confirmamos la lectura individual con Unicode intacto.
        dashboard: dict[str, Any] = self.controller.dashboard()  # Consultamos indicadores persistidos después del alta.
        self.assertEqual((dashboard["total"], dashboard["active"], dashboard["recent_count"]), (1, 1, 1))  # Contrastamos tres métricas con el caso conocido.
        self.assertAlmostEqual(dashboard["premium_budget"], 1250.50)  # Incluimos el presupuesto VIP en el acumulado premium.
        updated: dict[str, Any] = self.controller.update_client(client_id, sample_client(estado="Inactivo", empresa="Acme"))  # Modificamos datos por la misma ruta usada en el modal.
        self.assertEqual(updated["estado"], "Inactivo")  # Comprobamos que la edición devuelve el estado nuevo.
        self.assertEqual(self.controller.dashboard()["inactive"], 1)  # Confirmamos que las métricas reflejan la actualización.
        self.controller.delete_client(client_id)  # Ejecutamos el borrado permanente después de su confirmación simulada.
        self.assertEqual(self.controller.list_clients(), [])  # Exigimos que el cliente desaparezca del listado.
        self.assertIn("ELIMINACION", [row["tipo_accion"] for row in self.controller.dashboard()["activities"]])  # Conservamos evidencia del borrado a pesar de ON DELETE CASCADE.
        with inspect_database(self.database.path) as connection:  # Inspeccionamos la cascada mediante un lector independiente.
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM historial_actividades").fetchone()[0], 0)  # Evitamos filas huérfanas después del borrado.

    def test_duplicate_email_normalized_and_update_atomic(self) -> None:  # Impedimos duplicados incluso con cambios de mayúsculas o edición.
        first: dict[str, Any] = self.controller.create_client(sample_client())  # Creamos el correo original que debe mantenerse único.
        second: dict[str, Any] = self.controller.create_client(sample_client(1))  # Creamos otro cliente para probar colisiones de edición.
        with self.assertRaises(CRMError):  # Exigimos una excepción apta para presentación al usuario.
            self.controller.create_client(sample_client(correo="MARIA0@EXAMPLE.COM"))  # Intentamos duplicar el correo con distinta capitalización.
        with self.assertRaises(CRMError):  # La edición debe respetar la misma restricción que el alta.
            self.controller.update_client(second["id_cliente"], sample_client())  # Intentamos trasladar el correo existente a otra identidad.
        self.assertEqual(self.controller.get_client(second["id_cliente"])["correo"], "maria1@example.com")  # Verificamos que una edición rechazada no altere el registro.
        self.assertEqual(self.controller.get_client(first["id_cliente"])["correo"], "maria0@example.com")  # Comprobamos que el cliente original tampoco cambie.

    def test_invalid_inputs_never_write(self) -> None:  # Protegemos datos ante entradas vacías, infinitos y formatos ambiguos.
        invalid: list[dict[str, str]] = [{"nombre": ""}, {"correo": "ana..dos@example.com"}, {"telefono": "abc1234"}, {"presupuesto_estimado": "NaN"}, {"presupuesto_estimado": "-5"}, {"presupuesto_estimado": "1e3"}, {"categoria": "Inventada"}, {"direccion": "Texto\x00oculto"}]  # Reunimos condiciones de error independientes y relevantes.
        change: dict[str, str]  # Declaramos el tipo de cada variación del formulario.
        for change in invalid:  # Probamos cada regla con el resto de campos válidos.
            with self.subTest(change=change), self.assertRaises(CRMError):  # Identificamos exactamente la condición que falle.
                self.controller.create_client(sample_client(**change))  # Ejercemos la validación real previa a SQL.
        self.assertEqual(self.controller.dashboard()["total"], 0)  # Exigimos que ninguna entrada rechazada deje filas parciales.

    def test_search_filters_and_literal_sql(self) -> None:  # Cubrimos búsqueda, categoría y resistencia a texto con sintaxis SQL.
        self.controller.create_client(sample_client(empresa="Compañía 100%"))  # Incluimos un porcentaje literal para comprobar el escape LIKE.
        self.controller.create_client(sample_client(1, nombre="Lucía", categoria="Standard"))  # Añadimos un cliente fuera del filtro VIP.
        self.assertEqual(len(self.controller.list_clients("example", "VIP")), 1)  # Combinamos coincidencia textual y categoría.
        self.assertEqual(len(self.controller.list_clients("100%")), 1)  # Interpretamos el porcentaje introducido como texto del usuario.
        self.assertEqual(self.controller.list_clients("' OR 1=1 --"), [])  # Impedimos que el texto de búsqueda altere la consulta parametrizada.
        self.assertEqual(len(self.controller.list_clients()), 2)  # Confirmamos que la búsqueda maliciosa no modifique datos.

    def test_failed_audit_rolls_back_client(self) -> None:  # Probamos atomicidad entre alta e historial ante un fallo real de SQLite.
        with inspect_database(self.database.path) as connection:  # Instalamos una condición de fallo solo en la base temporal.
            connection.execute("CREATE TRIGGER fail_audit BEFORE INSERT ON historial_actividades BEGIN SELECT RAISE(ABORT, 'fallo inducido'); END")  # Forzamos que la segunda escritura de la transacción falle.
        with self.assertRaises(CRMError):  # Exigimos traducción del error SQL al contrato de negocio.
            self.controller.create_client(sample_client())  # Ejecutamos el alta cuyo historial no podrá escribirse.
        self.assertEqual(self.controller.list_clients(), [])  # Verificamos rollback del cliente que se había insertado primero.

    def test_backup_restore_and_invalid_source_preserves_database(self) -> None:  # Verificamos recuperación completa y protección de la base activa.
        self.controller.create_client(sample_client())  # Creamos el estado que debe conservar la copia.
        backup: Path = self.controller.backup(self.directory)  # Generamos un respaldo mediante la API segura para WAL.
        self.controller.create_client(sample_client(1))  # Modificamos la cartera después del respaldo.
        safety: Path = self.controller.restore(backup)  # Restauramos el estado anterior y obtenemos la copia preventiva.
        self.assertTrue(safety.is_file())  # Exigimos una vía de regreso al estado previo a restaurar.
        self.assertEqual(len(self.controller.list_clients()), 1)  # Confirmamos que el respaldo sustituyó los datos activos.
        self.controller.restore(safety)  # Recuperamos el estado que existía antes de la restauración anterior.
        self.assertEqual(len(self.controller.list_clients()), 2)  # Probamos que la copia preventiva es realmente restaurable.
        invalid: Path = self.directory / "invalido.db"  # Creamos una entrada de restauración que no sea SQLite.
        invalid.write_bytes(b"Esto no es una base SQLite")  # Simulamos un archivo incorrecto seleccionado por el usuario.
        with self.assertRaises(CRMError):  # Exigimos rechazo previo a tocar los datos activos.
            self.controller.restore(invalid)  # Intentamos restaurar el archivo inválido.
        self.assertEqual(len(self.controller.list_clients()), 2)  # Confirmamos que la validación fallida no borra la cartera.

    def test_restore_rejects_wrong_schema(self) -> None:  # Diferenciamos una base válida de una copia compatible con este producto.
        source: Path = self.directory / "otra_base.db"  # Reservamos una base de estructura ajena.
        with inspect_database(source) as connection:  # Creamos un SQLite íntegro que no contiene clientes.
            connection.execute("CREATE TABLE otra (id INTEGER PRIMARY KEY)")  # Simulamos un archivo válido de otra aplicación.
        with self.assertRaises(CRMError):  # Exigimos validación semántica adicional a integrity_check.
            self.controller.restore(source)  # Intentamos importar la estructura equivocada.
        self.assertEqual(self.controller.dashboard()["total"], 0)  # Conservamos la estructura original utilizable tras el rechazo.

    def test_filtered_exports_and_spreadsheet_formula_guard(self) -> None:  # Verificamos contenido, codificación y neutralización de fórmulas.
        self.controller.create_client(sample_client(empresa="=2+2"))  # Guardamos texto legítimo que una hoja podría interpretar como fórmula.
        self.controller.create_client(sample_client(1, categoria="Standard"))  # Añadimos un registro que debe quedar fuera del reporte.
        csv_path: Path = self.directory / "vip.csv"  # Elegimos el formato tabular de la misma instantánea filtrada.
        json_path: Path = self.directory / "vip.json"  # Elegimos también el formato estructurado con tipos nativos.
        self.assertEqual(self.controller.export_clients(csv_path, category="VIP"), 1)  # Verificamos el número realmente exportado.
        self.controller.export_clients(json_path, category="VIP")  # Exportamos la misma selección en el formato alternativo.
        with csv_path.open(encoding="utf-8-sig", newline="") as stream:  # Leemos el CSV mediante el estándar que usan consumidores externos.
            rows: list[dict[str, str]] = list(csv.DictReader(stream))  # Interpretamos cabeceras, comillas y líneas de dirección.
        self.assertEqual(rows[0]["empresa"], "'=2+2")  # Exigimos protección ante ejecución de fórmulas.
        records: list[dict[str, Any]] = json.loads(json_path.read_text(encoding="utf-8"))  # Validamos un JSON estricto y legible.
        self.assertEqual(records[0]["empresa"], "=2+2")  # Mantenemos el dato original en un formato que no ejecuta fórmulas.
        self.assertEqual(records[0]["nombre"], "María")  # Conservamos las letras acentuadas al exportar.

    def test_concurrent_creations_have_unique_codes(self) -> None:  # Cubrimos identidad y serialización ante varios solicitantes.
        with ThreadPoolExecutor(max_workers=4) as executor:  # Simulamos cuatro consumidores que comparten el controlador.
            rows: list[dict[str, Any]] = list(executor.map(lambda index: self.controller.create_client(sample_client(index)), range(12)))  # Solicitamos altas concurrentes con correos distintos.
        self.assertEqual(len({row["codigo_cliente"] for row in rows}), 12)  # Exigimos códigos únicos aun cuando se generan rápidamente.
        self.assertEqual(self.controller.dashboard()["total"], 12)  # Verificamos que ninguna operación se pierda por bloqueo o carrera.

if __name__ == "__main__":  # Permitimos ejecutar estas pruebas directamente o por descubrimiento.
    unittest.main(verbosity=2)  # Mostramos el resultado de cada condición de negocio verificada.
