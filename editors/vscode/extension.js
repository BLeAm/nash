const vscode = require("vscode");
const { LanguageClient } = require("vscode-languageclient/node");

let client;

function activate() {
  const command = vscode.workspace.getConfiguration("nash").get("path", "nash");
  client = new LanguageClient(
    "nash",
    "Nash",
    { command, args: ["--lsp"] },
    { documentSelector: [{ language: "nash" }] }
  );
  client.start().catch((e) => vscode.window.showErrorMessage(`Nash: cannot start '${command} --lsp': ${e.message}`));
}

function deactivate() {
  return client && client.stop();
}

module.exports = { activate, deactivate };
