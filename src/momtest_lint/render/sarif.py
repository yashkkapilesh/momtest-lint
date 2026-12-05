"""SARIF 2.1.0 renderer so findings show up in GitHub code scanning."""

from __future__ import annotations

import json
from typing import Any

from .. import __version__


def render_sarif(result: dict[str, Any]) -> str:
    rules = [
        {
            "id": r["id"],
            "name": r["name"].replace(" ", ""),
            "shortDescription": {"text": r["name"]},
            "fullDescription": {"text": r["description"]},
            "helpUri": "https://github.com/yashkkapilesh/momtest-lint#how-scoring-works",
        }
        for r in result["rules"]
    ]
    results = []
    for f in result["findings"]:
        if f["kind"] != "anti":
            continue
        line = result["turns"][f["turn_index"]]["line"]
        results.append(
            {
                "ruleId": f["rule_id"],
                "level": "warning" if f["scored"] else "note",
                "message": {"text": f"{f['message']} Try: {f['suggestion']}".strip()},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": result["source"]},
                            "region": {"startLine": max(1, int(line))},
                        }
                    }
                ],
            }
        )
    doc = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "momtest-lint",
                        "version": __version__,
                        "informationUri": "https://github.com/yashkkapilesh/momtest-lint",
                        "rules": rules,
                    }
                },
                "results": results,
                "properties": {"interviewerScore": result["score"], "grade": result["grade"]},
            }
        ],
    }
    return json.dumps(doc, indent=2) + "\n"
