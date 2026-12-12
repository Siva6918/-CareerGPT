const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");
const { test, expect } = require("@playwright/test");

const REPO_ROOT = path.resolve(__dirname, "..", "..");
const SHOTS_DIR = path.join(REPO_ROOT, "docs", "screenshots", "e2e");
const FIXTURES_DIR = path.join(__dirname, "fixtures");
const PYTHON_EXE = path.join(REPO_ROOT, "backend", "venv", "Scripts", "python.exe");

fs.mkdirSync(SHOTS_DIR, { recursive: true });
fs.mkdirSync(FIXTURES_DIR, { recursive: true });

const PDF_PATH = path.join(FIXTURES_DIR, "e2e_resume.pdf");
const PNG_PATH = path.join(FIXTURES_DIR, "e2e_resume_scan.png");

test.beforeAll(() => {
  // Generate PDF and scanned PNG fixtures using backend venv (reportlab + pillow)
  const genPy = `
from pathlib import Path
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw

pdf = Path(r"${PDF_PATH}")
c = canvas.Canvas(str(pdf))
c.drawString(72, 750, "E2E Student - Full Stack Developer")
c.drawString(72, 730, "Skills: Python, React, TypeScript, Node.js, PostgreSQL, Docker, Git, AWS")
c.drawString(72, 710, "Projects: Built CareerGPT web app with REST APIs reducing latency by 35%")
c.drawString(72, 690, "Education: B.Tech Computer Science CGPA 8.6 RGMCET")
c.save()

img = Image.new("RGB", (1000, 500), "white")
d = ImageDraw.Draw(img)
d.text((40, 40), "Aarav Kumar - Software Engineer", fill="black")
d.text((40, 90), "Skills: Python, React, SQL, Docker, Git, REST APIs", fill="black")
d.text((40, 140), "Projects: Built scalable microservices and CI/CD pipelines", fill="black")
d.text((40, 190), "Education: B.Tech CSE CGPA 8.5", fill="black")
img.save(r"${PNG_PATH}")
`;
  execFileSync(PYTHON_EXE, ["-c", genPy], { stdio: "inherit" });
});

test.describe.serial("CareerGPT End-to-End Integration", () => {
  const email = `e2e_${Date.now()}@rgmcet.edu.in`;
  const password = "E2ePassword123!";

  test("1. Auth lifecycle: register, logout, login, expired-token redirect, onboarding, empty dashboard", async ({ page }) => {
    await page.goto("/register");
    await page.getByLabel("Full Name").fill("E2E Student");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.locator('button[type="submit"]').click();

    await expect(page).toHaveURL(/\/onboarding/, { timeout: 20000 });
    await page.screenshot({ path: path.join(SHOTS_DIR, "01_onboarding.png") });

    // Expired-token redirect check
    await page.evaluate(() => {
      localStorage.setItem("careergpt_token", "expired.invalid.token");
    });
    await page.goto("/app/dashboard");
    await expect(page).toHaveURL(/\/login/);

    // Login again
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/onboarding/);

    // Complete 3-step onboarding
    await page.getByRole("button", { name: /^next$/i }).click();
    await page.getByRole("button", { name: /^next$/i }).click();
    await page.locator('input[type="checkbox"]').check();
    await page.getByRole("button", { name: /finish onboarding/i }).click();

    await expect(page).toHaveURL(/\/app\/dashboard/);
    await expect(page.getByText(/Career Readiness Score/i)).toBeVisible();
    await page.screenshot({ path: path.join(SHOTS_DIR, "02_dashboard_empty.png") });
  });

  test("2. Resume ATS: PDF upload and scanned PNG OCR", async ({ page }) => {
    await page.goto("/login");
    await page.locator('input[type="email"]').fill(email);
    await page.locator('input[type="password"]').fill(password);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/app\/dashboard/);

    await page.goto("/app/resume");
    await page.locator('input[type="file"]').setInputFiles(PDF_PATH);
    await page.locator('button[type="submit"]').click();
    await expect(page.getByText(/Score Breakdown/i)).toBeVisible({ timeout: 30000 });
    await page.screenshot({ path: path.join(SHOTS_DIR, "03_resume_pdf.png") });

    // Scanned PNG through OCR
    await page.getByRole("button", { name: /replace/i }).click();
    await page.locator('input[type="file"]').setInputFiles(PNG_PATH);
    await page.locator('button[type="submit"]').click();
    await expect(page.getByText(/e2e_resume_scan\.png/i)).toBeVisible({ timeout: 45000 });
    await expect(page.getByText(/Score Breakdown/i)).toBeVisible({ timeout: 45000 });
    await page.screenshot({ path: path.join(SHOTS_DIR, "04_resume_ocr.png") });
  });

  test("3. Jobs recommender & Skill Gap roadmap", async ({ page }) => {
    await page.goto("/login");
    await page.locator('input[type="email"]').fill(email);
    await page.locator('input[type="password"]').fill(password);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/app\/dashboard/);

    await page.goto("/app/jobs");
    await expect(page.getByText(/Jobs that fit you/i)).toBeVisible({ timeout: 25000 });
    await expect(page.getByRole("button", { name: /Recommended \(/i })).toBeVisible({ timeout: 25000 });
    await page.screenshot({ path: path.join(SHOTS_DIR, "05_jobs.png") });

    await page.goto("/app/skillgap");
    await expect(page.getByText(/Week 1/i)).toBeVisible({ timeout: 30000 });
    await page.screenshot({ path: path.join(SHOTS_DIR, "06_skillgap.png") });
  });

  test("4. Mock Interview with fake media, speechSynthesis spy, 3 questions, and report", async ({ page }) => {
    test.setTimeout(180000);
    page.on("requestfailed", (req) => console.log("[e2e reqfailed]", req.url(), req.failure()?.errorText));
    page.on("response", (res) => { if (res.url().includes("/api/interview")) console.log("[e2e res]", res.status(), res.url()); });
    await page.addInitScript(() => {
      window.__spokenTexts = [];
      if (window.speechSynthesis) {
        window.speechSynthesis.speak = (u) => {
          window.__spokenTexts.push(u.text);
          if (u.onend) setTimeout(u.onend, 50);
        };
      }
    });

    await page.goto("/login");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/app\/dashboard/);

    await page.goto("/app/interview");
    await expect(page.getByRole("button", { name: /start mock interview/i })).toBeEnabled({ timeout: 60000 });

    // Select 3 questions from the Questions <select>
    const qSelect = page.locator("select").nth(2);
    await qSelect.selectOption("3");

    // Check self-view videoWidth > 0 on setup screen
    const setupVidWidth = await page.locator("video").first().evaluate((v) => v.videoWidth).catch(() => 0);
    expect(setupVidWidth).toBeGreaterThan(0);

    await page.getByRole("button", { name: /start mock interview/i }).click();
    await expect(page.getByText(/Question 1/i)).toBeVisible({ timeout: 30000 });
    await expect(page.getByTestId("live-expression-chip")).toBeVisible();
    await page.screenshot({ path: path.join(SHOTS_DIR, "07_interview_active.png") });

    const spokenCount = await page.evaluate(() => (window.__spokenTexts || []).length);
    expect(spokenCount).toBeGreaterThanOrEqual(1);

    // Answer 3 questions (wait for Stop Answering -> live Vosk -> Stop -> Whisper review -> Send answer)
    for (let q = 1; q <= 3; q++) {
      const stopBtn = page.getByRole("button", { name: /stop answering/i });
      await expect(stopBtn).toBeVisible({ timeout: 15000 });
      await page.waitForTimeout(2500);
      await stopBtn.click();

      const textarea = page.locator("textarea").first();
      await expect(textarea).toBeVisible({ timeout: 45000 });
      if (!(await textarea.inputValue()).trim()) {
        await textarea.fill("Python and React are used to build full stack web applications with REST APIs.");
      }
      await page.getByRole("button", { name: /send answer/i }).click();
      if (q < 3) {
        await expect(page.getByText(new RegExp(`Question ${q + 1}`, "i"))).toBeVisible({ timeout: 50000 });
      }
    }

    await expect(page).toHaveURL(/\/app\/interview\/report\//, { timeout: 60000 });
    await expect(page.getByText(/Answer Quality/i)).toBeVisible();
    await expect(page.getByText(/Rule-based fallback|AI-written/i)).toBeVisible();
    await page.screenshot({ path: path.join(SHOTS_DIR, "08_interview_report.png") });
  });

  test("5. CRS updates, Mentor snooze/dismiss, and failure paths (500 + camera denied)", async ({ page }) => {
    await page.goto("/login");
    await page.locator('input[type="email"]').fill(email);
    await page.locator('input[type="password"]').fill(password);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/app\/dashboard/);

    await page.goto("/app/crs");
    await page.getByRole("button", { name: /recompute crs/i }).click();
    await expect(page.getByText(/Readiness History/i)).toBeVisible({ timeout: 15000 });
    await page.screenshot({ path: path.join(SHOTS_DIR, "09_crs.png") });

    await page.goto("/app/mentor");
    await expect(page.getByText(/Rule-based fallback|AI-written/i)).toBeVisible({ timeout: 15000 });
    await page.getByRole("button", { name: /not now/i }).click();
    await expect(page.getByText(/Snoozed/i)).toBeVisible({ timeout: 10000 });
    await page.getByRole("button", { name: /dismiss/i }).click();
    await expect(page.getByText(/dismissed/i)).toBeVisible({ timeout: 10000 });
    await page.screenshot({ path: path.join(SHOTS_DIR, "10_mentor.png") });

    // Failure path: backend returns 500 -> friendly error
    await page.route("**/api/crs", (route) => route.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ error: { code: "SERVER_ERROR", message: "Simulated 500 error" } }) }));
    await page.goto("/app/crs");
    await expect(page.getByText(/Simulated 500 error/i)).toBeVisible();
    await page.screenshot({ path: path.join(SHOTS_DIR, "11_error_500.png") });

    // Failure path: camera denied -> audio-only / text-only fallback continues
    await page.addInitScript(() => {
      if (navigator.mediaDevices) {
        navigator.mediaDevices.getUserMedia = async (constraints) => {
          if (constraints && constraints.video) {
            throw new DOMException("Permission denied", "NotAllowedError");
          }
          const ctx = new AudioContext();
          const osc = ctx.createOscillator();
          const dst = ctx.createMediaStreamDestination();
          osc.connect(dst);
          osc.start();
          return dst.stream;
        };
      }
    });
    await page.goto("/app/interview");
    await expect(page.getByRole("button", { name: /audio only/i })).toBeVisible({ timeout: 20000 });
    await page.getByRole("button", { name: /audio only/i }).click();
    await expect(page.getByText(/Audio-only mode selected/i)).toBeVisible();
    await page.screenshot({ path: path.join(SHOTS_DIR, "12_camera_denied_audio_only.png") });
  });
});
