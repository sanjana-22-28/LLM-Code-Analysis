"""
Control Flow Graph (CFG) Builder
Constructs a per-function CFG from Python AST nodes.
"""
import ast
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
import networkx as nx


@dataclass
class BasicBlock:
    """A basic block: a maximal sequence of straight-line statements."""
    id      : int
    stmts   : List[ast.stmt] = field(default_factory=list)
    label   : str = ""

    def __hash__(self):
        return hash(self.id)

    def __eq__(self, other):
        return isinstance(other, BasicBlock) and self.id == other.id

    def summary(self) -> str:
        if self.label:
            return self.label
        parts = []
        for s in self.stmts[:3]:
            try:
                parts.append(ast.unparse(s)[:40])
            except Exception:
                parts.append(type(s).__name__)
        return " | ".join(parts) or f"Block-{self.id}"


class CFGBuilder:
    """Builds a Control Flow Graph for a single function."""

    def __init__(self):
        self._counter = 0

    def _new_block(self, label: str = "") -> BasicBlock:
        self._counter += 1
        return BasicBlock(id=self._counter, label=label)

    def build(self, func_node: ast.FunctionDef, func_name: str = "") -> nx.DiGraph:
        """Return a networkx DiGraph representing the function's CFG."""
        self._counter = 0
        G = nx.DiGraph(name=func_name or func_node.name)

        entry = self._new_block("ENTRY")
        exit_ = self._new_block("EXIT")
        G.add_node(entry.id, label=entry.summary(), color="#22c55e")
        G.add_node(exit_.id, label="EXIT", color="#ef4444")

        cur, breaks, continues = self._process_stmts(
            G, func_node.body, entry, exit_, [], []
        )
        if cur and cur.id not in [n for n in G.nodes if G.out_degree(n) > 0 or n == exit_.id]:
            G.add_edge(cur.id, exit_.id, label="fall")
        elif cur:
            if exit_.id not in G.nodes:
                G.add_node(exit_.id, label="EXIT", color="#ef4444")
            G.add_edge(cur.id, exit_.id, label="fall")

        return G

    def _process_stmts(
        self,
        G: nx.DiGraph,
        stmts: List[ast.stmt],
        cur: BasicBlock,
        exit_: BasicBlock,
        breaks: List[BasicBlock],
        continues: List[BasicBlock],
    ) -> Tuple[Optional[BasicBlock], List[BasicBlock], List[BasicBlock]]:

        if cur.id not in G.nodes:
            G.add_node(cur.id, label=cur.summary(), color="#3b82f6")

        for stmt in stmts:
            if isinstance(stmt, (ast.Return,)):
                cur.stmts.append(stmt)
                G.nodes[cur.id]["label"] = cur.summary()
                G.add_edge(cur.id, exit_.id, label="return")
                cur = None
                break
            elif isinstance(stmt, ast.If):
                cur.stmts.append(stmt)
                G.nodes[cur.id]["label"] = cur.summary()

                then_block = self._new_block()
                else_block = self._new_block()
                merge_block = self._new_block()
                G.add_node(then_block.id, label="then", color="#8b5cf6")
                G.add_node(else_block.id, label="else", color="#f59e0b")
                G.add_node(merge_block.id, label="merge", color="#3b82f6")

                try:
                    cond_str = ast.unparse(stmt.test)[:30]
                except Exception:
                    cond_str = "cond"
                G.add_edge(cur.id, then_block.id, label=f"T: {cond_str}")
                G.add_edge(cur.id, else_block.id, label="F")

                then_end, _, _ = self._process_stmts(G, stmt.body, then_block, exit_, breaks, continues)
                else_end, _, _ = self._process_stmts(G, stmt.orelse or [], else_block, exit_, breaks, continues)

                if then_end:
                    G.add_edge(then_end.id, merge_block.id, label="merge")
                if else_end:
                    G.add_edge(else_end.id, merge_block.id, label="merge")
                elif not stmt.orelse:
                    G.add_edge(else_block.id, merge_block.id, label="merge")

                cur = merge_block

            elif isinstance(stmt, (ast.For, ast.While)):
                cur.stmts.append(stmt)
                G.nodes[cur.id]["label"] = cur.summary()

                loop_header = self._new_block("loop-header")
                loop_body   = self._new_block()
                after_loop  = self._new_block()
                G.add_node(loop_header.id, label="loop-header", color="#06b6d4")
                G.add_node(loop_body.id,   label="loop-body",   color="#3b82f6")
                G.add_node(after_loop.id,  label="after-loop",  color="#3b82f6")

                G.add_edge(cur.id, loop_header.id, label="enter")
                G.add_edge(loop_header.id, loop_body.id, label="T")
                G.add_edge(loop_header.id, after_loop.id, label="F")

                new_breaks: List[BasicBlock] = []
                body_end, new_breaks, new_continues = self._process_stmts(
                    G, stmt.body, loop_body, exit_, [], []
                )
                if body_end:
                    G.add_edge(body_end.id, loop_header.id, label="back")
                for b in new_breaks:
                    G.add_edge(b.id, after_loop.id, label="break")
                for c in new_continues:
                    G.add_edge(c.id, loop_header.id, label="continue")

                cur = after_loop

            elif isinstance(stmt, (ast.Break,)):
                cur.stmts.append(stmt)
                G.nodes[cur.id]["label"] = cur.summary()
                breaks.append(cur)
                cur = None
                break

            elif isinstance(stmt, (ast.Continue,)):
                cur.stmts.append(stmt)
                G.nodes[cur.id]["label"] = cur.summary()
                continues.append(cur)
                cur = None
                break

            elif isinstance(stmt, ast.Try):
                cur.stmts.append(stmt)
                G.nodes[cur.id]["label"] = "try-block"
                try_body  = self._new_block()
                except_block = self._new_block()
                after_try = self._new_block()
                G.add_node(try_body.id,     label="try-body",   color="#3b82f6")
                G.add_node(except_block.id, label="except",     color="#ef4444")
                G.add_node(after_try.id,    label="after-try",  color="#3b82f6")
                G.add_edge(cur.id, try_body.id, label="try")
                G.add_edge(cur.id, except_block.id, label="except")
                body_end, _, _ = self._process_stmts(G, stmt.body, try_body, exit_, breaks, continues)
                if body_end:
                    G.add_edge(body_end.id, after_try.id, label="ok")
                G.add_edge(except_block.id, after_try.id, label="handled")
                cur = after_try

            else:
                cur.stmts.append(stmt)
                G.nodes[cur.id]["label"] = cur.summary()

        return cur, breaks, continues


def build_all_cfgs(source: str) -> Dict[str, nx.DiGraph]:
    """Parse source and build CFG for every function definition."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    builder = CFGBuilder()
    cfgs: Dict[str, nx.DiGraph] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            cfgs[node.name] = builder.build(node, node.name)
    return cfgs


def cfg_to_dict(G: nx.DiGraph) -> Dict:
    """Serialise a CFG to a JSON-compatible dict for frontend rendering."""
    return {
        "nodes": [{"id": n, "label": G.nodes[n].get("label", str(n)),
                   "color": G.nodes[n].get("color", "#3b82f6")} for n in G.nodes],
        "edges": [{"from": u, "to": v, "label": G.edges[u, v].get("label", "")}
                  for u, v in G.edges],
    }
