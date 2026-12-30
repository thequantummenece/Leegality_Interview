"""Shortest-path search over the network graph."""

import heapq
import math


def shortest_path(edges, source, destination):
    """Find the lowest-latency route from source to destination using Dijkstra.
    edges: (start, end, latency) tuples. Returns (total, path), or None if unreachable."""

    
    graph = {}
    for start, end, latency in edges:
        graph.setdefault(start, []).append((end, latency))

    best = {source: 0.0}
    came_from = {}
    heap = [(0.0, source)]

    while heap:
        distance, node = heapq.heappop(heap)
        if node == destination:
            break
        if distance > best[node]:
            continue
        for neighbour, latency in graph.get(node, []):
            new_distance = distance + latency
            if new_distance < best.get(neighbour, math.inf):
                best[neighbour] = new_distance
                came_from[neighbour] = node
                heapq.heappush(heap, (new_distance, neighbour))

    if destination not in best:
        return None

    path = [destination]
    while path[-1] != source:
        path.append(came_from[path[-1]])
    path.reverse()
    return best[destination], path