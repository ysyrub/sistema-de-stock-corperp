# Validación de Nexus CRM Enterprise 2.4.0

Verificación realizada el **27 de septiembre de 2026** sobre Windows 10, compilación 19045, x64, Python 3.12.10, SQLite 3.49.1 y las dependencias fijadas en `requirements.txt`.

## Resultado de las comprobaciones

| Comprobación | Resultado observado |
| --- | --- |
| Pruebas del núcleo y recuperación | 15 aprobadas. |
| Pruebas de interfaz y bloqueo de sesión | 4 aprobadas, utilizando ventanas Tk reales. |
| Suite completa | **19 pruebas aprobadas en 7,127 segundos**. |
| Comentarios y firmas | `tools/check_source.py` no encontró líneas de código sin comentario, funciones declaradas sin tipos de argumentos/retorno ni llamadas SQL en controlador o vistas. |
| Dependencias | `pip check`: sin requisitos incompatibles. |
| Sintaxis | Compilación de app, main, core, ui, tools y tests completada. |
| Edición modular | `app.py --smoke-test` abrió Dashboard, Registro, Gestión y Mantenimiento sin errores. |
| Edición autónoma | Se copió únicamente `main.py` a otra carpeta; abrió las cuatro vistas con las dependencias del entorno y sin paquetes locales del proyecto. |
| Ejecutable Windows | Se copió únicamente el `.exe` a otra carpeta; abrió las cuatro vistas y terminó sin errores. |
| Tipo de ejecutable | PE x64 (`0x8664`), subsistema gráfico Windows (`2`), sin consola. |

Las excepciones de duplicidad, archivo corrupto y auditoría fallida que aparecen en registros de prueba son fallos inducidos deliberadamente: las aserciones comprueban que se rechacen sin dejar cambios parciales. No representan errores inesperados de la suite.

## Qué cubren las pruebas

- Creación automática, WAL, índices y relación de borrado en cascada.
- Alta, consulta, modificación, eliminación y actualización de métricas.
- Duplicidad de correo con distintas mayúsculas, entradas inválidas, importes no finitos y búsqueda con texto SQL literal.
- Reversión del alta completa cuando no puede escribirse la auditoría.
- Códigos únicos durante altas concurrentes.
- CSV filtrado con neutralización de fórmulas y JSON con Unicode y valores originales.
- Respaldo con datos confirmados todavía presentes en WAL y un lector externo abierto.
- Recuperación de una copia, copia preventiva restaurable y rechazo de archivos corruptos, estructuras ajenas, disparadores externos o versiones futuras.
- Conservación de las secuencias AUTOINCREMENT después de eliminar sus identificadores más altos y restaurar.
- Recorrido gráfico de alta, duplicado sin perder el borrador, búsqueda, edición, exportación, backup, restauración confirmada/cancelada y eliminación confirmada/cancelada.
- Barrera de mantenimiento frente a acciones obsoletas sobre un ID reutilizado por otra cartera.
- Bloqueo de todas las acciones cuando falla la validación inicial de la base.
- Una sola sesión Nexus por carpeta de datos y liberación del bloqueo al salir.

Los selectores de archivos se sustituyen en las pruebas por destinos temporales conocidos. Los formularios, botones, modales, cola de trabajo, SQLite y serializadores utilizados son los de producción. La comprobación del ejecutable es de arranque y navegación; el recorrido CRUD completo se ejecutó sobre la edición modular de esos mismos fuentes. No se realizó una certificación en una máquina limpia sin Python ni en otras versiones de Windows.

## Rendimiento medido

Se crearon **10.000 clientes sintéticos** en una base temporal. Cada escenario tuvo una ejecución de calentamiento y **25 muestras**. Los tiempos incluyen abrir la conexión, ejecutar la consulta, recuperar y convertir todos los resultados. No incluyen el debounce de 250 ms ni el dibujo de widgets.

| Escenario | Filas devueltas | Mediana | Percentil 95 | Máximo |
| --- | ---: | ---: | ---: | ---: |
| Fragmento selectivo de correo | 1 | 4,197 ms | 4,723 ms | 4,823 ms |
| Empresa y categoría VIP | 277 | 3,629 ms | 4,028 ms | 4,050 ms |
| Búsqueda sin coincidencias | 0 | 4,034 ms | 4,413 ms | 4,760 ms |
| Listado completo sin filtro | 10.000 | 33,177 ms | 36,111 ms | 36,432 ms |

Las búsquedas selectivas medidas cumplieron el objetivo de 10 ms en esta máquina. **No se garantiza ese límite para cualquier consulta o volumen**: un patrón de fragmento puede recorrer filas y materializar miles de resultados cuesta más. La vista dibuja hasta 100 filas por página, pero la consulta conserva en memoria todas las coincidencias. Las operaciones de disco se ejecutan fuera del hilo gráfico.

## Repetir las verificaciones

Desde la carpeta del proyecto, en PowerShell:

```powershell
# Revisa las convenciones de comentarios, firmas, sintaxis y separación de SQL.
.\venv\Scripts\python.exe tools\check_source.py
# Habilita explícitamente las pruebas que abren ventanas nativas sobre datos temporales.
$env:NEXUS_GUI_TEST = '1'
# Ejecuta pruebas de negocio, recuperación e interfaz sin utilizar la cartera de producción.
.\venv\Scripts\python.exe -m unittest discover -s tests -v
# Comprueba app.py, main.py y el ejecutable en directorios aislados con bases nuevas.
.\venv\Scripts\python.exe tools\verify_distribution.py
# Repite las mediciones sobre diez mil registros sintéticos que se eliminan al terminar.
.\venv\Scripts\python.exe tools\benchmark.py
# Retira la opción gráfica únicamente de la terminal actual.
Remove-Item Env:NEXUS_GUI_TEST
```

Si todavía no compiló el ejecutable, `tools/verify_distribution.py --source-only` verifica únicamente las dos versiones Python. La construcción se explica en la [guía de distribución](DISTRIBUCION_WINDOWS.md).

## Revisión visual

Se inspeccionaron capturas reales a 1280 × 768 y del formulario a 1024 × 600. Los formularios tienen desplazamiento, las acciones permanecen visibles y la tabla ofrece ambas barras de desplazamiento oscuras. Los datos mostrados son ficticios y no se incluyen en la base de producción.

![Dashboard con un cliente ficticio](screenshots/dashboard.png)

![Formulario de registro](screenshots/registro.png)

![Gestión con búsqueda y tabla nativa](screenshots/gestion.png)

![Mantenimiento de SQLite](screenshots/mantenimiento.png)

![Formulario en la resolución mínima](screenshots/minimo.png)

## Lista de entrega

- [x] Código completo modular y `main.py` autónomo, sin bloques de implementación pendientes.
- [x] Líneas de código Python comentadas en español y firmas tipadas; el comprobador no sustituye un análisis estático exhaustivo de tipos.
- [x] CustomTkinter oscuro, navegación lateral y cuatro pantallas funcionales.
- [x] SQLite creado automáticamente, WAL, claves foráneas y transacciones auditadas.
- [x] CRUD, búsqueda, filtros, CSV/JSON, respaldo y restauración.
- [x] Manual, flujo de datos, clases/métodos y guía para añadir campos.
- [x] Procedimiento PyInstaller y ejecutable Windows compilado y comprobado.

La entrega es local, sin autenticación de operadores, cifrado de la base, firma digital comercial ni instalador de actualizaciones. Los respaldos contienen los datos completos; el control de acceso depende de la cuenta y los permisos del sistema operativo.
