"""
Flask Application — LLM Code Analysis System
Main entry point for the web dashboard.
"""
import os
import json
import uuid
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, render_template, request, jsonify, send_file, session
from flask_cors import CORS

from config import FLASK_SECRET, FLASK_DEBUG, FLASK_HOST, FLASK_PORT, UPLOADS_DIR

# Core modules
from src.parser.ast_extractor import ASTExtractor, build_ast_tree_json
from src.parser.cfg_builder import build_all_cfgs, cfg_to_dict
from src.parser.pdg_builder import PDGBuilder
from src.analyzer.static_analyzer import StaticAnalyzer
from src.analyzer.llm_analyzer import LLMAnalyzer
from src.defect_predictor.model import DefectPredictor
from src.refactoring.smell_detector import SmellDetector
from src.refactoring.refactor_suggester import RefactoringSuggester
from src.report.report_generator import ReportGenerator

# ── App setup ─────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = FLASK_SECRET
CORS(app)

# Singletons (shared across requests)
static_analyzer    = StaticAnalyzer()
llm_analyzer       = LLMAnalyzer()
defect_predictor   = DefectPredictor()
refactor_suggester = RefactoringSuggester()
pdg_builder        = PDGBuilder()
report_generator   = ReportGenerator()

# In-memory session store
_analysis_cache: dict = {}


# ── Routes ─────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html", llm_available=llm_analyzer.is_available())


@app.route("/analyze", methods=["POST"])
def analyze():
    """Full analysis pipeline endpoint."""
    try:
        # Get source code from form or file upload
        source = ""
        filename = "pasted_code.py"

        if "file" in request.files and request.files["file"].filename:
            file = request.files["file"]
            filename = file.filename
            source = file.read().decode("utf-8", errors="replace")
        elif request.form.get("code"):
            source = request.form["code"]
        elif request.is_json:
            data = request.get_json()
            source = data.get("code", "")
            filename = data.get("filename", "pasted_code.py")

        if not source.strip():
            return jsonify({"error": "No code provided"}), 400

        # Save uploaded file
        fid = str(uuid.uuid4())[:8]
        upload_path = os.path.join(UPLOADS_DIR, f"{fid}_{filename}")
        with open(upload_path, "w", encoding="utf-8") as f:
            f.write(source)

        # ── 1. AST Extraction ──────────────────────────────────────────
        extractor = ASTExtractor(source)
        ast_data  = extractor.extract()
        ast_tree  = build_ast_tree_json(source)

        # ── 2. CFG ────────────────────────────────────────────────────
        cfgs     = build_all_cfgs(source)
        cfg_data = {name: cfg_to_dict(g) for name, g in cfgs.items()}

        # ── 3. PDG ────────────────────────────────────────────────────
        pdg_G    = pdg_builder.build(source)
        pdg_data = pdg_builder.pdg_to_dict(pdg_G)

        # ── 4. Static Analysis ────────────────────────────────────────
        static_findings = static_analyzer.analyze(source)
        static_summary  = static_analyzer.summary(static_findings)

        # ── 5. LLM Analysis ───────────────────────────────────────────
        llm_findings = llm_analyzer.analyze(source, ast_data)

        # ── 6. Defect Prediction ──────────────────────────────────────
        defect_result  = defect_predictor.predict(source)
        fn_predictions = defect_predictor.predict_per_function(source, ast_data)

        # ── 7. Code Smells ────────────────────────────────────────────
        smells = SmellDetector().detect(source)

        # ── 8. Refactoring ────────────────────────────────────────────
        refactoring = refactor_suggester.suggest(source)

        # ── Assemble result ───────────────────────────────────────────
        result = {
            "id"                 : fid,
            "filename"           : filename,
            "timestamp"          : datetime.now().isoformat(),
            "source_preview"     : source[:500],
            "ast_data"           : ast_data,
            "ast_tree"           : ast_tree,
            "cfg_data"           : cfg_data,
            "pdg_data"           : pdg_data,
            "static_findings"    : static_findings,
            "static_summary"     : static_summary,
            "llm_findings"       : llm_findings,
            "defect_prediction"  : defect_result,
            "fn_predictions"     : fn_predictions,
            "smells"             : smells,
            "refactoring"        : refactoring,
            "llm_available"      : llm_analyzer.is_available(),
        }

        # Cache for report download
        _analysis_cache[fid] = result

        # Generate report
        report_paths = report_generator.generate(result, filename)
        result["report_html"] = report_paths["html"]
        result["report_id"]   = report_paths["id"]

        return jsonify(result)

    except Exception as e:
        import traceback
        return jsonify({"error": str(e), "traceback": traceback.format_exc()}), 500


@app.route("/report/<report_id>")
def download_report(report_id: str):
    """Download/view a generated HTML report."""
    from config import REPORTS_DIR
    html_path = os.path.join(REPORTS_DIR, f"report_{report_id}.html")
    if os.path.exists(html_path):
        return send_file(html_path)
    return "Report not found", 404


@app.route("/report/json/<analysis_id>")
def download_json(analysis_id: str):
    """Download JSON analysis results."""
    from config import REPORTS_DIR
    json_path = os.path.join(REPORTS_DIR, f"report_{analysis_id}.json")
    if os.path.exists(json_path):
        return send_file(json_path, as_attachment=True,
                         download_name=f"analysis_{analysis_id}.json")
    return "Report not found", 404


@app.route("/api/llm-status")
def llm_status():
    return jsonify({
        "available": llm_analyzer.is_available(),
        "model"    : "gemini-1.5-flash",
    })


@app.route("/api/sample")
def sample_code():
    """Return sample buggy Python code for demo."""
    sample_path = os.path.join(os.path.dirname(__file__), "data", "sample_code", "buggy_examples.py")
    if os.path.exists(sample_path):
        with open(sample_path, encoding="utf-8") as f:
            return jsonify({"code": f.read()})
    return jsonify({"code": "# No sample code found"})


if __name__ == "__main__":
    print("""
╔══════════════════════════════════════════════════════╗
║  🔍 LLM Code Analysis System — Starting Server      ║
║  URL: http://127.0.0.1:5000                          ║
╚══════════════════════════════════════════════════════╝
    """)
    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=FLASK_DEBUG)
