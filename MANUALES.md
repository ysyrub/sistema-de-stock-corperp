# Sistema de Stock CorpERP - Manuales Operativos

Este proyecto implementa el sistema de stock, POS y despacho CorpERP como aplicacion web cliente-servidor en `C:\Users\Admin\Documents\proyecto1`.

## Manual A: Ejecucion completa en entorno local

1. Abre PowerShell en `C:\Users\Admin\Documents\proyecto1\backend`.
2. Crea un entorno virtual si tu equipo tiene Python instalado:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Instala dependencias:
   ```powershell
   pip install -r requirements.txt
   ```
4. Levanta el backend Flask:
   ```powershell
   python app.py
   ```
5. Abre `http://127.0.0.1:5000` en Chrome. Flask servira el frontend y el API desde el mismo origen.
6. Prueba el POS con estos codigos:
   - `7501055310012`
   - `7501234567890`
   - `7790895000997`
7. Procesa una venta. Si el pago es `EFECTIVO`, `TARJETA` o `TRANSFERENCIA`, el ticket de retiro queda `AUTORIZADO_PAGADO`; si eliges `CREDITO`, queda `PENDIENTE_PAGO`.
8. En el modulo Logistica prueba:
   - Autorizado demo: `RET-1001-PAGADO`
   - Retenido demo: `RET-1002-PENDIENTE`

### Uso con XAMPP/MySQL

1. Abre XAMPP Control Panel.
2. Inicia `Apache` y `MySQL`.
3. En Chrome entra a `http://localhost/phpmyadmin`.
4. Haz clic en la pestaña `SQL`.
5. Copia el contenido de `C:\Users\Admin\Documents\proyecto1\backend\database.sql`.
6. Pegalo en el editor SQL y pulsa `Continuar` o `Go`.
7. En PowerShell, antes de ejecutar Flask, configura las variables:
   ```powershell
   $env:CORPERP_DB_ENGINE="mysql"
   $env:CORPERP_DB_HOST="127.0.0.1"
   $env:CORPERP_DB_PORT="3306"
   $env:CORPERP_DB_USER="root"
   $env:CORPERP_DB_PASSWORD=""
   $env:CORPERP_DB_NAME="corperp"
   python app.py
   ```

## Manual B: Publicacion en GitHub desde Chrome

1. Abre Chrome y entra a `https://github.com`.
2. Inicia sesion con tu cuenta.
3. Pulsa el boton `+` en la esquina superior derecha.
4. Elige `New repository`.
5. Escribe un nombre como `corperp-fundamento-core`.
6. Selecciona `Private` o `Public` segun tu preferencia.
7. Pulsa `Create repository`.
8. En la pagina del repositorio, pulsa `uploading an existing file`.
9. Abre el Explorador de Windows en `C:\Users\Admin\Documents\proyecto1`.
10. Arrastra las carpetas `backend`, `frontend` y el archivo `MANUALES.md` hacia la ventana de Chrome.
11. Espera a que GitHub termine la carga.
12. En el campo de mensaje escribe `Initial Sistema de Stock CorpERP`.
13. Pulsa `Commit changes`.

## Manual C: Despliegue completo en Vercel y Render

### Frontend en Vercel

1. Entra a `https://vercel.com` con Chrome.
2. Pulsa `Add New...` y luego `Project`.
3. Importa el repositorio de GitHub creado para Sistema de Stock CorpERP.
4. En `Root Directory` selecciona `frontend`.
5. Deja el framework como `Other`.
6. No configures comando de build; el frontend es estatico.
7. Pulsa `Deploy`.
8. Cuando Render entregue la URL del backend, abre la app en Vercel, escribe esa URL en el campo `API` y pulsa `Guardar`.

### Backend en Render

1. Entra a `https://render.com` con Chrome.
2. Pulsa `New +` y elige `Web Service`.
3. Conecta el repositorio de GitHub.
4. Configura:
   - Root Directory: raiz del repositorio.
   - Runtime: Python.
   - Build Command: `pip install -r backend/requirements.txt`
   - Start Command: `gunicorn backend.app:app`
5. Para SQLite demo no necesitas variables extra, aunque Render puede reiniciar el archivo de datos en despliegues.
6. Para MySQL de produccion configura estas variables:
   - `CORPERP_DB_ENGINE=mysql`
   - `CORPERP_DB_HOST=host-de-tu-base`
   - `CORPERP_DB_PORT=3306`
   - `CORPERP_DB_USER=usuario`
   - `CORPERP_DB_PASSWORD=clave`
   - `CORPERP_DB_NAME=corperp`
7. Pulsa `Create Web Service`.
8. Copia la URL publica del backend y usala como API Base en el frontend.

## Notas de auditoria

- `financial_kardex` es tratado como bitacora inmutable desde la aplicacion.
- Las correcciones de stock deben hacerse como nuevos movimientos de tipo `AJUSTE_AUDITADO`.
- El precio cobrado se congela en `pos_sales_detail.frozen_sale_price`.
- La logistica puede actualizar `estado_entrega` porque no forma parte de la bitacora fisica inmutable.
