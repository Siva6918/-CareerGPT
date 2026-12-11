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


def generate_interview_question(
    role_title: str,
    student_skills: list[str],
    missing_skills: list[str],
    interview_type: str,
    difficulty: int,
    asked_questions: list[str],
    focus_area: str | None = None,
    user_id: str = "global",
) -> tuple[dict[str, Any], str, dict[str, Any]]:
    """Return (question_dict, question_source='llm'|'emergency', llm_meta)."""
    type_hint = {
        "technical": "Ask a technical conceptual, debugging, or fresher-level design question.",
        "hr": "Ask a behavioral or HR question (encourage STAR structure where relevant).",
        "mixed": "Alternate between technical and behavioral/HR questions based on what has already been asked.",
    }.get(interview_type, "Ask a technical or behavioral interview question.")

    focus_clause = f" Focus specifically on: {focus_area}." if focus_area else ""
    asked_block = "\n".join(f"- {q}" for q in asked_questions[-10:]) or "None yet."

    system = (
        "You are an experienced technical and HR interviewer mentoring a final-year CSE student. "
        "Generate ONE spoken interview question answerable in 1 to 2 minutes (never ask them to write code)."
    )
    prompt = (
        f"Target role: {role_title}\n"
        f"Student skills: {', '.join(student_skills[:12]) or 'General CSE fundamentals'}\n"
        f"Top skill gaps: {', '.join(missing_skills[:3]) or 'None specified'}\n"
        f"Interview type: {interview_type}. {type_hint}{focus_clause}\n"
        f"Difficulty level: {difficulty} (1=foundational, 2=intermediate, 3=challenging).\n"
        f"Already asked questions (do NOT repeat):\n{asked_block}\n"
        "Return JSON with question, category, difficulty, expected_points (3 to 5 concise key points), and follow_up_hint."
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
            },
            "llm",
            meta,
        )

    # Emergency hand-written fallback bank
    asked_set = {q.strip().lower() for q in asked_questions}
    if interview_type == "hr":
        cats = ["hr"]
    elif interview_type == "technical":
        cats = ["web", "dsa", "dbms", "os", "networks", "oop"]
    else:
        cats = ["web", "hr", "dsa", "dbms", "oop", "networks", "os"]

    # Pick category by rotation, preferring matching difficulty and unasked questions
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
