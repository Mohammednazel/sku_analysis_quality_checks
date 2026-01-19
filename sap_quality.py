import json
import os
from collections import Counter

RAW_PATH = "po_raw_1_years_latest.jsonl"

def analyze_items_and_size():
    po_item_counts = Counter()
    total_bytes = 0

    with open(RAW_PATH, "r", encoding="utf-8") as f:
        for line in f:
            total_bytes += len(line.encode("utf-8"))
            h = json.loads(line)

            po_id = h.get("purchase_order_id")
            items = (h.get("to_items") or {}).get("results") or []
            po_item_counts[po_id] += len(items)

    # basic stats
    total_pos = len(po_item_counts)
    total_items = sum(po_item_counts.values())
    avg_items_per_po = total_items / total_pos if total_pos else 0

    size_mb = total_bytes / (1024 * 1024)

    print(f"POs in sample:           {total_pos}")
    print(f"Total item rows:         {total_items}")
    print(f"Average items per PO:    {avg_items_per_po:.2f}")
    print(f"Sample JSON size on disk: {size_mb:.2f} MB")

    # rough estimate for 3 months assuming this is 1 month
    est_3m_mb = size_mb * 3
    print(f"Estimated size for 3 months (raw JSON): ~{est_3m_mb:.2f} MB")

    # optional: top POs by item count
    print("\nTop 10 POs by item count:")
    for po_id, cnt in po_item_counts.most_common(10):
        print(f"  PO {po_id}: {cnt} items")

if __name__ == "__main__":
    analyze_items_and_size()
