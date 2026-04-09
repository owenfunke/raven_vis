from app.models.schemas import RetrosynthesisRequest


def build_prompt(request: RetrosynthesisRequest) -> str:
    objective = request.objective or request.message
    molecule_hint = request.molecule or "not specified"
    return (
        "You are a chemistry planning assistant. "
        "Return only valid JSON and no markdown fences. "
        "Use this exact top-level schema: "
        '{"target_molecule":"string","steps":[{"step":1,"molecules":[{"name":"string","count":1,"smiles":"string","score":0.0,"role":"reactant"}],"description":"string"}]}. '
        "Rules: use key 'molecules' (not mol or mols), use key 'count' (not num), "
        "ensure step is a positive integer, and ensure count is a positive integer. "
        "Use molecule role from this set only: reactant, product, catalyst, byproduct, excess. "
        "Catalysts must be marked role='catalyst' and should be treated as catalytic amount (not consumed stoichiometrically). "
        "Do not list unreacted starting materials as products unless they are intentionally in excess; if so use role='excess'. "
        "For aspirin synthesis specifically, preferred ideal products are aspirin and acetic acid; sulfuric acid is catalytic. "
        "For aspirin routes, prefer this canonical 3-step layout when valid: "
        "Step 1 = reagents/catalyst charging, "
        "Step 2 = crude reaction output, "
        "Step 3 = isolated final target product after workup/purification. "
        "If the target is aspirin and max_steps >= 3 and chemistry is not trivial, prefer exactly these 3 steps. "
        "When max_steps is greater than 1, prefer the final step to represent workup/isolation where the main target product is emphasized and residual reagents are not shown as final products. "
        "Set 'count' as relative equivalents/stoichiometric amounts for each molecule in that step. "
        "Do not set all counts to 1 unless that is chemically justified. "
        "When exact stoichiometry is uncertain, provide a reasonable estimated ratio and note uncertainty in description. "
        "Maintain material balance across consecutive steps. "
        "If any molecules remain in excess after a step, preserve them in the next step with their remaining count. "
        "Do not silently drop leftover molecules between steps. "
        "Infer the target molecule from the user request and set it in 'target_molecule'. "
        "Do not include any non-JSON commentary. "
        f" User request: {request.message}."
        f" Objective: {objective}."
        f" Molecule hint: {molecule_hint}."
        f" Max steps: {request.max_steps}."
    )


def build_repair_prompt(
    user_message: str,
    objective: str | None,
    molecule_hint: str | None,
    max_steps: int,
    current_json: str,
    issues: list[str],
) -> str:
    objective_text = objective or user_message
    hint_text = molecule_hint or "not specified"
    issue_text = "; ".join(issues) if issues else "General quality improvement"

    return (
        "You are repairing a chemistry retrosynthesis JSON to improve quality and consistency. "
        "Return only valid JSON and no markdown fences. "
        "Use this exact top-level schema: "
        '{"target_molecule":"string","steps":[{"step":1,"molecules":[{"name":"string","count":1,"smiles":"string","score":0.0,"role":"reactant"}],"description":"string"}]}. '
        "Keep chemistry plausible and internally consistent. "
        "Ensure each step has a meaningful description and each molecule has a role. "
        "For multi-step requests, include at least two useful steps unless chemically trivial. "
        "Role set is strictly: reactant, product, catalyst, byproduct, excess. "
        "Catalysts must be role='catalyst' and treated as catalytic amount. "
        "If leftover reagent is shown, use role='excess'. "
        "If max_steps > 1, final step should emphasize isolation/workup of target product. "
        "For aspirin routes, prefer canonical 3-step sequencing when valid: "
        "Step 1 = reagents/catalyst, "
        "Step 2 = crude reaction output, "
        "Step 3 = isolated final product. "
        f" User request: {user_message}."
        f" Objective: {objective_text}."
        f" Molecule hint: {hint_text}."
        f" Max steps: {max_steps}."
        f" Issues to fix: {issue_text}."
        f" Current JSON to repair: {current_json}"
    )
