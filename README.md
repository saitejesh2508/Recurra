# RECURRA: remembers why production broke
Flow: submit → redact and extract signals → Hindsight recall → Groq diagnosis → human-verified resolution → Hindsight retain.

## Run
    cp .env.example .env   # add keys
    docker compose up --build
    docker compose exec api python -m data.seed demo
Open http://localhost:8501 and enter the key from TEAM_KEYS. Tests: `python -m pytest`.

## Demo
1. Investigate: "DB connection timeouts", orders-api, log `ERROR QueuePool limit reached`.
2. Resolve it, noting that restarting the API failed.
3. Investigate a similar incident: check "Avoid" and the cited incidents.
4. Run the same input in Benchmark.
5. Resolve the new one and search Memory.

Seeding already includes similar synthetic incidents. To show learning from zero, use an unseeded team.

## Limits
Tests use fake Hindsight and Groq. Live integration and restart persistence are unverified.
Benchmark shows cited incidents and flagged fixes, not an accuracy score.
No reflect workflow, dependency graph, preventive recommendations or runbook ingestion yet.
