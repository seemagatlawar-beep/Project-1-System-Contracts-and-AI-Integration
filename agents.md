# agents.md

## Project purpose
Python application that standardises technology demand intake and supports
preliminary portfolio prioritisation. It supports governance and never makes the
final priority, funding or capacity decision.

## Active scope
Tally submission -> input validation -> duplicate check -> LLM transformation ->
LLM output validation -> manager confirmation -> Python matrix index ->
Linear issue -> processed-requests registry.
Optional stretch, only after everything else passes: Google Sheets row.

## System contracts
contracts.md is the source of truth. config/framework.json holds categories,
thresholds and the matrix. If an implementation need conflicts with a contract,
explain the conflict. Never change the framework silently.

## Repository map
- config/framework.json       categories, levels, thresholds, matrix
- src/tally_source.py         pull and normalise Tally submissions
- src/input_validation.py     input contract
- src/llm_transform.py        prompt, LLM call, one retry (only file that calls the LLM)
- src/output_validation.py    LLM contract and output contract
- src/priority_matrix.py      impact from numbers, index lookup
- src/linear_client.py        Linear GraphQL client (only file that calls Linear)
- src/registry.py             processed-requests file
- src/integration.py          full flow and command line entry point
- tests/                      pytest, mocks only
- examples/                   valid and invalid input, LLM response, output record
- evidence/                   run logs and per-record JSON

## Commands
- Setup: python3 -m venv .venv && source .venv/bin/activate && python -m pip install -r requirements.txt
- Test: python -m pytest -v
- Run from a file: python -m src.integration --file examples/input_valid.json
- Run from Tally: python -m src.integration --tally

## Definition of done
- All 30 matrix cells tested and equal to the contract.
- No index is calculated from unconfirmed values.
- A valid record creates exactly one Linear issue; a repeat run creates none.
- All ten failure cases in contracts.md section 7 are tested.
- Unit tests pass without live credentials.
- README setup works from a clean environment.
- No secrets in the repository.

## Rules for secrets
- Keys live only in .env (OPENAI_API_KEY, OPENAI_MODEL, TALLY_API_KEY,
  TALLY_FORM_ID, LINEAR_API_KEY, LINEAR_TEAM_ID). .env.example has placeholders only.
- Never print, log or commit keys. Never put keys in examples or evidence.

## Rules for changing files
- Read agents.md and contracts.md first. Explain the plan before coding.
- Work in small steps. Run the tests after each step. Report failures honestly.
- Do not overwrite existing work without checking it.
- Only llm_transform.py calls the LLM. Only linear_client.py calls Linear.
- The LLM never calculates the index. Missing evidence is null, never 0.
- Do not invent an effort formula or change the matrix.
- Mock tests and live tests are reported separately.
- Update contracts.md and tests in the same change as any contract change.

## Out of scope
Autonomous agents, MCP, RAG or vector databases, multi-tenant features, a portfolio
dashboard, automatic approval or rejection, funding or capacity allocation, effort-based
scoring, ROI calculation, extra destination systems before the Linear path works.
