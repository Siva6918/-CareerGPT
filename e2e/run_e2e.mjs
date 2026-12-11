import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "..");
const BACKEND_DIR = path.join(REPO_ROOT, "backend");
const FRONTEND_DIR = path.join(REPO_ROOT, "frontend");
const PYTHON_EXE = path.join(BACKEND_DIR, "venv", "Scripts", "python.exe");

const liveLlm = process.argv.includes("--live-llm");
const BACKEND_PORT = 5055;
const FRONTEND_PORT = 5175;
const BACKEND_URL = `http://127.0.0.1:${BACKEND_PORT}`;
const FRONTEND_URL = `http://localhost:${FRONTEND_PORT}`;

const logDir = path.join(REPO_ROOT, "docs", "screenshots", "e2e");
fs.mkdirSync(logDir, { recursive: true });
const backendLogPath = path.join(logDir, "backend_e2e.log");

// 1. Wipe isolated careergpt_test database before run
console.log("[e2e] Wiping careergpt_test database...");
const wipeCode = `
import os, certifi
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("backend/.env")
uri = os.getenv("MONGODB_URI", "").strip()
if not uri:
    raise SystemExit("MONGODB_URI missing in backend/.env")
c = MongoClient(uri, tlsCAFile=certifi.where(), serverSelectionTimeoutMS=10000)
c.drop_database("careergpt_test")
c.close()
print("[e2e] Dropped careergpt_test cleanly")
`;
const wipeRes = spawnSync(PYTHON_EXE, ["-c", wipeCode], { cwd: REPO_ROOT, stdio: "inherit" });
if (wipeRes.status !== 0) process.exit(wipeRes.status ?? 1);

// 2. Start isolated backend on port 5055
const backendEnv = {
  ...process.env,
  PORT: String(BACKEND_PORT),
  MONGODB_DB: "careergpt_test",
  CORS_ORIGIN: FRONTEND_URL,
  FLASK_ENV: "production",
  HF_HUB_OFFLINE: "1",
  TRANSFORMERS_OFFLINE: "1",
  CAREERGPT_NO_LLM: liveLlm ? "0" : "1",
  PYTHONUNBUFFERED: "1",
};
const backendLogStream = fs.createWriteStream(backendLogPath, { flags: "w" });
const backendProc = spawn(PYTHON_EXE, ["run.py"], { cwd: BACKEND_DIR, env: backendEnv });
backendProc.stdout.pipe(backendLogStream);
backendProc.stderr.pipe(backendLogStream);
backendProc.on("exit", (code, sig) => {
  console.error(`[e2e] backend exited early: code=${code} sig=${sig}`);
});

// 3. Start Vite frontend on port 5175
const frontendProc = spawn(
  process.platform === "win32" ? "npx.cmd" : "npx",
  ["vite", "--port", String(FRONTEND_PORT), "--strictPort"],
  {
    cwd: FRONTEND_DIR,
    env: { ...process.env, VITE_API_URL: BACKEND_URL },
    shell: process.platform === "win32",
  }
);

async function waitForUrl(url, timeoutMs = 120000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const r = await fetch(url);
      if (r.ok) return;
    } catch {}
    await new Promise((r) => setTimeout(r, 1000));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

function cleanup() {
  try { backendProc.kill(); } catch {}
  try { frontendProc.kill(); } catch {}
}
process.on("exit", cleanup);
process.on("SIGINT", () => { cleanup(); process.exit(1); });

try {
  console.log("[e2e] Waiting for backend & frontend...");
  await waitForUrl(`${BACKEND_URL}/api/health`, 120000);
  await waitForUrl(FRONTEND_URL, 60000);
  console.log("[e2e] Servers ready. Running Playwright...");

  const exitCode = await new Promise((resolve) => {
    const pw = spawn(
      process.platform === "win32" ? "npx.cmd" : "npx",
      ["playwright", "test"],
      {
        cwd: __dirname,
        env: { ...process.env, E2E_BASE_URL: FRONTEND_URL, E2E_API_URL: BACKEND_URL },
        stdio: "inherit",
        shell: process.platform === "win32",
      }
    );
    pw.on("exit", (code) => resolve(code ?? 1));
  });
  cleanup();
  process.exit(exitCode);
} catch (err) {
  console.error(err);
  cleanup();
  process.exit(1);
}
