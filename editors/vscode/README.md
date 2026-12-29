# Shilp (शिल्प) — VS Code Extension

Highlighting, indentation and **phonetic completion** for `.shilp` files in Hindi, Bengali, Gujarati,
Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu and Urdu.

You don't need an Indian-language keyboard for keywords and builtins. Type a word's sound or its Python
name, then press Tab:

| File language | Type | Get |
|---|---|---|
| Hindi | `agar` or `if` | `अगर` |
| Tamil | `achchitu` or `print` | `அச்சிடு` |
| Urdu | `chhapo` or `print` | `چھاپو` |

At the start of a line, entries ending in `…` insert a whole block, such as `if`/`else` or `try`/`except`.

## Choosing the language

The extension uses the same rules as Shilp: a first line such as `# shilp: ta`, then the nearest
`shilp.toml`, then the `shilp.defaultLanguage` setting (Hindi unless you change it).

The status bar shows the current file's language. Click it, or run **Shilp: Choose File Language**, to
change it. This changes the `# shilp:` line only; to translate a program, use `shilp translate file.shilp --to ta`.

Files without a `# shilp:` line are highlighted with the words of all 11 languages.

Except for Hindi, the words are drafts that fluent speakers have not reviewed yet. Most Latin spellings
are worked out automatically, so some may not be how you would write them.

## Install

From the repository's root folder:

```
code --install-extension dist/shilp-lang-0.1.0.vsix
```

## Changing words

The word lists come from Shilp's language packs. After editing a pack, run this (it needs only Python):

```
python tools/build_vscode.py --package
```

It regenerates `languages.json`, `language-configuration.json` and the grammar, and writes the `.vsix`
to `dist/`. Better Latin spellings go in `APNE` in that script.
