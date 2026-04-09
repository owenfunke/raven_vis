import type { RetrosynthesisStep } from "../types";
import AtomCluster from "./AtomCluster";

type ReactionFlowProps = {
  molecule: string;
  steps: RetrosynthesisStep[];
};

type MoleculeNode = RetrosynthesisStep["molecules"][number];
type MoleculeRole = NonNullable<MoleculeNode["role"]>;

const KNOWN_FORMULAS: Record<string, string> = {
  water: "H2O",
  hydrogen: "H2",
  oxygen: "O2",
  aspirin: "C9H8O4",
  "acetylsalicylic acid": "C9H8O4",
  "salicylic acid": "C7H6O3",
  "2-hydroxybenzoic acid": "C7H6O3",
  "acetic anhydride": "(CH3CO)2O",
  "acetic acid": "CH3COOH",
  "sulfuric acid": "H2SO4",
};

const INCLUDE_EXCESS_SECTION = false;

function normalizeCompoundName(value: string): string {
  return value.trim().toLowerCase().replace(/\s+/g, " ");
}

function isFormulaLike(value: string): boolean {
  return /^([A-Z][a-z]?\d*)+$/.test(value);
}

function formulaToLabels(formula: string): string[] {
  const matches = [...formula.matchAll(/([A-Z][a-z]?)(\d*)/g)];
  if (matches.length === 0) {
    return [];
  }

  const parsed = matches.map(([, atom, count]) => ({
    atom,
    count: Number.parseInt(count || "1", 10),
  }));
  const totalAtoms = parsed.reduce((sum, item) => sum + Math.max(1, item.count), 0);

  // Small molecules look better as explicit atoms (e.g., H2O -> H, H, O).
  if (totalAtoms <= 3) {
    const expanded: string[] = [];
    for (const item of parsed) {
      const repeat = Math.max(1, item.count);
      for (let index = 0; index < repeat; index += 1) {
        expanded.push(item.atom);
      }
    }
    return expanded.slice(0, 3);
  }

  // Large formulas are simplified to element types (e.g., C9H8O4 -> C, H, O).
  return parsed.map((item) => item.atom).slice(0, 3);
}

function moleculeToFormula(name: string, smiles?: string): string | null {
  const text = name.trim();
  const normalized = normalizeCompoundName(text);

  if (KNOWN_FORMULAS[normalized]) {
    return KNOWN_FORMULAS[normalized];
  }
  if (isFormulaLike(text)) {
    return text;
  }
  if (smiles && isFormulaLike(smiles)) {
    return smiles;
  }
  return null;
}

function parseFormula(formula: string): Record<string, number> {
  const parts = [...formula.matchAll(/([A-Z][a-z]?)(\d*)/g)];
  const counts: Record<string, number> = {};
  for (const [, atom, amount] of parts) {
    counts[atom] = (counts[atom] ?? 0) + Number.parseInt(amount || "1", 10);
  }
  return counts;
}

function atomsMatch(
  reactants: Array<Record<string, number>>,
  reactantCoefficients: number[],
  product: Record<string, number>,
  productCoefficient: number
): boolean {
  const atomSet = new Set<string>(Object.keys(product));
  reactants.forEach((item) => Object.keys(item).forEach((atom) => atomSet.add(atom)));

  for (const atom of atomSet) {
    const reactantTotal = reactants.reduce(
      (sum, item, index) => sum + (item[atom] ?? 0) * reactantCoefficients[index],
      0
    );
    const productTotal = (product[atom] ?? 0) * productCoefficient;
    if (reactantTotal !== productTotal) {
      return false;
    }
  }

  return true;
}

function inferBalancedCoefficients(
  reactantFormulas: string[],
  productFormula: string
): { reactants: number[]; product: number } | null {
  if (reactantFormulas.length === 0 || reactantFormulas.length > 4) {
    return null;
  }

  const reactantAtoms = reactantFormulas.map(parseFormula);
  const productAtoms = parseFormula(productFormula);
  const maxCoeff = 8;

  const coeffs = new Array(reactantFormulas.length).fill(1);

  function search(index: number): { reactants: number[]; product: number } | null {
    if (index === coeffs.length) {
      for (let productCoeff = 1; productCoeff <= maxCoeff; productCoeff += 1) {
        if (atomsMatch(reactantAtoms, coeffs, productAtoms, productCoeff)) {
          return { reactants: [...coeffs], product: productCoeff };
        }
      }
      return null;
    }

    for (let coeff = 1; coeff <= maxCoeff; coeff += 1) {
      coeffs[index] = coeff;
      const result = search(index + 1);
      if (result) {
        return result;
      }
    }
    return null;
  }

  return search(0);
}

function formatTerm(coefficient: number, formula: string): string {
  return `${coefficient === 1 ? "" : coefficient}${formula}`;
}


function buildBalancedEquation(molecule: string, step: RetrosynthesisStep | null): string | null {
  if (!step || step.molecules.length === 0) {
    return null;
  }

  const productFormula = moleculeToFormula(molecule);
  if (!productFormula) {
    return null;
  }

  const explicitReactants = step.molecules.filter((item) => item.role === "reactant");
  if (explicitReactants.length === 0) {
    return null;
  }
  const reactantSource = explicitReactants.length > 0 ? explicitReactants : step.molecules;

  const reactantFormulas = reactantSource
    .filter((item) => item.role !== "catalyst" && item.role !== "byproduct" && item.role !== "excess" && item.role !== "product")
    .map((item) => moleculeToFormula(item.name, item.smiles))
    .filter((value): value is string => Boolean(value));

  const balancableCount = reactantSource.filter(
    (item) => item.role !== "catalyst" && item.role !== "byproduct" && item.role !== "excess" && item.role !== "product"
  ).length;
  if (reactantFormulas.length !== balancableCount) {
    return null;
  }

  const balanced = inferBalancedCoefficients(reactantFormulas, productFormula);
  if (!balanced) {
    return null;
  }

  const lhs = reactantFormulas
    .map((formula, index) => formatTerm(balanced.reactants[index], formula))
    .join(" + ");
  const rhs = formatTerm(balanced.product, productFormula);
  return `${lhs} -> ${rhs}`;
}

function inferReactantCoefficients(
  molecule: string,
  step: RetrosynthesisStep | null
): number[] | null {
  if (!step || step.molecules.length === 0) {
    return null;
  }

  const productFormula = moleculeToFormula(molecule);
  if (!productFormula) {
    return null;
  }

  const explicitReactants = step.molecules.filter((item) => item.role === "reactant");
  if (explicitReactants.length === 0) {
    return null;
  }
  const reactantSource = explicitReactants.length > 0 ? explicitReactants : step.molecules;

  const balancable = reactantSource.filter(
    (item) => item.role !== "catalyst" && item.role !== "byproduct" && item.role !== "excess" && item.role !== "product"
  );

  const reactantFormulas = balancable
    .map((item) => moleculeToFormula(item.name, item.smiles))
    .filter((value): value is string => Boolean(value));

  if (reactantFormulas.length !== balancable.length) {
    return null;
  }

  const balanced = inferBalancedCoefficients(reactantFormulas, productFormula);
  if (!balanced) {
    return null;
  }

  // Project balanced coefficients back to full molecule list, catalysts/excess/products remain 1.
  const projected: number[] = [];
  let balIndex = 0;
  for (const item of step.molecules) {
    if (
      item.role === "catalyst" ||
      item.role === "byproduct" ||
      item.role === "excess" ||
      item.role === "product"
    ) {
      projected.push(1);
    } else {
      projected.push(balanced.reactants[balIndex] ?? 1);
      balIndex += 1;
    }
  }
  return projected;
}

function moleculeToLabels(name: string, smiles?: string): string[] {
  const text = name.trim();
  const normalized = normalizeCompoundName(text);

  if (KNOWN_FORMULAS[normalized]) {
    return formulaToLabels(KNOWN_FORMULAS[normalized]);
  }

  if (isFormulaLike(text)) {
    return formulaToLabels(text);
  }

  if (smiles && isFormulaLike(smiles)) {
    return formulaToLabels(smiles);
  }

  return [text.toUpperCase().slice(0, 2) || "X"];
}

function formatDisplayName(name: string): string {
  const text = name.trim();
  if (!text) {
    return text;
  }
  if (isFormulaLike(text)) {
    return text;
  }

  return text
    .toLowerCase()
    .split(/\s+/)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function roleHeading(role: MoleculeRole): string {
  if (role === "reactant") {
    return "Reactants";
  }
  if (role === "product") {
    return "Products";
  }
  if (role === "catalyst") {
    return "Catalyst";
  }
  if (role === "byproduct") {
    return "Byproducts";
  }
  return "Excess";
}

function roleTag(role: MoleculeNode["role"] | undefined): string | null {
  if (!role) {
    return null;
  }
  if (role === "catalyst") {
    return "cat.";
  }
  if (role === "byproduct") {
    return "byproduct";
  }
  if (role === "excess") {
    return "leftover excess";
  }
  return null;
}

function withRole(item: MoleculeNode, role: MoleculeRole): MoleculeNode {
  return { ...item, role };
}

function collectByRole(step: RetrosynthesisStep | null, role: MoleculeRole): MoleculeNode[] {
  if (!step) {
    return [];
  }
  return step.molecules.filter((item) => item.role === role);
}

function collectUniqueProducts(steps: RetrosynthesisStep[]): MoleculeNode[] {
  const map = new Map<string, MoleculeNode>();
  for (const step of steps) {
    for (const item of step.molecules) {
      if (item.role !== "product") {
        continue;
      }
      const key = normalizeCompoundName(item.name);
      const existing = map.get(key);
      if (!existing) {
        map.set(key, { ...item, role: "product" });
        continue;
      }
      map.set(key, {
        ...existing,
        count: Math.max(existing.count, item.count),
        smiles: existing.smiles ?? item.smiles,
        score: Math.max(existing.score ?? 0, item.score ?? 0) || existing.score || item.score,
      });
    }
  }
  return [...map.values()];
}

function isAspirinLikeTarget(molecule: string): boolean {
  const normalized = normalizeCompoundName(molecule);
  return normalized === "aspirin" || normalized === "acetylsalicylic acid" || normalized === "asa";
}

function buildPreferredWorkflowSteps(molecule: string, steps: RetrosynthesisStep[]): RetrosynthesisStep[] {
  if (!isAspirinLikeTarget(molecule)) {
    return steps;
  }

  const first = steps[0] ?? { step: 1, molecules: [], description: "" };
  const second = steps[1] ?? null;

  const step1Reactants = collectByRole(first, "reactant");
  const step1Catalysts = collectByRole(first, "catalyst");
  const fallbackReagents =
    step1Reactants.length === 0
      ? first.molecules.filter((item) => item.role !== "product" && item.role !== "byproduct")
      : [];

  const step1Molecules =
    step1Reactants.length > 0 || step1Catalysts.length > 0
      ? [...step1Reactants, ...step1Catalysts]
      : fallbackReagents.map((item) => withRole(item, item.role ?? "reactant"));

  const step2Products = collectByRole(first, "product");
  const step2Byproducts = collectByRole(first, "byproduct");
  const step2Excess = INCLUDE_EXCESS_SECTION ? collectByRole(first, "excess") : [];
  const step2Catalysts = collectByRole(first, "catalyst");
  const step2Fallback = second?.molecules ?? [];

  const step2Molecules =
    step2Products.length > 0 || step2Byproducts.length > 0
      ? [...step2Products, ...step2Byproducts, ...step2Excess, ...step2Catalysts]
      : step2Fallback;

  const step3Products = collectUniqueProducts(steps);
  const step3Molecules =
    step3Products.length > 0
      ? step3Products
      : [
          {
            name: molecule,
            count: 1,
            role: "product" as const,
          },
        ];

  return [
    {
      step: 1,
      molecules: step1Molecules,
      description: first.description || "Reagents and catalyst setup.",
    },
    {
      step: 2,
      molecules: step2Molecules,
      description: "Crude reaction output (before purification).",
    },
    {
      step: 3,
      molecules: step3Molecules,
      description: "Isolated final product after workup/purification.",
    },
  ];
}

export default function ReactionFlow({ molecule, steps }: ReactionFlowProps) {
  const workflowSteps = buildPreferredWorkflowSteps(molecule, steps);
  const balancedEquation = buildBalancedEquation(molecule, workflowSteps[0] ?? null);
  const targetFormula = moleculeToFormula(molecule);
  const targetName = formatDisplayName(molecule);

  return (
    <section className="reaction-panel">
      <p className="label-muted">Target Product: {targetName}</p>
      {targetFormula ? <p className="target-formula">{targetFormula}</p> : null}
      <div className="panel-row centered">
        <AtomCluster labels={moleculeToLabels(molecule)} tone="primary" />
      </div>
      {balancedEquation ? <p className="equation-line">{balancedEquation}</p> : null}

      {workflowSteps.length > 0 ? (
        <div className="step-sequence" aria-label="Retrosynthesis sequence">
          {workflowSteps.map((current, index) => {
            const next = workflowSteps[index + 1];
            const hasConsecutiveNext = Boolean(next && next.step === current.step + 1);
            const balancedReactantCoefficients = index === 0 ? inferReactantCoefficients(molecule, current) : null;

            const roleGroups = {
              reactant: current.molecules.filter((item) => item.role === "reactant"),
              catalyst: current.molecules.filter((item) => item.role === "catalyst"),
              product: current.molecules.filter((item) => item.role === "product"),
              byproduct: current.molecules.filter((item) => item.role === "byproduct"),
              excess: current.molecules.filter((item) => item.role === "excess"),
            };

            const hasAnyRole = Object.values(roleGroups).some((items) => items.length > 0);
            const summaryItems = current.molecules.filter(
              (item) => INCLUDE_EXCESS_SECTION || item.role !== "excess"
            );

            const amountSummary = summaryItems
              .map((item) => {
                const formula = moleculeToFormula(item.name, item.smiles) ?? item.name;
                const globalIndex = current.molecules.indexOf(item);
                if (item.role === "catalyst") {
                  return `${formula} (cat.)`;
                }
                if (item.role === "excess") {
                  return `${formula} (excess leftover)`;
                }
                const amount =
                  item.role === "product" || item.role === "byproduct"
                    ? Math.max(1, item.count)
                    : item.role === "reactant"
                      ? Math.max(1, balancedReactantCoefficients?.[globalIndex] ?? item.count)
                      : Math.max(1, item.count);
                return `${formula} x${amount}`;
              })
              .join(", ");

            return (
              <div key={`${current.step}-${index}`} className="step-sequence-item">
                <div className="step-pill active">Step {current.step}</div>

                {current.molecules.length > 0 ? (
                  <>
                    {hasAnyRole
                      ? ([
                          { role: "reactant", items: roleGroups.reactant },
                          { role: "catalyst", items: roleGroups.catalyst },
                          { role: "product", items: roleGroups.product },
                          { role: "byproduct", items: roleGroups.byproduct },
                          { role: "excess", items: roleGroups.excess },
                        ] as Array<{ role: MoleculeRole; items: MoleculeNode[] }>)
                          .filter(
                            (group) =>
                              group.items.length > 0 &&
                              (INCLUDE_EXCESS_SECTION || group.role !== "excess")
                          )
                          .map((group) => (
                            <div key={`${current.step}-${group.role}`} className="role-group">
                              <p className="role-heading">{roleHeading(group.role)}</p>
                              <div className="panel-row split">
                                {group.items.flatMap((item, moleculeIndex) => {
                                  const labels = moleculeToLabels(item.name, item.smiles);
                                  const globalIndex = current.molecules.indexOf(item);
                                  const repeatCount =
                                    group.role === "reactant"
                                      ? Math.max(
                                          1,
                                          balancedReactantCoefficients?.[globalIndex] ?? item.count
                                        )
                                      : Math.max(1, item.count);

                                  return Array.from({ length: repeatCount }, (_, duplicateIndex) => (
                                    <div
                                      key={`${group.role}-${item.name}-${moleculeIndex}-${duplicateIndex}`}
                                      className="molecule-box"
                                    >
                                      <AtomCluster
                                        labels={labels}
                                        tone={item.name.toUpperCase().includes("O") ? "primary" : "neutral"}
                                      />
                                      <p className="molecule-name">{formatDisplayName(item.name)}</p>
                                      {roleTag(item.role) ? (
                                        <p className="molecule-role">{roleTag(item.role)}</p>
                                      ) : null}
                                    </div>
                                  ));
                                })}
                              </div>
                            </div>
                          ))
                      : (
                          <div className="panel-row split">
                            {current.molecules.map((item, moleculeIndex) => {
                              const labels = moleculeToLabels(item.name, item.smiles);
                              const repeatCount = Math.max(1, item.count);
                              return Array.from({ length: repeatCount }, (_, duplicateIndex) => (
                                <div
                                  key={`fallback-${item.name}-${moleculeIndex}-${duplicateIndex}`}
                                  className="molecule-box"
                                >
                                  <AtomCluster
                                    labels={labels}
                                    tone={item.name.toUpperCase().includes("O") ? "primary" : "neutral"}
                                  />
                                  <p className="molecule-name">{formatDisplayName(item.name)}</p>
                                  {roleTag(item.role) ? (
                                    <p className="molecule-role">{roleTag(item.role)}</p>
                                  ) : null}
                                </div>
                              ));
                            })}
                          </div>
                        )}
                  </>
                ) : (
                  <p className="step-empty">No molecules for this step</p>
                )}

                {amountSummary ? <p className="amounts-line">Amounts: {amountSummary}</p> : null}
                {index === workflowSteps.length - 1 ? (
                  <p className="step-note">Final step shown as isolated product after workup/purification.</p>
                ) : null}

                {index < steps.length - 1 ? (
                  hasConsecutiveNext ? (
                    <div className="step-link-arrow" aria-hidden="true">
                      ↓
                    </div>
                  ) : (
                    <div className="step-break" aria-hidden="true">
                      •
                    </div>
                  )
                ) : null}
              </div>
            );
          })}
        </div>
      ) : (
        <p className="label-muted">No step data yet</p>
      )}
    </section>
  );
}
