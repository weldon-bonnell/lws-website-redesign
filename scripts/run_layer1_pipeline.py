"""One-command orchestrator for Phase 1 — Layer 1 (v0.1.0) pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from scripts.build_site import build_static_site
from scripts.common import LWS_ROOT_URL
from scripts.generate_tracker import export_tracker_csv, export_tracker_xlsx
from scripts.map_layer1 import (
    DEFAULT_RULES_PATH,
    load_mapping_rules,
    map_snapshot_to_content,
    write_content_files,
)
from scripts.scrape_legacy import crawl_lws_site, load_snapshot


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the Phase 1 — Layer 1 (v0.1) LWS website relocation pipeline."
    )
    parser.add_argument(
        "--skip-scrape",
        action="store_true",
        help="Reuse existing /legacy_snapshot/ instead of re-crawling live mun.ca",
    )
    parser.add_argument("--root-url", default=LWS_ROOT_URL, help="Seed LWS root URL")
    parser.add_argument("--delay", type=float, default=0.15, help="Crawl request delay (seconds)")
    parser.add_argument("--snapshot-dir", default="legacy_snapshot", help="Offline snapshot dir")
    parser.add_argument("--rules", default=str(DEFAULT_RULES_PATH), help="Mapping rules JSON")
    parser.add_argument("--content-dir", default="content/pages", help="Structured content dir")
    parser.add_argument("--csv-out", default="data/site_map_tracker.csv", help="Tracker CSV path")
    parser.add_argument(
        "--xlsx-out",
        default="data/LWS_Layer1_Restructuring_Review.xlsx",
        help="Tracker 3-tab XLSX path",
    )
    parser.add_argument("--dist-dir", default="dist", help="Static HTML output dir")
    parser.add_argument(
        "--base-url",
        default="http://localhost:8000",
        help="Preview base URL used in tracker new_draft_url links",
    )
    args = parser.parse_args()

    if not args.skip_scrape:
        manifest = crawl_lws_site(
            root_url=args.root_url,
            output_dir=Path(args.snapshot_dir),
            delay=args.delay,
        )
        print(f"[1/4] Scraped {manifest['total_pages_crawled']} live LWS pages into {args.snapshot_dir}/")
    else:
        print(f"[1/4] Reusing offline snapshot in {args.snapshot_dir}/ (--skip-scrape)")

    snapshot = load_snapshot(args.snapshot_dir)
    rules = load_mapping_rules(args.rules)
    pages, tracker_rows = map_snapshot_to_content(snapshot, rules)
    write_content_files(pages, args.content_dir)
    print(f"[2/4] Mapped {len(pages)} canonical pages into {args.content_dir}/")

    csv_path = export_tracker_csv(tracker_rows, args.csv_out, base_url=args.base_url)
    xlsx_path = export_tracker_xlsx(
        tracker_rows, pages, args.xlsx_out, base_url=args.base_url, rules=rules
    )
    print(
        f"[3/4] Generated tracker ({len(tracker_rows)} rows): {csv_path}"
        + (f" & {xlsx_path}" if xlsx_path else "")
    )

    dist_path = build_static_site(pages, tracker_rows, args.dist_dir, rules=rules)
    html_count = len(list(dist_path.rglob("*.html")))
    print(f"[4/4] Built {html_count} static preview HTML pages into {dist_path}/")


if __name__ == "__main__":
    main()
