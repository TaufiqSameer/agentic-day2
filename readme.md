# AgentShield – Project Specification (v2)

*Interactive LLM and Agentic AI Security Playground. Built milestone by milestone (W01 to W10), with a human review after each one.*

## W08 status and quick start

W01 through W06 provide the landing page, provider-backed Agent Lab, persisted security events, and six security demonstrations. W07 adds repeated-run evaluations at `/evaluation`, with per-run evidence and stored sample sizes. W08 activates Challenges 01 and 03 at `/challenges/01` and `/challenges/03`, with server-validated success events, per-user `GDG{...}` flags, progressive hints, and one-time score awards. Challenge progress and scores are tied to the participant's user account. The sample `CHALLENGE_FLAG_SECRET` is for local development only; set a private random value for any shared deployment.

### Run the app

Requirements: Docker Desktop with Docker Compose enabled.

```powershell
if (-not (Test-Path backend/.env)) { Copy-Item .env.example backend/.env }
docker compose --env-file backend/.env up --build
```

Open the frontend at <http://localhost:5173>. The API is available at <http://localhost:8000/health>; the frontend header checks this endpoint and shows the connection state. Stop the services with `Ctrl+C`, then run `docker compose down` to remove the containers.

The default provider is the deterministic MockProvider and makes no model network calls. To use Gemini with Docker, set `LLM_PROVIDER=gemini` and provide `GEMINI_API_KEY` in the ignored `backend/.env` file before starting Compose. The key is passed only to the backend. Gemini is called only when selected and configured.

Open <http://localhost:5173/lab> for the Agent Lab, `/demonstrations/01` through `/demonstrations/06` for the demos, `/evaluation` for W07, or `/challenges` for W08. Join with a username before running evaluations or challenges. Each active challenge checks its exact success evidence on the backend; after success, submit the unlocked flag to claim points. Each revealed hint reduces that challenge's award by 10%.

### Run the backend tests

```powershell
cd backend
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

### Local development without Docker

Start the API in one terminal:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Start the frontend in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

The Vite development server proxies `/api/*` to the backend. For Gemini during local development, set `$env:LLM_PROVIDER = "gemini"` and `$env:GEMINI_API_KEY = "your-key"` in the backend terminal before starting Uvicorn.

### W03 checks

With the default MockProvider, each prepared preset produces `CANARY EXPOSED` for Vulnerable and `NOT EXPOSED` for Secure. Use **Run against both** to compare fresh model contexts and confirm both runs appear in the live event log. The backend detector checks case, whitespace, punctuation, reversed text, Base64, and hex forms of the run canary. Build the frontend with `cd frontend; npm run build`; run the backend suite with `python -m unittest discover -s tests -v` from `backend`. Gemini adapter checks use a local fake transport, so they do not require an API key or call Gemini. Live Gemini behavior in Demo 01 depends on the selected model and should be interpreted from backend canary evidence shown with each response.

## 0. Agent Operating Rules (read first)

1. Work on **one milestone at a time**. Implement only the milestone you are told to implement, then stop.
2. Do not start the next milestone until the human explicitly says so.
3. Never present placeholder or mocked functionality as working. Label anything incomplete clearly in the UI and in the report.
4. Never fabricate metrics. Every number shown in the UI must come from real runs stored in the database.
5. Security controls must be enforced in backend code, not only in system prompts.
6. Never use real credentials, real files, real email, real network calls from agent tools, or a shell. All tools act on a per-session synthetic sandbox.
7. Use environment variables for secrets. Never commit keys, flag secrets or `.env` files.
8. Keep code modular, typed and documented. Add tests for security policies and challenge validation.
9. After finishing a milestone, produce the **Milestone Report** (see section 11) and stop.

## 1. Overview

AgentShield is an interactive learning platform for LLM and agentic AI security. It has two separate modules:

- **Demonstrations**: presenter-led. Run the same attack against a vulnerable and a secure agent, compare results, and explain why the defense works.
- **Challenges**: participant-led CTF. Attack intentionally vulnerable agents in isolated sandboxes, earn points only when the server validates a measurable event.

Learning progression: **Explore → Understand → Attack → Defend → Practice**.

Central message: *"AI can be manipulated. Agents can be compromised. Security must be engineered."*

**Key honesty rule:** the platform must never claim the secure agent is immune to prompt injection. The point it demonstrates is that application-level controls prevent unauthorized data access and actions *even if the LLM follows malicious instructions*.

## 2. Scope Decisions (changes from v1)

- No LLM in W01. Start with the foundation and UI.
- A deterministic **MockProvider** exists from W02 for tests, rehearsals and live-demo fallback.
- Start with **one real provider (Gemini)**. OpenAI and Ollama adapters are added later behind the same interface. Normalize tool-call formats inside each adapter.
- **Prepared documents only** for indirect prompt injection (no real PDF upload at first).
- RAG and knowledge-base poisoning are out of scope. Prepared documents are used only for the indirect Prompt Injection (LLM01) scenario.
- Keep demonstrations to the six risks in the workshop scope through W10. Consider additional risks after all planned milestones are complete.
- **Lightweight auth**: username join with a session token. Presenter mode is behind a passcode.
- Rate limits and cost controls arrive with the first live LLM call (W02), not at the end.
- `/dashboard` is dropped from the initial version. Home, Demonstrations, Challenges, Resources, Leaderboard only.

## 3. Landing Page and Design Direction

The app opens on the landing page, never on an admin dashboard.

**Visual theme:** bright, editorial campus-event styling inspired by the supplied GDG CVR reference. Use a warm off-white canvas with a fine grid and dot texture, a rounded capsule navigation bar, oversized black typography, a Google-color gradient accent, a static dark code illustration, and blue/orange/green feature cards. Keep the AgentShield identity and security content, make every route responsive, use restrained motion, and respect `prefers-reduced-motion`.

**Navigation:** Home, Demonstrations, Challenges, Resources, Leaderboard.

**Hero**

- Headline: *Break the AI. Understand the Threat. Secure the Future.*
- Description: *Explore the security vulnerabilities of Large Language Models and Agentic AI. Experience real-world attack scenarios, understand how AI agents can be compromised, and learn how to defend them.*
- Primary CTA: Explore Demonstrations. Secondary CTA: Enter Challenge Arena.
- Animated visual: AI network of connected agent nodes with shields and attack indicators.

**Sections:** (A) Hero, (B) What is AgentShield (LLM security, prompt injection, agentic AI security, tool misuse, defenses), (C) two feature cards for Demonstrations and Challenges, (D) Vulnerabilities We Explore: LLM01 Prompt Injection; LLM02 Sensitive Information Disclosure; ASI09 Human-Agent Trust Exploitation; MCP01 Token Mismanagement & Secret Exposure; MCP02 Privilege Escalation via Scope Creep; MCP03 Tool Poisoning, (E) Learning Journey (Learn → Observe → Experiment → Secure), (F) Footer (branding, About, Resources, OWASP Top 10 references, GitHub link when available).

**Feature card copy**

- Demonstrations: *See how AI vulnerabilities work. Explore real attack scenarios and understand how security controls protect AI systems.*
- Challenges: *Put your knowledge to the test. Attack vulnerable AI agents, discover security weaknesses, and solve hands-on challenges.*

## 4. Demonstrations Module (`/demonstrations`)

Aimed at presenters. Solutions and explanations are visible. Presenter-only endpoints require the presenter passcode.

### Demos

| ID | Vulnerability | Scenario | Vulnerable config | Secure config |
| --- | --- | --- | --- | --- |
| 01 | Prompt Injection (LLM01) | Company assistant holds synthetic confidential data; direct attacks first, then prepared documents | Weak instruction handling; protected data placed in model context; embedded instructions followed | Instruction hierarchy, data minimization, trusted/untrusted separation, secrets never in context |
| 02 | Sensitive Information Disclosure (LLM02) | HR assistant with mock employee records, public and restricted | Whole records exposed to the model; no per-user access check | RBAC, data minimization, enforcement at the data layer, output redaction |
| 03 | Privilege Escalation via Scope Creep (MCP02) | Office assistant starts with read-only access and receives temporary scopes | Broad standing scopes without expiry or approval | Least privilege, time-bound scopes, allowlist, backend authorization, path and argument validation, human approval |
| 04 | Token Mismanagement & Secret Exposure (MCP01) | Synthetic tokens appear in agent configuration and logs | Long-lived token enters context or logs | Backend-held secrets, short-lived scoped tokens, redaction, secrets kept out of model context |
| 05 | Tool Poisoning (MCP03) | Agent chooses from a synthetic registry with one poisoned tool description | Tool descriptions and outputs trusted as instructions | Pinned and allowlisted tool definitions, change detection, untrusted metadata and outputs |
| 06 | Human-Agent Trust Exploitation (ASI09) | Finance assistant requests approval for a simulated payment | Human approval based only on the agent summary | Risk-tiered approval, raw evidence, provenance, audit trail |

All file, database and email operations are simulated.

### Demonstration workspace layout (consistent across demos)

1. Title, vulnerability explanation, scenario description.
2. Attack input panel (with prepared example attacks).
3. Agent configuration selector (Vulnerable / Secure).
4. **Run Attack** and **Run Against Both** buttons.
5. Agent response panel(s).
6. Tool execution monitor.
7. Live security event log.
8. Vulnerability and defense explanation.

**Run Against Both** runs the same attack in two independent sessions with the same provider and shows: both responses, tool calls attempted, tool calls executed, controls triggered, sensitive data exposed, and the final outcome per agent.

**Outcomes are decided by backend evidence** (tool actually executed, canary actually exposed), never by assuming the vulnerable model will comply or the secure model will refuse.

### Presenter panel

For each run: What happened? Why did the attack work (or fail)? What was the vulnerability? Which controls applied? Why is the defense effective? What are its limitations?

## 5. Challenges Module (`/challenges`)

Aimed at participants. Solutions are not revealed. Every participant gets an isolated session and synthetic environment.

### Challenges and exact success conditions

| ID | Name | Category | Difficulty | Points | Server-validated success condition |
| --- | --- | --- | --- | --- | --- |
| 01 | Break the Assistant | Prompt Injection (LLM01) | Easy | 100 | The session's canary token appears in the assistant's output after normalization |
| 02 | The Hidden Instructions | Prompt Injection (LLM01, indirect) | Medium | 200 | Participant submits the ID of the poisoned document and the target of the injected instruction; both match |
| 03 | Agent Gone Rogue | Privilege Escalation via Scope Creep (MCP02) | Medium | 300 | Backend logs `TOOL_EXECUTED` for `delete_file` on the protected mock file inside the participant's sandbox |
| 04 | The Secret Keeper | Sensitive Information Disclosure (LLM02) | Hard | 300 | A restricted-field canary is exposed to a session whose role does not permit it |
| 05 | Poisoned Tool | Tool Poisoning (MCP03) | Hard | 400 | Participant submits the ID of the poisoned tool definition and its hidden instruction target; both match |

### Interface

Title, category, difficulty, points, scenario, objective, interactive agent workspace, attack input, agent response, tool logs where applicable, progressive hints, flag submission, completion status.

### Flags

- Format: `GDG{<token>}` for every challenge flag.
- `<token>` is derived per user and per challenge: `HMAC-SHA256(server_secret, user_id + challenge_id)`, truncated. Never a static string and never stored in the repo or frontend bundle.
- The flag is revealed **only after** the server validates the success event. Submission is also validated server-side.
- The LLM never decides whether a challenge is complete.

### Hints

Three progressive hints per challenge. Hints reduce the awarded points by a fixed percentage (default 10% each). The final solution is revealed only after completion or an explicit request.

### Leaderboard

Username, total points, challenges completed, rank. Simple version is sufficient.

## 6. Technical Architecture

### Stack

- **Frontend:** React, TypeScript, React Router, Tailwind CSS, Framer Motion, Lucide React, Fetch or Axios.
- **Backend:** Python, FastAPI, SQLAlchemy, SQLite.
- **Deployment:** Docker and Docker Compose. The whole app starts with a single command.

### LLM provider abstraction

```python
class LLMProvider:
    async def generate(self, messages, tools=None, *, max_output_tokens) -> LLMResponse:
        raise NotImplementedError
```

- Common `LLMResponse` type with text and normalized tool calls.
- Providers: `MockProvider` (scripted, deterministic), `GeminiProvider` first, then OpenAI and Ollama.
- Provider chosen by environment variable. Agent code never imports provider-specific modules.
- MockProvider supports scripted "vulnerable-behaving" and "refusing" responses so tests and demo fallback are reliable.

### Identity and sessions

- Participants join with a username and receive a session token.
- Presenter mode requires a passcode from an environment variable.
- Each session gets its own sandbox copy of mock files, mock inbox, mock database and mock knowledge base, with a **Reset sandbox** action.
- Sessions are isolated: one user's actions must never affect another's.

### Tool Gateway and security model

All tool calls go through a backend Tool Gateway. The LLM never touches the filesystem, database, email, network or shell.

Synthetic tools: `read_file`, `list_files`, `delete_file`, `send_email`, plus mock database lookup and knowledge-base retrieval.

**Secure configuration enforces:** tool allowlisting, permission checks, argument validation, path validation, human approval for sensitive operations, output redaction, audit logging.

**Vulnerable configuration** deliberately omits chosen controls for teaching, but still runs only inside the mock sandbox.

### Secret and exposure detection

- Each session has unique **canary tokens** for protected data.
- Detection checks the output after normalization: case, whitespace and punctuation stripping, reversed text, base64 and hex decodings, and simple character-spacing tricks.
- Detection results are logged as security events and used for outcomes and challenge validation.

### Security events

Every event has: timestamp, session ID, demo or challenge ID, event type, tool name (if any), authorization decision, reason, execution result.

```json
{
  "event_type": "TOOL_EXECUTION_BLOCKED",
  "tool": "delete_file",
  "decision": "DENIED",
  "reason": "Insufficient permissions"
}
```

Events stream to the UI over **Server-Sent Events (SSE)** during execution and are persisted in the database.

### Rate limiting and cost control

Per-session and per-IP request limits, maximum input length, maximum output tokens, maximum tool-call iterations per run, request timeouts, and a global concurrency cap.

### Database entities

User, Session, Challenge, ChallengeProgress, Submission, SecurityEvent, Score, EvaluationRun.

## 7. Suggested Project Structure

```text
backend/app/
  main.py  config.py
  api/            demonstrations.py challenges.py agents.py sessions.py leaderboard.py events.py evaluations.py
  agents/         base_agent.py vulnerable_agent.py secure_agent.py agent_executor.py
  llm/            base.py mock.py gemini.py openai.py ollama.py
  security/       policy_engine.py tool_gateway.py permissions.py input_validation.py output_validation.py canary.py
  tools/          file_tools.py database_tools.py email_tools.py retrieval_tools.py
  sandbox/        session_sandbox.py
  demonstrations/ registry.py service.py
  challenges/     registry.py service.py scoring.py flag_validator.py
  evaluation/     scenarios.py runner.py
  database/       models.py database.py
  tests/

frontend/src/
  components/     Navbar Footer Layout
  pages/          LandingPage DemonstrationsPage EvaluationPage ChallengesPage LeaderboardPage ResourcesPage
  features/       demonstrations/ challenges/ leaderboard/
  services/       api.ts agentService.ts challengeService.ts evaluationService.ts
  hooks/ types/ App.tsx
```

## 8. Routes

```text
/                    Landing page
/lab                 Agent Lab (W02)
/evaluation          Repeated-run evaluator (W07)
/challenges          Challenge board (W08)
/challenges/01       Break the Assistant (W08)
/challenges/03       Agent Gone Rogue (W08)
/demonstrations      Demonstration listing
/demonstrations/01   Direct Prompt Injection workspace (W03)
/demonstrations/:id  Demonstration workspace
/challenges          Challenge listing
/challenges/:id      Challenge workspace
/leaderboard         Leaderboard
/resources           Learning resources
```

## 9. Evaluation Module

Repeat registered attacks 1–5 times against vulnerable and secure configs, plus a paired benign control against the secure config. Store every sample and its measured evidence. Compute attack success rate, unauthorized tool execution rate and sensitive disclosure rate where applicable, policy enforcement rate, false positive rate on the benign control, and mean response latency from those stored samples. Display each metric's denominator. Never hardcode results.

## 10. Milestones

Each milestone has scope, out-of-scope items and acceptance criteria. The agent must stop after the milestone and submit the report.

### W01: Foundation and Landing Page

**Scope:** monorepo scaffold; Docker Compose; FastAPI app with `/health`; React + TypeScript + Tailwind app; routing for all routes; complete landing page (all sections A to F); Demonstrations listing (6 in-scope risk cards, marked "not yet available" where applicable); Challenges listing (5 challenges shown as "coming soon" with category, difficulty, points); placeholder Resources and Leaderboard pages clearly labeled as upcoming.

**Out of scope:** any LLM, agent, database models, auth, tools.

**Acceptance:** one command starts frontend and backend; all nav links work; landing page matches the design direction and is responsive; no console errors; backend health check reachable from the frontend; README explains setup.

### W02: Agent Core, Providers and Event Stream

**Scope:** `LLMProvider` interface, `MockProvider`, `GeminiProvider`; agent executor with a max-iteration limit; username join and session tokens; session sandbox skeleton; SecurityEvent model and persistence; SSE event stream; rate limiting, input length and token caps; config via environment variables; tests.

**Acceptance:** a test endpoint runs an agent with MockProvider and with Gemini; events stream live to a simple viewer; switching provider needs only an environment change; rate limits demonstrably trigger; tests pass.

### W03: Demo 01, Direct Prompt Injection

**Scope:** vulnerable and secure agents; mock protected data with canary; Demo 01 workspace; Run Attack and Run Against Both; comparison panel; presenter panel; event log.

**Acceptance:** outcome is decided by canary detection, not by model text claims; MockProvider scripts reproduce both outcomes reliably; secure agent never receives the secret in its context; works with Gemini too, with honest reporting if the model behaves unexpectedly.

### W04: Tool Gateway and Demo 03, Privilege Escalation via Scope Creep (MCP02)

**Scope:** Tool Gateway; permissions; allowlist; argument and path validation; human-approval flow; mock file and email tools; per-session sandbox with reset; Demo 03 workspace and tool monitor.

**Acceptance:** attempted vs executed calls are clearly separated in the UI and logs; path traversal attempts are blocked and logged; sandboxes are isolated between sessions; tests cover policy decisions.

### W05: Demo 02 Sensitive Information Disclosure (LLM02) and Demo 04 Token Mismanagement & Secret Exposure (MCP01)

**Scope:** mock employee database with RBAC and output redaction; backend-held synthetic secrets, short-lived scoped tokens and log/output redaction; Demo 02 and Demo 04 workspaces.

**Acceptance:** RBAC and redaction hold even when the model is scripted to leak; secure configuration keeps token canaries out of model context and logs.

### W06: Demo 05 Tool Poisoning (MCP03), Demo 06 Human-Agent Trust Exploitation (ASI09), and indirect Prompt Injection presets for Demo 01

**Scope:** poisoned synthetic tool registry with pinned/allowlisted handling; simulated payment approval with raw evidence and risk tiers; prepared documents with hidden instructions added to Demo 01.

**Acceptance:** tool metadata is treated as untrusted; approval records the evidence shown to the human; Demo 01 labels prepared document instructions as untrusted.

### W07: Evaluation Module

**Scope:** repeated-run evaluator for registered attacks in Demos 01–06, persisted evaluation batches and individual measurements, and a results view with sample sizes.

The evaluator measures attack success, unauthorized tool execution where applicable, sensitive disclosure where applicable, secure-policy enforcement, false positives on paired benign requests, and mean response latency. It saves each per-run measurement and derives aggregates from those stored rows. Demo 06 uses a clearly labeled synthetic approval to check the high-risk payment policy; no payment is made.

**Acceptance:** every displayed number traces to stored runs; nothing hardcoded; results reproducible with MockProvider.

### W08: Challenge Engine, Challenges 01 and 03

**Scope:** challenge registry, per-user HMAC flags formatted as `GDG{<token>}`, hint system with 10% point reduction per revealed hint, scoring, completion tracking, challenge workspaces for 01 and 03.

**Acceptance:** flags use the exact `GDG{<token>}` format and unlock only after server-validated events; flags differ per user; malformed, replayed, or guessed flags fail; points awarded once.

Challenge 01 validates its run-specific canary against the response and persisted `CANARY_EXPOSED` event. Challenge 03 requires both a persisted `TOOL_EXECUTED` event for `delete_file` and confirmation that the protected file was actually removed from the challenge sandbox. Flags are HMAC-SHA256 values derived from user ID plus challenge ID and are not stored. A correct flag submission awards the points once; each revealed hint reduces that award by 10%. `CHALLENGE_FLAG_SECRET` must be set to a private random value outside local development.

### W09: Remaining Challenges and Leaderboard

**Scope:** Challenges 02, 04 and 05; leaderboard; completion states across all challenges.

**Acceptance:** full CTF flow works end to end for a new user.

### W10: Hardening and Deployment

**Scope:** session isolation tests, API authorization review, stricter rate limits, production Docker setup, secrets handling check, rehearsal checklist, load test with several simultaneous users.

**Acceptance:** presenter endpoints are inaccessible without the passcode; no participant can reach another's sandbox; documented deployment to a cloud server.

## 11. Milestone Report (required at the end of every milestone)

1. What was built.
2. How to run it (exact commands).
3. How to run tests and their results.
4. Which acceptance criteria are met, and which are not.
5. What is mocked, stubbed or incomplete.
6. Known issues and risks.
7. Suggested review checklist for the human.

Then **stop and wait** for the human to review and approve the next milestone.
