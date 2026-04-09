import json
from typing import Any

from app.models.schemas import MoleculeNode, RetrosynthesisStep


class RavenParseError(Exception):
    pass


def _to_positive_int(value: Any, default: int = 1) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed >= 1 else default


def _extract_json_text(raw_output: str) -> str:
    raw_output = raw_output.strip()
    if raw_output.startswith("{"):
        return raw_output

    start = raw_output.find("{")
    end = raw_output.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise RavenParseError("No JSON object found in Raven output")
    return raw_output[start : end + 1]


def parse_raven_output(raw_output: str) -> dict[str, Any]:
    json_text = _extract_json_text(raw_output)
    try:
        parsed = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise RavenParseError(f"Invalid JSON returned by Raven: {exc}") from exc

    if "steps" not in parsed or not isinstance(parsed["steps"], list):
        raise RavenParseError("Raven response must contain a list field 'steps'")

    normalized_steps: list[RetrosynthesisStep] = []
    for index, step in enumerate(parsed["steps"], start=1):
        if not isinstance(step, dict):
            continue

        molecules_raw = step.get("molecules") or step.get("mols") or step.get("mol") or []
        molecules = [
            MoleculeNode(
                name=molecule.get("name", "unknown"),
                count=_to_positive_int(molecule.get("count", molecule.get("num", 1))),
                smiles=molecule.get("smiles"),
                score=molecule.get("score"),
                role=molecule.get("role"),
            )
            for molecule in molecules_raw
            if isinstance(molecule, dict)
        ]

        normalized_steps.append(
            RetrosynthesisStep(
                step=_to_positive_int(step.get("step", index), default=index),
                molecules=molecules,
                description=step.get("description"),
            )
        )

    parsed["steps"] = [step.model_dump() for step in normalized_steps]
    return parsed
