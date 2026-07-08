"""
Code Metrics Feature Extractor for Defect Prediction
Uses radon for Halstead/cyclomatic metrics + custom AST-based metrics.
"""
import ast
import math
import re
from typing import Dict, List, Any

try:
    from radon.complexity import cc_visit, ComplexityVisitor
    from radon.metrics import h_visit, mi_visit
    from radon.raw import analyze
    RADON_AVAILABLE = True
except ImportError:
    RADON_AVAILABLE = False


class FeatureExtractor:
    """Extract code-quality features for ML defect prediction."""

    FEATURE_NAMES = [
        "loc", "sloc", "comments", "blank",
        "comment_ratio", "avg_complexity", "max_complexity",
        "num_functions", "num_classes",
        "avg_function_length", "max_function_length",
        "num_imports", "num_globals",
        "avg_params", "max_params",
        "avg_nesting", "max_nesting",
        "halstead_volume", "halstead_difficulty", "halstead_effort",
        "maintainability_index",
        "num_try_except", "num_assertions",
        "has_type_hints",  # binary
        "coupling",        # number of imported modules used in calls
    ]

    def extract(self, source: str) -> Dict[str, float]:
        """Return a feature dict for the given source code."""
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return {k: 0.0 for k in self.FEATURE_NAMES}

        raw_features = self._raw_metrics(source)
        complexity   = self._complexity_metrics(source)
        ast_features = self._ast_metrics(tree, source)
        halstead     = self._halstead_metrics(source)
        mi_score     = self._maintainability(source)

        return {
            "loc"                  : float(raw_features.get("loc", 0)),
            "sloc"                 : float(raw_features.get("sloc", 0)),
            "comments"             : float(raw_features.get("comments", 0)),
            "blank"                : float(raw_features.get("blank", 0)),
            "comment_ratio"        : float(raw_features.get("comment_ratio", 0)),
            "avg_complexity"       : float(complexity.get("avg", 0)),
            "max_complexity"       : float(complexity.get("max", 0)),
            "num_functions"        : float(ast_features.get("num_functions", 0)),
            "num_classes"          : float(ast_features.get("num_classes", 0)),
            "avg_function_length"  : float(ast_features.get("avg_function_length", 0)),
            "max_function_length"  : float(ast_features.get("max_function_length", 0)),
            "num_imports"          : float(ast_features.get("num_imports", 0)),
            "num_globals"          : float(ast_features.get("num_globals", 0)),
            "avg_params"           : float(ast_features.get("avg_params", 0)),
            "max_params"           : float(ast_features.get("max_params", 0)),
            "avg_nesting"          : float(ast_features.get("avg_nesting", 0)),
            "max_nesting"          : float(ast_features.get("max_nesting", 0)),
            "halstead_volume"      : float(halstead.get("volume", 0)),
            "halstead_difficulty"  : float(halstead.get("difficulty", 0)),
            "halstead_effort"      : float(halstead.get("effort", 0)),
            "maintainability_index": float(mi_score),
            "num_try_except"       : float(ast_features.get("num_try_except", 0)),
            "num_assertions"       : float(ast_features.get("num_assertions", 0)),
            "has_type_hints"       : float(ast_features.get("has_type_hints", 0)),
            "coupling"             : float(ast_features.get("coupling", 0)),
        }

    def get_feature_vector(self, source: str) -> List[float]:
        feats = self.extract(source)
        return [feats[k] for k in self.FEATURE_NAMES]

    # ── Private Helpers ──────────────────────────────────────────────────

    def _raw_metrics(self, source: str) -> Dict:
        if not RADON_AVAILABLE:
            lines = source.splitlines()
            sloc = sum(1 for l in lines if l.strip() and not l.strip().startswith("#"))
            comment = sum(1 for l in lines if l.strip().startswith("#"))
            blank = sum(1 for l in lines if not l.strip())
            total = len(lines)
            return {"loc": total, "sloc": sloc, "comments": comment,
                    "blank": blank, "comment_ratio": comment / max(total, 1)}
        try:
            r = analyze(source)
            return {
                "loc"          : r.loc,
                "sloc"         : r.sloc,
                "comments"     : r.comments,
                "blank"        : r.blank,
                "comment_ratio": r.comments / max(r.loc, 1),
            }
        except Exception:
            return {"loc": 0, "sloc": 0, "comments": 0, "blank": 0, "comment_ratio": 0}

    def _complexity_metrics(self, source: str) -> Dict:
        if not RADON_AVAILABLE:
            # Rough approximation: count decision points
            decisions = len(re.findall(r'\b(if|elif|for|while|and|or|except)\b', source))
            return {"avg": float(decisions / max(1, source.count("def"))),
                    "max": float(decisions)}
        try:
            blocks = cc_visit(source)
            if not blocks:
                return {"avg": 1.0, "max": 1.0}
            complexities = [b.complexity for b in blocks]
            return {
                "avg": sum(complexities) / len(complexities),
                "max": max(complexities),
            }
        except Exception:
            return {"avg": 0.0, "max": 0.0}

    def _ast_metrics(self, tree: ast.AST, source: str) -> Dict:
        functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        classes   = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
        imports   = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
        globals_  = [n for n in ast.walk(tree) if isinstance(n, ast.Global)]
        tries     = [n for n in ast.walk(tree) if isinstance(n, ast.Try)]
        asserts   = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]

        fn_lengths = [(n.end_lineno or n.lineno) - n.lineno + 1 for n in functions]
        fn_params  = [len(n.args.args) for n in functions]

        def max_nesting(node, depth=0):
            nesting = (ast.If, ast.For, ast.While, ast.With, ast.Try)
            mx = depth
            for child in ast.iter_child_nodes(node):
                d = 1 if isinstance(child, nesting) else 0
                mx = max(mx, max_nesting(child, depth + d))
            return mx

        nestings = [max_nesting(fn) for fn in functions] or [0]

        # Type hints: any function with annotations
        typed = sum(1 for fn in functions if fn.returns or any(a.annotation for a in fn.args.args))

        # Coupling: distinct modules imported
        imported_modules = set()
        for node in imports:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.add(node.module.split(".")[0])

        return {
            "num_functions"       : len(functions),
            "num_classes"         : len(classes),
            "avg_function_length" : sum(fn_lengths) / max(len(fn_lengths), 1),
            "max_function_length" : max(fn_lengths or [0]),
            "num_imports"         : len(imports),
            "num_globals"         : sum(len(g.names) for g in globals_),
            "avg_params"          : sum(fn_params) / max(len(fn_params), 1),
            "max_params"          : max(fn_params or [0]),
            "avg_nesting"         : sum(nestings) / len(nestings),
            "max_nesting"         : max(nestings),
            "num_try_except"      : len(tries),
            "num_assertions"      : len(asserts),
            "has_type_hints"      : 1 if typed > 0 else 0,
            "coupling"            : len(imported_modules),
        }

    def _halstead_metrics(self, source: str) -> Dict:
        if not RADON_AVAILABLE:
            # Simplified: count operators and operands
            tokens = re.findall(r'\b\w+\b|[\+\-\*\/\=\<\>\!\&\|\^]', source)
            n = len(tokens)
            return {"volume": float(n * math.log2(max(n, 2))),
                    "difficulty": float(n / 2),
                    "effort": float((n * math.log2(max(n, 2))) * n / 2)}
        try:
            h = h_visit(source)
            if h and h[0]:
                m = h[0]
                return {
                    "volume"    : m.volume,
                    "difficulty": m.difficulty,
                    "effort"    : m.effort,
                }
        except Exception:
            pass
        return {"volume": 0.0, "difficulty": 0.0, "effort": 0.0}

    def _maintainability(self, source: str) -> float:
        if not RADON_AVAILABLE:
            return 50.0
        try:
            return mi_visit(source, multi=True)
        except Exception:
            return 50.0
