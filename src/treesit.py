import tree_sitter_python as tspython
import tree_sitter_javascript as tsjavascript
import tree_sitter_typescript as tstypescript

from tree_sitter import Language, Parser

LANGUAGES = {
    "python": Language(tspython.language()),
    "javascript": Language(tsjavascript.language()),
    "typescript": Language(tstypescript.language_typescript()),
    "tsx": Language(tstypescript.language_tsx()),
}

def parse(source: str, language: str):
    parser = Parser(LANGUAGES[language])
    tree = parser.parse(source.encode("utf-8"))
    return tree.root_node
