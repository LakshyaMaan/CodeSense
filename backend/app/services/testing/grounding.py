import ast
import doctest
import textwrap
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class TargetContractInfo:
    kind: str  # "function" | "class" | "method"
    name: str
    signature: str
    line_start: int
    docstring: Optional[str] = None
    has_type_hints: bool = False
    doctest_examples: List[str] = field(default_factory=list)
    explicit_raises: List[str] = field(default_factory=list)
    existing_asserts: List[str] = field(default_factory=list)


@dataclass
class ExtractedGroundingContext:
    syntax_valid: bool
    syntax_error: Optional[str]
    module_docstring: Optional[str]
    targets: List[TargetContractInfo]
    module_asserts: List[str]
    user_constraints: Optional[str]
    has_any_docstring: bool
    has_any_type_hints: bool
    has_any_examples_or_asserts: bool
    has_user_constraints: bool
    formatted_summary: str


def _format_function_signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[str, bool]:
    args_parts: List[str] = []
    has_hints = node.returns is not None

    posonly = getattr(node.args, "posonlyargs", [])
    regular = node.args.args
    all_pos = list(posonly) + list(regular)

    defaults_offset = len(all_pos) - len(node.args.defaults)
    for idx, arg in enumerate(all_pos):
        ann = f": {ast.unparse(arg.annotation)}" if arg.annotation else ""
        if arg.annotation:
            has_hints = True
        default = ""
        if idx >= defaults_offset:
            default = f" = {ast.unparse(node.args.defaults[idx - defaults_offset])}"
        args_parts.append(f"{arg.arg}{ann}{default}")
        if posonly and idx == len(posonly) - 1:
            args_parts.append("/")

    if node.args.vararg:
        v = node.args.vararg
        ann = f": {ast.unparse(v.annotation)}" if v.annotation else ""
        if v.annotation:
            has_hints = True
        args_parts.append(f"*{v.arg}{ann}")
    elif node.args.kwonlyargs:
        args_parts.append("*")

    for kwarg, kwdef in zip(node.args.kwonlyargs, node.args.kw_defaults):
        ann = f": {ast.unparse(kwarg.annotation)}" if kwarg.annotation else ""
        if kwarg.annotation:
            has_hints = True
        default = f" = {ast.unparse(kwdef)}" if kwdef is not None else ""
        args_parts.append(f"{kwarg.arg}{ann}{default}")

    if node.args.kwarg:
        k = node.args.kwarg
        ann = f": {ast.unparse(k.annotation)}" if k.annotation else ""
        if k.annotation:
            has_hints = True
        args_parts.append(f"**{k.arg}{ann}")

    ret = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    return f"{prefix} {node.name}({', '.join(args_parts)}){ret}", has_hints


def _extract_doctests(doc: Optional[str]) -> List[str]:
    if not doc:
        return []
    parser = doctest.DocTestParser()
    examples: List[str] = []
    try:
        for ex in parser.get_examples(doc):
            examples.append(f">>> {ex.source.strip()} => {ex.want.strip()}")
    except Exception:
        pass
    return examples


def extract_grounding_context(
    source_code: str, user_constraints: Optional[str] = None
) -> ExtractedGroundingContext:
    """Inspect submitted Python source via AST to extract authoritative grounding contracts."""
    user_constraints_clean = user_constraints.strip() if user_constraints and user_constraints.strip() else None
    try:
        tree = ast.parse(source_code)
    except SyntaxError as exc:
        return ExtractedGroundingContext(
            syntax_valid=False,
            syntax_error=f"SyntaxError at line {exc.lineno}: {exc.msg}",
            module_docstring=None,
            targets=[],
            module_asserts=[],
            user_constraints=user_constraints_clean,
            has_any_docstring=False,
            has_any_type_hints=False,
            has_any_examples_or_asserts=False,
            has_user_constraints=user_constraints_clean is not None,
            formatted_summary=f"Target source could not be parsed cleanly ({exc.msg}).",
        )

    module_doc = ast.get_docstring(tree)
    targets: List[TargetContractInfo] = []
    module_asserts: List[str] = []

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            sig, has_hints = _format_function_signature(node)
            doc = ast.get_docstring(node)
            raises = [
                ast.unparse(sub.exc)
                for sub in ast.walk(node)
                if isinstance(sub, ast.Raise) and sub.exc is not None
            ]
            asserts = [
                ast.unparse(sub)
                for sub in ast.walk(node)
                if isinstance(sub, ast.Assert)
            ]
            targets.append(
                TargetContractInfo(
                    kind="function",
                    name=node.name,
                    signature=sig,
                    line_start=node.lineno,
                    docstring=doc,
                    has_type_hints=has_hints,
                    doctest_examples=_extract_doctests(doc),
                    explicit_raises=raises,
                    existing_asserts=asserts,
                )
            )
        elif isinstance(node, ast.ClassDef):
            cls_doc = ast.get_docstring(node)
            targets.append(
                TargetContractInfo(
                    kind="class",
                    name=node.name,
                    signature=f"class {node.name}",
                    line_start=node.lineno,
                    docstring=cls_doc,
                    has_type_hints=False,
                    doctest_examples=_extract_doctests(cls_doc),
                )
            )
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    sig, has_hints = _format_function_signature(item)
                    mdoc = ast.get_docstring(item)
                    raises = [
                        ast.unparse(sub.exc)
                        for sub in ast.walk(item)
                        if isinstance(sub, ast.Raise) and sub.exc is not None
                    ]
                    asserts = [
                        ast.unparse(sub)
                        for sub in ast.walk(item)
                        if isinstance(sub, ast.Assert)
                    ]
                    targets.append(
                        TargetContractInfo(
                            kind="method",
                            name=f"{node.name}.{item.name}",
                            signature=sig,
                            line_start=item.lineno,
                            docstring=mdoc,
                            has_type_hints=has_hints,
                            doctest_examples=_extract_doctests(mdoc),
                            explicit_raises=raises,
                            existing_asserts=asserts,
                        )
                    )
        elif isinstance(node, ast.Assert):
            module_asserts.append(ast.unparse(node))

    has_any_docstring = bool(module_doc) or any(bool(t.docstring) for t in targets)
    has_any_type_hints = any(t.has_type_hints for t in targets)
    has_any_examples = bool(module_asserts) or bool(_extract_doctests(module_doc)) or any(
        bool(t.doctest_examples or t.existing_asserts) for t in targets
    )

    lines: List[str] = ["### Extracted Grounding Contracts (from Python AST)"]
    if module_doc:
        lines.append(f"- Module Docstring: {textwrap.shorten(module_doc, width=300, placeholder='...')}")
    else:
        lines.append("- Module Docstring: None")

    for t in targets:
        lines.append(f"- [{t.kind}] `{t.signature}` (line {t.line_start})")
        lines.append(f"  - Type Hints Present: {t.has_type_hints}")
        if t.docstring:
            lines.append(f"  - Docstring: {textwrap.shorten(t.docstring, width=320, placeholder='...')}")
        else:
            lines.append("  - Docstring: MISSING (undocumented contract)")
        if t.doctest_examples:
            lines.append(f"  - Doctest Examples: {t.doctest_examples}")
        if t.explicit_raises:
            lines.append(f"  - Explicit Raises: {t.explicit_raises}")
        if t.existing_asserts:
            lines.append(f"  - Existing Assertions: {t.existing_asserts}")

    if module_asserts:
        lines.append(f"- Module-level Assertions: {module_asserts}")
    if user_constraints_clean:
        lines.append(f"- User-Provided Behavioral Constraints: {user_constraints_clean}")
    else:
        lines.append("- User-Provided Constraints: None supplied")

    return ExtractedGroundingContext(
        syntax_valid=True,
        syntax_error=None,
        module_docstring=module_doc,
        targets=targets,
        module_asserts=module_asserts,
        user_constraints=user_constraints_clean,
        has_any_docstring=has_any_docstring,
        has_any_type_hints=has_any_type_hints,
        has_any_examples_or_asserts=has_any_examples,
        has_user_constraints=user_constraints_clean is not None,
        formatted_summary="\n".join(lines),
    )
