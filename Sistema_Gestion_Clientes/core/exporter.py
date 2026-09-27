"""Exportaciones locales atómicas en CSV y JSON."""  # Separamos formatos de archivo de las consultas de negocio.
from __future__ import annotations  # Posponemos la resolución de anotaciones para simplificar dependencias.
import csv  # Usamos el codificador estándar que respeta comillas y separadores.
import json  # Producimos documentos interoperables con Unicode legible.
import logging  # Registramos fallos de disco sin silenciarlos.
import os  # Sincronizamos y sustituimos archivos de forma atómica.
import tempfile  # Creamos archivos intermedios únicos junto al destino.
from pathlib import Path  # Modelamos rutas sin depender de separadores del sistema operativo.
from typing import Any, TextIO  # Anotamos valores heterogéneos y flujos de texto.
from core.errors import CRMError  # Convertimos problemas técnicos en avisos aptos para la interfaz.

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

