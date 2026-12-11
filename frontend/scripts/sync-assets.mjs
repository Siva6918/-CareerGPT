import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");
const repoRoot = path.resolve(frontendRoot, "..");
const sourceDir = path.join(repoRoot, "resources", "data");
const targetDir = path.join(frontendRoot, "public", "videos");
const defaultVideosUrl =
  "https://github.com/Siva6918/-CareerGPT/releases/download/v1.0-viva/careergpt-videos.tar.gz";

fs.mkdirSync(targetDir, { recursive: true });

for (const entry of fs.readdirSync(targetDir)) {
  if (entry === "manifest.json" || /^video\d+\.(mp4|webm|vtt)$/i.test(entry)) {
    fs.unlinkSync(path.join(targetDir, entry));
  }
}

const videos = [];
if (fs.existsSync(sourceDir)) {
  const allFiles = fs.readdirSync(sourceDir);
  const videoFiles = allFiles
    .filter((name) => /^video(\d+)\.(mp4|webm)$/i.test(name))
    .sort((a, b) => {
      const na = Number(a.match(/^video(\d+)\./i)?.[1] ?? 0);
      const nb = Number(b.match(/^video(\d+)\./i)?.[1] ?? 0);
      return na - nb;
    });

  for (const file of videoFiles) {
    fs.copyFileSync(path.join(sourceDir, file), path.join(targetDir, file));
    const id = file.replace(/\.(mp4|webm)$/i, "").toLowerCase();
    const vttName = `${id}.vtt`;
    const hasVtt = allFiles.some((f) => f.toLowerCase() === vttName);
    if (hasVtt) {
      const actualVtt = allFiles.find((f) => f.toLowerCase() === vttName);
      fs.copyFileSync(path.join(sourceDir, actualVtt), path.join(targetDir, vttName));
    }
    videos.push({
      id,
      src: `/videos/${file}`,
      vtt: hasVtt ? `/videos/${vttName}` : null,
      filename: file,
    });
  }
} else if (process.env.VIDEOS_ARCHIVE_URL || process.env.VERCEL) {
  const archiveUrl = (process.env.VIDEOS_ARCHIVE_URL || defaultVideosUrl).trim();
  const tmpTar = path.join(targetDir, "_videos.tar.gz");
  try {
    console.log(`[sync-assets] Fetching landing videos from ${archiveUrl} ...`);
    execFileSync("curl", ["-fsSL", "--max-time", "120", "-o", tmpTar, archiveUrl], { stdio: "inherit" });
    execFileSync("tar", ["-xzf", tmpTar, "-C", targetDir], { stdio: "inherit" });
    fs.unlinkSync(tmpTar);
    const extracted = fs.readdirSync(targetDir);
    const videoFiles = extracted
      .filter((name) => /^video(\d+)\.(mp4|webm)$/i.test(name))
      .sort((a, b) => Number(a.match(/^video(\d+)\./i)?.[1] ?? 0) - Number(b.match(/^video(\d+)\./i)?.[1] ?? 0));
    for (const file of videoFiles) {
      const id = file.replace(/\.(mp4|webm)$/i, "").toLowerCase();
      const vttName = `${id}.vtt`;
      const hasVtt = extracted.some((f) => f.toLowerCase() === vttName);
      videos.push({
        id,
        src: `/videos/${file}`,
        vtt: hasVtt ? `/videos/${vttName}` : null,
        filename: file,
      });
    }
  } catch (err) {
    console.warn(`[sync-assets] Remote video fetch skipped (${err.message}); continuing with 0 videos.`);
    if (fs.existsSync(tmpTar)) fs.unlinkSync(tmpTar);
  }
}

fs.writeFileSync(
  path.join(targetDir, "manifest.json"),
  JSON.stringify(videos, null, 2),
  "utf-8"
);

console.log(`[sync-assets] Synced ${videos.length} video(s) to public/videos.`);
