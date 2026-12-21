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

const isTermux =
  process.platform === "android" ||
  Boolean(process.env.TERMUX_VERSION) ||
  (process.env.PREFIX || "").includes("com.termux");

const BANNER = [
  "███╗   ██╗ ██████╗ ██████╗ ███████╗██╗      █████╗ ███╗   ██╗ ██████╗ ",
  "████╗  ██║██╔═══██╗██╔══██╗██╔════╝██║     ██╔══██╗████╗  ██║██╔════╝ ",
  "██╔██╗ ██║██║   ██║██║  ██║█████╗  ██║     ███████║██╔██╗ ██║██║  ███╗",
  "██║╚██╗██║██║   ██║██║  ██║██╔══╝  ██║     ██╔══██║██║╚██╗██║██║   ██║",
  "██║ ╚████║╚██████╔╝██████╔╝███████╗███████╗██║  ██║██║ ╚████║╚██████╔╝",
  "╚═╝  ╚═══╝ ╚═════╝ ╚═════╝ ╚══════╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═══╝ ╚═════╝ ",
  "                   [ // NPM SETUP // v0.1.1 // ]                      ",
];

const HOSTS = ["127.0.0.1", "0.0.0.0"];
const FORMATS = ["glb", "obj", "stl", "gltf", "ply", "3mf", "usda", "dae"];

const orange = (s, c) => (c ? `\x1b[1;38;5;208m${s}\x1b[0m` : s);
const deepOrange = (s, c) => (c ? `\x1b[38;5;202m${s}\x1b[0m` : s);
const amber = (s, c) => (c ? `\x1b[38;5;214m${s}\x1b[0m` : s);
const dim = (s, c) => (c ? `\x1b[38;5;245m${s}\x1b[0m` : s);
const selected = (s, c) => (c ? `\x1b[1;38;5;16;48;5;208m${s}\x1b[0m` : s);

function hasTermuxOpenUrl() {
  if (!isTermux) return false;
  const res = spawnSync("which", ["termux-open-url"], { stdio: "ignore" });
  return res.status === 0;
}

const DEFAULTS = {
  host: "127.0.0.1",
  port: 6969,
  open_browser: !isTermux || hasTermuxOpenUrl(),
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

function readKeyTTY() {
  return new Promise((resolve) => {
    const onData = (buf) => {
      cleanup();
      const s = buf.toString("utf-8");
      if (s === "\x1b[A") return resolve("UP");
      if (s === "\x1b[B") return resolve("DOWN");
      if (s === "\x1b[C") return resolve("RIGHT");
      if (s === "\x1b[D") return resolve("LEFT");
      if (s === "\r" || s === "\n") return resolve("ENTER");
      if (s === "\x03") return resolve("CTRL_C");
      if (s === "\x1b") return resolve("ESC");
      if (s === "\t") return resolve("DOWN");
      resolve(s.toLowerCase());
    };
    const cleanup = () => {
      process.stdin.removeListener("data", onData);
      try {
        process.stdin.setRawMode(false);
      } catch (_) {}
      process.stdin.pause();
    };
    try {
      process.stdin.setRawMode(true);
    } catch (_) {}
    process.stdin.resume();
    process.stdin.once("data", onData);
  });
}

function askLineTTY(prompt) {
  const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
  return new Promise((resolve) =>
    rl.question(prompt, (ans) => {
      rl.close();
      resolve(ans);
    })
  );
}

async function runArrowMenuTTY(py) {
  const useColor = Boolean(process.stdout.isTTY);
  let cfg = loadExistingConfig();
  let installHook = true;
  let cursor = 0;
  let notice = "";
  let done = false;
  let saved = false;

  const rows = () => [
    ["Studio Port", String(cfg.port)],
    ["Bind Host", cfg.host],
    ["Auto-open Browser", cfg.open_browser ? "ON" : "OFF"],
    ["Default Export Format", cfg.default_export_format.toUpperCase()],
    ["Default Workspace", cfg.workspace || "(active directory)"],
    ["Install 'node' Wrapper", installHook ? "YES" : "NO"],
    ["[ Save & Apply ]", ""],
    ["[ Reset Defaults ]", ""],
    ["[ Cancel / Exit ]", ""],
  ];

  const render = () => {
    const list = rows();
    const border = deepOrange("+" + "-".repeat(70) + "+", useColor);
    const out = BANNER.map((l, i) => (i < 3 ? orange(l, useColor) : i < 6 ? deepOrange(l, useColor) : amber(l, useColor)));
    out.push(border);
    list.forEach(([label, val], idx) => {
      const sel = idx === cursor;
      const body = `${sel ? ">> " : "   "}${val ? label.padEnd(28) + " : " + val : label}`.padEnd(68);
      const styled = sel ? selected(body, useColor) : idx === 6 ? amber(body, useColor) : body;
      out.push(deepOrange("| ", useColor) + styled + deepOrange(" |", useColor));
      if (idx === 5) out.push(border);
    });
    out.push(border);
    if (notice) out.push(amber(`  > ${notice}`, useColor));
    out.push(dim("  Up/Down: Move  |  Left/Right: Change  |  Enter: Select/Edit  |  Q: Exit", useColor));
    process.stdout.write("\x1b[2J\x1b[H" + out.join("\n") + "\n");
  };

  process.stdout.write("\x1b[?25l");
  try {
    while (!done) {
      render();
      const key = await readKeyTTY();
      if (key === "q" || key === "ESC" || key === "CTRL_C") {
        done = true;
      } else if (key === "UP") {
        cursor = (cursor - 1 + 9) % 9;
      } else if (key === "DOWN") {
        cursor = (cursor + 1) % 9;
      } else if (key === "LEFT" || key === "RIGHT") {
        const step = key === "LEFT" ? -1 : 1;
        if (cursor === 0) cfg.port = Math.max(1, Math.min(65535, cfg.port + step));
        else if (cursor === 1) cfg.host = HOSTS[(Math.max(0, HOSTS.indexOf(cfg.host)) + step + HOSTS.length) % HOSTS.length];
        else if (cursor === 2) cfg.open_browser = !cfg.open_browser;
        else if (cursor === 3) cfg.default_export_format = FORMATS[(Math.max(0, FORMATS.indexOf(cfg.default_export_format)) + step + FORMATS.length) % FORMATS.length];
        else if (cursor === 5) installHook = !installHook;
      } else if (key === "ENTER") {
        if (cursor === 0) {
          process.stdout.write("\x1b[?25h\n");
          const raw = (await askLineTTY(`Studio Port [${cfg.port}]: `)).trim();
          process.stdout.write("\x1b[?25l");
          if (raw) {
            const n = Number(raw);
            if (Number.isInteger(n) && n >= 1 && n <= 65535) {
              cfg.port = n;
              notice = `Port updated to ${n}`;
            } else notice = "Invalid port (must be 1-65535)";
          }
        } else if (cursor === 1) {
          process.stdout.write("\x1b[?25h\n");
          const raw = (await askLineTTY(`Bind Host [${cfg.host}]: `)).trim();
          process.stdout.write("\x1b[?25l");
          if (raw) cfg.host = raw;
        } else if (cursor === 2) {
          cfg.open_browser = !cfg.open_browser;
        } else if (cursor === 3) {
          cfg.default_export_format = FORMATS[(Math.max(0, FORMATS.indexOf(cfg.default_export_format)) + 1) % FORMATS.length];
        } else if (cursor === 4) {
          process.stdout.write("\x1b[?25h\n");
          const raw = (await askLineTTY(`Default Workspace [${cfg.workspace || "active dir"}]: `)).trim();
          process.stdout.write("\x1b[?25l");
          cfg.workspace = raw;
        } else if (cursor === 5) {
          installHook = !installHook;
        } else if (cursor === 6) {
          saved = true;
          done = true;
        } else if (cursor === 7) {
          cfg = { ...DEFAULTS };
          installHook = true;
          notice = `Reset to defaults (port ${DEFAULTS.port})`;
        } else if (cursor === 8) {
          done = true;
        }
      }
    }
  } finally {
    process.stdout.write("\x1b[?25h\n");
  }

  if (!saved) {
    console.log("[@nodelang/cli] Setup cancelled. Existing configuration unchanged.");
    return;
  }
  saveConfig(cfg);
  console.log(amber(`[@nodelang/cli] Saved config : ${configPath}`, useColor));
  console.log(amber(`[@nodelang/cli] Studio URL   : http://${cfg.host}:${cfg.port}`, useColor));
  if (installHook && py && !process.env.NODELANG_HOME) {
    spawnSync(py.cmd, [...py.args, "-m", "nodelang", "install-shell"], {
      stdio: "inherit",
      env: { ...process.env, PYTHONPATH: pkgRoot },
    });
  }
}

async function runPipedSetup(py) {
  const cur = loadExistingConfig();
  let lines = [];
  try {
    lines = fs.readFileSync(0, "utf-8").split(/\r?\n/);
  } catch (_) {}
  let idx = 0;
  const ask = (prompt) => {
    process.stdout.write(prompt + "\n");
    return idx < lines.length ? lines[idx++] : "";
  };

  BANNER.forEach((l) => console.log(l));
  console.log("Press Enter to keep default values.\n");

  let port = cur.port;
  while (true) {
    const rawPort = ask(`Studio Port [${cur.port}]: `).trim();
    if (!rawPort) break;
    const num = Number(rawPort);
    if (Number.isInteger(num) && num >= 1 && num <= 65535) {
      port = num;
      break;
    }
    console.log("  Invalid port. Enter a number between 1 and 65535.");
  }
  const host = ask(`Bind Host [${cur.host}]: `).trim() || cur.host;
  const open_browser = parseYesNo(ask(`Auto-open browser? [${cur.open_browser ? "Y/n" : "y/N"}]: `), cur.open_browser);
  const default_export_format = ask(`Default export format [${cur.default_export_format}]: `).trim().replace(/^\./, "").toLowerCase() || cur.default_export_format;
  const workspace = ask(`Default workspace [${cur.workspace || "active dir"}]: `).trim() || cur.workspace;

  const cfg = { host, port, open_browser, default_export_format, workspace };
  saveConfig(cfg);
  console.log(`\n[@nodelang/cli] Saved config to ${configPath}`);
  console.log(`[@nodelang/cli] Default Studio: http://${cfg.host}:${cfg.port}`);

  const installHook = parseYesNo(ask("Install smart `node` shell wrapper now? [Y/n]: "), true);
  if (installHook && py && !process.env.NODELANG_HOME) {
    spawnSync(py.cmd, [...py.args, "-m", "nodelang", "install-shell"], {
      stdio: "inherit",
      env: { ...process.env, PYTHONPATH: pkgRoot },
    });
  }
}

async function main() {
  const py = findPython();
  if (!py) {
    const installHint = isTermux
      ? "Run `pkg install python` on Termux before running `nodelang`."
      : "Install Python 3.10+ before running `nodelang`.";
    console.warn(`[@nodelang/cli] Note: Python 3.10+ was not detected in PATH. ${installHint}`);
  }

  const forceInteractive = process.argv.includes("--interactive");
  const isTTY = Boolean(process.stdin.isTTY) && Boolean(process.stdout.isTTY);
  if (isTTY && !process.env.CI && process.env.NODELANG_NONINTERACTIVE !== "1") {
    await runArrowMenuTTY(py);
    return;
  }
  if (forceInteractive) {
    await runPipedSetup(py);
    return;
  }

  if (!fs.existsSync(configPath)) {
    saveConfig(DEFAULTS);
  }
  console.log(
    `[@nodelang/cli] Installed with default Studio port ${DEFAULTS.port} (${configPath}).\n` +
      "  Tip: run `nodelang setup` (or reinstall with `--foreground-scripts`) for the interactive orange setup menu.\n" +
      "  Tip: run `node src-cli` for the interactive terminal SRC panel."
  );
}

main();
