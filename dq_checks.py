import json
import pandas as pd
from flatten_po import load_po_data


# -----------------------------
# DEDUP HELPERS
# -----------------------------
def dedup_headers(df_h: pd.DataFrame) -> pd.DataFrame:
    return df_h.drop_duplicates(subset=["purchase_order_id"], keep="first").copy()


def filter_items_by_headers(df_i: pd.DataFrame, df_h_dedup: pd.DataFrame) -> pd.DataFrame:
    return df_i[df_i["purchase_order_id"].isin(df_h_dedup["purchase_order_id"])].copy()


# -----------------------------
# BASIC CHECKS
# -----------------------------
def check_missing_description(df_i: pd.DataFrame):
    bad = df_i[df_i["description"].isna() | (df_i["description"].str.strip() == "")]
    pos_with_issue = bad["purchase_order_id"].dropna().unique().tolist()
    return {
        "items_missing_description": int(len(bad)),
        "unique_pos_affected": int(len(pos_with_issue)),
        "pos_list": pos_with_issue,
        "sample": bad.head(20).to_dict(orient="records"),
    }


def check_zero_or_negative_values(df_i: pd.DataFrame):
    for col in ["quantity", "unit_price", "total"]:
        df_i[col] = pd.to_numeric(df_i[col], errors="coerce")

    zero_qty = df_i[df_i["quantity"] <= 0]
    zero_price = df_i[df_i["unit_price"] <= 0]
    zero_total = df_i[df_i["total"] <= 0]

    return {
        "items_zero_or_negative_qty": int(len(zero_qty)),
        "items_zero_or_negative_unit_price": int(len(zero_price)),
        "items_zero_or_negative_total": int(len(zero_total)),
        "pos_zero_or_negative_qty": zero_qty["purchase_order_id"].dropna().unique().tolist(),
        "pos_zero_or_negative_unit_price": zero_price["purchase_order_id"].dropna().unique().tolist(),
        "pos_zero_or_negative_total": zero_total["purchase_order_id"].dropna().unique().tolist(),
        "sample_zero_qty": zero_qty.head(20).to_dict(orient="records"),
        "sample_zero_price": zero_price.head(20).to_dict(orient="records"),
        "sample_zero_total": zero_total.head(20).to_dict(orient="records"),
    }


def check_duplicate_pos(df_h: pd.DataFrame):
    c = df_h["purchase_order_id"].value_counts()
    dup = c[c > 1]
    return {
        "duplicate_pos_count": int(len(dup)),
        "duplicate_pos_list": dup.index.tolist(),
        "duplicate_pos_sample": dup.head(10).to_dict(),
    }


def check_missing_supplier_company_name(df_h: pd.DataFrame):
    bad = df_h[
        df_h["supplier_company_name"].isna()
        | (df_h["supplier_company_name"].str.strip() == "")
    ]
    pos_with_issue = bad["purchase_order_id"].dropna().unique().tolist()

    return {
        "unique_pos_missing_supplier_company_name": int(len(pos_with_issue)),
        "pos_list": pos_with_issue,
        "sample": bad[
            ["purchase_order_id", "supplier_company_name", "supplier_email"]
        ].head(20).to_dict(orient="records"),
    }


def check_missing_item_id(df_i: pd.DataFrame):
    bad = df_i[df_i["item_id"].isna() | (df_i["item_id"].str.strip() == "")]
    pos_with_issue = bad["purchase_order_id"].dropna().unique().tolist()

    return {
        "items_missing_item_id": int(len(bad)),
        "unique_pos_with_missing_item_id": int(len(pos_with_issue)),
        "pos_list": pos_with_issue,
        "sample": bad.head(20).to_dict(orient="records"),
    }


# -----------------------------
# NEW: POs WITH NO ITEMS
# -----------------------------
def check_pos_with_no_items(df_h: pd.DataFrame, df_i: pd.DataFrame, po_id: str = None):
    header_pos = set(df_h["purchase_order_id"].dropna().unique())
    item_pos = set(df_i["purchase_order_id"].dropna().unique())

    pos_with_no_items = sorted(list(header_pos - item_pos))

    # -------- PO FILTER MODE --------
    if po_id:
        if po_id not in header_pos:
            return {
                "purchase_order_id": po_id,
                "status": "PO not found in headers"
            }

        if po_id in pos_with_no_items:
            header_row = df_h[df_h["purchase_order_id"] == po_id]
            return {
                "purchase_order_id": po_id,
                "has_items": False,
                "reason": "PO exists in header but has ZERO items",
                "header": header_row.to_dict(orient="records"),
            }
        else:
            return {
                "purchase_order_id": po_id,
                "has_items": True,
                "reason": "PO has items",
            }

    # -------- NORMAL MODE --------
    sample = df_h[df_h["purchase_order_id"].isin(pos_with_no_items)] \
        .head(20) \
        .to_dict(orient="records")

    return {
        "pos_with_no_items_count": len(pos_with_no_items),
        "pos_list": pos_with_no_items,
        "sample": sample,
    }


# -----------------------------
# HEADER VS ITEMS TOTALS
# -----------------------------
def check_header_vs_items_totals(df_h: pd.DataFrame, df_i: pd.DataFrame):
    df_h["grand_amount"] = pd.to_numeric(df_h["grand_amount"], errors="coerce")
    df_h["tax"] = pd.to_numeric(df_h["tax"], errors="coerce")
    df_i["total"] = pd.to_numeric(df_i["total"], errors="coerce")

    item_sum = df_i.groupby("purchase_order_id")["total"].sum().reset_index()
    item_sum = item_sum.rename(columns={"total": "total_items_sum"})

    merged = df_h.merge(item_sum, on="purchase_order_id", how="left")

    merged["expected_grand_amount"] = merged["total_items_sum"] + merged["tax"]
    merged["diff"] = merged["grand_amount"] - merged["expected_grand_amount"]
    merged["abs_diff"] = merged["diff"].abs()

    mismatches = merged[merged["abs_diff"] > 1]
    header_greater = mismatches[mismatches["diff"] > 0]
    items_greater = mismatches[mismatches["diff"] < 0]

    header_inflation_gt_100 = header_greater[header_greater["abs_diff"] > 100]
    header_inflation_1_to_100 = header_greater[
        (header_greater["abs_diff"] > 1) & (header_greater["abs_diff"] <= 100)
    ]

    items_inflation_gt_100 = items_greater[items_greater["abs_diff"] > 100]
    items_inflation_1_to_100 = items_greater[
        (items_greater["abs_diff"] > 1) & (items_greater["abs_diff"] <= 100)
    ]

    return {
        "pos_with_amount_mismatch": int(len(mismatches)),
        "header_greater_count": int(len(header_greater)),
        "items_greater_count": int(len(items_greater)),

        "header_inflation_gt_100_count": int(len(header_inflation_gt_100)),
        "header_inflation_1_to_100_count": int(len(header_inflation_1_to_100)),
        "items_inflation_gt_100_count": int(len(items_inflation_gt_100)),
        "items_inflation_1_to_100_count": int(len(items_inflation_1_to_100)),

        "header_greater_sample": header_greater.head(20).to_dict(orient="records"),
        "items_greater_sample": items_greater.head(20).to_dict(orient="records"),
        "header_inflation_gt_100_sample": header_inflation_gt_100.head(20).to_dict(orient="records"),
        "header_inflation_1_to_100_sample": header_inflation_1_to_100.head(20).to_dict(orient="records"),
        "items_inflation_gt_100_sample": items_inflation_gt_100.head(20).to_dict(orient="records"),
        "items_inflation_1_to_100_sample": items_inflation_1_to_100.head(20).to_dict(orient="records"),
    }


def check_zero_or_negative_header_grand_amount(df_h: pd.DataFrame):
    df_h["grand_amount"] = pd.to_numeric(df_h["grand_amount"], errors="coerce")
    zero_or_neg = df_h[df_h["grand_amount"] <= 0]

    return {
        "pos_zero_or_negative_grand_amount": int(len(zero_or_neg)),
        "pos_list": zero_or_neg["purchase_order_id"].dropna().unique().tolist(),
        "sample": zero_or_neg[["purchase_order_id", "supplier_company_name", "grand_amount"]]
                  .head(20)
                  .to_dict(orient="records"),
    }


# -----------------------------
# RUN ALL CHECKS
# -----------------------------
def run_all_checks():
    df_h_raw, df_i_raw = load_po_data()

    total_pos_raw = len(df_h_raw)
    total_items_raw = len(df_i_raw)

    df_h = dedup_headers(df_h_raw)
    df_i = filter_items_by_headers(df_i_raw, df_h)

    total_pos_dedup = len(df_h)
    total_items_dedup = len(df_i)

    report = {}

    report["raw_counts"] = {
        "total_pos_with_duplicates": int(total_pos_raw),
        "total_items_with_duplicates": int(total_items_raw),
        "total_pos_without_duplicates": int(total_pos_dedup),
        "total_items_without_duplicates": int(total_items_dedup),
    }

    report["duplicates"] = check_duplicate_pos(df_h_raw)
    report["missing_description"] = check_missing_description(df_i)
    report["zero_values"] = check_zero_or_negative_values(df_i)
    report["missing_supplier_company_name"] = check_missing_supplier_company_name(df_h)
    report["missing_item_id"] = check_missing_item_id(df_i)
    report["pos_with_no_items"] = check_pos_with_no_items(df_h, df_i)
    report["header_item_totals"] = check_header_vs_items_totals(df_h, df_i)
    report["header_zero_grand"] = check_zero_or_negative_header_grand_amount(df_h)

    print("=== Data Quality Summary (DEDUPED) ===")
    print(f"Raw POs (with duplicates): {total_pos_raw}")
    print(f"Raw Items (with duplicates): {total_items_raw}")
    print(f"Unique POs (deduped): {total_pos_dedup}")
    print(f"Unique Items (deduped): {total_items_dedup}")
    print("----------------------------------")

    print(f"- Items missing description: {report['missing_description']['items_missing_description']}")
    print(f"- Items zero/neg quantity: {report['zero_values']['items_zero_or_negative_qty']}")
    print(f"- Items zero/neg unit_price: {report['zero_values']['items_zero_or_negative_unit_price']}")
    print(f"- Items zero/neg total: {report['zero_values']['items_zero_or_negative_total']}")
    print(f"- Duplicate POs: {report['duplicates']['duplicate_pos_count']}")
    print(f"- Unique POs missing supplier_company_name: {report['missing_supplier_company_name']['unique_pos_missing_supplier_company_name']}")
    print(f"- Items missing item_id: {report['missing_item_id']['items_missing_item_id']}")
    print(f"- Unique POs with missing item_id: {report['missing_item_id']['unique_pos_with_missing_item_id']}")
    print(f"- POs with NO items: {report['pos_with_no_items']['pos_with_no_items_count']}")

    h = report["header_item_totals"]

    print(f"- POs with header vs item total mismatch: {h['pos_with_amount_mismatch']}")
    print(f"- POs where HEADER > items: {h['header_greater_count']}")
    print(f"- POs where ITEMS > header: {h['items_greater_count']}")
    print(f"- 🚨 POs with header inflation > 100: {h['header_inflation_gt_100_count']}")
    print(f"- ⚠️ POs with header inflation 1–100: {h['header_inflation_1_to_100_count']}")
    print(f"- 🚨 POs with ITEMS inflation > 100: {h['items_inflation_gt_100_count']}")
    print(f"- ⚠️ POs with ITEMS inflation 1–100: {h['items_inflation_1_to_100_count']}")

    with open("sap_po_dq_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    run_all_checks()
