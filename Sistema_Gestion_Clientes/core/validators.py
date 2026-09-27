"""Validación y normalización de formularios sin dependencias gráficas."""  # Situamos las reglas compartidas en un módulo comprobable aisladamente.
from __future__ import annotations  # Permitimos referencias de tipos sin resolverlas durante cada importación.
import re  # Utilizamos expresiones regulares para validar formatos completos.
import unicodedata  # Normalizamos texto Unicode y reconocemos caracteres de control.
from decimal import Decimal, InvalidOperation  # Interpretamos importes sin errores binarios durante su validación.
from typing import Any  # Describimos registros que combinan texto, números e identificadores.
from core.errors import ValidationError  # Comunicamos problemas del formulario mediante una excepción pública.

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

