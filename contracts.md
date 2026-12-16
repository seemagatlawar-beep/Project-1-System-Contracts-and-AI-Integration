# Contracts: AI-Powered Portfolio Intake & Demand Triage

## 1. Purpose and systems
Receive technology demand requests, use an LLM to structure them, calculate a
preliminary prioritisation index in Python, and create a record in Linear for
portfolio review. The application supports the portfolio manager. It never makes
the final priority, funding or capacity decision.

| Role | System | Responsibility |
|---|---|---|
| Source | Tally form, read via Tally API | Collects stakeholder requests |
| AI | OpenAI API | Extracts and suggests (one transformation) |
| Application | Python | Validates, calculates, routes, tracks duplicates |
| Destination | Linear GraphQL API | Stores the demand record |
| Duplicate tracking | data/processed_requests.json | Processed request IDs and Linear issue IDs |
| Optional stretch | Google Sheets | Only after the required path works |

## 2. Input contract

### Source and request method
- Live: Tally API, `GET https://api.tally.so/forms/{formId}/submissions`,
  header `Authorization: Bearer <TALLY_API_KEY>`. Python normalises each
  submission into one DemandRequest.
- Offline and tests: a JSON file containing one DemandRequest
  (examples/input_valid.json).

### Required fields
| Field | Type | Rule |
|---|---|---|
| request_id | string | Set by code from the Tally submission ID. Never typed by the user. |
| requester | string | Non-empty |
| submitted_at | string | ISO 8601 datetime (from Tally) |
| project_name | string | Non-empty, max 120 characters |
| description | string | 30 to 3000 characters |
| expected_outcome | string | Non-empty, max 1000 characters |
| customer_domain | string | B2B, B2C or Both |
| evidence | object | Must exist. All its values may be null. |

### Optional fields
| Field | Type | Rule |
|---|---|---|
| affected_area | string | Free text |
| stakeholder_category | string | One of the six categories. A suggestion only. |
| stakeholder_impact_driver | string | One of the five drivers. A suggestion only. |
| effort_estimate | string | XS, S, M, L, XL or U. Blank becomes U. |
| target_date | string | ISO 8601 date |
| supporting_notes | string | Free text |

### evidence object
| Field | Type | Rule |
|---|---|---|
| gmv_aret_annual_m | number or null | >= 0, in millions |
| pcii_annual_m | number or null | >= 0, in millions |
| b2b_outbound_volume_m | number or null | >= 0, in millions |
| currency | string or null | Required if any number above is present. No silent default. |
| business_criticality | string or null | Risk description |
| platform_long_term_impact | string or null | Dependency or enabler description |
| assumptions | string or null | Source of the numbers |

Rules: missing evidence is `null`, never 0. Negative numbers and booleans are
rejected. Unknown fields are dropped.

### Valid example
```json
{
  "request_id": "DEM-001",
  "requester": "Head of Payments",
  "submitted_at": "2026-12-14T09:00:00Z",
  "project_name": "Checkout Conversion Improvement",
  "description": "Customers abandon checkout because the payment process is slow. The proposal is to improve checkout performance and add a payment provider.",
  "expected_outcome": "Increase checkout conversion and support additional payment methods.",
  "customer_domain": "B2C",
  "affected_area": "Payments",
  "stakeholder_category": "Commercial Uplift",
  "stakeholder_impact_driver": "GMV aRet",
  "effort_estimate": "M",
  "evidence": {
    "gmv_aret_annual_m": 18,
    "pcii_annual_m": null,
    "b2b_outbound_volume_m": null,
    "currency": "EUR",
    "business_criticality": null,
    "platform_long_term_impact": null,
    "assumptions": "Preliminary business estimate; subject to validation."
  }
}
```

### Invalid example (rejected, never sent to the LLM or Linear)
```json
{
  "request_id": "DEM-002",
  "project_name": "New Platform",
  "description": 12345,
  "expected_outcome": "",
  "customer_domain": "B2B2C",
  "stakeholder_category": "Technology",
  "effort_estimate": "Very Large"
}
```
Reasons: requester missing; submitted_at missing; evidence missing; description
has the wrong type; expected_outcome is empty; customer_domain, stakeholder_category
and effort_estimate are not allowed values.

## 3. Framework (source of truth: config/framework.json)
Business priority levels: Commercial Uplift 1; Group Strategy 2;
Logistics Strategy 2; B2B Strategy 3; Team Strategy 3; Order Economics 4.
Impact levels: Very High 1, High 2, Medium 3, Low 4, Very Low 5.

| Level | GMV aRet (M) | PCII (M) | B2B volume (M) |
|---|---|---|---|
| Very High | > 50 | > 10 | > 10 |
| High | > 25 to 50 | > 5 to 10 | > 5 to 10 |
| Medium | > 10 to 25 | > 1 to 5 | > 1 to 5 |
| Low | >= 1 to 10 | >= 0.1 to 1 | >= 0.1 to 1 |
| Very Low | < 1 | < 0.1 | < 0.1 |

Boundary convention (to confirm with the framework owner): an exact boundary value
falls into the lower impact level, except the Low/Very Low cut, which is ">=".
Currency is never assumed: a number is only usable if `currency` is present.
Qualitative drivers (Business Criticality, Platform/Long-term Impact) use the
framework definitions and always need human confirmation.
The main success measure selects one driver. The highest value across unrelated
drivers is never used.

Matrix (lower index = higher preliminary priority):

| | Very High | High | Medium | Low | Very Low |
|---|---|---|---|---|---|
| Commercial Uplift | 1 | 2 | 3 | 4 | 5 |
| Group Strategy | 2 | 3 | 4 | 5 | 6 |
| Logistics Strategy | 2 | 3 | 4 | 5 | 6 |
| B2B Strategy | 3 | 4 | 5 | 6 | 7 |
| Team Strategy | 3 | 4 | 5 | 6 | 7 |
| Order Economics | 4 | 5 | 6 | 7 | 8 |

Secondary criteria: effort (XS, S, M, L, XL, U) and customer domain (B2B, B2C,
Both). They never change the index. They support quick-win and strategic-bet
discussion only.

## 4. LLM contract
Task: convert one demand request into a standardised assessment.

Sent to the LLM: project_name, description, expected_outcome, affected_area,
evidence values, the six category definitions, the impact driver definitions.
Not sent: requester, request_id, dates, notes, any personal data.

| Output field | Type | Rule |
|---|---|---|
| standardised_title | string | Max 80 characters |
| problem_summary | string | Max 400 characters |
| benefit_summary | string | Max 400 characters |
| suggested_business_priority | string | One of the six categories |
| suggested_impact_driver | string | One of the five drivers |
| suggested_impact_level | string or null | Five levels, or null if evidence is insufficient |
| classification_rationale | string | Max 600 characters, based on source facts |
| evidence_used | array of strings | Non-empty if a level is suggested; each item names a source field |
| missing_information | array of strings | What is needed before a prioritisation discussion |
| assumptions | array of strings | Anything not stated in the source |

The LLM must: use only the source request; separate facts from assumptions; return
JSON only.
The LLM must not: invent revenue, costs, volumes, dates or owners; calculate the
index; apply effort adjustments; approve or reject; decide funding or capacity;
create Linear records.

For quantitative drivers, Python derives the level from the numbers. The LLM level
is only compared with it and logged. If they differ, the record is flagged.
Invalid LLM answers get one retry, then the record is rejected.

### When the source lacks information
- Unknown impact level: suggested_impact_level is null. Never guessed.
- Missing facts: listed in missing_information, e.g. "No annual GMV estimate provided".
- No supporting evidence: evidence_used is [] and the record becomes Pending review.
- Text fields: never filled with invented content. Use "Not stated in the request."

## 5. Confirmation rule
AI suggestions are not decisions. The portfolio manager confirms (or overrides)
category and impact level in the terminal. Python calculates the index only when
both are confirmed. Otherwise the index is null and the status is "Pending review".

## 6. Output contract
Destination: Linear GraphQL API.
### Portfolio register (CSV)

After Linear confirms an issue, the app appends one row to output/portfolio_register.csv.
Columns: request_id, project_name, business_priority_category, impact_driver,
impact_level, priority_index, customer_domain, effort_estimate, status,
linear_issue_url, final_rank, recorded_at.

Rules:
- One row per request_id. A repeated request_id is never written twice.
- final_rank is always blank. Ranking is a human decision.
- priority_index is blank for "Pending review" records.
- Text cells starting with = + - @ are quoted so spreadsheets never run them as formulas.

Comparison view (output/portfolio_view.html): static page sorted by priority_index
(lowest first, pending last). Tags are proposed, to confirm with the framework owner,
and never change the index: Quick win = Very High/High impact with XS/S effort;
Strategic bet = Very High/High impact with L/XL effort; Needs refinement = effort U.

### Request method
`POST https://api.linear.app/graphql`, header `Authorization: <LINEAR_API_KEY>`,
body: `issueCreate` mutation with teamId, title, description and labelIds.

| Linear element | Content |
|---|---|
| Title | `[request_id] standardised_title` |
| Description (markdown) | Source request ID, status, problem, benefit, category, driver, impact level, index with the note "preliminary, not a final priority", evidence used, missing information, effort, customer domain, confirmed by and when |
| Labels | status label, `Index N` (only if calculated), `Domain B2B/B2C/Both`, `Effort X` |
| Linear native priority | Left unset. Never mapped from the 1 to 8 index. |

Status values: `Ready for portfolio review` (confirmed, index calculated) or
`Pending review` (index null).

### Valid output example (internal record before sending)
```json
{
  "source_request_id": "DEM-001",
  "title": "Checkout Conversion Improvement",
  "business_priority_category": "Commercial Uplift",
  "impact_driver": "GMV aRet",
  "impact_level": "Medium",
  "preliminary_priority_index": 3,
  "effort_estimate": "M",
  "customer_domain": "B2C",
  "assessment_status": "Ready for portfolio review",
  "missing_information": ["Validated conversion improvement target"]
}
```

### Rejected output example
```json
{
  "source_request_id": "DEM-001",
  "title": "Checkout Conversion Improvement",
  "business_priority_category": "Commercial Uplift",
  "impact_level": "Medium",
  "preliminary_priority_index": 1,
  "assessment_status": "Ready for portfolio review"
}
```
Rejected because: the index is 1 but Commercial Uplift x Medium = 3; impact_driver,
effort_estimate and customer_domain are missing.

Rejection rules: malformed JSON; missing required field; category or level not
allowed; level without evidence; index that does not equal the matrix value for the
confirmed pair; missing source request ID; request ID already processed.

### Evidence linking output to source
- The Linear title starts with the request ID: `[DEM-001] ...`. The description repeats it.
- Each run writes evidence/<request_id>_<status>.json containing: the normalised input,
  the raw LLM response, the final output record and the Linear response (issue ID and URL).

## 7. Failure handling
| Failure | Result | Sent to Linear? |
|---|---|---|
| Missing required input field | rejected_input | no |
| Invalid input type or value | rejected_input | no |
| LLM answer is not valid JSON | rejected_llm (after 1 retry) | no |
| LLM answer misses a required field | rejected_llm | no |
| LLM suggests unsupported category or level | rejected_llm | no |
| Insufficient impact evidence | Pending review, index null | yes, as pending |
| Category or impact not confirmed | Pending review, index null | yes, as pending |
| Index does not match confirmed values | rejected_output | no |
| Linear API failure | failed_retry_safe, state kept | no |
| Duplicate request ID | duplicate, skipped | no |

## 8. Duplicates and retry safety
request_id is the unique key. Before the LLM call, check data/processed_requests.json.
After Linear returns success, save request_id, Linear issue ID, URL and timestamp.
If Linear succeeded but the local save failed, do not blindly retry: search Linear
for the request_id in issue titles first.

## 9. Trust boundaries
| # | Boundary | Risk | Control |
|---|---|---|---|
| 1 | Tally to Python | Missing, wrong or hostile input | Validate fields, types, enums. Treat text as data. |
| 2 | Python to OpenAI | Data leakage, prompt injection | Send only listed fields. Text sits inside delimiters, with an instruction to ignore commands in it. |
| 3 | OpenAI to Python | Invented or malformed output | Validate JSON, enums, evidence. Human confirmation. |
| 4 | Python to Linear | API failure, duplicates, wrong data | Validate before send, duplicate check, key in environment, traceable ID. |
