"""Cycle-aware prerequisite graph using iterative Kosaraju traversal."""


def prerequisite_graph(edges, root):
    direct = {}
    for source, target in edges:
        direct.setdefault(source, set()).add(target)
    seen, order = set(), []
    stack = [(root, False)]
    while stack:
        node, exiting = stack.pop()
        if exiting:
            order.append(node)
        elif node not in seen:
            seen.add(node)
            stack.append((node, True))
            stack.extend((target, False) for target in sorted(direct.get(node, ()), reverse=True))
    reverse = {node: set() for node in seen}
    adjacency = {node: sorted(direct.get(node, ())) for node in sorted(seen)}
    for source, targets in adjacency.items():
        for target in targets:
            reverse[target].add(source)
    components, assigned = [], set()
    for node in reversed(order):
        if node in assigned:
            continue
        component, pending = [], [node]
        while pending:
            member = pending.pop()
            if member not in assigned:
                assigned.add(member)
                component.append(member)
                pending.extend(reverse[member] - assigned)
        components.append(sorted(component))
    return {"root": root, "adjacency": adjacency, "components": sorted(components)}


def advanced_unlocked(graph, mastery):
    group = next(set(group) for group in graph["components"] if graph["root"] in group)
    return all(mastery.get(node, 0) >= 0.6 for node in graph["adjacency"] if node not in group)
