"""D-33 source boundary: inspect tracked production worktree bytes, not history.

Only individual known technical/data tokens are excepted; strings and comments
otherwise remain visible to this deliberately conservative lexical guard.
"""

from dataclasses import dataclass
from pathlib import PurePosixPath
from io import StringIO
import re
from pathlib import Path
import subprocess
import tokenize

import pytest

SOURCE_ROOTS = (
    "web/app/", "web/components/", "web/lib/", "web/islands/",
    "api/routers/", "api/models/", "api/analytics/", "api/data/",
)
SOURCE_EXTENSIONS = frozenset({".py", ".ts", ".tsx", ".js", ".jsx", ".svelte"})
PERP_LABEL_ALLOWED = (
    "web/app/perp/", "web/components/perp/", "web/lib/api/perp.ts",
    "web/lib/types/perp.ts", "web/islands/perp-pane.svelte",
    "web/lib/perp-chart.ts", "web/lib/perp-view-model.ts",
    "api/routers/perp.py", "api/models/perp.py",
    "api/analytics/perp/", "api/data/perp/",
)
# Owner-authorized configurable direction area, not the whole homepage.
DIRECTION_LABEL_ALLOWED = (
    "web/components/direction/DirectionWorkbench.tsx",
    "web/components/direction/DirectionDial.tsx",
)
LABEL_PATTERN = re.compile(
    r"\b(?:aggressive|delta(?:[ \t\r\n]+|-)neutral|passive|bullish|bearish)\b",
    re.IGNORECASE,
)
WHEEL_OPTION = re.compile(
    r'^[ \t]*[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*'
    r'\.addEventListener\([ \t]*(?:"wheel"|\'wheel\')[ \t]*,'
    r'[ \t]*[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*[ \t]*,'
    r'[ \t]*\{[ \t]*(?P<token>passive)[ \t]*:[ \t]*(?:true|false)'
    r'[ \t]*\}[ \t]*\)[ \t]*;',
    re.MULTILINE,
)
KNOWN_COMMENT = re.compile(
    r"^[ \t]*// Non-(?P<token>passive), so Ctrl/Cmd \+ wheel can stop "
    r"the browser's own page zoom; a(?=$|[ \t\r])",
    re.MULTILINE,
)
UUP_DATA = re.compile(
    r"""^[ \t]*["']UUP["'][ \t]*:[ \t]*(?P<quote>["'])"""
    r"Invesco DB US Dollar Index (?P<token>Bullish) Fund(?P=quote)",
    re.MULTILINE,
)


@dataclass(frozen=True)
class LabelHit:
    path: str
    line: int
    label: str


def _matches_scope(path: str, scopes: tuple[str, ...]) -> bool:
    return any(path.startswith(scope) if scope.endswith("/") else path == scope
               for scope in scopes)


def _is_production_source(path: str) -> bool:
    source = PurePosixPath(path)
    return (
        _matches_scope(path, SOURCE_ROOTS)
        and source.suffix in SOURCE_EXTENSIONS
        and not path.startswith("api/data/cache/")
        and not set(source.parts) & {"__tests__", "__fixtures__", "__pycache__"}
        and source.name != "conftest.py"
        and not re.search(r"\.(?:test|spec)\.[^/]+$", source.name)
    )


def _python_data_starts(text: str, matches: list[re.Match]) -> set[int]:
    """A dictionary entry is data, but the same line inside a literal is not."""
    lines = [0, *(match.end() for match in re.finditer("\n", text))]
    strings = []
    formatted = []
    literal_types = {tokenize.STRING, getattr(tokenize, "FSTRING_START", -1),
                     getattr(tokenize, "FSTRING_END", -1)}
    try:
        for token in tokenize.generate_tokens(StringIO(text).readline):
            if token.type not in literal_types:
                continue
            start = lines[token.start[0] - 1] + token.start[1]
            end = lines[token.end[0] - 1] + token.end[1]
            if token.type == tokenize.STRING:
                strings.append((start, end))
            elif token.type == getattr(tokenize, "FSTRING_START", -1):
                formatted.append(start)
            elif token.type == getattr(tokenize, "FSTRING_END", -1):
                strings.append((formatted.pop(), end))
    except (tokenize.TokenError, SyntaxError, IndexError):
        return set()
    return {match.start() for match in matches
            if not any(start < match.start() < end for start, end in strings)}


def _script_exception_starts(text: str, matches: list[re.Match]) -> set[int]:
    """Conservative lexical eligibility in the known component's opening script(s).

    Labels remain scanned everywhere. Only exemption eligibility is classified;
    nested template expressions stay ineligible, even when they contain code.
    Ambiguous regexp-like text containing literal/brace delimiters fails closed.
    """
    eligible = set()
    pos = 0
    while (script := re.match(r"\s*<script(?:\s[^>]*)?>(.*?)</script\s*>", text[pos:], re.DOTALL)) is not None:
        source = script.group(1)
        offset = pos + script.start(1)
        pos += script.end()
        eligible.update(_scan_script_source(source, offset, matches))
    return eligible


def _scan_script_source(source: str, offset: int, matches: list[re.Match]) -> set[int]:
    wanted = {match.start() - offset for match in matches}
    eligible = set()
    frames = [("code", 0)]
    parens = []
    previous = ""
    regexp_allowed = True
    regexp = re.compile(
        r"/(?![/*])(?:\\[^\r\n]|\[(?:\\[^\r\n]|[^\]\\\r\n])*\]|[^/\\[\r\n])+/[a-z]*"
    )
    i = 0
    while i < len(source):
        mode, depth = frames[-1]
        if i in wanted and frames == [("code", 0)]:
            eligible.add(i + offset)
        char = source[i]
        pair = source[i:i + 2]
        if mode in {"'", '"', "`"}:
            if char == "\\":
                i += 2
                continue
            if char == mode:
                frames.pop()
                regexp_allowed = False
            elif mode == "`" and pair == "${":
                frames.append(("code", 1))
                regexp_allowed = True
                i += 2
                continue
        elif mode == "//":
            if char == "\n":
                frames.pop()
        elif mode == "/*":
            if pair == "*/":
                frames.pop()
                i += 2
                continue
        elif pair in {"//", "/*"}:
            frames.append((pair, 0))
            i += 2
            continue
        elif char in {"'", '"', "`"}:
            frames.append((char, 0))
        elif char == "/" and regexp_allowed and (literal := regexp.match(source, i)):
            if any(delimiter in literal.group() for delimiter in "'\"`{}"):
                return set()
            i = literal.end()
            regexp_allowed = False
            continue
        elif char.isalpha() or char in "_$":
            word = re.match(r"[\w$]+", source[i:]).group()
            previous = word
            regexp_allowed = word in {
                "return", "throw", "yield", "await", "case", "void",
                "typeof", "delete", "new", "in", "of", "instanceof",
            }
            i += len(word)
            continue
        elif not char.isspace():
            if char == "(":
                parens.append(previous in {"if", "for", "while", "switch", "catch", "with"})
            if depth and char in "{}":
                depth += 1 if char == "{" else -1
                frames[-1] = (mode, depth)
                if depth == 0:
                    frames.pop()
            regexp_allowed = parens.pop() if char == ")" and parens else char not in ")]"
            if char.isdigit() or char == "." or pair in {"++", "--"}:
                regexp_allowed = False
            previous = char
        i += 1
    return eligible


def scan_source(path: str, text: str) -> list[LabelHit]:
    """Return forbidden tokens without hiding surrounding strings or comments."""
    if not _is_production_source(path) or _matches_scope(
        path, PERP_LABEL_ALLOWED + DIRECTION_LABEL_ALLOWED
    ):
        return []
    exceptions = []
    if path in (
        "web/islands/simple-lines.svelte",
        "web/islands/comparison-lines.svelte",
        "web/islands/onchain-overlay.svelte",
        "web/islands/onchain-panel.svelte",
    ):
        technical = [*WHEEL_OPTION.finditer(text), *KNOWN_COMMENT.finditer(text)]
        starts = _script_exception_starts(text, technical)
        exceptions.extend(match.span("token") for match in technical if match.start() in starts)
    if path == "api/data/symbol_index.py":
        data = list(UUP_DATA.finditer(text))
        starts = _python_data_starts(text, data)
        exceptions.extend(match.span("token") for match in data if match.start() in starts)
    return [
        LabelHit(path, text.count("\n", 0, match.start()) + 1, match.group())
        for match in LABEL_PATTERN.finditer(text)
        if match.span() not in exceptions
    ]


def scan_tracked_sources(root: Path) -> list[LabelHit]:
    """Enumerate the index, then inspect current bytes; absent files aren't deployed."""
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z", "--", *(scope.rstrip("/") for scope in SOURCE_ROOTS)],
            cwd=root, check=True, capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError("Cannot enumerate tracked sources") from exc
    hits = []
    # The index can contain multiple stages for a path during conflict resolution.
    for raw_path in sorted(set(result.stdout.split(b"\0")) - {b""}):
        path = raw_path.decode("utf-8", errors="surrogateescape")
        if not _is_production_source(path):
            continue
        try:
            text = (root / path).read_bytes().decode("utf-8")
        except FileNotFoundError:
            continue
        hits.extend(scan_source(path, text))
    return hits



@pytest.fixture
def source_tree(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    def plant(path, text):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="")
        subprocess.run(["git", "add", "--", path], cwd=tmp_path, check=True)
        return target

    return tmp_path, plant


def test_planted_home_labels_are_forbidden(source_tree):
    root, plant = source_tree
    labels = ["Aggressive", "PASSIVE", "bUlLiSh", "bearish", "delta-neutral",
              "Delta Neutral", "Delta\tNeutral", "Delta\nNeutral", "Delta\r\nNeutral"]
    plant("web/app/page.tsx", "\n".join(f"<span>{label}</span>" for label in labels))
    hits = scan_tracked_sources(root)
    assert [(hit.path, hit.label) for hit in hits] == [
        ("web/app/page.tsx", label) for label in labels
    ]


@pytest.mark.parametrize("path", [
    "web/app/perp/page.tsx", "web/components/perp/Signal.tsx",
    "web/lib/api/perp.ts", "web/lib/types/perp.ts",
    "web/islands/perp-pane.svelte", "api/routers/perp.py",
    "api/models/perp.py", "api/analytics/perp/model.py", "api/data/perp/model.py",
])
def test_planted_perp_label_is_allowed(source_tree, path):
    root, plant = source_tree
    plant(path, '"Aggressive Delta Neutral Passive"')
    assert scan_tracked_sources(root) == []


@pytest.mark.parametrize("path", [
    "web/app/perpetual/page.tsx", "web/components/perp-extra/Signal.tsx",
    "web/lib/api/perp-extra.ts", "api/analytics/perp_extra.py",
    "web/app/direction-model/page.tsx",
    "web/app/cache/page.tsx", "web/app/fixtures/page.tsx",
    "web/app/tests/page.tsx", "api/data/tests/fixture.py",
    "web/components/test_badge.tsx", "api/routers/test_signals.py",
])
def test_similar_names_and_future_direction_are_not_allowed(source_tree, path):
    root, plant = source_tree
    plant(path, '"bearish"')
    assert [hit.path for hit in scan_tracked_sources(root)] == [path]


def test_word_boundaries_and_worktree_bytes(source_tree):
    root, plant = source_tree
    target = plant("web/app/page.tsx", '"aggressively impassive bullishness bearishness delta_neutral"')
    assert scan_tracked_sources(root) == []
    target.write_text('"Passive"', encoding="utf-8")
    assert [hit.label for hit in scan_tracked_sources(root)] == ["Passive"]
    target.unlink()
    assert scan_tracked_sources(root) == []


@pytest.mark.parametrize("text, expected", [
    ('el.addEventListener("wheel", onWheel, { passive: false });', []),
    ('el.addEventListener("wheel", onWheel, { passive: true }); show("Passive");', ["Passive"]),
    ('const label = "passive: false";', ["passive"]),
    ('"el.addEventListener(\\"wheel\\", onWheel, { passive: false });"', ["passive"]),
    ('el.addEventListener("click", onWheel, { passive: false });', ["passive"]),
    ('// passive: false', ["passive"]),
])
def test_wheel_exception_is_one_unquoted_option_token(source_tree, text, expected):
    root, plant = source_tree
    plant("web/islands/simple-lines.svelte", f"<script>\n{text}\n</script>")
    assert [hit.label for hit in scan_tracked_sources(root)] == expected


def test_known_comment_exception_does_not_allow_another_label(source_tree):
    root, plant = source_tree
    comment = "// Non-passive, so Ctrl/Cmd + wheel can stop the browser's own page zoom; a"
    target = plant("web/islands/simple-lines.svelte", f"<script>\n{comment}\n</script>")
    assert scan_tracked_sources(root) == []
    target.write_text(f'<script>\n{comment} "bullish"\n</script>', encoding="utf-8")
    assert [hit.label for hit in scan_tracked_sources(root)] == ["bullish"]
    plant("web/islands/other.svelte", comment)
    assert any(hit.path == "web/islands/other.svelte" for hit in scan_tracked_sources(root))


@pytest.mark.parametrize("path, text, expected", [
    ("api/data/symbol_index.py", '"UUP": "Invesco DB US Dollar Index Bullish Fund",', []),
    ("api/data/symbol_index.py", '"UUP": "Invesco DB US Dollar Index Bullish Fund", "label": "bullish"', ["bullish"]),
    ("api/data/symbol_index.py", '"UUP": "Bullish",', ["Bullish"]),
    ("api/data/symbol_index.py", '"OTHER": "Invesco DB US Dollar Index Bullish Fund",', ["Bullish"]),
    ("web/app/page.tsx", '"Invesco DB US Dollar Index Bullish Fund"', ["Bullish"]),
])
def test_exact_fund_data_token_only(source_tree, path, text, expected):
    root, plant = source_tree
    plant(path, text)
    assert [hit.label for hit in scan_tracked_sources(root)] == expected


def test_only_tracked_production_sources_are_scanned(source_tree):
    root, plant = source_tree
    for path in ["web/lib/__tests__/x.ts", "web/lib/x.test.ts", "web/lib/x.spec.tsx",
                 "api/tests/data/fixture.py", "api/data/cache/value.py",
                 "web/app/notes.md", "web/e2e/x.ts", "docs/x.ts"]:
        plant(path, '"Passive"')
    untracked = root / "web/app/untracked.tsx"
    untracked.write_text('"Passive"', encoding="utf-8")
    assert scan_tracked_sources(root) == []


def test_enumeration_failure_is_not_a_clean_scan(tmp_path):
    with pytest.raises(RuntimeError, match="enumerate tracked sources"):
        scan_tracked_sources(tmp_path)


def test_tracked_production_tree_has_no_out_of_scope_labels():
    root = Path(__file__).resolve().parents[3]
    hits = scan_tracked_sources(root)
    assert not hits, "Out-of-scope labels:\n" + "\n".join(
        f"{hit.path}:{hit.line}: {hit.label}" for hit in hits
    )


@pytest.mark.parametrize("text", [
    'el.addEventListener("wheel", onWheel, { "passive": false });',
    'const label = \'el.addEventListener("wheel", onWheel, { passive: false });\';',
])
def test_quoted_option_or_call_cannot_exploit_technical_exception(source_tree, text):
    root, plant = source_tree
    plant("web/islands/simple-lines.svelte", f"<script>\n{text}\n</script>")
    assert [hit.label for hit in scan_tracked_sources(root)] == ["passive"]


def test_extended_fund_name_is_not_the_exact_data_exception(source_tree):
    root, plant = source_tree
    plant("api/data/symbol_index.py",
          '"UUP": "Invesco DB US Dollar Index Bullish Fund extra",')
    assert [hit.label for hit in scan_tracked_sources(root)] == ["Bullish"]


def test_labels_in_comments_are_not_generally_masked(source_tree):
    root, plant = source_tree
    plant("api/routers/overview.py", "# Aggressive\n")
    assert [hit.label for hit in scan_tracked_sources(root)] == ["Aggressive"]


def test_multiline_literals_cannot_borrow_technical_exceptions(source_tree):
    root, plant = source_tree
    call = 'el.addEventListener("wheel", onWheel, { passive: false });'
    comment = "// Non-passive, so Ctrl/Cmd + wheel can stop the browser's own page zoom; a"
    plant("web/islands/simple-lines.svelte", (
        "<script>\n"
        f"const direct = `\n{call}\n`;\n"
        f"const nested = `${{(() => `\n{call}\n`)()}}`;\n"
        f"const quotedComment = `\n{comment}\n`;\n"
        f"/*\n{call}\n*/\n"
        "</script>"
    ))
    plant("api/data/symbol_index.py", (
        "description = '''\n"
        '"UUP": "Invesco DB US Dollar Index Bullish Fund",\n'
        "'''\n"
    ))
    assert [(hit.path, hit.label) for hit in scan_tracked_sources(root)] == [
        ("api/data/symbol_index.py", "Bullish"),
        *[("web/islands/simple-lines.svelte", "passive")] * 4,
    ]


def test_markup_cannot_borrow_script_option_exception(source_tree):
    root, plant = source_tree
    plant("web/islands/simple-lines.svelte", (
        "<script>const title = 'chart';</script>\n<pre>\n"
        'el.addEventListener("wheel", onWheel, { passive: false });\n'
        "</pre>"
    ))
    assert [hit.label for hit in scan_tracked_sources(root)] == ["passive"]


def test_direction_exception_is_exact_not_a_home_or_folder_allowance(source_tree):
    root, plant = source_tree
    plant("web/components/direction/DirectionWorkbench.tsx", '"Bullish"')
    plant("web/components/direction/DirectionDial.tsx", '"Bearish"')
    plant("web/components/direction/Unapproved.tsx", '"Bullish"')
    plant("web/app/page.tsx", '"Bearish"')
    assert {(hit.path, hit.label) for hit in scan_tracked_sources(root)} == {
        ("web/components/direction/Unapproved.tsx", "Bullish"),
        ("web/app/page.tsx", "Bearish"),
    }
