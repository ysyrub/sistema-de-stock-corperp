# Manual de usuario · Nexus CRM Enterprise

Esta guía acompaña el trabajo diario: guardar los datos de sus clientes, encontrarlos con rapidez, corregirlos y protegerlos con copias de seguridad. Todo se guarda en su computadora. No necesita una cuenta de acceso ni conexión a Internet para utilizar el programa.

## Paso 1. Apertura e inicio

Si recibió el programa listo para Windows, abra `NexusCRM_Enterprise.exe` con doble clic. La primera apertura puede tardar unos segundos. Aparecerá una ventana oscura con el nombre **NEXUS CRM** a la izquierda y el panel de inicio a la derecha.

El programa prepara automáticamente el lugar donde guardará los clientes. Si todavía no ha cargado ninguno, verá contadores en cero y una lista de actividad vacía. Esto es normal: sus datos se mostrarán cuando guarde el primer cliente.

Si aparece un aviso de que Nexus CRM ya está abierto, busque la otra ventana en la barra de tareas. El programa permite una sola ventana principal a la vez para la misma cartera de clientes.

Si recibió los archivos del proyecto, la persona que lo instala debe seguir la [guía de instalación y distribución](DISTRIBUCION_WINDOWS.md). Una vez instalado, se abre desde `app.py`; también se incluye `main.py` como alternativa de un único archivo de código.

Puede ampliar la ventana, maximizarla o reducirla hasta el tamaño mínimo permitido. Al terminar, use **Salir del Sistema** o la cruz de la ventana y confirme el cierre. Espere a que termine una operación de guardado o respaldo antes de apagar la computadora.

## Paso 2. Reconocimiento del panel

La barra lateral permanece visible para que pueda cambiar de tarea sin perderse. El botón resaltado muestra la pantalla en la que se encuentra.

| Botón | Para qué sirve |
| --- | --- |
| **Dashboard / Inicio** | Consultar el resumen de clientes y las últimas actividades. |
| **Registrar Cliente** | Crear una ficha nueva. |
| **Gestión de Clientes** | Buscar, filtrar, editar, eliminar y exportar fichas. |
| **Mantenimiento y BD** | Crear copias de seguridad y recuperar una copia anterior. |
| **Salir del Sistema** | Cerrar el programa después de confirmar. |

En la parte inferior se indica si el archivo de datos está conectado. Las palabras “WAL Mode” describen la forma en que el programa guarda los cambios; no necesita configurar nada.

El panel de inicio contiene cuatro tarjetas:

1. **Total de clientes:** cuántas fichas existen actualmente.
2. **Activos e inactivos:** distribución del estado de sus clientes. Los clientes en espera conservan su estado propio.
3. **Presupuesto VIP / Corporativo:** suma de los presupuestos de esas dos categorías; no representa ingresos cobrados.
4. **Altas de los últimos 30 días:** clientes registrados recientemente que siguen en el sistema.

Debajo verá las cinco actividades más recientes. Las altas, las modificaciones y las eliminaciones dejan una referencia para revisar qué ocurrió. El programa no tiene cuentas de usuario; ese registro no identifica a una persona que haya iniciado sesión.

## Paso 3. Registro de un cliente

Abra **Registrar Cliente**. Complete los campos del panel; los obligatorios deben tener información válida para poder guardar.

| Campo | Cómo completarlo | Ejemplo |
| --- | --- | --- |
| **Nombre** | Escriba entre 2 y 80 letras; admite acentos, espacios, guiones y apóstrofes. Es obligatorio. | María José |
| **Apellido** | Escriba uno o varios apellidos, entre 2 y 80 letras y con los mismos separadores del nombre. Es obligatorio. | González López |
| **Correo electrónico** | Escriba una dirección completa y sin espacios. Es obligatorio y debe ser distinta de la de otros clientes. | maria.gonzalez@example.com |
| **Teléfono** | Escriba entre 7 y 15 dígitos. Admite `+` al principio, espacios, guiones y paréntesis. Es obligatorio. | +595 981 123456 |
| **Empresa** | Escriba hasta 120 caracteres. Si lo deja vacío, se guardará como **Particular**. | Estudio Central |
| **Categoría** | Elija **Standard**, **VIP**, **Corporativo** o **Frecuente**, según su forma de clasificar al cliente. | VIP |
| **Presupuesto estimado** | Escriba una cantidad igual o mayor que cero, con hasta 12 cifras enteras y 2 decimales. Admite punto o coma decimal; no use símbolos de moneda ni separadores de miles. Si lo deja vacío, se guarda cero. | 1500.50 |
| **Estado** | Elija el estado que represente la situación actual. **Activo** indica una relación vigente; **Inactivo**, una relación pausada; **En Espera**, una gestión pendiente. | Activo |
| **Dirección** | Puede escribir varias líneas para calle, número, localidad y referencias, hasta 500 caracteres. Es opcional. | Av. Central 123, Asunción |

No es necesario inventar un código ni escribir una fecha. El programa genera el **código de cliente**, el identificador y la fecha de registro al guardar.

Revise el correo y el teléfono antes de pulsar **Guardar Cliente**. El programa comprueba los campos y, si encuentra un problema, explica qué debe corregir. La comprobación del correo revisa su formato; no envía mensajes ni confirma que la casilla exista.

Al guardar correctamente verá una notificación de éxito. La ficha queda registrada y el formulario vuelve a estar listo para un nuevo cliente. Si el correo ya está registrado, abra **Gestión de Clientes** y busque la ficha existente para corregirla o actualizarla.

**Limpiar Formulario** vacía lo que esté escribiendo y restablece las opciones iniciales. Úselo cuando desee empezar de nuevo. Limpiar el formulario no borra clientes que ya haya guardado.

El presupuesto se maneja como una cantidad numérica, sin conversión entre monedas. Mantenga la misma moneda en todos sus registros para que los totales del panel tengan sentido.

## Paso 4. Búsqueda y edición

Abra **Gestión de Clientes**. En el cuadro de búsqueda escriba parte del nombre, apellido, correo, empresa o código. La lista se actualiza mientras escribe, tras una breve pausa. Borre el texto para volver a una búsqueda general.

El desplegable de categoría permite mostrar solamente **VIP**, **Corporativo**, **Frecuente** o **Standard**. Puede combinar una búsqueda con una categoría; ambas condiciones se aplican a la vez. Vuelva a **Todas** para retirar ese filtro.

La tabla muestra identificador, código, nombre completo, correo, teléfono, empresa, categoría, estado y fecha de registro. Si una columna queda fuera de la ventana, use la barra de desplazamiento horizontal de la parte inferior. La barra vertical permite recorrer las filas visibles.

La lista se organiza en páginas de hasta 100 clientes. El contador indica cuántos resultados coinciden con sus filtros y qué página está viendo. Use los botones de página anterior y siguiente para recorrerlos. Al cambiar la búsqueda o la categoría, la lista vuelve a la primera página.

Para modificar una ficha:

1. Encuentre el cliente y haga doble clic sobre su fila. También puede seleccionarla una vez y pulsar **Editar Seleccionado**.
2. Se abrirá una ventana con los datos actuales. Cambie únicamente los campos necesarios.
3. Pulse el botón para guardar los cambios y espere la confirmación.
4. La tabla mostrará la información actualizada. Si cambia un dato usado en el filtro, es posible que la ficha deje de aparecer hasta que cambie la búsqueda.

Si cierra la ventana de edición sin guardar, los cambios que estaba escribiendo no se aplican. El código y la fecha original se conservan al editar; el programa actualiza la fecha de la última modificación.

### Exportar una lista

Use la opción de exportar y elija **CSV** o **JSON**, según lo que necesite. Seleccione dónde guardar el archivo y confirme su nombre. La exportación incluye los clientes que coinciden con la búsqueda y la categoría actuales, aunque no estén todos visibles en la pantalla.

CSV es práctico para revisar información en una hoja de cálculo. JSON resulta útil cuando otra herramienta solicita ese formato. Si su hoja de cálculo pregunta por el separador, seleccione **coma** y la codificación **UTF-8**. Algunos valores que podrían interpretarse como fórmulas se protegen al exportar a CSV.

Una exportación sirve para compartir o consultar una lista. Para recuperar el programa con sus datos completos, use una **copia de seguridad `.db`** del paso 6.

## Paso 5. Eliminación segura

Seleccione una fila en **Gestión de Clientes** y pulse **Eliminar Cliente**. El programa mostrará una advertencia con el cliente elegido. Lea el nombre antes de continuar.

Si pulsa **Cancelar** o cierra la advertencia, la ficha permanece intacta. Si confirma, el cliente se elimina y la lista se actualiza. No hay una papelera desde la que pueda recuperar una ficha individual.

Si lo único que desea es dejar de trabajar con ese cliente por un tiempo, puede editarlo y elegir **Inactivo**, conservando su información. Si decide eliminarlo, es conveniente disponer primero de una copia de seguridad reciente.

La eliminación conserva una referencia de auditoría independiente para saber que ocurrió. Esa referencia no permite restaurar por sí sola la ficha eliminada. Recuperar una copia completa vuelve toda la información al estado que tenía cuando se hizo ese respaldo, incluidas las otras fichas.

## Paso 6. Copias de seguridad

Haga una copia al finalizar una jornada con cambios importantes y antes de eliminar muchos datos, actualizar el programa o restaurar otro archivo. Conserve varias fechas para poder elegir la que necesita.

### Guardar una copia en un pendrive o disco externo

1. Conecte el dispositivo a la computadora.
2. Abra **Mantenimiento y BD** y pulse el botón de crear respaldo.
3. Elija una carpeta del dispositivo en la ventana que aparece.
4. Confirme y espere el aviso de que terminó. El archivo recibe un nombre con fecha y hora, similar a `backup_clientes_20260926_100000.db`.
5. Compruebe que el archivo está en la carpeta elegida y luego retire el dispositivo con la opción de expulsión segura de Windows.

La copia incluye clientes, configuración y registros de actividad. Puede seguir guardándola en otra unidad para protegerse si falla la computadora. Conservar un respaldo únicamente en el mismo disco protege de algunos errores, pero no de la pérdida de ese disco.

### Recuperar una copia anterior

1. Termine cualquier edición abierta y revise cuál es la fecha de la copia que desea recuperar.
2. Abra **Mantenimiento y BD** y pulse el botón de restauración.
3. Seleccione un archivo `.db` creado por Nexus CRM y lea la advertencia.
4. Confirme únicamente si desea reemplazar el conjunto actual de datos por el contenido del respaldo.
5. Espere el resultado. El programa revisa el archivo antes de usarlo y conserva una copia preventiva del estado actual. Si el archivo no es válido, muestra un mensaje y no lo restaura.
6. Compruebe los clientes y las tarjetas del panel una vez terminada la operación.

Mientras se restaura una copia, el menú queda temporalmente deshabilitado para evitar cambios sobre la cartera anterior. Al terminar, vuelva a abrir el panel o la gestión: verá los datos de la copia recuperada. Las horas de la tabla y de la actividad se muestran según la hora local configurada en su computadora.

No use un archivo CSV o JSON en la restauración. Tampoco cambie la extensión de otro archivo para convertirlo en respaldo: cambiar el nombre no cambia su contenido.

### Dónde se guarda la información

La pantalla de mantenimiento muestra la ubicación del archivo activo. En la versión ejecutable de Windows, normalmente está en la carpeta personal de datos de la aplicación: `%LOCALAPPDATA%\NexusCRM\database\clientes.db`.

Para copiar datos use siempre el botón de respaldo. Mientras el programa está abierto, parte de los cambios puede estar en archivos auxiliares; copiar solamente `clientes.db` a mano podría producir una copia incompleta.

## Si algo no sale como esperaba

| Situación | Qué hacer |
| --- | --- |
| No puedo guardar | Lea el aviso, revise los campos obligatorios y compruebe el correo y el presupuesto. |
| El correo ya existe | Busque ese correo en Gestión de Clientes y edite la ficha existente. |
| No encuentro un cliente | Borre la búsqueda, elija Todas y vuelva a buscar por correo o código. |
| La lista está vacía al instalar | Es normal en una instalación nueva. Registre un cliente o restaure su respaldo. |
| No puedo crear un respaldo | Elija una carpeta que permita guardar archivos y compruebe que el disco tenga espacio. |
| El respaldo se rechaza | Seleccione una copia `.db` válida de Nexus CRM. El mensaje indica que ese archivo no puede utilizarse. |
| Aparece un error inesperado | Anote el mensaje y qué estaba haciendo. El archivo `error_log.txt` en la carpeta de datos ayuda a la persona encargada de soporte. |

La información se guarda localmente y los respaldos contienen sus datos de clientes. Guárdelos en dispositivos y carpetas a los que tengan acceso las personas autorizadas de su organización.
