"""
Program Dependency Graph (PDG) Builder
Combines data-flow (def-use chains) and control dependencies.
"""
import ast
from typing import Dict, List, Set, Tuple
import networkx as nx


class DefUseChainBuilder(ast.NodeVisitor):
    """
    Lightweight def-use chain extractor.
    Each variable assignment is a DEF node; each variable read is a USE node.
    """

    def __init__(self):
        self.defs: List[Tuple[str, int]] = []   # (var_name, line)
        self.uses: List[Tuple[str, int]] = []

    def visit_Assign(self, node: ast.Assign):
        for target in node.targets:
            for name in self._get_names(target):
                self.defs.append((name, node.lineno))
        self._visit_expr(node.value)

    def visit_AugAssign(self, node: ast.AugAssign):
        name = ast.unparse(node.target)
        self.defs.append((name, node.lineno))
        self.uses.append((name, node.lineno))
        self._visit_expr(node.value)

    def visit_AnnAssign(self, node: ast.AnnAssign):
        if node.value is not None:
            name = ast.unparse(node.target)
            self.defs.append((name, node.lineno))
            self._visit_expr(node.value)

    def visit_For(self, node: ast.For):
        for name in self._get_names(node.target):
            self.defs.append((name, node.lineno))
        self._visit_expr(node.iter)
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name):
        if isinstance(node.ctx, ast.Load):
            self.uses.append((node.id, node.lineno))

    def _visit_expr(self, node):
        for child in ast.walk(node):
            if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
                self.uses.append((child.id, child.lineno))

    def _get_names(self, node) -> List[str]:
        if isinstance(node, ast.Name):
            return [node.id]
        elif isinstance(node, (ast.Tuple, ast.List)):
            result = []
            for elt in node.elts:
                result.extend(self._get_names(elt))
            return result
        return [ast.unparse(node)]


class PDGBuilder:
    """Builds a Program Dependency Graph merging data and control edges."""

    def build(self, source: str) -> nx.DiGraph:
        """Return a DiGraph where nodes = lines/variables, edges = dependencies."""
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return nx.DiGraph()

        G = nx.DiGraph()

        # ── Control edges from if/loop conditions ─────────────────────────
        for node in ast.walk(tree):
            if isinstance(node, ast.If):
                cond = f"if:{node.lineno}"
                G.add_node(cond, kind="control", line=node.lineno,
                           label=f"IF L{node.lineno}")
                for child in node.body + node.orelse:
                    child_id = f"stmt:{child.lineno}"
                    G.add_node(child_id, kind="stmt", line=child.lineno,
                               label=f"L{child.lineno}: {ast.unparse(child)[:30]}")
                    G.add_edge(cond, child_id, kind="control")

            elif isinstance(node, (ast.For, ast.While)):
                loop = f"loop:{node.lineno}"
                G.add_node(loop, kind="control", line=node.lineno,
                           label=f"LOOP L{node.lineno}")
                for child in node.body:
                    child_id = f"stmt:{child.lineno}"
                    G.add_node(child_id, kind="stmt", line=child.lineno,
                               label=f"L{child.lineno}: {ast.unparse(child)[:30]}")
                    G.add_edge(loop, child_id, kind="control")

        # ── Data edges from def-use chains ────────────────────────────────
        visitor = DefUseChainBuilder()
        visitor.visit(tree)

        last_def: Dict[str, int] = {}
        for var, line in visitor.defs:
            def_id = f"def:{var}:{line}"
            G.add_node(def_id, kind="def", line=line,
                       label=f"DEF {var} @ L{line}")
            last_def[var] = line

        for var, line in visitor.uses:
            if var in last_def:
                def_id = f"def:{var}:{last_def[var]}"
                use_id = f"use:{var}:{line}"
                G.add_node(use_id, kind="use", line=line,
                           label=f"USE {var} @ L{line}")
                if def_id in G.nodes:
                    G.add_edge(def_id, use_id, kind="data", var=var)

        return G

    def pdg_to_dict(self, G: nx.DiGraph) -> Dict:
        """Serialise PDG to JSON for frontend display."""
        color_map = {"control": "#f59e0b", "def": "#22c55e", "use": "#3b82f6", "stmt": "#8b5cf6"}
        return {
            "nodes": [
                {"id": n, "label": G.nodes[n].get("label", n),
                 "color": color_map.get(G.nodes[n].get("kind", "stmt"), "#94a3b8")}
                for n in G.nodes
            ],
            "edges": [
                {"from": u, "to": v,
                 "label": G.edges[u, v].get("kind", ""),
                 "color": "#f59e0b" if G.edges[u, v].get("kind") == "control" else "#22c55e"}
                for u, v in G.edges
            ],
        }

    def get_data_dependencies(self, G: nx.DiGraph) -> List[Dict]:
        """Return list of data dependency pairs for report."""
        deps = []
        for u, v, data in G.edges(data=True):
            if data.get("kind") == "data":
                deps.append({
                    "from" : G.nodes[u].get("label", u),
                    "to"   : G.nodes[v].get("label", v),
                    "var"  : data.get("var", ""),
                })
        return deps
