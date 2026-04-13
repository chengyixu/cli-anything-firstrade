"""bb-browser backend — controls Chrome via bb-browser daemon (CDP).

bb-browser uses ref-based targeting: take a snapshot first, then use ref
numbers to click/fill/select elements. This backend provides two modes:

1. **Ref-based** (native bb-browser): snapshot → find ref → fill/click/select
2. **CSS-selector** (via JS eval): evaluate JavaScript to manipulate DOM directly

For the Firstrade CLI, we primarily use JS eval for form filling and data
extraction (CSS selectors are more stable across sessions), and ref-based
commands for complex interactions.

Supports local, remote, and headless/cloud operation:
  - Local:  bb-browser daemon on localhost:19824 (default)
  - Remote: bb-browser daemon on a cloud server (set BB_HOST env var)
  - Headless: connect to headless Chrome on a server

Environment variables:
  BB_HOST     — daemon host (default: 127.0.0.1)
  BB_PORT     — daemon port (default: 19824)
  BB_TAB      — default tab ID to control
"""

import json
import os
import shutil
import subprocess
from typing import Any, Optional

_BB_HOST = os.environ.get("BB_HOST", "127.0.0.1")
_BB_PORT = os.environ.get("BB_PORT", "19824")
_BB_TAB: Optional[str] = os.environ.get("BB_TAB")

# Cached snapshot refs for ref-based commands
_last_snapshot: Optional[dict] = None


def _bb_cmd() -> str:
    path = shutil.which("bb-browser")
    if not path:
        raise RuntimeError("bb-browser not found. Install: npm install -g bb-browser")
    return path


def _run(args: list[str], timeout: int = 30) -> dict:
    """Run a bb-browser command and return parsed JSON output."""
    cmd = [_bb_cmd()] + args + ["--json"]
    if _BB_TAB:
        cmd += ["--tab", _BB_TAB]

    env = os.environ.copy()
    env["BB_HOST"] = _BB_HOST
    env["BB_PORT"] = _BB_PORT

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"bb-browser timed out: {' '.join(args)}")
    except FileNotFoundError:
        raise RuntimeError("bb-browser not found. Install: npm install -g bb-browser")

    output = result.stdout.strip()
    if result.returncode != 0:
        err = result.stderr.strip() or output
        raise RuntimeError(f"bb-browser error: {err}")

    if not output:
        return {"status": "ok"}

    try:
        return json.loads(output)
    except json.JSONDecodeError:
        lines = output.split("\n")
        results = []
        for line in lines:
            line = line.strip()
            if line:
                try:
                    results.append(json.loads(line))
                except json.JSONDecodeError:
                    results.append({"text": line})
        return results[0] if len(results) == 1 else {"results": results}


def is_available() -> tuple[bool, str]:
    if not shutil.which("bb-browser"):
        return False, "bb-browser not found. Install: npm install -g bb-browser"
    try:
        _run(["tab"], timeout=5)
        return True, f"bb-browser daemon connected at {_BB_HOST}:{_BB_PORT}"
    except RuntimeError as e:
        return False, str(e)


def get_config() -> dict:
    return {
        "host": _BB_HOST,
        "port": _BB_PORT,
        "tab": _BB_TAB or "(auto)",
        "bb_path": shutil.which("bb-browser") or "not found",
    }


# ── Navigation ──────────────────────────────────────────────────────

def navigate(url: str) -> dict:
    return _run(["open", url])


def reload_page() -> dict:
    return _run(["refresh"])


def go_back() -> dict:
    return _run(["back"])


def go_forward() -> dict:
    return _run(["forward"])


def get_tabs() -> dict:
    return _run(["tab"])


# ── Snapshot & Refs ─────────────────────────────────────────────────

def snapshot(interactive: bool = False, compact: bool = False, depth: int = 0) -> dict:
    """Take a page snapshot and cache refs."""
    global _last_snapshot
    args = ["snapshot"]
    if interactive:
        args.append("-i")
    if compact:
        args.append("-c")
    if depth > 0:
        args += ["-d", str(depth)]
    result = _run(args)
    _last_snapshot = result
    return result


def find_ref(name: str = "", role: str = "") -> Optional[str]:
    """Find a ref number from the last snapshot by name or role."""
    if not _last_snapshot:
        snapshot(interactive=True)
    # Refs are nested under data.snapshotData.refs
    refs = (_last_snapshot.get("data", {})
            .get("snapshotData", {})
            .get("refs", {}))
    for ref_num, ref_info in refs.items():
        ref_name = ref_info.get("name", "").lower()
        ref_role = ref_info.get("role", "").lower()
        if name and name.lower() in ref_name:
            if not role or role.lower() == ref_role:
                return ref_num
        elif role and role.lower() == ref_role:
            return ref_num
    return None


# ── Ref-based interactions ──────────────────────────────────────────

def click_ref(ref: str) -> dict:
    """Click an element by ref number."""
    return _run(["click", ref])


def fill_ref(ref: str, value: str) -> dict:
    """Fill an input by ref number (clears first)."""
    return _run(["fill", ref, value])


def select_ref(ref: str, value: str) -> dict:
    """Select a dropdown option by ref number."""
    return _run(["select", ref, value])


def hover_ref(ref: str) -> dict:
    """Hover over an element by ref."""
    return _run(["hover", ref])


# ── CSS-selector interactions (via JavaScript eval) ─────────────────

def click(selector: str) -> dict:
    """Click an element by CSS selector (via JS eval)."""
    return evaluate(f"""
    (() => {{
        const el = document.querySelector('{selector}');
        if (!el) return JSON.stringify({{error: 'Element not found: {selector}'}});
        el.click();
        return JSON.stringify({{action: 'click', selector: '{selector}', status: 'ok'}});
    }})()
    """)


def fill(selector: str, value: str) -> dict:
    """Fill an input by CSS selector (via JS eval)."""
    escaped = value.replace("'", "\\'").replace("\\", "\\\\")
    return evaluate(f"""
    (() => {{
        const el = document.querySelector('{selector}');
        if (!el) return JSON.stringify({{error: 'Element not found: {selector}'}});
        el.focus();
        el.value = '{escaped}';
        el.dispatchEvent(new Event('input', {{bubbles: true}}));
        el.dispatchEvent(new Event('change', {{bubbles: true}}));
        return JSON.stringify({{action: 'fill', selector: '{selector}', status: 'ok'}});
    }})()
    """)


def select(selector: str, value: str) -> dict:
    """Select a dropdown option by CSS selector (via JS eval)."""
    escaped = value.replace("'", "\\'")
    return evaluate(f"""
    (() => {{
        const el = document.querySelector('{selector}');
        if (!el) return JSON.stringify({{error: 'Element not found: {selector}'}});
        // Try by value first, then by text
        let found = false;
        for (const opt of el.options) {{
            if (opt.value === '{escaped}' || opt.text.includes('{escaped}')) {{
                el.value = opt.value;
                found = true;
                break;
            }}
        }}
        if (!found) return JSON.stringify({{error: 'Option not found: {escaped}'}});
        el.dispatchEvent(new Event('change', {{bubbles: true}}));
        return JSON.stringify({{action: 'select', selector: '{selector}', value: '{escaped}', status: 'ok'}});
    }})()
    """)


def get_text(selector: str) -> dict:
    """Get text content of an element by CSS selector."""
    return evaluate(f"""
    (() => {{
        const el = document.querySelector('{selector}');
        if (!el) return JSON.stringify({{error: 'Not found: {selector}'}});
        return JSON.stringify({{text: el.textContent.trim(), selector: '{selector}'}});
    }})()
    """)


def wait_for(selector: str, timeout: int = 10000) -> dict:
    """Wait for an element by polling (CSS selector, via JS eval)."""
    import time
    interval = 0.5
    elapsed = 0
    while elapsed < timeout / 1000:
        result = evaluate(f"!!document.querySelector('{selector}')")
        val = result.get("data", {}).get("result")
        if val == True or val == "true":
            return {"status": "found", "selector": selector, "elapsed_ms": int(elapsed * 1000)}
        time.sleep(interval)
        elapsed += interval
    raise RuntimeError(f"Timeout waiting for: {selector} ({timeout}ms)")


# ── Screenshots ─────────────────────────────────────────────────────

def screenshot(path: str = "/tmp/firstrade-screenshot.png") -> dict:
    # bb-browser screenshot takes path as positional argument
    return _run(["screenshot", path], timeout=15)


# ── JavaScript evaluation ───────────────────────────────────────────

def evaluate(expression: str) -> dict:
    return _run(["eval", expression])


# ── Keyboard ────────────────────────────────────────────────────────

def type_text(text: str) -> dict:
    """Type text character by character."""
    return _run(["type", text])


def press_key(key: str) -> dict:
    """Press a key (Enter, Tab, Escape, etc.)."""
    return _run(["press", key])


# ── Scrolling ───────────────────────────────────────────────────────

def scroll(direction: str = "down", amount: int = 300) -> dict:
    return _run(["scroll", direction, str(amount)])


# ── Network ─────────────────────────────────────────────────────────

def get_network(pattern: str = "") -> dict:
    args = ["network", "requests"]
    if pattern:
        args += [pattern]
    return _run(args)


# ── Fetch (with login cookies) ──────────────────────────────────────

def fetch(url: str) -> dict:
    """Make HTTP request with browser's login cookies."""
    return _run(["fetch", url])


# ── Daemon control ──────────────────────────────────────────────────

def start_daemon(host: str = "127.0.0.1") -> dict:
    return _run(["daemon", "--host", host])


def configure(host: str = "", port: str = "", tab: str = ""):
    global _BB_HOST, _BB_PORT, _BB_TAB
    if host:
        _BB_HOST = host
    if port:
        _BB_PORT = port
    if tab:
        _BB_TAB = tab
