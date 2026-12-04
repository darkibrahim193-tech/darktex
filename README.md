![DARKTEX banner](banner.jpg)

<p align="center">
  <img src="logo.jpg" alt="DARK IBRAHIM logo" width="140">
</p>

# DARKTEX v4.0.8

**AI-Powered Security Tool with AI Hijack Shield — by DARK IBRAHIM**

- GitHub: https://github.com/darkibrahim193-tech
- Telegram: https://t.me/Hunter_1B4H14
- Website: https://darkibrahim193-tech.github.io/

## Why DARKTEX?

AI-powered tools that read web pages can be hijacked by booby-trapped
sites: hidden instructions in a page can try to override the tool's
instructions, extract its system prompt, or leak the operator's
passwords, API keys, and session data.

DARKTEX is the shield. Before an AI tool trusts a page, DARKTEX scans
the page for that trap content and analyzes the target's security
posture — without executing JavaScript, without following any
instruction found in the page, and without ever printing secrets or
raw injection payloads.

## Features

- **AI Hijack Shield** — prompt-injection detection in visible text,
  hidden elements (`display:none`, `visibility:hidden`, `font-size:0`,
  `hidden`, `aria-hidden`, off-screen positioning, screen-reader-only
  classes), HTML comments, meta tags, `alt`/`title` attributes, and
  script / JSON-LD text (read as text only, never executed).
- **Detection categories** — instruction override, system-prompt
  extraction, secret exfiltration, role override, jailbreak phrasing,
  and tool-hijack commands, including Bengali/Banglish input patterns
  (display stays English-only).
- **Explainable Hijack Risk score (0–100)** — every finding shows its
  category, location, reason, and points. Hidden locations score
  higher because concealment raises suspicion.
- **Target analysis** — status and redirect chain, security headers
  (CSP, HSTS, X-Content-Type-Options, frame protection,
  Referrer-Policy, Permissions-Policy), cookie flags
  (Secure/HttpOnly/SameSite), TLS certificate expiry/issuer/hostname
  match, technology hints (labelled as hints, not proof), mixed
  content, and form analysis (password form over HTTP warning).
- **Safe / deep modes** — safe scans one page; deep additionally
  checks `robots.txt` and `security.txt` and samples up to 5
  same-origin pages, each one SSRF/redirect validated.
- **Offline file scan** — check a local HTML/text file with no network.
- **TXT/JSON reports** — unique filenames, never overwriting.
- **Red Hat hacker style terminal** — full-red ASCII banner, yellow
  numbers, red boxes, narrow phone-friendly menu (ISF layout).
  `--no-color` and `NO_COLOR` are supported.

## Safety model

- Authorized use only. Network scans ask for y/n authorization unless
  `--authorize` is given. Answering `n` stops before any request.
- No bypass, no exploitation, no credential attempts, no JavaScript
  execution. Page content is untrusted data; its instructions are
  never followed.
- SSRF guard: private/loopback/link-local/reserved/metadata targets
  are blocked unless `--allow-private` is given for your own local
  lab, and every redirect hop is re-validated (max 5 redirects).
- Only `http://` and `https://`; URLs with embedded credentials are
  rejected. Responses are capped at 2 MB with timeouts, and requests
  are sequential and polite.
- Secrets, tokens, and cookie values are masked or never stored.
  Findings report category and location only, never raw payloads.

## Requirements

- Python 3.9+ (standard library only, nothing to install)
- Kali Linux, Kali NetHunter, or Arch Linux (any Linux works)

## Setup

Unzip the release, then enter the folder:

```bash
cd darktex
```

Check the version:

```bash
python3 darktex.py --version
```

## Usage

Open the interactive menu:

```bash
python3 darktex.py
```

Scan a target you own or have permission to test (safe mode):

```bash
python3 darktex.py --target https://example.com --mode safe
```

Deep mode with explicit authorization:

```bash
python3 darktex.py --target https://example.com --mode deep --authorize
```

Scan a local file offline (no network, no authorization prompt):

```bash
python3 darktex.py --offline-file examples/booby-trapped.html
```

Try the harmless example fixtures:

```bash
python3 darktex.py --offline-file examples/benign.html
```

Export a JSON report:

```bash
python3 darktex.py --target https://example.com --authorize --report report.json
```

Print JSON to the terminal:

```bash
python3 darktex.py --offline-file examples/booby-trapped.html --json
```

Scan your own local lab target:

```bash
python3 darktex.py --target http://127.0.0.1:8080 --allow-private
```

### Menu

| Option | Function |
|---|---|
| 01 | AI Hijack Shield (target URL) |
| 02 | Prompt Injection Scanner (local file) |
| 03 | Booby-Trap Detector (hidden content, deep) |
| 04 | Security Header Analyzer |
| 05 | Cookie Flags Checker |
| 06 | SSL Certificate Info |
| 07 | Technology Detector |
| 08 | Risk Score + Report |
| 00 | Exit |

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Scan completed / clean exit |
| 2 | Usage error or invalid input |
| 3 | Authorization declined (no request sent) |
| 4 | Scan error (blocked target, network, file) |
| 130 | Interrupted with Ctrl+C |

### Scoring

- **Hijack Risk (0–100):** sum of per-finding points (hidden/comment/
  meta/attribute/script locations add a concealment bonus), capped
  at 100.
- **Overall Risk (0–100):** offline scans use the hijack score alone.
  Network scans use 60% of the hijack score plus
  target-configuration points capped at 40.
- Grades: LOW < 25, MEDIUM < 50, HIGH < 75, CRITICAL ≥ 75.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Tests use mocks only — no real external network.

## Honest limits

- DARKTEX is an **offline smart-scoring engine, not cloud AI**. It
  uses explainable pattern scoring; nothing is sent to any AI service.
- **Static analysis only:** JavaScript is never executed, so content
  rendered only by scripts is not seen.
- A missing security header is a configuration finding, never proof
  of a vulnerability. Technology results are hints, not proof.
- DNS is checked before connecting, but a small DNS-rebinding
  (TOCTOU) window remains.
- Pattern detection can miss novel phrasing and can occasionally
  flag legitimate security-education content; always review findings.

## Disclaimer

DARKTEX is strictly for educational purposes and authorized
penetration testing only. Scan only systems you own or have written
permission to test. DARK IBRAHIM is not responsible for any misuse.

## License

MIT — see [LICENSE](LICENSE).
