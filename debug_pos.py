import json
from collections import Counter

RAW_PATH = "po_raw_2024_and_2025.jsonl"

def debug_pos():
    ids = []
    null_ids = 0

    with open(RAW_PATH, "r", encoding="utf-8") as f:
        for line in f:
            h = json.loads(line)
            po_id = h.get("purchase_order_id")
            if po_id is None:
                null_ids += 1
            else:
                ids.append(po_id)

    print(f"Total lines in file:    {len(ids) + null_ids}")
    print(f"Lines with null PO ID:  {null_ids}")
    print(f"Unique non-null PO IDs: {len(set(ids))}")

    # optional: show any PO IDs that appear multiple times
    c = Counter(ids)
    multi = [po for po, cnt in c.items() if cnt > 1]
    print(f"POs appearing >1 time:  {len(multi)}")
    for po in multi[:10]:
        print(f"  {po}: {c[po]} rows")

if __name__ == "__main__":
    debug_pos()
