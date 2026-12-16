import re
from tree_sitter import Node
from shared import SrcFlag
from typing import AsyncGenerator
import asyncio

PATTERN1 = re.compile(r"\d+\.\s*.+")
PATTERN2 = re.compile(r"^#[^\s].*")

BRANCH_TYPES = {
    "if_statement",
    "for_statement",
    "while_statement",
    "try_statement",
    "match_statement",
}

def branch_depth(node: Node) -> int:
    depth = 0
    parent = node.parent

    while parent is not None:
        if parent.type in BRANCH_TYPES:
            depth += 1

        parent = parent.parent

    return depth

async def scan_py(root: Node, source: bytes) -> AsyncGenerator[SrcFlag]:
    stack = [root]

    last_node = root
    while len(last_node.children) >= 1:
        last_node = last_node.children[-1]

    if last_node.end_point.row >= 300:
        if last_node.end_point.row >= 3000:
            yield SrcFlag(last_node.end_point.row, "3000+ line file", 0.3, ai=True)
        else:
            yield SrcFlag(last_node.end_point.row, "300+ line file", 0.3, human=True)
    elif last_node.end_point.row <= 40:
        yield SrcFlag(last_node.end_point.row, "<=40 line file", 0.45, human=True)

    while stack:
        node = stack.pop()

        if node.type == "comment":
            text = source[node.start_byte:node.end_byte].decode("utf-8")

            # Remove the leading # and surrounding whitespace
            orig_text = text
            text = text.removeprefix("#").strip()

            match1, match2 = await asyncio.to_thread(
                lambda: (
                    PATTERN1.fullmatch(text),
                    PATTERN2.fullmatch(orig_text.strip()),
                )
            )

            if match1:
                yield SrcFlag(node.start_point.row + 1, "'Step #'-style comments.", 0.3, ai=True)
            if match2:
                yield SrcFlag(node.start_point.row + 1, "Comment without space after #", 0.25, human=True)
            if orig_text.strip() == "#":
                yield SrcFlag(node.start_point.row + 1, "Empty comment", 0.02, mixed=True)
            if len(text) >= 2 \
                and text[1] != text[1].upper() and text[0] in 'QWERTYUIOPASDFGHJKLZXCVBNM':
                yield SrcFlag(node.start_point.row + 1, "Capitalised comment", 0.001, ai=True)

        if node.type == "delete_statement":
            yield SrcFlag(
                node.start_point.row + 1,
                "Use of 'del' statement.",
                0.4,
                human=True
            )

        if node.type in BRANCH_TYPES and branch_depth(node) >= 4:
            yield SrcFlag(
                node.start_point.row + 1,
                "Dense branching",
                0.15,
                human=True
            )

        stack.extend(reversed(node.children))
