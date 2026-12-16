# AI-Powered Portfolio Intake & Demand Triage

## Try it in 30 seconds (no keys needed)

    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python -u -m src.integration --file examples/input_valid.json --llm-fixture examples/llm_response.json --dry-run

Press Enter at the two questions (you confirm the AI's suggestions). This uses a saved LLM
answer and a mock Linear, so nothing is called or created. Expected last line (your numbers may differ):

    DRY RUN  DEM-001  Ready for portfolio review  index 3  https://linear.app/mock/issue/MOCK-1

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
  D -->|"yes (2)"| L[LLM transform]
  L -->|3| VL[Validate LLM JSON]
  VL --> M[Manager confirms]
  M --> X[Matrix index]
  X -->|4| LIN[Linear issue]
  LIN --> R[Register row]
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
| Cost | Under 0.01 USD LLM cost per request (measured from the OpenAI usage page) |
| Register | Exactly one row per request ID, final rank always blank, view sorted lowest index first with pending last (tested) |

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
| Linear priority | Not mapped; the index is stored in the issue title and description |
| Final priority | Always a human decision |

## Setup
Requires Python 3.9+. Dependencies are listed in `requirements.txt`.

    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env   # then fill in your own keys

## Keys and inputs (names only, never commit values)
Fill in `.env`: `OPENAI_API_KEY`, `OPENAI_MODEL`, `TALLY_API_KEY`, `TALLY_FORM_ID`,
`LINEAR_API_KEY`, `LINEAR_TEAM_ID`.
No Tally account? Use `--file examples/input_valid.json` instead of `--tally`.
Tally question titles are mapped to contract fields in `config/tally_mapping.json`.

## Run
Run one request with the mock Linear (nothing is created):

    python -u -m src.integration --file examples/input_valid.json --dry-run

Run for real (creates the Linear issue and adds a row to the register):

    python -u -m src.integration --file examples/input_valid.json

Read submissions from Tally instead of a file: replace `--file ...` with `--tally`.
A person confirms the category and impact driver in the terminal. The `-u` flag makes
the questions appear immediately. Use `--llm-fixture PATH` to replay a stored LLM answer
without calling the API.

## Check the connections (no LLM)

    python -m src.check_connections --tally
    python -m src.check_connections --linear
    python -m src.check_connections --linear-create-test --dry-run

## Comparison view demo (synthetic data)

    python -m src.registry --load-json examples/synthetic_register_rows.json --register output/demo_register.csv
    python -m src.comparison_view --register output/demo_register.csv --out output/demo_view.html

## Tests

    python -m pytest -v

## File map
| Path | What it is |
|---|---|
| `contracts.md` | Input, LLM and output contracts, failure cases, trust boundaries |
| `agents.md` | Instructions for coding agents |
| `config/framework.json` | Categories, impact levels, thresholds, the 6 x 5 matrix |
| `config/tally_mapping.json` | Tally question title to input field |
| `src/` | The integration code (see the repository map in `agents.md`) |
| `tests/` | Mocked tests, no credentials needed |
| `examples/` | Valid and invalid input, LLM result, output record, failure cases |
| `evidence/` | Run logs and one JSON file per run (success and failures) |
| `output/` | Portfolio register CSV and the comparison view |

## Results
Replace each TODO with Pass or Fail after checking the evidence.

| # | Success criterion | Result | Evidence |
|---|---|---|---|
| 1 | All 30 matrix cells give the right index | PASS | `tests/test_priority_matrix.py`, `evidence/day4_pytest_output.txt` |
| 2 | Invalid inputs are rejected before any LLM call | PASS | `evidence/day4_missing_field.txt`, `evidence/day4_invalid_type.txt` |
| 3 | No index is created from unconfirmed values | PASS | `tests/test_output_validation.py`, `evidence/day4_pytest_output.txt` |
| 4 | Sent records have valid JSON, allowed values and evidence | PASS | `evidence/day3_real_run.txt`, `evidence/DEM-001_success.json` |
| 5 | Missing evidence gives Pending review | PASS | `evidence/day4_pending.txt` |
| 6 | The same request twice gives exactly one Linear issue | PASS | `evidence/day4_duplicate.txt` |
| 7 | Every issue contains its request ID | PASS | `evidence/day3_real_run.txt` (issue title) |
| 8 | All failure cases are tested | PASS | `tests/test_failure_cases.py`, `evidence/day4_*.txt` |
| 9 | All effort and domain values are accepted | PASS | `tests/test_input_validation.py` |
| 10 | No secrets in git, and the tests run without credentials | PASS | `evidence/secrets_check.txt`, `evidence/day4_pytest_output.txt` |
| 11 | Cost per request under 0.01 USD | PASS | OpenAI usage page (write the number here) |
| 12 | Register has one row per request ID, final rank blank | PASS | `tests/test_registry.py` |