export const GLOSSARY = {
  ATS: {
    term: "ATS",
    meaning: "The software companies use to filter resumes before a human sees them.",
    where: "Module 1 (Resume ATS)",
  },
  "O*NET": {
    term: "O*NET",
    meaning: "A free US government database that lists the skills and tools each job needs; we use it to know what your target role really requires.",
    where: "Onboarding & Module 3 (Skill Gap)",
  },
  CRS: {
    term: "CRS (Candidate Readiness Score)",
    meaning: "One 0-100 number that combines your resume, interview, skills and academics.",
    where: "Dashboard & Module 5 (CRS)",
  },
  "Semantic job match": {
    term: "Semantic job match",
    meaning: "Matches jobs by meaning, so \"React Developer\" also finds \"Frontend Engineer\".",
    where: "Module 4 (Job Match)",
  },
  "Emotion detection": {
    term: "Emotion detection",
    meaning: "Reads facial expressions in your browser during the mock interview to estimate how composed you look; video is never saved.",
    where: "Module 2 (Mock Interview)",
  },
  "Mentor agent": {
    term: "Mentor agent",
    meaning: "Looks at your weakest area and picks your next practice step.",
    where: "Dashboard & Mentor",
  },
};

export default function Term({ name, children }) {
  const entry = GLOSSARY[name];
  if (!entry) return <>{children || name}</>;

  return (
    <span className="group relative inline-flex items-center border-b border-dotted border-primary-bright/70 cursor-help">
      <span>{children || entry.term}</span>
      <span
        role="tooltip"
        className="pointer-events-none invisible absolute bottom-full left-1/2 z-50 mb-2 w-64 -translate-x-1/2 rounded-[10px] border border-[var(--border)] bg-surface p-3 text-left text-xs text-text opacity-0 shadow-xl transition group-hover:visible group-hover:opacity-100 group-focus-within:visible group-focus-within:opacity-100"
      >
        <span className="block font-mono text-[11px] text-primary-bright">{entry.term}</span>
        <span className="mt-1 block text-muted">{entry.meaning}</span>
      </span>
    </span>
  );
}
