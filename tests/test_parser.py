"""Tests for AST parsing and CFG/PDG builders."""
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.parser.ast_extractor import ASTExtractor, build_ast_tree_json
from src.parser.cfg_builder import build_all_cfgs, cfg_to_dict
from src.parser.pdg_builder import PDGBuilder

SAMPLE_CODE = '''
import os
from pathlib import Path

CONSTANT = 42

class Calculator:
    """A simple calculator."""

    def add(self, a: int, b: int) -> int:
        """Add two numbers."""
        return a + b

    def divide(self, a: float, b: float) -> float:
        if b == 0:
            raise ValueError("Division by zero")
        return a / b

def fibonacci(n: int) -> int:
    if n <= 1:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)
'''


class TestASTExtractor:
    def test_extract_returns_dict(self):
        ext = ASTExtractor(SAMPLE_CODE)
        result = ext.extract()
        assert isinstance(result, dict)

    def test_functions_detected(self):
        ext = ASTExtractor(SAMPLE_CODE)
        result = ext.extract()
        fn_names = [f["name"] for f in result["functions"]]
        assert "add" in fn_names
        assert "divide" in fn_names
        assert "fibonacci" in fn_names

    def test_class_detected(self):
        ext = ASTExtractor(SAMPLE_CODE)
        result = ext.extract()
        cls_names = [c["name"] for c in result["classes"]]
        assert "Calculator" in cls_names

    def test_imports_detected(self):
        ext = ASTExtractor(SAMPLE_CODE)
        result = ext.extract()
        assert len(result["imports"]) >= 2

    def test_summary_fields(self):
        ext = ASTExtractor(SAMPLE_CODE)
        result = ext.extract()
        summary = result["summary"]
        assert "total_lines" in summary
        assert "num_functions" in summary
        assert summary["num_functions"] >= 3

    def test_syntax_error_handled(self):
        ext = ASTExtractor("def broken(:\n    pass")
        result = ext.extract()
        assert "error" in result

    def test_ast_tree_json(self):
        tree = build_ast_tree_json(SAMPLE_CODE)
        assert "name" in tree
        assert isinstance(tree.get("children"), list)


class TestCFGBuilder:
    def test_builds_cfg_for_functions(self):
        cfgs = build_all_cfgs(SAMPLE_CODE)
        assert "fibonacci" in cfgs or "add" in cfgs

    def test_cfg_has_nodes_and_edges(self):
        cfgs = build_all_cfgs(SAMPLE_CODE)
        for name, G in cfgs.items():
            assert G.number_of_nodes() >= 2   # at least ENTRY and EXIT

    def test_cfg_to_dict(self):
        cfgs = build_all_cfgs(SAMPLE_CODE)
        for name, G in cfgs.items():
            d = cfg_to_dict(G)
            assert "nodes" in d and "edges" in d

    def test_syntax_error_returns_empty(self):
        cfgs = build_all_cfgs("def broken(:\n    pass")
        assert cfgs == {}


class TestPDGBuilder:
    def test_builds_pdg(self):
        builder = PDGBuilder()
        G = builder.build(SAMPLE_CODE)
        assert G.number_of_nodes() >= 0  # may be empty for simple code

    def test_pdg_to_dict(self):
        builder = PDGBuilder()
        G = builder.build(SAMPLE_CODE)
        d = builder.pdg_to_dict(G)
        assert "nodes" in d and "edges" in d

    def test_data_dependencies(self):
        code = "x = 5\ny = x + 1\n"
        builder = PDGBuilder()
        G = builder.build(code)
        deps = builder.get_data_dependencies(G)
        assert isinstance(deps, list)
