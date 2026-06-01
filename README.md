# Sistema de Stock CorpERP

Aplicacion web de inventario, POS, Kardex y despacho para el primer ciclo operativo de CorpERP.

## Modulos

- POS web con escaneo por codigo de barras.
- Stock con Kardex financiero inmutable.
- Tickets de factura, POS, retiro y despacho mediante `@media print`.
- Logistica con bloqueo de paquetes pendientes de pago.
- Backend Flask con SQLite local por defecto y soporte MySQL por variables de entorno.

## Ejecucion local

```powershell
cd C:\Users\Admin\Documents\proyecto1
.\iniciar_corperp.bat
```

Luego abre `http://127.0.0.1:5000`.

## Backend

```powershell
cd backend
.\.venv\Scripts\python.exe app.py
```

## Codigos demo

- Producto: `7501055310012`
- Producto: `7501234567890`
- Producto: `7790895000997`
- Retiro autorizado: `RET-1001-PAGADO`
- Retiro retenido: `RET-1002-PENDIENTE`

## Despliegue sugerido

- Render para backend Python.
- Vercel para frontend estatico.
- GitHub como repositorio fuente.
