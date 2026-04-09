export type RetrosynthesisRequest = {
  message: string;
  max_steps: number;
  molecule?: string;
  objective?: string;
};

export type MoleculeNode = {
  name: string;
  count: number;
  smiles?: string;
  score?: number;
  role?: "reactant" | "product" | "catalyst" | "byproduct" | "excess";
};

export type RetrosynthesisStep = {
  step: number;
  molecules: MoleculeNode[];
  description?: string;
};

export type RetrosynthesisResponse = {
  molecule: string;
  steps: RetrosynthesisStep[];
  raw: Record<string, unknown>;
  source: string;
};
