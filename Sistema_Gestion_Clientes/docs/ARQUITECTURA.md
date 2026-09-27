# Arquitectura · Nexus CRM Enterprise

La aplicación adapta MVC a un programa de escritorio: la vista recoge y presenta información; un controlador coordina las reglas; una capa de datos concentra SQLite. La ventana principal organiza las pantallas y la ejecución en segundo plano. Esta separación permite probar las reglas y la integridad sin abrir una ventana.

## Flujo de datos

```text
                  PERSONA QUE UTILIZA NEXUS CRM
                              |
                  Clic / escritura / doble clic
                              v
              +---------------------------------+
              | VISTAS Y COMPONENTES · hilo Tk   |
              | Formulario, tabla, filtros,     |
              | panel, modales y mantenimiento  |
              +---------------------------------+
                 | Copia de valores Python
                 | sin objetos StringVar/Tk
                 v
              +---------------------------------+
              | NexusApplication.run_task       |
              | ThreadPoolExecutor: 1 trabajador|
              +---------------------------------+
                              |
                              v
              +---------------------------------+
              | CRMController                   |
              | Coordina la operación elegida   |
              +---------------------------------+
                 |                       |
                 v                       v
      +-----------------------+  +-----------------------+
      | validators            |  | exporter              |
      | Limpieza + reglas     |  | CSV / JSON del filtro  |
      | Valores autorizados   |  | Archivo de salida      |
      +-----------------------+  +-----------------------+
                 |
                 v
      +-------------------------------------------+
      | ClientRepository + Database               |
      | SQL parametrizado + transacción + cierres  |
      | WAL + claves foráneas + índices           |
      +-------------------------------------------+
                 |
                 v
      +-------------------------------------------+
      | clientes.db                               |
      | clientes / historial_actividades          |
      | configuracion_sistema                     |
      | auditoria_eliminaciones                   |
      +-------------------------------------------+
                 |
                 | Resultado o excepción
                 v
      +-------------------------------------------+
      | Queue de resultados                       |
      | _drain_results mediante after en hilo Tk  |
      +-------------------------------------------+
                 |                       |
              ÉXITO                     ERROR
                 |                       |
                 v                       v
       Actualizar datos visibles   Registrar diagnóstico
       + notificación animada      + mensaje comprensible
```

No se accede a controles de Tk desde el trabajador. La vista copia primero los valores del formulario en un diccionario. El trabajo en segundo plano devuelve datos Python o una excepción; la cola transporta la respuesta y Tk ejecuta el callback de presentación.

## Concurrencia y ciclo de vida

`NexusApplication` utiliza un `ThreadPoolExecutor(max_workers=1)` para serializar la entrada/salida de la aplicación. El trabajador único evita que una restauración compita con otras operaciones propias de esta instancia. WAL permite la convivencia de lecturas y escrituras dentro de las garantías de SQLite, pero no convierte este programa en un servicio multiusuario de red.

`InstanceLock` mantiene un bloqueo de archivo durante toda la sesión, usando la API de Windows o su equivalente POSIX. El alcance es la carpeta de datos: `app.py`, `main.py` y el ejecutable no pueden abrir simultáneamente la misma cartera. El sistema operativo libera el bloqueo al cerrar su descriptor; la existencia del archivo `.nexus.lock` por sí sola no implica que haya una sesión activa.

La inicialización de SQLite se encola antes de mostrar el panel; el indicador de conexión se actualiza cuando termina correctamente. Cada vista se construye al abrirla por primera vez y permanece disponible para conservar su estado al navegar.

`_drain_results` consulta la cola periódicamente mediante `after`. Los callbacks de `Future` se limitan a introducir resultados en esa cola. Al confirmar la salida, se rechazan nuevas tareas y se espera a que termine el trabajo pendiente antes de destruir la ventana. Los modales se apoyan en callbacks para mantener activo el bucle de eventos.

La búsqueda espera 250 ms después de escribir para evitar consultar en cada pulsación consecutiva. La consulta recupera el conjunto filtrado completo y la vista lo conserva en memoria; la paginación es visual y dibuja hasta 100 filas. Esto reduce el coste de renderizado, pero no limita la memoria ni el trabajo de SQL al tamaño de una página. Exportar recupera todos los resultados del filtro, independientemente de la página visible.

## Modelo relacional

```text
clientes
  id_cliente PK
  codigo_cliente UNIQUE NOT NULL
  correo UNIQUE NOT NULL
       |
       | 1 ---- N, ON DELETE CASCADE
       v
historial_actividades
  id_log PK
  id_cliente FK NOT NULL
  tipo_accion, descripcion, fecha

configuracion_sistema             auditoria_eliminaciones
  clave PK                         Registro independiente de bajas
  valor NOT NULL                   Sin FK que desaparezca por CASCADE
  fecha_modificacion               Conserva la evidencia de eliminación
```

Las tablas y los índices se crean automáticamente desde el esquema completo de `core/database.py`. La creación es idempotente: abrir una instalación existente no elimina sus registros.

### Clientes

| Columna | Finalidad e integridad |
| --- | --- |
| `id_cliente` | Entero autoincremental que identifica internamente la ficha. |
| `codigo_cliente` | Referencia pública generada por la aplicación, única y obligatoria. |
| `nombre`, `apellido` | Texto obligatorio; el validador limita formato y longitud. |
| `empresa` | Organización; se usa Particular si no se introduce otra. |
| `correo` | Texto obligatorio y único; se normaliza en minúsculas. |
| `telefono` | Texto obligatorio que conserva los separadores admitidos. |
| `direccion` | Texto opcional, con saltos de línea. |
| `categoria` | Restricción CHECK para Standard, VIP, Corporativo o Frecuente. |
| `presupuesto_estimado` | REAL para presupuesto estimado; validación no negativa y máximo de dos decimales de entrada. |
| `estado` | Restricción CHECK para Activo, Inactivo o En Espera. |
| `fecha_registro` | Marca de creación automática de SQLite. |
| `ultima_actualizacion` | Marca actualizada al guardar modificaciones. |

Los índices solicitados son `idx_clientes_correo`, `idx_clientes_nombre` sobre nombre y apellido, e `idx_clientes_estado`. La unicidad aporta además sus estructuras de soporte. El planificador decide qué índice resulta útil para cada consulta.

También se incluyen un índice único de `lower(correo)` para impedir duplicados por diferencias de mayúsculas, un índice de categoría y dos índices de fecha para ordenar la actividad. La restauración conserva las secuencias de autoincremento, incluso si el identificador más alto ya fue eliminado.

### Auditoría y eliminación

La creación o modificación se registra en `historial_actividades` dentro de la misma transacción que la ficha. Si falla la auditoría, no debe quedar un cambio de cliente parcialmente aplicado.

El esquema solicitado elimina en cascada la actividad vinculada cuando se elimina un cliente. Registrar la baja únicamente en esa misma tabla haría desaparecer también su evidencia. `auditoria_eliminaciones` resuelve esa contradicción: la operación conserva una referencia independiente y luego elimina la ficha dentro de la transacción. El panel combina la actividad vinculada vigente con las bajas independientes.

No hay autenticación de operadores ni firma del historial. El registro permite revisar operaciones locales, pero alguien con acceso directo de escritura al archivo podría modificarlo fuera del programa.

## Validación y consultas

El formulario captura texto. `validate_client` restringe las columnas editables, normaliza Unicode, compacta espacios y conserva líneas en la dirección. Rechaza caracteres de control, nombres fuera de 2–80 caracteres, correo sin formato admitido, teléfonos fuera de 7–15 cifras y opciones que no pertenecen a los catálogos.

El importe admite punto o coma decimal, hasta 12 cifras enteras y 2 decimales; no admite valores negativos, infinitos, notación científica ni separadores de miles. `Decimal` verifica la entrada y la convierte después a `float` para el campo REAL solicitado. El modelo no constituye un sistema contable de precisión decimal.

Las consultas usan parámetros; nunca se forma SQL concatenando texto introducido por el usuario. La base de datos mantiene las restricciones finales de integridad incluso si una operación no procede del formulario.

La búsqueda por fragmentos en nombre, apellido, correo, empresa o código usa patrones de coincidencia. Los índices de árbol no garantizan que un patrón que empieza por comodín pueda resolverse sin recorrer filas. Por ello no se promete un límite universal de 10 ms: deben medirse consultas concretas con tamaño de datos, hardware, almacenamiento y condiciones conocidas.

## Exportación y respaldo

La exportación toma una instantánea de todos los clientes que coinciden con los filtros. CSV contiene encabezados y una representación compatible con lectura UTF-8; los textos susceptibles de interpretarse como fórmulas se neutralizan para su apertura en una hoja de cálculo. JSON conserva una estructura de registros legible. La exportación no incluye el conjunto completo de tablas necesario para restaurar la instalación.

El respaldo utiliza `sqlite3.Connection.backup` para copiar un estado consistente de la base, incluidos los datos confirmados que pueden seguir en WAL. Copiar únicamente el archivo principal con el programa abierto no ofrece esa propiedad.

La restauración valida integridad, tablas y columnas antes de reemplazar los datos; crea una copia preventiva y reconstruye el esquema auxiliar que corresponda. La operación se ejecuta por el mismo canal de trabajo serializado. Las vistas se refrescan cuando termina correctamente.

La validación comprueba nombres y orden de columnas, afinidades declaradas, claves, restricciones únicas y de catálogos, referencias e integridad. Rechaza vistas y disparadores ajenos al esquema. La fuente se abre solo para lectura y sus filas se insertan con parámetros en una base temporal creada con el DDL interno; no se ejecutan las definiciones SQL del archivo importado. Se rechazan versiones de estructura futuras que esta versión del programa no conoce.

## Ubicación de recursos y datos

La ejecución desde código utiliza la raíz del proyecto como carpeta de datos, con `database/clientes.db`. La ejecución empaquetada elige una carpeta personal persistente: `%LOCALAPPDATA%/NexusCRM` en Windows, `~/Library/Application Support/NexusCRM` en macOS y `$XDG_DATA_HOME/NexusCRM` o `~/.local/share/NexusCRM` en Linux.

La variable `NEXUS_DATA_DIR` tiene prioridad y permite pruebas aisladas o una ubicación administrada. La base queda bajo `database/clientes.db` dentro de esa carpeta y el registro en `error_log.txt` en su raíz. Los recursos empaquetados y la ubicación temporal de PyInstaller nunca actúan como almacén de clientes.

`configure_logging` utiliza rotación con un archivo activo de aproximadamente 2 MB y hasta tres archivos anteriores. Las excepciones se registran con contexto técnico; los formularios presentan mensajes de dominio o una explicación general, sin mostrar trazas al usuario final.

## Estrategia de comentarios y tipado

Los archivos Python documentan cada línea de código con comentarios en español, contiguos o al final de la línea. Se anotan parámetros, retornos, atributos y variables declaradas. Las colecciones usan los tipos nativos parametrizados de Python; `Any` delimita los datos heterogéneos, los callbacks y los contratos de widgets donde la librería no ofrece tipos más estrechos.

Los comentarios SQL emplean `--`, la sintaxis válida de SQLite. Los ejemplos de PowerShell y bash emplean `#`; los de CMD utilizan `REM` para permanecer ejecutables en ese intérprete.

## Jerarquía de clases

La herencia se utiliza para especializar widgets y excepciones. Las relaciones entre aplicación, controlador y modelo son de composición: se inyectan instancias, sin hacer que una vista herede del gestor de datos.

```text
object
├── InstanceLock                  Exclusividad de la carpeta de datos
├── Database                      Conexiones, estructura, respaldo y recuperación
├── ClientRepository              Consultas SQL del dominio de clientes
└── CRMController                 Validación y coordinación del negocio

Exception
└── CRMError                      Mensaje de dominio que puede mostrarse
    └── ValidationError           Colección de errores por campo

customtkinter.CTk
└── NexusApplication              Ventana principal y ciclo de ejecución

customtkinter.CTkFrame
├── Sidebar                       Navegación permanente
├── CustomTable                   Contenedor de Treeview y barras de desplazamiento
├── DashboardView                 Indicadores y actividad
├── RegisterView                  Alta de clientes
├── ManageView                    Gestión y filtros
└── SettingsView                  Estado y mantenimiento

customtkinter.CTkScrollableFrame
└── ClientForm                    Campos compartidos por alta y edición

customtkinter.CTkToplevel
├── MessageDialog                 Confirmaciones y avisos
└── EditClientDialog              Edición de una ficha

unittest.TestCase
├── CoreTests                     Pruebas aisladas de comportamiento
├── DatabaseRecoveryTests         Recuperación, versiones y WAL
├── NativeInterfaceTests          Recorrido de la interfaz real
└── SessionLockTests              Exclusividad y liberación del bloqueo
```

En `main.py` se mantienen estas mismas clases, métodos y responsabilidades. El generador integra el código de los módulos y elimina sus imports internos; no introduce dependencias ocultas de los directorios `core` o `ui`.

### Aplicación y exclusividad — `app.py`

| Clase o función | Responsabilidad |
| --- | --- |
| `resolve_data_dir()` | Selecciona la carpeta persistente según entorno, plataforma y `NEXUS_DATA_DIR`. |
| `configure_logging(data_dir)` | Crea la ubicación de datos y configura el registro rotativo de errores. |
| `main()` | Interpreta `--smoke-test`, prepara datos y bloqueo, inicia Tk y libera recursos al terminar. |
| `InstanceLock.__init__()` | Asocia el bloqueo a `.nexus.lock` de la carpeta elegida. |
| `InstanceLock.acquire()` | Adquiere el bloqueo exclusivo sin espera y explica ocupación o falta de permisos. |
| `InstanceLock.release()` | Cierra el descriptor para liberar la exclusividad del sistema operativo. |
| `NexusApplication.__init__()` | Configura tema, tamaño, cuadrícula, servicios, trabajador, cola, menú e inicialización. |
| `_startup_failed()` | Canaliza un fallo al preparar SQLite y permite finalizar el modo de comprobación. |
| `_initialized()` | Marca conexión disponible y abre el panel cuando la base está preparada. |
| `navigate(page)` | Construye cada vista una vez, la muestra, resalta el menú y solicita su actualización. |
| `run_task(work, on_success, on_error)` | Envía E/S al trabajador y vincula los receptores de su resultado. |
| `_submit_task(work, on_success, on_error)` | Transporte interno usado por el arranque y las operaciones que ya superaron las barreras globales. |
| `restore_database(source, on_success, on_error)` | Exige una cola vacía, bloquea navegación y acciones, restaura e invalida las vistas con identidades anteriores. |
| `destroy()` | Cancela eventos Tcl pendientes antes de liberar sus widgets, evitando callbacks sobre ventanas destruidas. |
| `_drain_results()` | Extrae respuestas sin bloquear, ejecuta callbacks en Tk y termina el cierre cuando no hay trabajos. |
| `handle_error(error)` | Registra contexto técnico y presenta una explicación apta para el usuario. |
| `report_callback_exception()` | Recoge errores de eventos Tk que, de otro modo, podrían quedar solo en consola. |
| `notify(message)` | Construye una confirmación temporal y programa animación y retirada. |
| `_animate_toast(step)` | Desplaza el aviso en pasos breves mediante `after`. |
| `_hide_toast()` | Destruye la notificación y limpia su temporizador. |
| `request_close()` | Abre la confirmación de salida. |
| `_begin_close()` | Impide nuevos trabajos y comunica que se están terminando los pendientes. |
| `_smoke_step(index)` | Recorre las cuatro vistas y genera `smoke_result.json` durante la comprobación explícita. |

### Conexión y recuperación — `core/database.py`

| Método o función | Responsabilidad |
| --- | --- |
| `utc_timestamp()` | Produce marcas UTC homogéneas, con microsegundos para la auditoría. |
| `Database.__init__(path)` | Normaliza la ruta e inicializa el bloqueo reentrante que protege operaciones físicas. |
| `connection(write)` | Abre una conexión corta, activa PRAGMA, inicia una transacción, confirma o revierte y cierra con manejo de errores. |
| `initialize()` | Crea directorio y esquema, registra versión y valida la estructura; rechaza versiones futuras. |
| `_validate_schema(connection, allow_missing_deletions)` | Inspecciona tablas, columnas, restricciones, integridad y relaciones; permite la extensión de bajas ausente en el esquema base compatible. |
| `backup(directory)` | Genera un nombre único, copia mediante la API SQLite y verifica la integridad del resultado. |
| `_remove_temporary(path)` | Retira únicamente un temporal conocido y registra si no logra limpiarlo. |
| `restore(source_path)` | Abre el respaldo solo para lectura, reconstruye una base temporal, conserva secuencias y copia preventiva, sustituye y reactiva WAL. |
| `_validate_imported_client(row)` | Comprueba datos de cada ficha importada, presupuesto, código y fechas antes de publicar la restauración. |

El gestor de conexión contiene los bloques `try/except/finally` compartidos por las consultas del repositorio. Ese límite captura `sqlite3.Error` producido dentro del bloque `with`, traduce el error y garantiza el cierre. No es necesario duplicar una conexión y un bloque de captura en cada sentencia SQL.

### Persistencia de clientes — `core/repository.py`

| Método de `ClientRepository` | Responsabilidad |
| --- | --- |
| `__init__(database)` | Recibe el gestor único de conexiones de esta aplicación. |
| `_get_client(connection, client_id)` | Lee una ficha dentro de una transacción existente o informa que ya no existe. |
| `create_client(data)` | Genera código `NX-…`, inserta valores validados y registra el alta en la misma transacción. |
| `update_client(client_id, data)` | Compara campos, evita auditoría si no cambió nada y persiste modificación e historial juntos. |
| `delete_client(client_id)` | Registra una evidencia mínima independiente y elimina la ficha con su historial en cascada. |
| `get_client(client_id)` | Obtiene la ficha actual en una conexión de lectura propia. |
| `list_clients(search, category)` | Combina filtros parametrizados, escapa comodines literales y devuelve todas las coincidencias en orden estable. |
| `dashboard()` | Calcula métricas, actividad reciente y distribución por categoría en una instantánea. |
| `settings()` | Lee versión, PRAGMA, ubicación, cantidad de fichas, tamaño y ruta de copias preventivas. |

El repositorio recibe registros ya normalizados; el controlador decide su validez de negocio. Las restricciones de SQLite siguen aplicándose como defensa final de integridad.

### Controlador — `core/controller.py`

| Método de `CRMController` | Responsabilidad |
| --- | --- |
| `__init__(database)` | Recibe la infraestructura y construye `ClientRepository` con la misma autoridad de conexiones. |
| `create_client(data)` | Valida el formulario y delega alta y auditoría al repositorio. |
| `update_client(client_id, data)` | Aplica las mismas reglas al formulario de edición y delega la escritura. |
| `delete_client(client_id)` | Delega el borrado transaccional que la vista ya confirmó. |
| `get_client(client_id)` | Devuelve la ficha vigente solicitada por el editor. |
| `list_clients(search, category)` | Normaliza búsqueda, limita su longitud a 200 caracteres y verifica el catálogo de categorías. |
| `dashboard()` | Expone los indicadores calculados por el modelo con un contrato estable para la vista. |
| `export_clients(destination, search, category)` | Protege la ruta de la base activa y exporta la lista filtrada validada. |
| `backup(directory)` | Delega la copia consistente en `Database`. |
| `restore(source)` | Delega validación, copia previa y sustitución de la base. |
| `settings()` | Obtiene configuración y estado de almacenamiento desde el modelo. |

El controlador no importa Tk ni ejecuta SQL. El acceso a SQLite queda en `database.py` y `repository.py`; los archivos de reporte quedan en `exporter.py`.

### Errores, normalización y archivos

| Archivo y elemento | Responsabilidad |
| --- | --- |
| `core/errors.py` · `CRMError` | Excepción base de operaciones recuperables; hereda el comportamiento de `Exception`. |
| `core/errors.py` · `ValidationError.__init__(errors)` | Conserva mensajes por campo y prepara un texto conjunto para presentarlos. |
| `core/validators.py` · `sanitize_text(value, multiline)` | Normaliza Unicode, elimina espacios exteriores y adapta espacios y saltos de línea. |
| `core/validators.py` · `validate_client(data)` | Revisa el contrato completo, acumula errores y devuelve campos autorizados con los tipos de persistencia. |
| `core/exporter.py` · `spreadsheet_safe(value)` | Neutraliza textos que una hoja de cálculo podría interpretar como fórmulas. |
| `core/exporter.py` · `export_records(records, destination)` | Selecciona CSV/JSON, escribe un temporal, sincroniza, sustituye el destino y limpia ante fallos. |

### Navegación, formulario y tabla

| Clase y método | Responsabilidad |
| --- | --- |
| `Sidebar.__init__()` | Dibuja marca, versión, accesos, conexión y salida en 250 píxeles de ancho. |
| `Sidebar.set_active(page)` | Mantiene un único destino visualmente seleccionado. |
| `Sidebar.set_connected(connected)` | Muestra el estado comprobado de la conexión mediante texto y color. |
| `Sidebar.set_navigation_enabled(enabled)` | Impide acceder a pantallas durante la validación inicial o la restauración exclusiva. |
| `ClientForm.__init__()` | Construye entradas y desplegables en dos columnas, más dirección desplazable. |
| `ClientForm.form_data()` | Copia valores de Tk a un diccionario de cadenas antes de iniciar E/S. |
| `ClientForm.fill(data)` | Carga una ficha en los controles compartidos por registro y edición. |
| `ClientForm.reset()` | Aplica valores iniciales y devuelve el foco al nombre. |
| `ClientForm.set_enabled(enabled)` | Bloquea o habilita campos durante el guardado. |
| `CustomTable.__init__()` | Crea Treeview oscuro, encabezados y barras vertical y horizontal. |
| `CustomTable.set_rows(rows, message)` | Sustituye las filas visibles y presenta una explicación si no hay resultados. |
| `CustomTable.selected_id()` | Devuelve la clave primaria de la selección, o ausencia de selección. |
| `CustomTable._double_click(event)` | Abre la acción de edición asociada a la fila pulsada. |
| `CustomTable._enter(event)` | Permite iniciar la misma acción mediante el teclado. |

### Diálogos — `ui/components/dialogs.py`

| Método o función | Responsabilidad |
| --- | --- |
| `MessageDialog.__init__()` | Construye mensaje desplazable, acciones y callback opcional de confirmación. |
| `_activate()` | Aplica modalidad y foco cuando la ventana ya existe. |
| `_escape(event)` | Traduce Escape a cancelación. |
| `dismiss()` | Marca el diálogo resuelto, libera modalidad y cierra sin ejecutar la acción. |
| `accept()` | Resuelve una sola vez y ejecuta el callback confirmado después de cerrar. |
| `confirm()` | Abre una confirmación crítica con una acción pendiente. |
| `show_error()` | Abre un mensaje de error sin acción de negocio. |
| `show_info()` | Abre un aviso informativo que requiere espacio de lectura. |

### Panel — `ui/views/dashboard_view.py`

| Método de `DashboardView` | Responsabilidad |
| --- | --- |
| `__init__()` | Crea las cuatro tarjetas, accesos, distribución por categoría y actividad. |
| `_layout_cards(event)` | Recoloca las tarjetas en cuatro o dos columnas según el ancho disponible. |
| `refresh()` | Solicita métricas en segundo plano y asigna una versión a la solicitud. |
| `_render(version, data)` | Actualiza cifras y proporciones solo si la respuesta sigue vigente. |
| `_render_activity(activities)` | Dibuja las cinco actividades o el estado vacío de bienvenida. |
| `_failed(version, error)` | Informa el fallo únicamente si corresponde a la solicitud actual. |

### Registro — `ui/views/register_view.py`

| Método de `RegisterView` | Responsabilidad |
| --- | --- |
| `__init__()` | Monta encabezado, formulario compartido y botones de alta y limpieza. |
| `refresh()` | Mantiene el formulario disponible al navegar sin sustituir datos que se están escribiendo. |
| `clear()` | Restablece los campos cuando no hay un guardado pendiente. |
| `save()` | Copia los valores y encola el alta a través del controlador. |
| `_set_saving(saving)` | Sincroniza el bloqueo de campos y botones. |
| `_saved(client)` | Restablece el formulario y confirma el alta una vez persistida. |
| `_failed(error)` | Habilita los controles y muestra el error sin perder la entrada. |

### Gestión y edición — `ui/views/manage_view.py`

| Método de `ManageView` | Responsabilidad |
| --- | --- |
| `__init__()` | Crea filtros, tabla, contador, paginación y acciones. |
| `_search_changed(*args)` | Invalida respuestas anteriores y programa una búsqueda tras 250 ms. |
| `_category_changed(value)` | Refresca al elegir una categoría. |
| `refresh()` | Copia filtros, cancela temporizadores previos y solicita la lista con versión. |
| `_loaded(version, rows)` | Acepta solo la respuesta vigente y vuelve a la primera página. |
| `_render_page()` | Dibuja hasta 100 filas y sincroniza rangos y botones de página. |
| `_change_page(offset)` | Cambia la página usando el conjunto ya consultado. |
| `_selected()` | Obtiene la ficha seleccionada o explica que se debe elegir una fila. |
| `edit_selected()` | Consulta de nuevo la ficha antes de permitir su edición. |
| `_open_editor(client)` | Abre un único modal de edición con callback de refresco. |
| `delete_selected()` | Presenta nombre y código del cliente en la confirmación crítica. |
| `_delete(client_id)` | Inicia el borrado únicamente después de confirmar. |
| `_deleted(result)` | Reactiva acciones, refresca la lista y confirma el resultado. |
| `export()` | Obtiene destino y filtros y encola una exportación del conjunto completo. |
| `_exported(count)` | Reactiva acciones e informa cuántos clientes se guardaron. |
| `_set_busy(busy)` | Habilita o bloquea exportación, edición y eliminación. |
| `_load_failed(version, error)` | Descarta errores obsoletos y explica el fallo de la búsqueda vigente. |
| `_action_failed(error)` | Desbloquea la interfaz y canaliza un error de acción. |

| Método de `EditClientDialog` | Responsabilidad |
| --- | --- |
| `__init__()` | Carga la ficha en `ClientForm`, conserva su identidad y prepara guardar/cancelar. |
| `_activate()` | Establece modalidad y foco cuando la ventana existe. |
| `_escape(event)` | Solicita cerrar la edición mediante el teclado. |
| `close()` | Cierra sin guardar si no hay una escritura pendiente. |
| `save()` | Copia la entrada y solicita actualizar el cliente seleccionado. |
| `_set_saving(saving)` | Bloquea o habilita controles durante la operación. |
| `_saved(client)` | Cierra, solicita refrescar la lista y confirma la actualización. |
| `_failed(error)` | Conserva los datos editados, reactiva controles e informa el error. |

### Mantenimiento — `ui/views/settings_view.py`

| Método de `SettingsView` | Responsabilidad |
| --- | --- |
| `__init__()` | Construye ubicación de datos, conexión, recuento, tamaño y acciones de respaldo y recuperación. |
| `refresh()` | Solicita el estado actual con un identificador de versión. |
| `_loaded(version, settings)` | Actualiza metadatos y ubicación cuando la respuesta sigue vigente. |
| `create_backup()` | Solicita una carpeta mediante el selector nativo y encola la copia. |
| `_backed_up(path)` | Habilita acciones, refresca el estado y muestra la ruta completa del respaldo. |
| `choose_restore()` | Solicita el archivo y presenta el alcance de reemplazar la cartera. |
| `_restore(source)` | Tras confirmar, invalida lecturas anteriores y encola la recuperación. |
| `_restored(safety_backup)` | Confirma el resultado, refresca mantenimiento e informa dónde quedó la copia previa. |
| `_set_busy(busy, message)` | Coordina botones y texto de progreso mientras hay E/S. |
| `_load_failed(version, error)` | Presenta un fallo solo si corresponde a la lectura de estado vigente. |
| `_failed(error)` | Reactiva la pantalla y muestra una explicación si falla respaldo o restauración. |

### Tema y herramientas de desarrollo

| Archivo y función | Responsabilidad |
| --- | --- |
| `ui/theme.py` · `font(size, bold)` | Genera tipografía coherente con el tema. |
| `ui/theme.py` · `page_header()` | Construye encabezados comunes de las pantallas. |
| `ui/theme.py` · `button()` | Aplica estilos primario, secundario o de peligro al control. |
| `ui/theme.py` · `amount(value)` | Formatea el presupuesto para presentarlo en la interfaz. |
| `tools/build_monolith.py` · `build_monolith()` | Analiza dependencias, compone todas las capas, verifica sintaxis y escribe `main.py`. |
| `build_monolith.visit(name)` | Función interna que ordena dependencias, detecta ciclos y evita definiciones globales duplicadas. |
| `tools/make_assets.py` · `make_assets()` | Genera el icono y los recursos de marca a partir de geometría reproducible. |
| `tools/check_source.py` · `check_source()` | Revisa comentarios por línea, sintaxis, firmas anotadas y ausencia de llamadas SQL en vistas y controlador. |

`tools/build_windows.ps1` es un script de orquestación: regenera recursos y monolito, ejecuta PyInstaller con el entorno fijado y devuelve la ruta del producto. `check_source` comprueba convenciones concretas; no equivale por sí solo a un verificador estático completo de todos los tipos.

### Pruebas — `tests/test_core.py`

`CoreTests` hereda de `unittest.TestCase`. `setUp` crea una base temporal por prueba y `tearDown` retira únicamente esos recursos aislados. `sample_client` genera datos ficticios y `inspect_database` permite inspeccionar los efectos persistidos con una conexión independiente protegida.

| Método de prueba | Comportamiento revisado |
| --- | --- |
| `test_schema_wal_indexes_and_constraints` | Configuración WAL, esquema, índices y restricciones. |
| `test_crud_dashboard_and_deleted_audit` | Ciclo completo de cliente, métricas y evidencia de eliminación. |
| `test_duplicate_email_normalized_and_update_atomic` | Unicidad del correo y actualización sin efectos parciales. |
| `test_invalid_inputs_never_write` | Entradas inválidas que deben rechazarse antes de escribir. |
| `test_search_filters_and_literal_sql` | Combinación de filtros y texto que contiene sintaxis SQL. |
| `test_failed_audit_rolls_back_client` | Reversión del alta si falla la escritura del historial. |
| `test_backup_restore_and_invalid_source_preserves_database` | Copia, recuperación y conservación de datos ante una fuente inválida. |
| `test_restore_rejects_wrong_schema` | Rechazo de un SQLite que no pertenece al contrato del CRM. |
| `test_filtered_exports_and_spreadsheet_formula_guard` | Contenido filtrado de exportación y protección de fórmulas CSV. |
| `test_concurrent_creations_have_unique_codes` | Identificadores únicos y escrituras correctas ante varios solicitantes. |

### Pruebas adicionales de recuperación e interfaz

`tests/test_database_recovery.py` añade `DatabaseRecoveryTests`. Sus métodos `setUp` y `tearDown` aíslan los archivos de cada escenario. `recovery_client` produce fichas ficticias y `recovery_connection` permite inspeccionar una conexión real con cierre protegido.

| Método de `DatabaseRecoveryTests` | Comportamiento revisado |
| --- | --- |
| `test_restore_preserves_deleted_autoincrement_high_water_marks` | Conservación de secuencias aunque se hayan eliminado los últimos identificadores. |
| `test_initialize_rejects_future_version_without_schema_changes` | Rechazo de bases futuras sin modificar su estructura. |
| `test_restore_rejects_future_version_and_keeps_current_data` | Conservación de datos actuales al rechazar un respaldo de versión futura. |
| `test_restore_rejects_foreign_trigger_before_replacing_data` | Rechazo de lógica SQL externa almacenada en un respaldo. |
| `test_backup_includes_committed_pages_still_in_wal` | Copia de cambios confirmados que aún están en el diario WAL. |

`tests/test_ui.py` utiliza Tk y los widgets de producción. `NativeInterfaceTests` se habilita explícitamente mediante `NEXUS_GUI_TEST=1`; los selectores nativos de archivo se sustituyen por destinos temporales conocidos para que la prueba no requiera decisiones manuales.

| Clase y método | Responsabilidad |
| --- | --- |
| `NativeInterfaceTests.setUp()` | Construye una aplicación real con base temporal y espera su arranque. |
| `NativeInterfaceTests.tearDown()` | Termina trabajos, destruye ventanas y retira los datos ficticios. |
| `NativeInterfaceTests.pump(condition, timeout)` | Procesa eventos Tk hasta observar una condición o agotar un límite. |
| `NativeInterfaceTests.snapshot(name)` | Guarda una captura de la ventana si se indicó `NEXUS_CAPTURE_DIR`. |
| `NativeInterfaceTests.dialogs(widget)` | Localiza las instancias reales de confirmación dentro del árbol de widgets. |
| `NativeInterfaceTests.test_complete_native_customer_workflow()` | Ejercita alta, rechazo de errores, búsqueda, edición, exportación y borrado confirmado. |
| `SessionLockTests.test_second_session_is_rejected_and_lock_releases()` | Comprueba exclusividad y liberación del bloqueo de una carpeta de datos. |

El [informe de validación](VALIDACION.md) recoge las ejecuciones y evidencias de la entrega. La existencia de una prueba o de un comando en esta guía no se presenta por sí misma como prueba superada.

## Barreras de disponibilidad e identidad

`_ready` permanece falso hasta completar `Database.initialize`. Una estructura futura o incompatible mantiene deshabilitada la navegación y rechaza también las solicitudes directas a `run_task`; mostrar un error de arranque no habilita operaciones sobre ese archivo.

La restauración entra por `NexusApplication.restore_database`. Antes de empezar exige que no haya trabajos pendientes, cancela el debounce de búsqueda y activa `_maintenance`. Durante el reemplazo quedan bloqueados los destinos y cualquier solicitud nueva al trabajador. Al finalizar se destruyen las vistas Dashboard y Gestión para descartar datos, selección y editores anteriores; se reconstruyen en la siguiente visita. Así, un ID que represente a otra persona en el respaldo nunca recibe una operación originada en una selección anterior. Si falla la restauración, se retira la barrera y se informa del problema.

`test_restore_blocks_stale_customer_actions` reproduce dos carteras con el mismo ID y distintos clientes. Detiene temporalmente la restauración e intenta navegar y borrar con la selección anterior; comprueba el rechazo y la conservación del cliente restaurado. `test_failed_initialization_keeps_operations_disabled` comprueba la barrera cuando falla la validación de arranque.

`display_datetime(value)` en `ui/theme.py` interpreta las marcas persistidas sin zona como UTC y presenta día, mes, año y hora en la zona local del equipo. Se usa en actividad y tabla; las fechas almacenadas y exportadas conservan su representación original.

`tools/benchmark.py` prepara 10.000 clientes ficticios en un directorio temporal y mide llamadas completas a `list_clients`. `tools/verify_distribution.py` ejecuta las tres variantes en carpetas temporales independientes, copiando únicamente `main.py` o el ejecutable para comprobar su autonomía. `tools/package_release.py` prepara la entrega con una lista explícita de archivos y excluye bases, entornos virtuales y registros de uso.
