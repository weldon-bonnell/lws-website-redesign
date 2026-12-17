# LWS Website Redesign — Non-Live Draft Preview Pipeline

**Unit:** Learner Well-Being and Success (LWS), Faculty of Medicine, Memorial University of Newfoundland  
**Live Non-Live Draft Preview (`v0.1` — Phase 1, Layer 1):**  
https://weldon-bonnell.github.io/lws-website-redesign/

> **Note:** Every generated preview page includes `<meta name="robots" content="noindex, nofollow">`, `robots.txt` (`Disallow: /`), and a persistent **`LAYER 1 STRUCTURE PREVIEW`** ribbon. Nothing in this repository modifies `mun.ca`.

## Active Phase: Phase 1 — Layer 1 (`v0.1`: Pure 1-to-1 Content Relocation)

- **Structure Preview:** [LWS Draft Home](https://weldon-bonnell.github.io/lws-website-redesign/) · [Review Summary & 10 Priority Decisions (`P-01`–`P-10`)](https://weldon-bonnell.github.io/lws-website-redesign/_audit/)
- **Dual-Link Review Tracker:** `data/site_map_tracker.csv` & `data/LWS_Layer1_Restructuring_Review.xlsx` (3 tabs, ready to upload to Google Sheets with clickable Old Live MUN URLs and New Draft URLs).
- **Version Control & Hosting:** Version-controlled on GitHub (`main` branch, tagged cleanly per review gate: `v0.1` -> `v0.2` -> `v0.3` -> `v1.0` -> `v2.0`). Pushing to `main` automatically runs all unit/integration tests and redeploys GitHub Pages via `.github/workflows/deploy-pages.yml`. Internal planning documents in `/docs/` stay local-only via `.gitignore`.

## Quick Local Commands

```bash
# Set up virtual environment
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Run automated verification suite
.venv/bin/python -m unittest discover -s tests -v

# Rebuild Layer 1 (v0.1) from offline snapshot
.venv/bin/python -m scripts.run_layer1_pipeline --skip-scrape \
  --base-url https://weldon-bonnell.github.io/lws-website-redesign

# Serve locally on port 8000
.venv/bin/python -m http.server -d dist 8000
```

When Gate 1 review is complete, update `data/site_map_tracker.csv` (or pass an exported Google Sheet `.xlsx`) and advance to Layer 1.5 (`v0.2`):

```bash
.venv/bin/python -m scripts.run_layer1_5_pipeline \
  --tracker data/site_map_tracker.csv \
  --base-url https://weldon-bonnell.github.io/lws-website-redesign
```
