# CareerGPT — Step 2B Report

## 1. Pond Ripple Root Cause & Fix
- **Root Cause**:
  1. `PondRipple.jsx` previously returned early (`if (motionQuery?.matches) return undefined`) whenever `prefers-reduced-motion: reduce` was active (e.g. Windows "Show animations" turned off), silently disabling the effect with no user override.
  2. The `<canvas>` used `z-index: 30` with normal blending, placing it behind the sticky navbar (`z-40`) and obscuring faint `0.35`-alpha single rings over dark surfaces.
  3. Move throttling (`80 ms`, `24 px`) and `56 px` max radius made rings too sparse and subtle.
- **Fix**:
  - Canvas now uses `position: fixed; inset: 0; z-index: 9999; pointer-events: none; mix-blend-mode: screen`.
  - Listeners remain on `window` (`pointermove` throttled to `50 ms` / `16 px`, `pointerdown` spawning a double ripple).
  - Each ripple renders 3 concentric rings expanding to `140 px` (`220 px` on click) over `1.3 s` with cubic ease-out, `1.5–2 px` stroke, `--primary-bright` at `0.55` alpha fading to `0`, and a soft radial center glow (capped at 24 live ripples, paused when tab is hidden).
  - `prefers-reduced-motion` is logged once in dev and defaults the toggle to `off` instead of silently disabling it; the "Ripple: on/off" toggle in both navbar and footer lets the user turn it on anytime.
  - Added `?ripple-debug=1` debug overlay showing `ripple`, `reduced-motion`, `active` count, and last pointer coordinates.

---

## 2. Input Text Visibility Root Cause & Fix
- **Root Cause**: Browser user-agent defaults and Tailwind preflight left `<input>`, `<textarea>`, and `<select>` without an explicit global `color` or `color-scheme: dark`, causing dark/black text on `#050B1F` / `#12235E` backgrounds and unreadable Chrome autofill overrides.
- **Fix**:
  - Set `color-scheme: dark` on `:root` in `src/styles/tokens.css`.
  - Styled `input`, `textarea`, `select`, `option`, `:disabled`, `[readonly]`, `[aria-invalid="true"]`, `::placeholder`, and `::file-selector-button` globally in `src/index.css` with `--text` (`#EAF1FF`) on `--surface-2` (`#12235E`, contrast ratio > 11:1) and `--primary-bright` caret.
  - Added `-webkit-autofill` overrides (`-webkit-text-fill-color: var(--text)` and inset `box-shadow`).
  - Added a "Form controls" section to `/dev/styleguide` and password show/hide toggles on Login and Register.

---

## 3. Living Portfolio (`/app/profile` & `/u/:username`)
- **Backend (`backend/integrations/` & `backend/modules/profile/`)**:
  - **Official APIs**:
    - `backend/integrations/github.py`: Official GitHub REST API (public repos, stars, top languages, pinned repos; optional `GITHUB_TOKEN` in `.env`).
    - `backend/integrations/codeforces.py`: Official Codeforces API (`user.info`, `user.rating`, `user.status`).
  - **Unofficial API**:
    - `backend/integrations/leetcode.py`: Public LeetCode GraphQL endpoint (no official API; 10 s timeout, wrapped for safe fallback to cached data with `"Couldn't refresh, showing saved data"`).
  - Added 6-hour MongoDB `coding_stats` cache, 5-minute manual refresh cooldown, `backend/uploads/` asset uploads, `/api/profile/sections/:section`, `/api/profile/visibility`, `/api/public/:username`, and dev-only `POST /api/dev/seed-profile`.
  - Kept `cgpa`, `backlogs`, `branch`, and `internships` synced with `profiles` so CRS uses one source of truth.
- **Frontend**:
  - Built `PortfolioView.jsx`, `ProfilePage.jsx` (`/app/profile`), and `PublicProfilePage.jsx` (`/u/:username`) with cover/avatar uploads, Ballet tagline, sticky section nav, completeness bar, SGPA line chart, LeetCode donut + topic bar chart, Codeforces rating chart, GitHub repos, projects, experience timeline, certificates, grouped skills with `"from resume"` tags, achievements, and print-to-PDF stylesheet.

---

## 4. Landing Redesign & 6 Videos
- Redesigned `LandingPage.jsx` with a coding identity: animated looping terminal hero, 5 distinct module visuals (`resume.analyze()`, `interview.start()`, `skills.gap()`, `jobs.match()`, `crs.compute()`), git-branch workflow pipeline, "No jargon" glossary + shared `<Term>` tooltips, built-with chips, and code CTA.
- Extended `sync-assets.mjs` for `video1..6.(mp4|webm)` + `video1..6.vtt` and updated `videoCaptions.json` for all 6 blocks with explanation panels beside the video and a dedicated `.vtt` subtitle bar (with `CC ON/OFF`) **below** the video frame.

---

## 5. Verification & Not Done
- **Passed**: `pytest` (`4 passed` including `test_portfolio_seed_and_public_view`), `npm run build` (`vite build` + `sync-assets.mjs`), and live `POST /api/dev/seed-profile` + `GET /api/public/<username>` against Flask + MongoDB Atlas.
- **Not Done**: Automated Chrome DevTools browser verification remains blocked until Chrome remote debugging (`DevToolsActivePort`) is enabled on the host; manual check in Chrome at `http://localhost:5173` (and `?ripple-debug=1`) is recommended.
