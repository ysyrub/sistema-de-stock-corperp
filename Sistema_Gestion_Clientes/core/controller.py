"""Casos de uso y validaciones del CRM sin SQL ni componentes gráficos."""  # Mantenemos el controlador como mediador entre formularios y persistencia.
from __future__ import annotations  # Posponemos la evaluación de tipos para facilitar importaciones independientes.
from pathlib import Path  # Expresamos destinos y fuentes como rutas explícitas.
from typing import Any  # Describimos registros que contienen texto, importes e identificadores.
from core.database import Database  # Recibimos la infraestructura que administra conexiones y copias de seguridad.
from core.errors import CRMError  # Comunicamos fallos de negocio mediante mensajes aptos para la interfaz.
from core.exporter import export_records  # Delegamos la serialización segura de instantáneas en un módulo especializado.
from core.repository import ClientRepository  # Encargamos todas las consultas SQL al modelo de persistencia.
from core.validators import CATEGORIES, sanitize_text, validate_client  # Centralizamos las reglas de formularios y filtros en una única capa de validación.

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
