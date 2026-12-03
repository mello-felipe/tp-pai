// Formato JSON do backend (pse/api/schemas.py).

export type ParamKind =
  | "int"
  | "float"
  | "choice"
  | "bool"
  | "text"
  | "dir"
  | "file_open"
  | "file_save"
  | "kernel"
  | "action";

export type Kernel = number[][];

export type ParamValue = number | string | boolean | Kernel;

export interface ParamSpec {
  name: string;
  label: string;
  kind: ParamKind;
  default: ParamValue | null;
  min: number | null;
  max: number | null;
  choices: string[];
  hint: string;
  /** [parâmetro, valor]: o widget só aparece quando o parâmetro (um "choice") tem esse valor. */
  show_if: [string, string] | null;
}

export interface NodeTypeSpec {
  key: string;
  title: string;
  category: string;
  description: string;
  inputs: string[];
  outputs: string[];
  params: ParamSpec[];
  preview: string | null;
}

export interface ImageMeta {
  version: number;
  width: number;
  height: number;
  channels: number;
}

export interface NodeResult {
  error: string | null;
  status: string;
  outputs: Record<string, ImageMeta | null>;
  preview: ImageMeta | null;
  stale: boolean; // resultado não vale mais (parâmetro/ligação mudou ou nó a montante desatualizado)
  ran: boolean; // já executou ao menos uma vez
}

export interface LinkPayload {
  src: string;
  src_port: string;
  dst: string;
  dst_port: string;
}

export interface RejectedLink extends LinkPayload {
  error: string;
}

export interface WorkflowPayload {
  nodes: { id: string; type: string; values: Record<string, ParamValue> }[];
  links: LinkPayload[];
}

export interface WorkflowResult {
  nodes: Record<string, NodeResult>;
  rejected_links: RejectedLink[];
  revision: number; // cresce a cada resposta; respostas mais antigas são ignoradas
}

export interface UploadResult {
  path: string;
  name: string;
  width: number;
  height: number;
}
