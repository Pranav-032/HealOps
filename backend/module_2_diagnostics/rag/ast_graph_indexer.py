"""
HealOps AST Dependency Graph & Traceback Slicer.

Walks target application Python modules using Python's `ast` module to build a
NetworkX directed dependency graph (`backend/data/code_graph.json`) tracking:
  - Modules, Classes, Functions, AsyncFunctions (with lineno / end_lineno)
  - Import & ImportFrom edges
  - Intra-file and cross-file Call edges

Also parses Python tracebacks and structured fault logs to slice out ONLY the
exact crashing function and its 1-hop called helper functions using
`ast.get_source_segment()`, and performs AST line-range surgical splicing.
"""

from __future__ import annotations

import ast
import json
import logging
import os
import re
import textwrap
from typing import Any

import networkx as nx

logger = logging.getLogger("healops.diagnostics.ast_graph_indexer")

_REPO_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)
_DEFAULT_TARGET_DIR = os.path.join(_REPO_ROOT, "target_app_3")
_DEFAULT_GRAPH_PATH = os.path.join(_REPO_ROOT, "backend", "data", "code_graph.json")

_TRACEBACK_FRAME_RE = re.compile(
    r'File\s+"([^"]+)",\s+line\s+(\d+),\s+in\s+([A-Za-z_<>][A-Za-z0-9_<>]*)'
)


class _ModuleASTVisitor(ast.NodeVisitor):
    """Collects imports, classes, functions, and call sites within a module."""

    def __init__(self, module_rel: str, file_path: str):
        self.module_rel = module_rel
        self.file_path = file_path
        self.imports: list[dict[str, Any]] = []
        self.classes: list[dict[str, Any]] = []
        self.functions: list[dict[str, Any]] = []
        self.calls: list[dict[str, Any]] = []
        self._scope_stack: list[tuple[str, str]] = []  # (kind, qualname)

    def _current_func_id(self) -> str | None:
        for kind, qname in reversed(self._scope_stack):
            if kind == "func":
                return f"{self.module_rel}::{qname}"
        return None

    def _current_class_name(self) -> str | None:
        for kind, qname in reversed(self._scope_stack):
            if kind == "class":
                return qname
        return None

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.imports.append({
                "module": alias.name,
                "symbol": alias.name,
                "asname": alias.asname or alias.name,
                "lineno": node.lineno,
            })
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        mod = node.module or ""
        for alias in node.names:
            self.imports.append({
                "module": mod,
                "symbol": alias.name,
                "asname": alias.asname or alias.name,
                "lineno": node.lineno,
            })
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        cls_id = f"{self.module_rel}::{node.name}"
        self.classes.append({
            "id": cls_id,
            "name": node.name,
            "file_path": self.file_path,
            "module": self.module_rel,
            "lineno": node.lineno,
            "end_lineno": node.end_lineno or node.lineno,
        })
        self._scope_stack.append(("class", node.name))
        self.generic_visit(node)
        self._scope_stack.pop()

    def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef, is_async: bool) -> None:
        cls_name = self._current_class_name()
        qname = f"{cls_name}.{node.name}" if cls_name else node.name
        func_id = f"{self.module_rel}::{qname}"
        self.functions.append({
            "id": func_id,
            "name": node.name,
            "qualname": qname,
            "is_async": is_async,
            "file_path": self.file_path,
            "module": self.module_rel,
            "lineno": node.lineno,
            "end_lineno": node.end_lineno or node.lineno,
            "parent_class": cls_name,
        })
        self._scope_stack.append(("func", qname))
        self.generic_visit(node)
        self._scope_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_func(node, is_async=False)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_func(node, is_async=True)

    def visit_Call(self, node: ast.Call) -> None:
        caller_id = self._current_func_id()
        if caller_id:
            callee_name = None
            callee_base = None
            if isinstance(node.func, ast.Name):
                callee_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                callee_name = node.func.attr
                if isinstance(node.func.value, ast.Name):
                    callee_base = node.func.value.id
            if callee_name:
                self.calls.append({
                    "caller_id": caller_id,
                    "callee_name": callee_name,
                    "callee_base": callee_base,
                    "lineno": node.lineno,
                })
        self.generic_visit(node)


class ASTGraphIndexer:
    """Indexes Python source trees into a NetworkX dependency graph and slices AST subtrees."""

    def __init__(
        self,
        target_dir: str | None = None,
        graph_path: str | None = None,
    ):
        self.target_dir = os.path.abspath(target_dir or _DEFAULT_TARGET_DIR)
        self.graph_path = os.path.abspath(graph_path or _DEFAULT_GRAPH_PATH)
        self.graph: nx.DiGraph = nx.DiGraph()

    def build_graph(self, save: bool = True) -> nx.DiGraph:
        """Walks `self.target_dir`, parses all Python files, and constructs the DiGraph."""
        G = nx.DiGraph()
        visitors: list[_ModuleASTVisitor] = []
        func_name_index: dict[str, list[str]] = {}
        module_name_map: dict[str, str] = {}

        if not os.path.isdir(self.target_dir):
            logger.warning(f"[ASTGraph] Target directory does not exist: {self.target_dir}")
            self.graph = G
            return G

        for root, dirs, files in os.walk(self.target_dir):
            dirs[:] = [
                d for d in dirs
                if d not in {"__pycache__", ".venv", "venv", ".ruff_cache", ".git", "node_modules"}
                and not d.startswith(".")
            ]
            for fn in sorted(files):
                if not fn.endswith(".py") or fn.startswith("."):
                    continue
                full_path = os.path.abspath(os.path.join(root, fn))
                rel_path = os.path.relpath(full_path, self.target_dir).replace("\\", "/")
                mod_name = os.path.splitext(rel_path)[0].replace("/", ".")
                module_name_map[mod_name] = rel_path

                try:
                    with open(full_path, "r", encoding="utf-8") as f:
                        source = f.read()
                    tree = ast.parse(source, filename=full_path)
                except Exception as exc:
                    logger.warning(f"[ASTGraph] Failed to parse {full_path}: {exc}")
                    continue

                G.add_node(
                    rel_path,
                    node_type="module",
                    name=mod_name,
                    file_path=full_path,
                    module=rel_path,
                )

                visitor = _ModuleASTVisitor(module_rel=rel_path, file_path=full_path)
                visitor.visit(tree)
                visitors.append(visitor)

                for cls in visitor.classes:
                    G.add_node(cls["id"], node_type="class", **cls)
                    G.add_edge(rel_path, cls["id"], edge_type="CONTAINS")

                for fn_meta in visitor.functions:
                    ntype = "async_function" if fn_meta["is_async"] else "function"
                    G.add_node(fn_meta["id"], node_type=ntype, **fn_meta)
                    parent = (
                        f"{rel_path}::{fn_meta['parent_class']}"
                        if fn_meta.get("parent_class")
                        else rel_path
                    )
                    G.add_edge(parent, fn_meta["id"], edge_type="CONTAINS")
                    func_name_index.setdefault(fn_meta["name"], []).append(fn_meta["id"])

        # Wire IMPORTS and CALLS edges across modules and functions
        for visitor in visitors:
            imported_symbols: dict[str, str] = {}
            for imp in visitor.imports:
                imp_mod = imp["module"]
                target_rel = module_name_map.get(imp_mod)
                if not target_rel and imp_mod.endswith(".main"):
                    target_rel = module_name_map.get("main")
                if target_rel:
                    G.add_edge(
                        visitor.module_rel,
                        target_rel,
                        edge_type="IMPORTS",
                        symbol=imp["symbol"],
                    )
                    cand_id = f"{target_rel}::{imp['symbol']}"
                    if cand_id in G:
                        imported_symbols[imp["asname"]] = cand_id
                else:
                    ext_id = f"external::{imp_mod or imp['symbol']}"
                    if ext_id not in G:
                        G.add_node(ext_id, node_type="external_module", name=imp_mod or imp["symbol"])
                    G.add_edge(
                        visitor.module_rel,
                        ext_id,
                        edge_type="IMPORTS",
                        symbol=imp["symbol"],
                    )

            for call in visitor.calls:
                caller_id = call["caller_id"]
                cname = call["callee_name"]
                target_id = None

                # 1. Explicit imported symbol match
                if cname in imported_symbols:
                    target_id = imported_symbols[cname]
                # 2. Same-module function match
                elif f"{visitor.module_rel}::{cname}" in G:
                    target_id = f"{visitor.module_rel}::{cname}"
                # 3. Cross-file unique function name match within target_dir
                elif cname in func_name_index and len(func_name_index[cname]) == 1:
                    target_id = func_name_index[cname][0]

                if target_id and target_id != caller_id:
                    G.add_edge(
                        caller_id,
                        target_id,
                        edge_type="CALLS",
                        lineno=call["lineno"],
                    )

        self.graph = G
        if save:
            self.save_graph()
        logger.info(
            f"[ASTGraph] Indexed {G.number_of_nodes()} nodes and {G.number_of_edges()} edges "
            f"from {self.target_dir}"
        )
        return G

    def save_graph(self) -> None:
        os.makedirs(os.path.dirname(self.graph_path), exist_ok=True)
        payload = nx.node_link_data(self.graph)
        with open(self.graph_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

    def load_or_build_graph(self, rebuild: bool = False) -> nx.DiGraph:
        if not rebuild and os.path.exists(self.graph_path):
            try:
                with open(self.graph_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.graph = nx.node_link_graph(data, directed=True)
                if self.graph.number_of_nodes() > 0:
                    return self.graph
            except Exception as exc:
                logger.warning(f"[ASTGraph] Could not load cached graph ({exc}); rebuilding.")
        return self.build_graph(save=True)

    def _func_nodes(self) -> list[tuple[str, dict[str, Any]]]:
        return [
            (nid, attrs)
            for nid, attrs in self.graph.nodes(data=True)
            if attrs.get("node_type") in {"function", "async_function"}
        ]

    @staticmethod
    def _read_ast_segment(file_path: str, func_name: str, lineno: int | None = None) -> tuple[str, int, int]:
        """Reads `file_path`, locates `func_name` AST node, and extracts exact segment + range."""
        with open(file_path, "r", encoding="utf-8") as f:
            source = f.read()
        tree = ast.parse(source, filename=file_path)

        matched: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
                matched.append(node)

        if not matched:
            return "", 0, 0

        chosen = matched[0]
        if lineno is not None:
            for cand in matched:
                if cand.lineno <= lineno <= (cand.end_lineno or cand.lineno):
                    chosen = cand
                    break

        segment = ast.get_source_segment(source, chosen)
        if not segment:
            lines = source.splitlines()
            end_ln = chosen.end_lineno or chosen.lineno
            segment = "\n".join(lines[chosen.lineno - 1 : end_ln])

        return segment, chosen.lineno, chosen.end_lineno or chosen.lineno

    def extract_traceback_context(
        self,
        raw_logs: str,
        target_file_hint: str = "",
        alert_name: str = "",
    ) -> dict[str, Any]:
        """
        Parses traceback frames (or structured log function references) to pinpoint the
        crashing file, line number, and function, then slices ONLY that function and
        its 1-hop called helper functions via `ast.get_source_segment()`.
        """
        G = self.build_graph(save=True)
        func_nodes = self._func_nodes()
        hint_abs = os.path.normcase(os.path.abspath(target_file_hint)) if target_file_hint else ""

        chosen_node_id: str | None = None
        chosen_attrs: dict[str, Any] = {}
        crash_line: int | None = None

        # 1. Standard Python traceback frame extraction (prefer exact file + func + line, then func name, then line range)
        frames = _TRACEBACK_FRAME_RE.findall(raw_logs or "")
        for frame_file, line_str, frame_func in reversed(frames):
            frame_abs = os.path.normcase(os.path.abspath(frame_file))
            line_no = int(line_str)

            file_matches = [
                (nid, attrs)
                for nid, attrs in func_nodes
                if (
                    os.path.normcase(os.path.abspath(attrs.get("file_path", ""))) == frame_abs
                    or (
                        hint_abs
                        and os.path.normcase(os.path.abspath(attrs.get("file_path", ""))) == hint_abs
                        and os.path.basename(frame_file) == os.path.basename(hint_abs)
                    )
                )
            ]
            # Pass 1: exact name AND line inside range
            for nid, attrs in file_matches:
                if attrs.get("name") == frame_func and attrs.get("lineno", 0) <= line_no <= attrs.get("end_lineno", 0):
                    chosen_node_id, chosen_attrs, crash_line = nid, attrs, line_no
                    break
            if chosen_node_id:
                break
            # Pass 2: exact function name match
            for nid, attrs in file_matches:
                if attrs.get("name") == frame_func:
                    chosen_node_id, chosen_attrs, crash_line = nid, attrs, line_no
                    break
            if chosen_node_id:
                break
            # Pass 3: enclosing line range match
            for nid, attrs in file_matches:
                if attrs.get("lineno", 0) <= line_no <= attrs.get("end_lineno", 0):
                    chosen_node_id, chosen_attrs, crash_line = nid, attrs, line_no
                    break
            if chosen_node_id:
                break

        # 2. Fallback for structured/proactive error logs citing `func_name()`
        if not chosen_node_id and raw_logs:
            # Prefer functions explicitly referenced with `()`
            called_matches = re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", raw_logs)
            candidates = list(dict.fromkeys(called_matches))
            for cand_name in candidates:
                for nid, attrs in func_nodes:
                    node_abs = os.path.normcase(os.path.abspath(attrs.get("file_path", "")))
                    if hint_abs and node_abs != hint_abs:
                        continue
                    if attrs.get("name") == cand_name:
                        chosen_node_id = nid
                        chosen_attrs = attrs
                        crash_line = attrs.get("lineno")
                        break
                if chosen_node_id:
                    break

        # 3. Last-resort match on "Vulnerable line:" snippet against AST function bodies
        if not chosen_node_id and raw_logs:
            vuln_match = re.search(r"Vulnerable line:\s*(.+)", raw_logs)
            if vuln_match:
                snippet = vuln_match.group(1).strip().split("#")[0].strip()
                if snippet:
                    for nid, attrs in func_nodes:
                        fpath = attrs.get("file_path", "")
                        if not fpath or not os.path.exists(fpath):
                            continue
                        seg, _, _ = self._read_ast_segment(fpath, attrs["name"], attrs.get("lineno"))
                        if snippet in seg:
                            chosen_node_id = nid
                            chosen_attrs = attrs
                            crash_line = attrs.get("lineno")
                            break

        if not chosen_node_id:
            return {
                "found": False,
                "target_file": os.path.abspath(target_file_hint) if target_file_hint else "",
                "function_name": "",
                "lineno": 0,
                "end_lineno": 0,
                "crash_line": 0,
                "function_source": "",
                "helpers": [],
                "graph_nodes": G.number_of_nodes(),
                "graph_edges": G.number_of_edges(),
            }

        target_file = chosen_attrs["file_path"]
        func_name = chosen_attrs["name"]
        func_source, lineno, end_lineno = self._read_ast_segment(
            target_file, func_name, crash_line or chosen_attrs.get("lineno")
        )

        # Slice 1-hop called helper functions from NetworkX graph
        helpers: list[dict[str, Any]] = []
        seen_helpers: set[str] = set()
        for succ_id in G.successors(chosen_node_id):
            edge_data = G.get_edge_data(chosen_node_id, succ_id) or {}
            if edge_data.get("edge_type") != "CALLS":
                continue
            if succ_id in seen_helpers:
                continue
            seen_helpers.add(succ_id)
            succ_attrs = G.nodes[succ_id]
            succ_file = succ_attrs.get("file_path", "")
            succ_name = succ_attrs.get("name", "")
            if succ_file and os.path.exists(succ_file) and succ_name:
                h_src, h_start, h_end = self._read_ast_segment(
                    succ_file, succ_name, succ_attrs.get("lineno")
                )
                if h_src:
                    helpers.append({
                        "node_id": succ_id,
                        "name": succ_name,
                        "file_path": succ_file,
                        "lineno": h_start,
                        "end_lineno": h_end,
                        "source": h_src,
                    })

        return {
            "found": True,
            "node_id": chosen_node_id,
            "target_file": target_file,
            "function_name": func_name,
            "lineno": lineno,
            "end_lineno": end_lineno,
            "crash_line": crash_line or lineno,
            "function_source": func_source,
            "helpers": helpers,
            "graph_nodes": G.number_of_nodes(),
            "graph_edges": G.number_of_edges(),
        }


def splice_function_into_source(
    full_source: str,
    func_name: str,
    new_func_source: str,
    lineno_hint: int | None = None,
) -> tuple[str, int, int]:
    """
    Validates `new_func_source` with `ast.parse()`, finds `func_name` in `full_source`,
    and splices the updated function strictly over its `lineno`–`end_lineno` range
    so unrelated functions and decorators remain byte-for-byte untouched.
    """
    dedented_candidate = textwrap.dedent(new_func_source).strip("\n")
    cand_tree = ast.parse(dedented_candidate)

    cand_func_node: ast.FunctionDef | ast.AsyncFunctionDef | None = None
    for node in cand_tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            cand_func_node = node
            break

    if cand_func_node is None:
        raise ValueError(
            f"Candidate patch does not define target function '{func_name}' at top level."
        )

    # Extract only the FunctionDef/AsyncFunctionDef segment (excluding duplicate decorators if LLM echoed them)
    clean_func_segment = ast.get_source_segment(dedented_candidate, cand_func_node)
    if not clean_func_segment:
        cand_lines = dedented_candidate.splitlines()
        clean_func_segment = "\n".join(
            cand_lines[cand_func_node.lineno - 1 : (cand_func_node.end_lineno or cand_func_node.lineno)]
        )

    orig_tree = ast.parse(full_source)
    orig_matches = [
        node for node in ast.walk(orig_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name
    ]
    if not orig_matches:
        raise ValueError(f"Function '{func_name}' not found in target source file.")

    orig_node = orig_matches[0]
    if lineno_hint:
        for cand in orig_matches:
            if cand.lineno <= lineno_hint <= (cand.end_lineno or cand.lineno):
                orig_node = cand
                break

    # Enforce async def / def parity so async FastAPI endpoints cannot become sync
    if type(orig_node) is not type(cand_func_node):
        expected_kw = "async def" if isinstance(orig_node, ast.AsyncFunctionDef) else "def"
        got_kw = "async def" if isinstance(cand_func_node, ast.AsyncFunctionDef) else "def"
        raise ValueError(
            f"Async/sync mismatch for '{func_name}': expected '{expected_kw}', got '{got_kw}'."
        )

    orig_lines = full_source.splitlines(keepends=True)

    orig_args = [a.arg for a in orig_node.args.args]
    cand_args = [a.arg for a in cand_func_node.args.args]
    preserved_header: str | None = None
    if orig_args != cand_args:
        # Preserve trailing/injected parameters (e.g. background_tasks: BackgroundTasks)
        # when Llama 3 kept the leading positional parameters intact.
        if cand_args and len(cand_args) < len(orig_args) and orig_args[: len(cand_args)] == cand_args:
            orig_body_start = orig_node.body[0].lineno if orig_node.body else (orig_node.lineno + 1)
            if orig_body_start > orig_node.lineno and cand_func_node.body:
                orig_header_raw = "".join(orig_lines[orig_node.lineno - 1 : orig_body_start - 1])
                orig_header_dedented = textwrap.dedent(orig_header_raw).rstrip("\r\n")
                cand_lines_all = dedented_candidate.splitlines()
                cand_body_lines = cand_lines_all[
                    cand_func_node.body[0].lineno - 1 : (cand_func_node.end_lineno or len(cand_lines_all))
                ]
                rebuilt = orig_header_dedented + "\n" + "\n".join(cand_body_lines)
                rebuilt_tree = ast.parse(rebuilt)
                rebuilt_node = rebuilt_tree.body[0] if rebuilt_tree.body else None
                if isinstance(rebuilt_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    clean_func_segment = rebuilt
                    preserved_header = func_name
                    logger.info(
                        f"[ASTGraph] Preserved injected parameters {orig_args[len(cand_args):]} on '{func_name}'"
                    )
            if not preserved_header:
                raise ValueError(
                    f"Candidate function '{func_name}' altered parameter signature: "
                    f"expected {orig_args}, got {cand_args}."
                )
        else:
            raise ValueError(
                f"Candidate function '{func_name}' altered parameter signature: "
                f"expected {orig_args}, got {cand_args}."
            )

    # Preserve any new import statements the LLM placed above `def` inside `cand_tree.body`
    # so they are not dropped when splicing only `cand_func_node`.
    orig_imported_names: set[str] = set()
    orig_import_srcs: set[str] = set()
    for n in orig_tree.body:
        if isinstance(n, ast.Import):
            seg = ast.get_source_segment(full_source, n)
            if seg:
                orig_import_srcs.add(seg)
            for al in n.names:
                orig_imported_names.add(al.asname or al.name.split(".")[0])
        elif isinstance(n, ast.ImportFrom):
            seg = ast.get_source_segment(full_source, n)
            if seg:
                orig_import_srcs.add(seg)
            for al in n.names:
                orig_imported_names.add(al.asname or al.name)

    # Strip redundant inner imports of symbols already imported at module top
    # (prevents UnboundLocalError from `import time` in an except branch or invalid `import timezone`)
    seg_lines_clean: list[str] = []
    for raw_ln in clean_func_segment.splitlines():
        m_imp = re.match(r"^\s+import\s+([A-Za-z0-9_,\s]+)$", raw_ln)
        if m_imp:
            mod_tokens = [tok.strip().split(" as ")[-1].strip() for tok in m_imp.group(1).split(",") if tok.strip()]
            if mod_tokens and all(tok in orig_imported_names for tok in mod_tokens):
                continue
        seg_lines_clean.append(raw_ln)
    if seg_lines_clean:
        try:
            ast.parse("\n".join(seg_lines_clean))
            clean_func_segment = "\n".join(seg_lines_clean)
        except SyntaxError:
            pass

    extra_imports: list[str] = []
    for node in cand_tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imp_src = ast.get_source_segment(dedented_candidate, node)
            if imp_src and imp_src.strip() not in orig_import_srcs:
                if isinstance(node, ast.Import) and all(
                    (al.asname or al.name.split(".")[0]) in orig_imported_names for al in node.names
                ):
                    continue
                extra_imports.append(imp_src.strip())

    if extra_imports:
        seg_tree = ast.parse(clean_func_segment)
        seg_fn = seg_tree.body[0]
        if isinstance(seg_fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and seg_fn.body:
            target_stmt = seg_fn.body[0]
            if (
                len(seg_fn.body) > 1
                and isinstance(target_stmt, ast.Expr)
                and isinstance(target_stmt.value, ast.Constant)
                and isinstance(target_stmt.value.value, str)
            ):
                target_stmt = seg_fn.body[1]
            seg_lines = clean_func_segment.splitlines()
            insert_idx = max(1, target_stmt.lineno - 1)
            stmt_line = seg_lines[insert_idx]
            body_indent = stmt_line[: len(stmt_line) - len(stmt_line.lstrip(" \t"))] or "    "
            import_lines = [f"{body_indent}{imp}" for imp in extra_imports]
            clean_func_segment = "\n".join(seg_lines[:insert_idx] + import_lines + seg_lines[insert_idx:])

    start_ln = orig_node.lineno
    end_ln = orig_node.end_lineno or orig_node.lineno

    # Preserve indentation of the original `def` line (handles class methods cleanly)
    def_line = orig_lines[start_ln - 1]
    indent = def_line[: len(def_line) - len(def_line.lstrip(" \t"))]
    line_ending = "\r\n" if def_line.endswith("\r\n") else "\n"

    indented_replacement_lines = [
        (f"{indent}{ln}" if ln.strip() else "") + line_ending
        for ln in clean_func_segment.splitlines()
    ]

    updated_source = "".join(
        orig_lines[: start_ln - 1] + indented_replacement_lines + orig_lines[end_ln:]
    )

    # Final full-file AST sanity check before returning
    ast.parse(updated_source)
    return updated_source, start_ln, end_ln
