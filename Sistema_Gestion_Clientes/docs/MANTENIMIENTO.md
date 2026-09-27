# Mantenimiento · Cómo ampliar Nexus CRM

La edición modular es la fuente de mantenimiento. `main.py` es una versión generada de esas mismas capas; se vuelve a crear después de cambiar los módulos. Esta guía usa como ejemplo un campo opcional llamado **Ciudad**, con clave interna `ciudad`, para mostrar todo el recorrido que debe seguir un dato nuevo.

## Antes de cambiar el modelo

1. Genere un respaldo desde la aplicación y conserve una copia fuera de la carpeta de trabajo.
2. Trabaje con una copia de pruebas y una carpeta de datos aislada mediante `NEXUS_DATA_DIR`.
3. Defina qué significa el campo, si es obligatorio, su longitud, su valor inicial y si debe aparecer en búsqueda, tabla y exportación.
4. Decida cómo se completará en los clientes existentes. Para Ciudad opcional, el valor inicial será una cadena vacía.
5. Defina la compatibilidad de los respaldos antiguos antes de publicar la versión nueva.

La versión actual de la estructura es **1**. Está registrada en `configuracion_sistema` bajo `version_esquema` y en `PRAGMA user_version`. `CREATE TABLE IF NOT EXISTS` crea tablas ausentes, pero **no añade columnas a una tabla existente**. No resuelve una migración por sí solo.

## 1. Extender el contrato de campos

En `core/validators.py`, añada `ciudad` al final de `CLIENT_FIELDS`. Ese catálogo limita los campos que una operación de alta o edición puede modificar. La clave debe coincidir exactamente en el formulario, el validador, SQL y exportación.

Añada una regla en `validate_client` después de la normalización: la ciudad es opcional, admite un máximo de 80 caracteres y, si supera ese límite, se agrega un mensaje comprensible a `errors["ciudad"]`. Mantenga la limpieza compartida de `sanitize_text`. No introduzca SQL ni referencias a widgets en este módulo.

Documente el valor normalizado esperado: cadena vacía para ausencia de ciudad, nunca un objeto de Tk. Si un campo nuevo es numérico, conviértalo y valídelo de forma explícita; no confíe únicamente en la apariencia del control.

## 2. Actualizar el esquema y migrar instalaciones existentes

En `core/database.py`, modifique la sentencia `CREATE TABLE IF NOT EXISTS clientes` de `DB_SCHEMA` para añadir **al final** la columna `ciudad TEXT NOT NULL DEFAULT ''`. Añada `ciudad` también al final de la tupla `DB_COLUMNS["clientes"]`.

La posición importa: `_validate_schema` compara nombres y orden de columnas, y SQLite añade columnas nuevas al final con `ALTER TABLE`. Una instalación nueva y una instalación migrada deben producir exactamente el mismo orden.

La operación SQL para una base de versión 1 es:

```sql
-- Añade un campo opcional al final de clientes y asigna texto vacío a las fichas existentes.
ALTER TABLE clientes ADD COLUMN ciudad TEXT NOT NULL DEFAULT '';
-- Marca en los metadatos de la aplicación que la migración de estructura terminó correctamente.
INSERT OR REPLACE INTO configuracion_sistema (clave, valor, fecha_modificacion) VALUES ('version_esquema', '2', CURRENT_TIMESTAMP);
-- Conserva la misma versión en los metadatos nativos de SQLite para futuras migraciones.
PRAGMA user_version = 2;
```

Integre esa operación en un método de migración llamado desde `Database.initialize`, dentro de `with self.connection(write=True) as connection`, **antes** de `_validate_schema`. Primero lea la versión real y las columnas con `PRAGMA table_info(clientes)`. Ejecute `ALTER TABLE` únicamente si la instalación corresponde a la versión anterior y todavía no tiene la columna. Abrir el programa dos veces no debe intentar añadirla dos veces.

Cambie los valores de versión de `initialize` y de la reconstrucción en `restore` a la nueva versión. Actualice también las comparaciones que rechazan versiones superiores a 1 en `initialize` y `_validate_schema`: la nueva versión debe reconocer 2. La implementación actual fija la versión 1; dejar ese valor restauraría metadatos incorrectos después de una actualización. Mantenga el rechazo de versiones futuras que la aplicación no comprenda.

En una base recién creada, el nuevo DDL ya contiene la columna y no necesita `ALTER TABLE`. En una base existente, la migración añade la columna, conserva todos los registros y solo marca versión 2 después de completar los cambios. Un fallo debe revertir toda la transacción.

Para cambios que SQLite no permite aplicar directamente —por ejemplo, reorganizar columnas o transformar restricciones— cree una tabla nueva con el esquema final, copie los datos usando un mapeo explícito y valide el resultado dentro de una migración controlada. No borre la base del usuario para forzar que se vuelva a crear.

## 3. Conservar la compatibilidad de respaldos

`Database._validate_schema` exige el conjunto y orden conocidos de columnas. Por ello, añadir Ciudad al contrato hace que un respaldo antiguo, sin esa columna, se rechace hasta que se implemente su compatibilidad.

Prepare contratos explícitos para versiones 1 y 2. Durante la restauración:

1. Reconozca la versión y valide la estructura del archivo seleccionado sin modificarlo.
2. Para un respaldo de versión 1, lea sus columnas originales y complete Ciudad con una cadena vacía.
3. Cree la base temporal con el esquema de versión 2 y copie los datos mediante parámetros y ese mapeo.
4. Para un respaldo de versión 2, conserve el valor de Ciudad y aplique su nueva validación.
5. Ejecute las comprobaciones de integridad y claves foráneas, cree la copia preventiva y publique únicamente la base reconstruida válida.

Actualice `_validate_imported_client` para que acepte la representación del campo nuevo y lo valide igual que el formulario. No amplíe la aceptación a cualquier columna o cualquier SQL almacenado en el archivo. Un contrato versionado permite admitir respaldos anteriores sin perder la comprobación estricta.

Si decide no admitir respaldos antiguos, debe decirlo claramente antes de distribuir la actualización y proporcionar una ruta de conversión comprobada. No deje que el usuario descubra la incompatibilidad cuando necesite recuperar sus datos.

## 4. Incorporar el dato a las operaciones de negocio

En `core/controller.py`, revise el recorrido completo de alta, lectura y actualización. Las operaciones deben transmitir `ciudad` normalizado al modelo; nunca deben guardar directamente un `StringVar`, un `Entry` ni otro objeto gráfico.

En `core/repository.py`, actualice `ClientRepository.create_client` y `update_client`. Sus valores se obtienen de `CLIENT_FIELDS`, pero **las columnas SQL están escritas explícitamente**. Al añadir Ciudad al final de `CLIENT_FIELDS`, debe añadir `ciudad` después de `direccion` en ambas sentencias y un marcador `?` en el mismo lugar. En el INSERT quedará antes de `codigo_cliente`, `fecha_registro` y `ultima_actualizacion`; en el UPDATE quedará antes de `ultima_actualizacion`. Sin ese cambio, el número o el orden de parámetros dejaría de coincidir. Nunca forme nombres de columnas usando texto enviado libremente por la interfaz.

Al leer una ficha, devuelva Ciudad con los demás datos. Si la consulta ya devuelve todas las columnas, no necesita añadir otra lectura, pero sí verificar que los consumidores admiten el campo. Mantenga el registro de actividad en la misma transacción que la modificación del cliente.

Decida si la búsqueda por fragmentos también debe incluir Ciudad. Si es así, añada `OR ciudad LIKE ? ESCAPE '\'` al grupo fijo de condiciones de `ClientRepository.list_clients` y cambie la repetición del patrón de seis a siete parámetros. Conserve el escape de `%`, `_` y `\`. La vista cuenta y pagina visualmente la lista completa devuelta; la exportación usa esa misma consulta, de modo que el alcance debe permanecer común.

## 5. Añadir el control al formulario compartido

`ui/components/client_form.py` contiene `ClientForm`, reutilizado por registro y edición. Añada Ciudad a la declaración de campos de su constructor con la clave `ciudad`, etiqueta **Ciudad** y un texto orientativo. Guarde su `StringVar` en `self.variables` y el widget en `self.controls`.

El formulario actual dispone ocho campos en cuatro filas de dos columnas y coloca la dirección en las filas 4 y 5, con ayuda en la fila 6. **No basta con añadir un noveno elemento a la lista**: ese campo ocuparía la fila 4 y se superpondría con la dirección.

Calcule la fila de la dirección a partir del número de campos: el entero de `(cantidad_de_campos + 1) // 2`. Sitúe la etiqueta de dirección en esa fila, su cuadro de texto en la siguiente y la ayuda en la siguiente. Con nueve campos, la dirección debe empezar en la fila 5. Mantenga el contenedor desplazable para el tamaño mínimo de ventana.

`form_data` recorre `self.variables`, `fill` carga sus valores y `set_enabled` recorre los controles; compruebe que la nueva entrada queda integrada en esos tres flujos. `reset` debe volver a una ciudad vacía. Como alta y edición utilizan el mismo componente, no duplique un segundo formulario.

Revise textos, orden de tabulación y visibilidad a 1280 × 768 y a 1024 × 600. El mensaje de validación debe nombrar Ciudad para que el usuario sepa qué corregir.

## 6. Decidir su presencia en tabla, búsqueda y exportación

La tabla de `ui/components/custom_table.py` declara columnas, encabezados, anchuras y valores por fila. Si Ciudad debe mostrarse, añada su identificador en esas cuatro partes y ajuste la anchura; la barra horizontal debe seguir permitiendo recorrer todas las columnas.

Si el campo solo interesa al abrir la ficha, puede conservarlo en el formulario y en exportación sin añadir otra columna visible. Deje esa decisión documentada.

En `core/exporter.py`, añada Ciudad a `EXPORT_FIELDS` donde corresponda. Asegúrese de que CSV incluya el encabezado y de que JSON conserve el nuevo valor. Mantenga la protección frente a fórmulas en CSV y verifique letras acentuadas, campos vacíos, comas y saltos de línea.

Si modifica el alcance de la búsqueda, actualice también su texto orientativo y el manual. Una pantalla no debe anunciar que busca por un dato que la consulta ignora.

## 7. Comprobar la ampliación

Las verificaciones deben cubrir comportamiento, no solo confirmar que aparece un control:

| Caso | Resultado esperado |
| --- | --- |
| Primera apertura de una base nueva | Columna creada, esquema de versión 2 y formulario disponible. |
| Migración de una base con clientes de versión 1 | Se conservan identificadores, códigos, actividad y datos; Ciudad queda vacía. |
| Segunda apertura de la misma base migrada | No se repite el ALTER ni se cambia información existente. |
| Ciudad válida en alta y edición | Se guarda, se vuelve a cargar y se exporta sin cambios. |
| Ciudad vacía | Se admite por ser opcional. |
| Ciudad con más de 80 caracteres | Se muestra una explicación y no se guarda una modificación parcial. |
| Búsqueda por Ciudad, si se incorpora | Recuento, páginas y exportación coinciden. |
| Respaldo de versión 2 | Se restaura con todos los valores del nuevo campo. |
| Respaldo de versión 1 | Se migra según el contrato explícito y Ciudad toma su valor inicial. |
| Respaldo inválido o de versión futura | Se rechaza sin reemplazar los datos activos. |
| Fallo dentro de una migración | La transacción se revierte y el respaldo previo sigue disponible. |
| Interfaz al tamaño mínimo | Campos y botones siguen accesibles y no se superponen. |

Ejecute las pruebas del proyecto después de actualizar los casos correspondientes:

```powershell
# Ejecuta las pruebas de comportamiento sobre los casos aislados incluidos en el proyecto.
python -m unittest discover -s tests -v
# Comprueba sintaxis del punto de entrada y de las capas modificadas sin iniciar la interfaz.
python -m compileall -q app.py core ui tools tests
# Revisa comentarios, firmas y separación de SQL en todos los archivos Python propios.
python tools/check_source.py
```

Para ejecutar el recorrido gráfico en un equipo con escritorio:

```powershell
# Habilita explícitamente las pruebas que abren ventanas Tk reales con una cartera temporal.
$env:NEXUS_GUI_TEST = '1'
# Ejecuta el recorrido de interfaz y la comprobación de exclusividad de sesiones.
python -m unittest discover -s tests -p test_ui.py -v
# Retira la configuración de la terminal para volver a la ejecución ordinaria de pruebas.
Remove-Item Env:NEXUS_GUI_TEST
```

## 8. Regenerar la edición monolítica y distribuir

```powershell
# Integra los módulos completos en main.py respetando dependencias y conservando sus comentarios.
python tools/build_monolith.py
# Verifica la sintaxis de la alternativa generada antes de abrirla o empaquetarla.
python -m py_compile main.py
# Abre la edición modular para revisar el formulario, los filtros y los resultados visuales.
python app.py
# Abre la edición de archivo único después de cerrar la anterior para comprobar su equivalencia.
python main.py
```

El generador inspecciona las dependencias sin ejecutar los módulos, elimina imports internos innecesarios y detecta ciclos y nombres de clases o funciones globales duplicados. Si falla, corrija la organización de los módulos; no publique un `main.py` anterior como si contuviera los cambios nuevos.

Actualice el manual, el esquema descrito, el inventario de métodos y las notas de compatibilidad. Después siga [Distribución Windows](DISTRIBUCION_WINDOWS.md), construya de nuevo y repita las comprobaciones sobre el ejecutable final. Conserve juntos código, dependencias, respaldo de prueba y evidencia de esa versión.

## Cambios de otras clases

| Cambio | Lugares que deben revisarse |
| --- | --- |
| Nueva categoría o estado | Catálogos de validación, CHECK SQL, migración de tabla, lectura de respaldos, filtros y métricas. |
| Nuevo indicador del panel | Consulta del modelo, contrato del controlador, tarjeta de la vista y pruebas del cálculo. |
| Nuevo formato de exportación | Exportador, selección de formato, pruebas del archivo y manual. |
| Nueva pantalla | Clase de vista, mapa de navegación de la aplicación y acceso en Sidebar. |
| Nuevo recurso visual | Carpeta assets, resolución de recursos y recopilación en PyInstaller. |
| Nueva dependencia | requirements.txt, instalación limpia, compatibilidad y reconstrucción del ejecutable. |

En todos los casos, mantenga la E/S en el trabajador y las actualizaciones de widgets en el hilo de Tk. Conserve consultas parametrizadas, transacciones, cierre de conexiones y mensajes de error comprensibles.
