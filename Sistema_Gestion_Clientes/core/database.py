"""Persistencia SQLite transaccional, respaldos consistentes y restauración verificada."""  # Encapsulamos todas las conexiones para mantener independiente la capa visual.
from __future__ import annotations  # Simplificamos referencias de tipos y compatibilidad de importaciones.
import logging  # Comunicamos diagnósticos al archivo configurado por el punto de entrada.
import math  # Detectamos importes no finitos antes de realizar operaciones numéricas de restauración.
import os  # Sustituimos archivos completos de manera atómica al restaurar.
import sqlite3  # Utilizamos el motor relacional incluido con Python.
import tempfile  # Reservamos rutas únicas para las restauraciones preparadas.
import threading  # Serializamos operaciones que afectan el archivo físico de la base de datos.
from contextlib import contextmanager  # Exponemos conexiones con límites de transacción explícitos.
from datetime import datetime, timezone  # Generamos fechas UTC precisas para auditoría y respaldos.
from pathlib import Path  # Administramos rutas portables y verificables.
from typing import Any, Iterator  # Describimos filas heterogéneas y generadores de conexiones.
from uuid import uuid4  # Evitamos colisiones cuando varios respaldos se crean en el mismo instante.
from core.errors import CRMError  # Presentamos errores controlados sin propagar mensajes SQL a la interfaz.
from core.validators import CLIENT_FIELDS, validate_client  # Reutilizamos reglas de negocio al revisar respaldos externos.

DATABASE_LOGGER: logging.Logger = logging.getLogger(__name__)  # Compartimos la configuración de registro sin crear archivos al importar.
DB_SCHEMA: tuple[str, ...] = (  # Definimos sentencias individuales para conservar una única transacción de inicialización.
    "CREATE TABLE IF NOT EXISTS clientes (id_cliente INTEGER PRIMARY KEY AUTOINCREMENT, codigo_cliente TEXT UNIQUE NOT NULL, nombre TEXT NOT NULL, apellido TEXT NOT NULL, empresa TEXT DEFAULT 'Particular', correo TEXT UNIQUE NOT NULL, telefono TEXT NOT NULL, direccion TEXT, categoria TEXT CHECK(categoria IN ('Standard', 'VIP', 'Corporativo', 'Frecuente')) DEFAULT 'Standard', presupuesto_estimado REAL DEFAULT 0.0, estado TEXT CHECK(estado IN ('Activo', 'Inactivo', 'En Espera')) DEFAULT 'Activo', fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP, ultima_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP)",  # Creamos íntegramente la tabla de clientes con las restricciones solicitadas.
    "CREATE TABLE IF NOT EXISTS historial_actividades (id_log INTEGER PRIMARY KEY AUTOINCREMENT, id_cliente INTEGER NOT NULL, tipo_accion TEXT NOT NULL, descripcion TEXT NOT NULL, fecha DATETIME DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (id_cliente) REFERENCES clientes(id_cliente) ON DELETE CASCADE)",  # Relacionamos el historial del cliente con borrado en cascada.
    "CREATE TABLE IF NOT EXISTS configuracion_sistema (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP)",  # Conservamos metadatos y preferencias persistentes del sistema.
    "CREATE TABLE IF NOT EXISTS auditoria_eliminaciones (id_evento INTEGER PRIMARY KEY AUTOINCREMENT, id_cliente_original INTEGER NOT NULL, codigo_cliente TEXT NOT NULL, tipo_accion TEXT NOT NULL CHECK(tipo_accion = 'ELIMINACION'), descripcion TEXT NOT NULL, fecha DATETIME NOT NULL)",  # Preservamos la constancia mínima de cada eliminación pese al CASCADE del historial.
    "CREATE INDEX IF NOT EXISTS idx_clientes_correo ON clientes(correo)",  # Añadimos el índice explícito de correo exigido por el contrato.
    "CREATE INDEX IF NOT EXISTS idx_clientes_nombre ON clientes(nombre, apellido)",  # Aceleramos recorridos ordenados y consultas por prefijo de nombre.
    "CREATE INDEX IF NOT EXISTS idx_clientes_estado ON clientes(estado)",  # Facilitamos agrupaciones y filtros por estado.
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_clientes_correo_normalizado ON clientes(lower(correo))",  # Impedimos duplicados de correo incluso ante escrituras externas con mayúsculas distintas.
    "CREATE INDEX IF NOT EXISTS idx_clientes_categoria ON clientes(categoria)",  # Reducimos el trabajo de consultas que aíslan una categoría.
    "CREATE INDEX IF NOT EXISTS idx_historial_fecha ON historial_actividades(fecha DESC)",  # Mantenemos eficiente la consulta del historial reciente.
    "CREATE INDEX IF NOT EXISTS idx_eliminaciones_fecha ON auditoria_eliminaciones(fecha DESC)",  # Ordenamos rápidamente los eventos que sobreviven al borrado del cliente.
)  # Cerramos el catálogo de sentencias ejecutadas sin interpolar datos del usuario.
DB_COLUMNS: dict[str, tuple[str, ...]] = {  # Declaramos nombres esperados para validar respaldos antes de leer sus filas.
    "clientes": ("id_cliente", "codigo_cliente", "nombre", "apellido", "empresa", "correo", "telefono", "direccion", "categoria", "presupuesto_estimado", "estado", "fecha_registro", "ultima_actualizacion"),  # Enumeramos las columnas exportables y restaurables del cliente.
    "historial_actividades": ("id_log", "id_cliente", "tipo_accion", "descripcion", "fecha"),  # Enumeramos la estructura del historial relacional.
    "configuracion_sistema": ("clave", "valor", "fecha_modificacion"),  # Enumeramos los metadatos persistentes admitidos.
    "auditoria_eliminaciones": ("id_evento", "id_cliente_original", "codigo_cliente", "tipo_accion", "descripcion", "fecha"),  # Enumeramos la estructura de auditoría independiente.
}  # Cerramos el contrato de estructura de archivos compatibles.

def utc_timestamp() -> str:  # Centralizamos el formato de fecha para ordenar correctamente todos los eventos.
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")  # Conservamos microsegundos y usamos UTC compatible con funciones de fecha SQLite.

class Database:  # Administramos la base local sin conservar conexiones ligadas a un hilo concreto.
    def __init__(self, path: Path) -> None:  # Recibimos una ruta decidida por el punto de entrada de la aplicación.
        self.path: Path = path.expanduser().resolve()  # Establecemos una ubicación absoluta estable para todo el ciclo de vida.
        self._lock: Any = threading.RLock()  # Permitimos que backup y restore aniden conexiones dentro de un bloqueo reentrante.

    @contextmanager  # Transformamos el generador en un administrador de contexto seguro.
    def connection(self, write: bool = False) -> Iterator[sqlite3.Connection]:  # Entregamos una conexión de vida corta con transacción automática.
        connection: sqlite3.Connection | None = None  # Registramos si se abrió el recurso para garantizar su cierre.
        with self._lock:  # Evitamos que una restauración sustituya el archivo durante una consulta local.
            try:  # Protegemos apertura, pragmas, transacción y operaciones del consumidor.
                connection = sqlite3.connect(self.path, timeout=10.0)  # Esperamos bloqueos transitorios en lugar de fallar instantáneamente.
                connection.row_factory = sqlite3.Row  # Exponemos columnas con nombre para evitar dependencias de posiciones.
                connection.execute("PRAGMA busy_timeout = 10000")  # Aplicamos un límite uniforme a todas las esperas del motor.
                connection.execute("PRAGMA foreign_keys = ON")  # Activamos las relaciones y sus restricciones en cada conexión.
                connection.execute("PRAGMA trusted_schema = OFF")  # Restringimos funciones no confiables en objetos declarados en el archivo.
                mode: str = str(connection.execute("PRAGMA journal_mode = WAL").fetchone()[0]).lower()  # Activamos el diario WAL antes de iniciar cualquier transacción.
                if mode != "wal":  # Verificamos que el almacenamiento admita efectivamente el modo solicitado.
                    raise CRMError("No se pudo activar el modo WAL. Selecciona una carpeta local con permisos de escritura.")  # Evitamos anunciar un modo que no está operativo.
                connection.execute("PRAGMA synchronous = FULL")  # Priorizamos durabilidad de datos ante apagados inesperados.
                with connection:  # Dejamos que SQLite confirme el éxito o revierta cualquier excepción.
                    connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")  # Reservamos escritura antes de modificar y fijamos instantáneas coherentes para lecturas.
                    yield connection  # Cedemos la conexión ya protegida al bloque de negocio.
            except sqlite3.IntegrityError as error:  # Distinguimos restricciones del modelo de otros errores del motor.
                DATABASE_LOGGER.exception("Una operación incumplió la integridad de la base de datos")  # Registramos el diagnóstico técnico para mantenimiento.
                message: str = "Ya existe un cliente con ese correo electrónico." if "correo" in str(error).lower() else "No se pudo guardar el cambio porque incumple una regla de integridad."  # Convertimos duplicados en una explicación concreta.
                raise CRMError(message) from error  # Entregamos un error controlado al trabajador de la interfaz.
            except sqlite3.Error as error:  # Capturamos problemas de disco, bloqueo, estructura y ejecución SQL.
                DATABASE_LOGGER.exception("Falló una operación SQLite")  # Conservamos información detallada en error_log.txt mediante el logger global.
                raise CRMError("No se pudo acceder a la base de datos. Revisa los permisos y vuelve a intentarlo; consulta error_log.txt si continúa.") from error  # Mantenemos el mensaje visual comprensible.
            finally:  # Cerramos la conexión también cuando el llamador genera una excepción.
                if connection is not None:  # No intentamos liberar un recurso que nunca se abrió.
                    try:  # Protegemos explícitamente la última llamada al motor SQLite.
                        connection.close()  # Liberamos descriptores y bloqueos antes de devolver el control.
                    except sqlite3.Error:  # Evitamos que el cierre oculte una excepción anterior más relevante.
                        DATABASE_LOGGER.exception("No se pudo cerrar una conexión SQLite")  # Dejamos constancia de fallos excepcionales de liberación.

    def initialize(self) -> None:  # Creamos la estructura automáticamente y validamos instalaciones existentes.
        try:  # Protegemos la preparación del directorio ante fallos del sistema de archivos.
            self.path.parent.mkdir(parents=True, exist_ok=True)  # Permitimos el primer arranque sin intervención manual.
        except OSError as error:  # Convertimos permisos y rutas inválidas en mensajes de aplicación.
            DATABASE_LOGGER.exception("No se pudo preparar el directorio de datos")  # Registramos el motivo técnico de la inicialización fallida.
            raise CRMError("No se pudo crear la carpeta de datos. Revisa sus permisos.") from error  # Evitamos que el arranque falle con una traza sin explicación.
        with self.connection(write=True) as connection:  # Creamos tablas e índices en una sola transacción reversible.
            if connection.execute("PRAGMA user_version").fetchone()[0] > 1:  # Consultamos la versión antes de ejecutar DDL para no degradar bases de una aplicación futura.
                raise CRMError("La base pertenece a una versión más reciente de Nexus CRM. Abre el archivo con esa versión.")  # Conservamos intacta su estructura y versión de esquema.
            statement: str  # Declaramos el tipo de cada sentencia perteneciente al esquema interno.
            for statement in DB_SCHEMA:  # Recorremos exclusivamente instrucciones estáticas controladas por la aplicación.
                connection.execute(statement)  # Ejecutamos cada definición sin el commit implícito de executescript.
            connection.execute("INSERT OR IGNORE INTO configuracion_sistema(clave, valor) VALUES (?, ?)", ("version_esquema", "1"))  # Registramos la versión inicial sin sobrescribir ajustes existentes.
            connection.execute("INSERT OR IGNORE INTO configuracion_sistema(clave, valor) VALUES (?, ?)", ("version_aplicacion", "2.4.0"))  # Guardamos información útil para el panel de mantenimiento.
            connection.execute("PRAGMA user_version = 1")  # Marcamos también la versión en los metadatos propios de SQLite.
            self._validate_schema(connection)  # Detectamos archivos incompatibles antes de permitir operaciones de negocio.

    def _validate_schema(self, connection: sqlite3.Connection, allow_missing_deletions: bool = False) -> None:  # Validamos estructura e integridad dentro de un contexto que captura sqlite3.Error.
        if connection.execute("PRAGMA user_version").fetchone()[0] > 1:  # Rechazamos también restauraciones de archivos creados por versiones futuras.
            raise CRMError("El respaldo pertenece a una versión más reciente de Nexus CRM.")  # Evitamos interpretar datos nuevos con reglas de una versión anterior.
        objects: list[sqlite3.Row] = connection.execute("SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()  # Inspeccionamos metadatos sin ejecutar código suministrado por el respaldo.
        if any(row["type"] in ("trigger", "view") for row in objects):  # Rechazamos lógica almacenada que no pertenece al esquema de esta aplicación.
            raise CRMError("La base seleccionada contiene vistas o disparadores no compatibles.")  # Impedimos importar efectos laterales ocultos.
        tables: set[str] = {row["name"] for row in objects if row["type"] == "table"}  # Extraemos únicamente los nombres de tablas de usuario.
        expected: set[str] = set(DB_COLUMNS)  # Partimos del conjunto completo de tablas propias.
        if allow_missing_deletions and "auditoria_eliminaciones" not in tables:  # Admitimos respaldos del esquema base solicitado sin la extensión de borrados.
            expected.remove("auditoria_eliminaciones")  # Dejamos que la reconstrucción cree vacía la auditoría adicional.
        if tables != expected:  # Evitamos tratar cualquier SQLite arbitrario como un respaldo del CRM.
            raise CRMError("El archivo no contiene las tablas esperadas de Nexus CRM.")  # Explicamos la incompatibilidad sin modificar el archivo activo.
        table: str  # Anotamos el identificador de tabla usado en consultas internas de inspección.
        for table in expected:  # Revisamos cada tabla del contrato previamente cerrado.
            info: list[sqlite3.Row] = connection.execute(f'PRAGMA table_info("{table}")').fetchall()  # Interpolamos solamente nombres constantes, nunca valores del usuario.
            if tuple(row["name"] for row in info) != DB_COLUMNS[table]:  # Exigimos columnas y orden conocidos para reconstruir sin ambigüedad.
                raise CRMError(f"La estructura de {table} no es compatible con esta versión.")  # Identificamos la tabla que requiere otro formato o migración.
            if not info[0]["pk"]:  # Confirmamos la presencia de la clave primaria de cada entidad.
                raise CRMError("El respaldo no conserva las claves primarias requeridas.")  # Rechazamos estructuras que perderían identidad de registros.
            required: dict[str, set[str]] = {"clientes": {"codigo_cliente", "nombre", "apellido", "correo", "telefono"}, "historial_actividades": {"id_cliente", "tipo_accion", "descripcion"}, "configuracion_sistema": {"valor"}, "auditoria_eliminaciones": {"id_cliente_original", "codigo_cliente", "tipo_accion", "descripcion", "fecha"}}  # Reproducimos las restricciones NOT NULL del esquema canónico.
            if any(not row["notnull"] for row in info if row["name"] in required[table]):  # Exigimos que los archivos externos impidan ausencias en campos obligatorios.
                raise CRMError("El respaldo no conserva los campos obligatorios del esquema.")  # Rechazamos copias con restricciones debilitadas aunque sus filas actuales parezcan válidas.
            integer_columns: set[str] = {"id_cliente", "id_log", "id_evento", "id_cliente_original"}  # Identificamos claves y referencias que deben mantener afinidad entera.
            datetime_columns: set[str] = {"fecha_registro", "ultima_actualizacion", "fecha", "fecha_modificacion"}  # Identificamos marcas temporales declaradas con el tipo solicitado.
            expected_types: dict[str, str] = {column: "INTEGER" if column in integer_columns else "DATETIME" if column in datetime_columns else "REAL" if column == "presupuesto_estimado" else "TEXT" for column in DB_COLUMNS[table]}  # Derivamos los tipos autorizados para cada columna del contrato.
            if any(str(row["type"]).upper() != expected_types[row["name"]] for row in info):  # Comparamos tipos declarados para impedir reconstrucciones ambiguas por afinidad SQLite.
                raise CRMError("El respaldo contiene tipos de columna incompatibles con esta versión.")  # Solicitamos un respaldo compatible antes de sustituir datos.
        unique_columns: set[tuple[str, ...]] = set()  # Acumulamos restricciones únicas declaradas sobre clientes.
        index: sqlite3.Row  # Declaramos el tipo de la fila de índice inspeccionada.
        for index in connection.execute("PRAGMA index_list(clientes)").fetchall():  # Enumeramos índices sin ejecutar sentencias almacenadas.
            if index["unique"]:  # Solo necesitamos las restricciones que impiden duplicaciones de identidad.
                escaped: str = index["name"].replace('"', '""')  # Escapamos identificadores procedentes de archivos externos antes del PRAGMA.
                unique_columns.add(tuple(row["name"] for row in connection.execute(f'PRAGMA index_info("{escaped}")').fetchall()))  # Conservamos las columnas de cada índice único.
        if ("codigo_cliente",) not in unique_columns or ("correo",) not in unique_columns:  # Exigimos las dos restricciones únicas del contrato original.
            raise CRMError("El respaldo no conserva las restricciones únicas de código y correo.")  # Evitamos restauraciones con registros ambiguos.
        foreign_keys: list[sqlite3.Row] = connection.execute("PRAGMA foreign_key_list(historial_actividades)").fetchall()  # Comprobamos la relación de auditoría y su política de borrado.
        if not any(row["table"] == "clientes" and row["from"] == "id_cliente" and row["to"] == "id_cliente" and row["on_delete"] == "CASCADE" for row in foreign_keys):  # Confirmamos los cuatro componentes de la clave foránea solicitada.
            raise CRMError("El respaldo no conserva la relación de auditoría esperada.")  # Rechazamos esquemas con semántica de eliminación incompatible.
        client_sql: str = next(str(row["sql"]) for row in objects if row["type"] == "table" and row["name"] == "clientes")  # Recuperamos la declaración de clientes como texto inerte.
        compact_sql: str = "".join(client_sql.lower().split())  # Normalizamos mayúsculas y espacios para verificar los CHECK esperados.
        if "check(categoriain('standard','vip','corporativo','frecuente'))" not in compact_sql or "check(estadoin('activo','inactivo','enespera'))" not in compact_sql:  # Exigimos catálogos restringidos equivalentes al esquema suministrado.
            raise CRMError("El respaldo no conserva las restricciones de categorías y estados.")  # Evitamos aceptar versiones que permitirían valores ajenos a la interfaz.
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":  # Verificamos páginas, índices y restricciones almacenadas antes de utilizar datos.
            raise CRMError("La comprobación de integridad detectó daños en el archivo seleccionado.")  # Impedimos reemplazar una base válida con una copia dañada.
        if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:  # Detectamos referencias huérfanas incluso si el respaldo se escribió sin foreign_keys.
            raise CRMError("El archivo contiene actividades sin un cliente asociado.")  # Explicamos la causa de rechazo en términos del negocio.

    def backup(self, directory: Path) -> Path:  # Producimos una copia coherente incluyendo cambios pendientes en WAL.
        target: sqlite3.Connection | None = None  # Conservamos el recurso de escritura para liberarlo siempre.
        result: Path | None = None  # Recordamos el nombre de respaldo únicamente después de elegir un destino.
        completed: bool = False  # Distinguimos un archivo verificado de uno parcialmente creado.
        with self._lock:  # Excluimos restauraciones y escrituras locales durante la captura de la instantánea.
            try:  # Protegemos tanto llamadas SQLite como operaciones de directorio.
                directory = directory.expanduser().resolve()  # Fijamos una carpeta absoluta para nombrar y comunicar la copia.
                directory.mkdir(parents=True, exist_ok=True)  # Permitimos crear una carpeta de respaldo nueva elegida por el usuario.
                result = directory / f"backup_clientes_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{uuid4().hex[:6]}.db"  # Evitamos sobrescribir respaldos previos incluso en operaciones muy próximas.
                target = sqlite3.connect(result)  # Abrimos un destino independiente para la API oficial de copia.
                with self.connection() as source:  # Abrimos el origen bajo las mismas garantías del resto de consultas.
                    source.backup(target, pages=256, sleep=0.05)  # Capturamos una instantánea consistente sin copiar solamente el archivo principal de WAL.
                if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":  # Verificamos que la copia final sea legible y consistente.
                    raise CRMError("No se pudo verificar la integridad de la copia de seguridad.")  # No anunciamos como correcto un respaldo dudoso.
                completed = True  # Habilitamos la conservación del archivo comprobado.
                return result  # Entregamos la ruta exacta para mostrarla en el panel de mantenimiento.
            except (sqlite3.Error, OSError) as error:  # Capturamos fallos del motor y del sistema de archivos.
                DATABASE_LOGGER.exception("No se pudo crear la copia de seguridad")  # Registramos la causa detallada del fallo.
                raise CRMError("No se pudo crear la copia. Revisa la carpeta, sus permisos y el espacio disponible.") from error  # Sugerimos comprobaciones prácticas al usuario.
            finally:  # Liberamos el destino y retiramos archivos incompletos en cualquier ruta de salida.
                if target is not None:  # Cerramos únicamente conexiones que llegaron a abrirse.
                    try:  # Protegemos el cierre frente a errores extraordinarios de SQLite.
                        target.close()  # Aseguramos que el archivo pueda copiarse o expulsarse después de la operación.
                    except sqlite3.Error:  # Evitamos ocultar la excepción original durante la limpieza.
                        DATABASE_LOGGER.exception("No se pudo cerrar el destino de respaldo")  # Documentamos el problema de liberación.
                if result is not None and not completed:  # Retiramos solamente la copia nueva que no alcanzó un estado válido.
                    self._remove_temporary(result)  # Reutilizamos limpieza protegida para no propagar fallos secundarios.

    @staticmethod  # Indicamos que la limpieza no depende de una instancia de conexión.
    def _remove_temporary(path: Path) -> None:  # Eliminamos un archivo propio sin afectar destinos elegidos anteriormente.
        try:  # Protegemos la limpieza de errores de permisos o desaparición externa.
            path.unlink(missing_ok=True)  # Borramos la ruta exacta y toleramos que ya no exista.
        except OSError:  # Conservamos el resultado principal aunque falle la retirada de un temporal.
            DATABASE_LOGGER.exception("No se pudo retirar un archivo temporal de base de datos")  # Dejamos un diagnóstico para mantenimiento.

    def restore(self, source_path: Path) -> Path:  # Validamos, reconstruimos y sustituimos el archivo activo conservando una copia previa.
        source: sqlite3.Connection | None = None  # Registramos la conexión de solo lectura del respaldo seleccionado.
        staging_path: Path | None = None  # Conservamos la ruta temporal que se convertirá en la base activa.
        maintenance: sqlite3.Connection | None = None  # Reservamos una conexión especial para retirar WAL antes del reemplazo físico.
        with self._lock:  # Impedimos que otras operaciones locales mantengan conexiones durante la sustitución.
            try:  # Protegemos todo el flujo sin tocar la base activa hasta verificar la nueva copia.
                source_path = source_path.expanduser().resolve()  # Fijamos la ruta real para detectar restauraciones sobre el mismo archivo.
                if source_path == self.path or not source_path.is_file():  # Rechazamos fuentes inexistentes y el archivo actualmente abierto.
                    raise CRMError("Selecciona un archivo de respaldo distinto de la base de datos actual.")  # Damos una instrucción útil antes de iniciar trabajo en disco.
                source = sqlite3.connect(source_path.as_uri() + "?mode=ro", uri=True, timeout=10.0)  # Abrimos el respaldo en modo de lectura para no modificar el original.
                source.row_factory = sqlite3.Row  # Obtenemos filas con nombre durante la inspección y reconstrucción.
                source.execute("PRAGMA query_only = ON")  # Reforzamos que esta conexión nunca escriba en el respaldo.
                source.execute("PRAGMA trusted_schema = OFF")  # Desactivamos confianza en expresiones definidas por archivos externos.
                source.execute("PRAGMA foreign_keys = ON")  # Habilitamos la inspección coherente de las relaciones declaradas.
                source.execute("BEGIN")  # Fijamos una instantánea mientras validamos y copiamos las tablas seleccionadas.
                self._validate_schema(source, allow_missing_deletions=True)  # Rechazamos estructura desconocida, daño físico y referencias rotas.
                descriptor: int  # Anotamos el descriptor reservado para crear el archivo temporal de manera exclusiva.
                filename: str  # Anotamos la ruta devuelta por el generador de nombres seguros.
                descriptor, filename = tempfile.mkstemp(prefix=".nexus_restore_", suffix=".db", dir=self.path.parent)  # Creamos el temporal en el mismo volumen del destino final.
                os.close(descriptor)  # Liberamos el descriptor antes de que SQLite abra el archivo en Windows.
                staging_path = Path(filename)  # Transformamos el nombre seguro en una ruta del dominio de persistencia.
                staging: Database = Database(staging_path)  # Construimos una base propia en lugar de importar objetos SQL externos.
                staging.initialize()  # Generamos exclusivamente tablas, índices y restricciones de esta versión.
                available: set[str] = {row[0] for row in source.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()}  # Identificamos la extensión opcional de auditoría en el respaldo.
                with staging.connection(write=True) as target:  # Copiamos todas las filas dentro de una única transacción reversible.
                    target.execute("DELETE FROM configuracion_sistema")  # Sustituimos los metadatos iniciales por los existentes en la copia validada.
                    table: str  # Declaramos el nombre de tabla a reconstruir siguiendo el orden de dependencias.
                    columns: tuple[str, ...]  # Declaramos la secuencia cerrada de nombres de columna autorizados.
                    for table, columns in DB_COLUMNS.items():  # Insertamos primero clientes y después sus actividades relacionadas.
                        if table not in available:  # Permitimos una auditoría de eliminaciones ausente en respaldos del esquema base.
                            continue  # Conservamos vacía la tabla adicional recién creada.
                        column_sql: str = ", ".join(f'"{column}"' for column in columns)  # Construimos identificadores exclusivamente desde el contrato constante.
                        placeholders: str = ", ".join("?" for column in columns)  # Reservamos parámetros separados para todos los valores importados.
                        rows: sqlite3.Cursor = source.execute(f'SELECT {column_sql} FROM "{table}"')  # Leemos solamente columnas conocidas sin ejecutar SQL guardado en el respaldo.
                        row: sqlite3.Row  # Declaramos el tipo de cada registro transmitido a la nueva base.
                        for row in rows:  # Transmitimos registros progresivamente para no duplicar toda la base en memoria.
                            if table == "clientes":  # Aplicamos reglas de negocio además de las restricciones estructurales.
                                self._validate_imported_client(dict(row))  # Rechazamos presupuestos inválidos y campos incompatibles antes del reemplazo.
                            target.execute(f'INSERT INTO "{table}" ({column_sql}) VALUES ({placeholders})', tuple(row))  # Usamos parámetros incluso cuando los datos proceden de otra SQLite.
                    sequence: sqlite3.Row  # Anotamos cada contador histórico de identidad del respaldo original.
                    for sequence in source.execute("SELECT name, seq FROM sqlite_sequence").fetchall():  # Recuperamos máximos de AUTOINCREMENT que pueden superar las filas aún existentes.
                        if sequence["name"] in {"clientes", "historial_actividades", "auditoria_eliminaciones"}:  # Admitimos únicamente contadores de tablas propias que generan identificadores.
                            if not isinstance(sequence["seq"], int) or not 0 <= sequence["seq"] <= 9223372036854775807:  # Validamos el dominio entero usado por SQLite para evitar desbordamientos o contadores manipulados.
                                raise CRMError("El respaldo contiene un contador de registros inválido.")  # Rechazamos el archivo sin arriesgar futuras altas de clientes.
                            current: sqlite3.Row | None = target.execute("SELECT seq FROM sqlite_sequence WHERE name = ?", (sequence["name"],)).fetchone()  # Consultamos el máximo obtenido al copiar filas que todavía existen.
                            high_water_mark: int = max(sequence["seq"], int(current[0]) if current else 0)  # Preservamos el mayor identificador histórico sin disminuir el máximo reconstruido.
                            if current is None:  # Atendemos tablas cuyos registros fueron eliminados completamente antes del respaldo.
                                target.execute("INSERT INTO sqlite_sequence(name, seq) VALUES (?, ?)", (sequence["name"], high_water_mark))  # Conservamos su historial numérico aunque ahora estén vacías.
                            else:  # Actualizamos contadores creados automáticamente al copiar registros existentes.
                                target.execute("UPDATE sqlite_sequence SET seq = ? WHERE name = ?", (high_water_mark, sequence["name"]))  # Evitamos reutilizar identificadores correspondientes a entidades previamente eliminadas.
                    target.execute("INSERT OR REPLACE INTO configuracion_sistema(clave, valor, fecha_modificacion) VALUES (?, ?, ?)", ("version_esquema", "1", utc_timestamp()))  # Alineamos la versión con el esquema efectivamente reconstruido.
                    self._validate_schema(target)  # Confirmamos restricciones, relaciones e integridad de la nueva base final.
                source.close()  # Cerramos la fuente antes de operaciones físicas y liberamos su instantánea.
                source = None  # Marcamos la conexión como liberada para evitar cerrar dos veces.
                safety_backup: Path = self.backup(self.path.parent / "respaldos_antes_restaurar")  # Preservamos obligatoriamente el estado activo antes de sustituirlo.
                maintenance = sqlite3.connect(self.path, timeout=10.0)  # Abrimos una conexión de mantenimiento sin iniciar una transacción de negocio.
                checkpoint: tuple[Any, ...] = tuple(maintenance.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone())  # Trasladamos páginas WAL al archivo principal antes del reemplazo.
                if checkpoint[0] != 0 or maintenance.execute("PRAGMA journal_mode = DELETE").fetchone()[0].lower() != "delete":  # Exigimos retirar WAL y obtener acceso suficiente al archivo activo.
                    raise CRMError("La base está siendo utilizada por otra aplicación. Ciérrala e intenta restaurar de nuevo.")  # Detenemos el reemplazo si hay otro consumidor manteniendo bloqueos.
                maintenance.close()  # Liberamos el último descriptor antes del reemplazo atómico en Windows.
                maintenance = None  # Registramos que ya no hay conexión de mantenimiento viva.
                os.replace(staging_path, self.path)  # Publicamos solamente la reconstrucción que superó todas las comprobaciones.
                staging_path = None  # Evitamos eliminar la nueva base al ejecutar la limpieza final.
                self.initialize()  # Reactivamos WAL y comprobamos el archivo recién publicado.
                return safety_backup  # Permitimos al usuario localizar la copia de su estado anterior.
            except (sqlite3.Error, OSError, ValueError, TypeError) as error:  # Capturamos daños, permisos, formatos de datos y fallos de reemplazo.
                DATABASE_LOGGER.exception("No se pudo restaurar la base de datos")  # Conservamos el diagnóstico para soporte y mantenimiento.
                raise CRMError("No se pudo restaurar el archivo seleccionado. Comprueba que sea un respaldo válido de Nexus CRM y que la carpeta permita escritura.") from error  # Ofrecemos un mensaje claro sin exponer sentencias o registros.
            finally:  # Cerramos todos los recursos incluso cuando la validación rechaza la copia.
                pending: sqlite3.Connection | None  # Anotamos cada conexión pendiente de liberación.
                for pending in (source, maintenance):  # Centralizamos el cierre protegido de las conexiones especiales.
                    if pending is not None:  # Omitimos recursos que ya se liberaron en la ruta de éxito.
                        try:  # Capturamos errores de cierre sin sustituir el fallo original.
                            pending.close()  # Liberamos lectura y bloqueos físicos restantes.
                        except sqlite3.Error:  # Registramos problemas infrecuentes del motor durante la liberación.
                            DATABASE_LOGGER.exception("No se pudo cerrar una conexión de restauración")  # Dejamos información suficiente para revisar el incidente.
                if staging_path is not None:  # Solo retiramos la base temporal cuando no se publicó con éxito.
                    self._remove_temporary(staging_path)  # Eliminamos la copia de trabajo incompleta o rechazada.
                    self._remove_temporary(Path(str(staging_path) + "-wal"))  # Retiramos el diario temporal asociado si SQLite dejó uno pendiente.
                    self._remove_temporary(Path(str(staging_path) + "-shm"))  # Retiramos exclusivamente la memoria compartida del temporal propio.

    @staticmethod  # La validación de una fila importada no necesita acceder a la base activa.
    def _validate_imported_client(row: dict[str, Any]) -> None:  # Contrastamos registros externos con las reglas operativas de esta versión.
        budget: float = float(row["presupuesto_estimado"] or 0)  # Convertimos el REAL restaurado a una magnitud validable.
        if not math.isfinite(budget) or budget < 0 or budget > 999999999999.99 or not abs(budget * 100 - round(budget * 100)) < 0.02:  # Rechazamos presupuestos negativos, infinitos, enormes o con precisión excesiva antes de redondear.
            raise CRMError("El respaldo contiene presupuestos incompatibles con esta versión.")  # Impedimos publicar datos que el formulario no podría volver a guardar.
        data: dict[str, str] = {field: str(row[field] or "") for field in CLIENT_FIELDS}  # Adaptamos las columnas externas al contrato textual del validador compartido.
        data["presupuesto_estimado"] = f"{budget:.2f}"  # Evitamos notación científica al revisar valores REAL del respaldo.
        validate_client(data)  # Verificamos correo, teléfono, nombres, catálogos y límites sin reescribir los datos importados.
        if not isinstance(row["codigo_cliente"], str) or not row["codigo_cliente"].strip():  # Exigimos códigos visibles además de la unicidad del esquema.
            raise CRMError("El respaldo contiene un código de cliente vacío o inválido.")  # Evitamos referencias de usuario que no podrían identificarse en la tabla.
        for field in ("fecha_registro", "ultima_actualizacion"):  # Revisamos que las fechas necesarias para métricas y ordenación sean interpretables.
            datetime.fromisoformat(str(row[field]))  # Rechazamos fechas nulas o ilegibles antes de publicar la restauración.
