# Contributing

> Independent open-source legal-verification software. Not affiliated with, commissioned by or endorsed by the European Audiovisual Observatory, the Council of Europe or any EU institution. Not legal advice; no implication as to whether any EU act has been completely or correctly transposed.

Contributions are accepted under the MIT License (see [LICENSE](LICENSE)).

## Rules for code

- Python standard library only; keep Python 3.10 to 3.14 working.
- Read only the official hosts in `nb_law_routes/sources.py`. Adding a host needs a reason: which record it publishes, and that it is the official publisher.
- Do not query secondary databases, and do not try to get past a challenge page, CAPTCHA, firewall or `robots.txt` rule. If a source refuses automated clients, add it as a Tier 2 snapshot.
- Keep legal stages (tabled, adopted, assented, published, in force, repealed) and money stages (announced, allocated, contracted, disbursed, paid) apart. A check must name the evidence for each stage it reports.
- When an input that would change the answer is missing, return `ABSTAIN` or `REVIEW`. Never return a stored value as a live result.
- Every new check needs offline tests with fixtures labelled as synthetic. Do not commit real retrieved pages unless the publisher's terms allow it.

## Before opening a pull request

```bash
python3 -m unittest discover -s tests
python3 -m nb_law_routes benchmark --format markdown
```

## Reporting a wrong result

Open an issue with the command, its full output, the date you ran it and the official document that shows the correct answer (address and, if possible, the passage).
