import type { NodeTypeSpec, ParamSpec, ParamValue } from "../types";

/** Agrupa os tipos por categoria (seções da paleta), ordenados pelo título. */
export function groupByCategory(types: NodeTypeSpec[]): [string, NodeTypeSpec[]][] {
  const groups = new Map<string, NodeTypeSpec[]>();
  for (const t of [...types].sort((a, b) => a.title.localeCompare(b.title, "pt-BR"))) {
    groups.set(t.category, [...(groups.get(t.category) ?? []), t]);
  }
  return [...groups.entries()];
}

/** Valores iniciais dos parâmetros (os "action" não guardam valor). */
export function defaultValues(spec: NodeTypeSpec): Record<string, ParamValue> {
  return Object.fromEntries(
    spec.params
      .filter((p) => p.kind !== "action" && p.default !== null)
      .map((p) => [p.name, p.default as ParamValue]),
  );
}

/** Parâmetros exibidos no card: um com `show_if` só aparece quando o parâmetro
 *  indicado tem o valor indicado (ex.: a máscara some quando a operação é Mediana). */
export function visibleParams(spec: NodeTypeSpec, values: Record<string, ParamValue>): ParamSpec[] {
  return spec.params.filter((p) => {
    if (!p.show_if) return true;
    const [name, expected] = p.show_if;
    const current = values[name] ?? spec.params.find((q) => q.name === name)?.default;
    return current === expected;
  });
}
