# uvicorn main:app --reload

from collections import Counter
from typing import Optional

import pandas as pd
from fastapi import FastAPI, Query

from flatten_po import load_po_data
from dq_checks import (
    dedup_headers,
    filter_items_by_headers,
    check_zero_or_negative_values,
    check_duplicate_pos,
    check_missing_supplier_company_name,
    check_missing_item_id,
    check_header_vs_items_totals,
    check_zero_or_negative_header_grand_amount,
    check_missing_description,
    check_pos_with_no_items,   # ✅ NEW
)

app = FastAPI(title="SAP PO Data Quality API (DEDUP SAFE)")

# -----------------------------
# LOAD + DEDUP AT STARTUP
# -----------------------------
df_h_raw, df_i_raw = load_po_data()

df_h = dedup_headers(df_h_raw)
df_i = filter_items_by_headers(df_i_raw, df_h)

TOTAL_POS = len(df_h)
TOTAL_ITEMS = len(df_i)

# -----------------------------
# SUMMARY (MATCHES CLI)
# -----------------------------
@app.get("/dq/summary")
def dq_summary():
    zero_vals = check_zero_or_negative_values(df_i.copy())
    dup = check_duplicate_pos(df_h_raw.copy())  # raw view
    miss_sup = check_missing_supplier_company_name(df_h.copy())
    miss_item = check_missing_item_id(df_i.copy())
    totals = check_header_vs_items_totals(df_h.copy(), df_i.copy())
    hdr_zero = check_zero_or_negative_header_grand_amount(df_h.copy())
    miss_desc = check_missing_description(df_i.copy())
    no_items = check_pos_with_no_items(df_h.copy(), df_i.copy())  # ✅ NEW

    return {
        "total_pos_deduped": TOTAL_POS,
        "total_items_deduped": TOTAL_ITEMS,

        "items_missing_description": miss_desc["items_missing_description"],

        "items_zero_or_negative_qty": zero_vals["items_zero_or_negative_qty"],
        "items_zero_or_negative_unit_price": zero_vals["items_zero_or_negative_unit_price"],
        "items_zero_or_negative_total": zero_vals["items_zero_or_negative_total"],

        "duplicate_pos_count": dup["duplicate_pos_count"],

        "unique_pos_missing_supplier_company_name":
            miss_sup["unique_pos_missing_supplier_company_name"],

        "items_missing_item_id": miss_item["items_missing_item_id"],
        "unique_pos_with_missing_item_id":
            miss_item["unique_pos_with_missing_item_id"],

        # ✅ NEW
        "pos_with_no_items": no_items["pos_with_no_items_count"],

        "pos_with_header_item_total_mismatch":
            totals["pos_with_amount_mismatch"],

        "header_greater_count": totals["header_greater_count"],
        "items_greater_count": totals["items_greater_count"],

        "header_inflation_gt_100": totals["header_inflation_gt_100_count"],
        "header_inflation_1_to_100": totals["header_inflation_1_to_100_count"],

        "items_inflation_gt_100": totals["items_inflation_gt_100_count"],
        "items_inflation_1_to_100": totals["items_inflation_1_to_100_count"],

        "pos_zero_or_negative_grand_amount":
            hdr_zero["pos_zero_or_negative_grand_amount"],
    }


# -----------------------------
# DUPLICATE POs (RAW VIEW)
# -----------------------------
@app.get("/dq/duplicates/pos")
def dq_duplicate_pos_api(po_id: Optional[str] = Query(default=None)):
    po_ids = df_h_raw["purchase_order_id"].tolist()
    counts = Counter(po_ids)
    dup_pos = [po for po, cnt in counts.items() if cnt > 1]

    if po_id:
        if po_id not in dup_pos:
            return {"message": f"PO {po_id} is not duplicated in this dataset", "variants": []}

        variants = df_h_raw[df_h_raw["purchase_order_id"] == po_id]
        return {
            "purchase_order_id": po_id,
            "variant_count": int(len(variants)),
            "variants": variants.to_dict(orient="records"),
        }

    result = []
    for po in dup_pos:
        rows = df_h_raw[df_h_raw["purchase_order_id"] == po]
        result.append({
            "purchase_order_id": po,
            "variant_count": int(len(rows)),
            "variants_sample": rows.head(5).to_dict(orient="records"),
        })

    return result


# -----------------------------
# ZERO / NEGATIVE ITEMS
# -----------------------------
@app.get("/dq/items/zero-values")
def dq_items_zero_values():
    return check_zero_or_negative_values(df_i.copy())


# -----------------------------
# SUPPLIER MISSING NAME
# -----------------------------
@app.get("/dq/suppliers/missing-name")
def dq_suppliers_missing_name():
    return check_missing_supplier_company_name(df_h.copy())


# -----------------------------
# ITEMS MISSING ID
# -----------------------------
@app.get("/dq/items/missing-item-id")
def dq_items_missing_item_id(po_id: Optional[str] = Query(default=None)):
    miss_item = check_missing_item_id(df_i.copy())

    if po_id:
        bad = df_i[
            (df_i["purchase_order_id"] == po_id)
            & (df_i["item_id"].isna() | (df_i["item_id"].str.strip() == ""))
        ]
        return {
            "purchase_order_id": po_id,
            "items_missing_item_id": int(len(bad)),
            "items": bad.to_dict(orient="records"),
        }

    return miss_item


# -----------------------------
# POs WITH NO ITEMS  (with PO FILTER)
# -----------------------------
@app.get("/dq/pos/no-items")
def dq_pos_with_no_items(po_id: Optional[str] = Query(default=None)):
    return check_pos_with_no_items(df_h.copy(), df_i.copy(), po_id=po_id)

# -----------------------------
# HEADER vs ITEMS TOTALS (WITH PO FILTER)
# -----------------------------
@app.get("/dq/pos/header-vs-items-totals")
def dq_header_vs_items_totals_api(
    po_id: Optional[str] = Query(default=None),
    direction: Optional[str] = Query(
        default=None,
        description="header_greater, items_greater, header_gt_100, header_1_to_100, items_gt_100, items_1_to_100",
    ),
):
    totals = check_header_vs_items_totals(df_h.copy(), df_i.copy())

    # ---------- PO FILTER ----------
    if po_id:
        df_h_local = df_h.copy()
        df_i_local = df_i.copy()

        df_h_local["grand_amount"] = pd.to_numeric(df_h_local["grand_amount"], errors="coerce")
        df_h_local["tax"] = pd.to_numeric(df_h_local["tax"], errors="coerce")
        df_i_local["total"] = pd.to_numeric(df_i_local["total"], errors="coerce")

        item_sum = df_i_local.groupby("purchase_order_id")["total"].sum().reset_index()
        item_sum = item_sum.rename(columns={"total": "total_items_sum"})

        merged = df_h_local.merge(item_sum, on="purchase_order_id", how="left")
        merged["expected_grand_amount"] = merged["total_items_sum"] + merged["tax"]
        merged["diff"] = merged["grand_amount"] - merged["expected_grand_amount"]
        merged["abs_diff"] = merged["diff"].abs()

        row = merged[merged["purchase_order_id"] == po_id]

        if row.empty:
            return {"message": f"PO {po_id} not found in deduped dataset"}

        items_po = df_i_local[df_i_local["purchase_order_id"] == po_id]

        return {
            "purchase_order_id": po_id,
            "header_vs_items": row.to_dict(orient="records"),
            "items": items_po.to_dict(orient="records"),
        }

    # ---------- DIRECTION FILTERS ----------
    if direction == "header_greater":
        return {"count": totals["header_greater_count"], "sample": totals["header_greater_sample"]}

    if direction == "items_greater":
        return {"count": totals["items_greater_count"], "sample": totals["items_greater_sample"]}

    if direction == "header_gt_100":
        return {"count": totals["header_inflation_gt_100_count"], "sample": totals["header_inflation_gt_100_sample"]}

    if direction == "header_1_to_100":
        return {"count": totals["header_inflation_1_to_100_count"], "sample": totals["header_inflation_1_to_100_sample"]}

    if direction == "items_gt_100":
        return {"count": totals["items_inflation_gt_100_count"], "sample": totals["items_inflation_gt_100_sample"]}

    if direction == "items_1_to_100":
        return {"count": totals["items_inflation_1_to_100_count"], "sample": totals["items_inflation_1_to_100_sample"]}

    return totals


# -----------------------------
# ZERO HEADER AMOUNT
# -----------------------------
@app.get("/dq/pos/zero-header-amount")
def dq_zero_header_grand_amount_api():
    return check_zero_or_negative_header_grand_amount(df_h.copy())


# -----------------------------
# HEALTH
# -----------------------------
@app.get("/health")
def health():
    return {"status": "ok"}
