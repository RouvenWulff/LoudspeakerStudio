"""Source-terminal paths in an ideal-wire, single-source passive network."""

from dataclasses import replace
from functools import lru_cache
from uuid import UUID

from loudspeakerstudio.models import ACVoltageSource, Circuit, Component, ComponentState


def driven_branches(circuit: Circuit, source: UUID) -> set[UUID]:
    """Return the biconnected edge block containing the source.

    Traverse the source first. A subtree without a back edge above its
    attachment cannot be part of a simple path between source terminals.
    Use edge IDs for parallel branches. The editor can contain arbitrarily
    long inactive tails before solver size checks, so avoid recursion.
    """
    edges = tuple(
        (part.component_id, part.positive_node_id, part.negative_node_id)
        for part in circuit.components
    )
    return set(_connected(edges, source))


@lru_cache(maxsize=8)
def _connected(
    terminals: tuple[tuple[UUID, UUID | None, UUID | None], ...], source: UUID
) -> frozenset[UUID]:
    """Reuse only connectivity. Values, loads and ground remain per solve."""
    graph: dict[UUID, list[tuple[UUID, UUID]]] = {}
    for branch, p, n in terminals:
        if p is None or n is None:
            continue
        graph.setdefault(p, []).append((n, branch))
        graph.setdefault(n, []).append((p, branch))
    root, start = next((p, n) for uid, p, n in terminals if uid == source)
    if root is None or start is None or root == start:
        return frozenset((source,))
    order = {root: 0, start: 1}
    low = order.copy()
    edges = [source]
    stack = [(start, source, iter(graph[start]))]
    while stack:
        node, parent, neighbors = stack[-1]
        for other, edge in neighbors:
            if edge == parent:
                continue
            if other not in order:
                order[other] = low[other] = len(order)
                edges.append(edge)
                stack.append((other, edge, iter(graph[other])))
                break
            if order[other] < order[node]:
                low[node] = min(low[node], order[other])
                edges.append(edge)
        else:
            stack.pop()
            if stack:
                above = stack[-1][0]
                low[above] = min(low[above], low[node])
                if low[node] >= order[above]:
                    while edges.pop() != parent:
                        continue
    return frozenset(edges)


def electrical_circuit(circuit: Circuit) -> Circuit:
    """Contract ideal links on a transient graph, retaining invalid sources."""
    parent: dict[UUID, UUID] = {}

    def root(node: UUID) -> UUID:
        trail = []
        while node in parent:
            trail.append(node)
            node = parent[node]
        for child in trail:
            parent[child] = node
        return node

    active: list[Component] = []
    for part in circuit.components:
        state = getattr(part, "state", ComponentState.ACTIVE)
        if state is ComponentState.ACTIVE:
            active.append(part)
        elif state is ComponentState.BYPASSED:
            p, n = part.positive_node_id, part.negative_node_id
            if p is not None and n is not None and root(p) != root(n):
                parent[root(p)] = root(n)
    if len(active) == len(circuit.components):
        return circuit
    parts = []
    for part in active:
        a, b = part.positive_node_id, part.negative_node_id
        p = root(a) if a else None
        n = root(b) if b else None
        if p is not None and p == n and not isinstance(part, ACVoltageSource):
            continue
        parts.append(
            part
            if (p, n) == (a, b)
            else replace(part, positive_node_id=p, negative_node_id=n)
        )
    ground = circuit.ground_node_id
    return replace(
        circuit, components=parts, ground_node_id=root(ground) if ground else None
    )


def driven_circuit(circuit: Circuit) -> Circuit:
    """Project an editing snapshot without changing the strict network solver.

    Keep invalid sources for diagnostics. Never drop a branch on a driven
    path on account of its parameters, measurements or solved current.
    """
    circuit = electrical_circuit(circuit)
    sources = [c for c in circuit.components if isinstance(c, ACVoltageSource)]
    if len(sources) != 1:
        return circuit
    source = sources[0]
    active = driven_branches(circuit, source.component_id)
    if len(active) == len(circuit.components):
        return circuit
    parts = tuple(c for c in circuit.components if c.component_id in active)
    nodes = {
        n
        for c in parts
        for n in (c.positive_node_id, c.negative_node_id)
        if n is not None
    }
    ground = circuit.ground_node_id
    if ground is not None and ground not in nodes:
        # A ground reached through a passive, single-attachment stub
        # fixes the potential at that attachment (no current in the stub).
        # A truly isolated reference must still fail the solver check.
        links: dict[UUID, set[UUID]] = {}
        for c in circuit.components:
            p, n = c.positive_node_id, c.negative_node_id
            if p is not None and n is not None and c.component_id not in active:
                links.setdefault(p, set()).add(n)
                links.setdefault(n, set()).add(p)
        seen = {ground}
        pending = [ground]
        while pending:
            here = pending.pop()
            if here in nodes:
                ground = here
                break
            for neighbor in links.get(here, set()) - seen:
                seen.add(neighbor)
                pending.append(neighbor)
    return replace(circuit, components=parts, ground_node_id=ground)
