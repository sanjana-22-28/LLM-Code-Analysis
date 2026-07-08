"""
Rule-based Static Analyzer
Checks Python code for ~20 common anti-patterns without any LLM call.
"""
import ast
import re
from typing import List, Dict, Any

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from config import (
    SEVERITY_ERROR, SEVERITY_WARNING, SEVERITY_INFO,
    NESTING_DEPTH_THRESHOLD, FUNCTION_LENGTH_THRESHOLD,
    CLASS_LENGTH_THRESHOLD, MAX_PARAMS_THRESHOLD
)


Finding = Dict[str, Any]


def _finding(rule_id: str, severity: str, line: int, message: str,
             suggestion: str = "") -> Finding:
    return {
        "rule_id"   : rule_id,
        "severity"  : severity,
        "line"      : line,
        "message"   : message,
        "suggestion": suggestion,
    }


# ── Individual Checkers ───────────────────────────────────────────────────

class BareExceptChecker(ast.NodeVisitor):
    findings: List[Finding] = []

    def visit_ExceptHandler(self, node: ast.ExceptHandler):
        if node.type is None:
            self.findings.append(_finding(
                "SA001", SEVERITY_WARNING, node.lineno,
                "Bare `except:` catches all exceptions including SystemExit/KeyboardInterrupt.",
                "Use `except Exception as e:` to avoid suppressing critical exceptions."
            ))
        self.generic_visit(node)


class MagicNumberChecker(ast.NodeVisitor):
    findings: List[Finding] = []
    _ALLOWED = {0, 1, -1, 2, 100, 1000}

    def visit_Constant(self, node: ast.Constant):
        if (isinstance(node.value, (int, float))
                and node.value not in self._ALLOWED
                and not isinstance(node.value, bool)):
            self.findings.append(_finding(
                "SA002", SEVERITY_INFO, node.lineno,
                f"Magic number `{node.value}` found. Consider using a named constant.",
                f"Define a module-level constant, e.g. MAX_RETRY = {node.value}"
            ))
        self.generic_visit(node)


class MutableDefaultArgChecker(ast.NodeVisitor):
    findings: List[Finding] = []

    def visit_FunctionDef(self, node: ast.FunctionDef):
        for default in node.args.defaults + node.args.kw_defaults:
            if default is not None and isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self.findings.append(_finding(
                    "SA003", SEVERITY_ERROR, node.lineno,
                    f"Function `{node.name}` uses a mutable default argument ({ast.unparse(default)}).",
                    "Use `None` as default and initialise inside the function body."
                ))
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef


class UnusedVariableChecker(ast.NodeVisitor):
    """Simplified: detects variables assigned but never used in a function scope."""
    findings: List[Finding] = []

    def visit_FunctionDef(self, node: ast.FunctionDef):
        assigned: Dict[str, int] = {}
        used: set = set()
        for child in ast.walk(node):
            if isinstance(child, ast.Assign):
                for target in child.targets:
                    if isinstance(target, ast.Name):
                        assigned[target.id] = child.lineno
            elif isinstance(child, ast.AugAssign):
                if isinstance(child.target, ast.Name):
                    assigned[child.target.id] = child.lineno
            elif isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
                used.add(child.id)
        for var, line in assigned.items():
            if var not in used and not var.startswith("_"):
                self.findings.append(_finding(
                    "SA004", SEVERITY_WARNING, line,
                    f"Variable `{var}` is assigned but never used in `{node.name}`.",
                    f"Remove `{var}` or prefix with `_` if intentionally unused."
                ))
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef


class NestingDepthChecker(ast.NodeVisitor):
    findings: List[Finding] = []

    def __init__(self):
        self._depth = 0

    def _check_body(self, stmts, start_line):
        nesting_nodes = (ast.If, ast.For, ast.While, ast.With, ast.Try)

        def recurse(nodes, depth):
            for node in nodes:
                if isinstance(node, nesting_nodes):
                    if depth >= NESTING_DEPTH_THRESHOLD:
                        self.findings.append(_finding(
                            "SA005", SEVERITY_WARNING, node.lineno,
                            f"Deep nesting detected (depth ≥ {depth}). Reduces readability.",
                            "Consider extracting deeply nested logic into helper functions."
                        ))
                    children = []
                    for attr in ("body", "orelse", "handlers", "finalbody"):
                        children.extend(getattr(node, attr, []))
                    recurse(children, depth + 1)

        recurse(stmts, 1)

    def visit_FunctionDef(self, node: ast.FunctionDef):
        self._check_body(node.body, node.lineno)
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef


class LongFunctionChecker(ast.NodeVisitor):
    findings: List[Finding] = []

    def visit_FunctionDef(self, node: ast.FunctionDef):
        length = (node.end_lineno or node.lineno) - node.lineno + 1
        if length > FUNCTION_LENGTH_THRESHOLD:
            self.findings.append(_finding(
                "SA006", SEVERITY_WARNING, node.lineno,
                f"Function `{node.name}` is {length} lines long (threshold: {FUNCTION_LENGTH_THRESHOLD}).",
                "Break it into smaller, single-responsibility functions."
            ))
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef


class TooManyParamsChecker(ast.NodeVisitor):
    findings: List[Finding] = []

    def visit_FunctionDef(self, node: ast.FunctionDef):
        n = len(node.args.args + node.args.posonlyargs + node.args.kwonlyargs)
        if n > MAX_PARAMS_THRESHOLD:
            self.findings.append(_finding(
                "SA007", SEVERITY_WARNING, node.lineno,
                f"Function `{node.name}` has {n} parameters (threshold: {MAX_PARAMS_THRESHOLD}).",
                "Consider grouping parameters into a data class or configuration object."
            ))
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef


class MissingDocstringChecker(ast.NodeVisitor):
    findings: List[Finding] = []

    def visit_FunctionDef(self, node: ast.FunctionDef):
        if not ast.get_docstring(node) and not node.name.startswith("_"):
            self.findings.append(_finding(
                "SA008", SEVERITY_INFO, node.lineno,
                f"Public function `{node.name}` has no docstring.",
                "Add a docstring describing arguments, return value, and side effects."
            ))
        self.generic_visit(node)

    visit_ClassDef = visit_FunctionDef
    visit_AsyncFunctionDef = visit_FunctionDef


class GlobalVariableChecker(ast.NodeVisitor):
    findings: List[Finding] = []

    def visit_Global(self, node: ast.Global):
        for name in node.names:
            self.findings.append(_finding(
                "SA009", SEVERITY_WARNING, node.lineno,
                f"`global {name}` statement makes code harder to test and reason about.",
                "Refactor to pass state explicitly or use class attributes."
            ))
        self.generic_visit(node)


class StringConcatInLoopChecker(ast.NodeVisitor):
    """Detect += on strings inside loops (O(n²) anti-pattern)."""
    findings: List[Finding] = []

    def visit_For(self, node: ast.For):
        for child in ast.walk(node):
            if isinstance(child, ast.AugAssign) and isinstance(child.op, ast.Add):
                self.findings.append(_finding(
                    "SA010", SEVERITY_WARNING, child.lineno,
                    "String/list concatenation with `+=` inside a loop can be O(n²).",
                    "Use `list.append()` + `''.join()` pattern for string building."
                ))
                break
        self.generic_visit(node)


class PrintStatementChecker(ast.NodeVisitor):
    findings: List[Finding] = []

    def visit_Call(self, node: ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id == "print":
            self.findings.append(_finding(
                "SA011", SEVERITY_INFO, node.lineno,
                "`print()` found in production code.",
                "Replace with the `logging` module for proper log-level control."
            ))
        self.generic_visit(node)


# ── Main Analyzer ─────────────────────────────────────────────────────────

class StaticAnalyzer:
    CHECKERS = [
        BareExceptChecker,
        MagicNumberChecker,
        MutableDefaultArgChecker,
        UnusedVariableChecker,
        NestingDepthChecker,
        LongFunctionChecker,
        TooManyParamsChecker,
        MissingDocstringChecker,
        GlobalVariableChecker,
        StringConcatInLoopChecker,
        PrintStatementChecker,
    ]

    def analyze(self, source: str) -> List[Finding]:
        try:
            tree = ast.parse(source)
        except SyntaxError as e:
            return [_finding("SA000", SEVERITY_ERROR, e.lineno or 0,
                             f"SyntaxError: {e.msg}", "Fix syntax before analysis.")]

        all_findings: List[Finding] = []
        for CheckerClass in self.CHECKERS:
            checker = CheckerClass()
            checker.findings = []
            checker.visit(tree)
            all_findings.extend(checker.findings)

        # Sort by severity then line
        severity_order = {SEVERITY_ERROR: 0, SEVERITY_WARNING: 1, SEVERITY_INFO: 2}
        all_findings.sort(key=lambda f: (severity_order.get(f["severity"], 3), f["line"]))
        return all_findings

    def summary(self, findings: List[Finding]) -> Dict[str, int]:
        return {
            "total"   : len(findings),
            "errors"  : sum(1 for f in findings if f["severity"] == SEVERITY_ERROR),
            "warnings": sum(1 for f in findings if f["severity"] == SEVERITY_WARNING),
            "info"    : sum(1 for f in findings if f["severity"] == SEVERITY_INFO),
        }
