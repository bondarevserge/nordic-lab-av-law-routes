[English](QUICKSTART_AND_MCP.md) · **Français**

> **Avertissement.** Logiciel libre indépendant de vérification juridique. Il n'est ni affilié à l'Observatoire européen de l'audiovisuel, au Conseil de l'Europe ni à aucune institution, aucun organe ou organisme de l'Union européenne, ni mandaté ni approuvé par eux. Ses résultats établissent uniquement la concordance déterministe avec les textes de sources primaires récupérés et leurs horodatages. Ils ne constituent pas un conseil juridique et ne préjugent en rien du caractère complet ou correct de la transposition en droit national d'une directive ou d'un règlement de l'Union européenne : cette appréciation relève de la compétence de la Commission européenne et de la Cour de justice de l'Union européenne (pour la Norvège, en tant qu'État de l'EEE, de l'Autorité de surveillance AELE et de la Cour AELE).

# Démarrage rapide et configuration MCP

## Configuration requise

Python 3.10 ou version ultérieure (testé sous 3.10, 3.11, 3.12, 3.13 et 3.14). Aucun paquet tiers. Les commandes en direct nécessitent une connexion internet ordinaire permettant d'atteindre les hôtes officiels énumérés dans [SOURCES.fr.md](../SOURCES.fr.md).

```bash
git clone <repository-url> nordic-baltic-law-routes
cd nordic-baltic-law-routes
python3 -m unittest discover -s tests      # 174 tests hors ligne
python3 -m nb_law_routes --version
```

L'installation est facultative. `pip install .` ajoute deux commandes de console, `nb-law-routes` et `avlaw`. Sans installation, exécutez `python3 -m nb_law_routes` depuis le dossier du dépôt. `python3 -m avlaw_routes` est le même programme sous l'ancien nom du paquet.

## Commandes hors ligne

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

Préréglages de transition : `dk-615-2024`, `fi-1230-2026`, `fi-511-2025-permit-fee`, `no-lov-2025-02-28-2`, `no-lovvedtak-2-2026-2027`. Lorsqu'une date susceptible de modifier la réponse fait défaut, `transition` renvoie `ABSTAIN` et indique la date manquante.

## Commandes en direct

```bash
python3 -m nb_law_routes probe                 # état de chaque point d'accès officiel
python3 -m nb_law_routes check dk              # ODA du Folketing + retsinformation.dk + SLKS
python3 -m nb_law_routes check no              # Lovdata + Storting, étape 5 "LOV"
python3 -m nb_law_routes check no --direct-injection
python3 -m nb_law_routes check se              # Riksdagen + SFS 2026:1903
python3 -m nb_law_routes check fi-1230         # données ouvertes de Finlex, loi 1230/2026
python3 -m nb_law_routes find L 159            # retracer un projet de loi danois
python3 -m nb_law_routes lineage --celex 32019L0790 --live
python3 -m nb_law_routes heal-links --live "<url>"
python3 -m nb_law_routes radar --state PRIOR_RUN_STATE.json --budget 300
```

Un contrôle en direct ne substitue jamais une valeur stockée à une requête ayant échoué. Un échec est signalé par `BLOCKED`, `HTTP_ERROR`, `TIMEOUT` ou `FAILED`, avec le statut reçu. Le réparateur de liens et la veille des journaux officiels lisent `robots.txt` (n'utilisez `--no-robots` que pour vos propres essais). Les requêtes adressées à un même hôte sont espacées d'au moins 1,1 seconde.

## Serveur MCP

`python3 -m nb_law_routes mcp` démarre un serveur MCP (Model Context Protocol) sur l'entrée et la sortie standard : JSON-RPC 2.0 délimité par des sauts de ligne, versions du protocole 2025-06-18, 2025-03-26 et 2024-11-05. Il prend en charge `initialize`, `notifications/initialized`, `ping`, `tools/list` et `tools/call`.

| Outil | Arguments | Résultat renvoyé |
|---|---|---|
| `verify_citation` | `citation` (obligatoire), `live` | Adresses officielles pérennes pour un numéro CELEX, un acte de l'Union, un numéro SFS, un identifiant LOV/FOR, un numéro Finlex, une loi danoise, un document HUDOC ou une URL ; avec `live`, le résultat de la récupération de chacune d'elles |
| `check_country_route` | `country` (obligatoire), `as_of`, `live`, `facts` | Un contrôle par pays : `dk`, `no`, `se`, `fi-1230`, ou la procédure de décision hors ligne `fi-screening` |
| `trace_implementing_lineage` | `celex` (obligatoire), `as_of`, `countries`, `live` | Les mesures nationales d'exécution retracées par cet outil et leur stade à la date indiquée ; il ne s'agit pas d'une appréciation de la transposition |
| `decide_transition` | `rule` (obligatoire), `facts`, `as_of`, `question` | Le régime applicable, l'exigibilité ou non d'un rapport, ou `ABSTAIN` avec la date manquante |
| `heal_legal_link` | `url` (obligatoire), `live` | Les problèmes relevés dans un lien et l'adresse officielle pérenne proposée à la place |
| `run_benchmark` | `detail` | Résultats du banc d'essai v2 |

Les outils ne récupèrent rien à moins que `live` ait la valeur true. Une défaillance d'un outil est renvoyée sous la forme d'un résultat portant `isError: true`, et non d'une erreur de protocole.

Dans les exemples ci-dessous, remplacez `/ABSOLUTE/PATH/TO/nordic-baltic-law-routes` par le dossier dans lequel vous avez cloné le dépôt. Les formats de configuration des clients évoluent ; si l'une de ces configurations ne se charge pas, consultez la documentation MCP actuelle du client.

### Claude Desktop

Ajoutez à `claude_desktop_config.json` (Settings → Developer → Edit Config) :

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

Si votre version de Claude Desktop ignore `cwd`, installez le paquet (`pip install .`) ou utilisez à la place `"env": {"PYTHONPATH": "/ABSOLUTE/PATH/TO/nordic-baltic-law-routes"}`.

### Claude Code

Depuis le dossier du dépôt :

```bash
claude mcp add nb-law-routes -- python3 -m nb_law_routes mcp
```

Ou dans un fichier `.mcp.json` de projet :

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

[SKILL.md](../SKILL.md) peut être placé dans `.claude/skills/nb-law-routes/SKILL.md` afin que Claude Code sache quand et comment utiliser les outils.

### OpenAI Codex CLI

Dans `~/.codex/config.toml` :

```toml
[mcp_servers.nb-law-routes]
command = "python3"
args = ["-m", "nb_law_routes", "mcp"]
env = { PYTHONPATH = "/ABSOLUTE/PATH/TO/nordic-baltic-law-routes" }
```

### Cursor

Dans `.cursor/mcp.json` (projet) ou `~/.cursor/mcp.json` (global) :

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

### Tester le serveur manuellement

```bash
printf '%s\n' \
 '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"manual","version":"0"}}}' \
 '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
 '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
 '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"decide_transition","arguments":{"rule":"no-lovvedtak-2-2026-2027","facts":{"event_date":"2027-02-01"}}}}' \
 | python3 -m nb_law_routes mcp
```

La dernière réponse est `ABSTAIN` : le Lovvedtak 2 (2026-2027) ne comporte aucune date d'entrée en vigueur dans le registre que détient l'outil, de sorte que l'outil n'en suppose aucune.
