# Changelog

All notable changes to DARKTEX are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/),
and this project uses semantic-style version numbers chosen by
DARK IBRAHIM.

## [4.0.8] - 2026-12-05

### Added
- Initial release of DARKTEX, the AI-Powered Security Tool with
  AI Hijack Shield, by DARK IBRAHIM.
- Full-red ASCII banner with Red Hat hacker style terminal: yellow
  menu numbers, red category boxes, narrow phone-friendly ISF layout.
  `--no-color` and `NO_COLOR` support; colours off when not a TTY.
- AI Hijack Shield: prompt-injection detection across visible text,
  hidden elements, HTML comments, meta tags, alt/title attributes,
  and script/JSON-LD text, with an explainable 0-100 Hijack Risk
  score (category, location, reason, points per finding).
- Bengali/Banglish prompt-injection input patterns; tool display and
  reports remain English-only.
- Target analysis: status/redirect chain, security headers, cookie
  flags, TLS certificate expiry/issuer/hostname match, technology
  hints, mixed-content count, and form analysis.
- Safe and deep modes. Deep mode adds robots.txt/security.txt checks
  and same-origin sampling of up to 5 pages.
- Offline local-file scanning with no network access.
- TXT/JSON report export with unique, non-overwriting filenames.
- Authorization gate (y/n) before any network scan, SSRF guard with
  per-redirect re-validation, 2 MB response cap, timeouts, secret
  redaction, and no raw payload printing.
- Harmless example fixtures: `examples/booby-trapped.html` and
  `examples/benign.html`.
- Automated test suite (stdlib unittest, mocked network/DNS) and
  GitHub Actions CI workflow.
