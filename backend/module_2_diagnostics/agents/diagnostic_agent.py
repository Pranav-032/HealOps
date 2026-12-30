"""
HealOps Cognitive Diagnostic Agent (GraphRAG + Local Llama 3 + AST Surgical Splicer).

Uses:
  1. AST Dependency Graph & Traceback Extractor (`ASTGraphIndexer`) to isolate ONLY
     the crashing function and its 1-hop called helper functions.
  2. Top-2 ChromaDB RAG context retrieved by `GraphOrchestrator`.
  3. Local `OllamaLLM(model="llama3")` for root-cause analysis and function-level repair.
  4. `ast.parse()` syntax validation + lightweight Llama 3 critic verification on diff.
  5. Strict `lineno`–`end_lineno` AST splicing into the target file (no full-file rewrites,
     no hardcoded `if/elif` patch tables).
"""

from __future__ import annotations

import ast
import difflib
import logging
import os
import re
import textwrap
from typing import Any

from langchain_ollama import OllamaLLM

try:
    from backend.module_2_diagnostics.rag.ast_graph_indexer import (
        ASTGraphIndexer,
        splice_function_into_source,
    )
except ImportError:
    from module_2_diagnostics.rag.ast_graph_indexer import (
        ASTGraphIndexer,
        splice_function_into_source,
    )

logger = logging.getLogger("healops.diagnostics.diagnostic_agent")


class DiagnosticAgent:
    """
    Wraps local Llama 3 (via Ollama) with AST GraphRAG slicing, syntax validation,
    critic diff review, and line-range surgical splicing.
    """

    def __init__(
        self,
        model_name: str = "llama3",
        graph_indexer: ASTGraphIndexer | None = None,
    ):
        self.model_name = model_name
        self.llm = OllamaLLM(
            model=model_name,
            num_ctx=4096,
            temperature=0.1,
            num_predict=1500,
            keep_alive="15m",
        )
        self.graph_indexer = graph_indexer or ASTGraphIndexer()

    # ------------------------------------------------------------------
    # Primary method called by GraphOrchestrator.diagnose_incident_node
    # ------------------------------------------------------------------
    def analyze_incident(
        self,
        alert_name: str,
        container_id: str,
        severity: str,
        raw_logs: str,
        rag_context: list[dict[str, Any]],
        target_file: str = "",
        retrieved_fix_doc: str = "",
        retry_feedback: str = "",
        enable_critic: bool = False,
    ) -> dict[str, Any]:
        """
        Performs GraphRAG + Llama 3 root-cause analysis, generates a function-level
        Python fix, runs AST validation and a critic pass, and splices the repaired
        function cleanly into `target_file`.
        """
        abs_path = self._resolve_target_file(target_file)
        source_code = ""
        if os.path.exists(abs_path):
            with open(abs_path, "r", encoding="utf-8") as f:
                source_code = f.read()
        else:
            logger.warning(f"[DiagnosticAgent] Target file not found: {abs_path}")

        # 1. Extract crashing function + 1-hop dependencies from AST graph
        ast_ctx = self.graph_indexer.extract_traceback_context(
            raw_logs=raw_logs,
            target_file_hint=abs_path,
            alert_name=alert_name,
        )
        if ast_ctx.get("target_file") and os.path.exists(ast_ctx["target_file"]):
            abs_path = ast_ctx["target_file"]
            with open(abs_path, "r", encoding="utf-8") as f:
                source_code = f.read()

        func_name = ast_ctx.get("function_name", "")
        func_source = ast_ctx.get("function_source", "")
        lineno = ast_ctx.get("lineno", 0)
        end_lineno = ast_ctx.get("end_lineno", 0)
        helpers = ast_ctx.get("helpers", [])

        # 2. Format RAG documents (top 2)
        rag_snippets: list[str] = []
        if retrieved_fix_doc:
            rag_snippets.append(f"[Matched Historical Doc]:\n{retrieved_fix_doc[:700]}")
        for i, doc in enumerate(rag_context[:2]):
            content = doc.get("content", "") if isinstance(doc, dict) else str(doc)
            if content and content[:300] not in (retrieved_fix_doc or ""):
                rag_snippets.append(f"[Ref {i+1}]: {content[:500]}")
        rag_text = "\n\n".join(rag_snippets)

        # 3. Format 1-hop helper context
        helper_blocks = []
        for h in helpers[:4]:
            helper_blocks.append(
                f"# Helper {h['name']} ({os.path.basename(h['file_path'])}:{h['lineno']}-{h['end_lineno']})\n"
                f"{h['source'][:900]}"
            )
        helpers_text = "\n\n".join(helper_blocks) if helper_blocks else "None"

        # 4. Summarize available module-level imports + build AST-sliced prompt
        available_imports = self._summarize_module_imports(source_code)
        code_slice = func_source if func_source else source_code[:2500]
        retry_section = (
            f"\nPREVIOUS PATCH ATTEMPT FAILED VERIFICATION:\n{retry_feedback[:1600]}\n"
            "Fix the exact failure above while preserving valid behavior.\n"
            if retry_feedback
            else ""
        )

        prompt = f"""You are an expert Staff Site Reliability Engineer fixing a Python runtime defect.

ALERT: {alert_name}
CONTAINER: {container_id}
SEVERITY: {severity}
TRACEBACK / LOGS:
{raw_logs[:1200]}

RELEVANT SRE KNOWLEDGE BASE (ChromaDB RAG):
{rag_text if rag_text else "No relevant references found."}

TARGET FILE: {abs_path} (lines {lineno}-{end_lineno}, function `{func_name or 'unknown'}`)
MODULE IMPORTS ALREADY AVAILABLE: {available_imports or 'standard library only if imported inside function'}
CRASHING FUNCTION:
```python
{code_slice}
```

1-HOP CALLED HELPER FUNCTIONS (GraphRAG Dependencies):
```python
{helpers_text}
```
{retry_section}
INSTRUCTIONS:
1. Start with `ROOT_CAUSE:` followed by 1-2 concise sentences stating the exact root cause.
2. Provide ONE ```python fenced code block containing ONLY the complete, runnable replacement definition of function `{func_name}` (keep exact `def` or `async def` and full parameter signature; use only imports listed in MODULE IMPORTS ALREADY AVAILABLE or explicitly import inside `{func_name}` if needed; do NOT raise a new unhandled exception such as ValueError when graceful fallback/degradation is expected; guard against `None` values properly — note in Python `d.get('k', {{}})` returns `None` when `d['k']` exists with value `None`, so use `(d.get('k') or {{}})` and `isinstance(..., dict)` checks before `.get()` or subscripting).
3. Do NOT output ellipses (`...`), placeholders, or other unrelated functions."""

        logger.info(
            f"[DiagnosticAgent] Invoking {self.model_name} for '{alert_name}' "
            f"(function={func_name or 'unknown'}, lines={lineno}-{end_lineno}, helpers={len(helpers)})"
        )

        reasoning_chain = [
            f"Alert '{alert_name}' ({severity}) mapped via AST graph ({ast_ctx.get('graph_nodes', 0)} nodes, {ast_ctx.get('graph_edges', 0)} edges).",
            f"Traceback/AST isolated function '{func_name or 'N/A'}' at lines {lineno}-{end_lineno} with {len(helpers)} 1-hop helper(s).",
            f"ChromaDB retrieved {len(rag_context[:2])} document(s) into LLM prompt.",
        ]

        try:
            response = self.llm.invoke(prompt)
        except Exception as exc:
            logger.error(f"[DiagnosticAgent] Ollama invocation failed: {exc}")
            return {
                "root_cause": f"LLM invocation failed for {alert_name}: {exc}",
                "confidence_score": 0.1,
                "action_type": "PATCH_FILE",
                "reasoning_chain": reasoning_chain + [f"Ollama invocation error: {exc}"],
                "remediation_params": {"container_id": container_id, "file_path": abs_path},
                "target_file": abs_path,
                "target_function": func_name,
                "lineno": lineno,
                "end_lineno": end_lineno,
                "proposed_code_fix": None,
                "patched_function_code": None,
            }

        root_cause = self._extract_root_cause(response, alert_name, raw_logs)
        candidate_func = self._extract_fenced_python(response)

        if not candidate_func:
            reasoning_chain.append("Llama 3 did not return a fenced Python code block.")
            return {
                "root_cause": root_cause,
                "confidence_score": 0.25,
                "action_type": "PATCH_FILE",
                "reasoning_chain": reasoning_chain,
                "remediation_params": {"container_id": container_id, "file_path": abs_path},
                "target_file": abs_path,
                "target_function": func_name,
                "lineno": lineno,
                "end_lineno": end_lineno,
                "proposed_code_fix": None,
                "patched_function_code": None,
            }

        # 5. AST parse + completeness check + surgical splice (up to 2 inline self-repairs if needed)
        spliced_full_source: str | None = None
        patched_func_clean = candidate_func
        splice_error: str | None = None

        for attempt in range(3):
            try:
                self._validate_no_placeholders(patched_func_clean)
                patched_func_clean = self._harden_nullable_dict_gets(patched_func_clean, raw_logs)
                if func_name and source_code:
                    spliced_full_source, lineno, end_lineno = splice_function_into_source(
                        full_source=source_code,
                        func_name=func_name,
                        new_func_source=patched_func_clean,
                        lineno_hint=lineno or None,
                    )
                else:
                    ast.parse(patched_func_clean)
                    spliced_full_source = patched_func_clean
                splice_error = None
                break
            except Exception as exc:
                splice_error = str(exc)
                logger.warning(
                    f"[DiagnosticAgent] AST validation/splice attempt {attempt+1} failed: {splice_error}"
                )
                if attempt < 2:
                    fix_prompt = (
                        f"Your previous Python function `{func_name}` failed validation with:\n"
                        f"{splice_error}\n\n"
                        f"Original complete function:\n```python\n{code_slice}\n```\n\n"
                        f"Your previous output:\n```python\n{patched_func_clean}\n```\n\n"
                        f"IMPORTANT: Output the ENTIRE untruncated `{func_name}` definition from `def`/`async def` "
                        f"through its final `return` statement. Never write `...`, `# ...`, or `remains the same`.\n"
                        f"Return ONLY one complete, valid ```python code block defining `{func_name}`."
                    )
                    try:
                        repair_resp = self.llm.invoke(fix_prompt)
                        repaired = self._extract_fenced_python(repair_resp)
                        if repaired:
                            patched_func_clean = repaired
                    except Exception:
                        break

        if splice_error or not spliced_full_source:
            reasoning_chain.append(f"AST validation failed: {splice_error}")
            return {
                "root_cause": root_cause,
                "confidence_score": 0.30,
                "action_type": "PATCH_FILE",
                "reasoning_chain": reasoning_chain,
                "remediation_params": {"container_id": container_id, "file_path": abs_path},
                "target_file": abs_path,
                "target_function": func_name,
                "lineno": lineno,
                "end_lineno": end_lineno,
                "proposed_code_fix": None,
                "patched_function_code": patched_func_clean,
            }

        reasoning_chain.append(
            f"AST syntax verified and spliced into {os.path.basename(abs_path)} lines {lineno}-{end_lineno}."
        )

        # 6. Skip redundant secondary LLM critic pass when ShadowCanarySandbox runs real HTTP probes
        if enable_critic:
            critic_approved, critic_note = self._run_critic_pass(
                func_name=func_name or "target_function",
                original_func=code_slice,
                patched_func=patched_func_clean,
                raw_logs=raw_logs,
            )
            reasoning_chain.append(f"Critic diff review: {critic_note}")
            confidence = 0.92 if critic_approved else 0.55
        else:
            critic_approved = True
            critic_note = "Bypassed redundant LLM critic; deferred directly to isolated ShadowCanarySandbox runtime probes."
            reasoning_chain.append(critic_note)
            confidence = 0.92

        return {
            "root_cause": root_cause,
            "confidence_score": confidence,
            "action_type": "PATCH_FILE",
            "reasoning_chain": reasoning_chain,
            "remediation_params": {
                "container_id": container_id,
                "file_path": abs_path,
                "target_function": func_name,
                "lineno": lineno,
                "end_lineno": end_lineno,
            },
            "target_file": abs_path,
            "target_function": func_name,
            "lineno": lineno,
            "end_lineno": end_lineno,
            "proposed_code_fix": spliced_full_source,
            "patched_function_code": patched_func_clean,
            "critic_approved": critic_approved,
            "critic_note": critic_note,
        }

    # ------------------------------------------------------------------
    # RAG Fast-Path Helper (applies verified retrieved fix via AST splice)
    # ------------------------------------------------------------------
    def apply_retrieved_rag_fix(
        self,
        retrieved_doc_text: str,
        raw_logs: str,
        target_file: str,
        alert_name: str,
    ) -> dict[str, Any] | None:
        """
        Extracts the verified Python fix from an actual retrieved ChromaDB document
        (passing real retrieved content, never empty) and splices the target function
        into the current `target_file` via AST line-range replacement.
        """
        if not retrieved_doc_text or "VERIFIED FIX:" not in retrieved_doc_text:
            return None

        abs_path = self._resolve_target_file(target_file)
        if not os.path.exists(abs_path):
            return None

        with open(abs_path, "r", encoding="utf-8") as f:
            current_source = f.read()

        ast_ctx = self.graph_indexer.extract_traceback_context(
            raw_logs=raw_logs,
            target_file_hint=abs_path,
            alert_name=alert_name,
        )
        func_name = ast_ctx.get("function_name", "")
        lineno = ast_ctx.get("lineno", 0)
        if not func_name:
            return None

        verified_section = retrieved_doc_text.split("VERIFIED FIX:", 1)[1].strip()
        if len(verified_section) > 4500 or 'if __name__ == "__main__"' in verified_section:
            logger.warning("[RAG Fast-Path] Skipping polluted/full-file retrieved document.")
            return None
        fenced = self._extract_fenced_python(verified_section)
        retrieved_code = fenced if fenced else verified_section

        # Parse retrieved code and locate the matching function definition
        try:
            cand_tree = ast.parse(textwrap.dedent(retrieved_code))
        except SyntaxError:
            return None

        matched_seg = None
        for node in ast.walk(cand_tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
                matched_seg = ast.get_source_segment(textwrap.dedent(retrieved_code), node)
                if matched_seg:
                    break

        if not matched_seg:
            return None

        try:
            spliced_source, start_ln, end_ln = splice_function_into_source(
                full_source=current_source,
                func_name=func_name,
                new_func_source=matched_seg,
                lineno_hint=lineno or None,
            )
        except Exception as exc:
            logger.warning(f"[RAG Fast-Path] AST splice failed: {exc}")
            return None

        return {
            "root_cause": f"⚡ [RAG Knowledge Base Match]: Verified pattern for {alert_name} applied to `{func_name}` (lines {start_ln}-{end_ln}).",
            "confidence_score": 0.96,
            "action_type": "PATCH_FILE",
            "target_file": abs_path,
            "target_function": func_name,
            "lineno": start_ln,
            "end_lineno": end_ln,
            "proposed_code_fix": spliced_source,
            "patched_function_code": matched_seg,
            "remediation_params": {"file_path": abs_path, "target_function": func_name},
        }

    # ------------------------------------------------------------------
    # Legacy entry point (kept for backward compatibility)
    # ------------------------------------------------------------------
    def analyze_incident_and_generate_fix(self, alert_data: dict) -> dict:
        return self.analyze_incident(
            alert_name=alert_data.get("alert_type", "UnknownAlert"),
            container_id=alert_data.get("container_id", "unknown"),
            severity=alert_data.get("severity", "CRITICAL"),
            raw_logs=alert_data.get("logs", ""),
            rag_context=[],
            target_file=alert_data.get("target_file", ""),
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _resolve_target_file(target_file: str) -> str:
        resolved = target_file or os.path.join("target_app_3", "main.py")
        abs_path = os.path.abspath(resolved)
        if not os.path.exists(abs_path):
            alt_path = os.path.normpath(
                os.path.join(os.path.dirname(__file__), "..", "..", "..", "target_app_3", "main.py")
            )
            if os.path.exists(alt_path):
                abs_path = alt_path
        return abs_path

    @staticmethod
    def _validate_no_placeholders(code: str) -> None:
        """Rejects LLM outputs that abbreviate code with ellipses or `# ... remains the same` comments."""
        if not code or not code.strip():
            raise ValueError("Empty code block returned.")
        lowered = code.lower()
        for marker in (
            "remains the same",
            "rest of the function",
            "# ...",
            "#...",
            "omitted for brevity",
            "unchanged code",
        ):
            if marker in lowered:
                raise ValueError(
                    f"Truncated placeholder '{marker}' detected — must output full runnable function body."
                )
        tree = ast.parse(textwrap.dedent(code).strip("\n"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and node.value is Ellipsis:
                raise ValueError("Ellipsis literal (`...`) detected — must output complete function body.")

    @staticmethod
    def _harden_nullable_dict_gets(code: str, raw_logs: str = "") -> str:
        """
        When logs indicate a NoneType/KeyError dictionary crash, rewrites `.get(key, {})`
        (including chained calls like `a.get('x', {}).get('y', {})`) into
        `(expr.get(key) or {})` so a key mapping to `None` never causes `AttributeError`.
        """
        lower_logs = (raw_logs or "").lower()
        if "nonetype" not in lower_logs and "is none" not in lower_logs and "keyerror" not in lower_logs:
            return code

        pattern = re.compile(r"\.get\(\s*(['\"][A-Za-z0-9_]+['\"])\s*,\s*\{\s*\}\s*\)(?!\s*or\b)")
        updated = code
        for _ in range(6):
            m = pattern.search(updated)
            if not m:
                break
            dot_idx = m.start()
            # Walk left over receiver expression (`name`, `a['b']`, `(a.get(...) or {})`, etc.)
            i = dot_idx - 1
            depth_paren = 0
            depth_brack = 0
            while i >= 0:
                ch = updated[i]
                if ch == ")":
                    depth_paren += 1
                elif ch == "(":
                    if depth_paren == 0:
                        break
                    depth_paren -= 1
                elif ch == "]":
                    depth_brack += 1
                elif ch == "[":
                    if depth_brack == 0:
                        break
                    depth_brack -= 1
                elif depth_paren == 0 and depth_brack == 0 and not (ch.isalnum() or ch in "_."):
                    break
                i -= 1
            recv_start = i + 1
            receiver = updated[recv_start:dot_idx]
            if not receiver:
                break
            replacement = f"({receiver}.get({m.group(1)}) or {{}})"
            updated = updated[:recv_start] + replacement + updated[m.end():]
        try:
            ast.parse(textwrap.dedent(updated).strip("\n"))
            return updated
        except SyntaxError:
            return code

    @staticmethod
    def _extract_fenced_python(response: str) -> str:
        """Extracts the primary Python code block from an LLM response."""
        matches = re.findall(r"```(?:python)?\s*(.*?)```", response or "", re.DOTALL | re.IGNORECASE)
        if not matches:
            return ""
        # Pick the block containing a `def ` or `async def ` if multiple exist
        for blk in matches:
            if re.search(r"^\s*(?:async\s+)?def\s+", blk, re.MULTILINE):
                return blk.strip("\n")
        return matches[0].strip("\n")

    @staticmethod
    def _summarize_module_imports(source_code: str) -> str:
        """Extracts top-level imported symbols so the LLM knows what is already imported."""
        if not source_code:
            return ""
        try:
            tree = ast.parse(source_code)
        except SyntaxError:
            return ""
        names: list[str] = []
        seen: set[str] = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    label = alias.asname or alias.name.split(".")[0]
                    if label not in seen:
                        seen.add(label)
                        names.append(label)
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    label = alias.asname or alias.name
                    if label != "*" and label not in seen:
                        seen.add(label)
                        names.append(label)
        return ", ".join(names[:40])

    @staticmethod
    def _extract_root_cause(response: str, alert_name: str = "", raw_logs: str = "") -> str:
        """Extracts the root-cause prose from Llama 3's response."""
        if response:
            text_before_code = response.split("```", 1)[0].strip()
            text_before_code = re.sub(r"^ROOT_CAUSE:\s*", "", text_before_code, flags=re.IGNORECASE).strip()
            lines = [
                ln.strip()
                for ln in text_before_code.splitlines()
                if ln.strip() and not ln.strip().lower().startswith(("here is", "instructions"))
            ]
            cleaned = " ".join(lines[:3]).strip()
            if len(cleaned) > 20:
                return cleaned
        first_log = (raw_logs or "").strip().splitlines()[0] if raw_logs else ""
        return f"Incident '{alert_name}' detected: {first_log[:180]}"

    def _run_critic_pass(
        self,
        func_name: str,
        original_func: str,
        patched_func: str,
        raw_logs: str,
    ) -> tuple[bool, str]:
        """Lightweight Llama 3 critic reviewing the unified diff before Canary."""
        diff_lines = list(
            difflib.unified_diff(
                original_func.splitlines(),
                patched_func.splitlines(),
                fromfile=f"{func_name} (before)",
                tofile=f"{func_name} (after)",
                lineterm="",
            )
        )
        diff_text = "\n".join(diff_lines[:80])
        if not diff_text.strip():
            return False, "REJECT: Patch produced no code diff against original function."

        critic_prompt = f"""You are a senior code reviewer verifying an autonomous production bug fix.

ERROR LOGS:
{raw_logs[:500]}

UNIFIED DIFF FOR `{func_name}`:
```diff
{diff_text}
```

Does this diff safely fix the error without breaking valid inputs or introducing syntax/runtime bugs (check for Python traps like `d.get('k', {{}})` returning `None` when the key maps to `None`, division by zero, missing `await`, or altered signatures)?
Reply on the first line with either:
VERDICT: APPROVE - <one brief sentence>
or
VERDICT: REJECT - <one brief sentence explaining what is wrong>"""

        try:
            verdict_text = (self.llm.invoke(critic_prompt) or "").strip()
            first_line = verdict_text.splitlines()[0].strip() if verdict_text else ""
            if "REJECT" in first_line.upper():
                return False, first_line
            return True, first_line or "APPROVE - Critic verified diff safety."
        except Exception as exc:
            logger.warning(f"[DiagnosticAgent] Critic call failed ({exc}); deferring to Canary.")
            return True, f"Critic bypassed on error ({exc}); deferred to Canary gate."
