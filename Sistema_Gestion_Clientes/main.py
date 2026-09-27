# Versión autónoma generada desde las capas verificadas; conserva sus clases y comentarios.
from __future__ import annotations  # Diferimos tipos para conservar las referencias entre capas.


# Capa integrada desde core.errors: código completo sin dependencia del paquete original.

"""Errores de negocio seguros para presentar en la interfaz."""  # Centralizamos mensajes de usuario sin acoplarlos a ventanas.

class CRMError(Exception):  # Definimos el contrato de fallos recuperables que la interfaz puede mostrar.
    """Fallo controlado con un mensaje comprensible para el usuario."""  # Documentamos que el texto no contiene SQL ni datos internos.

class ValidationError(CRMError):  # Diferenciamos los campos inválidos de los errores de infraestructura.
    def __init__(self, errors: dict[str, str]) -> None:  # Recibimos mensajes por campo para permitir resaltado en formularios.
        self.errors: dict[str, str] = errors  # Conservamos los mensajes originales para consumidores que necesiten cada campo.
        super().__init__("\n".join(errors.values()))  # Ofrecemos también un resumen legible para un modal convencional.


# Capa integrada desde core.validators: código completo sin dependencia del paquete original.

"""Validación y normalización de formularios sin dependencias gráficas."""  # Situamos las reglas compartidas en un módulo comprobable aisladamente.
import re  # Utilizamos expresiones regulares para validar formatos completos.
import unicodedata  # Normalizamos texto Unicode y reconocemos caracteres de control.
from decimal import Decimal, InvalidOperation  # Interpretamos importes sin errores binarios durante su validación.
from typing import Any  # Describimos registros que combinan texto, números e identificadores.

CATEGORIES: tuple[str, ...] = ("Standard", "VIP", "Corporativo", "Frecuente")  # Fijamos las categorías admitidas por interfaz y base de datos.
STATUSES: tuple[str, ...] = ("Activo", "Inactivo", "En Espera")  # Compartimos el catálogo de estados válidos.
CLIENT_FIELDS: tuple[str, ...] = ("nombre", "apellido", "correo", "telefono", "empresa", "categoria", "presupuesto_estimado", "estado", "direccion")  # Limitamos los campos que el formulario puede modificar.
EMAIL_PATTERN: re.Pattern[str] = re.compile(r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}")  # Validamos correo convencional con dominio completo, sin puntos consecutivos ni etiquetas vacías.
PHONE_PATTERN: re.Pattern[str] = re.compile(r"\+?[0-9][0-9 ()-]{5,23}[0-9]")  # Permitimos números internacionales y separadores de presentación acotados.
MONEY_PATTERN: re.Pattern[str] = re.compile(r"(?:0|[1-9][0-9]{0,11})(?:[.,][0-9]{1,2})?")  # Admitimos importes positivos con dos decimales y sin separadores de miles ambiguos.
NAME_PATTERN: re.Pattern[str] = re.compile(r"[^\W\d_]+(?:[ '\u2019-][^\W\d_]+)*", re.UNICODE)  # Admitimos nombres Unicode con espacios, apóstrofes y guiones entre palabras.

def sanitize_text(value: str, multiline: bool = False) -> str:  # Normalizamos texto sin alterar símbolos útiles ni construir instrucciones SQL.
    normalized: str = unicodedata.normalize("NFC", value).strip()  # Unificamos acentos compuestos y eliminamos espacios exteriores.
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")  # Homogeneizamos los saltos de línea recibidos desde Windows.
    return "\n".join(" ".join(line.split()) for line in normalized.split("\n")) if multiline else " ".join(normalized.split())  # Conservamos líneas de direcciones y compactamos espacios del resto de campos.

def validate_client(data: dict[str, str]) -> dict[str, Any]:  # Convertimos un formulario de texto en un registro seguro para SQL parametrizado.
    errors: dict[str, str] = {}  # Acumulamos todos los problemas para evitar ciclos de corrección de un solo campo.
    cleaned: dict[str, Any] = {}  # Preparamos exclusivamente las columnas editables autorizadas.
    field: str  # Declaramos explícitamente el tipo del nombre de cada campo procesado.
    for field in CLIENT_FIELDS:  # Recorremos el contrato cerrado de campos y descartamos identificadores externos.
        value: Any = data.get(field, "")  # Leemos cada valor sin confiar en que el llamador respete los tipos.
        if not isinstance(value, str):  # Evitamos conversiones silenciosas de objetos arbitrarios.
            errors[field] = f"El campo {field} debe contener texto."  # Explicamos el tipo esperado sin incluir el valor recibido.
            value = ""  # Continuamos revisando los demás campos con un valor neutral.
        if any(unicodedata.category(character).startswith("C") and not (field == "direccion" and character in "\r\n\t") for character in value):  # Rechazamos controles invisibles que podrían falsear registros o archivos exportados.
            errors[field] = f"El campo {field} contiene caracteres de control no permitidos."  # Identificamos el campo problemático para su corrección.
        cleaned[field] = sanitize_text(value, multiline=field == "direccion")  # Guardamos una representación textual consistente.
    for field in ("nombre", "apellido"):  # Aplicamos las mismas reglas de longitud y alfabeto a ambos nombres.
        if not 2 <= len(cleaned[field]) <= 80 or NAME_PATTERN.fullmatch(cleaned[field]) is None:  # Verificamos letras Unicode y separadores permitidos sobre toda la cadena.
            errors[field] = f"{field.capitalize()}: utiliza entre 2 y 80 letras; se permiten espacios, guiones y apóstrofes."  # Damos una regla accionable en español.
    cleaned["correo"] = cleaned["correo"].lower()  # Tratamos variaciones de mayúsculas como un mismo correo para prevenir duplicados.
    email: str = cleaned["correo"]  # Aislamos el correo normalizado para verificar su estructura y longitud.
    if len(email) > 254 or len(email.partition("@")[0]) > 64 or EMAIL_PATTERN.fullmatch(email) is None:  # Comprobamos límites y sintaxis completa del identificador electrónico.
        errors["correo"] = "Introduce un correo válido, por ejemplo nombre@empresa.com."  # Facilitamos un ejemplo que el usuario pueda imitar.
    phone: str = cleaned["telefono"]  # Conservamos el formato legible introducido por el usuario.
    if PHONE_PATTERN.fullmatch(phone) is None or not 7 <= len(re.sub(r"\D", "", phone)) <= 15:  # Exigimos entre siete y quince cifras, con prefijo internacional opcional.
        errors["telefono"] = "El teléfono debe contener entre 7 y 15 dígitos; admite +, espacios, guiones y paréntesis."  # Explicamos todas las alternativas aceptadas.
    cleaned["empresa"] = cleaned["empresa"] or "Particular"  # Asignamos el valor requerido para clientes sin organización.
    if len(cleaned["empresa"]) > 120:  # Limitamos la longitud de la organización para mantener datos y tabla manejables.
        errors["empresa"] = "La empresa admite hasta 120 caracteres."  # Asociamos la limitación con el campo visible.
    if len(cleaned["direccion"]) > 500:  # Acotamos el texto libre para evitar entradas excesivas o accidentales.
        errors["direccion"] = "La dirección admite hasta 500 caracteres."  # Informamos el tamaño máximo permitido.
    cleaned["categoria"] = cleaned["categoria"] or "Standard"  # Aplicamos el valor predeterminado cuando falta una selección.
    cleaned["estado"] = cleaned["estado"] or "Activo"  # Garantizamos un estado inicial válido en formularios nuevos.
    if cleaned["categoria"] not in CATEGORIES:  # Verificamos la pertenencia al catálogo antes de llegar al CHECK SQL.
        errors["categoria"] = "Selecciona una categoría válida."  # Evitamos exponer una excepción interna de SQLite.
    if cleaned["estado"] not in STATUSES:  # Aplicamos la misma protección a los estados de cliente.
        errors["estado"] = "Selecciona un estado válido."  # Indicamos que la selección debe corregirse.
    money: str = cleaned["presupuesto_estimado"] or "0"  # Interpretamos un presupuesto vacío como cero.
    try:  # Aislamos la conversión decimal para devolver siempre un mensaje comprensible.
        if MONEY_PATTERN.fullmatch(money) is None:  # Rechazamos valores negativos, infinitos, notación científica y formatos ambiguos.
            raise InvalidOperation  # Reutilizamos la ruta de error decimal para formatos no admitidos.
        amount: Decimal = Decimal(money.replace(",", "."))  # Permitimos coma o punto como separador decimal local.
        cleaned["presupuesto_estimado"] = float(amount)  # Adaptamos el importe validado al tipo REAL del esquema solicitado.
    except InvalidOperation:  # Capturamos exclusivamente problemas del formato de presupuesto.
        errors["presupuesto_estimado"] = "El presupuesto debe ser positivo o cero, con hasta 12 enteros y 2 decimales, sin separadores de miles."  # Describimos los límites aceptados.
    if errors:  # Interrumpimos cualquier escritura cuando exista al menos una regla incumplida.
        raise ValidationError(errors)  # Entregamos al controlador el conjunto completo de errores de formulario.
    return cleaned  # Devolvemos columnas autorizadas con valores ya normalizados.



# Capa integrada desde core.database: código completo sin dependencia del paquete original.

"""Persistencia SQLite transaccional, respaldos consistentes y restauración verificada."""  # Encapsulamos todas las conexiones para mantener independiente la capa visual.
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


# Capa integrada desde core.exporter: código completo sin dependencia del paquete original.

"""Exportaciones locales atómicas en CSV y JSON."""  # Separamos formatos de archivo de las consultas de negocio.
import csv  # Usamos el codificador estándar que respeta comillas y separadores.
import json  # Producimos documentos interoperables con Unicode legible.
import logging  # Registramos fallos de disco sin silenciarlos.
import os  # Sincronizamos y sustituimos archivos de forma atómica.
import tempfile  # Creamos archivos intermedios únicos junto al destino.
from pathlib import Path  # Modelamos rutas sin depender de separadores del sistema operativo.
from typing import Any, TextIO  # Anotamos valores heterogéneos y flujos de texto.

EXPORT_LOGGER: logging.Logger = logging.getLogger(__name__)  # Reutilizamos el archivo de registro configurado por la aplicación.
EXPORT_FIELDS: tuple[str, ...] = ("id_cliente", "codigo_cliente", "nombre", "apellido", "empresa", "correo", "telefono", "direccion", "categoria", "presupuesto_estimado", "estado", "fecha_registro", "ultima_actualizacion")  # Conservamos un orden de columnas estable y completo.

def spreadsheet_safe(value: Any) -> Any:  # Evitamos que una hoja de cálculo ejecute texto exportado como fórmula.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")):  # Identificamos prefijos interpretados como fórmulas por aplicaciones habituales.
        return "'" + value  # Anteponemos un apóstrofe para forzar la interpretación como texto.
    return value  # Mantenemos intactos importes numéricos y textos ordinarios.

def export_records(records: list[dict[str, Any]], destination: Path) -> int:  # Escribimos una instantánea filtrada y devolvemos su número de registros.
    destination = destination.expanduser().resolve()  # Normalizamos la ubicación antes de crear el archivo temporal.
    suffix: str = destination.suffix.lower()  # Elegimos el formato mediante la extensión seleccionada por el usuario.
    if suffix not in (".csv", ".json"):  # Rechazamos destinos ambiguos o extensiones no implementadas.
        raise CRMError("Selecciona un archivo con extensión .csv o .json.")  # Permitimos que el selector vuelva a abrirse con un mensaje concreto.
    temporary: Path | None = None  # Recordamos el archivo intermedio para limpiarlo si la escritura falla.
    try:  # Protegemos creación, escritura y sustitución ante errores de permisos o espacio.
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8-sig" if suffix == ".csv" else "utf-8", newline="", dir=destination.parent, prefix=".nexus_export_", suffix=".tmp", delete=False) as stream:  # Situamos el temporal en el mismo volumen para garantizar una sustitución atómica.
            temporary = Path(stream.name)  # Conservamos la ruta efectiva elegida de forma segura por el sistema.
            if suffix == ".csv":  # Preparamos un archivo UTF-8 con BOM compatible con Excel.
                writer: csv.DictWriter[str] = csv.DictWriter(stream, fieldnames=EXPORT_FIELDS, extrasaction="ignore")  # Usamos cabeceras estables y descartamos columnas ajenas al contrato.
                writer.writeheader()  # Incluimos nombres de columna incluso cuando el filtro está vacío.
                writer.writerows({key: spreadsheet_safe(record.get(key, "")) for key in EXPORT_FIELDS} for record in records)  # Protegemos cada celda de texto frente a ejecución de fórmulas.
            else:  # Conservamos los tipos originales al exportar JSON.
                json.dump(records, stream, ensure_ascii=False, indent=2, allow_nan=False)  # Emitimos JSON estricto sin escapes innecesarios para los acentos.
            stream.flush()  # Transferimos el búfer de Python al sistema operativo antes del reemplazo.
            os.fsync(stream.fileno())  # Solicitamos que el contenido pendiente se persista en el disco.
        os.replace(temporary, destination)  # Publicamos el archivo completo sin exponer una exportación parcialmente escrita.
        temporary = None  # Señalamos que ya no queda un temporal que eliminar.
        return len(records)  # Informamos a la interfaz cuántos clientes fueron exportados.
    except (OSError, ValueError, TypeError, csv.Error) as error:  # Capturamos fallos de disco y de serialización con un único límite de responsabilidad.
        EXPORT_LOGGER.exception("No se pudo exportar el listado de clientes")  # Guardamos el diagnóstico técnico en el registro central de errores.
        raise CRMError("No se pudo guardar la exportación. Revisa los permisos y el espacio disponible.") from error  # Presentamos un mensaje útil sin divulgar datos del cliente.
    finally:  # Limpiamos restos intermedios tanto después de fallos como de retornos anticipados.
        if temporary is not None:  # Evitamos tocar el destino definitivo después de un reemplazo correcto.
            try:  # La limpieza tampoco debe ocultar un fallo original de escritura.
                temporary.unlink(missing_ok=True)  # Eliminamos solamente el temporal creado por esta operación.
            except OSError:  # Conservamos el resultado original si el sistema impide borrar el temporal.
                EXPORT_LOGGER.exception("No se pudo retirar un temporal de exportación")  # Dejamos constancia de la limpieza pendiente.



# Capa integrada desde core.repository: código completo sin dependencia del paquete original.

"""Consultas y escrituras del modelo de clientes sobre SQLite."""  # Concentramos la ejecución SQL y las unidades transaccionales en la capa de datos.
import logging  # Registramos fallos de mantenimiento ajenos a SQLite.
import sqlite3  # Anotamos conexiones y consultamos la versión del motor disponible.
from pathlib import Path  # Exponemos rutas explícitas para exportar y respaldar.
from typing import Any  # Describimos filas con identificadores, importes y texto.
from uuid import uuid4  # Generamos códigos públicos sin depender de datos personales del cliente.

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


# Capa integrada desde core.controller: código completo sin dependencia del paquete original.

"""Casos de uso y validaciones del CRM sin SQL ni componentes gráficos."""  # Mantenemos el controlador como mediador entre formularios y persistencia.
from pathlib import Path  # Expresamos destinos y fuentes como rutas explícitas.
from typing import Any  # Describimos registros que contienen texto, importes e identificadores.

class CRMController:  # Ofrecemos una fachada estable para el trabajador de la interfaz nativa.
    def __init__(self, database: Database) -> None:  # Inyectamos la infraestructura para facilitar pruebas aisladas y reutilización.
        self.database: Database = database  # Conservamos la autoridad responsable de respaldos y restauraciones.
        self.repository: ClientRepository = ClientRepository(database)  # Creamos un modelo de consultas que comparte los mismos bloqueos de conexión.

    def create_client(self, data: dict[str, str]) -> dict[str, Any]:  # Convertimos un formulario en un alta validada y auditada.
        values: dict[str, Any] = validate_client(data)  # Rechazamos entradas inválidas antes de reservar una transacción de escritura.
        return self.repository.create_client(values)  # Dejamos que el modelo confirme cliente e historial de forma atómica.

    def update_client(self, client_id: int, data: dict[str, str]) -> dict[str, Any]:  # Aplicamos a la edición las mismas reglas que al registro inicial.
        values: dict[str, Any] = validate_client(data)  # Normalizamos únicamente los campos editables y verificamos sus límites.
        return self.repository.update_client(client_id, values)  # Delegamos comparación, actualización y auditoría a la capa transaccional.

    def delete_client(self, client_id: int) -> None:  # Ejecutamos el borrado solicitado después de la confirmación visual.
        self.repository.delete_client(client_id)  # Preservamos la auditoría mínima y el CASCADE mediante una única operación de modelo.

    def get_client(self, client_id: int) -> dict[str, Any]:  # Obtenemos un registro vigente para rellenar el formulario de edición.
        return self.repository.get_client(client_id)  # Permitimos que el modelo detecte selecciones que ya no existen.

    def list_clients(self, search: str = "", category: str = "Todas") -> list[dict[str, Any]]:  # Validamos filtros antes de solicitar la instantánea visible en la tabla.
        if category != "Todas" and category not in CATEGORIES:  # Rechazamos categorías ajenas al catálogo compartido.
            raise CRMError("Selecciona una categoría válida para filtrar.")  # Indicamos cómo corregir una selección inválida.
        search = sanitize_text(search)  # Normalizamos espacios introducidos al escribir o pegar términos.
        if len(search) > 200:  # Evitamos términos desproporcionados que no aportan utilidad a la búsqueda de clientes.
            raise CRMError("La búsqueda admite hasta 200 caracteres.")  # Explicamos el tamaño máximo admitido por el buscador.
        return self.repository.list_clients(search, category)  # Dejamos el escape de LIKE y la parametrización exclusivamente en la capa de datos.

    def dashboard(self) -> dict[str, Any]:  # Exponemos métricas y actividad reciente con una estructura estable para la vista.
        return self.repository.dashboard()  # Recuperamos todas las cifras desde una única instantánea de lectura.

    def export_clients(self, destination: Path, search: str = "", category: str = "Todas") -> int:  # Exportamos exactamente los clientes incluidos por los filtros actuales.
        if destination.expanduser().resolve() == self.database.path:  # Impedimos sustituir accidentalmente la base activa por un reporte de texto.
            raise CRMError("Selecciona un destino distinto del archivo de base de datos.")  # Solicitamos una ruta de salida válida antes de escribir.
        return export_records(self.list_clients(search, category), destination)  # Serializamos una instantánea filtrada y devolvemos la cantidad publicada.

    def backup(self, directory: Path) -> Path:  # Ofrecemos respaldos coherentes sin exponer operaciones físicas a la interfaz.
        return self.database.backup(directory)  # Utilizamos la API SQLite que incorpora correctamente las páginas del diario WAL.

    def restore(self, source: Path) -> Path:  # Aplicamos la restauración previamente confirmada por el usuario.
        return self.database.restore(source)  # Delegamos validación, copia preventiva y sustitución atómica a la infraestructura.

    def settings(self) -> dict[str, str]:  # Obtenemos la configuración efectiva para mostrar el estado del almacenamiento.
        return self.repository.settings()  # Mantenemos consultas y medición de archivos fuera de la capa visual y del controlador.


# Capa integrada desde ui.theme: código completo sin dependencia del paquete original.

# Conservamos las anotaciones como referencias para facilitar el desacoplamiento entre widgets.
# Interpretamos marcas UTC de SQLite y las presentamos en la zona horaria del equipo.
from datetime import datetime, timezone
# Importamos tipos para describir propietarios de widgets sin acoplarlos a una ventana concreta.
from typing import Any, Callable
# Importamos la biblioteca nativa elegida para todos los controles de la aplicación.
import customtkinter as ctk
# Definimos el fondo profundo solicitado para el área principal de trabajo.
BG_MAIN: str = "#0F0F12"
# Diferenciamos la navegación persistente con un fondo metálico oscuro.
BG_SIDEBAR: str = "#16161A"
# Elevamos visualmente los paneles sobre el fondo principal sin depender de sombras del sistema.
BG_CARD: str = "#24242E"
# Centralizamos el violeta de las acciones principales para mantener coherencia entre vistas.
ACCENT_PRIMARY: str = "#6C5CE7"
# Oscurecemos el acento durante la interacción para ofrecer respuesta visual inmediata.
ACCENT_HOVER: str = "#5B4BC4"
# Elegimos blanco cálido para el contenido prioritario.
TEXT_PRIMARY: str = "#FFFFF0"
# Reservamos el gris claro para explicaciones y metadatos.
TEXT_SECONDARY: str = "#A0A0B2"
# Identificamos operaciones exitosas y estados activos con verde esmeralda.
COLOR_SUCCESS: str = "#00B894"
# Identificamos eliminaciones y errores mediante rojo de alto contraste.
COLOR_DANGER: str = "#FF7675"
# Identificamos estados pendientes y advertencias mediante ámbar.
COLOR_WARNING: str = "#FDCB6E"
# Separamos superficies contiguas mediante un borde discreto.
BORDER: str = "#34343F"
# Unificamos el fondo de los campos para distinguirlos del panel que los contiene.
BG_INPUT: str = "#1A1A22"
# Ofrecemos un violeta tenue para selecciones persistentes de navegación y tabla.
BG_SELECTED: str = "#30294E"
# Compartimos las categorías válidas para evitar valores diferentes entre formularios y filtros.
CATEGORIES: tuple[str, ...] = ("Standard", "VIP", "Corporativo", "Frecuente")
# Compartimos los tres estados admitidos por el modelo relacional.
STATUSES: tuple[str, ...] = ("Activo", "Inactivo", "En Espera")
# Definimos la tipografía del sistema utilizada por todos los controles.
FONT_FAMILY: str = "Segoe UI"
# Creamos fuentes en el hilo gráfico después de inicializar la ventana raíz.
def font(size: int = 13, bold: bool = False) -> ctk.CTkFont:
    # Devolvemos una fuente escalable para respetar el ajuste de pantalla de Windows.
    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight="bold" if bold else "normal")
# Construimos encabezados consistentes con un identificador discreto y una descripción clara.
def page_header(master: Any, section: str, title: str, description: str) -> ctk.CTkFrame:
    # El encabezado transparente hereda el fondo para no añadir paneles innecesarios.
    header: ctk.CTkFrame = ctk.CTkFrame(master, fg_color="transparent")
    # Alineamos las etiquetas a la izquierda y permitimos que el texto use el ancho disponible.
    header.grid_columnconfigure(0, weight=1)
    # Mostramos la sección en mayúsculas para orientar rápidamente al usuario.
    ctk.CTkLabel(header, text=section.upper(), text_color=ACCENT_PRIMARY, font=font(11, True), anchor="w").grid(row=0, column=0, sticky="w")
    # Mostramos el título con jerarquía tipográfica suficiente sin ocupar demasiado espacio.
    ctk.CTkLabel(header, text=title, text_color=TEXT_PRIMARY, font=font(28, True), anchor="w").grid(row=1, column=0, sticky="w", pady=(4, 5))
    # Explicamos brevemente la finalidad de la pantalla antes de los controles.
    ctk.CTkLabel(header, text=description, text_color=TEXT_SECONDARY, font=font(12), anchor="w").grid(row=2, column=0, sticky="w")
    # Entregamos el contenedor para que cada vista decida dónde ubicarlo.
    return header
# Centralizamos los botones para que todos tengan el mismo tamaño y retroalimentación visual.
def button(master: Any, text: str, command: Callable[[], None], secondary: bool = False, danger: bool = False, width: int = 150) -> ctk.CTkButton:
    # Las acciones destructivas emplean un fondo suave y texto rojo para no competir con la acción principal.
    foreground: str = "#392729" if danger else BG_CARD if secondary else ACCENT_PRIMARY
    # El hover respeta la semántica de cada acción y aumenta su visibilidad.
    hover: str = "#513035" if danger else BORDER if secondary else ACCENT_HOVER
    # Devolvemos un botón con área de interacción amplia y bordes suaves.
    return ctk.CTkButton(master, text=text, command=command, width=width, height=40, corner_radius=9, fg_color=foreground, hover_color=hover, text_color=COLOR_DANGER if danger else TEXT_PRIMARY, font=font(12, True), border_width=1 if secondary else 0, border_color=BORDER)
# Damos formato legible a un presupuesto sin asumir una moneda que el usuario no configuró.
def amount(value: float) -> str:
    # Usamos separadores locales visuales y conservamos siempre dos decimales.
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
# Convertimos fechas persistidas en UTC a una representación local legible para el usuario.
def display_datetime(value: Any) -> str:
    # Una fecha vacía se representa explícitamente sin inventar un momento de registro.
    if not value:
        # El guion comunica ausencia de información sin alterar la estructura de las filas.
        return "—"
    # Protegemos el renderizado ante fechas heredadas que no respeten el formato esperado.
    try:
        # Admitimos el formato SQLite y los formatos ISO con zona horaria explícita.
        timestamp: datetime = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        # SQLite CURRENT_TIMESTAMP entrega UTC sin añadir un sufijo de zona.
        if timestamp.tzinfo is None:
            # Asociamos UTC antes de convertir para evitar interpretar la marca como hora local.
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        # Mostramos día, mes, año y hora según la zona configurada en el equipo.
        return timestamp.astimezone().strftime("%d/%m/%Y %H:%M")
    # Las fechas mal formadas no deben impedir que el usuario consulte el resto de su cartera.
    except (TypeError, ValueError, OverflowError):
        # Indicamos la anomalía con un texto claro en el lugar de la fecha.
        return "Fecha no disponible"


# Capa integrada desde ui.components.dialogs: código completo sin dependencia del paquete original.

# Conservamos las referencias de tipos sin importar la aplicación propietaria de los diálogos.
# Describimos callbacks opcionales para confirmaciones y notificaciones reutilizables.
from typing import Any, Callable, Optional
# Creamos ventanas modales nativas con el mismo tema que la aplicación.
import customtkinter as ctk
# Compartimos colores, fuentes y botones entre los diálogos y sus pantallas de origen.
# Implementamos una ventana modal reutilizable sin ciclos de espera que bloqueen tareas en segundo plano.
class MessageDialog(ctk.CTkToplevel):
    # Recibimos el texto y una acción opcional que se ejecuta solamente después de confirmar.
    def __init__(self, master: Any, title: str, message: str, on_confirm: Optional[Callable[[], None]] = None, danger: bool = False) -> None:
        # Creamos una ventana hija para que el sistema operativo la agrupe con la aplicación.
        super().__init__(master)
        # Guardamos el callback para llamarlo una sola vez al cerrar con confirmación.
        self.on_confirm: Optional[Callable[[], None]] = on_confirm
        # Evitamos ejecutar la acción dos veces por eventos repetidos de teclado o ratón.
        self.resolved: bool = False
        # Recordamos el modal previo para devolverle exclusividad si este aviso aparece sobre una edición.
        self.previous_grab: Any = master.grab_current()
        # Establecemos el título visible y el fondo oscuro del diálogo.
        self.title(title)
        # Aplicamos el fondo principal para un acabado coherente con la ventana raíz.
        self.configure(fg_color=BG_MAIN)
        # Permitimos texto extenso sin que los botones salgan de la ventana.
        self.geometry("520x350")
        # Fijamos un mínimo que conserve el espacio de lectura y las acciones.
        self.minsize(440, 300)
        # Asociamos el diálogo con la ventana raíz correcta incluso desde otro panel.
        self.transient(master.winfo_toplevel())
        # Damos al área del mensaje el espacio vertical disponible.
        self.grid_rowconfigure(1, weight=1)
        # Expandimos el contenido hasta los márgenes horizontales.
        self.grid_columnconfigure(0, weight=1)
        # Mostramos la intención del diálogo antes de los detalles.
        ctk.CTkLabel(self, text=title, text_color=COLOR_DANGER if danger else TEXT_PRIMARY, font=font(20, True), anchor="w").grid(row=0, column=0, sticky="ew", padx=28, pady=(25, 15))
        # Usamos texto desplazable para mostrar también rutas y mensajes largos sin recortes.
        body: ctk.CTkTextbox = ctk.CTkTextbox(self, fg_color=BG_CARD, text_color=TEXT_SECONDARY, font=font(13), corner_radius=10, wrap="word", height=130)
        # Situamos el contenido entre el encabezado y la botonera fija.
        body.grid(row=1, column=0, sticky="nsew", padx=28)
        # Insertamos el mensaje como contenido de lectura y nunca lo ejecutamos.
        body.insert("1.0", message)
        # Impedimos cambios accidentales en el texto informativo.
        body.configure(state="disabled")
        # Agrupamos las acciones en una fila orientada a la derecha.
        actions: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        # Conservamos espacio alrededor de los botones para facilitar su uso.
        actions.grid(row=2, column=0, sticky="e", padx=28, pady=24)
        # Ofrecemos cancelación solamente cuando existe una operación pendiente de confirmar.
        if on_confirm is not None:
            # Cancelar simplemente cierra la ventana sin ejecutar ningún callback.
            button(actions, "Cancelar", self.dismiss, secondary=True, width=115).pack(side="left", padx=(0, 10))
        # La acción principal confirma el trabajo o cierra una notificación informativa.
        self.primary_button: ctk.CTkButton = button(actions, "Confirmar" if on_confirm is not None else "Entendido", self.accept, danger=danger, width=135)
        # Mostramos la acción primaria junto a cancelar o como único botón.
        self.primary_button.pack(side="left")
        # Tratar el cierre del sistema como cancelar evita ejecutar acciones involuntarias.
        self.protocol("WM_DELETE_WINDOW", self.dismiss)
        # Escape cancela el diálogo de forma accesible desde el teclado.
        self.bind("<Escape>", self._escape)
        # Retrasamos el foco hasta que Tk haya materializado la ventana modal.
        self.after(80, self._activate)
    # Activamos el bloqueo modal después de que exista una ventana visible.
    def _activate(self) -> None:
        # Evitamos manipular una ventana que haya sido cerrada inmediatamente.
        if self.winfo_exists():
            # Impedimos interacción con el propietario mientras hay una decisión pendiente.
            self.grab_set()
            # Damos foco al botón para facilitar la lectura con teclado.
            self.primary_button.focus_set()
    # Traducimos Escape al mismo flujo de cancelación que la cruz del sistema.
    def _escape(self, event: Any) -> None:
        # Descartamos el diálogo sin efectos secundarios de negocio.
        self.dismiss()
    # Cerramos una confirmación sin ejecutar su acción.
    def dismiss(self) -> None:
        # Marcamos resuelto antes de destruir para bloquear eventos tardíos.
        self.resolved = True
        # Liberamos el bloqueo modal que mantiene Tk sobre esta ventana.
        self.grab_release()
        # Eliminamos la ventana y sus controles gráficos.
        self.destroy()
        # Un aviso anidado debe devolver el bloqueo al editor que todavía permanece abierto.
        if self.previous_grab is not None and self.previous_grab.winfo_exists():
            # Conservamos la modalidad original al cerrar únicamente el mensaje hijo.
            self.previous_grab.grab_set()
    # Ejecutamos la acción confirmada como máximo una vez.
    def accept(self) -> None:
        # Ignoramos eventos duplicados si el diálogo ya se resolvió.
        if self.resolved:
            # Interrumpimos el flujo antes de repetir la operación.
            return
        # Guardamos el callback antes de destruir el contenedor.
        callback: Optional[Callable[[], None]] = self.on_confirm
        # Cerramos primero para permitir que la acción abra otra ventana si lo necesita.
        self.dismiss()
        # Las notificaciones informativas no necesitan ejecutar ningún trabajo posterior.
        if callback is not None:
            # Invocamos la acción únicamente después de la confirmación explícita.
            callback()
# Abrimos una confirmación crítica sin bloquear el bucle principal de eventos.
def confirm(master: Any, title: str, message: str, on_confirm: Callable[[], None]) -> MessageDialog:
    # Devolvemos la instancia para permitir pruebas y gestión del ciclo de vida.
    return MessageDialog(master, title, message, on_confirm=on_confirm, danger=True)
# Mostramos errores amigables preservando el mismo lenguaje visual de la aplicación.
def show_error(master: Any, message: str, title: str = "No se pudo completar la operación") -> MessageDialog:
    # El usuario puede leer el detalle y cerrar el aviso sin perder los datos del formulario.
    return MessageDialog(master, title, message, danger=True)
# Mostramos información adicional cuando un aviso breve no permite explicar el resultado.
def show_info(master: Any, title: str, message: str) -> MessageDialog:
    # Mantenemos el mensaje modal para resultados que requieren lectura consciente.
    return MessageDialog(master, title, message)


# Capa integrada desde ui.sidebar: código completo sin dependencia del paquete original.

# Posponemos las anotaciones para que no creen dependencias circulares con la aplicación.
# Usamos enlaces parciales para transmitir la página sin capturas tardías de variables.
from functools import partial
# Aceptamos la aplicación mediante su contrato público de navegación.
from typing import Any
# Construimos toda la navegación con controles nativos temáticos.
import customtkinter as ctk
# Reutilizamos los colores y fuentes compartidos entre pantallas.
# Encapsulamos la navegación para conservarla al cambiar las vistas principales.
class Sidebar(ctk.CTkFrame):
    # Recibimos la aplicación propietaria sin introducir conocimiento del controlador de datos.
    def __init__(self, master: Any, app: Any) -> None:
        # Fijamos una barra lateral de 250 píxeles sin esquinas para cubrir el alto de la ventana.
        super().__init__(master, width=250, corner_radius=0, fg_color=BG_SIDEBAR)
        # Conservamos el contrato de navegación y salida de la ventana raíz.
        self.app: Any = app
        # Evitamos que el contenido altere el ancho de navegación establecido.
        self.grid_propagate(False)
        # Permitimos que la columna de botones ocupe todo el ancho interno.
        self.grid_columnconfigure(0, weight=1)
        # Empujamos el estado de conexión y la salida hacia el borde inferior.
        self.grid_rowconfigure(7, weight=1)
        # Dibujamos un isotipo tipográfico independiente de archivos o fuentes externas.
        ctk.CTkLabel(self, text="N", width=38, height=38, corner_radius=11, fg_color=ACCENT_PRIMARY, text_color=TEXT_PRIMARY, font=font(23, True)).grid(row=0, column=0, sticky="w", padx=24, pady=(28, 0))
        # Mostramos la marca principal solicitada con tipografía destacada.
        ctk.CTkLabel(self, text="NEXUS CRM", text_color=TEXT_PRIMARY, font=font(22, True), anchor="w").grid(row=1, column=0, sticky="w", padx=24, pady=(12, 0))
        # Indicamos la versión distribuida bajo la marca.
        ctk.CTkLabel(self, text="v2.4.0  /  ENTERPRISE", text_color=TEXT_SECONDARY, font=font(10), anchor="w").grid(row=2, column=0, sticky="w", padx=24, pady=(2, 23))
        # Separamos visualmente la marca del menú de trabajo.
        ctk.CTkFrame(self, height=1, fg_color=BORDER).grid(row=3, column=0, sticky="ew", padx=24)
        # Nombramos la agrupación de pantallas sin ocupar espacio de navegación.
        ctk.CTkLabel(self, text="ESPACIO DE TRABAJO", text_color=TEXT_SECONDARY, font=font(10, True), anchor="w").grid(row=4, column=0, sticky="w", padx=24, pady=(23, 10))
        # Colocamos los accesos en un contenedor con relleno uniforme.
        navigation: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        # Hacemos que el menú se ajuste al ancho fijo de la barra.
        navigation.grid(row=5, column=0, sticky="ew", padx=14)
        # La columna única extiende cada botón hasta el mismo borde.
        navigation.grid_columnconfigure(0, weight=1)
        # Conservamos referencias para actualizar el estado activo después de cada navegación.
        self.buttons: dict[str, ctk.CTkButton] = {}
        # Declaramos las páginas reconocidas por la aplicación y sus títulos visibles.
        items: tuple[tuple[str, str], ...] = (("dashboard", "▦   Dashboard / Inicio"), ("register", "+   Registrar cliente"), ("manage", "≡   Gestión de clientes"), ("settings", "⚙   Mantenimiento y BD"))
        # Tipamos los valores recorridos antes de crear los controles de navegación.
        index: int
        # Tipamos el identificador interno y el título de cada página.
        item: tuple[str, str]
        # Construimos los botones en el mismo orden que utiliza el flujo habitual de trabajo.
        for index, item in enumerate(items):
            # Guardamos cada control bajo la clave utilizada por la aplicación al navegar.
            self.buttons[item[0]] = ctk.CTkButton(navigation, text=item[1], height=46, anchor="w", font=font(12, True), corner_radius=9, fg_color="transparent", hover_color=BORDER, text_color=TEXT_SECONDARY, command=partial(app.navigate, item[0]))
            # Dejamos separación suficiente para distinguir acciones próximas con el ratón.
            self.buttons[item[0]].grid(row=index, column=0, sticky="ew", pady=4)
        # Colocamos un recordatorio de privacidad en el espacio inferior del menú.
        ctk.CTkLabel(self, text="TU NEGOCIO. TUS DATOS.\nAlmacenamiento local y privado", justify="left", anchor="w", text_color=TEXT_SECONDARY, font=font(10)).grid(row=8, column=0, sticky="w", padx=24, pady=(8, 20))
        # Separamos las acciones generales de la navegación de pantallas.
        ctk.CTkFrame(self, height=1, fg_color=BORDER).grid(row=9, column=0, sticky="ew", padx=24)
        # Mostramos conexión pendiente hasta que la inicialización termine realmente.
        self.connection_label: ctk.CTkLabel = ctk.CTkLabel(self, text="●  DB: conectando…", anchor="w", text_color=COLOR_WARNING, font=font(10))
        # Situamos la conexión por encima de la salida para que permanezca visible.
        self.connection_label.grid(row=10, column=0, sticky="w", padx=24, pady=(16, 8))
        # Delegamos la confirmación de salida a la ventana propietaria.
        ctk.CTkButton(self, text="↪   Salir del sistema", height=36, anchor="w", fg_color="transparent", hover_color=BORDER, text_color=COLOR_DANGER, font=font(12), command=app.request_close).grid(row=11, column=0, sticky="ew", padx=14, pady=(0, 19))
    # Actualizamos únicamente el estilo del menú cuando cambia la pantalla activa.
    def set_active(self, page: str) -> None:
        # Declaramos cada identificador de página antes de recorrer los botones.
        key: str
        # Declaramos el tipo del control que recibe la actualización visual.
        widget: ctk.CTkButton
        # Ajustamos todos los accesos para garantizar una sola selección visible.
        for key, widget in self.buttons.items():
            # Resaltamos la página actual con un violeta tenue y texto blanco cálido.
            widget.configure(fg_color=BG_SELECTED if key == page else "transparent", text_color=TEXT_PRIMARY if key == page else TEXT_SECONDARY)
    # Reflejamos el resultado real de conexión enviado por la aplicación.
    def set_connected(self, connected: bool) -> None:
        # Usamos texto explícito además del color para no depender de percepción cromática.
        self.connection_label.configure(text="●  DB: Connected (WAL Mode)" if connected else "●  DB: sin conexión", text_color=COLOR_SUCCESS if connected else COLOR_DANGER)
    # Cerramos o abrimos todos los destinos mientras la ventana valida o reemplaza la cartera.
    def set_navigation_enabled(self, enabled: bool) -> None:
        # Declaramos cada botón de pantalla sometido a la barrera global de la aplicación.
        widget: ctk.CTkButton
        # Conservamos disponible la salida general mientras impedimos acceder a registros incompatibles.
        for widget in self.buttons.values():
            # El estado deshabilitado también impide eventos de clic durante la restauración.
            widget.configure(state="normal" if enabled else "disabled")


# Capa integrada desde ui.views.dashboard_view: código completo sin dependencia del paquete original.

# Posponemos las anotaciones para evitar importar la aplicación propietaria desde las vistas.
# Creamos callbacks de navegación que conservan una página fija.
from functools import partial
# Permitimos que las métricas combinen números, categorías y actividades.
from typing import Any
# Dibujamos tarjetas y gráficos sencillos con controles nativos escalables.
import customtkinter as ctk
# Mostramos fallos reales de consulta mediante el mismo modal que el resto del sistema.
# Reutilizamos tokens visuales y formato de importes en todas las métricas.
# Representamos indicadores sin incorporar lógica de consultas en la capa visual.
class DashboardView(ctk.CTkFrame):
    # Creamos un tablero que permanece utilizable en el tamaño mínimo de ventana.
    def __init__(self, master: ctk.CTkFrame, app: Any) -> None:
        # El marco exterior conserva el fondo principal sin esquinas añadidas.
        super().__init__(master, fg_color=BG_MAIN, corner_radius=0)
        # Conservamos el contrato de la aplicación para navegar y pedir datos.
        self.app: Any = app
        # Identificamos la consulta más reciente para descartar respuestas atrasadas.
        self.request_version: int = 0
        # Registramos el número actual de columnas para evitar redistribuciones innecesarias.
        self.card_columns: int = 0
        # El contenido desplazable utiliza todo el ancho del contenedor.
        self.grid_columnconfigure(0, weight=1)
        # La región de trabajo se expande al maximizar la ventana.
        self.grid_rowconfigure(0, weight=1)
        # Habilitamos desplazamiento vertical para conservar todo el tablero a 1024 por 600.
        scroll: ctk.CTkScrollableFrame = ctk.CTkScrollableFrame(self, fg_color=BG_MAIN, corner_radius=0, scrollbar_button_color=BORDER)
        # El área desplazable cubre la vista completa.
        scroll.grid(row=0, column=0, sticky="nsew")
        # Permitimos que las secciones del tablero crezcan juntas.
        scroll.grid_columnconfigure(0, weight=1)
        # Introducimos el estado de la cartera antes de las cifras.
        page_header(scroll, "VISTA GENERAL", "Tu negocio, en perspectiva", "Cada relación cuenta. Aquí tienes el pulso de tu cartera.").grid(row=0, column=0, sticky="ew", padx=24, pady=(24, 20))
        # Agrupamos el indicador de privacidad y la acción de alta en una franja breve.
        welcome: ctk.CTkFrame = ctk.CTkFrame(scroll, fg_color="transparent")
        # Situamos la franja entre el encabezado y las tarjetas.
        welcome.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 20))
        # El texto explicativo toma el espacio libre entre el borde y la acción.
        welcome.grid_columnconfigure(0, weight=1)
        # Indicamos que el tablero muestra información persistida en el propio equipo.
        self.overview_label: ctk.CTkLabel = ctk.CTkLabel(welcome, text="●  Datos locales · información actualizada al abrir", text_color=COLOR_SUCCESS, font=font(11), anchor="w")
        # Alineamos el indicador con el resto del contenido.
        self.overview_label.grid(row=0, column=0, sticky="w")
        # Facilitamos el paso de revisar métricas a registrar una nueva relación.
        button(welcome, "+  Nuevo cliente", partial(app.navigate, "register"), width=150).grid(row=0, column=1)
        # Creamos un contenedor que adaptará sus columnas al ancho real disponible.
        self.metrics_frame: ctk.CTkFrame = ctk.CTkFrame(scroll, fg_color="transparent")
        # Las tarjetas se expanden sin imponer un ancho mínimo artificial.
        self.metrics_frame.grid(row=2, column=0, sticky="ew", padx=19, pady=(0, 18))
        # Conservamos cada tarjeta para reubicarla sin reconstruir controles.
        self.cards: list[ctk.CTkFrame] = []
        # Conservamos etiquetas numéricas separadas de sus descripciones.
        self.values: dict[str, ctk.CTkLabel] = {}
        # Conservamos subtítulos para mostrar desglose de estados y presupuesto.
        self.notes: dict[str, ctk.CTkLabel] = {}
        # Definimos las métricas pedidas y un acento visual semántico para cada una.
        specs: tuple[tuple[str, str, str, str], ...] = (("total", "CLIENTES TOTALES", "Tu cartera completa", ACCENT_PRIMARY), ("active", "CLIENTES ACTIVOS", "0 inactivos · 0 en espera", COLOR_SUCCESS), ("premium_budget", "PRESUPUESTO PREMIUM", "VIP + Corporativo", COLOR_WARNING), ("recent_count", "NUEVAS CONEXIONES", "En los últimos 30 días", "#74B9FF"))
        # Declaramos cada especificación antes de construir la tarjeta correspondiente.
        spec: tuple[str, str, str, str]
        # Creamos una tarjeta completa por cada indicador.
        for spec in specs:
            # El panel elevado usa el mismo radio que los formularios.
            card: ctk.CTkFrame = ctk.CTkFrame(self.metrics_frame, fg_color=BG_CARD, corner_radius=13, height=140)
            # El ancho se establece mediante grid y el alto mantiene las tarjetas uniformes.
            card.grid_propagate(False)
            # Permitimos que textos y cifras se adapten al espacio de la tarjeta.
            card.grid_columnconfigure(0, weight=1)
            # Una línea de color identifica la naturaleza del indicador sin recargar el diseño.
            ctk.CTkFrame(card, height=3, fg_color=spec[3], corner_radius=1).grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 10))
            # Mostramos un título breve en mayúsculas para mejorar la lectura por exploración.
            ctk.CTkLabel(card, text=spec[1], text_color=TEXT_SECONDARY, font=font(10, True), anchor="w").grid(row=1, column=0, sticky="w", padx=18)
            # Inicializamos la cifra con un indicador de carga que nunca aparenta ser un dato real.
            self.values[spec[0]] = ctk.CTkLabel(card, text="—", text_color=TEXT_PRIMARY, font=font(27 if spec[0] != "premium_budget" else 22, True), anchor="w")
            # Destacamos la cifra principal con espacio suficiente sobre su explicación.
            self.values[spec[0]].grid(row=2, column=0, sticky="w", padx=18, pady=(2, 0))
            # Añadimos contexto para interpretar correctamente el valor.
            self.notes[spec[0]] = ctk.CTkLabel(card, text=spec[2], text_color=TEXT_SECONDARY, font=font(10), anchor="w")
            # Situamos la explicación bajo el valor y mantenemos un margen inferior estable.
            self.notes[spec[0]].grid(row=3, column=0, sticky="w", padx=18, pady=(0, 12))
            # Registramos la tarjeta para el ajuste automático de columnas.
            self.cards.append(card)
        # Escuchamos cambios reales de tamaño para mostrar cuatro o dos tarjetas por fila.
        self.metrics_frame.bind("<Configure>", self._layout_cards)
        # Construimos dos paneles inferiores con proporción favorable al historial.
        lower: ctk.CTkFrame = ctk.CTkFrame(scroll, fg_color="transparent")
        # Extendemos la sección inferior bajo las métricas.
        lower.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 24))
        # El historial recibe mayor proporción del ancho que la distribución por categoría.
        lower.grid_columnconfigure(0, weight=3, uniform="lower")
        # La distribución conserva un ancho suficiente para sus nombres completos.
        lower.grid_columnconfigure(1, weight=2, uniform="lower")
        # Creamos el panel de las cinco actividades más recientes.
        activity_panel: ctk.CTkFrame = ctk.CTkFrame(lower, fg_color=BG_CARD, corner_radius=13)
        # Alineamos el panel de actividad con su panel vecino.
        activity_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        # Permitimos que las filas de actividad ocupen todo su panel.
        activity_panel.grid_columnconfigure(0, weight=1)
        # Mostramos el título de la sección de auditoría.
        ctk.CTkLabel(activity_panel, text="Actividad reciente", text_color=TEXT_PRIMARY, font=font(16, True), anchor="w").grid(row=0, column=0, sticky="w", padx=20, pady=(19, 0))
        # Aclaramos el alcance del historial mostrado.
        ctk.CTkLabel(activity_panel, text="Los últimos 5 movimientos · hora local", text_color=TEXT_SECONDARY, font=font(11), anchor="w").grid(row=1, column=0, sticky="w", padx=20, pady=(2, 12))
        # Conservamos un contenedor reemplazable para actualizar las acciones recientes.
        self.activity_body: ctk.CTkFrame = ctk.CTkFrame(activity_panel, fg_color="transparent", height=245)
        # Extendemos el cuerpo de actividad con márgenes internos uniformes.
        self.activity_body.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 20))
        # Hacemos que los mensajes individuales ocupen todo el ancho disponible.
        self.activity_body.grid_columnconfigure(0, weight=1)
        # Creamos el panel visual de distribución de la cartera.
        categories_panel: ctk.CTkFrame = ctk.CTkFrame(lower, fg_color=BG_CARD, corner_radius=13)
        # Ubicamos la distribución a la derecha del historial.
        categories_panel.grid(row=0, column=1, sticky="nsew")
        # Las barras de categoría crecen con el ancho de su panel.
        categories_panel.grid_columnconfigure(0, weight=1)
        # Titulamos el gráfico para indicar qué cuentan sus barras.
        ctk.CTkLabel(categories_panel, text="Tu cartera", text_color=TEXT_PRIMARY, font=font(16, True), anchor="w").grid(row=0, column=0, sticky="w", padx=20, pady=(19, 0))
        # Aclaramos que el gráfico distribuye clientes por categoría.
        ctk.CTkLabel(categories_panel, text="Distribución por categoría", text_color=TEXT_SECONDARY, font=font(11), anchor="w").grid(row=1, column=0, sticky="w", padx=20, pady=(2, 12))
        # Conservamos barras y etiquetas para modificar datos sin reconstruir el gráfico.
        self.category_widgets: dict[str, tuple[ctk.CTkLabel, ctk.CTkProgressBar]] = {}
        # Declaramos el índice que determina la posición vertical de cada categoría.
        index: int
        # Declaramos el nombre de categoría procedente de la configuración compartida.
        category: str
        # Construimos cuatro barras de distribución siempre presentes, incluso con la base vacía.
        for index, category in enumerate(CATEGORIES):
            # Mostramos el nombre y el recuento en una sola línea legible.
            label: ctk.CTkLabel = ctk.CTkLabel(categories_panel, text=f"{category}   0", text_color=TEXT_PRIMARY, font=font(12), anchor="w")
            # Espaciamos las etiquetas para agrupar cada una con su barra.
            label.grid(row=index * 2 + 2, column=0, sticky="ew", padx=20, pady=(10, 2))
            # La barra horizontal expresa una proporción sin depender de una biblioteca de gráficos.
            bar: ctk.CTkProgressBar = ctk.CTkProgressBar(categories_panel, height=5, fg_color=BORDER, progress_color=ACCENT_PRIMARY if index % 2 == 0 else COLOR_SUCCESS)
            # Extendemos cada barra a todo el ancho útil del panel.
            bar.grid(row=index * 2 + 3, column=0, sticky="ew", padx=20, pady=(0, 10))
            # Una base todavía no consultada comienza sin relleno.
            bar.set(0)
            # Registramos ambos widgets para futuras actualizaciones de datos.
            self.category_widgets[category] = (label, bar)
        # Mostramos un mensaje temporal hasta completar la primera lectura real.
        self._render_activity([])
    # Adaptamos las tarjetas al ancho de pantalla sin comprimir números o títulos.
    def _layout_cards(self, event: Any) -> None:
        # Las ventanas estrechas utilizan dos filas para mantener legibilidad.
        columns: int = 4 if event.width >= 830 else 2
        # Evitamos recalcular la cuadrícula si no cambia la distribución necesaria.
        if columns == self.card_columns:
            # Ajustamos cifras largas cuando cambia el ancho aunque se conserve el número de columnas.
            self._fit_metric_values()
            # Terminamos sin provocar nuevos eventos de geometría innecesarios.
            return
        # Guardamos el número de columnas para posteriores cambios de tamaño.
        self.card_columns = columns
        # Declaramos el índice de columna que configuramos.
        index: int
        # Reiniciamos pesos para que las columnas de una distribución anterior no consuman espacio.
        for index in range(4):
            # Sólo las columnas utilizadas reciben peso flexible.
            self.metrics_frame.grid_columnconfigure(index, weight=1 if index < columns else 0, uniform="metrics" if index < columns else "")
        # Declaramos la tarjeta que vamos a recolocar.
        card: ctk.CTkFrame
        # Recolocamos widgets existentes conservando sus datos y propiedades.
        for index, card in enumerate(self.cards):
            # Calculamos fila y columna a partir de la distribución actual.
            card.grid(row=index // columns, column=index % columns, sticky="ew", padx=5, pady=5)
        # Ajustamos también la tipografía al pasar entre distribuciones de dos y cuatro columnas.
        self._fit_metric_values()
    # Reducimos sólo las cifras que exceden el ancho útil para preservar importes completos sin recorte.
    def _fit_metric_values(self) -> None:
        # Calculamos el espacio interior considerando separación entre tarjetas y sus márgenes.
        available: int = max(100, self.metrics_frame.winfo_width() // max(1, self.card_columns) - 46)
        # Declaramos la clave de la métrica que vamos a medir.
        key: str
        # Declaramos la etiqueta numérica que puede necesitar una fuente menor.
        label: ctk.CTkLabel
        # Medimos todas las cifras para admitir también carteras con grandes recuentos.
        for key, label in self.values.items():
            # Partimos del tamaño previsto por la jerarquía visual de la tarjeta.
            size: int = 22 if key == "premium_budget" else 27
            # Creamos una fuente escalable cuya medición corresponde al texto realmente mostrado.
            candidate: ctk.CTkFont = font(size, True)
            # Leemos el texto ya formateado con separadores locales y decimales completos.
            value: str = str(label.cget("text"))
            # Reducimos el tamaño hasta que el contenido quepa sin alterar su precisión.
            while size > 11 and candidate.measure(value) > available:
                # Reducimos gradualmente para mantener la cifra tan legible como permita el espacio.
                size -= 1
                # Actualizamos la fuente antes de volver a medir el texto.
                candidate.configure(size=size)
            # Aplicamos la fuente ajustada sin abreviar el presupuesto ni ocultar decimales.
            label.configure(font=candidate)
    # Solicitamos métricas actualizadas al abrir la pantalla o después de restaurar un respaldo.
    def refresh(self) -> None:
        # Incrementamos el identificador para invalidar consultas anteriores todavía pendientes.
        self.request_version += 1
        # Conservamos una copia del identificador asociado a esta solicitud concreta.
        version: int = self.request_version
        # Informamos de la lectura sin ocultar datos previos mientras se actualizan.
        self.overview_label.configure(text="●  Actualizando información…", text_color=TEXT_SECONDARY)
        # Ejecutamos la agregación fuera del hilo de interfaz y recibimos el resultado en Tk.
        self.app.run_task(self.app.controller.dashboard, partial(self._render, version), partial(self._failed, version))
    # Aplicamos únicamente el resultado de la solicitud más reciente.
    def _render(self, version: int, data: dict[str, Any]) -> None:
        # Rechazamos respuestas antiguas cuando una actualización más nueva ya fue pedida.
        if version != self.request_version:
            # Evitamos que el tablero retroceda a un estado anterior de los datos.
            return
        # Declaramos cada clave de indicador almacenada en los widgets.
        key: str
        # Declaramos la etiqueta numérica que recibe el valor actualizado.
        label: ctk.CTkLabel
        # Actualizamos todas las cifras con datos procedentes del controlador.
        for key, label in self.values.items():
            # Los presupuestos requieren decimales y los recuentos necesitan enteros legibles.
            label.configure(text=amount(float(data.get(key, 0))) if key == "premium_budget" else f"{int(data.get(key, 0)):,}".replace(",", "."))
        # Añadimos el desglose complementario al indicador de clientes activos.
        self.notes["active"].configure(text=f"{data.get('inactive', 0)} inactivos · {data.get('waiting', 0)} en espera")
        # Verificamos que las cifras recién recibidas quepan completas en sus tarjetas.
        self._fit_metric_values()
        # Actualizamos las cinco acciones más recientes usando datos de auditoría.
        self._render_activity(data.get("activities", []))
        # Evitamos dividir por cero cuando todavía no se registraron clientes.
        total: int = max(1, int(data.get("total", 0)))
        # Leemos el recuento por categoría preparado por el controlador.
        categories: dict[str, int] = data.get("categories", {})
        # Declaramos la categoría que representa cada conjunto de widgets.
        category: str
        # Declaramos la pareja de etiqueta y barra que vamos a actualizar.
        widgets: tuple[ctk.CTkLabel, ctk.CTkProgressBar]
        # Actualizamos todas las categorías para reflejar también valores que volvieron a cero.
        for category, widgets in self.category_widgets.items():
            # Mostramos recuento exacto junto al nombre de categoría.
            widgets[0].configure(text=f"{category}   {categories.get(category, 0)}")
            # Rellenamos la barra proporcionalmente al tamaño total de la cartera.
            widgets[1].set(categories.get(category, 0) / total)
        # Confirmamos visualmente que la información ya corresponde a una lectura completada.
        self.overview_label.configure(text="●  Datos locales · información actualizada", text_color=COLOR_SUCCESS)
    # Reconstruimos solamente las cinco filas breves de auditoría que cambian al refrescar.
    def _render_activity(self, activities: list[dict[str, Any]]) -> None:
        # Declaramos los controles anteriores antes de retirarlos del contenedor.
        child: Any
        # Eliminamos filas previas para evitar duplicar eventos visuales después de refrescar.
        for child in self.activity_body.winfo_children():
            # Destruimos únicamente controles de actividad y conservamos el panel exterior.
            child.destroy()
        # Una base vacía recibe una explicación útil y una invitación a comenzar.
        if not activities:
            # Mostramos una bienvenida sin fabricar registros de auditoría inexistentes.
            ctk.CTkLabel(self.activity_body, text="Tu historia comienza aquí", font=font(16, True), text_color=TEXT_PRIMARY, anchor="w").grid(row=0, column=0, sticky="w", pady=(42, 8))
            # Indicamos qué acción hará aparecer contenido real en este panel.
            ctk.CTkLabel(self.activity_body, text="Registra tu primer cliente y sus movimientos\naparecerán en este espacio.", justify="left", font=font(12), text_color=TEXT_SECONDARY, anchor="w").grid(row=1, column=0, sticky="w", pady=(0, 44))
            # Terminamos porque no existen actividades que representar.
            return
        # Declaramos el número de fila que corresponde a cada actividad.
        index: int
        # Declaramos el registro heterogéneo procedente del historial.
        activity: dict[str, Any]
        # Respetamos el límite de cinco movimientos solicitado para el tablero.
        for index, activity in enumerate(activities[:5]):
            # Creamos una fila visual independiente para separar acciones consecutivas.
            row: ctk.CTkFrame = ctk.CTkFrame(self.activity_body, fg_color="transparent")
            # Extendemos la fila y mantenemos una separación vertical discreta.
            row.grid(row=index, column=0, sticky="ew", pady=(0, 8))
            # El texto descriptivo dispone del ancho completo de su fila.
            row.grid_columnconfigure(0, weight=1)
            # Traducimos el tipo de auditoría a una etiqueta amigable y predecible.
            action: str = {"CREACION": "Nuevo cliente", "ACTUALIZACION": "Datos actualizados", "ELIMINACION": "Cliente eliminado"}.get(str(activity.get("tipo_accion", "")), "Movimiento")
            # Mostramos acción y fecha en una línea con jerarquía superior.
            ctk.CTkLabel(row, text=f"{action}  ·  {display_datetime(activity.get('fecha', ''))}", text_color=TEXT_PRIMARY, font=font(11, True), anchor="w").grid(row=0, column=0, sticky="w")
            # Limitamos el ancho del detalle para que nunca ensanche el panel por texto largo.
            ctk.CTkLabel(row, text=str(activity.get("descripcion", "")), text_color=TEXT_SECONDARY, font=font(11), anchor="w", justify="left", wraplength=320).grid(row=1, column=0, sticky="w")
    # Informamos un fallo de consulta sin presentar cifras incompletas como actualizadas.
    def _failed(self, version: int, error: Exception) -> None:
        # Ignoramos fallos de solicitudes superadas por una actualización posterior.
        if version == self.request_version:
            # Indicamos que los valores previos pueden requerir una nueva lectura.
            self.overview_label.configure(text="●  No se pudo actualizar el panel", text_color=COLOR_WARNING)
            # Mostramos la explicación concreta del controlador de datos.
            self.app.handle_error(error)


# Capa integrada desde ui.components.client_form: código completo sin dependencia del paquete original.

# Conservamos anotaciones de tipos sin crear dependencias circulares con las vistas.
# Tipamos datos mixtos provenientes de SQLite y propietarios gráficos reutilizables.
from typing import Any
# Construimos el formulario con desplazamiento nativo para pantallas pequeñas.
import customtkinter as ctk
# Compartimos las categorías, estados y tokens de diseño del sistema.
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


# Capa integrada desde ui.views.register_view: código completo sin dependencia del paquete original.

# Posponemos referencias de tipos para conservar dependencias simples entre módulos.
# Los enlaces parciales transportan copias de datos al trabajador sin acceder a Tk desde otro hilo.
from functools import partial
# Permitimos el contrato público de la aplicación y registros heterogéneos del controlador.
from typing import Any
# Construimos una vista nativa que se integra en el contenedor principal.
import customtkinter as ctk
# Reutilizamos el formulario completo para mantener consistencia con la edición.
# Mostramos fallos de validación o almacenamiento mediante un modal amigable.
# Compartimos estructura visual y acciones con las demás pantallas.
# Encapsulamos el flujo de alta sin incluir SQL ni validaciones duplicadas en la vista.
class RegisterView(ctk.CTkFrame):
    # Recibimos el contenedor gráfico y el contrato de tareas asíncronas de la aplicación.
    def __init__(self, master: ctk.CTkFrame, app: Any) -> None:
        # El área de trabajo hereda el fondo principal y ocupa el espacio disponible.
        super().__init__(master, fg_color=BG_MAIN, corner_radius=0)
        # Guardamos acceso al controlador y los servicios de notificación.
        self.app: Any = app
        # Bloqueamos solicitudes duplicadas hasta recibir un resultado definitivo.
        self.saving: bool = False
        # Permitimos que el formulario crezca horizontalmente.
        self.grid_columnconfigure(0, weight=1)
        # Reservamos el espacio vertical flexible para los campos desplazables.
        self.grid_rowconfigure(1, weight=1)
        # Explicamos el propósito de la pantalla antes de mostrar las entradas.
        page_header(self, "RELACIONES / NUEVO CLIENTE", "Una nueva conexión", "Organiza sus datos desde el primer contacto.").grid(row=0, column=0, sticky="ew", padx=30, pady=(28, 22))
        # Creamos el componente reutilizable con todos los campos solicitados.
        self.form: ClientForm = ClientForm(self)
        # El formulario utiliza la altura restante y mantiene sus campos accesibles por scroll.
        self.form.grid(row=1, column=0, sticky="nsew", padx=30)
        # Separamos las acciones del área desplazable para mantenerlas siempre accesibles.
        actions: ctk.CTkFrame = ctk.CTkFrame(self, fg_color="transparent")
        # Situamos la botonera al pie con márgenes homogéneos.
        actions.grid(row=2, column=0, sticky="ew", padx=30, pady=22)
        # El mensaje de estado ocupa el espacio entre los bordes y las acciones.
        actions.grid_columnconfigure(0, weight=1)
        # Explicamos la política de almacenamiento sin añadir fricción al registro.
        self.status_label: ctk.CTkLabel = ctk.CTkLabel(actions, text="Tus datos se guardan en este equipo.", text_color=TEXT_SECONDARY, font=font(11), anchor="w")
        # Permitimos que el texto acompañe las acciones sin desplazarlas.
        self.status_label.grid(row=0, column=0, sticky="w")
        # Ofrecemos una limpieza explícita sin realizar ninguna operación sobre la base de datos.
        self.clear_button: ctk.CTkButton = button(actions, "Limpiar formulario", self.clear, secondary=True, width=145)
        # Colocamos la limpieza antes de guardar para destacar la acción final a la derecha.
        self.clear_button.grid(row=0, column=1, padx=(10, 10))
        # Guardar inicia validación y persistencia a través del controlador.
        self.save_button: ctk.CTkButton = button(actions, "Guardar cliente", self.save, width=160)
        # Mantenemos el botón principal visible incluso cuando el formulario se desplaza.
        self.save_button.grid(row=0, column=2)
    # Al volver a esta pantalla conservamos borradores que todavía no se guardaron.
    def refresh(self) -> None:
        # Restauramos el mensaje neutro si no existe una operación en curso.
        if not self.saving:
            # Evitamos borrar campos para permitir navegar y volver durante una captura.
            self.status_label.configure(text="Tus datos se guardan en este equipo.", text_color=TEXT_SECONDARY)
    # Limpiamos el borrador solamente mediante una acción explícita del usuario.
    def clear(self) -> None:
        # Impedimos que una limpieza coincida con un guardado todavía pendiente.
        if not self.saving:
            # Restablecemos todos los campos y devolvemos el foco al nombre.
            self.form.reset()
    # Iniciamos un alta con una instantánea de los datos capturados en el hilo gráfico.
    def save(self) -> None:
        # Ignoramos clics repetidos hasta completar la solicitud anterior.
        if self.saving:
            # Salimos antes de duplicar una operación de creación.
            return
        # Copiamos los datos antes de entregar el trabajo al ejecutor de la aplicación.
        data: dict[str, str] = self.form.form_data()
        # Reflejamos visualmente que el guardado ha comenzado.
        self._set_saving(True)
        # La aplicación ejecuta validación y base de datos fuera del hilo gráfico.
        self.app.run_task(partial(self.app.controller.create_client, data), self._saved, self._failed)
    # Aplicamos un bloqueo consistente durante la operación para evitar carreras de edición.
    def _set_saving(self, saving: bool) -> None:
        # Conservamos el estado para proteger también los eventos programáticos.
        self.saving = saving
        # Bloqueamos los campos mientras su copia está siendo procesada.
        self.form.set_enabled(not saving)
        # El botón explica por qué no admite otro clic temporalmente.
        self.save_button.configure(state="disabled" if saving else "normal", text="Guardando…" if saving else "Guardar cliente")
        # Evitamos limpiar el formulario antes de saber si los datos se guardaron.
        self.clear_button.configure(state="disabled" if saving else "normal")
    # Actualizamos el formulario cuando el controlador confirma la inserción completa.
    def _saved(self, client: dict[str, Any]) -> None:
        # Rehabilitamos los campos antes de intentar restablecer su contenido.
        self._set_saving(False)
        # Preparamos el formulario para capturar un nuevo cliente.
        self.form.reset()
        # Identificamos el registro creado para dar certeza sobre el resultado.
        self.status_label.configure(text=f"Guardado · {client['codigo_cliente']}", text_color=COLOR_SUCCESS)
        # Delegamos la notificación animada de éxito a la ventana raíz.
        self.app.notify(f"Cliente {client['nombre']} registrado correctamente.")
    # Conservamos los datos introducidos cuando ocurre un error de validación o persistencia.
    def _failed(self, error: Exception) -> None:
        # Permitimos corregir y volver a intentar después de recibir el fallo.
        self._set_saving(False)
        # Mostramos la explicación del controlador sin perder el borrador de trabajo.
        self.app.handle_error(error)


# Capa integrada desde ui.components.custom_table: código completo sin dependencia del paquete original.

# Conservamos anotaciones de tipos sin acoplar la tabla a sus vistas consumidoras.
# Importamos las estructuras necesarias para filas heterogéneas y acciones sobre la selección.
from typing import Any, Callable, Optional
# Usamos los controles de tabla y desplazamiento incluidos con Python.
from tkinter import ttk
# Integramos la tabla nativa dentro de un panel CustomTkinter.
import customtkinter as ctk
# Aplicamos los mismos colores y tipografía que en el resto de la aplicación.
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


# Capa integrada desde ui.views.manage_view: código completo sin dependencia del paquete original.

# Posponemos referencias de tipos para que las vistas no necesiten importar la ventana raíz.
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
# Delegamos representación y selección de registros a una tabla especializada.
# Requerimos confirmación explícita antes de eliminar información persistida.
# Compartimos paleta, categorías y componentes visuales de alto nivel.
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


# Capa integrada desde ui.views.settings_view: código completo sin dependencia del paquete original.

# Posponemos referencias de tipos para mantener la presentación separada de la aplicación propietaria.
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
# Compartimos tokens de diseño y constructores para que las acciones sean consistentes.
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


# Capa integrada desde app: código completo sin dependencia del paquete original.

# Habilitamos anotaciones diferidas para separar los tipos de la construcción de ventanas.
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
