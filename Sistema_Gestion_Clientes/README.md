# NEXUS CRM · Enterprise 2.4.0

Aplicación de escritorio nativa para administrar una cartera de clientes en una sola computadora. Python, CustomTkinter y SQLite proporcionan formularios, búsqueda, edición, métricas, exportación y respaldos sin servidores ni servicios externos.

La interfaz utiliza un tema oscuro, acento púrpura, navegación lateral permanente y paneles adaptables. Se abre a 1280 × 768 píxeles y admite un mínimo de 1024 × 600. Las operaciones de datos se ejecutan fuera del hilo gráfico para conservar la respuesta de la ventana.

## Empezar

Si dispone del producto compilado en Windows, abra **`dist/NexusCRM_Enterprise.exe`**. Sus clientes se guardan en la carpeta personal de NexusCRM; no se almacenan dentro del ejecutable.

Para ejecutar desde los archivos fuente, abra PowerShell en esta carpeta:

```powershell
# Crea un entorno Python independiente para las dependencias exactas de este proyecto.
python -m venv venv
# Instala las versiones fijadas sin depender de la activación de scripts de PowerShell.
.\venv\Scripts\python.exe -m pip install -r requirements.txt
# Abre la aplicación modular y crea automáticamente su base de datos local si no existe.
.\venv\Scripts\python.exe app.py
```

La alternativa **`main.py`** reúne las mismas capas en un solo archivo. Requiere las mismas dependencias Python cuando se ejecuta desde fuente. El código completo se encuentra en los archivos entregados; las guías explican su uso y organización sin duplicar miles de líneas.

## Funciones incluidas

- **Inicio:** total de clientes, activos e inactivos, presupuesto VIP/Corporativo, altas recientes y las cinco últimas actividades.
- **Registro:** datos de contacto, empresa, categoría, presupuesto, estado y dirección, con validación de campos y correo único.
- **Gestión:** búsqueda mientras se escribe, filtro por categoría, páginas de 100 filas, edición por doble clic, eliminación confirmada y exportación completa del resultado filtrado a CSV o JSON.
- **Mantenimiento:** respaldo consistente de SQLite, restauración validada y copia preventiva antes de reemplazar datos.
- **Diagnóstico:** errores registrados en `error_log.txt`, avisos comprensibles y cierre que espera los trabajos pendientes.

Las categorías son Standard, VIP, Corporativo y Frecuente. Los estados son Activo, Inactivo y En Espera. El código de cliente, el identificador y las fechas se gestionan automáticamente.

## Guías

| Documento | Contenido |
| --- | --- |
| [Manual de usuario](docs/MANUAL_USUARIO.md) | Seis pasos para empezar, campos del formulario, búsqueda, edición, eliminación y respaldos. |
| [Arquitectura](docs/ARQUITECTURA.md) | Flujo ASCII, capas, esquema relacional, clases, métodos y decisiones de integridad. |
| [Mantenimiento](docs/MANTENIMIENTO.md) | Procedimiento preciso para incorporar campos y mantener las dos versiones del programa. |
| [Distribución Windows](docs/DISTRIBUCION_WINDOWS.md) | Entorno virtual, CMD/PowerShell, versiones, pruebas previas, PyInstaller y ubicación de datos. |
| [Validación de la entrega](docs/VALIDACION.md) | Pruebas ejecutadas, comprobación del binario, rendimiento medido y capturas reales. |
| [Validación de la entrega](docs/VALIDACION.md) | Resultados observados, pruebas del ejecutable y evidencias visuales. |

## Organización del proyecto

```text
Sistema_Gestion_Clientes/
├── app.py                         Punto de entrada y coordinación de la aplicación
├── main.py                        Edición monolítica generada a partir de los módulos
├── requirements.txt               Dependencias con versiones fijas
├── README.md                      Presentación y acceso a las guías
├── core/
│   ├── __init__.py                 Identificación del paquete
│   ├── database.py                 Conexiones, transacciones, consultas y respaldos
│   ├── repository.py               Consultas de clientes, métricas y auditoría
│   ├── controller.py               Mediación entre formularios y operaciones de datos
│   ├── validators.py               Normalización y validación de los campos
│   ├── exporter.py                 Exportación CSV y JSON
│   └── errors.py                   Errores comprensibles para la interfaz
├── ui/
│   ├── __init__.py                 Identificación del paquete gráfico
│   ├── theme.py                    Colores, tipografía y constructores comunes
│   ├── sidebar.py                  Marca, navegación y estado de conexión
│   ├── views/
│   │   ├── __init__.py             Identificación del paquete de pantallas
│   │   ├── dashboard_view.py       Métricas y actividad reciente
│   │   ├── register_view.py        Alta de clientes
│   │   ├── manage_view.py          Búsqueda, tabla, edición y eliminación
│   │   └── settings_view.py        Respaldo y restauración
│   └── components/
│       ├── __init__.py             Identificación del paquete de componentes
│       ├── client_form.py          Formulario compartido por alta y edición
│       ├── custom_table.py         Tabla oscura con desplazamiento
│       └── dialogs.py              Modales de confirmación e información
├── assets/
│   ├── icon.ico                   Icono del ejecutable
│   └── icons/                     Recursos gráficos de la marca
├── database/
│   └── clientes.db                Creación automática al ejecutar desde fuente
├── tools/                         Generación monolítica y herramientas de verificación
├── tests/                         Pruebas de comportamiento e integridad
└── docs/                          Manual y documentación técnica
```

`venv/`, `build/` y `dist/` aparecen al preparar el entorno y compilar. Los archivos auxiliares de SQLite pueden existir mientras se utiliza la aplicación.

## Integridad de los datos

SQLite se inicializa con WAL y claves foráneas activas. Las escrituras usan transacciones y consultas parametrizadas; los cambios de clientes y sus actividades se guardan juntos. Correo y código son únicos. Las restricciones SQL complementan la validación del formulario.

La relación `historial_actividades → clientes` conserva la regla solicitada `ON DELETE CASCADE`. Para que una eliminación no borre su propia evidencia, el programa guarda una referencia independiente en `auditoria_eliminaciones`. La lista de actividad reciente combina ambas fuentes. Esta auditoría local no sustituye un registro externo inalterable.

Un respaldo utiliza la API de copia de SQLite para incluir los cambios confirmados aunque WAL esté activo. La restauración verifica el archivo antes de usarlo y conserva una copia preventiva. CSV y JSON exportan una lista de clientes; no sustituyen ese respaldo restaurable.

## Alcance y límites

El funcionamiento habitual es local, con un archivo de datos por instalación o usuario del sistema operativo. No incluye inicio de sesión, sincronización remota ni cifrado de base de datos. Los permisos de las carpetas y la protección de los respaldos corresponden al entorno donde se instala.

Una misma carpeta de datos admite una sesión de Nexus CRM a la vez. El bloqueo se libera al salir, también si el proceso termina inesperadamente. Esta exclusividad protege especialmente la sustitución del archivo durante una restauración.

Los índices ayudan con consultas compatibles con ellos. Buscar fragmentos mediante `LIKE '%texto%'` puede recorrer filas y no permite prometer menos de 10 ms en cualquier equipo o tamaño de cartera. La búsqueda aplica una espera breve de 250 ms entre pulsaciones, limita el dibujo a 100 filas por página y se ejecuta en el trabajador de datos. El tiempo de respuesta visual incluye esa espera y el renderizado, además de la consulta.

La paginación actual es visual: el conjunto filtrado se obtiene completo y se conserva en memoria. Las carteras que requieran limitar también la lectura y la memoria necesitarán una evolución a paginación SQL o búsqueda especializada, según mediciones representativas de su uso.

El presupuesto utiliza `REAL`, como solicita el esquema, y representa un estimado. La aplicación no realiza contabilidad, facturación ni conversión de divisas. Use una misma moneda en toda la cartera para interpretar los totales.
