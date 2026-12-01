"""Read the gauntlet owner profile (a Markdown file with a ```yaml block) without third-party packages.

Uses PyYAML when it is installed; otherwise a small parser that covers what profiles use: nested maps by
indentation, `- item` lists, inline [a, b] lists, inline {a: b} maps, quoted strings and # comments.
"""
import re
from pathlib import Path


def _strip_comment(line):
    out, q = [], None
    for i, c in enumerate(line):
        if q:
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == "#" and (i == 0 or line[i - 1] in " \t"):
            break
        out.append(c)
    return "".join(out).rstrip()


def _split_top(s, sep=","):
    parts, depth, q, cur = [], 0, None, []
    for c in s:
        if q:
            cur.append(c)
            if c == q:
                q = None
            continue
        if c in "\"'":
            q = c
        elif c in "[{":
            depth += 1
        elif c in "]}":
            depth -= 1
        elif c == sep and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
            continue
        cur.append(c)
    if "".join(cur).strip():
        parts.append("".join(cur).strip())
    return parts


def _scalar(v):
    v = v.strip()
    if not v:
        return None
    if v[0] in "\"'" and v[-1] == v[0]:
        return v[1:-1]
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in _split_top(v[1:-1])]
    if v.startswith("{") and v.endswith("}"):
        out = {}
        for part in _split_top(v[1:-1]):
            k, _, val = part.partition(":")
            out[k.strip().strip("\"'")] = _scalar(val)
        return out
    low = v.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~"):
        return None
    try:
        return int(v) if re.fullmatch(r"-?\d+", v) else float(v) if re.fullmatch(r"-?\d+\.\d+", v) else v
    except ValueError:
        return v


def load(path):
    """Return the profile's YAML block as a dict ({} when the file or block is missing)."""
    p = Path(str(path)).expanduser()
    if not p.exists():
        return {}
    raw = p.read_text(encoding="utf-8", errors="replace")
    blocks = re.findall(r"```ya?ml\s*\n(.*?)```", raw, re.S)
    text = "\n".join(blocks) if blocks else raw
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(text)
        return data if isinstance(data, dict) else {}
    except Exception:
        return _fallback(text)


def _fallback(text):
    """Indentation parser for the subset profiles use."""
    root = {}
    stack = [(-1, root)]
    lines = text.splitlines()
    for i, raw in enumerate(lines):
        line = _strip_comment(raw)
        if not line.strip():
            continue
        ind = len(line) - len(line.lstrip())
        t = line.strip()
        while len(stack) > 1 and ind <= stack[-1][0]:
            stack.pop()
        container = stack[-1][1]
        if t.startswith("- "):
            if not isinstance(container, list):
                continue
            item = t[2:]
            if re.match(r"^[\w\-]+:(\s|$)", item):
                k, _, v = item.partition(":")
                d = {k.strip(): _scalar(v)}
                container.append(d)
                stack.append((ind, d))
            else:
                container.append(_scalar(item))
            continue
        if not isinstance(container, dict):
            continue
        key, sep, val = t.partition(":")
        if not sep:
            continue
        key = key.strip().strip("\"'")
        if val.strip():
            container[key] = _scalar(val)
            continue
        # empty value: a nested map or list follows; peek at the next meaningful line
        child = {}
        for nxt in lines[i + 1:]:
            n = _strip_comment(nxt)
            if n.strip():
                child = [] if n.strip().startswith("- ") else {}
                break
        container[key] = child
        stack.append((ind, child))
    return root


def get(data, dotted, default=None):
    cur = data
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur
