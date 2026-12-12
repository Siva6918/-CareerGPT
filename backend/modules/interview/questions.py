"""Live LLM question generator + small hand-written emergency bank."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field

from llm_client import generate_json


class GeneratedQuestionSchema(BaseModel):
    question: str = Field(min_length=10, max_length=500)
    category: str = Field(min_length=2, max_length=40)
    difficulty: int = Field(ge=1, le=3)
    expected_points: list[str] = Field(min_length=3, max_length=5)
    follow_up_hint: str = Field(default="", max_length=300)
    skill_tag: str = Field(default="", max_length=60)
    reason: str = Field(default="", max_length=220)


ROLE_TRACK_EMERGENCY_BANK: dict[str, list[dict[str, Any]]] = {
    "fullstack": [
        {"skill_tag": "React", "category": "web", "difficulty": 1, "question": "In React, how does state lifting or Context help share data between sibling components?", "expected_points": ["State lives in closest common parent or Context", "Props pass data down and callbacks up", "Avoids prop drilling and stale state"]},
        {"skill_tag": "Node.js", "category": "web", "difficulty": 2, "question": "How does Express middleware handle JWT authentication and pass errors cleanly in a Node.js API?", "expected_points": ["Verify Bearer token before route handler", "Attach user identity to request object", "Forward errors to centralized error middleware"]},
        {"skill_tag": "MongoDB", "category": "dbms", "difficulty": 2, "question": "When designing a MongoDB schema for users and resumes, when would you embed versus reference documents?", "expected_points": ["Embed small bounded data read together", "Reference large or independently queried collections", "Consider 16 MB doc limit and index patterns"]},
        {"skill_tag": "Docker", "category": "devops", "difficulty": 2, "question": "How would you approach containerizing a React and Flask full-stack app so it runs consistently in production?", "expected_points": ["Separate or multi-stage Dockerfiles for build and runtime", "Externalize secrets via environment variables", "Use healthchecks and non-root container user"]},
    ],
    "data_analyst": [
        {"skill_tag": "SQL", "category": "dbms", "difficulty": 1, "question": "How do GROUP BY and HAVING differ in SQL when summarizing sales or placement records?", "expected_points": ["WHERE filters rows before grouping", "GROUP BY aggregates rows into buckets", "HAVING filters aggregated groups"]},
        {"skill_tag": "Python", "category": "python", "difficulty": 1, "question": "How do you handle missing values and duplicate rows in a pandas DataFrame before plotting KPIs?", "expected_points": ["Inspect nulls with isna().sum()", "Drop or impute based on column distribution", "Use drop_duplicates on key columns"]},
        {"skill_tag": "Data Visualization", "category": "analytics", "difficulty": 2, "question": "How would you choose between a bar chart, line chart, and box plot when presenting cohort metrics?", "expected_points": ["Line chart for trends over time", "Bar chart for categorical comparisons", "Box plot for spread and outliers"]},
        {"skill_tag": "Power BI / Tableau", "category": "analytics", "difficulty": 2, "question": "How would you approach building a dashboard from raw CSV exports when stakeholders need weekly filters?", "expected_points": ["Clean and normalize types first", "Define clear KPIs and date grain", "Add slicers and validate totals against source"]},
    ],
    "java_backend": [
        {"skill_tag": "Java", "category": "oop", "difficulty": 1, "question": "How do HashMap and ConcurrentHashMap differ in Java when multiple threads access shared cache data?", "expected_points": ["HashMap is not thread-safe", "ConcurrentHashMap uses fine-grained synchronization/CAS", "Avoids full-map lock contention"]},
        {"skill_tag": "Spring Boot", "category": "web", "difficulty": 2, "question": "How does dependency injection in Spring Boot make REST controller and service testing easier?", "expected_points": ["Constructor injection decouples components", "Allows mocking repositories in unit tests", "Spring IoC manages bean lifecycle"]},
        {"skill_tag": "SQL", "category": "dbms", "difficulty": 2, "question": "How would you diagnose and fix an N+1 query problem in a Java ORM like Hibernate or JPA?", "expected_points": ["Identify repeated queries per parent row in logs", "Use JOIN FETCH or entity graphs", "Paginate or project only required columns"]},
        {"skill_tag": "Docker", "category": "devops", "difficulty": 2, "question": "How would you approach adding health checks and graceful shutdown to a Spring Boot microservice?", "expected_points": ["Expose /actuator/health readiness probe", "Configure graceful shutdown timeout", "Drain in-flight HTTP requests before exit"]},
    ],
}


# Hand-written emergency bank (5 per category) used ONLY when all LLM providers fail
EMERGENCY_BANK: dict[str, list[dict[str, Any]]] = {
    "dsa": [
        {"question": "How does a hash table handle collisions, and when can lookup degrade from O(1) to O(n)?", "difficulty": 1, "expected_points": ["Hash function maps keys to buckets", "Chaining or open addressing resolves collisions", "Poor hash or high load factor causes O(n) worst case"]},
        {"question": "When would you choose a BFS traversal over DFS on a graph or tree?", "difficulty": 1, "expected_points": ["BFS explores level by level using a queue", "Finds shortest path in unweighted graphs", "DFS uses a stack or recursion for path/cycle exploration"]},
        {"question": "Explain how binary search works and what preconditions the input must satisfy.", "difficulty": 1, "expected_points": ["Requires sorted array or monotonic predicate", "Halves search space each step in O(log n)", "Careful midpoint calculation avoids overflow"]},
        {"question": "How do you detect a cycle in a singly linked list in O(1) extra space?", "difficulty": 2, "expected_points": ["Floyd slow and fast pointer technique", "Fast moves two steps, slow moves one", "If they meet there is a cycle; null means no cycle"]},
        {"question": "Explain the difference between a min-heap priority queue and a balanced binary search tree.", "difficulty": 2, "expected_points": ["Heap gives O(1) min peek and O(log n) push/pop", "BST supports ordered traversal and range queries", "Heap is array-backed with better cache locality"]},
    ],
    "dbms": [
        {"question": "What are the ACID properties in a relational database, and why does isolation matter?", "difficulty": 1, "expected_points": ["Atomicity, Consistency, Isolation, Durability", "Isolation prevents concurrent transactions from corrupting reads", "Trade-off between isolation levels and concurrency"]},
        {"question": "How does a B-tree index speed up SQL queries, and what is the downside of adding too many indexes?", "difficulty": 2, "expected_points": ["B-tree keeps keys sorted for O(log n) lookup", "Speeds up SELECT/WHERE/JOIN", "Slows down INSERT/UPDATE/DELETE and uses extra storage"]},
        {"question": "Explain the difference between INNER JOIN and LEFT JOIN with a student-and-projects example.", "difficulty": 1, "expected_points": ["INNER JOIN returns only matching rows in both tables", "LEFT JOIN keeps all left-table rows with NULLs for unmatched right rows", "Useful when finding students without projects"]},
        {"question": "What is database normalization, and when might you intentionally denormalize a table?", "difficulty": 2, "expected_points": ["Reduces redundancy and update anomalies (1NF-3NF)", "Denormalization duplicates fields to avoid expensive joins", "Used in read-heavy analytics or caching"]},
        {"question": "How would you debug a slow SQL query in production?", "difficulty": 3, "expected_points": ["Inspect query plan with EXPLAIN or EXPLAIN ANALYZE", "Check for full table scans or missing indexes", "Reduce selected columns, paginate, or rewrite N+1 queries"]},
    ],
    "os": [
        {"question": "What is the difference between a process and a thread, and what do threads share?", "difficulty": 1, "expected_points": ["Process has isolated address space; thread is lightweight unit inside a process", "Threads share heap, code, and file descriptors", "Each thread has its own stack and registers"]},
        {"question": "What is a deadlock, and what four conditions must hold for one to occur?", "difficulty": 2, "expected_points": ["Mutual exclusion", "Hold and wait", "No preemption and circular wait"]},
        {"question": "Explain virtual memory and why paging is useful for running multiple programs.", "difficulty": 2, "expected_points": ["Maps virtual addresses to physical frames via page tables", "Isolates processes and allows larger address spaces than RAM", "Page faults load pages from disk when needed"]},
        {"question": "What is a race condition, and how do mutexes or semaphores prevent it?", "difficulty": 2, "expected_points": ["Unsynchronized concurrent access to shared state", "Mutex enforces mutual exclusion on critical section", "Semaphore coordinates resource count or signaling"]},
        {"question": "Compare preemptive scheduling like Round Robin with non-preemptive scheduling.", "difficulty": 1, "expected_points": ["Round Robin gives fixed time quantum for fairness", "Non-preemptive runs until completion or I/O block", "Quantum size balances responsiveness vs context-switch overhead"]},
    ],
    "networks": [
        {"question": "Walk me through what happens from typing a URL in a browser until the page loads.", "difficulty": 1, "expected_points": ["DNS lookup resolves domain to IP", "TCP three-way handshake and TLS handshake", "HTTP request sent and server returns response"]},
        {"question": "What are the main differences between TCP and UDP, and where is each used?", "difficulty": 1, "expected_points": ["TCP is connection-oriented, reliable, ordered", "UDP is connectionless, lower latency, no delivery guarantee", "TCP for web/APIs; UDP for video calls or gaming"]},
        {"question": "How does HTTPS protect data in transit compared to plain HTTP?", "difficulty": 2, "expected_points": ["Uses TLS encryption for confidentiality", "Certificates verify server identity", "Prevents tampering and eavesdropping"]},
        {"question": "Explain the difference between HTTP status codes 401, 403, and 404.", "difficulty": 1, "expected_points": ["401 Unauthorized means missing or invalid authentication", "403 Forbidden means authenticated but lacking permission", "404 Not Found means resource does not exist"]},
        {"question": "What is CORS in web browsers, and why do full-stack apps need it?", "difficulty": 2, "expected_points": ["Same-origin policy restricts cross-origin requests", "Server sends Access-Control-Allow-Origin headers", "Preflight OPTIONS checks allowed methods and headers"]},
    ],
    "web": [
        {"question": "How does a stateless JWT authentication flow work between a React frontend and a Flask API?", "difficulty": 2, "expected_points": ["Server signs JWT with secret on login", "Client sends token in Authorization Bearer header", "Server verifies signature without session storage"]},
        {"question": "What happens in React when state updates, and why should keys be stable in lists?", "difficulty": 1, "expected_points": ["State change triggers component re-render and reconciliation", "Keys help React match list items across renders", "Index keys can cause bugs when reordering or deleting"]},
        {"question": "How do you validate user input safely on a backend REST API?", "difficulty": 1, "expected_points": ["Never trust client-side validation alone", "Use schema validation (e.g. Pydantic) for types and bounds", "Return structured 400 error responses"]},
        {"question": "What is rate limiting, and why is it important for public or AI-backed endpoints?", "difficulty": 2, "expected_points": ["Caps requests per user or IP in a time window", "Protects against abuse and quota exhaustion", "Returns HTTP 429 Too Many Requests"]},
        {"question": "Explain the difference between client-side rendering and server-side rendering.", "difficulty": 2, "expected_points": ["CSR renders UI in browser via JavaScript bundle", "SSR renders HTML on server per request", "Trade-off between initial load/SEO and interactivity"]},
    ],
    "oop": [
        {"question": "Explain polymorphism with a practical example from a backend or UI codebase.", "difficulty": 1, "expected_points": ["Same interface or method name behaves differently per subtype", "Enables extensible code without long if/else chains", "Example such as payment providers or storage adapters"]},
        {"question": "Why is composition often preferred over deep inheritance hierarchies?", "difficulty": 2, "expected_points": ["Inheritance tightly couples child to parent implementation", "Composition delegates behavior to small focused objects", "Easier to test, swap, and extend"]},
        {"question": "What does the Single Responsibility Principle mean when designing services or classes?", "difficulty": 1, "expected_points": ["A module or class should have one clear reason to change", "Separates routing, validation, and business logic", "Improves readability and unit testing"]},
        {"question": "Explain encapsulation and how it helps prevent invalid object state.", "difficulty": 1, "expected_points": ["Bundles data with methods that operate on it", "Hides internal representation behind clean methods", "Enforces invariants on state changes"]},
        {"question": "What is dependency injection, and why does it make automated testing easier?", "difficulty": 2, "expected_points": ["Pass dependencies in rather than hardcoding them inside", "Allows swapping real DB or API clients with test doubles", "Reduces coupling between components"]},
    ],
    "hr": [
        {"question": "Tell me about yourself and what kind of engineering role you are aiming for.", "difficulty": 1, "expected_points": ["Clear academic and project background", "Key technical strengths relevant to target role", "Motivation for the role"]},
        {"question": "Describe a technical bug or challenge you faced in a project and how you solved it.", "difficulty": 1, "expected_points": ["Situation and specific problem context", "Debugging steps or action taken", "Measurable result or lesson learned"]},
        {"question": "Tell me about a time you worked in a team and had to handle a disagreement or deadline pressure.", "difficulty": 2, "expected_points": ["Clear STAR structure", "Constructive communication and compromise", "Successful delivery or takeaway"]},
        {"question": "What is one technical skill you are currently working to improve, and how are you learning it?", "difficulty": 1, "expected_points": ["Honest self-awareness of a real gap", "Concrete learning plan or project", "Progress made so far"]},
        {"question": "Why should a team hire you as a fresher engineer?", "difficulty": 2, "expected_points": ["Strong fundamentals and hands-on projects", "Fast learner with ownership mindset", "Alignment with the team's stack"]},
    ],
}


def _role_emergency_key(role_title: str) -> str | None:
    low = (role_title or "").lower()
    if any(k in low for k in ("data analyst", "analytics", "business intelligence")):
        return "data_analyst"
    if any(k in low for k in ("java", "spring", "backend")):
        return "java_backend"
    if any(k in low for k in ("full stack", "fullstack", "mern", "mean", "web", "software", "frontend")):
        return "fullstack"
    return None


def build_session_plan(
    role_title: str,
    role_core_skills: list[str],
    student_skills: list[str],
    missing_skills: list[str],
    weak_topics: list[str],
    num_questions: int = 5,
    interview_type: str = "mixed",
) -> list[dict[str, Any]]:
    """Build a structured, role-aware question plan (5 slots by default)."""
    student_low = {s.lower(): s for s in student_skills}
    matched_core = [s for s in role_core_skills if s.lower() in student_low]
    if not matched_core:
        matched_core = list(student_skills[:3]) or list(role_core_skills[:3]) or [role_title]
    gap_pool = list(missing_skills) or [s for s in role_core_skills if s.lower() not in student_low]
    gap_skill = gap_pool[0] if gap_pool else (role_core_skills[0] if role_core_skills else role_title)
    proj_skill = matched_core[0] if matched_core else (student_skills[0] if student_skills else role_title)

    if interview_type == "hr":
        slots = [
            {"slot": "intro", "category": "hr", "skill_tag": role_title, "reason": f"Opening motivation tied to your target role ({role_title})."},
            {"slot": "project", "category": "hr", "skill_tag": proj_skill, "reason": f"Behavioral/project reflection based on {proj_skill} from your resume."},
            {"slot": "gap_approach", "category": "hr", "skill_tag": gap_skill, "reason": f"Learning approach for {gap_skill}, a core skill gap."},
        ]
    elif interview_type == "technical":
        slots = [
            {"slot": "core_1", "category": "technical", "skill_tag": matched_core[0], "reason": f"Tests core {role_title} skill ({matched_core[0]}) listed on your resume."},
            {"slot": "core_2", "category": "technical", "skill_tag": matched_core[1] if len(matched_core) > 1 else matched_core[0], "reason": f"Tests second core {role_title} skill from your profile."},
            {"slot": "gap_probe", "category": "technical", "skill_tag": gap_skill, "reason": f"Probes how you would approach {gap_skill}, a missing core skill."},
            {"slot": "weak_or_core", "category": "technical", "skill_tag": weak_topics[0] if weak_topics else (matched_core[2] if len(matched_core) > 2 else matched_core[0]), "reason": f"Targets {'a weak topic from earlier interviews' if weak_topics else f'applied {role_title} fundamentals'}."},
            {"slot": "project_tech", "category": "technical", "skill_tag": proj_skill, "reason": f"Deep-dive into your project experience with {proj_skill}."},
        ]
    else:
        slots = [
            {"slot": "intro", "category": "hr", "skill_tag": role_title, "reason": f"Short introduction & motivation for {role_title}."},
            {"slot": "core_1", "category": "technical", "skill_tag": matched_core[0], "reason": f"Asked because your target is {role_title} and {matched_core[0]} is on your resume."},
            {"slot": "core_2", "category": "technical", "skill_tag": matched_core[1] if len(matched_core) > 1 else matched_core[0], "reason": f"Covers core {role_title} skill ({matched_core[1] if len(matched_core) > 1 else matched_core[0]})."},
            {"slot": "gap_probe", "category": "technical", "skill_tag": gap_skill, "reason": f"Asked because your target is {role_title} and {gap_skill} is a core skill gap."},
            {"slot": "project", "category": "hr", "skill_tag": proj_skill, "reason": f"Project/behavioral question grounded in {proj_skill} from your resume."},
        ]

    while len(slots) < num_questions:
        idx = len(slots) % len(matched_core)
        sk = matched_core[idx]
        slots.append({"slot": f"extra_{len(slots)+1}", "category": "technical", "skill_tag": sk, "reason": f"Additional {role_title} question on {sk}."})
    return slots[:num_questions]


def generate_interview_question(
    role_title: str,
    student_skills: list[str],
    missing_skills: list[str],
    interview_type: str,
    difficulty: int,
    asked_questions: list[str],
    focus_area: str | None = None,
    user_id: str = "global",
    weak_topics: list[str] | None = None,
    plan_slot: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], str, dict[str, Any]]:
    """Return (question_dict, question_source='llm'|'emergency', llm_meta)."""
    slot_info = plan_slot or {}
    slot_name = str(slot_info.get("slot") or "")
    slot_skill = str(slot_info.get("skill_tag") or focus_area or "").strip()
    slot_reason = str(slot_info.get("reason") or f"Tailored to your target role ({role_title}).").strip()

    type_hint = {
        "technical": "Ask a technical conceptual, debugging, or fresher-level design question.",
        "hr": "Ask a behavioral or HR question (encourage STAR structure where relevant).",
        "mixed": "Alternate between technical and behavioral/HR questions based on the plan slot.",
    }.get(interview_type, "Ask a technical or behavioral interview question.")

    slot_instruction = ""
    if slot_name == "intro":
        slot_instruction = f"This is the opening introduction question tied directly to the target role ({role_title})."
    elif slot_name == "gap_probe" and slot_skill:
        slot_instruction = f"Probe the missing core skill '{slot_skill}' using 'how would you approach...' framing."
    elif slot_name == "project" and slot_skill:
        slot_instruction = f"Ask a project/behavioral question grounded in '{slot_skill}' from the student's resume."
    elif slot_skill:
        slot_instruction = f"Focus specifically on the skill '{slot_skill}'."
    elif focus_area:
        slot_instruction = f"Focus specifically on: {focus_area}."

    asked_block = "\n".join(f"- {q}" for q in asked_questions[-12:]) or "None yet."
    weak_line = ", ".join((weak_topics or [])[:4]) or "None recorded"

    system = (
        "You are an experienced technical and HR interviewer mentoring a fresher/intern candidate. "
        "Generate ONE spoken interview question answerable in 1 to 2 minutes (never ask them to write code)."
    )
    prompt = (
        f"Target role: {role_title} (level: fresher/intern)\n"
        f"Student resume skills: {', '.join(student_skills[:12]) or 'General fundamentals'}\n"
        f"Missing core skills (Skill Gap): {', '.join(missing_skills[:4]) or 'None specified'}\n"
        f"Weak topics from prior interviews: {weak_line}\n"
        f"Interview type: {interview_type}. {type_hint} {slot_instruction}\n"
        f"Difficulty level: {difficulty} (1=foundational, 2=intermediate, 3=challenging).\n"
        f"Already asked questions (do NOT repeat):\n{asked_block}\n"
        "Return JSON with question, category, difficulty, expected_points (3 to 5 concise key points), follow_up_hint, skill_tag, and reason."
    )

    parsed, meta = generate_json(prompt, GeneratedQuestionSchema, temperature=0.7, system=system, user_id=user_id)
    if parsed is not None:
        return (
            {
                "id": f"q_{uuid.uuid4().hex[:10]}",
                "text": parsed.question.strip(),
                "category": parsed.category.strip().lower(),
                "difficulty": int(parsed.difficulty),
                "expected_points": [p.strip() for p in parsed.expected_points if p.strip()],
                "follow_up_hint": parsed.follow_up_hint.strip(),
                "skill_tag": (parsed.skill_tag.strip() or slot_skill or role_title),
                "reason": (parsed.reason.strip() or slot_reason),
            },
            "llm",
            meta,
        )

    # Role-aware emergency hand-written fallback bank (last resort only)
    asked_set = {q.strip().lower() for q in asked_questions}
    role_key = _role_emergency_key(role_title)
    if slot_name == "intro":
        chosen = {
            "question": f"Tell me briefly about your background and what motivates you to pursue a {role_title} role.",
            "difficulty": 1,
            "expected_points": ["Relevant projects or coursework", f"Core strengths aligned with {role_title}", "Clear career motivation"],
            "skill_tag": role_title,
            "category": "hr",
        }
        return (
            {
                "id": f"q_{uuid.uuid4().hex[:10]}",
                "text": chosen["question"],
                "category": "hr",
                "difficulty": 1,
                "expected_points": chosen["expected_points"],
                "follow_up_hint": "",
                "skill_tag": role_title,
                "reason": slot_reason,
            },
            "emergency",
            meta,
        )

    if interview_type != "hr" and role_key in ROLE_TRACK_EMERGENCY_BANK and slot_info.get("category") != "hr":
        r_pool = [q for q in ROLE_TRACK_EMERGENCY_BANK[role_key] if q["question"].lower() not in asked_set]
        if r_pool:
            chosen = min(r_pool, key=lambda item: abs(item["difficulty"] - difficulty))
            return (
                {
                    "id": f"q_{uuid.uuid4().hex[:10]}",
                    "text": chosen["question"],
                    "category": chosen["category"],
                    "difficulty": chosen["difficulty"],
                    "expected_points": list(chosen["expected_points"]),
                    "follow_up_hint": "",
                    "skill_tag": chosen["skill_tag"],
                    "reason": f"Practice question for {role_title} ({chosen['skill_tag']}).",
                },
                "emergency",
                meta,
            )

    if interview_type == "hr" or slot_info.get("category") == "hr":
        cats = ["hr"]
    elif interview_type == "technical":
        cats = ["web", "dsa", "dbms", "os", "networks", "oop"]
    else:
        cats = ["web", "hr", "dsa", "dbms", "oop", "networks", "os"]

    cat = cats[len(asked_questions) % len(cats)]
    pool = EMERGENCY_BANK.get(cat, EMERGENCY_BANK["web"])
    candidates = [q for q in pool if q["question"].lower() not in asked_set]
    if not candidates:
        for alt_cat in EMERGENCY_BANK:
            alt_cands = [q for q in EMERGENCY_BANK[alt_cat] if q["question"].lower() not in asked_set]
            if alt_cands:
                cat = alt_cat
                candidates = alt_cands
                break
    if not candidates:
        candidates = pool

    chosen = min(candidates, key=lambda item: abs(item["difficulty"] - difficulty))
    return (
        {
            "id": f"q_{uuid.uuid4().hex[:10]}",
            "text": chosen["question"],
            "category": cat,
            "difficulty": chosen["difficulty"],
            "expected_points": list(chosen["expected_points"]),
            "follow_up_hint": "",
            "skill_tag": slot_skill or cat.upper(),
            "reason": slot_reason,
        },
        "emergency",
        meta,
    )


def generate_follow_up_question(
    role_title: str,
    parent_question_id: str,
    parent_question_text: str,
    missing_points: list[str],
    transcript: str,
    user_id: str = "global",
) -> dict[str, Any] | None:
    """Generate ONE short technical follow-up aimed at a missing point (LLM only)."""
    target_pt = missing_points[0] if missing_points else "a key missing detail"
    system = (
        "You are a supportive technical interviewer. Ask ONE brief follow-up question "
        "(under 25 words) probing the missing point below, answerable in 30-60 seconds."
    )
    prompt = (
        f"Role: {role_title}\n"
        f"Original question: {parent_question_text}\n"
        f"Missing point to probe: {target_pt}\n"
        f"<STUDENT_TRANSCRIPT>\n{transcript[:800]}\n</STUDENT_TRANSCRIPT>\n"
        "Return JSON matching the question schema."
    )
    parsed, _ = generate_json(prompt, GeneratedQuestionSchema, temperature=0.5, system=system, user_id=user_id)
    if parsed is None:
        return None
    return {
        "id": f"q_{uuid.uuid4().hex[:10]}",
        "text": parsed.question.strip(),
        "category": parsed.category.strip().lower(),
        "difficulty": int(parsed.difficulty),
        "expected_points": [p.strip() for p in parsed.expected_points if p.strip()],
        "follow_up_hint": parsed.follow_up_hint.strip(),
        "follow_up_of": parent_question_id,
    }
