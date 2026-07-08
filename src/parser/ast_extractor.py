"""
AST Extractor — parses Python source code and builds a structured
JSON representation of its Abstract Syntax Tree.
"""
import ast
import json
import textwrap
from typing import Any, Dict, List, Optional


# ── Node Visitor ───────────────────────────────────────────────────────────

class ASTExtractor(ast.NodeVisitor):
    """Traverses a Python AST and extracts structured metadata."""

    def __init__(self, source: str):
        self.source       = source
        self.lines        = source.splitlines()
        self.functions    : List[Dict] = []
        self.classes      : List[Dict] = []
        self.imports      : List[Dict] = []
        self.globals      : List[str]  = []
        self._call_graph  : Dict[str, List[str]] = {}
        self._current_fn  : Optional[str] = None

    # ── Visitors ──────────────────────────────────────────────────────────

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            self.imports.append({
                "type"  : "import",
                "name"  : alias.name,
                "alias" : alias.asname,
                "line"  : node.lineno,
            })
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        for alias in node.names:
            self.imports.append({
                "type"   : "from_import",
                "module" : node.module or "",
                "name"   : alias.name,
                "alias"  : alias.asname,
                "line"   : node.lineno,
            })
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef):
        prev = self._current_fn
        self._current_fn = node.name
        self._call_graph.setdefault(node.name, [])

        args     = self._extract_args(node.args)
        returns  = ast.unparse(node.returns) if node.returns else None
        docstring = ast.get_docstring(node)
        decorators = [ast.unparse(d) for d in node.decorator_list]

        body_lines = (node.end_lineno or node.lineno) - node.lineno + 1
        nesting = self._max_nesting(node)

        self.functions.append({
            "name"        : node.name,
            "line_start"  : node.lineno,
            "line_end"    : node.end_lineno,
            "length"      : body_lines,
            "args"        : args,
            "num_args"    : len(args),
            "returns"     : returns,
            "docstring"   : docstring,
            "decorators"  : decorators,
            "is_async"    : isinstance(node, ast.AsyncFunctionDef),
            "max_nesting" : nesting,
        })
        self.generic_visit(node)
        self._current_fn = prev

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node: ast.ClassDef):
        bases     = [ast.unparse(b) for b in node.bases]
        docstring = ast.get_docstring(node)
        methods   = [n.name for n in ast.walk(node) if isinstance(n, ast.FunctionDef)]
        body_lines = (node.end_lineno or node.lineno) - node.lineno + 1

        self.classes.append({
            "name"       : node.name,
            "line_start" : node.lineno,
            "line_end"   : node.end_lineno,
            "length"     : body_lines,
            "bases"      : bases,
            "methods"    : methods,
            "num_methods": len(methods),
            "docstring"  : docstring,
        })
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        if self._current_fn:
            try:
                callee = ast.unparse(node.func)
                self._call_graph[self._current_fn].append(callee)
            except Exception:
                pass
        self.generic_visit(node)

    def visit_Global(self, node: ast.Global):
        self.globals.extend(node.names)
        self.generic_visit(node)

    # ── Helpers ───────────────────────────────────────────────────────────

    def _extract_args(self, args: ast.arguments) -> List[Dict]:
        result = []
        for arg in args.args + args.posonlyargs + args.kwonlyargs:
            result.append({
                "name"       : arg.arg,
                "annotation" : ast.unparse(arg.annotation) if arg.annotation else None,
            })
        if args.vararg:
            result.append({"name": f"*{args.vararg.arg}", "annotation": None})
        if args.kwarg:
            result.append({"name": f"**{args.kwarg.arg}", "annotation": None})
        return result

    def _max_nesting(self, node: ast.AST, depth: int = 0) -> int:
        """Recursively compute max nesting depth of control structures."""
        nesting_nodes = (ast.If, ast.For, ast.While, ast.With,
                         ast.Try, ast.ExceptHandler)
        max_d = depth
        for child in ast.iter_child_nodes(node):
            delta = 1 if isinstance(child, nesting_nodes) else 0
            max_d = max(max_d, self._max_nesting(child, depth + delta))
        return max_d

    # ── Public API ────────────────────────────────────────────────────────

    def extract(self) -> Dict[str, Any]:
        """Parse source and return full structured metadata dict."""
        try:
            tree = ast.parse(self.source)
        except SyntaxError as e:
            return {"error": str(e), "functions": [], "classes": [],
                    "imports": [], "globals": [], "call_graph": {},
                    "summary": {}}
        self.visit(tree)
        total_lines  = len(self.lines)
        blank_lines  = sum(1 for l in self.lines if not l.strip())
        comment_lines = sum(1 for l in self.lines if l.strip().startswith("#"))

        return {
            "functions"   : self.functions,
            "classes"     : self.classes,
            "imports"     : self.imports,
            "globals"     : self.globals,
            "call_graph"  : self._call_graph,
            "summary"     : {
                "total_lines"   : total_lines,
                "blank_lines"   : blank_lines,
                "comment_lines" : comment_lines,
                "code_lines"    : total_lines - blank_lines - comment_lines,
                "num_functions" : len(self.functions),
                "num_classes"   : len(self.classes),
                "num_imports"   : len(self.imports),
                "comment_ratio" : round(comment_lines / max(total_lines, 1), 3),
            },
        }


def build_ast_tree_json(source: str) -> Dict:
    """Return full JSON-serialisable AST for D3.js tree rendering."""
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return {"name": "SyntaxError", "error": str(e), "children": []}

    def _node_to_dict(node: ast.AST) -> Dict:
        name = type(node).__name__
        d    = {"name": name, "children": []}
        # attach key fields as label
        for field, value in ast.iter_fields(node):
            if isinstance(value, (str, int, float, bool, type(None))):
                d["name"] += f"\n{field}={value}"
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, ast.AST):
                        d["children"].append(_node_to_dict(item))
            elif isinstance(value, ast.AST):
                d["children"].append(_node_to_dict(value))
        return d

    root = _node_to_dict(tree)
    root["name"] = "Module"
    return root


# ── CLI helper ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    src = open(sys.argv[1]).read() if len(sys.argv) > 1 else textwrap.dedent("""\
        def add(a: int, b: int) -> int:
            \"\"\"Add two numbers.\"\"\"
            return a + b
    """)
    extractor = ASTExtractor(src)
    result = extractor.extract()
    print(json.dumps(result, indent=2))
