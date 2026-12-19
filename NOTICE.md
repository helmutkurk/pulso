# Notices

Pulso's own code and documentation are MIT licensed (`LICENSE`). Third-party material keeps its
own licence. This is a summary; the licence files shipped inside each package are authoritative.

## Icons: Lucide

The web app bundles the icons it uses from `lucide-react` (<https://lucide.dev>): ISC, with the
Feather-derived icons under MIT. The licence text:

```text
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Trained model data

The experimental sleep-stage parameters in `src/pulso/analytics/models/` were learned from
PhysioNet *sleep-accel* 1.0.0 (Walch, 2019; <https://doi.org/10.13026/hmhs-py35>), licensed under
the Open Data Commons Attribution License 1.0. The MIT licence does not relicense that database.
Keep [`src/pulso/analytics/models/NOTICE`](src/pulso/analytics/models/NOTICE) when you
redistribute the model or its validation report.

## Ported methods: LeonardSEO wearable5.0

`src/pulso/analytics/history_rr.py` and the nightly aggregation in
`src/pulso/analytics/temperature.py` port methods and code from LeonardSEO's wearable5.0
(`python/whoop5/experimental.py`: `rmssd_ms`, `_clean_rr`, `respiratory_rate`, `spo2_windows`;
`re/validate_own_strap.py`: `night_metrics`). Its findings (`FINDINGS.md` §8, §12, §13, §18)
also ground the millisecond R-R unit and the F82 SpO2 decoding (docs/science.md §4.6, §5.1–5.2).
`src/pulso/analytics/whoop_scores.py` ports the score formulas and constants of `re/score_formulas.py`
(`day_strain`, `strain_need_ms`, `debt_ms`, `sleep_performance`, `recovery_lead`) and the zone edges
of `re/hrr_zones.py`, as documented in `re/SCORE_MODELS.md` (docs/science.md §3.2b, §6.9, §8.2c, §9.3).
Licence of that material:

```text
MIT License

Copyright (c) 2026 LeonardSEO

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Python runtime dependencies

| Package | Licence |
| --- | --- |
| bleak, dbus-fast | MIT |
| FastAPI, annotated-doc | MIT |
| Starlette, Uvicorn | BSD-3-Clause |
| Pydantic, pydantic-core, annotated-types, typing-inspection | MIT |
| typing-extensions | PSF-2.0 |
| anyio, h11, httptools, uvloop, watchfiles, PyYAML | MIT |
| websockets, click, idna, python-dotenv | BSD-3-Clause |
| NumPy | BSD-3-Clause, with bundled parts under 0BSD, MIT, Zlib and CC0-1.0 |
| SciPy | BSD-3-Clause, with bundled libraries under their own terms |

## Web runtime dependencies (included in the built bundle)

React, React DOM, Scheduler, React Router, cookie, set-cookie-parser and uPlot: all MIT.

## Development only (not distributed)

pytest, mypy, Ruff, Vite, Vitest, Oxlint, jsdom and Testing Library (MIT); HTTPX (BSD-3-Clause);
TypeScript and Playwright (Apache-2.0).

## Trademarks

WHOOP is a trademark of its owner. Pulso is an independent project, not affiliated with,
endorsed by or supported by WHOOP. The name is used only to say which device Pulso reads.
