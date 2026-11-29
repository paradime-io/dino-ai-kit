#!/usr/bin/env node
// npx entry point: maps flags onto install.sh or install.ps1 and runs it.
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const argv = process.argv.slice(2);
const known = ["--check", "--with-claude", "--with-codex", "--with-cli", "--help"];

// --mcp-url takes a value; every other option is a switch.
const flags = [];
let mcpUrl = "";
for (let i = 0; i < argv.length; i += 1) {
  if (argv[i] === "--mcp-url" && i + 1 < argv.length) {
    mcpUrl = argv[i + 1];
    i += 1;
  } else if (argv[i].startsWith("--mcp-url=")) {
    mcpUrl = argv[i].slice("--mcp-url=".length);
  } else if (known.includes(argv[i])) {
    flags.push(argv[i]);
  } else {
    console.error(`Unknown option: ${argv[i]}. Options: ${known.join(", ")}, --mcp-url <url>`);
    process.exit(64);
  }
}

let command;
let args;
if (process.platform === "win32") {
  // --with-claude becomes -WithClaude
  const toPowerShell = (flag) =>
    "-" + flag.slice(2).split("-").map((part) => part[0].toUpperCase() + part.slice(1)).join("");
  command = "powershell";
  args = ["-ExecutionPolicy", "Bypass", "-File", join(root, "install.ps1"), ...flags.map(toPowerShell)];
  if (mcpUrl) args.push("-McpUrl", mcpUrl);
} else {
  command = "bash";
  args = [join(root, "install.sh"), ...flags];
  if (mcpUrl) args.push("--mcp-url", mcpUrl);
}

const result = spawnSync(command, args, { stdio: "inherit" });
process.exit(result.status ?? 1);
