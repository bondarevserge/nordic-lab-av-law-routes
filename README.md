# Nordic Lab: AV Law Routes

**Can a streaming service count a film towards its investment obligation? Who decides a festival permit after a regulator changes, and what fee applies?**

AV Law Routes helps a reporting team or an editor check the source behind a decision. It follows Danish parliamentary references, retrieves numbered Finnish provisions and rechecks selected Nordic cases. A local Python library lets you compare two sets of facts and see which conclusions change.

## Run the examples

From the extracted folder, use Python 3.10 or later. The examples and tests run offline with the standard library.

```sh
python3 -m avlaw_routes demo
python3 -m unittest discover -q
```

On Windows use `py -3` in place of `python3`. No account or API key is required. Add `--json` to the demo for structured output.

### Before signing a VOD investment statement

A Danish reporting team has accepted DKK 4.9m of investment against DKK 100m of relevant turnover. A disputed DKK 200,000 title would move the share from 4.9% to 5.1%. Under [Act 615 as published, §4](https://www.retsinformation.dk/eli/lta/2024/615), that would change the additional contribution by **DKK 3m**. This illustration assumes a covered provider, one year, no averaging and no foreign credits. The 2% base is common to both outcomes.

The [agency FAQ](https://slks.dk/omraader/medier-og-tech/kulturbidraget/) describes spending and filming alternatives. The published §4(4) sets a language criterion. The reporting team needs the applicable legal basis for the alternative before counting this title. Section 9 requires an annual investment statement with independent auditor assurance. [Order 813 §§5–6](https://www.retsinformation.dk/eli/lta/2024/813) describes the aggregate return and averaging option.

```sh
python3 -m avlaw_routes find --iris 9952 --same-title --section 4
python3 -m avlaw_routes check dk
```

These commands contact public sources. Follow [IRIS 9952](https://merlin.obs.coe.int/article/9952) to the original bill and check the later bill with the same title. The expected outcome is `REVIEW`. The discrepancy needs an answer from the relevant legal authority.

### Before quoting a festival permit fee

Fix the decision on 2 February 2026 and the screening on 21 February. Assume one permit to show unclassified, unmarked films at a special event, with no waiver.

| Application legally pending | Deciding authority | Standard fee |
|---|---|---:|
| 31 December 2025 | Kuvi | €165 |
| 2 January 2026 | Kuvi | €170 |

[Act 511/2025 §7](https://www.finlex.fi/fi/lainsaadanto/2025/511#sec_7) transfers pending cases and redirects references to the former authority. [Decree 971/2025 §7](https://www.finlex.fi/fi/lainsaadanto/2025/971#sec_7) preserves the [earlier fee](https://www.finlex.fi/fi/lainsaadanto/2023/1152#sec_1) for earlier cases.

```sh
python3 -m avlaw_routes fi compare
python3 -m avlaw_routes fi decide --decision 2026-02-02 --screening 2026-02-21
```

The second command identifies Kuvi and asks for the date the initiating document reached the competent authority. Add `--pending 2025-12-31` to determine the tariff. Supply `--waiver none` or `--waiver granted` only when confirmed. A missing fact leaves the affected answer open.

## Reuse a reviewed decision

```python
from avlaw_routes import compare, load_route

case = load_route()
result = compare(
    case,
    fixed={"decision": "2026-02-02", "screening": "2026-02-21", "waiver": "none"},
    vary="pending",
    values=["2025-12-31", "2026-01-02"],
)
print(result["outputs"]["authority"]["state"])  # same
print(result["outputs"]["standard_permit_fee_eur"]["values"])  # [165, 170]
```

The [source guide](SOURCES.md) covers live verification, Finnish and Swedish wording, exact version identifiers, Norwegian commencement and local rules. Each answer is limited to the facts, dates and provisions reviewed. A matching source can still have been overtaken by later legislation.

**Status** · 0.1.0rc1, an early release with dated examples and limited coverage. The original project is [MIT licensed](LICENSE); [source attribution and separate terms](NOTICE.md) apply to third-party material. Independent work with no institutional endorsement.
