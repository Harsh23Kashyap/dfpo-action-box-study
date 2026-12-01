// Loads public/data.json and public/cases.json, which build/project_data.py writes from validated results only.
export interface Arm {
  id: string;
  method: "dfPO" | "S-TRPO";
  variant: string;
  label: string;
  boxed: boolean;
  seeds: number[];
  offset: number;
  variant_index: number;
}

export interface StudyData {
  schema: number;
  package_version: string;
  data_sha256: string;
  claims: { id: string; text: string; display_values: string[] }[];
  arms: Arm[];
  cohort_seeds: number[];
  states_per_seed: number;
  steps: number;
  action_entries: number;
  cases_file: string;
  cases_sha256: string;
  sources: Record<string, string>;
  run: string;
  example: { seed: number; index: number; state: number; paths: Record<string, number[][]>; peaks: number[] };
}

export interface Cases {
  schema: number;
  scale: number;
  peak_scale: number;
  init: number[];
  term: number[][];
  peak: number[][];
  outside: number[][];
}

async function getJson(name: string): Promise<unknown> {
  const res = await fetch(new URL(name, document.baseURI), { cache: "no-store" });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function loadData(): Promise<{ data: StudyData; cases: Cases }> {
  const [d, c] = await Promise.all([getJson("data.json"), getJson("cases.json")]);
  const data = d as StudyData;
  const cases = c as Cases;
  if (data.schema !== 1 || !Array.isArray(data.claims) || !Array.isArray(data.arms) || !data.example) throw new Error("unexpected data shape");
  const n = data.cohort_seeds.length * data.states_per_seed;
  if (cases.schema !== 1 || cases.term?.length !== n || cases.init?.length !== n) throw new Error("unexpected cases shape");
  return { data, cases };
}
