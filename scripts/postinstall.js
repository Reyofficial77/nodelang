"use strict";

const fs = require("fs");
const os = require("os");
const path = require("path");
const readline = require("readline");
const { spawnSync } = require("child_process");

const pkgRoot = path.resolve(__dirname, "..");
const configHome = process.env.NODELANG_HOME
  ? path.resolve(process.env.NODELANG_HOME)
  : path.join(os.homedir(), ".nodelang");
const configPath = path.join(configHome, "config.json");
const serversPath = path.join(configHome, "servers.json");

const DEFAULTS = {
  host: "127.0.0.1",
  port: 6969,
  open_browser: true,
  default_export_format: "glb",
  workspace: "",
};

function findPython() {
  const candidates =
    process.platform === "win32"
      ? [
          ["py", ["-3"]],
          ["python", []],
          ["python3", []],
        ]
      : [
          ["python3", []],
          ["python", []],
        ];
  for (const [cmd, args] of candidates) {
    const res = spawnSync(
      cmd,
      [...args, "-c", "import sys; assert sys.version_info >= (3, 10)"],
      { stdio: "ignore" }
    );
    if (res.status === 0) return { cmd, args };
  }
  return null;
}

function loadExistingConfig() {
  try {
    if (fs.existsSync(configPath)) {
      const raw = JSON.parse(fs.readFileSync(configPath, "utf-8"));
      if (raw && typeof raw === "object") {
        return {
          host: typeof raw.host === "string" && raw.host.trim() ? raw.host.trim() : DEFAULTS.host,
          port:
            Number.isInteger(Number(raw.port)) && Number(raw.port) >= 1 && Number(raw.port) <= 65535
              ? Number(raw.port)
              : DEFAULTS.port,
          open_browser: typeof raw.open_browser === "boolean" ? raw.open_browser : DEFAULTS.open_browser,
          default_export_format:
            typeof raw.default_export_format === "string" && raw.default_export_format.trim()
              ? raw.default_export_format.trim().replace(/^\./, "").toLowerCase()
              : DEFAULTS.default_export_format,
          workspace: typeof raw.workspace === "string" ? raw.workspace.trim() : DEFAULTS.workspace,
        };
      }
    }
  } catch (_) {}
  return { ...DEFAULTS };
}

function saveConfig(cfg) {
  fs.mkdirSync(configHome, { recursive: true });
  fs.writeFileSync(configPath, JSON.stringify(cfg, null, 2) + "\n", "utf-8");

  let payload = { version: 2, servers: [] };
  try {
    if (fs.existsSync(serversPath)) {
      const parsed = JSON.parse(fs.readFileSync(serversPath, "utf-8"));
      if (parsed && Array.isArray(parsed.servers)) payload = parsed;
    }
  } catch (_) {}

  const wsValid = cfg.workspace && fs.existsSync(cfg.workspace) ? path.resolve(cfg.workspace) : "";
  let updated = false;
  for (const srv of payload.servers) {
    if (
      srv &&
      (srv.is_default || (srv.server_type === "nodelang" && !String(srv.start_command || "").trim()))
    ) {
      srv.host = cfg.host;
      srv.port = cfg.port;
      if (wsValid) srv.workspace = wsValid;
      srv.is_default = true;
      updated = true;
      break;
    }
  }
  if (!updated) {
    payload.servers.unshift({
      id: "default",
      name: "NodeLang",
      host: cfg.host,
      port: cfg.port,
      workspace: wsValid || process.cwd(),
      is_default: true,
      server_type: "nodelang",
      start_command: "",
      logo_path: "",
    });
  }
  payload.version = 2;
  fs.writeFileSync(serversPath, JSON.stringify(payload, null, 2) + "\n", "utf-8");
}

function parseYesNo(raw, fallback) {
  const s = String(raw || "").trim().toLowerCase();
  if (!s) return fallback;
  if (["y", "yes", "ya", "1", "true"].includes(s)) return true;
  if (["n", "no", "tidak", "0", "false"].includes(s)) return false;
  return fallback;
}

function createLineReader() {
  if (process.stdin.isTTY) {
    const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
    return {
      ask: (prompt) => new Promise((resolve) => rl.question(prompt, resolve)),
      close: () => rl.close(),
    };
  }
  // Support piped stdin (used by automated tests and scripted installs)
  let lines = [];
  try {
    lines = fs.readFileSync(0, "utf-8").split(/\r?\n/);
  } catch (_) {}
  let idx = 0;
  return {
    ask: async (prompt) => {
      process.stdout.write(prompt);
      const ans = idx < lines.length ? lines[idx++] : "";
      process.stdout.write("\n");
      return ans;
    },
    close: () => {},
  };
}

async function runInteractiveSetup(py) {
  const cur = loadExistingConfig();
  const reader = createLineReader();
  try {
    console.log("\n=== NodeLang (@nodelang/cli) Setup ===");
    console.log("Tekan Enter jika ingin menggunakan nilai default.\n");

    let port = cur.port;
    while (true) {
      const rawPort = (await reader.ask(`Studio Port [${cur.port}]: `)).trim();
      if (!rawPort) {
        port = cur.port;
        break;
      }
      const num = Number(rawPort);
      if (Number.isInteger(num) && num >= 1 && num <= 65535) {
        port = num;
        break;
      }
      console.log("  Port tidak valid. Masukkan angka 1 - 65535.");
    }

    const host = (await reader.ask(`Bind Host [${cur.host}]: `)).trim() || cur.host;
    const openHint = cur.open_browser ? "Y/n" : "y/N";
    const open_browser = parseYesNo(
      await reader.ask(`Auto-open browser saat server start? [${openHint}]: `),
      cur.open_browser
    );
    const default_export_format =
      (await reader.ask(`Default export format [${cur.default_export_format}]: `))
        .trim()
        .replace(/^\./, "")
        .toLowerCase() || cur.default_export_format;
    const wsLabel = cur.workspace || "folder aktif saat dijalankan";
    const rawWs = (await reader.ask(`Default workspace directory [${wsLabel}]: `)).trim();
    const workspace = rawWs || cur.workspace;

    const cfg = { host, port, open_browser, default_export_format, workspace };
    saveConfig(cfg);
    console.log(`\n[@nodelang/cli] Konfigurasi tersimpan di ${configPath}`);
    console.log(`[@nodelang/cli] Studio default: http://${cfg.host}:${cfg.port}`);

    const installHook = parseYesNo(
      await reader.ask("Install smart `node` shell wrapper sekarang? [Y/n]: "),
      true
    );
    if (installHook && py && !process.env.NODELANG_HOME) {
      const env = { ...process.env, PYTHONPATH: pkgRoot };
      spawnSync(py.cmd, [...py.args, "-m", "nodelang", "install-shell"], {
        stdio: "inherit",
        env,
      });
    }
  } finally {
    reader.close();
  }
}

async function main() {
  const py = findPython();
  if (!py) {
    console.warn(
      "[@nodelang/cli] Note: Python 3.10+ was not detected in PATH. Install Python 3.10+ before running `nodelang`."
    );
  }

  const forceInteractive = process.argv.includes("--interactive");
  const isInteractive =
    forceInteractive ||
    (!process.env.CI &&
      process.env.NODELANG_NONINTERACTIVE !== "1" &&
      Boolean(process.stdin.isTTY) &&
      Boolean(process.stdout.isTTY));

  if (isInteractive) {
    await runInteractiveSetup(py);
    return;
  }

  if (!fs.existsSync(configPath)) {
    saveConfig(DEFAULTS);
  }
  console.log(
    `[@nodelang/cli] Installed with default Studio port ${DEFAULTS.port} (${configPath}).\n` +
      "  Tip: run `nodelang setup` (or reinstall with `--foreground-scripts`) to customize port & settings.\n" +
      "  Tip: run `node src-cli` for the interactive terminal SRC panel."
  );
}

main();
