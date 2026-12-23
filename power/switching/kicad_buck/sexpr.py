"""KiCad's s-expressions as nested lists: parse, dump, and the nodes used everywhere."""
import re
from collections.abc import Sequence
from typing import TypeAlias, Union

Node: TypeAlias = Union[str, float, Sequence["Node"]]
Point: TypeAlias = tuple[float, float]

HIDE: Node = ["hide", "yes"]


class Q(str):
    """A string that is written quoted."""


def _unescape(quoted: str) -> Q:
    return Q(re.sub(r"\\(.)", lambda m: "\n" if m[1] == "n" else m[1], quoted[1:-1]))


def parse(text: str) -> list[Node]:
    """One s-expression -> nested lists of str, Q and float."""
    stack: list[list[Node]] = [[]]
    for quoted, paren, atom in re.findall(r'("(?:\\.|[^"\\])*")|([()])|([^\s()"]+)', text):
        if paren == "(":
            stack.append([])
        elif paren:
            done = stack.pop()
            stack[-1].append(done)
        elif quoted:
            stack[-1].append(_unescape(quoted))
        else:
            try:
                stack[-1].append(float(atom))
            except ValueError:
                stack[-1].append(atom)
    tree = stack[0][0]
    assert isinstance(tree, list)
    return tree


def dump(node: Node, depth: int = 0) -> str:
    if isinstance(node, Q):
        return '"' + node.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(node, str):
        return node
    if isinstance(node, (int, float)):
        return f"{node:.4f}".rstrip("0").rstrip(".")
    if not any(isinstance(c, list) for c in node):
        return "(" + " ".join(dump(c) for c in node) + ")"
    pad = "\t" * (depth + 1)
    out = "(" + dump(node[0])
    for c in node[1:]:
        out += f"\n{pad}{dump(c, depth + 1)}" if isinstance(c, list) else " " + dump(c)
    return out + "\n" + "\t" * depth + ")"


def effects(size: float = 1.27, *justify: str) -> Node:
    font: Node = ["font", ["size", size, size]]
    return ["effects", font, ["justify", *justify]] if justify else ["effects", font]


def prop(key: str, value: str, at: Sequence[float], hidden: bool, size: float = 1.27,
         *justify: str) -> Node:
    """A symbol's field, in the order KiCad writes one placed on a sheet."""
    hide = [HIDE] if hidden else []
    return ["property", Q(key), Q(value), ["at", *at], *hide, ["show_name", "no"],
            ["do_not_autoplace", "no"], effects(size, *justify)]
