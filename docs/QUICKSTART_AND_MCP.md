**English** · [Français](QUICKSTART_AND_MCP.fr.md)

> **Disclaimer.** Independent open-source legal-verification software. It is not affiliated with, commissioned by or endorsed by the European Audiovisual Observatory, the Council of Europe or any institution, body, office or agency of the European Union. Its outputs show only whether retrieved primary-source texts and their timestamps match deterministic checks. They are not legal advice, and they carry no implication as to whether any EU directive or regulation has been completely or correctly transposed into national law: that assessment belongs to the European Commission and the Court of Justice of the European Union (for Norway as an EEA State, the EFTA Surveillance Authority and the EFTA Court).

# Quick start and MCP setup

## Requirements

Python 3.10 or later (tested on 3.10, 3.11, 3.12, 3.13 and 3.14). No third-party packages. Live commands need an ordinary internet connection that can reach the official hosts listed in [SOURCES.md](../SOURCES.md).

```bash
git clone <repository-url> nordic-baltic-law-routes
cd nordic-baltic-law-routes
python3 -m unittest discover -s tests      # 174 offline tests
python3 -m nb_law_routes --version
```

Installing is optional. `pip install .` adds two console commands, `nb-law-routes` and `avlaw`. Without installing, run `python3 -m nb_law_routes` from the repository folder. `python3 -m avlaw_routes` is the same program under the earlier package name.

## Offline commands

```bash
python3 -m nb_law_routes demo
python3 -m nb_law_routes benchmark                       # JSON
python3 -m nb_law_routes benchmark --format markdown
python3 -m nb_law_routes lineage --celex 32019L0789 --as-of 2026-12-18
python3 -m nb_law_routes lineage --celex 32019L0882 --as-of 2026-12-18
python3 -m nb_law_routes transition fi-511-2025-permit-fee \
    --application-date 2025-11-03 --decision-date 2026-02-01
python3 -m nb_law_routes transition no-lov-2025-02-28-2 --question reporting --as-of 2026-12-18
python3 -m nb_law_routes transition no-lovvedtak-2-2026-2027 --event-date 2027-02-01
python3 -m nb_law_routes cite "Directive (EU) 2019/790, SFS 2026:1903, LOV-2025-02-28-2"
python3 -m nb_law_routes heal-links "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32018L1808"
python3 -m nb_law_routes lv-parse saved_likumi_page.html
python3 -m nb_law_routes snapshot lt saved_etar_export.html --sha256 <expected-sha256> \
    --source-url <e-TAR address> --retrieved-on 2026-12-18
python3 -m nb_law_routes urls se
```

Transition presets: `dk-615-2024`, `fi-1230-2026`, `fi-511-2025-permit-fee`, `no-lov-2025-02-28-2`, `no-lovvedtak-2-2026-2027`. When a date that would change the answer is missing, `transition` returns `ABSTAIN` and names the missing date.

## Live commands

```bash
python3 -m nb_law_routes probe                 # status of every official endpoint
python3 -m nb_law_routes check dk              # Folketing ODA + retsinformation.dk + SLKS
python3 -m nb_law_routes check no              # Lovdata + Stortinget step 5 "LOV"
python3 -m nb_law_routes check no --direct-injection
python3 -m nb_law_routes check se              # Riksdagen + SFS 2026:1903
python3 -m nb_law_routes check fi-1230         # Finlex open data, Act 1230/2026
python3 -m nb_law_routes find L 159            # trace a Danish bill
python3 -m nb_law_routes lineage --celex 32019L0790 --live
python3 -m nb_law_routes heal-links --live "<url>"
python3 -m nb_law_routes radar --state PRIOR_RUN_STATE.json --budget 300
```

A live check never substitutes a stored value for a failed request. A failure is reported as `BLOCKED`, `HTTP_ERROR`, `TIMEOUT` or `FAILED` with the status that was received. The link healer and the radar read `robots.txt` (use `--no-robots` only for your own testing). Requests to one host are spaced at least 1.1 seconds apart.

## MCP server

`python3 -m nb_law_routes mcp` starts a Model Context Protocol server on standard input and output: newline-delimited JSON-RPC 2.0, protocol versions 2025-06-18, 2025-03-26 and 2024-11-05. It supports `initialize`, `notifications/initialized`, `ping`, `tools/list` and `tools/call`.

| Tool | Arguments | What it returns |
|---|---|---|
| `verify_citation` | `citation` (required), `live` | Persistent official addresses for a CELEX number, EU act, SFS number, LOV/FOR identifier, Finlex number, Danish act, HUDOC item or URL; with `live`, the result of fetching each one |
| `check_country_route` | `country` (required), `as_of`, `live`, `facts` | A country check: `dk`, `no`, `se`, `fi-1230`, or the offline `fi-screening` decision route |
| `trace_implementing_lineage` | `celex` (required), `as_of`, `countries`, `live` | National implementing measures traced by this tool and their stage on the date; not a transposition assessment |
| `decide_transition` | `rule` (required), `facts`, `as_of`, `question` | The regime that applies, whether a report is due, or `ABSTAIN` with the missing date |
| `heal_legal_link` | `url` (required), `live` | Problems found with a link and the persistent official address proposed instead |
| `run_benchmark` | `detail` | Benchmark v2 results |

Tools never fetch anything unless `live` is true. A tool failure is returned as a result with `isError: true`, not as a protocol error.

In the examples below, replace `/ABSOLUTE/PATH/TO/nordic-baltic-law-routes` with the folder where you cloned the repository. Client configuration formats change; if one of these does not load, check the client's current MCP documentation.

### Claude Desktop

Add to `claude_desktop_config.json` (Settings → Developer → Edit Config):

```json
{
  "mcpServers": {
    "nb-law-routes": {
      "command": "python3",
      "args": ["-m", "nb_law_routes", "mcp"],
      "cwd": "/ABSOLUTE/PATH/TO/nordic-baltic-law-routes"
    }
  }
}
```

If your version of Claude Desktop ignores `cwd`, install the package (`pip install .`) or use `"env": {"PYTHONPATH": "/ABSOLUTE/PATH/TO/nordic-baltic-law-routes"}` instead.

### Claude Code

From the repository folder:

```bash
claude mcp add nb-law-routes -- python3 -m nb_law_routes mcp
```

Or in a project `.mcp.json`:

```json
{
  "mcpServers": {
    "nb-law-routes": {
      "command": "python3",
      "args": ["-m", "nb_law_routes", "mcp"],
      "env": {"PYTHONPATH": "/ABSOLUTE/PATH/TO/nordic-baltic-law-routes"}
    }
  }
}
```

[SKILL.md](../SKILL.md) can be placed in `.claude/skills/nb-law-routes/SKILL.md` so that Claude Code knows when and how to use the tools.

### OpenAI Codex CLI

In `~/.codex/config.toml`:

```toml
[mcp_servers.nb-law-routes]
command = "python3"
args = ["-m", "nb_law_routes", "mcp"]
env = { PYTHONPATH = "/ABSOLUTE/PATH/TO/nordic-baltic-law-routes" }
```

### Cursor

In `.cursor/mcp.json` (project) or `~/.cursor/mcp.json` (global):

```json
{
  "mcpServers": {
    "nb-law-routes": {
      "command": "python3",
      "args": ["-m", "nb_law_routes", "mcp"],
      "env": {"PYTHONPATH": "/ABSOLUTE/PATH/TO/nordic-baltic-law-routes"}
    }
  }
}
```

### Testing the server by hand

```bash
printf '%s\n' \
 '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"manual","version":"0"}}}' \
 '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
 '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
 '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"decide_transition","arguments":{"rule":"no-lovvedtak-2-2026-2027","facts":{"event_date":"2027-02-01"}}}}' \
 | python3 -m nb_law_routes mcp
```

The last answer is `ABSTAIN`: Lovvedtak 2 (2026-2027) has no commencement date in the record the tool holds, so the tool does not guess one.
