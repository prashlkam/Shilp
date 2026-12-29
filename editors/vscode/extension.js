// Completions in the file's own language, and a way to choose that language.
// The words come from languages.json, made by tools/build_vscode.py.
"use strict";

const vscode = require("vscode");

// Same rules as shilp/bhasha.py: a comment in the first two lines, then the
// nearest shilp.toml, then the default.
const MARKER = /^\uFEFF?[ \t]*#.*?\bshilp:[ \t]*([A-Za-z-]+)/;
const WORD = /[\p{L}\p{M}\p{N}_\u200c\u200d]+$/u;

let languages = {};

function marker(document) {
  for (let i = 0; i < Math.min(2, document.lineCount); i++) {
    const found = MARKER.exec(document.lineAt(i).text);
    if (found) return { code: found[1].toLowerCase(), line: i };
  }
  return null;
}

async function projectLanguage(uri) {
  if (uri.scheme === "untitled") return null;
  for (let folder = vscode.Uri.joinPath(uri, ".."); ; ) {
    try {
      const bytes = await vscode.workspace.fs.readFile(vscode.Uri.joinPath(folder, "shilp.toml"));
      // `language` is a top-level key, so stop at the first [table]
      const top = new TextDecoder().decode(bytes).split(/^[ \t]*\[/m)[0];
      const found = /^[ \t]*language[ \t]*=[ \t]*["']([A-Za-z-]+)["']/m.exec(top);
      return found ? found[1].toLowerCase() : null;
    } catch {
      // no settings file here: look one folder up
    }
    const parent = vscode.Uri.joinPath(folder, "..");
    if (parent.path === folder.path) return null;
    folder = parent;
  }
}

async function languageOf(document) {
  return marker(document)?.code
    ?? (await projectLanguage(document.uri))
    ?? vscode.workspace.getConfiguration("shilp", document.uri).get("defaultLanguage", "hi");
}

const KINDS = {
  keyword: vscode.CompletionItemKind.Keyword,
  class: vscode.CompletionItemKind.Class,
  function: vscode.CompletionItemKind.Function,
};

async function complete(document, position) {
  const before = document.lineAt(position.line).text.slice(0, position.character);
  const typed = WORD.exec(before)?.[0] ?? "";
  const start = position.character - typed.length;
  if (before[start - 1] === "." || /^\p{N}/u.test(typed)) return [];
  const language = languages[await languageOf(document)];
  if (!language) return [];

  const range = new vscode.Range(position.line, start, position.line, position.character);
  const latin = /^[A-Za-z_]+$/.test(typed);
  const wanted = typed.toLowerCase();
  // VS Code filters on one text per item, so give it the spelling being typed.
  const spelling = (native, others) =>
    latin ? others.find((s) => s && s.toLowerCase().startsWith(wanted)) : native;

  const items = [];
  for (const [word, english, roman, kind] of language.words) {
    const filter = spelling(word, [roman, english]);
    if (!filter) continue;
    const item = new vscode.CompletionItem({ label: word, description: english }, KINDS[kind]);
    item.detail = roman ? `${roman} · ${english}` : english;
    item.filterText = filter;
    item.insertText = word;
    item.range = range;
    items.push(item);
  }
  // Whole blocks make sense only at the start of a line.
  if (!before.slice(0, start).trim()) {
    for (const [word, key, roman, body] of language.snippets) {
      const filter = spelling(word, [roman, key]);
      if (!filter) continue;
      const item = new vscode.CompletionItem(
        { label: `${word} …`, description: key }, vscode.CompletionItemKind.Snippet);
      item.filterText = filter;
      item.insertText = new vscode.SnippetString(body);
      item.documentation = body.replace(/\$\{\d+:([^}]*)\}|\$\d+/g, (_, text) => text ?? "");
      item.range = range;
      items.push(item);
    }
  }
  return new vscode.CompletionList(items, true); // ask again after each letter
}

async function chooseLanguage() {
  const editor = vscode.window.activeTextEditor;
  if (editor?.document.languageId !== "shilp") return;
  const { document } = editor;
  const current = await languageOf(document);
  const choice = await vscode.window.showQuickPick(
    Object.entries(languages).map(([code, l]) => ({
      label: l.name, description: code === current ? `${code} ✓` : code, code,
    })),
    { placeHolder: "Language of this file (its existing words are not translated)" });
  if (!choice) return;
  const old = marker(document);
  await editor.edit((edit) => {
    if (old) {
      const text = document.lineAt(old.line).text;
      const end = MARKER.exec(text)[0].length;
      edit.replace(new vscode.Range(old.line, end - old.code.length, old.line, end), choice.code);
    } else {
      // keep a #! line first
      const line = document.lineAt(0).text.startsWith("#!") && document.lineCount > 1 ? 1 : 0;
      edit.insert(new vscode.Position(line, 0), `# shilp: ${choice.code}\n`);
    }
  });
}

async function activate(context) {
  const file = vscode.Uri.joinPath(context.extensionUri, "languages.json");
  languages = JSON.parse(new TextDecoder().decode(await vscode.workspace.fs.readFile(file))).languages;

  const status = vscode.window.createStatusBarItem("shilp.language", vscode.StatusBarAlignment.Right, 100);
  status.name = "Shilp language";
  status.command = "shilp.chooseLanguage";
  status.tooltip = "Language of this Shilp file";
  let latest = 0;
  const refresh = async () => {
    const turn = ++latest;
    const document = vscode.window.activeTextEditor?.document;
    if (document?.languageId !== "shilp") return status.hide();
    const code = await languageOf(document);
    if (turn !== latest) return; // the user has moved on meanwhile
    status.text = languages[code] ? `शिल्प: ${languages[code].name}` : `शिल्प: ${code}?`;
    status.show();
  };

  context.subscriptions.push(
    status,
    vscode.languages.registerCompletionItemProvider("shilp", { provideCompletionItems: complete }),
    vscode.commands.registerCommand("shilp.chooseLanguage", chooseLanguage),
    vscode.window.onDidChangeActiveTextEditor(refresh),
    vscode.workspace.onDidOpenTextDocument(refresh),
    vscode.workspace.onDidSaveTextDocument(refresh),
    vscode.workspace.onDidChangeConfiguration(refresh),
    vscode.workspace.onDidChangeTextDocument((e) => {
      if (e.contentChanges.some((c) => c.range.start.line < 2)) refresh();
    }));
  await refresh();
}

module.exports = { activate };
