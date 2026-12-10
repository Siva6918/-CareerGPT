# CareerGPT — Module 3 Skill Gap & Roadmap Specification

## 1. Two-Tier Skill Model (`CORE` vs `EXTENDED`)
- **CORE (Top 10 by market demand share)**: Used to compute `gap_ratio` (`1 - coverage`) and build the weekly learning roadmap. Focusing on the top 10 skills keeps the plan achievable for a fresher in 2–8 weeks.
- **EXTENDED (Remaining track skills + competing ecosystems)**: Returned as `nice_to_have_skills[]` and displayed in the UI, but **not scored** in `gap_ratio` or scheduled into the core roadmap.

### Why Module 1 (ATS) and Module 3 (Skill Gap) Differ
- **Module 1 (Resume ATS)** keeps all **top 20** skills per track because automated keyword scanners reward **keyword breadth** across a resume.
- **Module 3 (Skill Gap)** uses the **top 10 CORE** skills (filtered to the student's ecosystem) to measure **job-ready core** preparedness and avoid overwhelming students with competing stacks.

## 2. Ecosystem Awareness
Each skill in `backend/modules/skillgap/catalog/learning_resources.json` carries an `ecosystem` tag (`js/ts`, `python`, `java`, `dotnet`, or `neutral`).
- The backend infers the student's primary ecosystem from their existing resume/profile skills (e.g., React/Node.js -> `js/ts`; Django/Flask -> `python`; Spring Boot/Java -> `java`).
- Students can override this anytime via the **My stack** selector (`Auto`, `JavaScript / TypeScript`, `Python`, `Java`, `.NET / C#`, `Any`).
- Competing-ecosystem frameworks (e.g., `Spring Boot`, `Java`, `C#` for a `js/ts` student) are moved out of `CORE` into `nice_to_have_skills[]` so the roadmap stays focused on their stack.
