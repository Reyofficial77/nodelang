#!/usr/bin/env node
"use strict";

const { spawnSync } = require("child_process");
const path = require("path");

const pkgRoot = path.resolve(__dirname, "..");

function findPython() {
  const candidates = [];
  if (process.env.NODELANG_PYTHON) {
    candidates.push([process.env.NODELANG_PYTHON, []]);
  }
  if (process.platform === "win32") {
    candidates.push(["py", ["-3"]], ["python", []], ["python3", []]);
  } else {
    candidates.push(["python3", []], ["python", []]);
  }

  for (const [cmd, prefixArgs] of candidates) {
    const check = spawnSync(
      cmd,
      [...prefixArgs, "-c", "import sys; assert sys.version_info >= (3, 10)"],
      { stdio: "ignore" }
    );
    if (check.status === 0) {
      return { cmd, prefixArgs };
    }
  }
  return null;
}

const isTermux =
  process.platform === "android" ||
  Boolean(process.env.TERMUX_VERSION) ||
  (process.env.PREFIX || "").includes("com.termux");

const py = findPython();
if (!py) {
  const hint = isTermux
    ? "On Termux, run: pkg install python"
    : "Install Python 3.10+ or set NODELANG_PYTHON to your python executable path.";
  console.error(`Error: Python 3.10+ is required to run @nodelang/cli.\n${hint}`);
  process.exit(1);
}

const existingPyPath = process.env.PYTHONPATH || "";
const env = {
  ...process.env,
  PYTHONPATH: existingPyPath
    ? `${pkgRoot}${path.delimiter}${existingPyPath}`
    : pkgRoot,
};

const result = spawnSync(
  py.cmd,
  [...py.prefixArgs, "-m", "nodelang", ...process.argv.slice(2)],
  { stdio: "inherit", env }
);

if (result.error) {
  console.error(`Error launching NodeLang: ${result.error.message}`);
  process.exit(1);
}
process.exit(result.status === null ? 1 : result.status);
