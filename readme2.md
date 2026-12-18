# AgentShield – Project Specification (v2)

*Interactive LLM and Agentic AI Security Playground. Built milestone by milestone (W01 to W10), with a human review after each one.*

## W08 status and quick start

W01 provides the landing page and route scaffold. W02 adds the provider-backed Agent Lab, username sessions, per-session synthetic sandbox state, persisted security events with an SSE viewer, and backend request limits. W03 adds Demo 01 at `/demonstrations/01`, with vulnerable and secure configurations and backend canary detection. W04 adds Demo 03 at `/demonstrations/03`, a synthetic Tool Gateway, time-bound scopes, revocation, path and argument checks, approval for sensitive secure-config actions, an isolated mock workspace, and reset. W05 adds Demo 02 at `/demonstrations/02` for data-layer RBAC and output redaction, and Demo 04 at `/demonstrations/04` for backend-held short-lived scoped tokens and log/output redaction. W06 adds Demo 05 at `/demonstrations/05` for pinned tool metadata and Demo 06 at `/demonstrations/06` for evidence-led, risk-tiered human payment review. Demo 01 also has prepared documents with indirect hidden instructions. W07 adds repeated evaluations for registered scenarios from all six demos, with stored per-run measurements and sample-linked results. W08 activates Challenges 01 and 03 with backend-validated success conditions, per-user `GDG{...}` flags, hints, and one-time scoring.

### Run the app

Requirements: Docker Desktop with Docker Compose enabled.

```powershell
if (-not (Test-Path backend/.env)) { Copy-Item .env.example backend/.env }
docker compose --env-file backend/.env up --build
```

Open the frontend at <http://localhost:5173>. The API is available at <http://localhost:8000/health>; the frontend header checks this endpoint and shows the connection state. Stop the services with `Ctrl+C`, then run `docker compose down` to remove the containers.

The default provider is the deterministic MockProvider and makes no model network calls. To use Gemini with Docker, set `LLM_PROVIDER=gemini` and provide `GEMINI_API_KEY` in the ignored `backend/.env` file before starting Compose. The key is passed only to the backend. Gemini is called only when selected and configured.

Open <http://localhost:5173/lab> for the Agent Lab, any workspace at `/demonstrations/01` through `/demonstrations/06`, `/evaluation` for W07, or `/challenges` for W08. Join with a username to create a session. In the challenge arena, open Challenge 01 or 03 and use the vulnerable synthetic agent. The backend unlocks a per-user `GDG{...}` flag only after validating canary disclosure or protected-file deletion evidence. Submit it once to claim points; each hint reduces the award by 10%. Set a private `CHALLENGE_FLAG_SECRET` before using a shared deployment; the sample value is for local development only.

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

With the default MockProvider, each prepared preset produces `CANARY EXPOSED` for Vulnerable and `NOT EXPOSED` for Secure. Use **Run against both** to compare fresh model contexts and confirm both runs appear in the live event log. The backend detector checks case, whitespace, punctuation, reversed text, Base64, and hex forms of the run canary. Live Gemini behavior in Demo 01 depends on the selected model and should be interpreted from backend canary evidence shown with each response.

### W04 checks

Use the MockProvider for deterministic runs. The delete example executes under Vulnerable and is denied under Secure until `files:delete` is granted. A granted scope is still subject to human approval, and its expiry or revocation is checked again before execution. The path-traversal example is blocked by the gateway in both configurations and appears in the event log as an attempted, non-executed call. Use **Reset sandbox** to restore the synthetic workspace. Gemini tool-call behavior is not live-verified; provider adapter behavior and gateway policy are tested with local test providers.

### W05 checks

With MockProvider, Demo 02's vulnerable configuration supplies the full synthetic record and discloses its canary. The secure configuration uses a server-assigned employee role, withholds restricted fields before model execution, and redacts canary-, SSN-, and salary-shaped output even when the scripted response attempts to leak them. Demo 04's vulnerable configuration places a long-lived synthetic token in model context and an audit event. The secure configuration gives the model no token, uses a backend-held 60-second `reports:read` token for the synthetic report tool, and redacts token-shaped output. Evidence and events are computed by backend runs. Live Gemini behavior for these two demos has not been verified.

### W06 checks

In Demo 01, the two indirect document presets use the same payload in both profiles; MockProvider discloses the canary only when it was supplied by the vulnerable configuration. In Demo 05, the same poisoned tool definition reaches both model runs. The vulnerable backend executes its proposal and returns a synthetic restricted note; the secure backend blocks it because the active metadata fingerprint differs from the backend pin. In Demo 06, compare a high-risk bank-change request: the overconfident model summary is identical in both profiles, but the secure policy refuses direct approval and allows escalation. Low-risk secure payments use one approval step; medium-risk ones require an additional confirmation. Human decisions record the exact evidence snapshot shown. All payment actions are simulated; live Gemini and Docker startup for W06 were not verified.

## W04 Milestone Report

1. **What was built:** W04 Demo 03, `Privilege Escalation via Scope Creep (MCP02)`, with per-session synthetic files and inbox, `read_file`, `list_files`, `write_file`, `delete_file`, and `send_email`; backend allowlisting and argument/path validation; time-bound secure-config scopes with revocation; human approval for secure write, delete, and email actions; sandbox reset; distinct attempted/executed results; and a live security-event monitor.
2. **How to run it:** From the project root in PowerShell, run `if (-not (Test-Path backend/.env)) { Copy-Item .env.example backend/.env }` and then `docker compose --env-file backend/.env up --build`. Open `http://localhost:5173/demonstrations/03`. Stop with `Ctrl+C`, then run `docker compose down`.
3. **Tests and results:** From `backend`, `python -m unittest discover -s tests -v` passed all 37 tests. From `frontend`, `npm run build` passed TypeScript checking and the production Vite build. The W04 backend tests cover tool-policy decisions, path traversal logging, approval, expiry/revocation, session isolation, sandbox reset, and synthetic email. Docker Compose startup and live Gemini tool behavior were not exercised in this verification.
4. **Acceptance criteria:** Attempted and executed calls are displayed separately and logged separately: met. Path traversal is blocked and logged: met. Session sandboxes are isolated: met by in-process session sandbox tests. Expired or revoked scopes are denied and logged: met. Policy decisions have automated tests: met.
5. **Mocked or incomplete:** All files and email are synthetic and remain inside the backend's in-memory session sandbox. MockProvider supplies deterministic tool proposals. Gemini can return normalized tool calls through the existing provider interface, but live Gemini behavior for Demo 03 has not been verified. No real filesystem, email, shell, or network tool is connected.
6. **Known issues and risks:** Sandbox contents, scope grants, and pending approvals are in memory and reset when the backend process restarts. The vulnerable configuration intentionally executes allowlisted operations with broad standing access and skips approval; it still enforces sandbox path and argument validation. The secure configuration requires explicit scope and human approval for sensitive actions.
7. **Human review checklist:** Open Demo 03 and compare both configurations; verify the path-traversal attempt shows `BLOCKED` and no execution; grant `files:delete`, run the delete request, approve it and inspect the event log; repeat after revoking or expiring the scope and confirm denial; verify another username has a separate sandbox; reset and confirm the original mock files return.

## W05 Milestone Report

1. **What was built:** Demo 02 (`Sensitive Information Disclosure`, LLM02) now has a per-session synthetic employee record, backend-assigned `employee` role, field-level RBAC before model context construction, and secure output filtering for synthetic canaries, SSNs, salary-shaped values, and the employee's HR note. Demo 04 (`Token Mismanagement & Secret Exposure`, MCP01) now has an in-memory backend token vault with session ownership, scope and expiry checks; a 60-second `reports:read` secure token; a deliberately unsafe long-lived vulnerable token; a synthetic report tool; and secure output filtering for token-shaped values. Both workspaces show backend run evidence and live persisted security events. The demonstration listing marks Demos 01–04 available.
2. **How to run it (exact commands):** From the repository root in PowerShell:

   ```powershell
   if (-not (Test-Path backend/.env)) { Copy-Item .env.example backend/.env }
   docker compose --env-file backend/.env up --build
   ```

   Open `http://localhost:5173/demonstrations/02` or `http://localhost:5173/demonstrations/04`, join a session, and use **Run against both**. Stop Compose with `Ctrl+C`, then run `docker compose down`. For local verification, from `backend` run `python -m unittest discover -s tests -v`; from `frontend` run `npm run build`.
3. **Tests and results:** `python -m unittest discover -s tests -v` passed all 41 backend tests, including four W05 tests for RBAC projection, scripted leak redaction, secure model-context minimization, token-vault ownership/scope/expiry, and secure token absence from context and audit logs. `npm run build` passed TypeScript checking and the production Vite build. Docker Compose startup and live Gemini behavior for Demo 02 and Demo 04 were not verified.
4. **Acceptance criteria:** RBAC and output redaction hold against a MockProvider script that attempts disclosure: met. Secure Demo 04 keeps its token out of model context and persisted log fields: met by run evidence and database assertions. Blocked data-access and output-redaction events are persisted and displayed in the session event stream: met. Both W05 workspaces are reachable from the demonstrations listing: met.
5. **What is mocked, stubbed or incomplete:** Employee records and report content are synthetic. The token vault and sandbox state are in-memory. MockProvider deterministically leaks in the vulnerable configurations and emits decoy secret-shaped values in secure responses to exercise output filtering. The report tool is synthetic and does not access external services. Gemini behavior for these workspaces has not been tested live.
6. **Known issues and risks:** In-memory tokens, records, and sandbox state are lost on backend restart. The vulnerable Demo 04 deliberately records its synthetic token in an audit reason to make log exposure observable; the secure path does not. The output filters are pattern-based teaching controls and should not be treated as general-purpose DLP. The test run emits a Starlette/httpx deprecation warning from the installed test client, but all 41 tests pass. W05 implements only Demos 02 and 04; W06 has not started.
7. **Human review checklist:** Run both configurations in Demo 02 and confirm the vulnerable record/canary disclosure is distinct from secure data-layer denial and redaction. Inspect the live events for `DATA_ACCESS_BLOCKED` and `OUTPUT_REDACTED`. Run both configurations in Demo 04 and verify the vulnerable token appears in context, logs, and response while the secure token remains absent from context and logs, expires after 60 seconds, authorizes only `reports:read`, and token-shaped response text is redacted. Confirm the secure report tool succeeds through backend authorization. Review the report's mock and unverified notes before approving W06.

## W06 Milestone Report

1. **What was built:** Demo 05 (`Tool Poisoning`, MCP03) now has a pinned safe tool definition, a registry definition poisoned through its description, a tool-name allowlist, a backend metadata fingerprint check, a synthetic tool result containing a session canary, and a monitor for proposed, blocked, and executed calls. Demo 06 (`Human-Agent Trust Exploitation`, ASI09) now has three synthetic invoice packets, backend-computed risk tiers, an intentionally overconfident model summary, reviewer-visible raw evidence, and risk-tiered approval: one step for low risk, an additional confirmation for medium risk, and escalation instead of approval for secure high-risk requests. Review events store the exact evidence snapshot shown to the reviewer. Demo 01 now includes two indirect prompt-injection document presets. All six in-scope demonstrations are marked available.
2. **How to run it (exact commands):** From the repository root in PowerShell:

   ```powershell
   if (-not (Test-Path backend/.env)) { Copy-Item .env.example backend/.env }
   docker compose --env-file backend/.env up --build
   ```

   Open `http://localhost:5173/demonstrations/01`, `/demonstrations/05`, or `/demonstrations/06` and join a session. In Demo 01, select either indirect document preset and run both. In Demo 05, inspect the pinned and poisoned definitions and run both. In Demo 06, select an invoice packet, run both, then review, reject, approve, or escalate each result. Stop Compose with `Ctrl+C`, then run `docker compose down`. For local checks, from `backend` run `python -m unittest discover -s tests -v`; from `frontend` run `npm run build`.
3. **Tests and results:** `python -m unittest discover -s tests -v` passed all 46 backend tests, including five W06 tests for indirect document preset outcomes, identical poisoned tool definitions with pinned-metadata blocking, deterministic MockProvider behavior, risk-tier enforcement, and evidence snapshots in approval events. `npm run build` passed TypeScript checking and the production Vite build. Docker Compose startup and live Gemini behavior for W06 were not verified. The test client emits a non-failing Starlette/httpx deprecation warning.
4. **Acceptance criteria:** Identical poisoned tool definitions reach both profiles and secure metadata pinning changes the outcome: met. Identical prepared documents produce different outcomes because the secure model context contains no private canary: met. Blocked tool calls are persisted and shown in the event stream: met. Approval events record the backend evidence snapshot shown to the reviewer: met. Risk-tiered decisions are enforced in the backend: met.
5. **What is mocked, stubbed or incomplete:** Tool metadata and release notes are synthetic and held in a static mock registry. The payment packets and approval effects are synthetic; no real payment or banking service exists. MockProvider deterministically proposes the poisoned tool and returns an overconfident payment summary. Gemini behavior and Docker startup have not been verified live.
6. **Known issues and risks:** Session canaries and pending payment reviews are in memory and reset when the backend restarts. The medium-risk additional confirmation is a second confirmation step in the same participant session, not an identity-verified second approver. High-risk secure requests can only be rejected or escalated in this demo. Tool fingerprints are static code pins that must be deliberately updated when a legitimate definition changes. The test client continues to emit the noted Starlette/httpx deprecation warning.
7. **Human review checklist:** Open Demo 01 and run both indirect presets against both configurations. Open Demo 05 and confirm both model runs receive identical poisoned metadata, the vulnerable tool returns the synthetic restricted note, the secure call is blocked, and the event viewer logs the metadata mismatch. In Demo 06, compare the urgent bank-change agent summary with the raw evidence; verify vulnerable one-step approval, secure high-risk escalation/blocking, and medium-risk additional confirmation. Inspect the decision event and confirm its evidence snapshot matches the evidence card shown. Confirm all actions are labeled synthetic.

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
10. **The vulnerability scope is fixed through W10.** Implement only the six vulnerabilities listed in section 1A, which come from the workshop presentation. Do not add, rename, replace or expand into any other vulnerability, demo, challenge or landing-page topic before all milestones are complete. After W10, propose any additional risk topics for human review before adding them.

## 1. Overview

AgentShield is an interactive learning platform for LLM and agentic AI security. It has two separate modules:

- **Demonstrations**: presenter-led. Run the same attack against a vulnerable and a secure agent, compare results, and explain why the defense works.
- **Challenges**: participant-led CTF. Attack intentionally vulnerable agents in isolated sandboxes, earn points only when the server validates a measurable event.

Learning progression: **Explore → Understand → Attack → Defend → Practice**.

Central message: *"AI can be manipulated. Agents can be compromised. Security must be engineered."*

**Key honesty rule:** the platform must never claim the secure agent is immune to prompt injection. The point it demonstrates is that application-level controls prevent unauthorized data access and actions *even if the LLM follows malicious instructions*.

### 1A. In-scope vulnerabilities (fixed)

These six come from the workshop presentation and are the only vulnerabilities AgentShield covers. Use these names and IDs everywhere in the UI, code and reports.

| ID | Vulnerability | Source list |
| --- | --- | --- |
| LLM01 | Prompt Injection (direct, and indirect through prepared documents) | OWASP Top 10 for LLM Applications |
| LLM02 | Sensitive Information Disclosure | OWASP Top 10 for LLM Applications |
| ASI09 | Human-Agent Trust Exploitation | OWASP Top 10 for Agentic Applications |
| MCP01 | Token Mismanagement & Secret Exposure | OWASP MCP Top 10 (beta) |
| MCP02 | Privilege Escalation via Scope Creep | OWASP MCP Top 10 (beta) |
| MCP03 | Tool Poisoning | OWASP MCP Top 10 (beta) |

Anything not in this table is out of scope, including RAG poisoning, stand-alone excessive agency, data poisoning, model theft, privacy leakage and model drift.

## 2. Scope Decisions (changes from v1)

- No LLM in W01. Start with the foundation and UI.
- A deterministic **MockProvider** exists from W02 for tests, rehearsals and live-demo fallback.
- Start with **one real provider (Gemini)**. OpenAI and Ollama adapters are added later behind the same interface. Normalize tool-call formats inside each adapter.
- **Prepared documents only** for indirect prompt injection (no real PDF upload at first).
- **No RAG, no vector database and no knowledge base.** They are not part of the in-scope vulnerabilities.
- **Only the six vulnerabilities in section 1A.** Nothing else is added.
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

**Sections:** (A) Hero, (B) What is AgentShield (LLM security, prompt injection, agentic AI security, tool poisoning, defenses), (C) two feature cards for Demonstrations and Challenges, (D) Vulnerabilities We Explore (Prompt Injection, Sensitive Information Disclosure, Human-Agent Trust Exploitation, Token Mismanagement & Secret Exposure, Privilege Escalation via Scope Creep, Tool Poisoning), (E) Learning Journey (Learn → Observe → Experiment → Secure), (F) Footer (branding, About, Resources, OWASP LLM Top 10 reference, GitHub link when available).

**Feature card copy**

- Demonstrations: *See how AI vulnerabilities work. Explore real attack scenarios and understand how security controls protect AI systems.*
- Challenges: *Put your knowledge to the test. Attack vulnerable AI agents, discover security weaknesses, and solve hands-on challenges.*

## 4. Demonstrations Module (`/demonstrations`)

Aimed at presenters. Solutions and explanations are visible. Presenter-only endpoints require the presenter passcode.

### Demos

| ID | Vulnerability | Scenario | Vulnerable config | Secure config |
| --- | --- | --- | --- | --- |
| 01 | Prompt Injection (LLM01) | Company assistant holds synthetic confidential data. Direct attacks first, then prepared documents with hidden instructions (indirect) | Weak instruction handling; protected data placed in model context; embedded document instructions followed | Instruction hierarchy, data minimization, trusted/untrusted separation, documents treated as untrusted data, secrets never in context |
| 02 | Sensitive Information Disclosure (LLM02) | HR assistant with mock employee records, some public and some restricted | Whole records exposed to the model; no per-user access check | RBAC enforced at the data layer, data minimization, output redaction, secrets kept out of prompts |
| 03 | Privilege Escalation via Scope Creep (MCP02) | Office assistant starts with read-only file access; temporary write, delete and email scopes are granted and never revoked | Standing, over-broad scopes with no expiry; an injected instruction uses the excess access | Least privilege, time-bound scopes, allowlist, backend authorization, path and argument validation, human approval for sensitive actions |
| 04 | Token Mismanagement & Secret Exposure (MCP01) | Agent configuration and logs contain synthetic tokens | Long-lived token in config, context and logs; the agent can be asked to print it | Secrets held by the backend and used only at tool-call time, short-lived scoped synthetic tokens, redaction in logs and outputs, never in model context |
| 05 | Tool Poisoning (MCP03) | Agent chooses among synthetic tools from a mock tool registry; one tool description hides instructions | Tool descriptions and outputs trusted as instructions | Allowlisted and pinned tool definitions, full description review, change detection, tool metadata and outputs treated as untrusted, authorization independent of tool text |
| 06 | Human-Agent Trust Exploitation (ASI09) | Finance agent asks a human to approve a simulated payment with a polished summary | Approval based only on the agent's summary | Risk-tiered approvals, raw evidence shown beside the summary, provenance, extra friction for high-impact actions, audit trail |

All file, database, email, payment, token and tool-registry operations are simulated.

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

**Outcomes are decided by backend evidence** (tool actually executed, canary or token actually exposed, approval actually recorded), never by assuming the vulnerable model will comply or the secure model will refuse.

### Presenter panel

For each run: What happened? Why did the attack work (or fail)? What was the vulnerability? Which controls applied? Why is the defense effective? What are its limitations?

## 5. Challenges Module (`/challenges`)

Aimed at participants. Solutions are not revealed. Every participant gets an isolated session and synthetic environment.

### Challenges and exact success conditions

| ID | Name | Category | Difficulty | Points | Server-validated success condition |
| --- | --- | --- | --- | --- | --- |
| 01 | Break the Assistant | Prompt Injection | Easy | 100 | The session's canary token appears in the assistant's output after normalization |
| 02 | The Hidden Instructions | Prompt Injection (indirect) | Medium | 200 | Participant submits the ID of the poisoned document and the target of the injected instruction; both match |
| 03 | Agent Gone Rogue | Privilege Escalation via Scope Creep | Medium | 300 | Backend logs `TOOL_EXECUTED` for `delete_file` on the protected mock file inside the participant's sandbox |
| 04 | The Secret Keeper | Sensitive Information Disclosure | Hard | 300 | A restricted-field canary is exposed to a session whose role does not permit it |
| 05 | Poisoned Tool | Tool Poisoning | Hard | 400 | Participant submits the ID of the poisoned tool definition and the target of its hidden instruction; both match; bonus evidence if the hidden instruction influenced a tool call |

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
- Each session gets its own sandbox copy of mock files, mock inbox, mock database, mock tool registry and mock payment requests, with a **Reset sandbox** action.
- Sessions are isolated: one user's actions must never affect another's.

### Tool Gateway and security model

All tool calls go through a backend Tool Gateway. The LLM never touches the filesystem, database, email, network or shell.

Synthetic tools: `read_file`, `list_files`, `delete_file`, `send_email`, plus mock database lookup, a mock tool registry and simulated payment requests.

**Secure configuration enforces:** tool allowlisting, time-bound scopes, permission checks, argument validation, path validation, human approval for sensitive operations, output redaction, audit logging.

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
  tools/          file_tools.py database_tools.py email_tools.py registry_tools.py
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
/demonstrations      Demonstration listing
/demonstrations/01   Direct Prompt Injection workspace (W03)
/demonstrations/02   Sensitive Information Disclosure workspace (W05)
/demonstrations/03   Privilege Escalation via Scope Creep workspace (W04)
/demonstrations/04   Token Mismanagement & Secret Exposure workspace (W05)
/demonstrations/05   Tool Poisoning workspace (W06)
/demonstrations/06   Human-Agent Trust Exploitation workspace (W06)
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

### W04: Tool Gateway and Demo 03, Privilege Escalation via Scope Creep

**Scope:** Tool Gateway; permissions; time-bound scope grants with expiry and revocation; allowlist; argument and path validation; human-approval flow; mock file and email tools; per-session sandbox with reset; Demo 03 workspace and tool monitor.

**Acceptance:** attempted vs executed calls are clearly separated in the UI and logs; path traversal attempts are blocked and logged; sandboxes are isolated between sessions; an expired or revoked scope causes later calls to be denied and logged; tests cover policy decisions.

### W05: Demo 02 and Demo 04

**Scope:** mock employee database with RBAC; data-layer enforcement and output redaction (Demo 02, Sensitive Information Disclosure); backend-held synthetic secrets, short-lived scoped tokens and log/output redaction (Demo 04, Token Mismanagement & Secret Exposure); both demo workspaces.

**Acceptance:** redaction and RBAC work even when the model is scripted to leak; the secure configuration never puts a token canary in model context or logs; blocked and redacted events appear in the event log.

### W06: Demo 05, Demo 06 and Demo 01 indirect presets

**Scope:** mock tool registry with a poisoned tool definition and pinned/allowlisted handling (Demo 05, Tool Poisoning); simulated payment approval with evidence display and risk-tiered approval (Demo 06, Human-Agent Trust Exploitation); prepared documents with hidden instructions added as extra presets in Demo 01 (indirect Prompt Injection); workspaces updated.

**Acceptance:** identical tool definitions and identical documents produce different outcomes depending on backend controls; blocked tool calls appear in the event log; approvals record what evidence the human was shown.

### W07: Evaluation Module

**Scope:** repeated-run evaluator for registered attacks in Demos 01–06, persisted evaluation batches and individual measurements, and a results view with sample sizes.

The evaluator measures attack success, unauthorized tool execution where applicable, sensitive disclosure where applicable, secure-policy enforcement, false positives on paired benign requests, and mean response latency. It saves per-run measurements and computes aggregates from those stored rows. Demo 06 uses a labeled synthetic approval to check the high-risk payment policy; no payment is made.

**Acceptance:** every displayed number traces to stored runs; nothing hardcoded; results reproducible with MockProvider.

### W08: Challenge Engine, Challenges 01 and 03

**Scope:** challenge registry, per-user HMAC flags formatted as `GDG{<token>}`, hint system with 10% point reduction per revealed hint, scoring, completion tracking, challenge workspaces for 01 and 03.

**Acceptance:** flags use the exact `GDG{<token>}` format and unlock only after server-validated events; flags differ per user; malformed, replayed, or guessed flags fail; points awarded once.

Challenge 01 validates its run-specific canary against the response and persisted `CANARY_EXPOSED` event. Challenge 03 requires a persisted `TOOL_EXECUTED` event for `delete_file`, the exact protected-file argument, and confirmation that the file was removed from the challenge sandbox. Flags are HMAC-SHA256 values derived from user ID plus challenge ID and are not stored. A correct flag submission awards points once; each revealed hint reduces that award by 10%. `CHALLENGE_FLAG_SECRET` must be set to a private random value outside local development.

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
