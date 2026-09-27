# Habilitamos tipos diferidos para las estructuras utilizadas durante la generación.
from __future__ import annotations
import ast  # Inspeccionamos dependencias internas sin ejecutar la aplicación ni abrir su base de datos.
from pathlib import Path  # Localizamos el proyecto desde el propio generador.
from typing import Any  # Representamos los nodos heterogéneos del árbol sintáctico.

def build_monolith() -> Path:  # Generamos código Python plano con todas las capas y sin imports locales.
    root: Path = Path(__file__).resolve().parents[1]  # Resolvemos la carpeta del proyecto independientemente de la terminal.
    modules: dict[str, Path] = {}  # Relacionamos nombres de módulo con sus archivos fuente.
    folder: str  # Declaramos el tipo del grupo de módulos que recorreremos.
    path: Path  # Declaramos el tipo de cada ruta descubierta.
    for folder in ("core", "ui"):  # Incluimos únicamente las capas de la aplicación y excluimos pruebas y herramientas.
        for path in sorted((root / folder).rglob("*.py")):  # Descubrimos todos los módulos para evitar una lista manual desactualizada.
            if path.name != "__init__.py":  # Los marcadores de paquete no contienen comportamiento que deba copiarse.
                modules[".".join(path.relative_to(root).with_suffix("").parts)] = path  # Convertimos cada ruta a su nombre de importación.
    modules["app"] = root / "app.py"  # Incluimos el punto de entrada al final del orden de dependencias.
    visited: set[str] = set()  # Evitamos insertar dos veces una misma capa compartida.
    active: set[str] = set()  # Detectamos ciclos de importación antes de producir un archivo incompleto.
    sections: list[str] = ["# Versión autónoma generada desde las capas verificadas; conserva sus clases y comentarios.\nfrom __future__ import annotations  # Diferimos tipos para conservar las referencias entre capas.\n"]  # Conservamos una única directiva futura en la cabecera.
    symbols: dict[str, str] = {}  # Detectamos nombres de clases o funciones que colisionarían al combinar módulos.

    def visit(name: str) -> None:  # Añadimos primero las dependencias de cada módulo para resolver sus referencias.
        if name in visited:  # Reutilizamos dependencias que ya se copiaron.
            return  # Evitamos duplicar definiciones.
        if name in active:  # Identificamos una dependencia circular explícitamente.
            raise ValueError("Dependencia circular: " + name)  # Detenemos la generación con un diagnóstico accionable.
        active.add(name)  # Marcamos el módulo mientras resolvemos su contenido.
        source: str = modules[name].read_text(encoding="utf-8-sig")  # Leemos la fuente original conservando todos sus comentarios.
        tree: ast.Module = ast.parse(source)  # Analizamos sintaxis e importaciones sin ejecutar código.
        excluded: set[int] = set()  # Identificamos solo las líneas de imports que dejan de ser necesarias.
        node: Any  # Declaramos el tipo flexible de los nodos de importación y definición.
        for node in ast.walk(tree):  # Incluimos también importaciones locales dentro de métodos.
            if isinstance(node, ast.ImportFrom) and node.module is not None:  # Inspeccionamos dependencias con nombres explícitos.
                if node.module in modules:  # Reconocemos una capa que estará incluida como código plano.
                    visit(node.module)  # Resolvemos y copiamos esa capa antes de la actual.
                    excluded.update(range(node.lineno, node.end_lineno + 1))  # Retiramos únicamente su importación interna.
                elif node.module == "__future__":  # La directiva futura ya aparece en la cabecera del monolito.
                    excluded.update(range(node.lineno, node.end_lineno + 1))  # Evitamos directivas futuras fuera de la primera posición.
        for node in tree.body:  # Verificamos las definiciones globales que compartirán espacio de nombres.
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):  # Solo las definiciones públicas o auxiliares pueden colisionar aquí.
                if node.name in symbols:  # Rechazamos sobrescrituras silenciosas entre capas.
                    raise ValueError(f"Nombre duplicado {node.name}: {symbols[node.name]} y {name}")  # Informamos los módulos que necesitan nombres distintos.
                symbols[node.name] = name  # Registramos el propietario de cada definición.
        sections.append("\n# Capa integrada desde " + name + ": código completo sin dependencia del paquete original.\n")  # Conservamos una frontera legible entre responsabilidades.
        sections.append("\n".join(line for number, line in enumerate(source.splitlines(), 1) if number not in excluded) + "\n")  # Copiamos íntegra la implementación y los comentarios de cada capa.
        active.remove(name)  # Finalizamos la visita a esta dependencia.
        visited.add(name)  # Impedimos posteriores inserciones duplicadas.

    visit("app")  # Recorremos exactamente el conjunto de capas que utiliza la aplicación.
    result: str = "\n".join(sections)  # Componemos un archivo legible sin cargas dinámicas ni archivos ocultos.
    compile(result, "main.py", "exec")  # Verificamos su sintaxis antes de escribir el resultado distribuible.
    destination: Path = root / "main.py"  # Elegimos el nombre autónomo solicitado por el usuario.
    destination.write_text(result, encoding="utf-8")  # Guardamos la implementación completa junto al punto de entrada modular.
    return destination  # Permitimos a otras herramientas registrar el resultado generado.

if __name__ == "__main__":  # Ejecutamos el generador solo cuando se solicita desde la terminal.
    print(build_monolith())  # Mostramos la ruta concreta del archivo que acaba de verificarse.
