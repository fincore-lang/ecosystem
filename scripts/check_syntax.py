"""Parse the independent S0 design examples with Lark 1.2.2."""
from pathlib import Path
import re
from lark import Lark, UnexpectedInput

root = Path(__file__).resolve().parents[1] / "specifications/fincore"
parser = Lark((root / "GRAMMAR.ebnf").read_text(), parser="lalr",
              lexer="basic", keep_all_tokens=True, maybe_placeholders=False)
blocks = re.findall(r"^```fincore\n(.*?)^```$", (root / "EXAMPLES.md").read_text(), re.M | re.S)
if len(blocks) != 10:
    raise ValueError("Expected ten standalone examples")
for block in blocks:
    tree = parser.parse(block)
    reformatted = "// S0\n" + " ".join(block.split())
    if parser.parse(reformatted) != tree:
        raise ValueError(f"Whitespace changed the tree: {block}")

parser.parse("module probe fn sign(x: i32, y: i32) -> bool { x < -y }")
bad = [
    "fn f() -> u8 { let n = 1 n }",
    "fn f() -> u8 { let n = 1; }",
    "fn f() -> bool { 1 < 2 < 3 }",
    "fn f() -> u8 { if true { 1 } }",
    "fn f() -> u8 { x = 1; x }",
    "fn f() -> u8 { let if = 1; if }",
    "fn f() -> u8 { x[T, N](y) }",
    "fn f() -> u8 { 1 } trailing",
    "fn f() -> bool { x<-y }",
    "datalog D { input A(T); derive B(T); B(x) <- ; }",
    "type Index[N: usize] = usize where self <",
]
for fragment in bad:
    try:
        parser.parse("module probe " + fragment)
    except UnexpectedInput:
        continue
    raise ValueError(f"Accepted invalid syntax: {fragment}")

tree = parser.parse("module probe fn f() -> bool { 1 + 2 * 3 <= 7 && true || false }")
for outer, inner in [("disjunction", "conjunction"), ("conjunction", "comparison"),
                     ("comparison", "sum"), ("sum", "product")]:
    node, = tree.find_data(outer)
    if node.children[0 if outer != "sum" else 2].data != inner:
        raise ValueError(f"Expected {inner} inside {outer}")
print(f"S0: {len(blocks)} modules parsed, {len(bad)} invalid inputs rejected, precedence OK")
