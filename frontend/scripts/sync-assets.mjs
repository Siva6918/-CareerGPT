import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");
const repoRoot = path.resolve(frontendRoot, "..");
const sourceDir = path.join(repoRoot, "resources", "data");
const targetDir = path.join(frontendRoot, "public", "videos");

fs.mkdirSync(targetDir, { recursive: true });

// Clean previously synced video files while keeping directory present.
for (const entry of fs.readdirSync(targetDir)) {
  if (entry === "manifest.json" || /^video\d+\.(mp4|webm)$/i.test(entry)) {
    fs.unlinkSync(path.join(targetDir, entry));
  }
}

const videos = [];
if (fs.existsSync(sourceDir)) {
  const files = fs
    .readdirSync(sourceDir)
    .filter((name) => /^video(\d+)\.(mp4|webm)$/i.test(name))
    .sort((a, b) => {
      const na = Number(a.match(/^video(\d+)\./i)?.[1] ?? 0);
      const nb = Number(b.match(/^video(\d+)\./i)?.[1] ?? 0);
      return na - nb;
    });

  for (const file of files) {
    fs.copyFileSync(path.join(sourceDir, file), path.join(targetDir, file));
    const id = file.replace(/\.(mp4|webm)$/i, "").toLowerCase();
    videos.push({ id, src: `/videos/${file}`, filename: file });
  }
}

fs.writeFileSync(
  path.join(targetDir, "manifest.json"),
  JSON.stringify(videos, null, 2),
  "utf-8"
);

console.log(`[sync-assets] Synced ${videos.length} video(s) to public/videos.`);
