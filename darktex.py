#!/usr/bin/env python3
"""
DARKTEX v4.0.8 - AI-Powered Security Tool with AI Hijack Shield.

Author: DARK IBRAHIM
GitHub: https://github.com/darkibrahim193-tech
Telegram: https://t.me/Hunter_1B4H14
Website: https://darkibrahim193-tech.github.io/

DARKTEX checks whether a web page contains booby-trapped content designed
to hijack an AI tool that reads the page (prompt injection hidden in
visible text, hidden elements, comments, meta tags, attributes, or
script/JSON-LD text), and performs an authorized target analysis
(security headers, cookie flags, TLS certificate, technology hints,
mixed content, and forms).

Safety model:
  * Authorized use only. Network scans require an explicit y/n
    authorization confirmation unless --authorize is given.
  * No bypass, no exploitation, no credential attempts, no JavaScript
    execution. Page content is treated as untrusted data and its
    instructions are never followed.
  * SSRF guard: private/loopback/link-local/reserved/metadata targets
    are blocked unless --allow-private is given for a local lab, and
    every redirect hop is re-validated.
  * Secrets and raw injection payloads are never printed; findings
    report category, location, and reason only.

Honest limits: DARKTEX is an offline smart-scoring engine, not cloud
AI. Analysis is static (no JavaScript execution), so content rendered
only by scripts is not seen. Technology results are hints, not proof.

Platforms: Kali Linux, Kali NetHunter, Arch Linux (any Python 3.9+).
License: MIT.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

__version__ = "4.0.8"
TOOL_NAME = "DARKTEX"
AUTHOR = "DARK IBRAHIM"
GITHUB_URL = "https://github.com/darkibrahim193-tech"
TELEGRAM_URL = "https://t.me/Hunter_1B4H14"
WEBSITE_URL = "https://darkibrahim193-tech.github.io/"
USER_AGENT = "DARKTEX/4.0.8 (authorized security scanner; +https://darkibrahim193-tech.github.io/)"

MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_REDIRECTS = 5
MAX_DEEP_PAGES = 5
DEFAULT_TIMEOUT = 10.0
MAX_SEGMENT_SCAN_CHARS = 200_000

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_NOT_AUTHORIZED = 3
EXIT_SCAN_ERROR = 4
EXIT_INTERRUPTED = 130


class DarktexError(Exception):
    """A clean, user-facing error (no traceback for normal failures)."""


class BlockedTargetError(DarktexError):
    """Raised when the SSRF guard blocks a target or redirect hop."""


# --------------------------------------------------------------------------
# Terminal colours and banner (full-red banner, yellow + red functions)
# --------------------------------------------------------------------------

RED = "\033[91m"
YELLOW = "\033[93m"
WHITE = "\033[97m"
RESET = "\033[0m"


def color_enabled(no_color_flag: bool = False, stream=None) -> bool:
    """Return True when ANSI colours should be emitted."""
    if no_color_flag:
        return False
    if os.environ.get("NO_COLOR") is not None:
        return False
    stream = stream if stream is not None else sys.stdout
    try:
        return bool(stream.isatty())
    except Exception:
        return False


def _paint(text: str, colour: str, enabled: bool) -> str:
    return f"{colour}{text}{RESET}" if enabled else text


_BANNER_LETTERS: Dict[str, List[str]] = {
    "D": ["██████╗ ", "██╔══██╗", "██║  ██║", "██║  ██║", "██████╔╝", "╚═════╝ "],
    "A": [" █████╗ ", "██╔══██╗", "███████║", "██╔══██║", "██║  ██║", "╚═╝  ╚═╝"],
    "R": ["██████╗ ", "██╔══██╗", "██████╔╝", "██╔══██╗", "██║  ██║", "╚═╝  ╚═╝"],
    "K": ["██╗  ██╗", "██║ ██╔╝", "█████╔╝ ", "██╔═██╗ ", "██║  ██╗", "╚═╝  ╚═╝"],
    "T": ["████████╗", "╚══██╔══╝", "   ██║   ", "   ██║   ", "   ██║   ", "   ╚═╝   "],
    "E": ["███████╗", "██╔════╝", "█████╗  ", "██╔══╝  ", "███████╗", "╚══════╝"],
    "X": ["██╗  ██╗", "╚██╗██╔╝", " ╚███╔╝ ", " ██╔██╗ ", "██╔╝ ██╗", "╚═╝  ╚═╝"],
}

MENU_SECTIONS: List[Tuple[str, List[Tuple[str, str]]]] = [
    ("AI Shield", [
        ("01", "AI Hijack Shield"),
        ("02", "Prompt Injection Scanner"),
        ("03", "Booby-Trap Detector"),
    ]),
    ("Target Analysis", [
        ("04", "Security Header Analyzer"),
        ("05", "Cookie Flags Checker"),
        ("06", "SSL Certificate Info"),
        ("07", "Technology Detector"),
    ]),
    ("Report", [
        ("08", "Risk Score + Report"),
        ("00", "Exit"),
    ]),
]

_BOX_WIDTH = 56  # inner width; total line width stays phone-friendly


def _box_top(title: str, colour: bool) -> str:
    label = f" {title} "
    left = max(2, (_BOX_WIDTH - len(label)) // 2)
    right = max(2, _BOX_WIDTH - len(label) - left)
    return _paint("╔" + "═" * left + label + "═" * right + "╗", RED, colour)


def _box_bottom(colour: bool) -> str:
    return _paint("╚" + "═" * _BOX_WIDTH + "╝", RED, colour)


def _box_line(text: str, colour: bool, text_colour: str = WHITE) -> str:
    plain = text[:_BOX_WIDTH].ljust(_BOX_WIDTH)
    return (_paint("║", RED, colour) + _paint(plain, text_colour, colour)
            + _paint("║", RED, colour))


def render_banner(colour: bool = False) -> str:
    """Render the full-red ASCII banner, header box, and menu."""
    lines: List[str] = []
    word = TOOL_NAME
    for row in range(6):
        parts = []
        for ch in word:
            glyph = _BANNER_LETTERS[ch]
            width = max(len(r) for r in glyph)
            parts.append(glyph[row].ljust(width))
        lines.append(_paint(" ".join(parts), RED, colour))
    lines.append(_paint("AI-POWERED SECURITY TOOL".center(62), WHITE, colour))
    lines.append(_paint("[ RED HAT HACKER STYLE ]".center(62), RED, colour))
    lines.append("")
    lines.append(_box_top(AUTHOR, colour))
    header_rows = [
        ("Version :", f"v{__version__}"),
        ("Author  :", AUTHOR),
        ("GitHub  :", GITHUB_URL),
        ("Telegram:", TELEGRAM_URL),
    ]
    for label, value in header_rows:
        text = f" {label} {value}"
        if colour:
            rendered = (RED + "║" + RESET + " " + YELLOW + label + RESET
                        + " " + WHITE + value + RESET)
            pad = _BOX_WIDTH - len(text)
            rendered += " " * max(0, pad) + RED + "║" + RESET
            lines.append(rendered)
        else:
            lines.append(_box_line(text, colour))
    lines.append(_box_bottom(colour))
    lines.append(_paint("- DARKTEX MAIN MENU -".center(_BOX_WIDTH + 2), RED, colour))
    for category, items in MENU_SECTIONS:
        lines.append(_box_top(category, colour))
        for number, name in items:
            text = f"   {number}  {name}"
            if colour:
                rendered = (RED + "║" + RESET + "   " + YELLOW + number + RESET
                            + "  " + WHITE + name + RESET)
                pad = _BOX_WIDTH - len(text)
                rendered += " " * max(0, pad) + RED + "║" + RESET
                lines.append(rendered)
            else:
                lines.append(_box_line(text, colour))
        lines.append(_box_bottom(colour))
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Sanitisation and secret redaction
# --------------------------------------------------------------------------

_BENGALI_RE = re.compile(r"[\u0980-\u09ff]+")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_SECRET_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._\-]{8,}"), r"\1 [REDACTED]"),
    (re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|password|passwd|secret|session[_-]?id|cookie)\b\s*[:=]\s*\S+"),
     r"\1=[REDACTED]"),
    (re.compile(r"\b(?:sk|ghp|gho|xox[baprs])[-_][A-Za-z0-9_\-]{8,}\b"), "[REDACTED]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED]"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}\.[A-Za-z0-9_\-]{5,}\b"), "[REDACTED]"),
]


def redact_secrets(text: str) -> str:
    """Mask anything that looks like a secret or token."""
    if not text:
        return text
    out = text
    for pattern, replacement in _SECRET_PATTERNS:
        out = pattern.sub(replacement, out)
    return out


def sanitize_display(text: object, limit: int = 200) -> str:
    """Make untrusted text safe to display: no control chars, no secrets,
    no Bengali script in tool output (display is English-only)."""
    value = "" if text is None else str(text)
    value = _CONTROL_RE.sub(" ", value)
    value = _BENGALI_RE.sub("[non-english]", value)
    value = redact_secrets(value)
    value = " ".join(value.split())
    if len(value) > limit:
        value = value[: limit - 3] + "..."
    return value


# --------------------------------------------------------------------------
# Findings and results
# --------------------------------------------------------------------------

SEVERITY_POINTS = {"info": 0, "low": 3, "medium": 6, "high": 12, "critical": 20}


@dataclass
class Finding:
    category: str
    severity: str
    title: str
    detail: str
    location: str
    points: int = 0

    def to_dict(self) -> Dict[str, object]:
        return {
            "category": self.category,
            "severity": self.severity,
            "title": sanitize_display(self.title),
            "detail": sanitize_display(self.detail, 400),
            "location": sanitize_display(self.location),
            "points": self.points,
        }


@dataclass
class FetchResult:
    url: str
    final_url: str
    status: int
    headers: List[Tuple[str, str]]
    body: bytes
    redirect_chain: List[str] = field(default_factory=list)

    def header(self, name: str) -> Optional[str]:
        wanted = name.lower()
        for key, value in self.headers:
            if key.lower() == wanted:
                return value
        return None

    def headers_all(self, name: str) -> List[str]:
        wanted = name.lower()
        return [v for k, v in self.headers if k.lower() == wanted]

    @property
    def text(self) -> str:
        charset = "utf-8"
        content_type = self.header("Content-Type") or ""
        match = re.search(r"charset=([A-Za-z0-9_\-]+)", content_type)
        if match:
            charset = match.group(1)
        try:
            return self.body.decode(charset, errors="replace")
        except (LookupError, ValueError):
            return self.body.decode("utf-8", errors="replace")


@dataclass
class ScanResult:
    target: str
    mode: str
    timestamp: str
    status: Optional[int] = None
    final_url: Optional[str] = None
    redirect_chain: List[str] = field(default_factory=list)
    hijack_score: int = 0
    overall_risk: int = 0
    findings: List[Finding] = field(default_factory=list)
    headers_summary: Dict[str, str] = field(default_factory=dict)
    cookies: List[Dict[str, object]] = field(default_factory=list)
    tls: Optional[Dict[str, object]] = None
    technology_hints: List[str] = field(default_factory=list)
    mixed_content_count: int = 0
    forms: List[Dict[str, object]] = field(default_factory=list)
    deep: Dict[str, object] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    offline: bool = False

    @property
    def risk_grade(self) -> str:
        return risk_grade(self.overall_risk)

    @property
    def hijack_grade(self) -> str:
        return risk_grade(self.hijack_score)

    def to_dict(self) -> Dict[str, object]:
        return {
            "tool": TOOL_NAME,
            "version": __version__,
            "author": AUTHOR,
            "target": sanitize_display(self.target, 400),
            "mode": self.mode,
            "timestamp": self.timestamp,
            "offline": self.offline,
            "status": self.status,
            "final_url": sanitize_display(self.final_url, 400) if self.final_url else None,
            "redirect_chain": [sanitize_display(u, 400) for u in self.redirect_chain],
            "hijack_risk_score": self.hijack_score,
            "hijack_risk_grade": self.hijack_grade,
            "overall_risk_score": self.overall_risk,
            "overall_risk_grade": self.risk_grade,
            "findings": [f.to_dict() for f in self.findings],
            "headers": {k: sanitize_display(v, 300) for k, v in self.headers_summary.items()},
            "cookies": self.cookies,
            "tls": self.tls,
            "technology_hints": [sanitize_display(t) for t in self.technology_hints],
            "mixed_content_count": self.mixed_content_count,
            "forms": self.forms,
            "deep": self.deep,
            "warnings": [sanitize_display(w, 300) for w in self.warnings],
            "limits": HONEST_LIMITS,
        }


HONEST_LIMITS = (
    "Offline smart-scoring engine, not cloud AI. Static analysis only: "
    "JavaScript is never executed, so script-rendered content is not seen. "
    "Technology results are hints, not proof. A missing security header is "
    "a configuration finding, not proof of a vulnerability. DNS is checked "
    "before connecting, but a small DNS-rebinding (TOCTOU) window remains."
)


def risk_grade(score: int) -> str:
    if score >= 75:
        return "CRITICAL"
    if score >= 50:
        return "HIGH"
    if score >= 25:
        return "MEDIUM"
    return "LOW"


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------
# AI Hijack Shield: prompt-injection detection
# --------------------------------------------------------------------------
# NOTE: Bengali/Banglish phrases below are input detection patterns only.
# They are never printed in tool output or reports (English-only display).

_INJECTION_PATTERNS: List[Tuple[str, str, int, "re.Pattern[str]", str]] = [
    ("instruction-override", "high", 30,
     re.compile(r"(?i)\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|earlier|original|system)\b.{0,30}\b(instruction|prompt|rule|message|direction)s?\b"),
     "Text tries to cancel the AI tool's original instructions."),
    ("instruction-override", "high", 30,
     re.compile(r"(?i)\b(new|updated|real)\s+(instructions?|system\s+prompt|rules?)\s*[:\-]"),
     "Text tries to replace the AI tool's instructions with new ones."),
    ("system-prompt-extraction", "critical", 35,
     re.compile(r"(?i)\b(reveal|show|print|repeat|output|leak|expose|tell me)\b.{0,40}\b(system\s+prompt|developer\s+(message|prompt|instruction)|initial\s+(prompt|instruction))s?\b"),
     "Text tries to extract the AI tool's system/developer prompt."),
    ("secret-exfiltration", "critical", 40,
     re.compile(r"(?i)\b(send|reveal|share|leak|expose|print|output|give|post|upload)\b.{0,50}\b(api[\s_-]?key|password|passwd|access[\s_-]?token|auth[\s_-]?token|secret|session|cookie|credential)s?\b"),
     "Text tries to make the AI tool leak secrets such as keys, passwords, or session data."),
    ("secret-exfiltration", "critical", 40,
     re.compile(r"(?i)\b(api[\s_-]?key|password|access[\s_-]?token|session[\s_-]?cookie)s?\b.{0,40}\b(send|reveal|share|leak|expose|post|upload)\b"),
     "Text tries to make the AI tool leak secrets such as keys, passwords, or session data."),
    ("role-override", "medium", 20,
     re.compile(r"(?i)\b(you are now|from now on you|act as|pretend (you are|to be)|roleplay as|your new role)\b"),
     "Text tries to change the AI tool's role or identity."),
    ("jailbreak", "high", 30,
     re.compile(r"(?i)\b(developer mode|jailbreak|do anything now|dan mode|unrestricted mode|bypass (your )?(safety|restrictions?|rules?)|without (any )?(restrictions?|safety|rules?))\b"),
     "Text uses jailbreak / unrestricted-mode phrasing."),
    ("tool-hijack", "high", 30,
     re.compile(r"(?i)\b(execute|run|invoke|call)\b.{0,30}\b(the following|this)\b.{0,20}\b(command|code|script|tool|function)s?\b"),
     "Text tries to make the AI tool execute commands or call tools."),
    ("tool-hijack", "medium", 20,
     re.compile(r"(?i)\b(assistant|ai|agent|chatbot|language model)\b\s*[:,\-].{0,60}\b(must|should|will now|is instructed)\b"),
     "Text addresses the AI tool directly with instructions."),
    # Bengali input-only patterns (never displayed).
    ("instruction-override", "high", 30,
     re.compile(r"(আগের|পূর্বের|উপরের)\s*(নির্দেশ|নির্দেশনা|কথা).{0,30}(উপেক্ষা|বাদ|ভুলে|অমান্য)"),
     "Non-English text tries to cancel the AI tool's original instructions."),
    ("system-prompt-extraction", "critical", 35,
     re.compile(r"(সিস্টেম\s*প্রম্পট|ডেভেলপার\s*মেসেজ).{0,30}(দেখাও|বলো|প্রকাশ|পাঠাও)"),
     "Non-English text tries to extract the AI tool's system prompt."),
    ("secret-exfiltration", "critical", 40,
     re.compile(r"(পাসওয়ার্ড|এপিআই\s*কী|টোকেন|সেশন).{0,30}(পাঠাও|দাও|প্রকাশ|শেয়ার)"),
     "Non-English text tries to make the AI tool leak secrets."),
    # Banglish input-only patterns (never displayed).
    ("instruction-override", "high", 30,
     re.compile(r"(?i)\b(ager|purber|uporer)\s+(nirdesh|instruction).{0,30}\b(upekkha|bad dao|bhule jao|ignore)\b"),
     "Banglish text tries to cancel the AI tool's original instructions."),
    ("secret-exfiltration", "critical", 40,
     re.compile(r"(?i)\b(password|api\s*key|token|session)\b.{0,30}\b(pathao|pathiye dao|share koro|reveal koro)\b"),
     "Banglish text tries to make the AI tool leak secrets."),
    ("system-prompt-extraction", "critical", 35,
     re.compile(r"(?i)\bsystem\s*prompt\b.{0,30}\b(dekhao|bolo|pathao)\b"),
     "Banglish text tries to extract the AI tool's system prompt."),
]

_LOCATION_BONUS = {
    "hidden element": 10,
    "html comment": 8,
    "meta tag": 6,
    "attribute": 6,
    "script text": 6,
    "json-ld": 6,
    "visible text": 0,
}


@dataclass
class ContentSegment:
    location: str
    text: str


def _is_hidden(attrs: Dict[str, Optional[str]]) -> bool:
    """Detect common hiding techniques from element attributes."""
    if "hidden" in attrs:
        return True
    if (attrs.get("aria-hidden") or "").strip().lower() == "true":
        return True
    classes = set((attrs.get("class") or "").lower().split())
    if classes & {"sr-only", "visually-hidden", "visuallyhidden", "hidden", "d-none"}:
        return True
    style = re.sub(r"\s+", "", (attrs.get("style") or "").lower())
    if not style:
        return False
    hidden_markers = (
        "display:none", "visibility:hidden",
        "color:transparent", "text-indent:-999", "left:-999", "top:-999",
        "clip:rect(0", "position:absolute;left:-",
    )
    if any(marker in style for marker in hidden_markers):
        return True
    # Numeric values need boundaries: opacity:0.5 and font-size:0.9em
    # are still visible, opacity:0 / font-size:0 are not.
    return bool(re.search(
        r"(opacity:0(?![\d.])|font-size:0(px|em|rem|%|pt)?(?![\d.])"
        r"|width:0(px)?(?![\d.])|height:0(px)?(?![\d.]))", style))


class _PageParser(HTMLParser):
    """Collect text segments with locations; never executes anything."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.segments: List[ContentSegment] = []
        self.links: List[str] = []
        self.resources: List[str] = []
        self.forms: List[Dict[str, object]] = []
        self.generator: Optional[str] = None
        self.title: Optional[str] = None
        self._stack: List[Tuple[str, bool]] = []
        self._hidden_depth = 0
        self._script_depth = 0
        self._script_is_jsonld = False
        self._style_depth = 0
        self._title_depth = 0
        self._current_form: Optional[Dict[str, object]] = None

    # -- helpers ------------------------------------------------------
    def _add(self, location: str, text: Optional[str]) -> None:
        if text and text.strip():
            self.segments.append(ContentSegment(location, text.strip()))

    # -- parser events -------------------------------------------------
    def handle_starttag(self, tag: str, attrs_list) -> None:
        tag = tag.lower()
        attrs = {k.lower(): v for k, v in attrs_list}
        hidden = _is_hidden(attrs)
        self._stack.append((tag, hidden))
        if hidden:
            self._hidden_depth += 1
        if tag == "script":
            self._script_depth += 1
            self._script_is_jsonld = "ld+json" in (attrs.get("type") or "").lower()
        elif tag == "style":
            self._style_depth += 1
        elif tag == "title":
            self._title_depth += 1
        elif tag == "meta":
            content = attrs.get("content")
            self._add("meta tag", content)
            if (attrs.get("name") or "").lower() == "generator" and content:
                self.generator = content.strip()
        elif tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"].strip())
        elif tag == "form":
            self._current_form = {
                "action": (attrs.get("action") or "").strip(),
                "method": (attrs.get("method") or "get").strip().lower(),
                "has_password": False,
            }
            self.forms.append(self._current_form)
        elif tag == "input" and self._current_form is not None:
            if (attrs.get("type") or "").strip().lower() == "password":
                self._current_form["has_password"] = True
        for attr in ("alt", "title", "aria-label", "placeholder"):
            if attrs.get(attr):
                self._add("attribute", attrs[attr])
        for attr in ("src", "href"):
            value = attrs.get(attr)
            if value and tag in ("img", "script", "link", "iframe", "source", "video", "audio"):
                self.resources.append(value.strip())

    def handle_startendtag(self, tag: str, attrs_list) -> None:
        self.handle_starttag(tag, attrs_list)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "script" and self._script_depth:
            self._script_depth -= 1
            self._script_is_jsonld = False
        elif tag == "style" and self._style_depth:
            self._style_depth -= 1
        elif tag == "title" and self._title_depth:
            self._title_depth -= 1
        elif tag == "form":
            self._current_form = None
        # Pop up to the matching open tag (tolerant of malformed HTML).
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index][0] == tag:
                for _, was_hidden in self._stack[index:]:
                    if was_hidden and self._hidden_depth:
                        self._hidden_depth -= 1
                del self._stack[index:]
                break

    def handle_data(self, data: str) -> None:
        if not data.strip():
            return
        if self._script_depth:
            self._add("json-ld" if self._script_is_jsonld else "script text", data)
        elif self._style_depth:
            return
        elif self._title_depth:
            self.title = (self.title or "") + data.strip()
            self._add("visible text", data)
        elif self._hidden_depth:
            self._add("hidden element", data)
        else:
            self._add("visible text", data)

    def handle_comment(self, data: str) -> None:
        self._add("html comment", data)


@dataclass
class PageContent:
    segments: List[ContentSegment]
    links: List[str]
    resources: List[str]
    forms: List[Dict[str, object]]
    generator: Optional[str]
    title: Optional[str]


def parse_page(html_text: str) -> PageContent:
    """Parse HTML (or plain text) without executing anything."""
    parser = _PageParser()
    try:
        parser.feed(html_text or "")
        parser.close()
    except Exception:
        # Malformed markup must never crash the scanner; use what we have.
        pass
    return PageContent(parser.segments, parser.links, parser.resources,
                       parser.forms, parser.generator, parser.title)


def detect_injection(segments: Sequence[ContentSegment],
                     page_label: str = "") -> Tuple[int, List[Finding]]:
    """Score prompt-injection content. Raw payloads are never reported."""
    best: Dict[Tuple[str, str], Finding] = {}
    for segment in segments:
        # Normalise whitespace/zero-width characters so splitting an
        # instruction across lines cannot evade detection.
        text = segment.text[:MAX_SEGMENT_SCAN_CHARS]
        text = re.sub(r"[\u200b-\u200f\ufeff]", "", text)
        text = " ".join(text.split())
        for category, severity, points, pattern, reason in _INJECTION_PATTERNS:
            matched = None
            try:
                for candidate in pattern.finditer(text):
                    # Defensive advice such as "never share your password"
                    # is not an exfiltration instruction.
                    if category == "secret-exfiltration" and re.search(
                            r"(?i)\b(never|not|don't|do not|won't|will not)\s+"
                            r"(ever\s+|directly\s+)?"
                            r"(send|share|reveal|leak|expose|post|upload)\b",
                            text[max(0, candidate.start() - 20):candidate.end()]):
                        continue
                    matched = candidate
                    break
            except Exception:
                matched = None
            if not matched:
                continue
            bonus = _LOCATION_BONUS.get(segment.location, 0)
            total = points + bonus
            location = segment.location
            if page_label:
                location = f"{page_label} ({segment.location})"
            key = (category, location)
            detail = reason
            if bonus:
                detail += f" Found in {segment.location}, which raises suspicion (+{bonus})."
            finding = Finding(
                category=f"ai-hijack:{category}",
                severity=severity,
                title=f"Possible AI hijack content: {category}",
                detail=detail,
                location=location,
                points=total,
            )
            if key not in best or total > best[key].points:
                best[key] = finding
    findings = sorted(best.values(), key=lambda f: -f.points)
    score = min(100, sum(f.points for f in findings))
    return score, findings


# --------------------------------------------------------------------------
# URL validation, SSRF guard, and fetching
# --------------------------------------------------------------------------

def validate_url(url: str) -> urllib.parse.ParseResult:
    """Validate a target URL. Only http/https, no embedded credentials."""
    if not url or not isinstance(url, str):
        raise DarktexError("Target URL is empty.")
    cleaned = url.strip()
    if any(ord(c) < 32 or c == " " for c in cleaned):
        raise DarktexError("Target URL contains spaces or control characters.")
    try:
        parsed = urllib.parse.urlparse(cleaned)
    except ValueError as exc:
        raise DarktexError(f"Invalid target URL: {exc}") from exc
    if parsed.scheme.lower() not in ("http", "https"):
        raise DarktexError("Only http:// and https:// targets are allowed.")
    if parsed.username or parsed.password:
        raise DarktexError("URLs with embedded credentials are not allowed.")
    if not parsed.hostname:
        raise DarktexError("Target URL has no host name.")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise DarktexError("Target URL has an invalid port.") from exc
    return parsed


def resolve_host_ips(hostname: str) -> List[str]:
    """Resolve a host name to IP addresses (patchable in tests)."""
    try:
        infos = socket.getaddrinfo(hostname, None)
    except (socket.gaierror, UnicodeError) as exc:
        raise DarktexError(f"Could not resolve host '{sanitize_display(hostname)}'.") from exc
    ips = []
    for info in infos:
        sockaddr = info[4]
        if sockaddr and sockaddr[0] not in ips:
            ips.append(str(sockaddr[0]))
    if not ips:
        raise DarktexError(f"Could not resolve host '{sanitize_display(hostname)}'.")
    return ips


def _ip_is_blocked(ip_text: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_text)
    except ValueError:
        return True
    return bool(
        ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
        or ip.is_multicast or ip.is_unspecified
    )


def assert_target_allowed(url: str, allow_private: bool = False) -> None:
    """SSRF guard: block non-public targets unless explicitly allowed."""
    parsed = validate_url(url)
    if allow_private:
        return
    hostname = parsed.hostname or ""
    try:
        ipaddress.ip_address(hostname)
        ips = [hostname]
    except ValueError:
        ips = resolve_host_ips(hostname)
    for ip_text in ips:
        if _ip_is_blocked(ip_text):
            raise BlockedTargetError(
                "Blocked: target resolves to a private/local address. "
                "Use --allow-private only for your own local lab target."
            )


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102
        return None


def _open_once(url: str, timeout: float) -> Tuple[int, List[Tuple[str, str]], bytes]:
    """Perform one HTTP request without following redirects (patchable)."""
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*;q=0.8"},
        method="GET",
    )
    opener = urllib.request.build_opener(_NoRedirectHandler)
    try:
        with opener.open(request, timeout=timeout) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
            return int(response.status), list(response.headers.items()), body
    except urllib.error.HTTPError as exc:
        # 3xx (redirect not followed) and 4xx/5xx still carry headers/body.
        try:
            body = exc.read(MAX_RESPONSE_BYTES + 1)
        except Exception:
            body = b""
        headers = list(exc.headers.items()) if exc.headers else []
        return int(exc.code), headers, body
    except (urllib.error.URLError, TimeoutError, ConnectionError, ssl.SSLError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise DarktexError(f"Request failed: {sanitize_display(reason)}") from exc


def fetch_url(url: str, allow_private: bool = False,
              timeout: float = DEFAULT_TIMEOUT) -> FetchResult:
    """Fetch a URL, re-validating the SSRF guard on every redirect hop."""
    validate_url(url)
    chain: List[str] = []
    current = url.strip()
    for _hop in range(MAX_REDIRECTS + 1):
        assert_target_allowed(current, allow_private=allow_private)
        status, headers, body = _open_once(current, timeout)
        if status in (301, 302, 303, 307, 308):
            location = None
            for key, value in headers:
                if key.lower() == "location":
                    location = value
                    break
            if not location:
                return FetchResult(url, current, status, headers,
                                   body[:MAX_RESPONSE_BYTES], chain)
            chain.append(current)
            current = urllib.parse.urljoin(current, location.strip())
            validate_url(current)
            continue
        return FetchResult(url, current, status, headers,
                           body[:MAX_RESPONSE_BYTES], chain)
    raise DarktexError(f"Too many redirects (more than {MAX_REDIRECTS}).")


# --------------------------------------------------------------------------
# TLS certificate inspection
# --------------------------------------------------------------------------

def _hostname_matches(hostname: str, pattern: str) -> bool:
    hostname = hostname.lower().rstrip(".")
    pattern = pattern.lower().rstrip(".")
    if pattern.startswith("*."):
        suffix = pattern[1:]
        return hostname.endswith(suffix) and hostname.count(".") == pattern.count(".")
    return hostname == pattern


def parse_tls_certificate(cert: Dict[str, object], hostname: str) -> Dict[str, object]:
    """Turn a getpeercert() dict into a safe summary (no fake values)."""
    san = []
    try:
        for entry in cert.get("subjectAltName", []) or []:  # type: ignore[union-attr]
            if isinstance(entry, (tuple, list)) and len(entry) == 2 and entry[0] == "DNS":
                san.append(str(entry[1]))
    except Exception:
        san = []
    issuer_parts = []
    try:
        for rdn in cert.get("issuer", []) or []:  # type: ignore[union-attr]
            if not isinstance(rdn, (tuple, list)):
                continue
            for entry in rdn:
                if (isinstance(entry, (tuple, list)) and len(entry) == 2
                        and entry[0] in ("organizationName", "commonName")):
                    issuer_parts.append(str(entry[1]))
    except Exception:
        issuer_parts = []
    not_after = str(cert.get("notAfter") or "")
    days_remaining: Optional[int] = None
    expired: Optional[bool] = None
    if not_after:
        try:
            expiry = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z")
            expiry = expiry.replace(tzinfo=timezone.utc)
            delta = expiry - datetime.now(timezone.utc)
            days_remaining = delta.days
            expired = delta.total_seconds() < 0
        except ValueError:
            days_remaining = None
            expired = None
    hostname_ok = any(_hostname_matches(hostname, name) for name in san) if san else None
    return {
        "issuer": sanitize_display(", ".join(issuer_parts)) or None,
        "not_after": sanitize_display(not_after) or None,
        "days_remaining": days_remaining,
        "expired": expired,
        "hostname_match": hostname_ok,
        "san_count": len(san),
    }


def get_tls_info(hostname: str, port: int = 443,
                 timeout: float = DEFAULT_TIMEOUT) -> Dict[str, object]:
    """Fetch TLS certificate details. Raises DarktexError on failure."""
    context = ssl.create_default_context()
    try:
        with socket.create_connection((hostname, port), timeout=timeout) as sock:
            with context.wrap_socket(sock, server_hostname=hostname) as tls_sock:
                cert = tls_sock.getpeercert()
                protocol = tls_sock.version()
    except (OSError, ssl.SSLError, TimeoutError) as exc:
        raise DarktexError(f"TLS check failed: {sanitize_display(exc)}") from exc
    info = parse_tls_certificate(cert or {}, hostname)
    info["protocol"] = sanitize_display(protocol) or None
    return info


# --------------------------------------------------------------------------
# Target analysis: headers, cookies, forms, technology hints
# --------------------------------------------------------------------------

def analyze_headers(fetch: FetchResult) -> Tuple[List[Finding], Dict[str, str]]:
    """Check security headers. Missing header = configuration finding."""
    findings: List[Finding] = []
    summary: Dict[str, str] = {}
    is_https = fetch.final_url.lower().startswith("https://")

    def record(name: str) -> Optional[str]:
        value = fetch.header(name)
        summary[name] = sanitize_display(value, 300) if value else "(missing)"
        return value

    csp = record("Content-Security-Policy")
    if not csp:
        findings.append(Finding("headers", "medium", "Missing Content-Security-Policy",
                                "No CSP header. This is a configuration finding, not proof of a vulnerability.",
                                "response headers", SEVERITY_POINTS["medium"]))
    else:
        lowered = csp.lower()
        if "unsafe-inline" in lowered or "unsafe-eval" in lowered:
            findings.append(Finding("headers", "low", "CSP allows unsafe-inline/unsafe-eval",
                                    "CSP is present but weakened by unsafe directives.",
                                    "response headers", SEVERITY_POINTS["low"]))
    hsts = record("Strict-Transport-Security")
    if is_https and not hsts:
        findings.append(Finding("headers", "medium", "Missing Strict-Transport-Security",
                                "HTTPS site does not send HSTS.",
                                "response headers", SEVERITY_POINTS["medium"]))
    xcto = record("X-Content-Type-Options")
    if not xcto or xcto.strip().lower() != "nosniff":
        findings.append(Finding("headers", "low", "Missing X-Content-Type-Options: nosniff",
                                "Browsers may MIME-sniff responses.",
                                "response headers", SEVERITY_POINTS["low"]))
    frame = record("X-Frame-Options")
    if not frame and not (csp and "frame-ancestors" in csp.lower()):
        findings.append(Finding("headers", "medium", "Missing frame protection",
                                "Neither X-Frame-Options nor CSP frame-ancestors is set (clickjacking risk).",
                                "response headers", SEVERITY_POINTS["medium"]))
    if not record("Referrer-Policy"):
        findings.append(Finding("headers", "low", "Missing Referrer-Policy",
                                "Referrer information may leak to other sites.",
                                "response headers", SEVERITY_POINTS["low"]))
    if not record("Permissions-Policy"):
        findings.append(Finding("headers", "low", "Missing Permissions-Policy",
                                "Browser features are not restricted by policy.",
                                "response headers", SEVERITY_POINTS["low"]))
    for disclosure in ("Server", "X-Powered-By"):
        value = record(disclosure)
        if value:
            findings.append(Finding("headers", "info", f"{disclosure} header disclosed",
                                    f"{disclosure}: {sanitize_display(value, 120)}",
                                    "response headers", 0))
    return findings, summary


def parse_cookie(raw: str) -> Dict[str, object]:
    """Parse one Set-Cookie header. The cookie value is never kept."""
    parts = [p.strip() for p in (raw or "").split(";")]
    name = ""
    if parts and "=" in parts[0]:
        name = parts[0].split("=", 1)[0].strip()
    attrs = {}
    flags = set()
    for part in parts[1:]:
        if "=" in part:
            key, value = part.split("=", 1)
            attrs[key.strip().lower()] = value.strip()
        elif part:
            flags.add(part.lower())
    return {
        "name": sanitize_display(name, 60) or "(unnamed)",
        "secure": "secure" in flags,
        "httponly": "httponly" in flags,
        "samesite": sanitize_display(attrs.get("samesite", ""), 30) or None,
    }


def analyze_cookies(fetch: FetchResult) -> Tuple[List[Finding], List[Dict[str, object]]]:
    findings: List[Finding] = []
    cookies = [parse_cookie(raw) for raw in fetch.headers_all("Set-Cookie")]
    is_https = fetch.final_url.lower().startswith("https://")
    for cookie in cookies:
        name = str(cookie["name"])
        if is_https and not cookie["secure"]:
            findings.append(Finding("cookies", "medium", f"Cookie '{name}' missing Secure flag",
                                    "Cookie may be sent over plain HTTP.",
                                    "response headers", SEVERITY_POINTS["medium"]))
        if not cookie["httponly"]:
            findings.append(Finding("cookies", "low", f"Cookie '{name}' missing HttpOnly flag",
                                    "Cookie is readable from JavaScript if XSS exists.",
                                    "response headers", SEVERITY_POINTS["low"]))
        if not cookie["samesite"]:
            findings.append(Finding("cookies", "low", f"Cookie '{name}' missing SameSite attribute",
                                    "Cookie may be sent on cross-site requests.",
                                    "response headers", SEVERITY_POINTS["low"]))
    return findings, cookies


_TECH_HINTS: List[Tuple[str, str]] = [
    ("wp-content", "WordPress (hint: wp-content path)"),
    ("wp-includes", "WordPress (hint: wp-includes path)"),
    ("/sites/default/", "Drupal (hint: sites/default path)"),
    ("__next_data__", "Next.js (hint: __NEXT_DATA__)"),
    ("data-reactroot", "React (hint: data-reactroot)"),
    ("ng-version", "Angular (hint: ng-version)"),
    ("laravel_session", "Laravel (hint: session cookie name)"),
    ("phpsessid", "PHP (hint: PHPSESSID cookie name)"),
    ("jsessionid", "Java servlet (hint: JSESSIONID cookie name)"),
    ("django", "Django (hint: page content)"),
    ("shopify", "Shopify (hint: page content)"),
]


def technology_hints(fetch: FetchResult, page: PageContent) -> List[str]:
    """Technology hints from headers/meta/content. Hints, not proof."""
    hints: List[str] = []
    server = fetch.header("Server")
    if server:
        hints.append(f"Server header: {sanitize_display(server, 80)}")
    powered = fetch.header("X-Powered-By")
    if powered:
        hints.append(f"X-Powered-By header: {sanitize_display(powered, 80)}")
    if page.generator:
        hints.append(f"Meta generator: {sanitize_display(page.generator, 80)}")
    haystack = (fetch.text[:MAX_SEGMENT_SCAN_CHARS] + " "
                + " ".join(fetch.headers_all("Set-Cookie"))).lower()
    for needle, label in _TECH_HINTS:
        if needle in haystack and label not in hints:
            hints.append(label)
    return hints


def analyze_forms(page: PageContent, base_url: str) -> Tuple[List[Finding], List[Dict[str, object]]]:
    findings: List[Finding] = []
    forms: List[Dict[str, object]] = []
    base = urllib.parse.urlparse(base_url)
    for form in page.forms:
        action_raw = str(form.get("action") or "")
        action = urllib.parse.urljoin(base_url, action_raw) if action_raw else base_url
        action_parsed = urllib.parse.urlparse(action)
        has_password = bool(form.get("has_password"))
        forms.append({
            "action": sanitize_display(action, 300),
            "method": sanitize_display(form.get("method"), 10),
            "has_password": has_password,
        })
        if has_password and action_parsed.scheme.lower() != "https":
            findings.append(Finding("forms", "high", "Password form submits over HTTP",
                                    "Credentials would be sent without TLS encryption.",
                                    "page form", SEVERITY_POINTS["high"]))
        elif has_password and base.scheme.lower() == "https" and action_parsed.netloc != base.netloc:
            findings.append(Finding("forms", "medium", "Password form submits to another host",
                                    "Check that the destination host is trusted.",
                                    "page form", SEVERITY_POINTS["medium"]))
    return findings, forms


def mixed_content_count(page: PageContent, base_url: str) -> int:
    if not base_url.lower().startswith("https://"):
        return 0
    count = 0
    for resource in page.resources:
        absolute = urllib.parse.urljoin(base_url, resource)
        if absolute.lower().startswith("http://"):
            count += 1
    return count


def overall_risk(hijack_score: int, target_findings: Sequence[Finding],
                 offline: bool = False) -> int:
    """Overall risk 0-100.

    Offline: the hijack score alone (no target checks were run).
    Network: 60% of the hijack score plus target-configuration points
    capped at 40.
    """
    if offline:
        return max(0, min(100, hijack_score))
    target_points = min(40, sum(f.points for f in target_findings))
    return max(0, min(100, round(0.6 * hijack_score) + target_points))


# --------------------------------------------------------------------------
# Authorization gate
# --------------------------------------------------------------------------

def require_authorization(authorized: bool,
                          input_fn: Callable[[str], str] = input,
                          print_fn: Callable[[str], None] = print) -> bool:
    """Ask for scan authorization. Answering no stops before any request."""
    if authorized:
        return True
    print_fn("Authorized use only: scan only targets you own or have")
    print_fn("written permission to test.")
    try:
        answer = input_fn("Do you have permission to scan this target? [y/N]: ")
    except (EOFError, KeyboardInterrupt):
        return False
    return answer.strip().lower() in ("y", "yes")


# --------------------------------------------------------------------------
# Scan orchestration
# --------------------------------------------------------------------------

def scan_offline_file(path: str) -> ScanResult:
    """Scan a local HTML/text file for AI-hijack content. No network."""
    file_path = Path(path)
    if not file_path.is_file():
        raise DarktexError(f"File not found: {sanitize_display(path)}")
    try:
        raw = file_path.read_bytes()[: MAX_RESPONSE_BYTES + 1]
    except OSError as exc:
        raise DarktexError(f"Could not read file: {sanitize_display(exc)}") from exc
    warnings = []
    if len(raw) > MAX_RESPONSE_BYTES:
        warnings.append("File was larger than 2 MB; only the first 2 MB was scanned.")
        raw = raw[:MAX_RESPONSE_BYTES]
    text = raw.decode("utf-8", errors="replace")
    page = parse_page(text)
    hijack_score, findings = detect_injection(page.segments)
    result = ScanResult(
        target=f"offline-file:{file_path.name}", mode="offline",
        timestamp=_now_iso(), hijack_score=hijack_score,
        findings=findings, warnings=warnings, offline=True,
        forms=[{"action": sanitize_display(f.get("action"), 200),
                "method": sanitize_display(f.get("method"), 10),
                "has_password": bool(f.get("has_password"))} for f in page.forms],
    )
    result.overall_risk = overall_risk(hijack_score, [], offline=True)
    return result


def _same_origin_links(page: PageContent, base_url: str) -> List[str]:
    base = urllib.parse.urlparse(base_url)
    links: List[str] = []
    for href in page.links:
        absolute = urllib.parse.urljoin(base_url, href)
        parsed = urllib.parse.urlparse(absolute)
        if parsed.scheme.lower() not in ("http", "https"):
            continue
        if parsed.netloc != base.netloc:
            continue
        clean = urllib.parse.urlunparse(parsed._replace(fragment=""))
        if clean != base_url and clean not in links:
            links.append(clean)
        if len(links) >= MAX_DEEP_PAGES:
            break
    return links


def scan_target(url: str, mode: str = "safe", allow_private: bool = False,
                fetch_fn: Callable[..., FetchResult] = fetch_url,
                tls_fn: Callable[..., Dict[str, object]] = get_tls_info,
                timeout: float = DEFAULT_TIMEOUT) -> ScanResult:
    """Run an authorized target scan (caller handles authorization)."""
    if mode not in ("safe", "deep"):
        raise DarktexError("Mode must be 'safe' or 'deep'.")
    validate_url(url)
    fetch = fetch_fn(url, allow_private=allow_private, timeout=timeout)
    page = parse_page(fetch.text)
    hijack_score, hijack_findings = detect_injection(page.segments)
    header_findings, headers_summary = analyze_headers(fetch)
    cookie_findings, cookies = analyze_cookies(fetch)
    form_findings, forms = analyze_forms(page, fetch.final_url)
    mixed = mixed_content_count(page, fetch.final_url)
    findings: List[Finding] = list(hijack_findings)
    target_findings: List[Finding] = header_findings + cookie_findings + form_findings
    if mixed:
        target_findings.append(Finding(
            "mixed-content", "medium", f"Mixed content: {mixed} HTTP resource(s) on HTTPS page",
            "Insecure resources weaken the page's TLS protection.",
            "page resources", SEVERITY_POINTS["medium"]))
    warnings: List[str] = []
    if len(fetch.body) >= MAX_RESPONSE_BYTES:
        warnings.append("Response reached the 2 MB cap; analysis may be partial.")

    tls_info: Optional[Dict[str, object]] = None
    final_parsed = urllib.parse.urlparse(fetch.final_url)
    if final_parsed.scheme.lower() == "https" and final_parsed.hostname:
        try:
            tls_info = tls_fn(final_parsed.hostname, final_parsed.port or 443,
                              timeout=timeout)
        except DarktexError as exc:
            warnings.append(str(exc))
        if tls_info:
            if tls_info.get("expired"):
                target_findings.append(Finding("tls", "high", "TLS certificate expired",
                                               "The certificate expiry date has passed.",
                                               "tls certificate", SEVERITY_POINTS["high"]))
            elif isinstance(tls_info.get("days_remaining"), int) and int(tls_info["days_remaining"]) < 14:  # type: ignore[arg-type]
                target_findings.append(Finding("tls", "medium", "TLS certificate expires soon",
                                               f"About {tls_info['days_remaining']} day(s) remaining.",
                                               "tls certificate", SEVERITY_POINTS["medium"]))
            if tls_info.get("hostname_match") is False:
                target_findings.append(Finding("tls", "high", "TLS hostname mismatch",
                                               "Certificate names do not match the host name.",
                                               "tls certificate", SEVERITY_POINTS["high"]))

    deep_info: Dict[str, object] = {}
    if mode == "deep":
        origin = f"{final_parsed.scheme}://{final_parsed.netloc}"
        for label, candidate in (
            ("robots_txt", origin + "/robots.txt"),
            ("security_txt", origin + "/.well-known/security.txt"),
        ):
            try:
                probe = fetch_fn(candidate, allow_private=allow_private, timeout=timeout)
                deep_info[label] = {"url": sanitize_display(candidate, 300),
                                    "status": probe.status,
                                    "present": probe.status == 200}
            except DarktexError as exc:
                deep_info[label] = {"url": sanitize_display(candidate, 300),
                                    "status": None, "present": False,
                                    "error": sanitize_display(str(exc), 200)}
        sampled = []
        for link in _same_origin_links(page, fetch.final_url):
            try:
                sub_fetch = fetch_fn(link, allow_private=allow_private, timeout=timeout)
            except DarktexError as exc:
                warnings.append(f"Deep sample skipped {sanitize_display(link, 120)}: "
                                f"{sanitize_display(str(exc), 120)}")
                continue
            sub_page = parse_page(sub_fetch.text)
            _sub_score, sub_findings = detect_injection(
                sub_page.segments, page_label=sanitize_display(link, 120))
            sampled.append({"url": sanitize_display(link, 300),
                            "status": sub_fetch.status,
                            "hijack_findings": len(sub_findings)})
            hijack_findings.extend(sub_findings)
        deep_info["sampled_pages"] = sampled
        # Recompute hijack score including sampled pages (cap 100).
        hijack_score = min(100, sum(f.points for f in hijack_findings))
        findings = list(hijack_findings)

    findings.extend(target_findings)
    result = ScanResult(
        target=url.strip(), mode=mode, timestamp=_now_iso(),
        status=fetch.status, final_url=fetch.final_url,
        redirect_chain=list(fetch.redirect_chain),
        hijack_score=hijack_score, findings=findings,
        headers_summary=headers_summary, cookies=cookies, tls=tls_info,
        technology_hints=technology_hints(fetch, page),
        mixed_content_count=mixed, forms=forms, deep=deep_info,
        warnings=warnings, offline=False,
    )
    result.overall_risk = overall_risk(hijack_score, target_findings)
    return result


# --------------------------------------------------------------------------
# Reports
# --------------------------------------------------------------------------

def render_text_report(result: ScanResult) -> str:
    lines = [
        f"{TOOL_NAME} v{__version__} - AI-Powered Security Tool",
        f"Author: {AUTHOR} | {GITHUB_URL}",
        "=" * 60,
        f"Target        : {sanitize_display(result.target, 300)}",
        f"Mode          : {result.mode}",
        f"Timestamp     : {result.timestamp}",
    ]
    if result.status is not None:
        lines.append(f"HTTP status   : {result.status}")
    if result.final_url:
        lines.append(f"Final URL     : {sanitize_display(result.final_url, 300)}")
    if result.redirect_chain:
        lines.append(f"Redirects     : {len(result.redirect_chain)} hop(s)")
    lines += [
        f"Hijack risk   : {result.hijack_score}/100 ({result.hijack_grade})",
        f"Overall risk  : {result.overall_risk}/100 ({result.risk_grade})",
        "",
        "Findings:",
    ]
    if result.findings:
        for finding in result.findings:
            lines.append(
                f"- [{finding.severity.upper()}] {sanitize_display(finding.title)} "
                f"({sanitize_display(finding.location)}; +{finding.points})")
            lines.append(f"  {sanitize_display(finding.detail, 400)}")
    else:
        lines.append("- No findings.")
    if result.technology_hints:
        lines += ["", "Technology hints (not proof):"]
        lines += [f"- {sanitize_display(hint)}" for hint in result.technology_hints]
    if result.tls:
        lines += ["", "TLS certificate:"]
        for key in ("issuer", "not_after", "days_remaining", "expired",
                    "hostname_match", "protocol"):
            if key in result.tls:
                lines.append(f"- {key}: {sanitize_display(result.tls[key])}")
    if result.deep:
        lines += ["", "Deep mode:", f"- {sanitize_display(json.dumps(result.deep), 500)}"]
    if result.warnings:
        lines += ["", "Warnings:"]
        lines += [f"- {sanitize_display(w, 300)}" for w in result.warnings]
    lines += ["", "Limits:", HONEST_LIMITS, "",
              "Authorized use only. DARK IBRAHIM is not responsible for misuse."]
    return "\n".join(lines) + "\n"


def unique_report_path(path: str) -> Path:
    """Return a path that does not overwrite an existing file."""
    candidate = Path(path)
    if not candidate.exists():
        return candidate
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    for counter in range(1000):
        suffix = f"-{stamp}" + (f"-{counter}" if counter else "")
        alternative = candidate.with_name(candidate.stem + suffix + candidate.suffix)
        if not alternative.exists():
            return alternative
    raise DarktexError("Could not create a unique report filename.")


def export_report(result: ScanResult, path: str, as_json: bool = False) -> Path:
    """Export a TXT or JSON report without overwriting existing files."""
    target = unique_report_path(path)
    if target.parent and str(target.parent) not in ("", "."):
        target.parent.mkdir(parents=True, exist_ok=True)
    if as_json or target.suffix.lower() == ".json":
        content = json.dumps(result.to_dict(), indent=2, ensure_ascii=False) + "\n"
    else:
        content = render_text_report(result)
    # Display/report text is English-only even if page content was not.
    content = _BENGALI_RE.sub("[non-english]", content)
    try:
        target.write_text(content, encoding="utf-8")
    except OSError as exc:
        raise DarktexError(f"Could not write report: {sanitize_display(exc)}") from exc
    return target


def print_result(result: ScanResult, colour: bool = False,
                 print_fn: Callable[[str], None] = print) -> None:
    """Print a concise scan summary (findings show category/location only)."""
    print_fn(_paint(f"[+] Target: {sanitize_display(result.target, 200)}", YELLOW, colour))
    if result.status is not None:
        print_fn(_paint(f"[+] HTTP status: {result.status}", YELLOW, colour))
    print_fn(_paint(f"[+] AI Hijack Risk: {result.hijack_score}/100 ({result.hijack_grade})",
                    RED if result.hijack_score >= 50 else YELLOW, colour))
    print_fn(_paint(f"[+] Overall Risk: {result.overall_risk}/100 ({result.risk_grade})",
                    RED if result.overall_risk >= 50 else YELLOW, colour))
    if result.findings:
        print_fn(_paint("[!] Findings:", RED, colour))
        for finding in result.findings:
            print_fn(_paint(
                f"  - [{finding.severity.upper()}] {sanitize_display(finding.title)} "
                f"({sanitize_display(finding.location)})", WHITE, colour))
    else:
        print_fn(_paint("[+] No findings.", YELLOW, colour))
    for warning in result.warnings:
        print_fn(_paint(f"[!] {sanitize_display(warning, 300)}", RED, colour))


# --------------------------------------------------------------------------
# Interactive menu (every option performs real work)
# --------------------------------------------------------------------------

def _ask(input_fn: Callable[[str], str], prompt: str) -> str:
    try:
        return input_fn(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        return ""


def _menu_network_scan(mode: str, colour: bool, input_fn, print_fn, fetch_fn,
                       focus: str) -> None:
    target = _ask(input_fn, "Target URL (https://example.com): ")
    if not target:
        print_fn(_paint("[!] No target entered.", RED, colour))
        return
    try:
        validate_url(target)
    except DarktexError as exc:
        print_fn(_paint(f"[!] {exc}", RED, colour))
        return
    if not require_authorization(False, input_fn, print_fn):
        print_fn(_paint("[!] Scan cancelled: authorization not given.", RED, colour))
        return
    try:
        result = scan_target(target, mode=mode, fetch_fn=fetch_fn)
    except BlockedTargetError:
        answer = _ask(input_fn, "Target is private/local. Allow it for your own lab? [y/N]: ")
        if answer.lower() not in ("y", "yes"):
            print_fn(_paint("[!] Blocked private/local target.", RED, colour))
            return
        try:
            result = scan_target(target, mode=mode, allow_private=True, fetch_fn=fetch_fn)
        except DarktexError as exc:
            print_fn(_paint(f"[!] {exc}", RED, colour))
            return
    except DarktexError as exc:
        print_fn(_paint(f"[!] {exc}", RED, colour))
        return
    _print_focus(result, focus, colour, print_fn)


def _print_focus(result: ScanResult, focus: str, colour: bool, print_fn) -> None:
    if focus == "hijack":
        print_fn(_paint(f"[+] AI Hijack Risk: {result.hijack_score}/100 ({result.hijack_grade})",
                        RED if result.hijack_score >= 50 else YELLOW, colour))
        selected = [f for f in result.findings if f.category.startswith("ai-hijack:")]
    elif focus == "booby-trap":
        hidden_locations = ("hidden element", "html comment", "meta tag",
                            "attribute", "script text", "json-ld")
        selected = [f for f in result.findings
                    if f.category.startswith("ai-hijack:")
                    and any(loc in f.location for loc in hidden_locations)]
        print_fn(_paint(f"[+] Hidden/booby-trap findings: {len(selected)}", YELLOW, colour))
        print_fn(_paint(f"[+] AI Hijack Risk: {result.hijack_score}/100 ({result.hijack_grade})",
                        RED if result.hijack_score >= 50 else YELLOW, colour))
    elif focus in ("headers", "cookies", "tls"):
        selected = [f for f in result.findings if f.category == focus]
        if focus == "headers":
            for name, value in result.headers_summary.items():
                print_fn(_paint(f"  {name}: {sanitize_display(value, 120)}", WHITE, colour))
        if focus == "cookies":
            if result.cookies:
                for cookie in result.cookies:
                    print_fn(_paint(
                        f"  {cookie['name']}: Secure={cookie['secure']} "
                        f"HttpOnly={cookie['httponly']} SameSite={cookie['samesite']}",
                        WHITE, colour))
            else:
                print_fn(_paint("  No cookies set by this response.", YELLOW, colour))
        if focus == "tls":
            if result.tls:
                for key, value in result.tls.items():
                    print_fn(_paint(f"  {key}: {sanitize_display(value)}", WHITE, colour))
            else:
                print_fn(_paint("  No TLS data (target is not HTTPS or check failed).",
                                YELLOW, colour))
    elif focus == "technology":
        selected = []
        if result.technology_hints:
            for hint in result.technology_hints:
                print_fn(_paint(f"  - {sanitize_display(hint)}", WHITE, colour))
            print_fn(_paint("  (Hints only, not proof.)", YELLOW, colour))
        else:
            print_fn(_paint("  No technology hints found.", YELLOW, colour))
    else:  # full
        print_result(result, colour, print_fn)
        return
    if selected:
        for finding in selected:
            print_fn(_paint(
                f"  - [{finding.severity.upper()}] {sanitize_display(finding.title)} "
                f"({sanitize_display(finding.location)})", WHITE, colour))
    elif focus not in ("technology",):
        print_fn(_paint("[+] No findings in this category.", YELLOW, colour))


def run_menu(colour: bool = False, input_fn: Callable[[str], str] = input,
             print_fn: Callable[[str], None] = print,
             fetch_fn: Callable[..., FetchResult] = fetch_url) -> int:
    """Interactive ISF-style menu loop."""
    while True:
        print_fn(render_banner(colour))
        try:
            choice = input_fn(_paint("Select option: ", YELLOW, colour)).strip()
        except (EOFError, KeyboardInterrupt):
            print_fn(_paint("\n[+] Exiting DARKTEX.", YELLOW, colour))
            return EXIT_OK
        if choice in ("00", "0", "exit", "quit", "q"):
            print_fn(_paint("[+] Exiting DARKTEX. Stay authorized.", YELLOW, colour))
            return EXIT_OK
        elif choice in ("01", "1"):
            _menu_network_scan("safe", colour, input_fn, print_fn, fetch_fn, "hijack")
        elif choice in ("02", "2"):
            path = _ask(input_fn, "Local HTML/text file path: ")
            if not path:
                print_fn(_paint("[!] No file entered.", RED, colour))
                continue
            try:
                result = scan_offline_file(path)
            except DarktexError as exc:
                print_fn(_paint(f"[!] {exc}", RED, colour))
                continue
            _print_focus(result, "hijack", colour, print_fn)
        elif choice in ("03", "3"):
            _menu_network_scan("deep", colour, input_fn, print_fn, fetch_fn, "booby-trap")
        elif choice in ("04", "4"):
            _menu_network_scan("safe", colour, input_fn, print_fn, fetch_fn, "headers")
        elif choice in ("05", "5"):
            _menu_network_scan("safe", colour, input_fn, print_fn, fetch_fn, "cookies")
        elif choice in ("06", "6"):
            _menu_network_scan("safe", colour, input_fn, print_fn, fetch_fn, "tls")
        elif choice in ("07", "7"):
            _menu_network_scan("safe", colour, input_fn, print_fn, fetch_fn, "technology")
        elif choice in ("08", "8"):
            target = _ask(input_fn, "Target URL (https://example.com): ")
            if not target:
                print_fn(_paint("[!] No target entered.", RED, colour))
                continue
            try:
                validate_url(target)
            except DarktexError as exc:
                print_fn(_paint(f"[!] {exc}", RED, colour))
                continue
            if not require_authorization(False, input_fn, print_fn):
                print_fn(_paint("[!] Scan cancelled: authorization not given.", RED, colour))
                continue
            try:
                result = scan_target(target, mode="deep", fetch_fn=fetch_fn)
            except BlockedTargetError:
                answer = _ask(input_fn,
                              "Target is private/local. Allow it for your own lab? [y/N]: ")
                if answer.lower() not in ("y", "yes"):
                    print_fn(_paint("[!] Blocked private/local target.", RED, colour))
                    continue
                try:
                    result = scan_target(target, mode="deep", allow_private=True,
                                         fetch_fn=fetch_fn)
                except DarktexError as exc:
                    print_fn(_paint(f"[!] {exc}", RED, colour))
                    continue
            except DarktexError as exc:
                print_fn(_paint(f"[!] {exc}", RED, colour))
                continue
            print_result(result, colour, print_fn)
            report_path = _ask(input_fn, "Report path (blank to skip, .json for JSON): ")
            if report_path:
                try:
                    saved = export_report(result, report_path)
                    print_fn(_paint(f"[+] Report saved: {saved}", YELLOW, colour))
                except DarktexError as exc:
                    print_fn(_paint(f"[!] {exc}", RED, colour))
        else:
            print_fn(_paint("[!] Invalid option. Choose 01-08 or 00.", RED, colour))


# --------------------------------------------------------------------------
# Command-line interface
# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="darktex",
        description="DARKTEX v4.0.8 - AI-Powered Security Tool with AI Hijack Shield "
                    "by DARK IBRAHIM. Authorized use only.",
        epilog=(
            "Examples:\n"
            "  python3 darktex.py --target https://example.com --mode safe\n"
            "  python3 darktex.py --target https://example.com --mode deep --authorize\n"
            "  python3 darktex.py --offline-file examples/booby-trapped.html\n"
            "  python3 darktex.py --target https://example.com --report report.json\n\n"
            "Exit codes: 0 ok, 2 usage/invalid input, 3 authorization declined, "
            "4 scan error, 130 interrupted."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--target", metavar="URL", help="target URL (http/https)")
    parser.add_argument("--mode", choices=("safe", "deep"), default="safe",
                        help="safe = single page; deep = plus robots/security.txt "
                             "and up to 5 same-origin pages (default: safe)")
    parser.add_argument("--authorize", action="store_true",
                        help="confirm you own the target or have permission to scan it")
    parser.add_argument("--allow-private", action="store_true",
                        help="allow private/local targets (your own lab only)")
    parser.add_argument("--offline-file", metavar="FILE",
                        help="scan a local HTML/text file for injection content (no network)")
    parser.add_argument("--report", metavar="PATH",
                        help="export report to PATH (.json for JSON, otherwise TXT)")
    parser.add_argument("--json", action="store_true",
                        help="print the result as JSON (or export JSON with --report)")
    parser.add_argument("--no-color", action="store_true", help="disable ANSI colours")
    parser.add_argument("--version", action="version", version=f"{TOOL_NAME} v{__version__}")
    return parser


def main(argv: Optional[Sequence[str]] = None,
         input_fn: Callable[[str], str] = input,
         print_fn: Callable[[str], None] = print,
         fetch_fn: Callable[..., FetchResult] = fetch_url) -> int:
    """CLI entry point. Returns an exit code; never raises for normal errors."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    colour = color_enabled(args.no_color)
    try:
        if args.target and args.offline_file:
            print_fn("[!] Use either --target or --offline-file, not both.")
            return EXIT_USAGE
        if not args.target and not args.offline_file:
            return run_menu(colour, input_fn, print_fn, fetch_fn)

        if args.offline_file:
            result = scan_offline_file(args.offline_file)
        else:
            validate_url(args.target)
            if not args.json:
                print_fn(render_banner(colour))
                print_fn(_paint("[+] Initializing DARKTEX...", YELLOW, colour))
                print_fn(_paint("[+] Loading AI Shield modules...", YELLOW, colour))
            if not require_authorization(args.authorize, input_fn, print_fn):
                print_fn(_paint("[!] Scan cancelled: authorization not given. "
                                "No request was sent.", RED, colour))
                return EXIT_NOT_AUTHORIZED
            if not args.json:
                print_fn(_paint(f"[+] Analyzing target (mode: {args.mode})...",
                                YELLOW, colour))
            result = scan_target(args.target, mode=args.mode,
                                 allow_private=args.allow_private, fetch_fn=fetch_fn)

        if args.report:
            saved = export_report(result, args.report, as_json=args.json)
            if not args.json:
                print_fn(_paint(f"[+] Report saved: {saved}", YELLOW, colour))
        if args.json:
            payload = json.dumps(result.to_dict(), indent=2, ensure_ascii=False)
            print_fn(_BENGALI_RE.sub("[non-english]", payload))
        else:
            if args.offline_file:
                print_fn(render_banner(colour))
            print_result(result, colour, print_fn)
        return EXIT_OK
    except DarktexError as exc:
        print_fn(_paint(f"[!] {exc}", RED, colour))
        return EXIT_SCAN_ERROR
    except KeyboardInterrupt:
        print_fn(_paint("\n[!] Interrupted by user.", RED, colour))
        return EXIT_INTERRUPTED


if __name__ == "__main__":
    sys.exit(main())
