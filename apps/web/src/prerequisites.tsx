import { useQuery } from "@tanstack/react-query";
import { ReactFlow, Background, type Edge, type Node } from "@xyflow/react";
import { api } from "./session";
import "@xyflow/react/dist/style.css";

type Graph = {
  root: string;
  adjacency: Record<string, string[]>;
  components: string[][];
};
export default function Prerequisites({
  id,
  names,
}: {
  id: string;
  names: Map<string, string>;
}) {
  const graph = useQuery({
    queryKey: ["graph", id],
    queryFn: () =>
      api
        .get<Graph>(`/curriculum/skills/${id}/prerequisites`)
        .then(({ data }) => data),
  });
  const data = graph.data;
  if (!data)
    return graph.isError ? (
      <p role="alert">Le graphe est indisponible.</p>
    ) : (
      <p role="status">Chargement du graphe…</p>
    );
  const nodes: Node[] = [];
  const edges: Edge[] = [];
  data.components.forEach((group, column) =>
    group.forEach((node, row) => {
      nodes.push({
        id: node,
        position: { x: column * 220, y: row * 100 },
        data: { label: names.get(node) ?? "Compétence" },
        style: { width: 180, borderColor: node === id ? "#39695b" : "#82948c" },
      });
      for (const target of data.adjacency[node] ?? []) {
        edges.push({ id: `${node}-${target}`, source: node, target });
      }
    }),
  );
  return (
    <>
      <div className="graph" aria-label="Graphe des prérequis">
        <ReactFlow nodes={nodes} edges={edges} fitView nodesDraggable={false}>
          <Background />
        </ReactFlow>
      </div>
      {nodes.length === 1 && edges.length === 0 && (
        <p>Aucun prérequis renseigné.</p>
      )}
      <ul>
        {Object.entries(data.adjacency)
          .filter(([, targets]) => targets.length > 0)
          .map(([studentSkill, targets]) => (
            <li key={studentSkill}>
              {names.get(studentSkill) ?? "Compétence"} →{" "}
              {targets
                .map((target) => names.get(target) ?? "Compétence")
                .join(", ")}
            </li>
          ))}
      </ul>
    </>
  );
}
