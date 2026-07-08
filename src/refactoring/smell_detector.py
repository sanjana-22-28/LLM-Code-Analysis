"""
Code Smell Detector
Detects 8 common code smells using AST + metrics thresholds.
"""
import ast
from typing import List, Dict, Any
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from config import (
    FUNCTION_LENGTH_THRESHOLD, CLASS_LENGTH_THRESHOLD,
    NESTING_DEPTH_THRESHOLD, MAX_PARAMS_THRESHOLD, SEVERITY_WARNING, SEVERITY_ERROR
)


Smell = Dict[str, Any]


def _smell(smell_id: str, name: str, severity: str, line: int,
           description: str, element: str = "") -> Smell:
    return {
        "smell_id"   : smell_id,
        "name"       : name,
        "severity"   : severity,
        "line"       : line,
        "element"    : element,
        "description": description,
    }


class SmellDetector:
    """Detects 8 classical code smells from Python AST."""

    def detect(self, source: str) -> List[Smell]:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return []

        smells: List[Smell] = []
        smells.extend(self._long_method(tree))
        smells.extend(self._large_class(tree))
        smells.extend(self._too_many_params(tree))
        smells.extend(self._dead_code(tree))
        smells.extend(self._duplicate_literals(tree))
        smells.extend(self._feature_envy(tree))
        smells.extend(self._god_class(tree))
        smells.extend(self._shotgun_surgery(tree, source))
        return smells

    # ── Smell Checkers ────────────────────────────────────────────────────

    def _long_method(self, tree: ast.AST) -> List[Smell]:
        found = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = (node.end_lineno or node.lineno) - node.lineno + 1
                if length > FUNCTION_LENGTH_THRESHOLD:
                    found.append(_smell(
                        "CS001", "Long Method", SEVERITY_WARNING, node.lineno,
                        f"`{node.name}` is {length} lines. Functions >  {FUNCTION_LENGTH_THRESHOLD} lines are hard to test.",
                        element=node.name,
                    ))
        return found

    def _large_class(self, tree: ast.AST) -> List[Smell]:
        found = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                length = (node.end_lineno or node.lineno) - node.lineno + 1
                methods = [n for n in ast.walk(node) if isinstance(n, ast.FunctionDef)]
                if length > CLASS_LENGTH_THRESHOLD or len(methods) > 15:
                    found.append(_smell(
                        "CS002", "Large Class", SEVERITY_WARNING, node.lineno,
                        f"`{node.name}` has {length} lines and {len(methods)} methods. Consider splitting responsibilities.",
                        element=node.name,
                    ))
        return found

    def _too_many_params(self, tree: ast.AST) -> List[Smell]:
        found = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                n = len(node.args.args + node.args.posonlyargs)
                if n > MAX_PARAMS_THRESHOLD:
                    found.append(_smell(
                        "CS003", "Long Parameter List", SEVERITY_WARNING, node.lineno,
                        f"`{node.name}` takes {n} parameters. Introduce a parameter object.",
                        element=node.name,
                    ))
        return found

    def _dead_code(self, tree: ast.AST) -> List[Smell]:
        """Detect statements unreachable after return/raise/break/continue."""
        found = []

        def check_body(stmts):
            for i, stmt in enumerate(stmts):
                if isinstance(stmt, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
                    if i + 1 < len(stmts):
                        next_stmt = stmts[i + 1]
                        if not isinstance(next_stmt, (ast.FunctionDef, ast.ClassDef)):
                            found.append(_smell(
                                "CS004", "Dead Code", SEVERITY_WARNING,
                                next_stmt.lineno,
                                f"Unreachable code after `{type(stmt).__name__}` at line {stmt.lineno}.",
                            ))

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                  ast.For, ast.While, ast.If)):
                check_body(getattr(node, "body", []))
                check_body(getattr(node, "orelse", []))
        return found

    def _duplicate_literals(self, tree: ast.AST) -> List[Smell]:
        """Flag string/int literals that appear 3+ times."""
        from collections import Counter
        literal_lines: Dict[Any, List[int]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant):
                if isinstance(node.value, (str, int, float)) and not isinstance(node.value, bool):
                    if isinstance(node.value, str) and len(node.value) < 3:
                        continue
                    literal_lines.setdefault(node.value, []).append(node.lineno)

        found = []
        for val, lines in literal_lines.items():
            if len(lines) >= 3:
                found.append(_smell(
                    "CS005", "Duplicate Literals", SEVERITY_WARNING, lines[0],
                    f"Literal `{repr(val)}` appears {len(lines)} times (lines {lines[:5]}). "
                    "Extract to a named constant.",
                ))
        return found

    def _feature_envy(self, tree: ast.AST) -> List[Smell]:
        """Detect methods that call another class's attributes more than their own."""
        found = []
        for cls_node in ast.walk(tree):
            if not isinstance(cls_node, ast.ClassDef):
                continue
            for method in ast.walk(cls_node):
                if not isinstance(method, ast.FunctionDef):
                    continue
                external_calls: Dict[str, int] = {}
                for node in ast.walk(method):
                    if isinstance(node, ast.Attribute):
                        if isinstance(node.value, ast.Name) and node.value.id != "self":
                            obj = node.value.id
                            external_calls[obj] = external_calls.get(obj, 0) + 1
                for obj, count in external_calls.items():
                    if count >= 4:
                        found.append(_smell(
                            "CS006", "Feature Envy", SEVERITY_WARNING, method.lineno,
                            f"`{method.name}` accesses `{obj}.xxx` {count} times. "
                            "Consider moving this method closer to `{obj}`.",
                            element=f"{cls_node.name}.{method.name}",
                        ))
        return found

    def _god_class(self, tree: ast.AST) -> List[Smell]:
        """Class doing too many things: many methods + large size."""
        found = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                methods = [n for n in ast.walk(node) if isinstance(n, ast.FunctionDef)]
                total_lines = (node.end_lineno or node.lineno) - node.lineno + 1
                if len(methods) > 12 and total_lines > 200:
                    found.append(_smell(
                        "CS007", "God Class", SEVERITY_ERROR, node.lineno,
                        f"`{node.name}` has {len(methods)} methods over {total_lines} lines — likely doing too much.",
                        element=node.name,
                    ))
        return found

    def _shotgun_surgery(self, tree: ast.AST, source: str) -> List[Smell]:
        """
        Heuristic: if a small utility function/class is called from many 
        different places, changes to it require editing many locations.
        """
        found = []
        call_counts: Dict[str, int] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                try:
                    name = ast.unparse(node.func)
                    call_counts[name] = call_counts.get(name, 0) + 1
                except Exception:
                    pass
        for name, count in call_counts.items():
            if count >= 8 and "." not in name:
                found.append(_smell(
                    "CS008", "Shotgun Surgery", SEVERITY_WARNING, 0,
                    f"`{name}()` is called {count} times. Any change to it will require many edits.",
                    element=name,
                ))
        return found
