# Shilp language packs: build plan

**Goal:** write and run Shilp in any of the 22 scheduled Indian languages, through packs named `shilp-ta`, `shilp-kn`, `shilp-mr` and so on that are easy to install, switch between and use.

**Approach:** make the engine language-neutral first, then add languages as pure data. No pack contains code. Hindi becomes the first pack and stays built in, so existing programs keep working.

Status: phases 0 to 2 are done, and draft packs exist for Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu and Urdu. **None has been reviewed by fluent speakers yet, and nothing is on PyPI.** Builds on principle 5 of [PLAN.md](PLAN.md) ("data-driven word tables").

---

## 1. What using it should feel like

```
pip install shilp                 # Hindi works immediately, as today
shilp lang add ta                 # install Tamil
shilp lang use ta                 # make Tamil the default
shilp                             # Tamil REPL
shilp new vanakkam.shilp          # new file, already marked as Tamil
shilp vanakkam.shilp              # run it
```

| Command | What it does |
|---|---|
| `shilp lang` | Show the current language and the installed packs |
| `shilp lang list --all` | Show every available pack and its review status |
| `shilp lang add ta kn mr` | Install packs |
| `shilp lang add ./shilp_ta-1.0-py3-none-any.whl` | Install offline, for example from a USB stick in a school |
| `shilp lang use ta` | Set the default language |
| `shilp lang remove ta` | Remove a pack |
| `shilp lang words ta` | Print the keyword and builtin cheat sheet |
| `shilp --lang ta file.shilp` | Use a language for one run |
| `shilp anuvad a.shilp --to kn` | Convert a program's keywords and builtins to another language |

- `lang` is an ASCII word that works whichever pack is active. `bhasha` is an alias.
- Packs can add their own command names. `chalao`, `anuvad` and `jaanch` remain, as do `run`, `translate` and `check`.
- `add` accepts a code, an English name or a native name: `ta`, `tamil`, `தமிழ்`.
- In the REPL, `:lang kn` switches language without losing variables.

## 2. How Shilp decides which language to use

There are two separate settings. Mixing them up would make programs behave differently on different computers.

**Source language**: which keywords a file uses. First match wins:

1. A marker in the first two lines of the file: `# shilp: ta`
2. `language = "ta"` in the nearest `shilp.toml` (project setting)
3. `--lang`, then the `SHILP_LANG` environment variable
4. The user's default from `shilp lang use`
5. Hindi

**Display language**: the language of errors, help and prompts. This is `--lang`, then `SHILP_LANG`, then the user's default, then Hindi.

So a Tamil speaker can run a Kannada program and read its errors in Tamil. Keywords quoted inside an error use the *file's* language, because that is what the reader sees in the code.

`shilp new` and `shilp anuvad --to` write the marker automatically. If an unmarked file looks like another language, the error names the fix: "This looks like Hindi. Add `# shilp: hi` as the first line."

All files keep the `.shilp` extension, and a program can import modules written in different languages.

## 3. What testing the current code showed

These were checked against commit `622710f` on Python 3.14, and on 3.12 where noted. The rows marked **fixed** are done.

| Finding | Consequence |
|---|---|
| **Fixed.** `तोड़ो` typed with the single character `ड़` (U+095C) was not recognised as `break`. It looks identical but gave a `NameError`. `छोड़ो` and `पकड़ो` failed the same way. | Normalize words before keyword lookup. Bangla (`ড়`, `য়`) and Tamil (`கொ`) have the same variants. |
| Invisible joiners (ZWJ/ZWNJ) are allowed in names on Python 3.14 but **rejected on 3.12**, which Shilp supports. Names with and without them count as different. | Pack words must not need joiners. Ignore joiners when matching keywords, and give a clear error for them in names on older Pythons. |
| **Fixed.** Only Devanagari digits worked. Digits in all 11 other digit sets tested were rejected. | Accept every script's digits in any file. |
| **Fixed.** Builtins were added globally. One word can mean different things in Hindi and Marathi, so two packs would have overwritten each other. | Give each module its own builtins. |
| **Fixed.** The `^` marker under syntax errors used the Python column, not the Hindi one, so it could point to the wrong place. | Map columns back to the source, and measure display width for combining characters. |
| **Fixed.** Python-to-Shilp conversion did not notice when a variable name was also a keyword. `हर = 1` became `for = 1`. | Report clashes instead of converting. This matters much more when converting between languages. |
| **Fixed.** About 60 lines of Python contained fixed Hindi text (CLI, REPL, errors). | Move all of it into pack data. |

## 4. Pack design

### 4.1 Contents

```
packs/shilp-ta/
├── pyproject.toml          # name = "shilp-ta", entry point "shilp.packs"
├── README.md
├── shilp_ta/
│   ├── __init__.py         # empty
│   └── pack.toml           # everything: about 300 entries
└── examples/namaste.shilp
```

One file per language, with the Python name on the left so that gaps are easy to spot:

```toml
[pack]
code = "ta"
name_en = "Tamil"
name = "தமிழ்"
digits = "௦௧௨௩௪௫௬௭௮௯"
status = "draft"            # draft → reviewed → stable
pack_format = 1

[keywords]                  # 38 entries
if = "எனில்"

[builtins]                  # a list gives extra spellings, main one first
print = "அச்சிடு"

[exceptions]                # 64 display names
[messages]                  # 65 error messages, by id
[ui]                        # commands, prompts and tracebacks
[commands]                  # optional: the language's own command names
```

Exception names double as code: `சுழியால் வகுத்தல் பிழை` can be caught as `சுழியால்_வகுத்தல்_பிழை`.

**To correct a pack**, edit its `pack.toml`, then run `python3 -m unittest tests.test_packs`.
**To add a language**, copy a pack folder, translate it, and add the language to `JNAT` in
[shilp/bhasha.py](shilp/bhasha.py) and to the list in `tests/test_packs.py`.
After either change, run `python3 tools/build_vscode.py --package` to update the VS Code extension.

### 4.2 Error patterns stay in the core

If every pack kept Python's English patterns, all 22 would need fixing whenever Python rewords an error. Instead:

- The core holds the patterns, each with an id: `name_undefined`.
- Packs hold only the translation: `name_undefined = "..."`.
- Anything a pack hasn't translated falls back to Python's **English** text, never to Hindi.

### 4.3 Packs can't run code

A pack is checked before use, whichever way it was installed:

- Only TOML files are read. Nothing in the pack is imported or executed.
- Keywords and builtins may only map to a fixed list of real Python names.
- Message templates may only use simple placeholders such as `{0}`.

### 4.4 Naming

- Use the two-letter ISO code where there is one, otherwise the three-letter code (`kok`, `mai`, `sat`).
- For a second script, add a suffix: `shilp-sd-deva` for Sindhi in Devanagari.

## 5. Installing packs

**`shilp lang add` puts packs in Shilp's own data folder** (`~/.local/share/shilp/packs` on Linux, and the equivalent on Windows and macOS) instead of calling `pip`. Many Linux systems, including Arch-based ones, block `pip install` outside a virtual environment, and the standalone binary has no `pip` at all. A data folder works the same everywhere and needs no admin rights.

- Downloads come from PyPI over HTTPS and are checked against the published SHA-256.
- `pip install shilp-ta` and `pip install "shilp[ta]"` also work, for people who manage environments. Shilp finds those packs through the `shilp.packs` entry point.
- `shilp[all]` installs every stable pack.
- The standalone binary includes every stable pack, so schools can work fully offline.

Before release, check that `shilp` and the `shilp-*` names are available on PyPI, and reserve them.

## 6. Engine changes

| File | Change |
|---|---|
| `shabdkosh/` | Replace import-time globals with a `Pack` object, plus loading, checking and discovery. Move Hindi into the pack format. |
| `transpiler.py` | Take a `Pack`. Normalize words, use the pack's digits, return a column map. |
| `nidhi.py` | Build a separate builtins table per language instead of changing the global one. |
| `importer.py` | Work out each file's language and give each module its own builtins. |
| `truti/` | Take the display pack and the source pack. Use message ids and correct `^` positions. |
| `cli.py`, `repl.py` | Move text to `ui.toml`. Add `lang`, `new`, `--lang` and `anuvad --to`. |
| `lexer.py`, `editors/vscode/` | Generate highlighting, snippets and phonetic completion from pack data. |
| New `config.py` | Language selection rules, `shilp.toml` and user settings. |

`shilp_se_python(source)` and `python_se_shilp(source)` keep working, with Hindi as the default.

## 7. Languages and order

Each wave proves something before the next one starts.

| Wave | Packs | What it proves |
|---|---|---|
| **1** | Marathi `mr`, Tamil `ta`, Kannada `kn` | Marathi shares a script with Hindi, so it tests separation. Tamil and Kannada test new scripts and word endings. |
| **2** | Bangla `bn`, Telugu `te`, Gujarati `gu`, Malayalam `ml`, Punjabi `pa`, Odia `or` | The process scales. Bangla tests letter variants, Malayalam tests joiners. |
| **3** | Urdu `ur`, Assamese `as`, Nepali `ne`, Sanskrit `sa`, Konkani `kok`, Maithili `mai` | Urdu tests right-to-left text. |
| **4** | Dogri `doi`, Bodo `brx`, Manipuri `mni`, Santali `sat`, Kashmiri `ks`, Sindhi `sd` | Less common scripts, and languages written in more than one. |

With built-in Hindi, that covers all 22 scheduled languages.

**Needs extra care**

- **Urdu, Kashmiri, Sindhi:** right-to-left words mixed with left-to-right operators can display in a confusing order. Test in VS Code and common terminals before committing to a release.
- **Sindhi, Kashmiri, Manipuri, Santali, Konkani:** used in more than one script. Ask reviewers which should be the default.
- **Tamil, Kannada, Telugu, Malayalam:** endings attach to words, which breaks when a variable name is inserted. Write messages so that inserted names stand alone.

## 8. Getting the words right

Word choice is the biggest risk to quality, and tests can't catch it.

1. Draft each pack from a shared English glossary that explains what every keyword *does*. `for` must not be translated as "for the sake of".
2. Automatic checks catch missing entries, clashes and invalid names.
3. At least two fluent speakers review each pack, ideally including one who teaches programming.
4. A few beginners try the five example programs.

**Rules for words:** prefer everyday words over formal coinages. Use a familiar loanword if people really say it. Join multi-word terms with `_`. Avoid joiners.

| Status | Meaning | Availability |
|---|---|---|
| `draft` | Complete and passes checks, not reviewed | Installs with a notice; words may change |
| `reviewed` | Approved by two fluent speakers | Normal install |
| `stable` | Tried by learners; words are frozen | Included in `shilp[all]` and the binary |

If a word changes after `reviewed`, the old one keeps working as an alias for a release.

## 9. Testing

Every pack runs the same tests automatically, so adding a language needs no new test code.

- **Completeness:** every keyword, builtin, exception, message and UI string is present.
- **Validity:** words are valid names on every supported Python version, are normalized, and contain no joiners.
- **No clashes:** no word means two things within a pack.
- **Same results:** convert Python programs to the language, run both, compare output.
- **Round trip:** language → Python → language gives the original text back, apart from native digits, which become `0-9`.
- **Mixed programs:** a Hindi program importing Marathi and Tamil modules.
- **Install:** `add`, `use` and `remove` on Linux, Windows and macOS, both online and offline.
- **Compatibility:** all 49 existing Hindi tests still pass.

Run on Python 3.12 to 3.15.

## 10. Phases

| Phase | Work | Done when |
|---|---|---|
| **0. Fix the base** (done) | Fix letter variants, `^` positions and name clashes for Hindi. Add a `.gitignore` and remove committed cache files. | Each fix has a test |
| **1. Neutral engine** (done) | `Pack` object, pack format, Hindi moved to data, separate builtins, message ids | All Hindi tests pass, and no Hindi text is left in Python code |
| **2. Switching** (done; tested on Linux only) | Language rules, `shilp lang`, `shilp new`, `--lang`, REPL switching, installer | A test pack can be added, used and removed on all three systems |
| **3. Wave 1** (drafts written; review pending) | `mr`, `ta`, `kn`, pack template, contributor guide, shared tests | All three are `reviewed`, and a mixed-language program runs |
| **4. Editor and release** (VS Code and Linux binary done; Pygments and PyPI pending) | Generated VS Code and Pygments support, PyPI releases, new binary | A new user can install Tamil and run a program using only the README |
| **5. Waves 2 to 4** (wave 2 and Urdu drafted) | The remaining 18 packs | Each pack reaches `reviewed` |

Phases 0 to 3 are sequential. After that, packs are independent and can be written in parallel. Reviewers, not code, will set the pace, so start looking for them during phase 1.

**First release:** phases 0 to 4, with Hindi, Marathi, Tamil and Kannada.

## 11. Out of scope for now

- Translating methods (`.append`) and library names. They stay in English, as [SPEC.md](SPEC.md) says.
- Changing word order. `x is not None` keeps Python's order in every language.
- Translating variable names, comments or strings with `anuvad --to`.
- Writing keywords in Latin letters. Phonetic typing help covers this in the editor.

## 12. Decisions needed

| Question | Recommendation |
|---|---|
| Keep packs in this repo or in separate ones? | This repo, under `packs/`. One change can then update the engine and every pack. |
| Should Hindi stay built in? | Yes. Existing users and files are unaffected. |
| Can `draft` packs be published? | Yes, clearly labelled. It is the easiest way to attract reviewers. |
| Who reviews each language? | Open. This is the main dependency for phases 3 and 5. |
