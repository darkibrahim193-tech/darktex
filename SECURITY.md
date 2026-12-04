# Security Policy

## Supported version

| Version | Supported |
|---|---|
| 4.0.8 | Yes |

## Authorized use only

DARKTEX is a defensive scanner. Use it only on systems you own or
have written permission to test. The tool asks for authorization
before every network scan, blocks private/local targets by default,
never executes JavaScript, never follows instructions found in page
content, and never prints secrets or raw injection payloads.

## Reporting a vulnerability

If you find a security issue in DARKTEX itself (for example a way a
malicious page could make the scanner leak data or reach a blocked
address), please report it privately:

- Telegram: https://t.me/Hunter_1B4H14
- GitHub: https://github.com/darkibrahim193-tech

Please include the DARKTEX version, your platform (Kali Linux, Kali
NetHunter, or Arch Linux), and clear steps to reproduce. Do not
include real secrets, passwords, or tokens in your report.

## Known limits

- Offline smart-scoring engine, not cloud AI; static analysis only.
- A small DNS-rebinding (TOCTOU) window remains after the SSRF check.
- Pattern detection can miss novel phrasing; review findings manually.
