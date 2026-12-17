"""One-command orchestrator for Phase 1 — Layer 1.5 (v0.2) right-sizing pipeline (v0.2.0)."""

from __future__ import annotations

import argparse
from pathlib import Path

from scripts.apply_layer1_5 import (
    DEFAULT_L15_CONFIG_PATH,
    apply_layer1_5_decisions,
    export_redirect_map_csv,
    load_layer1_5_config,
    load_tracker_decisions,
    write_retired_archive,
)
from scripts.audit_gaps import DEFAULT_GAP_CHECKLIST_PATH, load_gap_checklist, run_gap_audit, write_gap_report
from scripts.build_site import build_static_site
from scripts.generate_tracker import export_tracker_csv, export_tracker_xlsx
from scripts.map_layer1 import (
    DEFAULT_RULES_PATH,
    load_mapping_rules,
    map_snapshot_to_content,
    write_content_files,
)
from scripts.scrape_legacy import load_snapshot


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the Phase 1 — Layer 1.5 (v0.2) right-sizing, redirect, and gap-audit pipeline."
    )
    parser.add_argument("--snapshot-dir", default="legacy_snapshot", help="Offline snapshot dir")
    parser.add_argument("--rules", default=str(DEFAULT_RULES_PATH), help="Layer 1 mapping rules JSON")
    parser.add_argument("--config", default=str(DEFAULT_L15_CONFIG_PATH), help="Layer 1.5 config JSON")
    parser.add_argument("--gap-checklist", default=str(DEFAULT_GAP_CHECKLIST_PATH), help="MarComm gap checklist JSON")
    parser.add_argument(
        "--tracker",
        default="data/site_map_tracker.csv",
        help="Input tracker CSV or Google Sheets .xlsx with Layer 1 / 1.5 decisions",
    )
    parser.add_argument(
        "--use-proposed-baseline",
        action="store_true",
        help="Fill blank layer1_5_decision cells from data/layer1_5_config.json proposed baseline",
    )
    parser.add_argument("--content-dir", default="content/pages", help="Active structured content dir")
    parser.add_argument("--retired-dir", default="content/retired", help="Archived retired content dir")
    parser.add_argument("--redirect-csv", default="data/redirect_map.csv", help="Output redirect map CSV")
    parser.add_argument("--gap-report", default="data/layer1_5_gap_report.md", help="Output gap report MD")
    parser.add_argument("--csv-out", default="data/site_map_tracker.csv", help="Synced tracker CSV")
    parser.add_argument(
        "--xlsx-out",
        default="data/LWS_Layer1_Restructuring_Review.xlsx",
        help="Synced 3-tab tracker XLSX",
    )
    parser.add_argument("--dist-dir", default="dist", help="Output static preview dir")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Preview base URL")
    args = parser.parse_args()

    # 1. Rebuild clean immutable Layer 1 baseline from offline snapshot
    snapshot = load_snapshot(args.snapshot_dir)
    rules = load_mapping_rules(args.rules)
    l1_pages, l1_tracker = map_snapshot_to_content(snapshot, rules)
    print(f"[1/6] Loaded offline snapshot baseline ({len(l1_pages)} Layer 1 pages)")

    # 2. Load tracker decisions (CSV or XLSX)
    tracker_path = Path(args.tracker)
    tracker_decisions = load_tracker_decisions(tracker_path) if tracker_path.exists() else l1_tracker
    config = load_layer1_5_config(args.config)

    # 3. Apply Layer 1 moves/renames & Layer 1.5 right-sizing decisions
    res = apply_layer1_5_decisions(
        l1_pages,
        tracker_decisions,
        config=config,
        use_proposed_baseline=args.use_proposed_baseline,
    )
    active_pages = res["active_pages"]
    retired_pages = res["retired_pages"]
    redirect_rows = res["redirect_rows"]
    updated_tracker = res["updated_tracker_rows"]

    for w in res["warnings"]:
        print(f"  [WARN] {w}")

    folded_items = sum(
        len(b.get("items", []))
        for p in active_pages
        for b in p.get("blocks", [])
        if b.get("type") == "accordion_group"
    )
    print(
        f"[2/6] Applied Layer 1.5 right-sizing: {len(active_pages)} active pages, "
        f"{folded_items} folded (+) accordion items, {len(retired_pages)} archived standalone files"
    )

    # 4. Run internal MarComm Section 6 coverage gap audit
    checklist = load_gap_checklist(args.gap_checklist)
    gap_summary = run_gap_audit(active_pages, checklist)
    write_gap_report(gap_summary, args.gap_report)
    print(
        f"[3/6] MarComm Section 6 gap audit: {gap_summary['covered_count']} covered, "
        f"{gap_summary['missing_count']} missing placeholders inserted -> {args.gap_report}"
    )

    # 5. Persist active content, retired archive, redirect map, and synced tracker CSV/XLSX
    write_content_files(active_pages, args.content_dir)
    write_retired_archive(retired_pages, args.retired_dir)
    export_redirect_map_csv(redirect_rows, args.redirect_csv, base_url=args.base_url)
    export_tracker_csv(updated_tracker, args.csv_out, base_url=args.base_url)
    export_tracker_xlsx(
        updated_tracker,
        active_pages,
        args.xlsx_out,
        base_url=args.base_url,
        rules=rules,
        gap_summary=gap_summary,
    )
    print(
        f"[4/6] Wrote {args.content_dir}/, {args.retired_dir}/, and {args.redirect_csv} "
        f"({len(redirect_rows)} legacy URL mappings)"
    )
    print(f"[5/6] Synced {args.csv_out} & {args.xlsx_out}")

    # 6. Build wireframe v0.2 static site with single-level (+) accordions & gap placeholders
    dist_path = build_static_site(
        active_pages,
        updated_tracker,
        args.dist_dir,
        rules=rules,
        stage="layer1.5",
        redirect_rows=redirect_rows,
        gap_summary=gap_summary,
    )
    html_count = len(list(dist_path.rglob("*.html")))
    print(f"[6/6] Built {html_count} Layer 1.5 HTML preview pages into {dist_path}/")


if __name__ == "__main__":
    main()
