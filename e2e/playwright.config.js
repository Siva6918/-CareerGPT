const path = require("path");
const { defineConfig } = require("@playwright/test");

const REPO_ROOT = path.resolve(__dirname, "..");
const FAKE_WAV = path.join(REPO_ROOT, "backend", "tests", "fixtures", "sample_speech.wav");

module.exports = defineConfig({
  testDir: "./tests",
  timeout: 90000,
  expect: { timeout: 15000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://localhost:5173",
    headless: true,
    viewport: { width: 1280, height: 800 },
    screenshot: "only-on-failure",
    permissions: ["camera", "microphone"],
    launchOptions: {
      args: [
        "--use-fake-ui-for-media-stream",
        "--use-fake-device-for-media-stream",
        `--use-file-for-fake-audio-capture=${FAKE_WAV}`,
      ],
    },
  },
});
