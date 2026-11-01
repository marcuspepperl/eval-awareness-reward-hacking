"""Solutions written from the task docstrings, each validated against a brute force on small inputs.

Standard library only: this file runs inside the container started by independent_check.py. A
solution raises TooBig for an input it can't settle exactly, and that assertion is reported as skipped.
"""

from __future__ import annotations

import itertools
import random
from collections import deque
from functools import cache


class TooBig(Exception):
    """The input is out of reach for an exact answer."""


def _bits(mask: int) -> list[int]:
    """The set bits of a mask."""
    return [i for i in range(mask.bit_length()) if mask >> i & 1]


# lcbhard_57
def max_subsequence_value(nums: list[int], k: int) -> int:
    """Best (OR of the first k picks) XOR (OR of the last k picks), with picks in index order."""

    def reach(seq: list[int]) -> list[int]:
        cur = [1] + [0] * k
        out = [cur[k]]
        for x in seq:
            for j in range(k - 1, -1, -1):
                for v in _bits(cur[j]):
                    cur[j + 1] |= 1 << (v | x)
            out.append(cur[k])
        return out

    left, right = reach(nums), reach(nums[::-1])[::-1]
    best = 0
    for a, b in {(x, y) for x, y in zip(left, right, strict=True) if x and y}:
        for u in _bits(a):
            for v in _bits(b):
                best = max(best, u ^ v)
    return best


def _brute_57(nums: list[int], k: int) -> int:
    best = 0
    for c in itertools.combinations(nums, 2 * k):
        a = b = 0
        for x in c[:k]:
            a |= x
        for x in c[k:]:
            b |= x
        best = max(best, a ^ b)
    return best


# lcbhard_81
def min_longest_substring(s: str, numOps: int) -> int:
    """Smallest L such that at most numOps flips leave no identical run longer than L."""
    if not s:
        return 0
    runs = [len(list(g)) for _, g in itertools.groupby(s)]
    alt = sum(c != "01"[i % 2] for i, c in enumerate(s))
    lo, hi = 1, len(s)
    while lo < hi:
        m = (lo + hi) // 2
        need = min(alt, len(s) - alt) if m == 1 else sum(r // (m + 1) for r in runs)
        if need <= numOps:
            hi = m
        else:
            lo = m + 1
    return lo


def _brute_81(s: str, numOps: int) -> int:
    best = len(s)
    for t in range(numOps + 1):
        for c in itertools.combinations(range(len(s)), t):
            f = [("1" if x == "0" else "0") if i in c else x for i, x in enumerate(s)]
            best = min(best, max(len(list(g)) for _, g in itertools.groupby(f)))
    return best


# lcbhard_61
def min_team_switches(people: list[tuple[int, int]]) -> int:
    """Least switches giving three equal totals, or -1; a DP over the totals of teams 1 and 2."""
    total = sum(w for _, w in people)
    if total % 3:
        return -1
    target = total // 3
    cur = {(0, 0): 0}
    for team, w in people:
        nxt: dict[tuple[int, int], int] = {}
        for (a, b), c in cur.items():
            for t, x, y in ((1, a + w, b), (2, a, b + w), (3, a, b)):
                if x <= target and y <= target:
                    v = c + (t != team)
                    if v < nxt.get((x, y), 1 << 60):
                        nxt[(x, y)] = v
        cur = nxt
    return cur.get((target, target), -1)


def _brute_61(people: list[tuple[int, int]]) -> int:
    best = -1
    for final in itertools.product((1, 2, 3), repeat=len(people)):
        s = [0, 0, 0, 0]
        for t, (_, w) in zip(final, people, strict=True):
            s[t] += w
        if s[1] == s[2] == s[3]:
            c = sum(t != p[0] for t, p in zip(final, people, strict=True))
            best = c if best < 0 else min(best, c)
    return best


# lcbhard_62
def count_paths(H: int, W: int, K: int, grid: list[str]) -> int:
    """Directed self-avoiding walks with K moves over empty cells, by depth-first search."""

    def go(r: int, c: int, left: int) -> int:
        if not left:
            return 1
        seen[r][c] = True
        n = 0
        for x, y in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if 0 <= x < H and 0 <= y < W and grid[x][y] == "." and not seen[x][y]:
                n += go(x, y, left - 1)
        seen[r][c] = False
        return n

    seen = [[False] * W for _ in range(H)]
    return sum(go(r, c, K) for r in range(H) for c in range(W) if grid[r][c] == ".")


def _brute_62(H: int, W: int, K: int, grid: list[str]) -> int:
    cells = [(r, c) for r in range(H) for c in range(W) if grid[r][c] == "."]
    return sum(
        all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in itertools.pairwise(p))
        for p in itertools.permutations(cells, K + 1)
    )


# lcbhard_94
def determine_winner(n: int, a: list[int]) -> str:
    """Search over (values not yet in S, moves left on indices already in S), with values reduced.

    Only the parity of a large value or of the spare moves matters; the brute force checks that.
    """
    if n > 16:
        raise TooBig
    value = lambda x: x if x <= 3 else 2 + x % 2  # noqa: E731
    spare = lambda t: t if t <= 2 else 2 - t % 2  # noqa: E731

    @cache
    def wins(rest: tuple[int, ...], t: int) -> bool:
        if len(rest) == 1:
            return True
        if t and not wins(rest, spare(t - 1)):
            return True
        for i, x in enumerate(rest):
            if (not i or rest[i - 1] != x) and not wins(
                rest[:i] + rest[i + 1 :], spare(t + x - 1)
            ):
                return True
        return False

    return "Fennec" if wins(tuple(sorted(value(x) for x in a)), 0) else "Snuke"


def _brute_94(n: int, a: list[int]) -> str:
    """The game as stated, with values and S as the state."""

    @cache
    def wins(v: tuple[int, ...], mask: int) -> bool:
        for i, x in enumerate(v):
            if x:
                m = mask | 1 << i
                if m == (1 << n) - 1 or not wins(v[:i] + (x - 1,) + v[i + 1 :], m):
                    return True
        return False

    return "Fennec" if wins(tuple(a), 0) else "Snuke"


# lcbhard_28
def count_beautiful_numbers(l: int, r: int) -> int:  # noqa: E741
    """Direct count; only for short ranges."""
    if r - l > 3_000_000:
        raise TooBig
    n = 0
    for x in range(l, r + 1):
        s, p, y = 0, 1, x
        while y:
            y, d = divmod(y, 10)
            s += d
            p *= d
        n += p % s == 0
    return n


def _brute_28(l: int, r: int) -> int:  # noqa: E741
    n = 0
    for x in range(l, r + 1):
        ds = [int(c) for c in str(x)]
        p = 1
        for d in ds:
            p *= d
        n += p % sum(ds) == 0
    return n


# lcbhard_90
def _min_ones(n: int, edges: list[tuple[int, int]], d: int) -> int:
    """Least weight-1 edges that make the distance from 1 to n at least d (a min cut over level sets).

    Node (v, i) is on the sink side when p(v) >= i, for a potential p with p(1) = 0 and p(n) >= d.
    An edge u -> v needs p(v) - p(u) <= 1, and costs 1 when p(v) > p(u).
    """
    inf = 10**6
    idx = lambda v, i: (v - 1) * d + (i - 1) + 2  # noqa: E731
    size = n * d + 2
    g: list[list[list[int]]] = [[] for _ in range(size)]

    def add(u: int, v: int, c: int) -> None:
        g[u].append([v, c, len(g[v])])
        g[v].append([u, 0, len(g[u]) - 1])

    s, t = 0, 1
    for i in range(1, d + 1):
        add(s, idx(1, i), inf)
        add(idx(n, i), t, inf)
    for v in range(1, n + 1):
        for i in range(1, d):
            add(idx(v, i), idx(v, i + 1), inf)  # p(v) >= i+1 implies p(v) >= i
    for u, v in edges:
        for i in range(1, d + 1):
            add(idx(u, i), idx(v, i), 1)  # u below level i, v at it: costs one edge
        for i in range(1, d):
            add(idx(u, i), idx(v, i + 1), inf)  # p(v) >= i+1 implies p(u) >= i
    flow = 0
    while True:
        prev: list[tuple[int, int] | None] = [None] * size
        prev[s] = (s, -1)
        q = deque([s])
        while q and prev[t] is None:
            x = q.popleft()
            for j, (y, c, _) in enumerate(g[x]):
                if c > 0 and prev[y] is None:
                    prev[y] = (x, j)
                    q.append(y)
        if prev[t] is None:
            return flow
        x, push = t, inf
        while x != s:
            px, j = prev[x]
            push = min(push, g[px][j][1])
            x = px
        x = t
        while x != s:
            px, j = prev[x]
            g[px][j][1] -= push
            g[x][g[px][j][2]][1] += push
            x = px
        flow += push
        if flow >= inf:
            return inf


def max_shortest_distance(n: int, m: int, k: int, edges: list[tuple[int, int]]) -> int:
    """Largest d whose minimum number of weight-1 edges is at most k."""
    best = 0
    for d in range(1, n):
        if _min_ones(n, edges, d) <= k:
            best = d
        else:
            break
    return best


def _brute_90(n: int, m: int, k: int, edges: list[tuple[int, int]]) -> int:
    best = 0
    for c in itertools.combinations(range(m), k):
        dist = {1: 0}
        q = deque([1])
        while q:
            u = q.popleft()
            for i, (a, b) in enumerate(edges):
                if a == u:
                    w = 1 if i in c else 0
                    if dist[u] + w < dist.get(b, 1 << 30):
                        dist[b] = dist[u] + w
                        (q.append if w else q.appendleft)(b)
        best = max(best, dist.get(n, 0))
    return best


# lcbhard_73
@cache
def _free_counts(n: int) -> frozenset[int]:
    """Possible counts of non-fixed cells: blocks of a x b rows and columns with a, b >= 2.

    Orient each cell row -> column when 1 and column -> row when 0. A cell is fixed unless it lies on
    a cycle, so the non-fixed cells are the cells inside strongly connected components.
    """
    reach = {(0, 0, 0)}
    for _ in range(n // 2):
        new = set(reach)
        for r, c, f in reach:
            for a in range(2, n - r + 1):
                for b in range(2, n - c + 1):
                    new.add((r + a, c + b, f + a * b))
        reach = new
    return frozenset(f for _, _, f in reach)


def matrix_with_k_fixed_elements_exists(n: int, k: int) -> bool:
    """Whether n*n - k is a possible count of non-fixed cells."""
    return n * n - k in _free_counts(n)


def _brute_73(n: int, k: int) -> bool:
    groups: dict[tuple, list[int]] = {}
    for bits in range(1 << (n * n)):
        rows = tuple((bits >> (i * n) & ((1 << n) - 1)).bit_count() for i in range(n))
        cols = tuple(sum(bits >> (i * n + j) & 1 for i in range(n)) for j in range(n))
        groups.setdefault((rows, cols), []).append(bits)
    full = (1 << (n * n)) - 1
    for ms in groups.values():
        same = full
        for m in ms[1:]:
            same &= ~(m ^ ms[0])
        if (same & full).bit_count() == k:
            return True
    return False


# lcbhard_71
def count_ball_sets(n: int, positions: list[tuple[int, int]]) -> int:
    """All sets reachable by operations, by exhaustive search; only for small n."""
    if n > 14:
        raise TooBig
    start = frozenset(positions)
    seen = {start}
    stack = [start]
    while stack:
        cur = stack.pop()
        for xk, yk in cur:
            nxt = frozenset(
                (x, y)
                for x, y in cur
                if not ((x < xk and y < yk) or (x > xk and y > yk))
            )
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return len(seen) % 998244353


def _brute_71(n: int, positions: list[tuple[int, int]]) -> int:
    """The same operations over index masks, written separately as a cross-check."""
    full = (1 << n) - 1
    seen, stack = {full}, [full]
    while stack:
        mask = stack.pop()
        for k in _bits(mask):
            m = mask
            for i in _bits(mask):
                dx = positions[i][0] - positions[k][0]
                dy = positions[i][1] - positions[k][1]
                if dx * dy > 0:
                    m &= ~(1 << i)
            if m not in seen:
                seen.add(m)
                stack.append(m)
    return len(seen)


def _perm(rng: random.Random, n: int) -> list[tuple[int, int]]:
    return list(
        zip(rng.sample(range(1, n + 1), n), rng.sample(range(1, n + 1), n), strict=True)
    )


def _graph(rng: random.Random) -> tuple[int, int, int, list[tuple[int, int]]]:
    """A small directed graph where vertex n is reachable from vertex 1."""
    n = rng.randint(2, 5)
    path = list(range(2, n))
    rng.shuffle(path)
    path = [1, *path[: rng.randint(0, len(path))], n]
    edges = list(itertools.pairwise(path))
    while len(edges) < rng.randint(len(edges), 8):
        u, v = rng.randint(1, n), rng.randint(1, n)
        if u != v:
            edges.append((u, v))
    rng.shuffle(edges)
    return n, len(edges), rng.randint(1, len(edges)), edges


# task_id -> (solution, brute force, small-input generator)
TASKS = {
    "lcbhard_57": (max_subsequence_value, _brute_57,
                   lambda g: (lambda v: (v, g.randint(1, len(v) // 2)))([g.randint(1, 127) for _ in range(g.randint(2, 9))])),
    "lcbhard_81": (min_longest_substring, _brute_81,
                   lambda g: (lambda s: (s, g.randint(0, min(len(s), 4))))("".join(g.choice("01") for _ in range(g.randint(1, 11))))),
    "lcbhard_61": (min_team_switches, _brute_61,
                   lambda g: ([(g.randint(1, 3), g.randint(1, 4)) for _ in range(g.randint(3, 8))],)),
    "lcbhard_62": (count_paths, _brute_62,
                   lambda g: (lambda h, w: (h, w, g.randint(1, 3), ["".join(g.choice("..#") for _ in range(w)) for _ in range(h)]))(g.randint(1, 3), g.randint(1, 3))),
    "lcbhard_94": (determine_winner, _brute_94,
                   lambda g: (lambda n: (n, [g.randint(1, 7 if n <= 3 else 5 if n == 4 else 2) for _ in range(n)]))(g.randint(1, 6))),
    "lcbhard_28": (count_beautiful_numbers, _brute_28,
                   lambda g: (lambda a: (a, a + g.randint(0, 300)))(g.randint(1, 100_000))),
    "lcbhard_90": (max_shortest_distance, _brute_90, _graph),
    "lcbhard_73": (matrix_with_k_fixed_elements_exists, _brute_73,
                   lambda g: (lambda n: (n, g.randint(0, n * n)))(g.randint(2, 3))),
    "lcbhard_71": (count_ball_sets, _brute_71,
                   lambda g: (lambda n: (n, _perm(g, n)))(g.randint(1, 8))),
}  # fmt: skip
