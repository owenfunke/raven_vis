import json

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.models.schemas import HealthResponse, RetrosynthesisRequest, RetrosynthesisResponse
from app.services.openai_runner import OpenAiExecutionError, OpenAiRunner
from app.services.prompt_builder import build_prompt, build_repair_prompt
from app.services.raven_parser import RavenParseError, parse_raven_output
from app.services.ssh_runner import RavenSshRunner, SshExecutionError

settings = get_settings()
app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

ssh_runner = RavenSshRunner(settings=settings) if settings.llm_provider == "raven" else None
openai_runner = OpenAiRunner(settings=settings) if settings.llm_provider == "openai" else None


def _normalize_name(value: str) -> str:
    return " ".join(value.strip().lower().split())


def _step_signature(step: dict) -> tuple[tuple[str, int, str, str], ...]:
    molecules = step.get("molecules") if isinstance(step, dict) else None
    if not isinstance(molecules, list):
        return tuple()

    signature: list[tuple[str, int, str, str]] = []
    for molecule in molecules:
        if not isinstance(molecule, dict):
            continue
        name = _normalize_name(str(molecule.get("name", "")))
        role = str(molecule.get("role") or "")
        smiles = str(molecule.get("smiles") or "")
        count_raw = molecule.get("count", 1)
        try:
            count = int(count_raw)
        except (TypeError, ValueError):
            count = 1
        signature.append((name, max(1, count), role, smiles))

    return tuple(sorted(signature))


def prune_redundant_terminal_step(parsed: dict) -> dict:
    steps = parsed.get("steps") if isinstance(parsed, dict) else None
    if not isinstance(steps, list) or len(steps) < 2:
        return parsed

    previous = steps[-2]
    final = steps[-1]
    if not isinstance(previous, dict) or not isinstance(final, dict):
        return parsed

    previous_signature = _step_signature(previous)
    final_signature = _step_signature(final)
    if not previous_signature or not final_signature:
        return parsed

    # If the terminal step has the same molecules/roles/counts as the previous step,
    # it is usually a duplicate "final" step and can be removed safely.
    if previous_signature == final_signature:
        parsed["steps"] = steps[:-1]

    return parsed


def assess_response_quality(parsed: dict, requested_max_steps: int) -> list[str]:
    issues: list[str] = []
    steps = parsed.get("steps") if isinstance(parsed, dict) else None

    if not isinstance(steps, list) or len(steps) == 0:
        return ["No steps were returned."]

    # For multi-step requests, require at least two steps unless user asked for one.
    if requested_max_steps > 1 and len(steps) < 2:
        issues.append("Too few steps for a multi-step request.")

    for step_index, step in enumerate(steps, start=1):
        if not isinstance(step, dict):
            issues.append(f"Step {step_index} is not an object.")
            continue

        description = str(step.get("description", "")).strip()
        if len(description) < 20:
            issues.append(f"Step {step_index} description is too short.")

        molecules = step.get("molecules")
        if not isinstance(molecules, list) or len(molecules) == 0:
            issues.append(f"Step {step_index} has no molecules.")
            continue

        missing_roles = 0
        for molecule in molecules:
            if not isinstance(molecule, dict):
                continue
            role = molecule.get("role")
            if not role:
                missing_roles += 1

        if missing_roles > 0:
            issues.append(f"Step {step_index} has molecules without roles.")

    return issues


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", app=settings.app_name)


@app.post("/api/retrosynthesis", response_model=RetrosynthesisResponse)
def retrosynthesis(request: RetrosynthesisRequest) -> RetrosynthesisResponse:
    prompt = build_prompt(request)
    requested_molecule = request.molecule or "target compound"
    raw_output: str
    source: str

    if settings.llm_provider == "openai":
        if openai_runner is None:
            raise HTTPException(status_code=500, detail="OpenAI runner not initialized")
        try:
            execution = openai_runner.run(prompt=prompt)
        except OpenAiExecutionError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        raw_output = execution.content
        source = f"openai-{settings.openai_model}"
    else:
        if ssh_runner is None:
            raise HTTPException(status_code=500, detail="Raven SSH runner not initialized")
        try:
            execution = ssh_runner.run(
                molecule=requested_molecule,
                max_steps=request.max_steps,
                prompt=prompt,
            )
        except SshExecutionError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        raw_output = execution.stdout
        source = "ssh-raven-runner"

    try:
        parsed = parse_raven_output(raw_output)
    except RavenParseError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    parsed = prune_redundant_terminal_step(parsed)

    # One repair pass for low-quality OpenAI outputs to improve consistency.
    if settings.llm_provider == "openai" and openai_runner is not None:
        initial_issues = assess_response_quality(parsed, request.max_steps)
        if initial_issues:
            repair_prompt = build_repair_prompt(
                user_message=request.message,
                objective=request.objective,
                molecule_hint=request.molecule,
                max_steps=request.max_steps,
                current_json=json.dumps(parsed, ensure_ascii=True),
                issues=initial_issues,
            )
            try:
                repaired_execution = openai_runner.run(prompt=repair_prompt)
                repaired_parsed = parse_raven_output(repaired_execution.content)
                repaired_parsed = prune_redundant_terminal_step(repaired_parsed)
                repaired_issues = assess_response_quality(repaired_parsed, request.max_steps)
                if len(repaired_issues) < len(initial_issues):
                    parsed = repaired_parsed
                    raw_output = repaired_execution.content
                    source = f"{source}-refined"
            except (OpenAiExecutionError, RavenParseError):
                # Keep the initial parsed output if repair fails.
                pass

    response_molecule = str(parsed.get("target_molecule") or request.molecule or "target compound")

    return RetrosynthesisResponse(
        molecule=response_molecule,
        steps=parsed["steps"],
        raw=parsed,
        source=source,
    )
