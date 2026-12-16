# AI-Powered Portfolio Intake & Demand Triage

## Problem
Technology demand arrives as free text, in different shapes and with inconsistent
business value claims. This tool standardises each request, suggests a business
priority category and impact level, calculates a preliminary prioritisation index
with deterministic rules, and creates a traceable Linear record for human review.
It supports the portfolio manager and never makes the final decision.

## Who does what
| Work | Done by |
|---|---|
| Structure the request, suggest category and driver, list missing information | LLM |
| Validate, derive impact from numbers, calculate index, route, detect duplicates | Python |
| Confirm category and impact, decide final priority | Portfolio manager |

## Systems
Source: Tally form (Tally API). Destination: Linear API. LLM: OpenAI.
Contracts: contracts.md. Coding-agent instructions: agents.md.

## System flow
```mermaid
flowchart LR
  T[Tally form] -->|1| V[Validate input]
  V --> D{New request ID?}
  D -->|no| S[Skip duplicate]
  D -->|yes| L[LLM transform]
  L -->|3| VL[Validate LLM JSON]
  VL --> M[Manager confirms]
  M --> X[Matrix index]
  X -->|4| LIN[Linear issue]
```
Trust boundaries: 1 Tally to Python, 2 Python to OpenAI, 3 OpenAI to Python,
4 Python to Linear. Details in contracts.md section 9.

## Measurable success criteria
| Area | Criterion |
|---|---|
| Matrix | 30 of 30 category/impact cells return the contract value |
| Input validation | 100% of invalid test inputs rejected before any LLM call |
| Human confirmation | 0 records with an index calculated from unconfirmed values |
| LLM output | 100% of sent records have valid JSON, allowed enums and non-empty evidence |
| Missing evidence | Records without evidence are marked Pending review, never scored as Very Low |
| Duplicates | Running the same request twice creates exactly 1 Linear issue |
| Traceability | Every Linear issue contains its request ID |
| Failure handling | 10 of 10 failure cases in contracts.md have a test |
| Effort and domain | All 6 effort values and all 3 domain values accepted and recorded |
| Security | 0 secrets in git history; unit tests run without credentials |
| Cost | Under 0.01 USD LLM cost per request (estimate, measured later) |
Register has exactly one row per request ID, final rank always blank, view sorted lowest index first, with pending last (tested).

## Scope limits
In: one request at a time; one LLM transformation; six categories, five impact
levels, one 6 x 5 matrix; effort and domain recorded; Linear as the only
destination; synthetic data; one human confirmation step.
Out: final decisions, auto approve/reject, capacity allocation, ROI calculation,
effort formula, dashboard, agents, MCP, RAG, extra systems before Linear works.

## Decisions taken
| Question | Decision |
|---|---|
| Source | Tally form, pulled with the free Tally API (webhooks need a public URL) |
| Currency | Required whenever a number is given; no default |
| Unit | Millions of the stated currency |
| Boundary values | Exact boundary falls into the lower impact level; Low cut uses >= |
| Quantitative impact | Python derives the level from the numbers; LLM only compares |
| Missing evidence | Pending review, index null |
| Linear priority | Not mapped; index stored in description and labels |
| Final priority | Always a human decision |

## Setup
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in your own keys

## Check the connections (no LLM)
python -m src.check_connections --tally
python -m src.check_connections --linear
python -m src.check_connections --linear-create-test --dry-run

## Comparison view demo (synthetic data)
python -m src.registry --load-json examples/synthetic_register_rows.json --register output/demo_register.csv
python -m src.comparison_view --register output/demo_register.csv --out output/demo_view.html

## Tests
python -m pytest -v

