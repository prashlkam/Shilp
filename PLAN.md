# Shilp (शिल्प) — A Hindi Programming Language: Design & Build Plan

Shilp is an interpreted programming language for India, written in Hindi (Devanagari script), whose semantics are **identical to Python**. A Shilp program is a Python program with Hindi keywords, Hindi built-ins, Hindi identifiers, and Hindi runtime output (errors, warnings, tracebacks).

---

## 1. Guiding principles

1. **Semantics are Python, verbatim.** No new language features, no changed behavior. If it works in Python, the Hindi-spelled equivalent works in Shilp, with the same result.
2. **One-to-one, reversible mapping.** Every Shilp source file must be mechanically convertible to canonical Python and back. This makes the language testable against CPython itself.
3. **Lean on CPython, don't rebuild it.** We do not write a parser, compiler, or VM. Shilp is a thin, well-tested translation layer over the CPython runtime.
4. **Hindi-first UX.** Everything the learner sees — prompts, errors, warnings, docs — is in Hindi. English leaks only where unavoidable (third-party libraries), and those cases are documented.
5. **Data-driven word tables.** All Hindi↔English mappings live in data files (TOML/JSON), not code, so the same engine can later ship Marathi, Tamil, Bangla, etc. as language packs.

## 2. Architecture decision

### Options considered

| Approach | Effort | Fidelity to Python | Verdict |
|---|---|---|---|
| **A. Token-level transpiler over CPython** | Low–medium | Perfect (CPython executes the code) | ✅ **Chosen** |
| B. Fork CPython's grammar/pegen and rebuild keywords | Very high | Perfect but couples us to CPython internals; painful upgrades | ❌ |
| C. Hand-written tree-walking interpreter in Python | Very high | Will never fully match Python semantics (descriptors, MRO, async, GC…) | ❌ |
| D. Naive string find/replace preprocessor | Trivial | Broken (corrupts strings, comments, f-strings) | ❌ |

### Chosen design: A — tokenize, remap, compile, run

Key insight: **CPython already accepts Devanagari identifiers.** Python 3 identifiers follow Unicode XID rules, and Devanagari letters qualify. So `योग = 5` is valid Python today. The only things standing between Hindi source and CPython are:

1. Keywords (`अगर` → `if`) — these arrive from Python's own `tokenize` module as ordinary `NAME` tokens, so a token-stream pass can rewrite them safely without touching strings, comments, or f-string contents.
2. Built-in names (`छापो` → `print`) — handled at **runtime** by injecting Hindi aliases into `builtins`, not by rewriting tokens (so user code can shadow them, exactly like Python).
3. Devanagari numeric literals (`१२.५` → `12.5`) — a token-level literal rewrite.
4. Output in Hindi — an exception hook + warning hook + translated REPL, wrapped around execution.

Execution pipeline for `shilp chalao program.shilp`:

```
.shilp source (UTF-8, Devanagari)
   │  tokenize (Python's own tokenizer — Hindi keywords are NAME tokens)
   ▼
token stream remap: keyword table + Devanagari digits  →  canonical Python tokens
   │  untokenize (line/column numbers preserved 1:1)
   ▼
compile() → code object   (filename kept as the .shilp path)
   │
   ▼
exec() in a namespace where builtins carries Hindi aliases (छापो, लंबाई, …)
   │
   ▼
sys.excepthook / warnings hook → Hindi traceback renderer
(shows the original Hindi source line — line numbers match because the
 remap is token-for-token)
```

Why this wins:

- **Line/column fidelity.** Token-level rewriting preserves positions, so tracebacks point at the real Hindi source line with no source-map machinery.
- **Free correctness.** Every Python feature — decorators, generators, `async`/`await`, walrus, match statements, f-strings — works on day one because CPython runs it.
- **Free upgrades.** New Python version → add any new keywords to the word table. Done.
- **Testable against ground truth.** Translate Python programs to Shilp mechanically, run both, diff the outputs.

Pin to a floor of **Python ≥ 3.12** (modern f-string tokenization, fine-grained error locations that we can translate well).

## 3. Language specification (what gets written in Phase 0)

A `SPEC.md` (bilingual Hindi/English) defining:

### 3.1 Keywords — full table (all 35 hard keywords + soft keywords)

Draft mapping (to be reviewed by Hindi-language educators in Phase 0; multi-word terms use `_` since keywords must be single NAME tokens):

| Python | Shilp | Python | Shilp |
|---|---|---|---|
| `if` | `अगर` | `class` | `वर्ग` |
| `elif` | `अन्यथा_अगर` | `def` | `कार्य` |
| `else` | `अन्यथा` | `return` | `वापस` |
| `for` | `हर` | `lambda` | `लैम्ब्डा` |
| `in` | `में` | `pass` | `छोड़ो` |
| `while` | `जब_तक` | `yield` | `उपज` |
| `break` | `तोड़ो` | `import` | `आयात` |
| `continue` | `जारी` | `from` | `से` |
| `and` | `और` | `as` | `जैसा` |
| `or` | `या` | `with` | `साथ` |
| `not` | `नहीं` | `try` | `कोशिश` |
| `is` | `है` | `except` | `पकड़ो` |
| `True` | `सत्य` | `finally` | `अंत_में` |
| `False` | `असत्य` | `raise` | `उठाओ` |
| `None` | `रिक्त` | `assert` | `दावा` |
| `global` | `वैश्विक` | `del` | `हटाओ` |
| `nonlocal` | `गैर_स्थानीय` | `async` | `असिंक` |
| `await` | `प्रतीक्षा` | `match`/`case` (soft) | `मिलान` / `मामला` |

Example program:

```
कार्य अभिवादन(नाम):
    अगर नाम == "":
        वापस "नमस्ते, दुनिया!"
    अन्यथा:
        वापस f"नमस्ते, {नाम}!"

हर व्यक्ति में ["अर्जुन", "प्रिया", "कबीर"]:
    छापो(अभिवादन(व्यक्ति))
```

Rules to specify: Shilp keywords are reserved (a variable named `अगर` is a syntax error, reported in Hindi); English Python keywords in a `.shilp` file are **not** keywords and simply become identifiers (so `if` used as a variable name is legal, though linted against).

### 3.2 Built-ins (~75 names)

Hindi aliases injected into `builtins` at startup. Draft highlights: `print→छापो`, `input→पूछो`, `len→लंबाई`, `range→श्रेणी`, `int→पूर्णांक`, `float→दशमलव`, `str→पाठ`, `list→सूची`, `dict→शब्दकोश`, `set→समुच्चय`, `tuple→टपल`, `bool→बूल`, `type→प्रकार`, `open→खोलो`, `sum→योग`, `min→न्यूनतम`, `max→अधिकतम`, `sorted→क्रमबद्ध`, `enumerate→क्रमांकित`, `abs→निरपेक्ष`, `round→पूर्णन`, `help→सहायता` (with Hindi help text for aliased names). English originals remain available (they're the same objects), which preserves compatibility with copied Python snippets.

### 3.3 Literals & lexical details

- **Devanagari digits `०–९`** accepted in numeric literals; transpiler rewrites to ASCII. ASCII digits also accepted. (Runtime `int("१२")` already works in CPython.)
- Strings, comments, operators, indentation: exactly Python. Decision recorded: **operators stay symbolic** (`+ - * / == :` …) — they are language-neutral and keep the token mapping trivial.
- File extension: **`.shilp`**. Encoding: UTF-8 only.

### 3.4 What stays English (v1 scope line)

- **Methods and attributes** (`.append`, `.keys`, `.split`) stay English in v1. Aliasing methods requires wrapping/proxying every object type — it breaks identity/isinstance semantics and violates principle 1. Revisit in Phase 5 via documentation and editor autocomplete instead.
- **Third-party libraries** (`numpy` etc.) — importable as-is; names stay English.
- **Standard library** — English in v1; Phase 5 adds Hindi façade modules for the teaching-relevant slice (`गणित` → `math`, `यादृच्छिक` → `random`, `समय` → `time`), which are thin re-export modules, not rewrites.

## 4. Hindi runtime output (the differentiator)

### 4.1 Error translation layer (`shilp/truti/`)

- **Exception class names**: catalog mapping all ~65 built-in exception types → Hindi (`NameError`→`नाम त्रुटि`, `TypeError`→`प्रकार त्रुटि`, `ZeroDivisionError`→`शून्य से भाग त्रुटि`, `IndentationError`→`हाशिया त्रुटि`, `FileNotFoundError`→`फ़ाइल नहीं मिली`, …).
- **Message catalog**: CPython error messages are format strings; catalog the ~150 most common patterns (regex → Hindi template with captured values re-inserted, identifiers/values shown verbatim). Example: `name 'x' is not defined` → `नाम 'x' परिभाषित नहीं है`. **Fallback rule**: untranslated messages show Hindi type name + original English message — never crash the translator.
- **Traceback renderer**: custom `sys.excepthook` printing `अनुरेखण (सबसे हालिया कॉल अंतिम):`, Hindi frame lines (`फ़ाइल "खेल.shilp", पंक्ति ५, कार्य मुख्य में`), the original Hindi source line with CPython's `^^^` error-range markers, and the translated message. Devanagari digits for line numbers (configurable).
- **Syntax errors** need special care: they occur at *our* compile step, so we own them fully — translate and point into the Hindi source. The keyword remapper also reverse-maps any Python keyword appearing inside a message back to its Hindi spelling.
- **Warnings**: `warnings` hook translating the standard warning categories the same way.
- **"Did you mean?"**: CPython 3.12 suggestions pass through; ours additionally suggests the Hindi keyword when a user types an English one (`if` detected where `अगर` expected → `क्या आपका मतलब 'अगर' था?`). This single feature will save learners hours.

### 4.2 REPL

`code.InteractiveConsole` subclass with the remap hook per line: Hindi banner, `>>>`/`...` prompts (possibly `॥` themed), Hindi errors, readline history, and `सहायता()` in Hindi.

## 5. Toolchain & deliverables

```
shilp/
├── pyproject.toml               # pip install shilp → `shilp` command
├── SPEC.md                      # bilingual language spec
├── shilp/
│   ├── cli.py                   # shilp chalao <file> | shilp repl | shilp anuvad <file>
│   ├── transpiler.py            # tokenize → remap → untokenize (core, ~300 lines)
│   ├── shabdkosh/               # DATA: keywords.toml, builtins.toml (per-language-pack)
│   ├── nidhi.py                 # Hindi builtins injection
│   ├── truti/                   # exception/message/traceback translation catalogs
│   ├── repl.py
│   └── importer.py              # import hook so Shilp modules can आयात each other
├── tests/
├── docs/                        # Hindi-first tutorial + reference
└── editors/vscode/              # syntax highlighting, snippets, keyword autocomplete
```

CLI surface (Hindi subcommands, English aliases kept):
- `shilp chalao खेल.shilp` (run) · `shilp` (REPL) · `shilp anuvad खेल.shilp` (emit the canonical Python — a built-in "show me the Python" teaching/debugging tool and the bridge for graduating learners) · `shilp jaanch` (syntax check).

**Import hook** (`importer.py`): a `MetaPathFinder`/`Loader` on `sys.meta_path` that finds `.shilp` files, runs them through the transpiler, and compiles — so multi-file Shilp projects and `आयात मेरा_मॉड्यूल` just work, with `.pyc`-style caching for speed.

**Editor support**: VS Code extension (TextMate grammar for `.shilp`, keyword snippets, transliteration-friendly autocomplete — type `agar`, get `अगर`) and a Pygments lexer (docs + syntax highlighting everywhere). Typing Devanagari is the biggest practical friction; the extension's phonetic autocomplete is the mitigation, alongside OS-level tools (Google Input Tools / m17n).

**Playground website** (Phase 4): Pyodide in the browser + the transpiler = zero-install Shilp, critical for schools. On-screen phonetic keyboard included.

## 6. Testing strategy

1. **Transpiler unit tests** — every keyword, Devanagari digits, strings/comments/f-strings *not* rewritten, nesting, position preservation.
2. **Round-trip property test** — Shilp → Python → Shilp is byte-identical; `ast.parse` of transpiled output equals the AST of hand-written reference Python.
3. **Differential execution** — a corpus of Python programs machine-converted to Shilp; run both under CPython and Shilp, diff stdout/exit codes. Seed the corpus with suitable snippets from CPython's own test suite.
4. **Error-catalog snapshot tests** — golden files for every cataloged error in Hindi; a coverage report of catalog hit-rate on a corpus of common beginner mistakes.
5. **Native-speaker review** — Hindi educators review keyword choices, error phrasing, and docs before each release (grammar in error templates is easy to get wrong: gender/number agreement when values are interpolated).

## 7. Phases & milestones

**Phase 0 — Specification (1–2 weeks)**
Finalize keyword/builtin word tables with Hindi educators; write SPEC.md; decide policy on Roman-Hindi (Hinglish) alternate spellings (recommendation: Devanagari-only in v1, alias table architecture keeps the door open). *Exit: SPEC.md signed off.*

**Phase 1 — MVP interpreter (2–3 weeks)**
Transpiler core, `shilp chalao`, all keywords, ~20 builtins, minimal error translation (type names only), 50-program test corpus passing. *Exit: the greeting program above runs and a `NameError` prints in Hindi.*

**Phase 2 — Complete runtime UX (3–4 weeks)**
Full builtin table, full exception-name catalog + top-150 message catalog, Hindi traceback renderer with source lines, Devanagari numerals, warnings, REPL, import hook, "did you mean" for English keywords. *Exit: differential test suite green; error snapshot suite green.*

**Phase 3 — Toolchain (2–3 weeks)**
PyPI packaging, `shilp anuvad`, VS Code extension, Pygments lexer, standalone offline installer (PyInstaller) for schools without pip/network. *Exit: `pip install shilp` works on Linux/Windows/macOS.*

**Phase 4 — Docs & playground (3–4 weeks, parallelizable)**
Hindi-first tutorial (10 lessons), reference manual, 30 annotated example programs, browser playground on Pyodide, teacher's guide. *Exit: a Hindi-speaking beginner can go from zero to loops+functions without English.*

**Phase 5 — Ecosystem (ongoing)**
Hindi façade modules for teaching-relevant stdlib (`गणित`, `यादृच्छिक`, `समय`, `कछुआ`→`turtle`); second language pack (e.g., Marathi) to prove the data-driven design; community word-list contribution process.

## 8. Risks & open questions

| Risk | Mitigation |
|---|---|
| Keyword word choices feel unnatural to native speakers | Phase 0 educator review; treat words as data → cheap to revise before 1.0; prefer everyday Hindi over Sanskritized technical coinages |
| Error message translation is unbounded (CPython has thousands) | Catalog top ~150 by beginner frequency; graceful English fallback with Hindi type name; measure catalog hit-rate in tests |
| Devanagari typing friction | Editor phonetic autocomplete, playground on-screen keyboard, docs for OS input methods |
| Methods/stdlib remain English → mixed-script code | Explicit v1 scope line in spec + docs; façades in Phase 5; `shilp anuvad` frames English-Python as the graduation path, not a wall |
| CPython version drift (new keywords, changed messages) | CI matrix against supported Python versions; keywords are data; message catalog has fallback by design |
| Homoglyph/confusable identifiers (Devanagari + Latin lookalikes) | Linter warning for mixed-script identifiers |

Open questions for Phase 0: final word choices (`अगर` vs `यदि`, `कार्य` vs `परिभाषा`); Devanagari digits in *output* on/off by default; whether English keyword usage should be a hard error or a warning; name/branding check on "Shilp" (शिल्प = craft/artifact — fits well).

---

*Total estimated effort to a polished 1.0 (end of Phase 4): roughly 3 months for one developer, or ~6 weeks for two (Phases 3/4 parallelize cleanly). The MVP that runs real Hindi programs with Hindi errors exists at the end of Phase 1, ~4–5 weeks in.*
