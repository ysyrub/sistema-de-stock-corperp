# Diferimos los tipos para analizar rendimiento sin añadir dependencias externas.
from __future__ import annotations
import json  # Emitimos mediciones verificables como datos estructurados.
import platform  # Registramos el entorno que da contexto a los tiempos observados.
import statistics  # Resumimos varias muestras para reducir la influencia de una sola ejecución.
import sys  # Permitimos importar las capas del proyecto al ejecutar esta herramienta desde tools.
import tempfile  # Aislamos la carga sintética de los clientes reales.
import time  # Medimos duración con un reloj de alta resolución.
from pathlib import Path  # Construimos rutas locales independientes de la terminal.
from typing import Any  # Representamos resultados con etiquetas y medidas numéricas.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # Hacemos visible únicamente la raíz de este proyecto para sus importaciones.
from core.controller import CRMController  # Medimos el camino completo de lectura utilizado por la interfaz.
from core.database import Database  # Generamos un archivo temporal con los mismos índices y pragmas del producto.

def benchmark() -> dict[str, Any]:  # Comparamos búsquedas concretas sobre diez mil clientes sintéticos.
    result: dict[str, Any] = {"python": platform.python_version(), "platform": platform.platform(), "clients": 10000, "samples": 25, "queries": {}}  # Documentamos el alcance exacto de las mediciones.
    with tempfile.TemporaryDirectory(prefix="nexus_benchmark_") as temporary:  # Garantizamos que no se conserven datos sintéticos en producción.
        database: Database = Database(Path(temporary) / "clientes.db")  # Elegimos almacenamiento local temporal con la estructura real.
        database.initialize()  # Creamos tablas, índices y configuración WAL antes de cargar datos.
        with database.connection(write=True) as connection:  # Insertamos la carga sintética en una única transacción de preparación.
            connection.executemany("INSERT INTO clientes(codigo_cliente,nombre,apellido,correo,telefono,empresa,categoria,presupuesto_estimado) VALUES (?,?,?,?,?,?,?,?)", ((f"BENCH-{index}", "María", "González", f"cliente{index}@example.com", "0981123456", f"Empresa {index}", "VIP" if index % 4 == 0 else "Standard", 100.0) for index in range(10000)))  # Generamos registros únicos con una distribución conocida de categorías.
        controller: CRMController = CRMController(database)  # Incluimos apertura, consulta y conversión de filas en los tiempos registrados.
        label: str  # Declaramos la etiqueta de cada escenario de búsqueda.
        search: str  # Declaramos el término literal consultado en cada escenario.
        category: str  # Declaramos el filtro de categoría que acompaña al término.
        for label, search, category in (("correo_selectivo", "cliente9876@", "Todas"), ("empresa_y_categoria", "Empresa 9", "VIP"), ("sin_resultados", "inexistente", "Todas"), ("listado_completo", "", "Todas")):  # Incluimos consultas selectivas y un caso que materializa todas las filas.
            timings: list[float] = []  # Conservamos cada duración observada para calcular mediana y percentil.
            matches: int = 0  # Registramos el volumen devuelto para interpretar el coste real.
            iteration: int  # Declaramos el índice de muestra que se repetirá bajo las mismas condiciones.
            for iteration in range(26):  # Reservamos una ejecución inicial para calentar cachés del sistema.
                started: float = time.perf_counter()  # Iniciamos la medición inmediatamente antes de la llamada pública.
                matches = len(controller.list_clients(search, category))  # Recuperamos y materializamos todos los resultados como hace la aplicación.
                elapsed: float = (time.perf_counter() - started) * 1000  # Expresamos el intervalo en milisegundos.
                if iteration:  # Excluimos únicamente la muestra de calentamiento anunciada.
                    timings.append(elapsed)  # Conservamos las otras veinticinco ejecuciones reales.
            result["queries"][label] = {"matches": matches, "median_ms": round(statistics.median(timings), 3), "p95_ms": round(sorted(timings)[23], 3), "max_ms": round(max(timings), 3)}  # Comunicamos tendencia central y variación sin garantizar límites universales.
    return result  # Entregamos mediciones reproducibles de esta máquina y este conjunto de datos.

if __name__ == "__main__":  # Permitimos repetir la evaluación en otras computadoras sin editar el programa.
    print(json.dumps(benchmark(), ensure_ascii=False, indent=2))  # Publicamos los resultados para su revisión o archivo en documentación.
