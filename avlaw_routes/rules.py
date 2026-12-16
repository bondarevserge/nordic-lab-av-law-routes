"""Evaluate an editor's dated rules. No discovery, inference or network access here."""

import json
from datetime import date
from itertools import combinations
from pathlib import Path
from urllib.parse import urlsplit


class RouteError(ValueError):
    """A route, citation or fact is missing, ambiguous or malformed."""


def require(ok, message):
    if not ok:
        raise RouteError(message)


def _date(value):
    try:
        valid = isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        valid = False
    require(valid, f"Expected a calendar date in YYYY-MM-DD format, got {value!r}")


def _fact(value, spec):
    if spec["kind"] == "date":
        _date(value)
    else:
        require(value in spec["values"], "Choose one of " + ", ".join(spec["values"]))


def _rules(route):
    inputs = route["inputs"]
    citations = route["evidence"]
    _date(route["as_of"])
    require(route["schema"] == 1, "Unsupported route schema")
    for key in ("id", "question", "scope"):
        require(isinstance(route[key], str) and route[key].strip(), f"Missing {key}")
    require(inputs and citations and route["outputs"], "Incomplete route")
    require(
        isinstance(route["cautions"], list) and all(isinstance(x, str) for x in route["cautions"]),
        "Bad cautions",
    )
    for name, spec in inputs.items():
        require(spec["kind"] in ("date", "enum") and spec["prompt"], f"Invalid input {name}")
        if spec["kind"] == "enum":
            choices = spec["values"]
            require(
                isinstance(choices, list)
                and choices
                and len(choices) == len(set(choices))
                and all(isinstance(x, str) and x for x in choices),
                f"Invalid choices for {name}",
            )
    for before, after in route.get("chronology", []):
        require(
            before != after and all(inputs[k]["kind"] == "date" for k in (before, after)),
            "Invalid chronology",
        )
    for ref, item in citations.items():
        require(item["locator"] and item["english"], f"Incomplete citation {ref}")
        sources = [s for s in item.values() if isinstance(s, dict)]
        require(sources, f"No public source for {ref}")
        for s in sources:
            u = urlsplit(s["web"])
            require(
                u.scheme == "https" and u.hostname and not u.username,
                f"Missing HTTPS citation for {ref}",
            )

    def check_refs(refs):
        require(
            isinstance(refs, list) and refs and set(refs) <= set(citations),
            "Unknown or empty evidence reference",
        )

    check_refs(route["scope_evidence"])
    for name, slot in route["outputs"].items():
        needs = slot["requires"]
        require(
            needs
            and isinstance(needs, list)
            and set(needs) <= set(inputs)
            and len(set(needs)) == len(needs),
            f"Invalid dependencies for {name}",
        )
        require(slot["rules"] and slot["boundary"], f"Missing rules or scope limit for {name}")
        require(
            len({type(rule["value"]) for rule in slot["rules"]}) == 1,
            f"Inconsistent outcome types for {name}",
        )
        check_refs(slot["refs"])
        for rule in slot["rules"]:
            require(set(rule["when"]) == set(needs), f"Undeclared or missing dependency for {name}")
            require(
                type(rule["value"]) in (str, int, bool) and rule["reason"],
                f"Invalid outcome for {name}",
            )
            check_refs(rule["refs"])
            for field, span in rule["when"].items():
                require(isinstance(span, list) and len(span) == 2, f"Bad interval for {field}")
                left, right = span
                for value in span:
                    _fact(value, inputs[field])
                require(
                    left <= right and (inputs[field]["kind"] == "date" or left == right),
                    f"Invalid interval for {field}",
                )
        for a, b in combinations(slot["rules"], 2):

            def intersects(field):
                l1, r1 = a["when"][field]
                l2, r2 = b["when"][field]
                return max(l1, l2) <= min(r1, r2)

            require(not all(intersects(field) for field in needs), f"Overlapping rules for {name}")


def validate(route):
    """Fail closed on malformed citations, ambiguous rules and untyped inputs."""
    try:
        _rules(route)
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        if isinstance(exc, RouteError):
            raise
        raise RouteError(f"Malformed route ({exc})") from exc


def _unique(items):
    obj = {}
    for k, v in items:
        require(k not in obj, f"Duplicate JSON key {k}")
        obj[k] = v
    return obj


def load_route(path=None):
    """Load the bundled Finnish demonstration or an explicit local JSON route."""
    source = (
        Path(path) if path is not None else Path(__file__).parent / "examples" / "fi-screening.json"
    )
    route = json.loads(source.read_text(encoding="utf-8"), object_pairs_hook=_unique)
    validate(route)
    return route


def _sources(route, refs, full):
    result = {}
    for k in sorted(refs):
        item = route["evidence"][k]
        brief = {"locator": item["locator"]}
        brief.update({lang: s["web"] for lang, s in item.items() if isinstance(s, dict)})
        result[k] = item if full else brief
    return result


def _metadata(route):
    return {k: route[k] for k in ("id", "question", "scope", "as_of", "cautions")}


def evaluate(route, facts, *, evidence=False):
    """Return an independent answer or a precise request for each output."""
    validate(route)
    require(isinstance(facts, dict), "Expected a dictionary of confirmed facts")
    unknown = set(facts) - set(route["inputs"])
    require(not unknown, "Unknown facts " + ", ".join(sorted(map(str, unknown))))
    for k, v in facts.items():
        _fact(v, route["inputs"][k])
    for before, after in route.get("chronology", []):
        if before in facts and after in facts:
            require(facts[before] <= facts[after], f"{before} cannot be later than {after}")
    outputs = {}
    refs = set(route["scope_evidence"])
    for name, slot in route["outputs"].items():
        missing = [k for k in slot["requires"] if k not in facts]
        result = dict(state="unresolved", value=None, refs=slot["refs"])
        if missing:
            result["confirm"] = [route["inputs"][k]["prompt"] for k in missing]
        else:
            rule = next(
                (
                    r
                    for r in slot["rules"]
                    if all(lo <= facts[k] <= hi for k, (lo, hi) in r["when"].items())
                ),
                None,
            )
            if rule is None:
                result["confirm"] = [slot["boundary"]]
            else:
                result.update(
                    state="reviewed_rule",
                    value=rule["value"],
                    reason=rule["reason"],
                    refs=rule["refs"],
                )
        outputs[name] = result
        refs.update(result["refs"])
    return dict(
        **_metadata(route),
        facts=dict(facts),
        outputs=outputs,
        references=_sources(route, refs, evidence),
    )


def compare(route, fixed, vary, values, *, evidence=False):
    """Hold all supplied facts constant except one. Never compare unknowns as zeroes."""
    validate(route)
    require(
        isinstance(fixed, dict) and vary not in fixed and vary in route["inputs"],
        "Vary exactly one input absent from the fixed facts",
    )
    require(
        isinstance(values, (tuple, list)) and len(values) == 2 and values[0] != values[1],
        "Supply two different alternatives",
    )
    trials = [evaluate(route, {**fixed, vary: v}, evidence=evidence) for v in values]
    outcomes = {}
    for name in route["outputs"]:
        slots = [t["outputs"][name] for t in trials]
        items = [s["value"] for s in slots]
        state = "unresolved" if None in items else "same" if items[0] == items[1] else "changed"
        result = dict(values=items, state=state, refs=[s["refs"] for s in slots])
        if state == "unresolved":
            result["confirm"] = list(dict.fromkeys(p for s in slots for p in s.get("confirm", [])))
        elif all(type(x) is int for x in items):
            result["difference"] = items[1] - items[0]
        outcomes[name] = result
    return dict(
        **_metadata(route),
        fixed=dict(fixed),
        vary=vary,
        alternatives=list(values),
        outputs=outcomes,
        references={**trials[0]["references"], **trials[1]["references"]},
    )
