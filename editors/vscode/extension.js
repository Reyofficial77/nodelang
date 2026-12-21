"use strict";

const path = require("path");
const vscode = require("vscode");
const {
  BUILTINS,
  BUILTIN_MAP,
  KEYWORDS,
  EXPORT_EXTENSIONS,
  NODERUST_BUILTINS,
  NODERUST_BUILTIN_MAP,
  NODERUST_KEYWORDS,
  NODERUST_IMPORT_FORMATS,
  isPipeContext,
  isIndentedPipeContext,
  isExportStringContext,
  findEnclosingCall,
  extractDocumentSymbols,
} = require("./languageData");

const TOKEN_TYPES = [
  "keyword",
  "class",
  "function",
  "variable",
  "parameter",
  "number",
  "string",
  "comment",
  "operator",
];
const TOKEN_MODIFIERS = ["declaration", "readonly", "defaultLibrary"];
const SEMANTIC_LEGEND = new vscode.SemanticTokensLegend(TOKEN_TYPES, TOKEN_MODIFIERS);

const KEYWORD_SET = new Set(["create", "let", "fn", "return", "if", "else", "for", "in", "true", "false", "True", "False", "null", "import", "from", "to", "on_start", "on_update"]);
const PRIMITIVE_SET = new Set(["cube", "sphere", "cylinder", "cone", "pyramid", "plane", "capsule", "torus"]);
const CONSTANT_SET = new Set(["PI", "pi", "TAU", "expand", "grid", "line", "stack", "wall", "circle", "spiral", "hex", "scatter", "terrain", "cube_grid"]);

function langPack(languageId) {
  if (languageId === "noderust") {
    return { builtins: NODERUST_BUILTINS, map: NODERUST_BUILTIN_MAP, keywords: NODERUST_KEYWORDS, langId: "noderust" };
  }
  return { builtins: BUILTINS, map: BUILTIN_MAP, keywords: KEYWORDS, langId: "nodelang" };
}

function builtinKind(category) {
  switch (category) {
    case "primitive":
      return vscode.CompletionItemKind.Class;
    case "constant":
      return vscode.CompletionItemKind.Constant;
    default:
      return vscode.CompletionItemKind.Function;
  }
}

function formatBuiltinMarkdown(entry, langId = "nodelang") {
  const md = new vscode.MarkdownString();
  md.appendCodeblock(entry.signature, langId);
  md.appendMarkdown(`\n\n${entry.description}`);
  if (entry.params && entry.params.length > 0) {
    md.appendMarkdown("\n\n**Parameters:**\n");
    for (const p of entry.params) {
      const def = p.default !== null ? ` = \`${p.default}\`` : "";
      md.appendMarkdown(`- \`${p.name}\`${def} — ${p.doc}\n`);
    }
  }
  if (entry.example) {
    md.appendMarkdown("\n**Example:**\n");
    md.appendCodeblock(entry.example, langId);
  }
  return md;
}

function getCallDoc(name, documentText, languageId = "nodelang") {
  const builtin = langPack(languageId).map.get(name);
  if (builtin) return builtin;
  const { functions } = extractDocumentSymbols(documentText);
  const userFn = functions.find((f) => f.name === name);
  if (userFn) {
    return {
      name: userFn.name,
      category: "user",
      signature: userFn.signature,
      params: userFn.params,
      description: languageId === "noderust" ? "User-defined Node Script function in this file." : "User-defined NodeLang function in this file.",
      example: null,
      pipeable: userFn.params.length > 0,
    };
  }
  return null;
}

function createSemanticTokensProvider() {
  return {
    provideDocumentSemanticTokens(document) {
      const builder = new vscode.SemanticTokensBuilder(SEMANTIC_LEGEND);
      const lineCount = document.lineCount;
      let inBlockComment = false;

      for (let lineNum = 0; lineNum < lineCount; lineNum += 1) {
        const text = document.lineAt(lineNum).text;
        const n = text.length;
        let i = 0;
        let prevWord = "";

        while (i < n) {
          if (inBlockComment) {
            const closeIdx = text.indexOf("*/", i);
            if (closeIdx === -1) {
              builder.push(lineNum, i, n - i, TOKEN_TYPES.indexOf("comment"), 0);
              i = n;
            } else {
              builder.push(lineNum, i, closeIdx + 2 - i, TOKEN_TYPES.indexOf("comment"), 0);
              i = closeIdx + 2;
              inBlockComment = false;
            }
            continue;
          }

          const ch = text[i];
          const next = i + 1 < n ? text[i + 1] : "";

          if (ch === " " || ch === "\t") {
            i += 1;
            continue;
          }

          // Line comments
          if (ch === "#" || (ch === "/" && next === "/")) {
            builder.push(lineNum, i, n - i, TOKEN_TYPES.indexOf("comment"), 0);
            break;
          }

          // Block comment start
          if (ch === "/" && next === "*") {
            const closeIdx = text.indexOf("*/", i + 2);
            if (closeIdx === -1) {
              builder.push(lineNum, i, n - i, TOKEN_TYPES.indexOf("comment"), 0);
              inBlockComment = true;
              break;
            }
            builder.push(lineNum, i, closeIdx + 2 - i, TOKEN_TYPES.indexOf("comment"), 0);
            i = closeIdx + 2;
            continue;
          }

          // String literal
          if (ch === '"') {
            let j = i + 1;
            while (j < n) {
              if (text[j] === "\\" && j + 1 < n) {
                j += 2;
                continue;
              }
              if (text[j] === '"') {
                j += 1;
                break;
              }
              j += 1;
            }
            builder.push(lineNum, i, j - i, TOKEN_TYPES.indexOf("string"), 0);
            i = j;
            prevWord = "";
            continue;
          }

          // Number literal
          if (ch >= "0" && ch <= "9") {
            let j = i + 1;
            while (j < n && ((text[j] >= "0" && text[j] <= "9") || text[j] === "_")) j += 1;
            if (text[j] === "." && j + 1 < n && text[j + 1] >= "0" && text[j + 1] <= "9") {
              j += 1;
              while (j < n && ((text[j] >= "0" && text[j] <= "9") || text[j] === "_")) j += 1;
            }
            if ((text[j] === "e" || text[j] === "E") && j + 1 < n) {
              const e1 = text[j + 1];
              const e2 = j + 2 < n ? text[j + 2] : "";
              if ((e1 >= "0" && e1 <= "9") || ((e1 === "+" || e1 === "-") && e2 >= "0" && e2 <= "9")) {
                j += 1;
                if (text[j] === "+" || text[j] === "-") j += 1;
                while (j < n && ((text[j] >= "0" && text[j] <= "9") || text[j] === "_")) j += 1;
              }
            }
            builder.push(lineNum, i, j - i, TOKEN_TYPES.indexOf("number"), 0);
            i = j;
            prevWord = "";
            continue;
          }

          // Identifiers & keywords
          if (/[A-Za-z_]/.test(ch)) {
            let j = i + 1;
            while (j < n && /[A-Za-z0-9_]/.test(text[j])) j += 1;
            const word = text.slice(i, j);
            const rest = text.slice(j);
            const len = j - i;

            if (KEYWORD_SET.has(word)) {
              builder.push(lineNum, i, len, TOKEN_TYPES.indexOf("keyword"), 0);
            } else if (CONSTANT_SET.has(word)) {
              builder.push(lineNum, i, len, TOKEN_TYPES.indexOf("variable"), 1 << TOKEN_MODIFIERS.indexOf("readonly"));
            } else if (PRIMITIVE_SET.has(word)) {
              builder.push(lineNum, i, len, TOKEN_TYPES.indexOf("class"), 1 << TOKEN_MODIFIERS.indexOf("defaultLibrary"));
            } else if (prevWord === "fn") {
              builder.push(lineNum, i, len, TOKEN_TYPES.indexOf("function"), 1 << TOKEN_MODIFIERS.indexOf("declaration"));
            } else if (prevWord === "create" || prevWord === "let" || prevWord === "for") {
              builder.push(lineNum, i, len, TOKEN_TYPES.indexOf("variable"), 1 << TOKEN_MODIFIERS.indexOf("declaration"));
            } else if (/^\s*:(?!\s*(?:\/\/.*|#.*)?$)/.test(rest)) {
              builder.push(lineNum, i, len, TOKEN_TYPES.indexOf("parameter"), 0);
            } else if (BUILTIN_MAP.has(word) || NODERUST_BUILTIN_MAP.has(word)) {
              builder.push(lineNum, i, len, TOKEN_TYPES.indexOf("function"), 1 << TOKEN_MODIFIERS.indexOf("defaultLibrary"));
            } else if (/^\s*\(/.test(rest)) {
              builder.push(lineNum, i, len, TOKEN_TYPES.indexOf("function"), 0);
            } else {
              builder.push(lineNum, i, len, TOKEN_TYPES.indexOf("variable"), 0);
            }

            prevWord = word;
            i = j;
            continue;
          }

          // Multi-char operators
          const three = text.slice(i, i + 3);
          const two = text.slice(i, i + 2);
          if (three === "..=") {
            builder.push(lineNum, i, 3, TOKEN_TYPES.indexOf("operator"), 0);
            i += 3;
            prevWord = "";
            continue;
          }
          if (["->", "|>", "..", "==", "!=", "<=", ">=", "&&", "||"].includes(two)) {
            builder.push(lineNum, i, 2, TOKEN_TYPES.indexOf("operator"), 0);
            i += 2;
            prevWord = "";
            continue;
          }
          if ("+-*/%=<>!".includes(ch)) {
            builder.push(lineNum, i, 1, TOKEN_TYPES.indexOf("operator"), 0);
            i += 1;
            prevWord = "";
            continue;
          }

          i += 1;
          prevWord = "";
        }
      }

      return builder.build();
    },
  };
}

function createCompletionProvider() {
  return {
    provideCompletionItems(document, position) {
      const items = [];
      const pack = langPack(document.languageId);
      const linePrefix = document.lineAt(position).text.slice(0, position.character);
      const docText = document.getText();
      const textBefore = docText.slice(0, document.offsetAt(position));
      const { vars, functions } = extractDocumentSymbols(docText);

      // Node Script `import <file> from <format>` format suggestions
      if (document.languageId === "noderust" && /\bfrom\s+[A-Za-z]*$/.test(linePrefix)) {
        for (const fmt of NODERUST_IMPORT_FORMATS) {
          const item = new vscode.CompletionItem(fmt, vscode.CompletionItemKind.EnumMember);
          item.detail = `Import format (${fmt})`;
          item.sortText = `0_${fmt}`;
          items.push(item);
        }
        return items;
      }

      // 0. Inside export("... ."): suggest supported 3D file extensions
      if (isExportStringContext(linePrefix)) {
        for (const fmt of EXPORT_EXTENSIONS) {
          const item = new vscode.CompletionItem(fmt.ext, vscode.CompletionItemKind.File);
          item.detail = `.${fmt.ext} - ${fmt.detail}`;
          item.insertText = fmt.ext;
          item.sortText = `0_${fmt.ext}`;
          items.push(item);
        }
        return items;
      }

      // 1. Pipe context (`->`, `|>`, or indented line under `...:`): prioritize pipeable transforms & scene functions
      if (isPipeContext(linePrefix) || isIndentedPipeContext(textBefore)) {
        for (const entry of pack.builtins) {
          if (!entry.pipeable) continue;
          const item = new vscode.CompletionItem(entry.name, builtinKind(entry.category));
          item.detail = entry.signature;
          item.documentation = formatBuiltinMarkdown(entry, pack.langId);
          item.insertText = new vscode.SnippetString(entry.pipeSnippet || entry.snippet);
          item.sortText = `0_${entry.name}`;
          items.push(item);
        }
        for (const fn of functions) {
          const item = new vscode.CompletionItem(fn.name, vscode.CompletionItemKind.Function);
          item.detail = fn.signature;
          item.documentation = new vscode.MarkdownString(`User-defined function \`${fn.signature}\``);
          const rest = fn.params.slice(1).map((p, i) => `\${${i + 1}:${p.name}}`).join(", ");
          item.insertText = new vscode.SnippetString(`${fn.name}(${rest})`);
          item.sortText = `1_${fn.name}`;
          items.push(item);
        }
        return items;
      }

      // 2. Inside a known call: suggest named parameter labels
      const call = findEnclosingCall(textBefore);
      if (call) {
        const doc = getCallDoc(call.name, docText, document.languageId);
        if (doc && doc.params.length > 0) {
          const startIdx = call.isPiped ? 1 : 0;
          for (let i = startIdx; i < doc.params.length; i += 1) {
            const p = doc.params[i];
            if (p.name === "items" || p.name === "args" || p.name === "values") continue;
            const item = new vscode.CompletionItem(`${p.name}:`, vscode.CompletionItemKind.Property);
            const defaultVal = p.default !== null ? p.default : "";
            item.detail = defaultVal ? `named arg (default: ${defaultVal})` : "named arg";
            item.documentation = new vscode.MarkdownString(p.doc);
            item.insertText = new vscode.SnippetString(`${p.name}: \${1:${defaultVal}}`);
            item.sortText = `0_${String(i).padStart(2, "0")}_${p.name}`;
            items.push(item);
          }
        }
      }

      // 3. General builtins
      for (const entry of pack.builtins) {
        const item = new vscode.CompletionItem(entry.name, builtinKind(entry.category));
        item.detail = entry.signature;
        item.documentation = formatBuiltinMarkdown(entry, pack.langId);
        item.insertText = new vscode.SnippetString(entry.snippet);
        const rank = entry.category === "primitive" ? "1" : entry.category === "transform" || entry.category === "scene" ? "2" : "3";
        item.sortText = `${rank}_${entry.name}`;
        items.push(item);
      }

      // 4. Document symbols (user functions & variables)
      for (const fn of functions) {
        const item = new vscode.CompletionItem(fn.name, vscode.CompletionItemKind.Function);
        item.detail = fn.signature;
        item.documentation = new vscode.MarkdownString(`User-defined function \`${fn.signature}\``);
        const argList = fn.params.map((p, i) => `\${${i + 1}:${p.name}}`).join(", ");
        item.insertText = new vscode.SnippetString(`${fn.name}(${argList})`);
        item.sortText = `1_user_${fn.name}`;
        items.push(item);
      }

      for (const v of vars) {
        const item = new vscode.CompletionItem(v, vscode.CompletionItemKind.Variable);
        item.detail = "variable";
        item.sortText = `1_var_${v}`;
        items.push(item);
      }

      // 5. Keywords
      for (const kw of pack.keywords) {
        const item = new vscode.CompletionItem(kw.name, vscode.CompletionItemKind.Keyword);
        item.detail = kw.detail;
        item.insertText = new vscode.SnippetString(kw.snippet);
        item.sortText = `4_${kw.name}`;
        items.push(item);
      }

      return items;
    },
  };
}

function createHoverProvider() {
  return {
    provideHover(document, position) {
      const range = document.getWordRangeAtPosition(position, /[A-Za-z_][A-Za-z0-9_]*/);
      if (!range) return null;
      const word = document.getText(range);
      const doc = getCallDoc(word, document.getText(), document.languageId);
      if (!doc) return null;
      if (doc.category === "user") {
        const md = new vscode.MarkdownString();
        md.appendCodeblock(`fn ${doc.signature}`, document.languageId);
        md.appendMarkdown(`\n\n${doc.description}`);
        return new vscode.Hover(md, range);
      }
      return new vscode.Hover(formatBuiltinMarkdown(doc, document.languageId), range);
    },
  };
}

function createSignatureHelpProvider() {
  return {
    provideSignatureHelp(document, position) {
      const textBefore = document.getText().slice(0, document.offsetAt(position));
      const call = findEnclosingCall(textBefore);
      if (!call) return null;

      const doc = getCallDoc(call.name, document.getText(), document.languageId);
      if (!doc || !doc.params || doc.params.length === 0) return null;

      const sig = new vscode.SignatureInformation(doc.signature, new vscode.MarkdownString(doc.description));
      sig.parameters = doc.params.map((p) => {
        const label = p.default !== null ? `${p.name} = ${p.default}` : p.name;
        return new vscode.ParameterInformation(label, new vscode.MarkdownString(p.doc));
      });

      const help = new vscode.SignatureHelp();
      help.signatures = [sig];
      help.activeSignature = 0;
      const activeIdx = call.argIndex + (call.isPiped ? 1 : 0);
      help.activeParameter = Math.min(Math.max(activeIdx, 0), sig.parameters.length - 1);
      return help;
    },
  };
}

let sharedTerminal = null;

function getOrCreateTerminal(cwd) {
  if (sharedTerminal && sharedTerminal.exitStatus === undefined) {
    return sharedTerminal;
  }
  sharedTerminal = vscode.window.createTerminal({ name: "NodeLang", cwd });
  return sharedTerminal;
}

async function runActiveFile() {
  const editor = vscode.window.activeTextEditor;
  if (!editor) {
    vscode.window.showWarningMessage("Open a .node file to run it with NodeLang.");
    return;
  }
  const doc = editor.document;
  if (doc.isDirty) {
    await doc.save();
  }
  const filePath = doc.fileName;
  const cwd = path.dirname(filePath);
  const terminal = getOrCreateTerminal(cwd);
  terminal.show(true);
  terminal.sendText(`nodelang "${filePath}"`);
}

async function runActiveNodeRustFile() {
  const editor = vscode.window.activeTextEditor;
  if (!editor) {
    vscode.window.showWarningMessage("Open a .ns file to run it with Node Rust.");
    return;
  }
  const doc = editor.document;
  if (doc.isDirty) {
    await doc.save();
  }
  const filePath = doc.fileName;
  const cwd = path.dirname(filePath);
  const terminal = getOrCreateTerminal(cwd);
  terminal.show(true);
  terminal.sendText(`node-rust run "${filePath}"`);
}

function activate(context) {
  const selector = [{ language: "nodelang" }, { language: "noderust" }];

  context.subscriptions.push(
    vscode.languages.registerDocumentSemanticTokensProvider(
      selector,
      createSemanticTokensProvider(),
      SEMANTIC_LEGEND
    ),
    vscode.languages.registerCompletionItemProvider(
      selector,
      createCompletionProvider(),
      ">",
      ":",
      "(",
      ",",
      " ",
      "\t",
      "."
    ),
    vscode.languages.registerHoverProvider(selector, createHoverProvider()),
    vscode.languages.registerSignatureHelpProvider(
      selector,
      createSignatureHelpProvider(),
      "(",
      ","
    ),
    vscode.commands.registerCommand("nodelang.runFile", runActiveFile),
    vscode.commands.registerCommand("noderust.runFile", runActiveNodeRustFile)
  );
}

function deactivate() {
  sharedTerminal = null;
}

module.exports = { activate, deactivate };
