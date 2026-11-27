"""Constitutional Zero-Float, Stdlib-Only, and Anti-Spoofing Repository Firewall.

Scans:
1. All `.py` files via `ast.parse` and `tokenize` for:
   - Zero `float` or `complex` literals (`ast.Constant` + `tokenize.NUMBER`)
   - Zero `float` or `complex` calls, references, or type annotations (`ast.Name`)
   - Zero `.limit_denominator` attributes
   - Zero banned transcendental/float `math.*` functions or constants
   - Zero `isinstance` spoofing branches (use `type(x) is ...`)
   - Zero third-party imports (strict Python 3.9+ stdlib + local repo allowlist)
2. All `.json` files via `json.loads(..., parse_float=..., parse_constant=...)` for:
   - Zero JSON float tokens (`0.5`, `1.0`, `1e-5`) and zero `NaN`/`Infinity`
3. All `.svg` files via `xml.etree.ElementTree` for:
   - Root `<svg>` exact `viewBox="0 0 1400 900"`, `width="1400"`, `height="900"`
   - Zero decimal or scientific-notation numbers in geometric/presentation attributes
"""

import argparse
import ast
from dataclasses import dataclass, field
import io
import json
import os
import re
import signal
import sys
import tokenize
from typing import Dict, FrozenSet, List, Optional, Sequence, Set, Tuple
import xml.etree.ElementTree as ET

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

STAGE_ALARM_SECONDS = 20

SKIP_DIRS: FrozenSet[str] = frozenset({
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    ".tox",
    ".nox",
    "node_modules",
})

STDLIB_ALLOWLIST: FrozenSet[str] = frozenset({
    "__future__",
    "abc",
    "argparse",
    "array",
    "ast",
    "atexit",
    "base64",
    "bdb",
    "binascii",
    "bisect",
    "builtins",
    "bz2",
    "cProfile",
    "calendar",
    "cmd",
    "code",
    "codecs",
    "codeop",
    "collections",
    "colorsys",
    "compileall",
    "concurrent",
    "configparser",
    "contextlib",
    "contextvars",
    "copy",
    "copyreg",
    "csv",
    "ctypes",
    "dataclasses",
    "datetime",
    "dbm",
    "decimal",
    "difflib",
    "dis",
    "doctest",
    "email",
    "encodings",
    "enum",
    "errno",
    "faulthandler",
    "fcntl",
    "filecmp",
    "fileinput",
    "fnmatch",
    "fractions",
    "functools",
    "gc",
    "genericpath",
    "getopt",
    "getpass",
    "gettext",
    "glob",
    "graphlib",
    "grp",
    "gzip",
    "hashlib",
    "heapq",
    "hmac",
    "html",
    "http",
    "imaplib",
    "importlib",
    "inspect",
    "io",
    "ipaddress",
    "itertools",
    "json",
    "keyword",
    "linecache",
    "locale",
    "logging",
    "lzma",
    "marshal",
    "math",
    "mimetypes",
    "mmap",
    "modulefinder",
    "multiprocessing",
    "numbers",
    "opcode",
    "operator",
    "optparse",
    "os",
    "pathlib",
    "pdb",
    "pickle",
    "pickletools",
    "pkgutil",
    "platform",
    "plistlib",
    "posix",
    "posixpath",
    "pprint",
    "profile",
    "pstats",
    "pty",
    "pwd",
    "py_compile",
    "pyclbr",
    "pydoc",
    "queue",
    "quopri",
    "random",
    "re",
    "readline",
    "reprlib",
    "resource",
    "rlcompleter",
    "runpy",
    "sched",
    "secrets",
    "select",
    "selectors",
    "shelve",
    "shlex",
    "shutil",
    "signal",
    "site",
    "socket",
    "socketserver",
    "sqlite3",
    "sre_compile",
    "sre_constants",
    "sre_parse",
    "ssl",
    "stat",
    "statistics",
    "string",
    "stringprep",
    "struct",
    "subprocess",
    "symtable",
    "sys",
    "sysconfig",
    "syslog",
    "tabnanny",
    "tarfile",
    "tempfile",
    "termios",
    "textwrap",
    "threading",
    "time",
    "timeit",
    "token",
    "tokenize",
    "trace",
    "traceback",
    "tracemalloc",
    "types",
    "typing",
    "unicodedata",
    "unittest",
    "urllib",
    "uuid",
    "venv",
    "warnings",
    "wave",
    "weakref",
    "webbrowser",
    "wsgiref",
    "xml",
    "xmlrpc",
    "zipapp",
    "zipfile",
    "zipimport",
    "zlib",
    "zoneinfo",
})

LOCAL_REPO_MODULES: FrozenSet[str] = frozenset({
    "krohn_rhodes_decompiler",
    "architect",
    "formalist",
    "simulator",
    "inquisitor",
    "tests",
    "standalone_krohn_rhodes_decompiler",
    "verify_all",
})

ALLOWED_MODULES: FrozenSet[str] = STDLIB_ALLOWLIST | LOCAL_REPO_MODULES

BANNED_TYPE_NAMES: FrozenSet[str] = frozenset({"float", "complex"})
BANNED_SPOOF_NAMES: FrozenSet[str] = frozenset({"isinstance"})
BANNED_GLOBAL_ATTRS: FrozenSet[str] = frozenset({"limit_denominator"})

BANNED_MATH_ATTRS: FrozenSet[str] = frozenset({
    "sin",
    "cos",
    "tan",
    "asin",
    "acos",
    "atan",
    "atan2",
    "sinh",
    "cosh",
    "tanh",
    "asinh",
    "acosh",
    "atanh",
    "exp",
    "expm1",
    "exp2",
    "log",
    "log2",
    "log10",
    "log1p",
    "sqrt",
    "pow",
    "hypot",
    "fmod",
    "fabs",
    "copysign",
    "isclose",
    "isnan",
    "isinf",
    "isfinite",
    "ldexp",
    "frexp",
    "modf",
    "trunc",
    "ulp",
    "nextafter",
    "pi",
    "e",
    "tau",
    "inf",
    "nan",
    "erf",
    "erfc",
    "gamma",
    "lgamma",
    "degrees",
    "radians",
    "dist",
    "remainder",
    "fma",
})

BANNED_RANDOM_ATTRS: FrozenSet[str] = frozenset({
    "random",
    "uniform",
    "gauss",
    "normalvariate",
    "expovariate",
    "betavariate",
    "gammavariate",
    "lognormvariate",
    "paretovariate",
    "vonmisesvariate",
    "weibullvariate",
    "triangular",
})

_HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}(?![0-9a-fA-F])")
_URL_REF_RE = re.compile(r"url\(#[^)]*\)")
_SVG_DECIMAL_RE = re.compile(r"(?:\d+\.\d*|\.\d+)")
_SVG_SCI_RE = re.compile(
    r"(?:(?<![A-Za-z0-9_#])\d+[eE][+-]?\d+(?![A-Za-z0-9_])"
    r"|(?<=[MmLlHhVvCcSsQqTtAa])\d+[eE][+-]?\d+)"
)


def _start_stage_alarm(seconds: int = STAGE_ALARM_SECONDS) -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(seconds)


def _clear_stage_alarm() -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(0)


@dataclass(frozen=True)
class Violation:
    file_path: str
    line: int
    col: int
    category: str
    message: str

    def format_line(self) -> str:
        return f"{self.file_path}:{self.line}:{self.col}: [{self.category}] {self.message}"


@dataclass
class ScanReport:
    scanned_py: int = 0
    scanned_json: int = 0
    scanned_svg: int = 0
    violations: List[Violation] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.violations) == 0


def _strip_xml_ns(tag_or_attr: str) -> str:
    if tag_or_attr.startswith("{"):
        idx = tag_or_attr.find("}")
        if idx != -1:
            return tag_or_attr[idx + 1 :]
    return tag_or_attr


def scan_python_source(source: str, filename: str = "<memory>") -> List[Violation]:
    """Scan a single Python source string with both `ast.parse` and `tokenize`."""
    violations: List[Violation] = []

    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError as exc:
        violations.append(
            Violation(
                file_path=filename,
                line=exc.lineno or 1,
                col=exc.offset or 0,
                category="SYNTAX_ERROR",
                message=f"Python syntax error: {exc.msg}",
            )
        )
        return violations

    math_aliases: Set[str] = {"math"}
    random_aliases: Set[str] = {"random"}
    builtins_aliases: Set[str] = {"builtins", "__builtins__"}

    # Pass 1: imports and module alias tracking.
    for node in ast.walk(tree):
        node_t = type(node)
        lineno = getattr(node, "lineno", 1)
        col = getattr(node, "col_offset", 0)

        if node_t is ast.Import:
            for alias in node.names:
                top_mod = alias.name.split(".")[0]
                if top_mod not in ALLOWED_MODULES:
                    violations.append(
                        Violation(
                            file_path=filename,
                            line=lineno,
                            col=col,
                            category="FORBIDDEN_IMPORT",
                            message=(
                                f"Disallowed module import '{alias.name}' "
                                f"(only Python 3.9+ stdlib and local packages allowed)"
                            ),
                        )
                    )
                if alias.name == "math":
                    math_aliases.add(alias.asname if alias.asname else "math")
                elif alias.name == "random":
                    random_aliases.add(alias.asname if alias.asname else "random")
                elif alias.name == "builtins":
                    builtins_aliases.add(alias.asname if alias.asname else "builtins")

        elif node_t is ast.ImportFrom:
            if node.level == 0:
                mod_name = node.module or ""
                top_mod = mod_name.split(".")[0]
                if top_mod not in ALLOWED_MODULES:
                    violations.append(
                        Violation(
                            file_path=filename,
                            line=lineno,
                            col=col,
                            category="FORBIDDEN_IMPORT",
                            message=(
                                f"Disallowed from-import '{mod_name}' "
                                f"(only Python 3.9+ stdlib and local packages allowed)"
                            ),
                        )
                    )
                if top_mod == "math":
                    for alias in node.names:
                        if alias.name == "*" or alias.name in BANNED_MATH_ATTRS:
                            violations.append(
                                Violation(
                                    file_path=filename,
                                    line=lineno,
                                    col=col,
                                    category="BANNED_MATH",
                                    message=f"Banned math import 'from math import {alias.name}'",
                                )
                            )
                if top_mod == "random":
                    for alias in node.names:
                        if alias.name == "*" or alias.name in BANNED_RANDOM_ATTRS:
                            violations.append(
                                Violation(
                                    file_path=filename,
                                    line=lineno,
                                    col=col,
                                    category="BANNED_FLOAT_CALL",
                                    message=f"Banned float-returning random import 'from random import {alias.name}'",
                                )
                            )

            for alias in node.names:
                if alias.name in BANNED_TYPE_NAMES:
                    violations.append(
                        Violation(
                            file_path=filename,
                            line=lineno,
                            col=col,
                            category="BANNED_TYPE_OR_CALL",
                            message=f"Importing forbidden numeric type '{alias.name}'",
                        )
                    )
                if alias.name in BANNED_SPOOF_NAMES:
                    violations.append(
                        Violation(
                            file_path=filename,
                            line=lineno,
                            col=col,
                            category="ANTI_SPOOF_ISINSTANCE",
                            message=f"Importing forbidden '{alias.name}'",
                        )
                    )

    # Pass 2: literals, names, annotations, attributes, dynamic getattr bypasses.
    for node in ast.walk(tree):
        node_t = type(node)
        lineno = getattr(node, "lineno", 1)
        col = getattr(node, "col_offset", 0)

        if node_t is ast.Constant:
            val_t_name = type(node.value).__name__
            if val_t_name in BANNED_TYPE_NAMES:
                violations.append(
                    Violation(
                        file_path=filename,
                        line=lineno,
                        col=col,
                        category="FLOAT_COMPLEX_LITERAL",
                        message=f"Forbidden {val_t_name} constant literal {node.value!r}",
                    )
                )

        elif node_t is ast.Name:
            if node.id in BANNED_TYPE_NAMES:
                violations.append(
                    Violation(
                        file_path=filename,
                        line=lineno,
                        col=col,
                        category="BANNED_TYPE_OR_CALL",
                        message=(
                            f"Forbidden identifier '{node.id}' "
                            f"(banned in value, call, and annotation positions)"
                        ),
                    )
                )
            elif node.id in BANNED_SPOOF_NAMES:
                violations.append(
                    Violation(
                        file_path=filename,
                        line=lineno,
                        col=col,
                        category="ANTI_SPOOF_ISINSTANCE",
                        message="Forbidden 'isinstance' usage; use exact `type(x) is ...` checks",
                    )
                )

        elif node_t is ast.Attribute:
            if node.attr in BANNED_GLOBAL_ATTRS:
                violations.append(
                    Violation(
                        file_path=filename,
                        line=lineno,
                        col=col,
                        category="BANNED_ATTRIBUTE",
                        message=f"Forbidden attribute '.{node.attr}'",
                    )
                )
            elif type(node.value) is ast.Name:
                recv = node.value.id
                if recv in math_aliases and node.attr in BANNED_MATH_ATTRS:
                    violations.append(
                        Violation(
                            file_path=filename,
                            line=lineno,
                            col=col,
                            category="BANNED_MATH",
                            message=f"Forbidden math attribute '{recv}.{node.attr}'",
                        )
                    )
                elif recv in random_aliases and node.attr in BANNED_RANDOM_ATTRS:
                    violations.append(
                        Violation(
                            file_path=filename,
                            line=lineno,
                            col=col,
                            category="BANNED_FLOAT_CALL",
                            message=f"Forbidden float-returning '{recv}.{node.attr}'",
                        )
                    )
                elif recv in builtins_aliases and (
                    node.attr in BANNED_TYPE_NAMES or node.attr in BANNED_SPOOF_NAMES
                ):
                    violations.append(
                        Violation(
                            file_path=filename,
                            line=lineno,
                            col=col,
                            category="BANNED_ATTRIBUTE",
                            message=f"Forbidden builtins access '{recv}.{node.attr}'",
                        )
                    )

        elif node_t is ast.Call:
            if (
                type(node.func) is ast.Name
                and node.func.id == "getattr"
                and len(node.args) >= 2
                and type(node.args[1]) is ast.Constant
                and type(node.args[1].value) is str
            ):
                attr_str = node.args[1].value
                if (
                    attr_str in BANNED_TYPE_NAMES
                    or attr_str in BANNED_SPOOF_NAMES
                    or attr_str in BANNED_GLOBAL_ATTRS
                ):
                    violations.append(
                        Violation(
                            file_path=filename,
                            line=lineno,
                            col=col,
                            category="DYNAMIC_BYPASS",
                            message=f"Forbidden dynamic getattr(..., {attr_str!r}) bypass",
                        )
                    )
                elif (
                    type(node.args[0]) is ast.Name
                    and node.args[0].id in math_aliases
                    and attr_str in BANNED_MATH_ATTRS
                ):
                    violations.append(
                        Violation(
                            file_path=filename,
                            line=lineno,
                            col=col,
                            category="DYNAMIC_BYPASS",
                            message=f"Forbidden dynamic getattr({node.args[0].id}, {attr_str!r})",
                        )
                    )

    # Pass 3: Lexical `tokenize` verification for floating-point or imaginary NUMBER tokens.
    try:
        token_stream = tokenize.generate_tokens(io.StringIO(source).readline)
        for tok in token_stream:
            if tok.type == tokenize.NUMBER:
                tok_str = tok.string
                if not tok_str.startswith(("0x", "0X", "0o", "0O", "0b", "0B")):
                    if any(ch in tok_str for ch in (".", "e", "E", "j", "J")):
                        violations.append(
                            Violation(
                                file_path=filename,
                                line=tok.start[0],
                                col=tok.start[1],
                                category="TOKENIZE_FLOAT_COMPLEX",
                                message=f"Forbidden float/imaginary NUMBER token '{tok_str}'",
                            )
                        )
    except tokenize.TokenError as exc:
        msg, pos = exc.args
        violations.append(
            Violation(
                file_path=filename,
                line=pos[0],
                col=pos[1],
                category="TOKENIZE_ERROR",
                message=f"Tokenize error: {msg}",
            )
        )

    return violations


def _find_json_token_lines(raw: str, target_tokens: Sequence[str]) -> List[int]:
    """Locate approximate 1-based line numbers of offending tokens outside JSON strings."""
    if not target_tokens:
        return []
    remaining = list(target_tokens)
    lines: List[int] = []
    in_string = False
    escape = False
    line_no = 1
    i = 0
    n = len(raw)
    while i < n and remaining:
        ch = raw[i]
        if ch == "\n":
            line_no += 1
            i += 1
            continue
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            i += 1
            continue
        matched = False
        for idx, tok in enumerate(remaining):
            if raw.startswith(tok, i):
                end_i = i + len(tok)
                next_ch = raw[end_i] if end_i < n else ""
                if next_ch not in "0123456789.eE+-abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_":
                    lines.append(line_no)
                    remaining.pop(idx)
                    i = end_i
                    matched = True
                    break
        if not matched:
            i += 1
    while len(lines) < len(target_tokens):
        lines.append(1)
    return lines


def scan_json_source(raw: str, filename: str = "<memory>") -> List[Violation]:
    """Scan a JSON document for float tokens (`0.5`, `1.0`, `1e-5`) and `NaN`/`Infinity`."""
    violations: List[Violation] = []
    found_floats: List[str] = []
    found_consts: List[str] = []

    def reject_float_cb(token_str: str) -> int:
        found_floats.append(token_str)
        return 0

    def reject_const_cb(token_str: str) -> int:
        found_consts.append(token_str)
        return 0

    try:
        json.loads(raw, parse_float=reject_float_cb, parse_constant=reject_const_cb)
    except json.JSONDecodeError as exc:
        violations.append(
            Violation(
                file_path=filename,
                line=exc.lineno,
                col=exc.colno,
                category="JSON_DECODE_ERROR",
                message=f"Invalid JSON syntax: {exc.msg}",
            )
        )
        return violations

    if found_floats:
        float_lines = _find_json_token_lines(raw, found_floats)
        for tok_str, line_no in zip(found_floats, float_lines):
            violations.append(
                Violation(
                    file_path=filename,
                    line=line_no,
                    col=0,
                    category="JSON_FLOAT_TOKEN",
                    message=(
                        f"Forbidden JSON float token '{tok_str}' "
                        f"(serialize rationals as [num, den] integer pairs)"
                    ),
                )
            )

    if found_consts:
        const_lines = _find_json_token_lines(raw, found_consts)
        for tok_str, line_no in zip(found_consts, const_lines):
            violations.append(
                Violation(
                    file_path=filename,
                    line=line_no,
                    col=0,
                    category="JSON_NONFINITE_CONSTANT",
                    message=f"Forbidden JSON constant '{tok_str}'",
                )
            )

    return violations


def _build_xml_line_map(raw: str) -> Dict[int, int]:
    """Parse XML with expat-backed XMLPullParser to record 1-based line numbers per element id."""
    line_map: Dict[int, int] = {}
    parser = ET.XMLPullParser(["start"])
    for line_no, chunk in enumerate(raw.splitlines(keepends=True), start=1):
        parser.feed(chunk)
        for _event, elem in parser.read_events():
            line_map[id(elem)] = line_no
    return line_map


def scan_svg_source(raw: str, filename: str = "<memory>") -> List[Violation]:
    """Scan an SVG XML document for `1400x900` canvas compliance and zero float attributes."""
    violations: List[Violation] = []

    try:
        parser = ET.XMLPullParser(["start"])
        line_map: Dict[int, int] = {}
        root: Optional[ET.Element] = None
        for line_no, chunk in enumerate(raw.splitlines(keepends=True), start=1):
            parser.feed(chunk)
            for _event, elem in parser.read_events():
                if root is None:
                    root = elem
                line_map[id(elem)] = line_no
        parser.close()
        for _event, elem in parser.read_events():
            if root is None:
                root = elem
            line_map[id(elem)] = 1
    except ET.ParseError as exc:
        line_no, col_no = exc.position
        violations.append(
            Violation(
                file_path=filename,
                line=line_no,
                col=col_no,
                category="SVG_XML_ERROR",
                message=f"Invalid SVG XML: {exc}",
            )
        )
        return violations

    if root is None:
        violations.append(
            Violation(
                file_path=filename,
                line=1,
                col=0,
                category="SVG_EMPTY",
                message="Empty SVG document",
            )
        )
        return violations

    root_tag = _strip_xml_ns(root.tag)
    if root_tag != "svg":
        violations.append(
            Violation(
                file_path=filename,
                line=line_map.get(id(root), 1),
                col=0,
                category="SVG_ROOT_TAG",
                message=f"Root element must be <svg>, got <{root_tag}>",
            )
        )

    expected_root_attrs = {
        "viewBox": "0 0 1400 900",
        "width": "1400",
        "height": "900",
    }
    for attr_key, expected_val in expected_root_attrs.items():
        actual_val = root.attrib.get(attr_key)
        if actual_val != expected_val:
            violations.append(
                Violation(
                    file_path=filename,
                    line=line_map.get(id(root), 1),
                    col=0,
                    category="SVG_CANVAS_SPEC",
                    message=(
                        f"Root <svg> must specify {attr_key}={expected_val!r}, "
                        f"got {actual_val!r}"
                    ),
                )
            )

    for elem in root.iter():
        elem_tag = _strip_xml_ns(elem.tag)
        elem_line = line_map.get(id(elem), 1)
        is_root = elem is root
        for raw_attr_name, attr_val in elem.attrib.items():
            if raw_attr_name.startswith("{http://www.w3.org/2000/xmlns/}") or raw_attr_name.startswith("xmlns"):
                continue
            attr_name = _strip_xml_ns(raw_attr_name)
            if is_root and attr_name == "version":
                continue

            # Mask valid hex colors (#1e293b) and url(#id) references before numeric float scan.
            sanitized = _URL_REF_RE.sub("url()", attr_val)
            sanitized = _HEX_COLOR_RE.sub("#HEX", sanitized)

            dec_match = _SVG_DECIMAL_RE.search(sanitized)
            if dec_match is not None:
                violations.append(
                    Violation(
                        file_path=filename,
                        line=elem_line,
                        col=0,
                        category="SVG_FLOAT_ATTRIBUTE",
                        message=(
                            f"Decimal number '{dec_match.group(0)}' in <{elem_tag}> "
                            f"attribute {attr_name}={attr_val!r}"
                        ),
                    )
                )
                continue

            sci_match = _SVG_SCI_RE.search(sanitized)
            if sci_match is not None:
                violations.append(
                    Violation(
                        file_path=filename,
                        line=elem_line,
                        col=0,
                        category="SVG_SCI_NOTATION_ATTRIBUTE",
                        message=(
                            f"Scientific-notation number '{sci_match.group(0)}' in <{elem_tag}> "
                            f"attribute {attr_name}={attr_val!r}"
                        ),
                    )
                )

    return violations


def _collect_files(root_path: str) -> Tuple[List[str], List[str], List[str]]:
    py_files: List[str] = []
    json_files: List[str] = []
    svg_files: List[str] = []

    if os.path.isfile(root_path):
        if root_path.endswith(".py"):
            py_files.append(root_path)
        elif root_path.endswith(".json"):
            json_files.append(root_path)
        elif root_path.endswith(".svg"):
            svg_files.append(root_path)
        return py_files, json_files, svg_files

    for dirpath, dirnames, filenames in os.walk(root_path):
        dirnames[:] = sorted(
            d for d in dirnames if d not in SKIP_DIRS and not d.startswith("tmp_")
        )
        for fname in sorted(filenames):
            full_path = os.path.join(dirpath, fname)
            if fname.endswith(".py"):
                py_files.append(full_path)
            elif fname.endswith(".json"):
                json_files.append(full_path)
            elif fname.endswith(".svg"):
                svg_files.append(full_path)
    return py_files, json_files, svg_files


def scan_directory(root_path: str) -> ScanReport:
    """Scan all `.py`, `.json`, and `.svg` files under `root_path` with per-stage alarms."""
    report = ScanReport()
    py_files, json_files, svg_files = _collect_files(root_path)

    # Stage 1: Python AST + Tokenize Scan
    _start_stage_alarm()
    try:
        for fpath in py_files:
            with open(fpath, "r", encoding="utf-8") as handle:
                src = handle.read()
            report.scanned_py += 1
            report.violations.extend(scan_python_source(src, filename=fpath))
    finally:
        _clear_stage_alarm()

    # Stage 2: JSON Zero-Float Scan
    _start_stage_alarm()
    try:
        for fpath in json_files:
            with open(fpath, "r", encoding="utf-8") as handle:
                raw = handle.read()
            report.scanned_json += 1
            report.violations.extend(scan_json_source(raw, filename=fpath))
    finally:
        _clear_stage_alarm()

    # Stage 3: SVG Zero-Float & 1400x900 Canvas Scan
    _start_stage_alarm()
    try:
        for fpath in svg_files:
            with open(fpath, "r", encoding="utf-8") as handle:
                raw = handle.read()
            report.scanned_svg += 1
            report.violations.extend(scan_svg_source(raw, filename=fpath))
    finally:
        _clear_stage_alarm()

    return report


def run_self_test() -> Tuple[bool, List[str]]:
    """Run in-memory adversarial self-tests covering all banned and allowed constructs."""
    _start_stage_alarm()
    logs: List[str] = []
    all_passed = True
    try:
        must_reject_py: List[Tuple[str, str]] = [
            ("float_literal_decimal", "x = 0.5\n"),
            ("float_literal_trailing_dot", "x = 1.\n"),
            ("float_literal_leading_dot", "x = .25\n"),
            ("float_literal_scientific", "x = 1e-5\n"),
            ("complex_literal_j", "z = 3j\n"),
            ("float_call", "x = " + "fl" + "oat(3)\n"),
            ("complex_call", "z = " + "comp" + "lex(1, 2)\n"),
            ("float_annotation", "def f(x: " + "fl" + "oat) -> int:\n    return 0\n"),
            ("limit_denominator_attr", "from fractions import Fraction\nq = Fraction(1, 3).limit_denominator(10)\n"),
            ("banned_math_sin", "import math\ny = math.sin(0)\n"),
            ("banned_math_sqrt", "import math\ny = math.sqrt(4)\n"),
            ("banned_math_pi", "import math\np = math.pi\n"),
            ("banned_math_from_import", "from math import atan2\n"),
            ("banned_math_alias", "import math as m\ny = m.exp(0)\n"),
            ("banned_third_party_numpy", "import numpy as np\n"),
            ("banned_third_party_scipy", "from scipy import linalg\n"),
            ("banned_third_party_sympy", "import sympy\n"),
            ("banned_third_party_torch", "import torch\n"),
            ("banned_third_party_networkx", "import networkx\n"),
            ("banned_third_party_matplotlib", "import matplotlib.pyplot as plt\n"),
            ("banned_cmath", "import cmath\n"),
            ("banned_isinstance", "ok = " + "isin" + "stance(1, int)\n"),
            ("banned_getattr_bypass", "import math\nf = getattr(math, 'cos')\n"),
        ]

        for label, snippet in must_reject_py:
            viols = scan_python_source(snippet, filename=f"<self_test:{label}>")
            if not viols:
                all_passed = False
                logs.append(f"FAIL [must_reject_py:{label}] Expected violation, got 0")
            else:
                logs.append(f"PASS [must_reject_py:{label}] Caught {viols[0].category}")

        must_accept_py: List[Tuple[str, str]] = [
            (
                "hex_oct_bin_integers",
                "a = 0x1e\nb = 0Xdeadbeef\nc = 0o77\nd = 0b1010_0101\ne = 1_000_000\n",
            ),
            (
                "exact_integer_math_and_type_is",
                "import json\nimport math\nfrom fractions import Fraction\n"
                "g = math.gcd(12, 18)\ns = math.isqrt(49)\nc = math.comb(6, 2)\n"
                "ok = type(g) is int\n"
                "data = json.loads('{}', parse_float=lambda tok: [0, 1])\n",
            ),
            (
                "local_repo_imports",
                "from architect import linalg\nfrom formalist import cert_kernel\n",
            ),
        ]

        for label, snippet in must_accept_py:
            viols = scan_python_source(snippet, filename=f"<self_test:{label}>")
            if viols:
                all_passed = False
                logs.append(
                    f"FAIL [must_accept_py:{label}] Unexpected violation: {viols[0].format_line()}"
                )
            else:
                logs.append(f"PASS [must_accept_py:{label}] Cleanly accepted")

        must_reject_json: List[Tuple[str, str]] = [
            ("json_decimal", '{"alpha": 0.5}'),
            ("json_int_dot_zero", '{"alpha": 1.0}'),
            ("json_scientific", '{"tol": 1e-5}'),
            ("json_nan", '{"bad": NaN}'),
            ("json_infinity", '{"bad": Infinity}'),
        ]
        for label, raw_json in must_reject_json:
            viols = scan_json_source(raw_json, filename=f"<self_test:{label}>")
            if not viols:
                all_passed = False
                logs.append(f"FAIL [must_reject_json:{label}] Expected JSON violation, got 0")
            else:
                logs.append(f"PASS [must_reject_json:{label}] Caught {viols[0].category}")

        clean_json = '{"schema_version": 1, "rat": [-66297, 78125000], "note": "delta = 0.75, 1e-5"}'
        json_viols = scan_json_source(clean_json, filename="<self_test:clean_json>")
        if json_viols:
            all_passed = False
            logs.append(f"FAIL [clean_json] Unexpected violation: {json_viols[0].format_line()}")
        else:
            logs.append("PASS [clean_json] Clean rational-pair JSON accepted")

        must_reject_svg: List[Tuple[str, str]] = [
            (
                "svg_wrong_viewbox",
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600" width="1400" height="900">'
                '<rect x="0" y="0" width="100" height="100"/></svg>',
            ),
            (
                "svg_decimal_coord",
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 900" width="1400" height="900">'
                '<rect x="10.5" y="20" width="100" height="100"/></svg>',
            ),
            (
                "svg_float_opacity",
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 900" width="1400" height="900">'
                '<rect x="10" y="20" width="100" height="100" fill-opacity="0.25"/></svg>',
            ),
            (
                "svg_sci_path",
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 900" width="1400" height="900">'
                '<path d="M 10 20 L 1e2 50"/></svg>',
            ),
        ]
        for label, raw_svg in must_reject_svg:
            viols = scan_svg_source(raw_svg, filename=f"<self_test:{label}>")
            if not viols:
                all_passed = False
                logs.append(f"FAIL [must_reject_svg:{label}] Expected SVG violation, got 0")
            else:
                logs.append(f"PASS [must_reject_svg:{label}] Caught {viols[0].category}")

        clean_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 900" width="1400" height="900">'
            '<rect x="0" y="0" width="1400" height="900" fill="#1e293b"/>'
            '<text x="100" y="100" font-size="14" fill="#1e2030">LLL delta = 3/4 (0.75), p = 8</text>'
            "</svg>"
        )
        svg_viols = scan_svg_source(clean_svg, filename="<self_test:clean_svg>")
        if svg_viols:
            all_passed = False
            logs.append(f"FAIL [clean_svg] Unexpected SVG violation: {svg_viols[0].format_line()}")
        else:
            logs.append("PASS [clean_svg] Clean integer 1400x900 SVG with hex colors & math prose accepted")

    finally:
        _clear_stage_alarm()

    return all_passed, logs


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Constitutional Zero-Float, Stdlib-Only, and Anti-Spoofing AST/JSON/SVG Scanner"
    )
    parser.add_argument(
        "--root",
        default=_REPO_ROOT,
        help="Target directory or file to scan (default: project root)",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run in-memory adversarial self-tests for every forbidden construct",
    )
    args = parser.parse_args(argv)

    if args.self_test:
        ok, logs = run_self_test()
        for line in logs:
            print(line)
        if not ok:
            print("AST_SCANNER SELF-TEST: FAILED", file=sys.stderr)
            return 1
        print(f"AST_SCANNER SELF-TEST: PASSED ({len(logs)} checks)")
        return 0

    target_root = os.path.abspath(args.root)
    if not os.path.exists(target_root):
        print(f"Error: path does not exist: {target_root}", file=sys.stderr)
        return 1

    report = scan_directory(target_root)
    if not report.ok:
        for viol in report.violations:
            print(viol.format_line(), file=sys.stderr)
        print(
            f"AST_SCANNER FAILED: {len(report.violations)} violation(s) across "
            f"{report.scanned_py} .py, {report.scanned_json} .json, {report.scanned_svg} .svg files.",
            file=sys.stderr,
        )
        return 1

    print(
        f"AST_SCANNER PASSED: 0 violations across "
        f"{report.scanned_py} .py, {report.scanned_json} .json, {report.scanned_svg} .svg files."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
