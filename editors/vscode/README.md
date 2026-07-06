# Shilp (शिल्प) — VS Code Extension

Syntax highlighting, indentation rules, and **phonetic snippets** for `.shilp` files:
type `agar` and press Tab to get `अगर ...:` — no Devanagari keyboard needed for keywords.

## Install (from source)

```
cd editors/vscode
npm install -g @vscode/vsce   # once
vsce package                  # produces shilp-lang-0.1.0.vsix
code --install-extension shilp-lang-0.1.0.vsix
```

Or for development, copy/symlink this folder into `~/.vscode/extensions/`.
