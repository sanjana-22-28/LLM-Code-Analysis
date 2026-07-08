<<<<<<< HEAD
# 🔍 LLM Code Analysis System

**Intelligent Static Code Analysis, Defect Prediction, and Automated Refactoring Assistance Using Large Language Models and Program Representation Techniques**

> NRI Major Projects 2026 | Python · Flask · Google Gemini · scikit-learn

---

## 📋 Overview

A comprehensive AI-powered code intelligence platform that combines:

| Component | Technology | Purpose |
|---|---|---|
| **Program Representation** | Python `ast`, networkx | AST, CFG, PDG extraction |
| **Static Analysis** | Custom rule engine (11 rules) | Anti-pattern detection |
| **LLM Deep Analysis** | Google Gemini 1.5 Flash | Semantic bug & security analysis |
| **Defect Prediction** | Random Forest + Gradient Boosting | ML risk scoring per file/function |
| **Code Smell Detection** | AST + metrics | 8 classical smell patterns |
| **Refactoring** | Rule-based + LLM | Actionable suggestions with code |
| **Reports** | HTML/JSON | Machine-readable + visual reports |
| **Dashboard** | Flask + CodeMirror | Premium dark-mode web UI |

---

## 🚀 Quick Start

### 1. Install Dependencies
```bash
cd "d:\NRI-MajorProjects 2026 DS\llm_code_analysis"
pip install -r requirements.txt
```

### 2. Configure API Key (Optional — for LLM analysis)
Edit `.env`:
```env
GOOGLE_GEMINI_API_KEY=your_key_here
```
Get a free key at [aistudio.google.com](https://aistudio.google.com/app/apikey)

### 3. Run the Dashboard
```bash
python app.py
```
Open → **http://127.0.0.1:5000**

---

## 📁 Project Structure
```
llm_code_analysis/
├── app.py                          # Flask web application
├── config.py                       # Central configuration
├── requirements.txt
├── .env                            # API keys (not committed)
├── src/
│   ├── parser/
│   │   ├── ast_extractor.py       # AST parsing & metadata
│   │   ├── cfg_builder.py         # Control Flow Graph
│   │   └── pdg_builder.py         # Program Dependency Graph
│   ├── analyzer/
│   │   ├── static_analyzer.py     # 11-rule static checker
│   │   └── llm_analyzer.py        # Google Gemini integration
│   ├── defect_predictor/
│   │   ├── feature_extractor.py   # 25 code metrics
│   │   └── model.py               # RF + GB ensemble model
│   ├── refactoring/
│   │   ├── smell_detector.py      # 8 code smells
│   │   └── refactor_suggester.py  # Refactoring engine
│   └── report/
│       └── report_generator.py    # HTML/JSON reports
├── templates/
│   └── index.html                 # Premium dashboard
├── static/
│   ├── css/styles.css             # Dark glassmorphism UI
│   └── js/main.js                 # Dashboard logic
├── data/
│   └── sample_code/
│       └── buggy_examples.py      # Demo code with 15+ bugs
├── tests/
│   ├── test_parser.py
│   ├── test_analyzer.py
│   └── test_defect_predictor.py
├── models/                        # Auto-created on first run
└── reports/                       # Generated reports
```

---

## 🧪 Running Tests
```bash
python -m pytest tests/ -v --tb=short
```

---

## 🌐 Dashboard Features

### 📝 Code Input
- **Paste editor** with CodeMirror syntax highlighting (Dracula theme)
- **File upload** with drag & drop support
- **Load sample** — instantly loads the buggy demo code

### 📊 Analysis Tabs
| Tab | Description |
|---|---|
| 🛡 Issues | Static analysis findings (ERROR/WARNING/INFO) |
| 🎯 Defect Risk | ML risk score + per-function heatmap |
| 👃 Smells | 8 code smell categories |
| 🔧 Refactoring | Actionable suggestions with code snippets |
| 📊 Metrics | 25 code quality metrics table |
| 🤖 LLM | Gemini deep analysis results |
| 🌳 AST | Visual AST canvas rendering |

### 📄 Reports
Click **Report** to download a styled HTML report with all findings.

---

## 🔬 Technical Details

### Static Rules (11)
| ID | Rule | Severity |
|---|---|---|
| SA001 | Bare `except:` handler | WARNING |
| SA002 | Magic numbers | INFO |
| SA003 | Mutable default arguments | ERROR |
| SA004 | Unused variables | WARNING |
| SA005 | Deep nesting (>4 levels) | WARNING |
| SA006 | Long functions (>50 lines) | WARNING |
| SA007 | Too many parameters (>6) | WARNING |
| SA008 | Missing docstrings | INFO |
| SA009 | Global variables | WARNING |
| SA010 | String concat in loops | WARNING |
| SA011 | Print statements in production | INFO |

### Code Smells (8)
Long Method · Large Class · Long Parameter List · Dead Code · Duplicate Literals · Feature Envy · God Class · Shotgun Surgery

### ML Features (25)
LOC, SLOC, comments, blank lines, comment ratio, avg/max cyclomatic complexity, function count, class count, avg/max function length, imports, globals, avg/max params, avg/max nesting, Halstead volume/difficulty/effort, Maintainability Index, try/except count, assertions, type hints, coupling.

---

## 📌 Notes
- The ML model is **auto-trained** on first run using synthetic data and saved to `models/`
- LLM analysis works **without** an API key (gracefully degrades to show offline message)
- Reports are saved to `reports/` as HTML + JSON
=======
# LLM-Code-Analysis
Frontend &amp; Backend project : Analyzes the LLM Code
>>>>>>> 253e1011abf05b2877023c507a79a89fb1825d6e
