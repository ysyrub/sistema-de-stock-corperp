"""Consultas y escrituras del modelo de clientes sobre SQLite."""  # Concentramos la ejecución SQL y las unidades transaccionales en la capa de datos.
from __future__ import annotations  # Posponemos evaluación de tipos para mantener importaciones desacopladas.
import logging  # Registramos fallos de mantenimiento ajenos a SQLite.
import sqlite3  # Anotamos conexiones y consultamos la versión del motor disponible.
from pathlib import Path  # Exponemos rutas explícitas para exportar y respaldar.
from typing import Any  # Describimos filas con identificadores, importes y texto.
from uuid import uuid4  # Generamos códigos públicos sin depender de datos personales del cliente.
from core.database import Database, utc_timestamp  # Delegamos conexiones y marcas de tiempo a la capa de persistencia.
from core.errors import CRMError  # Compartimos un contrato de error amigable con el trabajador de interfaz.
from core.validators import CATEGORIES, CLIENT_FIELDS  # Compartimos los catálogos y nombres de columnas autorizadas del modelo.

REPOSITORY_LOGGER: logging.Logger = logging.getLogger(__name__)  # Utilizamos el logger central de la aplicación para errores de mantenimiento.

class ClientRepository:  # Implementamos persistencia de clientes sin validar formularios ni acceder a componentes gráficos.
    def __init__(self, database: Database) -> None:  # Recibimos la dependencia de persistencia para facilitar sustitución y pruebas.
        self.database: Database = database  # Conservamos una sola autoridad de conexiones, bloqueos y restauraciones.

    @staticmethod  # La búsqueda de un registro usa la transacción del llamador sin estado propio.
    def _get_client(connection: sqlite3.Connection, client_id: int) -> dict[str, Any]:  # Recuperamos una fila y diferenciamos identificadores inexistentes.
        row: sqlite3.Row | None = connection.execute("SELECT * FROM clientes WHERE id_cliente = ?", (client_id,)).fetchone()  # Parametrizamos el identificador para impedir inyección SQL.
        if row is None:  # Detectamos selecciones obsoletas después de un borrado o restauración.
            raise CRMError("El cliente ya no existe. Actualiza la lista e inténtalo de nuevo.")  # Permitimos que la interfaz se recupere sin mostrar una traza.
        return dict(row)  # Devolvemos datos independientes de la conexión que se cerrará al finalizar.

    def create_client(self, data: dict[str, Any]) -> dict[str, Any]:  # Validamos y registramos un cliente junto con su auditoría de manera indivisible.
        values: dict[str, Any] = data  # Recibimos exclusivamente valores previamente validados por el controlador.
        code: str = "NX-" + uuid4().hex[:16].upper()  # Generamos una referencia pública aleatoria respaldada por una restricción UNIQUE.
        timestamp: str = utc_timestamp()  # Compartimos una fecha precisa entre alta, actualización inicial y evento de auditoría.
        with self.database.connection(write=True) as connection:  # Aseguramos que cliente e historial se confirmen o reviertan juntos.
            parameters: tuple[Any, ...] = tuple(values[field] for field in CLIENT_FIELDS) + (code, timestamp, timestamp)  # Ordenamos los valores exactamente como las columnas de la inserción.
            cursor: sqlite3.Cursor = connection.execute("INSERT INTO clientes(nombre, apellido, correo, telefono, empresa, categoria, presupuesto_estimado, estado, direccion, codigo_cliente, fecha_registro, ultima_actualizacion) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", parameters)  # Insertamos todos los datos mediante parámetros vinculados.
            client_id: int = int(cursor.lastrowid or 0)  # Recuperamos el identificador asignado por AUTOINCREMENT dentro de la misma transacción.
            connection.execute("INSERT INTO historial_actividades(id_cliente, tipo_accion, descripcion, fecha) VALUES (?, ?, ?, ?)", (client_id, "CREACION", f"Se registró el cliente {code}.", timestamp))  # Auditamos el alta sin duplicar datos personales en el historial.
            return self._get_client(connection, client_id)  # Entregamos el registro final ya generado por el motor.

    def update_client(self, client_id: int, data: dict[str, Any]) -> dict[str, Any]:  # Aplicamos una edición completa manteniendo identidad y fecha original del cliente.
        values: dict[str, Any] = data  # Persistimos los valores cuya validación ya completó la capa de negocio.
        with self.database.connection(write=True) as connection:  # Reservamos escritura para comparar y modificar sin carreras locales.
            previous: dict[str, Any] = self._get_client(connection, client_id)  # Comprobamos existencia dentro de la misma transacción de actualización.
            changed: list[str] = [field for field in CLIENT_FIELDS if previous[field] != values[field]]  # Identificamos solamente los campos que realmente variaron.
            if not changed:  # Evitamos marcar una modificación cuando el usuario guarda los mismos valores.
                return previous  # Conservamos la fecha y el historial sin generar ruido de auditoría.
            timestamp: str = utc_timestamp()  # Asignamos una marca temporal nueva a la edición efectiva.
            parameters: tuple[Any, ...] = tuple(values[field] for field in CLIENT_FIELDS) + (timestamp, client_id)  # Ordenamos parámetros y mantenemos el identificador fuera de campos editables.
            connection.execute("UPDATE clientes SET nombre = ?, apellido = ?, correo = ?, telefono = ?, empresa = ?, categoria = ?, presupuesto_estimado = ?, estado = ?, direccion = ?, ultima_actualizacion = ? WHERE id_cliente = ?", parameters)  # Actualizamos exclusivamente columnas autorizadas sin interpolar texto de formularios.
            description: str = f"Se actualizó {previous['codigo_cliente']}: {', '.join(changed)}."  # Registramos los nombres de campos cambiados sin almacenar valores sensibles anteriores.
            connection.execute("INSERT INTO historial_actividades(id_cliente, tipo_accion, descripcion, fecha) VALUES (?, ?, ?, ?)", (client_id, "ACTUALIZACION", description, timestamp))  # Guardamos auditoría dentro de la misma unidad atómica del cambio.
            return self._get_client(connection, client_id)  # Reflejamos el estado persistido para actualizar los componentes visuales.

    def delete_client(self, client_id: int) -> None:  # Eliminamos un cliente conservando una constancia independiente y mínima del borrado.
        with self.database.connection(write=True) as connection:  # Unimos eliminación y auditoría en una operación reversible si algo falla.
            client: dict[str, Any] = self._get_client(connection, client_id)  # Comprobamos existencia antes de registrar el evento.
            description: str = f"Se eliminó permanentemente el cliente {client['codigo_cliente']}."  # Evitamos retener nombres, teléfonos o correos del registro eliminado.
            connection.execute("INSERT INTO auditoria_eliminaciones(id_cliente_original, codigo_cliente, tipo_accion, descripcion, fecha) VALUES (?, ?, ?, ?, ?)", (client_id, client["codigo_cliente"], "ELIMINACION", description, utc_timestamp()))  # Guardamos el evento fuera del historial que se eliminará mediante CASCADE.
            connection.execute("DELETE FROM clientes WHERE id_cliente = ?", (client_id,))  # Eliminamos el cliente y dejamos actuar la clave foránea sobre su historial.

    def get_client(self, client_id: int) -> dict[str, Any]:  # Recuperamos un registro actualizado para abrir el formulario de edición.
        with self.database.connection() as connection:  # Aislamos la lectura y cerramos su conexión al finalizar.
            return self._get_client(connection, client_id)  # Reutilizamos el tratamiento de selecciones que ya no existen.

    def list_clients(self, search: str = "", category: str = "Todas") -> list[dict[str, Any]]:  # Consultamos la lista visible mediante búsqueda textual y categoría combinadas.
        clauses: list[str] = []  # Acumulamos fragmentos SQL constantes para los filtros elegidos.
        parameters: list[Any] = []  # Mantenemos separados todos los datos externos de las sentencias.
        if search:  # Añadimos búsqueda solamente cuando hay un término no vacío.
            escaped: str = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")  # Tratamos porcentajes y guiones bajos como texto literal en LIKE.
            pattern: str = f"%{escaped}%"  # Permitimos coincidencias dentro del texto, según el comportamiento solicitado.
            clauses.append("(nombre LIKE ? ESCAPE '\\' OR apellido LIKE ? ESCAPE '\\' OR correo LIKE ? ESCAPE '\\' OR empresa LIKE ? ESCAPE '\\' OR codigo_cliente LIKE ? ESCAPE '\\' OR (nombre || ' ' || apellido) LIKE ? ESCAPE '\\')")  # Cubrimos las cinco columnas y el nombre completo mostrado en la tabla.
            parameters.extend([pattern] * 6)  # Vinculamos el mismo patrón a cada columna sin concatenarlo en SQL.
        if category != "Todas":  # Combinamos el texto con una categoría específica cuando está seleccionada.
            clauses.append("categoria = ?")  # Dejamos el valor del catálogo en un parámetro independiente.
            parameters.append(category)  # Añadimos el filtro en el mismo orden que su marcador SQL.
        where: str = " WHERE " + " AND ".join(clauses) if clauses else ""  # Construimos la estructura final a partir de fragmentos internos seguros.
        with self.database.connection() as connection:  # Leemos una instantánea consistente para la vista o exportación.
            rows: list[sqlite3.Row] = connection.execute("SELECT * FROM clientes" + where + " ORDER BY fecha_registro DESC, id_cliente DESC", parameters).fetchall()  # Mostramos primero los registros más recientes con desempate estable.
            return [dict(row) for row in rows]  # Desacoplamos los datos retornados del recurso SQLite cerrado.

    def dashboard(self) -> dict[str, Any]:  # Reunimos indicadores y actividad reciente desde una única instantánea.
        with self.database.connection() as connection:  # Evitamos que las cifras se mezclen entre escrituras concurrentes.
            row: sqlite3.Row = connection.execute("SELECT COUNT(*) AS total, COALESCE(SUM(estado = 'Activo'), 0) AS active, COALESCE(SUM(estado = 'Inactivo'), 0) AS inactive, COALESCE(SUM(estado = 'En Espera'), 0) AS waiting, COALESCE(SUM(CASE WHEN categoria IN ('VIP', 'Corporativo') THEN presupuesto_estimado ELSE 0 END), 0) AS premium_budget, COALESCE(SUM(datetime(fecha_registro) >= datetime('now', '-30 days')), 0) AS recent_count FROM clientes").fetchone()  # Calculamos todos los indicadores del encabezado con una sola agregación SQL.
            result: dict[str, Any] = dict(row)  # Preparamos un objeto transportable al hilo visual.
            activities: list[sqlite3.Row] = connection.execute("SELECT tipo_accion, descripcion, fecha FROM (SELECT tipo_accion, descripcion, fecha, id_log AS orden FROM historial_actividades UNION ALL SELECT tipo_accion, descripcion, fecha, id_evento AS orden FROM auditoria_eliminaciones) ORDER BY fecha DESC, orden DESC LIMIT 5").fetchall()  # Unificamos historial vigente y borrados para que eliminar también sea visible.
            result["activities"] = [dict(activity) for activity in activities]  # Entregamos los cinco eventos más recientes con nombres de campo en español.
            categories: dict[str, int] = {category: 0 for category in CATEGORIES}  # Incluimos categorías vacías para que la vista pueda mantener su composición.
            categories.update({record["categoria"]: record["cantidad"] for record in connection.execute("SELECT categoria, COUNT(*) AS cantidad FROM clientes GROUP BY categoria").fetchall()})  # Completamos el desglose a partir de los datos persistidos.
            result["categories"] = categories  # Adjuntamos el reparto de clientes al mismo resultado del dashboard.
            return result  # Devolvemos un único paquete de datos coherentes.

    def settings(self) -> dict[str, str]:  # Reunimos el estado real de SQLite para el panel de mantenimiento.
        with self.database.connection() as connection:  # Leemos parámetros de la conexión que efectivamente usa la aplicación.
            settings: dict[str, str] = {str(row["clave"]): str(row["valor"]) for row in connection.execute("SELECT clave, valor FROM configuracion_sistema").fetchall()}  # Recuperamos versiones y ajustes guardados en la base.
            settings["database_path"] = str(self.database.path)  # Mostramos la ubicación exacta que contiene los datos de esta instalación.
            settings["journal_mode"] = str(connection.execute("PRAGMA journal_mode").fetchone()[0]).upper()  # Informamos el modo efectivo en lugar de asumir que WAL está activado.
            settings["foreign_keys"] = "ON" if connection.execute("PRAGMA foreign_keys").fetchone()[0] else "OFF"  # Exponemos el cumplimiento de restricciones relacionales.
            settings["sqlite_version"] = sqlite3.sqlite_version  # Identificamos la versión del motor embebido disponible.
            settings["total_clients"] = str(connection.execute("SELECT COUNT(*) FROM clientes").fetchone()[0])  # Entregamos un conteo actualizado para el mantenimiento.
        try:  # Protegemos las consultas al sistema de archivos igual que el resto de E/S.
            size: int = self.database.path.stat().st_size  # Medimos el tamaño del archivo principal de datos.
            wal: Path = Path(str(self.database.path) + "-wal")  # Incluimos el diario cuando contiene páginas aún no consolidadas.
            if wal.exists():  # Evitamos consultar atributos de un diario que SQLite ya retiró.
                size += wal.stat().st_size  # Reflejamos el espacio realmente ocupado por datos y escritura pendiente.
            settings["size_mb"] = f"{size / (1024 * 1024):.2f}"  # Formateamos una cifra legible en MiB para el usuario.
        except OSError as error:  # Convertimos desaparición o permisos en un fallo diagnosticable.
            REPOSITORY_LOGGER.exception("No se pudo medir el archivo de base de datos")  # Registramos la causa para revisión técnica.
            raise CRMError("No se pudo consultar el tamaño de la base de datos.") from error  # Evitamos presentar un dato inventado en el panel.
        settings["backup_directory"] = str(self.database.path.parent / "respaldos_antes_restaurar")  # Indicamos dónde se conservan los estados anteriores a restauraciones.
        settings["path"] = settings["database_path"]  # Ofrecemos una clave breve para componentes de mantenimiento reutilizables.
        settings["mode"] = settings["journal_mode"]  # Conservamos un alias legible para el indicador de conexión.
        settings["size"] = settings["size_mb"] + " MiB"  # Entregamos el tamaño ya acompañado de su unidad real.
        settings["clients"] = settings["total_clients"]  # Añadimos el alias de conteo para consumidores simples.
        return settings  # Devolvemos exclusivamente cadenas listas para ser renderizadas.
