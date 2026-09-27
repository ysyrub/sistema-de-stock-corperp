# Habilitamos anotaciones diferidas para analizar fuentes sin importarlas.
from __future__ import annotations
import ast  # Comprobamos sintaxis y contratos de funciones con el analizador estándar.
import io  # Convertimos fuentes en flujos que entiende el tokenizador de Python.
import tokenize  # Distinguimos comentarios reales de símbolos # dentro de cadenas.
from pathlib import Path  # Limitamos la auditoría a los archivos mantenidos por el proyecto.

def check_source() -> list[str]:  # Verificamos comentario por línea, tipos de funciones y ausencia de SQL en las vistas.
    root: Path = Path(__file__).resolve().parents[1]  # Resolvemos el proyecto desde la herramienta.
    paths: list[Path] = [root / "app.py"] + sorted((root / "core").rglob("*.py")) + sorted((root / "ui").rglob("*.py")) + sorted((root / "tools").glob("*.py")) + sorted((root / "tests").glob("*.py"))  # Excluimos dependencias y archivos generados por terceros.
    if (root / "main.py").exists():  # Incluimos también la entrega autónoma cuando ya se generó.
        paths.append(root / "main.py")  # Exigimos las mismas garantías en ambas formas de ejecución.
    failures: list[str] = []  # Reunimos todos los problemas para corregirlos en una sola revisión.
    path: Path  # Declaramos el tipo de cada archivo inspeccionado.
    for path in paths:  # Recorremos fuentes propias sin ejecutar sus instrucciones.
        source: str = path.read_text(encoding="utf-8-sig")  # Conservamos los comentarios en español con su codificación real.
        tree: ast.Module = ast.parse(source, filename=str(path))  # Rechazamos errores de sintaxis antes de intentar compilar un ejecutable.
        lines: list[str] = source.splitlines()  # Asociamos números de línea con su contenido físico.
        comments: set[int] = {token.start[0] for token in tokenize.generate_tokens(io.StringIO(source).readline) if token.type == tokenize.COMMENT}  # Identificamos comentarios sin confundir textos de colores o expresiones regulares.
        number: int  # Declaramos el índice que utilizaremos en los mensajes de diagnóstico.
        line: str  # Declaramos el contenido de cada línea física del archivo.
        for number, line in enumerate(lines, 1):  # Evaluamos el estándar solicitado de comentario explícito por línea.
            if line.strip() and not line.lstrip().startswith("#") and number not in comments and not (number > 1 and lines[number - 2].lstrip().startswith("#")):  # Admitimos comentarios al lado o inmediatamente antes del código.
                failures.append(f"{path.relative_to(root)}:{number}: falta comentario explicativo")  # Registramos la ubicación exacta que debe documentarse.
        node: ast.AST  # Declaramos el tipo de cada elemento sintáctico inspeccionado.
        for node in ast.walk(tree):  # Revisamos funciones anidadas, callbacks y métodos por igual.
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):  # Aplicamos contratos explícitos a cada función declarada.
                if node.returns is None:  # Exigimos también -> None para métodos que no devuelven datos.
                    failures.append(f"{path.relative_to(root)}:{node.lineno}: falta tipo de retorno")  # Señalamos contratos incompletos.
                argument: ast.arg  # Declaramos el parámetro que se revisará en cada firma.
                for argument in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:  # Cubrimos los estilos ordinarios y exclusivos de paso de argumentos.
                    if argument.arg not in ("self", "cls") and argument.annotation is None:  # Las referencias implícitas de instancia ya tienen el tipo de su clase.
                        failures.append(f"{path.relative_to(root)}:{node.lineno}: falta tipo de {argument.arg}")  # Registramos el parámetro que necesita un contrato.
        if path.parent.name == "ui" or "views" in path.parts or "components" in path.parts or path.name == "controller.py":  # Exigimos separación física entre presentación, control y SQL.
            if "sqlite3.connect(" in source or ".execute(" in source or ".executemany(" in source:  # Detectamos llamadas directas al motor fuera del modelo.
                failures.append(f"{path.relative_to(root)}: SQL fuera de la capa de datos")  # Evitamos declarar una arquitectura que el código no cumple.
    return failures  # Entregamos una lista vacía solo cuando todas las comprobaciones pasan.

if __name__ == "__main__":  # Permitimos utilizar la auditoría tanto manualmente como desde integración continua.
    issues: list[str] = check_source()  # Ejecutamos las comprobaciones sobre el estado actual del proyecto.
    print("\n".join(issues) if issues else "Fuentes verificadas: comentarios, sintaxis, firmas tipadas y separación SQL.")  # Mostramos evidencia concreta del resultado obtenido.
    raise SystemExit(1 if issues else 0)  # Comunicamos el resultado a terminales y herramientas de compilación.
