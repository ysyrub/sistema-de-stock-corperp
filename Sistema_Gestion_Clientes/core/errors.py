"""Errores de negocio seguros para presentar en la interfaz."""  # Centralizamos mensajes de usuario sin acoplarlos a ventanas.
from __future__ import annotations  # Posponemos la evaluación de tipos para mantener importaciones sencillas.

class CRMError(Exception):  # Definimos el contrato de fallos recuperables que la interfaz puede mostrar.
    """Fallo controlado con un mensaje comprensible para el usuario."""  # Documentamos que el texto no contiene SQL ni datos internos.

class ValidationError(CRMError):  # Diferenciamos los campos inválidos de los errores de infraestructura.
    def __init__(self, errors: dict[str, str]) -> None:  # Recibimos mensajes por campo para permitir resaltado en formularios.
        self.errors: dict[str, str] = errors  # Conservamos los mensajes originales para consumidores que necesiten cada campo.
        super().__init__("\n".join(errors.values()))  # Ofrecemos también un resumen legible para un modal convencional.
