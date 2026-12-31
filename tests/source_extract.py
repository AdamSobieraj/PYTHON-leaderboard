"""Wydobycie funkcji/klas z basestartscript.py BEZ importowania modułu.

basestartscript.py importuje na poziomie modułu parser marker
(``from pdf_parser_marker_new_llm import PdfParser``), który ciągnie
torch/marker — w środowisku testowym (lean: langchain-core + psutil + pytest)
tych zależności nie ma. Testujemy więc KOD ZE ŹRÓDŁA: wybrany def lub klasa
z poziomu modułu jest wyodrębniana z AST, kompilowana i wykonywana w
izolowanym namespace z podanymi globalnymi.
"""
import ast
from pathlib import Path

BASESTART = (
    Path(__file__).resolve().parent.parent / "file_to_md_conversion" / "pdf" / "basestartscript.py"
)


def _top_level_node(source: str, name: str):
    tree = ast.parse(source, filename=str(BASESTART))
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name:
            return node
    raise LookupError(f"Brak obiektu o nazwie {name!r} na poziomie modułu {BASESTART.name}")


def extract(name: str, **extra_globals):
    """Zwraca funkcję/klasę `name` skompilowaną ze źródła basestartscript.py.

    `extra_globals` — globalne, których dana funkcja wymaga w runtime
    (np. os, time, SAVE_IMAGES, ResourceMonitor).
    """
    ns = dict(extra_globals)
    node = _top_level_node(BASESTART.read_text(encoding="utf-8"), name)
    module = ast.Module(body=[node], type_ignores=[])
    exec(compile(module, str(BASESTART), "exec"), ns)
    return ns[name]
