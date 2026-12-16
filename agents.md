# agents.md

## Project purpose
Python application that standardises technology demand intake and supports
preliminary portfolio prioritisation. It supports governance and never makes the
final priority, funding or capacity decision.

## Active scope
Tally submission -> input validation -> duplicate check -> LLM transformation ->
LLM output validation -> manager confirmation -> Python matrix index ->
Linear issue -> processed-requests file -> portfolio register CSV (one row per request,
final rank always blank) -> comparison view (static HTML).
The register CSV can be imported into Google Sheets by hand. There is no Sheets API.

## System contracts
contracts.md is the source of truth. config/framework.json holds categories,
thresholds and the matrix. If an implementation need conflicts with a contract,
explain the conflict. Never change the framework silently.

## Repository map
- config/framework.json       categories, levels, thresholds, matrix, category descriptions
- config/tally_mapping.json   Tally question title -> input field
- src/errors.py               error types and result statuses
- src/tally_source.py         pull and normalise Tally submissions
- src/input_validation.py     input contract
- src/llm_transform.py        prompt, LLM call, one retry (only file that calls the LLM)
- src/output_validation.py    LLM contract and output contract
- src/priority_matrix.py      impact from numbers, index lookup
- src/linear_client.py        Linear GraphQL client (only file that calls Linear)
- src/processed_store.py      processed-requests file (duplicate protection)
- src/registry.py             portfolio register CSV
- src/comparison_view.py      static HTML comparison view from the register
- src/logging_setup.py        logging with secret masking
- src/check_connections.py    connection checks without the LLM
- src/integration.py          full flow and command line entry point
- tests/                      pytest, mocks only
- examples/                   valid and invalid input, LLM response, output record, failure cases
- evidence/                   run logs and per-record JSON

### Boundaries
- Only `src/llm_transform.py` calls the LLM.
- Only `src/linear_client.py` calls Linear.
- Only `src/registry.py` writes the register CSV (`output/portfolio_register.csv`).
- Only `src/processed_store.py` writes `data/processed_requests.json`.

## Commands
- Setup: python3 -m venv .venv && source .venv/bin/activate && python -m pip install -r requirements.txt
- Test: python -m pytest -v
- Run from a file: python -u -m src.integration --file examples/input_valid.json
- Run from Tally: python -u -m src.integration --tally
- Check connections: python -m src.check_connections --tally | --linear | --linear-create-test --dry-run
- Comparison view: python -m src.comparison_view --register output/portfolio_register.csv --out output/portfolio_view.html
- Python 3.12 (3.11 also works). Pinned dependencies in requirements.txt.

### Run options
- `--dry-run`: mock Linear. Nothing is created and nothing is saved.
- `--llm-fixture PATH`: use a stored LLM answer instead of calling the API (no API call).

### Operational rule
After a `needs_manual_check` result, never rerun the request before checking Linear for its request ID.

## Definition of done
- All 30 matrix cells tested and equal to the contract.
- No index is calculated from unconfirmed values.
- A valid record creates exactly one Linear issue; a repeat run creates none.
- All ten failure cases in contracts.md section 7 are tested.
- Evidence exists for one successful run and for at least four failure cases.
- Unit tests pass without live credentials.
- README setup works from a clean environment.
- No secrets in the repository.
- A task is done when `python -m pytest -v` is green and a matching `evidence/` file exists.

## Rules for secrets
- Keys live only in .env (OPENAI_API_KEY, OPENAI_MODEL, TALLY_API_KEY,
  TALLY_FORM_ID, LINEAR_API_KEY, LINEAR_TEAM_ID). .env.example has placeholders only.
- Never print, log or commit keys. Never put keys in examples or evidence.
- Never log request text or keys. Logs hold request IDs and statuses only.
- Evidence files hold request IDs, statuses and the structured record only.
- Raw Tally dumps (`data/tally_raw.json`) are allowed only in the git-ignored `data/` folder.

## Rules for changing files
- Read agents.md and contracts.md first. Explain the plan before coding.
- Work in small steps. Run the tests after each step. Report failures honestly.
- Do not overwrite existing work without checking it.
- The LLM never calculates the index. Missing evidence is null, never 0.
- Do not invent an effort formula or change the matrix.
- Mock tests and live tests are reported separately.
- Update contracts.md and tests in the same change as any contract change.
- Changing the prompt means raising `PROMPT_VERSION` in `src/llm_transform.py` and rerunning the tests.
- Changing `config/framework.json` means rerunning the 30-cell matrix tests (`tests/test_priority_matrix.py`).

## Out of scope
Autonomous agents, MCP, RAG or vector databases, multi-tenant features, a portfolio
dashboard, automatic approval or rejection, funding or capacity allocation, effort-based
scoring, ROI calculation, extra destination systems before the Linear path works.