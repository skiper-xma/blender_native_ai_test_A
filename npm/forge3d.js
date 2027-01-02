#!/usr/bin/env node
"use strict";
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const extract = require("extract-zip");

const REPOSITORY = "skiper-xma/blender_native_ai_test_A";
const DEFAULT_REF = "main";
const EXTENSION_ID = "forge3d";

function say(message) { console.log("[Forge3D] " + message); }
function fail(message, code = 1) {
  console.error("[Forge3D] ERROR: " + message);
  process.exit(code);
}
function run(command, args) {
  const result = spawnSync(command, args, { stdio: "inherit", windowsHide: true });
  if (result.error) throw new Error(result.error.message);
  if (result.status !== 0) throw new Error(command + " exited with code " + result.status);
}
function findBlender(explicit) {
  if (explicit && fs.existsSync(explicit)) return explicit;
  if (process.env.BLENDER_EXECUTABLE && fs.existsSync(process.env.BLENDER_EXECUTABLE)) return process.env.BLENDER_EXECUTABLE;
  const candidates = [];
  if (process.platform === "win32") {
    const base = path.join(process.env.ProgramFiles || "C:\\Program Files", "Blender Foundation");
    if (fs.existsSync(base)) {
      for (const entry of fs.readdirSync(base).sort().reverse()) candidates.push(path.join(base, entry, "blender.exe"));
    }
  } else if (process.platform === "darwin") {
    candidates.push("/Applications/Blender.app/Contents/MacOS/Blender");
  }
  for (const candidate of candidates) {
    if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) return candidate;
  }
  const lookup = process.platform === "win32" ? "where.exe" : "which";
  const found = spawnSync(lookup, ["blender"], { encoding: "utf8", windowsHide: true });
  if (found.status === 0 && found.stdout) {
    const candidate = found.stdout.split(/\r?\n/).map(s => s.trim()).find(Boolean);
    if (candidate) return candidate;
  }
  return null;
}
function findPython() {
  const options = process.platform === "win32"
    ? [{ command: "py", args: ["-3"] }, { command: "python", args: [] }]
    : [{ command: "python3", args: [] }, { command: "python", args: [] }];
  for (const option of options) {
    const check = spawnSync(option.command, [...option.args, "--version"], { encoding: "utf8", windowsHide: true });
    if (!check.error && check.status === 0) return option;
  }
  return null;
}
function parseArgs(args) {
  const result = { command: args[0] || "help", ref: DEFAULT_REF, blender: null };
  for (let i = 1; i < args.length; i += 1) {
    if (args[i] === "--ref" && args[i + 1]) result.ref = args[++i];
    else if (args[i] === "--blender" && args[i + 1]) result.blender = args[++i];
    else if (args[i] === "--help" || args[i] === "-h") result.command = "help";
    else fail("Unknown option: " + args[i], 2);
  }
  if (!/^[A-Za-z0-9._/-]+$/.test(result.ref) || result.ref.includes("..")) fail("Invalid Git ref.");
  return result;
}
function showHelp() {
  console.log([
    "Forge3D CLI",
    "",
    "Usage:",
    "  forge3d install [--ref main] [--blender PATH]",
    "  forge3d install-local [--blender PATH]",
    "  forge3d update [--ref main] [--blender PATH]",
    "  forge3d uninstall [--blender PATH]",
    "  forge3d doctor",
    "  forge3d help",
    "",
    "Environment: BLENDER_EXECUTABLE may point to your Blender executable."
  ].join("\n"));
}
async function downloadSource(ref) {
  const url = "https://codeload.github.com/" + REPOSITORY + "/zip/refs/heads/" + encodeURIComponent(ref).replace(/%2F/g, "/");
  const response = await fetch(url, { headers: { "User-Agent": "forge3d-blender-cli" } });
  if (!response.ok) throw new Error("GitHub download failed (" + response.status + ") for ref " + ref);
  const tempRoot = await fs.promises.mkdtemp(path.join(os.tmpdir(), "forge3d-"));
  try {
    const zipPath = path.join(tempRoot, "source.zip");
    await fs.promises.writeFile(zipPath, Buffer.from(await response.arrayBuffer()));
    await extract(zipPath, { dir: tempRoot });
    const folder = (await fs.promises.readdir(tempRoot, { withFileTypes: true }))
      .find(entry => entry.isDirectory());
    if (!folder) throw new Error("The GitHub archive was empty.");
    const projectRoot = path.join(tempRoot, folder.name, "Forge3D-Stage1.1-PathA", "Forge3D");
    if (!fs.existsSync(path.join(projectRoot, "tools", "build_extension.py"))) {
      throw new Error("Forge3D source layout was not found in the downloaded archive.");
    }
    return { tempRoot, projectRoot };
  } catch (error) {
    await fs.promises.rm(tempRoot, { recursive: true, force: true });
    throw error;
  }
}
async function installProject(projectRoot, options) {
  const blender = findBlender(options.blender);
  if (!blender) throw new Error("Blender 4.2+ was not found. Install Blender or pass --blender PATH.");
  const python = findPython();
  if (!python) throw new Error("Python 3 was not found.");
  const builder = path.join(projectRoot, "tools", "build_extension.py");
  if (!fs.existsSync(builder)) throw new Error("Forge3D builder not found: " + builder);
  const zipPath = path.join(projectRoot, "dist", "forge3d_extension.zip");
  say("Building the Blender extension ZIP...");
  run(python.command, [...python.args, builder]);
  if (!fs.existsSync(zipPath)) throw new Error("The extension ZIP was not created.");
  say("Installing and enabling Forge3D in Blender...");
  run(blender, ["--command", "extension", "install-file", "--repo", "user_default", "--enable", zipPath]);
  say("Forge3D installed. Restart Blender if it was already open.");
}
async function install(options) {
  say("Downloading Forge3D source from GitHub (" + options.ref + ")...");
  const source = await downloadSource(options.ref);
  try { await installProject(source.projectRoot, options); }
  finally { await fs.promises.rm(source.tempRoot, { recursive: true, force: true }); }
}
async function installLocal(options) {
  const candidates = [
    path.join(process.cwd(), "Forge3D-Stage1.1-PathA", "Forge3D"),
    path.join(process.cwd(), "tools"),
    path.join(__dirname, "..", "Forge3D-Stage1.1-PathA", "Forge3D")
  ];
  const projectRoot = candidates.find(candidate => fs.existsSync(path.join(candidate, "tools", "build_extension.py")));
  if (!projectRoot) throw new Error("Could not find Forge3D source. Run this command from the extracted repository root.");
  say("Using local Forge3D source: " + projectRoot);
  await installProject(projectRoot, options);
}
function uninstall(options) {
  const blender = findBlender(options.blender);
  if (!blender) throw new Error("Blender was not found. Pass --blender PATH.");
  run(blender, ["--command", "extension", "remove", EXTENSION_ID]);
  say("Forge3D extension removed.");
}
function doctor(options) {
  const blender = findBlender(options.blender);
  const python = findPython();
  say("Node.js: " + process.version);
  say("Blender: " + (blender || "not found"));
  say("Python 3: " + (python ? "available" : "not found"));
  if (!blender || !python) process.exitCode = 1;
}
async function main() {
  const options = parseArgs(process.argv.slice(2));
  try {
    if (options.command === "install" || options.command === "update") await install(options);
    else if (options.command === "install-local") await installLocal(options);
    else if (options.command === "uninstall") uninstall(options);
    else if (options.command === "doctor") doctor(options);
    else if (options.command === "help") showHelp();
    else { showHelp(); fail("Unknown command: " + options.command, 2); }
  } catch (error) {
    fail(error.message || String(error));
  }
}
main();
