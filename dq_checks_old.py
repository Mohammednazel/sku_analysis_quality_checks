# # dq_checks.py
# import json
# import pandas as pd
# from flatten_po import load_po_data


# def check_missing_description(df_i: pd.DataFrame):
#     bad = df_i[df_i["description"].isna() | (df_i["description"].str.strip() == "")]
#     pos_with_issue = bad["purchase_order_id"].dropna().unique().tolist()
#     return {
#         "items_missing_description": int(len(bad)),
#         "pos_affected": int(len(pos_with_issue)),
#         "pos_list": pos_with_issue,
#         "sample": bad.head(20).to_dict(orient="records"),
#     }


# def check_zero_or_negative_values(df_i: pd.DataFrame):
#     for col in ["quantity", "unit_price", "total"]:
#         df_i[col] = pd.to_numeric(df_i[col], errors="coerce")

#     zero_qty = df_i[df_i["quantity"] <= 0]
#     zero_price = df_i[df_i["unit_price"] <= 0]
#     zero_total = df_i[df_i["total"] <= 0]

#     pos_zero_qty = zero_qty["purchase_order_id"].dropna().unique().tolist()
#     pos_zero_price = zero_price["purchase_order_id"].dropna().unique().tolist()
#     pos_zero_total = zero_total["purchase_order_id"].dropna().unique().tolist()

#     return {
#         "items_zero_or_negative_qty": int(len(zero_qty)),
#         "pos_zero_or_negative_qty": pos_zero_qty,
#         "items_zero_or_negative_unit_price": int(len(zero_price)),
#         "pos_zero_or_negative_unit_price": pos_zero_price,
#         "items_zero_or_negative_total": int(len(zero_total)),
#         "pos_zero_or_negative_total": pos_zero_total,
#         "sample_zero_qty": zero_qty.head(20).to_dict(orient="records"),
#         "sample_zero_price": zero_price.head(20).to_dict(orient="records"),
#         "sample_zero_total": zero_total.head(20).to_dict(orient="records"),
#     }


# def check_duplicate_pos(df_h: pd.DataFrame):
#     c = df_h["purchase_order_id"].value_counts()
#     dup = c[c > 1]
#     dup_pos_list = dup.index.tolist()
#     return {
#         "duplicate_pos_count": int(len(dup)),
#         "duplicate_pos_list": dup_pos_list,
#         "duplicate_pos_sample": dup.head(10).to_dict(),  # {"4500012086": 3}
#     }


# def check_missing_supplier_company_name(df_h: pd.DataFrame):
#     bad = df_h[
#         df_h["supplier_company_name"].isna()
#         | (df_h["supplier_company_name"].str.strip() == "")
#     ]
#     pos_with_issue = bad["purchase_order_id"].dropna().unique().tolist()
#     return {
#         "pos_missing_supplier_company_name": int(len(pos_with_issue)),
#         "pos_list": pos_with_issue,
#         "sample": bad[
#             ["purchase_order_id", "supplier_company_name", "supplier_email"]
#         ].head(20).to_dict(orient="records"),
#     }


# def check_missing_item_id(df_i: pd.DataFrame):
#     bad = df_i[df_i["item_id"].isna() | (df_i["item_id"].str.strip() == "")]
#     pos_with_issue = bad["purchase_order_id"].dropna().unique().tolist()
#     return {
#         "items_missing_item_id": int(len(bad)),
#         "pos_with_missing_item_id": int(len(pos_with_issue)),
#         "pos_list": pos_with_issue,
#         "sample": bad.head(20).to_dict(orient="records"),
#     }


# def check_header_vs_items_totals(df_h: pd.DataFrame, df_i: pd.DataFrame):
#     """
#     Check if header grand_amount matches items total + tax

#     Categories:
#     - Small differences (<= 1): rounding
#     - Moderate differences (1–100): suspicious
#     - Large differences (> 100): serious header inflation
#     """
#     df_h["grand_amount"] = pd.to_numeric(df_h["grand_amount"], errors="coerce")
#     df_h["subtotal"] = pd.to_numeric(df_h["subtotal"], errors="coerce")
#     df_h["tax"] = pd.to_numeric(df_h["tax"], errors="coerce")
#     df_i["total"] = pd.to_numeric(df_i["total"], errors="coerce")

#     # Sum item totals (pre-tax)
#     item_sum = df_i.groupby("purchase_order_id")["total"].sum().reset_index()
#     item_sum = item_sum.rename(columns={"total": "total_items_sum"})

#     # Merge header with item sums
#     merged = df_h.merge(item_sum, on="purchase_order_id", how="left")

#     # Calculate expected grand_amount (items sum + tax)
#     merged["expected_grand_amount"] = merged["total_items_sum"] + merged["tax"]

#     # Compute diff
#     merged["diff"] = merged["grand_amount"] - merged["expected_grand_amount"]
#     merged["abs_diff"] = merged["diff"].abs()

#     # Mismatch threshold
#     mismatches = merged[merged["abs_diff"] > 1]

#     # Direction
#     header_greater = mismatches[mismatches["diff"] > 0]
#     items_greater = mismatches[mismatches["diff"] < 0]

#     # New: Serious header inflation > 100
#     header_inflation_gt_100 = header_greater[header_greater["abs_diff"] > 100]

#     # Moderate inflation: between 1 and 100
#     header_inflation_1_to_100 = header_greater[
#         (header_greater["abs_diff"] > 1) & (header_greater["abs_diff"] <= 100)
#     ]

#     return {
#         "pos_with_amount_mismatch": int(len(mismatches)),
#         "pos_list": mismatches["purchase_order_id"].dropna().unique().tolist(),

#         # Header > items
#         "header_greater_count": int(len(header_greater)),
#         "header_greater_sample": header_greater[
#             ["purchase_order_id", "supplier_company_name", "total_items_sum", "tax",
#              "expected_grand_amount", "grand_amount", "abs_diff"]
#         ].head(20).to_dict(orient="records"),

#         # Items > header
#         "items_greater_count": int(len(items_greater)),
#         "items_greater_sample": items_greater[
#             ["purchase_order_id", "supplier_company_name", "total_items_sum", "tax",
#              "expected_grand_amount", "grand_amount", "abs_diff"]
#         ].head(20).to_dict(orient="records"),

#         # 🚨 NEW: Serious inflation
#         "header_inflation_gt_100_count": int(len(header_inflation_gt_100)),
#         "header_inflation_gt_100_sample": header_inflation_gt_100[
#             ["purchase_order_id", "supplier_company_name", "total_items_sum", "tax",
#              "expected_grand_amount", "grand_amount", "abs_diff"]
#         ].head(20).to_dict(orient="records"),

#         # ⚠️ Moderate inflation
#         "header_inflation_1_to_100_count": int(len(header_inflation_1_to_100)),
#         "header_inflation_1_to_100_sample": header_inflation_1_to_100[
#             ["purchase_order_id", "supplier_company_name", "total_items_sum", "tax",
#              "expected_grand_amount", "grand_amount", "abs_diff"]
#         ].head(20).to_dict(orient="records"),
#     }

# def check_zero_or_negative_header_grand_amount(df_h: pd.DataFrame):
#     df_h["grand_amount"] = pd.to_numeric(df_h["grand_amount"], errors="coerce")
#     zero_or_neg = df_h[df_h["grand_amount"] <= 0]
#     return {
#         "pos_zero_or_negative_grand_amount": int(len(zero_or_neg)),
#         "pos_list": zero_or_neg["purchase_order_id"].dropna().unique().tolist(),
#         "sample": zero_or_neg[["purchase_order_id", "supplier_company_name", "grand_amount"]]
#                   .head(20)
#                   .to_dict(orient="records"),
#     }

# def check_missing_purchase_item_no(df_i: pd.DataFrame):
#     bad = df_i[
#         df_i["purchase_item_no"].isna()
#         | (df_i["purchase_item_no"].astype(str).str.strip() == "")
#     ]
#     pos_with_issue = bad["purchase_order_id"].dropna().unique().tolist()
#     return {
#         "items_missing_purchase_item_no": int(len(bad)),
#         "pos_with_missing_purchase_item_no": int(len(pos_with_issue)),
#         "pos_list": pos_with_issue,
#         "sample": bad.head(20).to_dict(orient="records"),
#     }


# def run_all_checks():
#     df_h, df_i = load_po_data()
#     report = {}
#     report["missing_description"] = check_missing_description(df_i)
#     report["zero_values"] = check_zero_or_negative_values(df_i)
#     report["duplicates"] = check_duplicate_pos(df_h)
#     report["missing_supplier_company_name"] = check_missing_supplier_company_name(df_h)
#     report["missing_item_id"] = check_missing_item_id(df_i)
#     report["header_item_totals"] = check_header_vs_items_totals(df_h, df_i)
#     report["header_zero_grand"] = check_zero_or_negative_header_grand_amount(df_h)

#     report["missing_purchase_item_no"] = check_missing_purchase_item_no(df_i)

#     print("=== Data Quality Summary ===")
#     print(f"POs total: {len(df_h)}")
#     print(f"Items total: {len(df_i)}")

#     print(f"- Items missing description: {report['missing_description']['items_missing_description']}")
#     print(f"- Items zero/neg quantity: {report['zero_values']['items_zero_or_negative_qty']}")
#     print(f"- Items zero/neg unit_price: {report['zero_values']['items_zero_or_negative_unit_price']}")
#     print(f"- Items zero/neg total: {report['zero_values']['items_zero_or_negative_total']}")
#     print(f"- Duplicate POs: {report['duplicates']['duplicate_pos_count']}")
#     print(f"- POs missing supplier_company_name: {report['missing_supplier_company_name']['pos_missing_supplier_company_name']}")
#     print(f"- Items missing item_id: {report['missing_item_id']['items_missing_item_id']}")
#     print(f"- POs with missing item_id: {report['missing_item_id']['pos_with_missing_item_id']}")
#     print(f"- POs with header vs item total mismatch: {report['header_item_totals']['pos_with_amount_mismatch']}")
#     print(f"- POs where HEADER > items (possible header inflation): {report['header_item_totals']['header_greater_count']}")
#     print(f"- POs where ITEMS > header (item inflation / unit_price issue): {report['header_item_totals']['items_greater_count']}")
#     print(f"- POs with zero/negative grand_amount in header: {check_zero_or_negative_header_grand_amount(df_h)['pos_zero_or_negative_grand_amount']}")
#     print(f"- POs with missing purchase_item_no: {report['missing_purchase_item_no']['pos_with_missing_purchase_item_no']}")
    


#     print(f"- POs with header vs item total mismatch: {report['header_item_totals']['pos_with_amount_mismatch']}")
#     print(f"- POs where HEADER > items: {report['header_item_totals']['header_greater_count']}")
#     print(f"- POs where ITEMS > header: {report['header_item_totals']['items_greater_count']}")
#     print(f"- 🚨 POs with header inflation > 100: {report['header_item_totals']['header_inflation_gt_100_count']}")
#     print(f"- ⚠️ POs with header inflation 1–100: {report['header_item_totals']['header_inflation_1_to_100_count']}")

#     with open("sap_po_dq_report.json", "w", encoding="utf-8") as f:
#         json.dump(report, f, ensure_ascii=False, indent=2)


# if __name__ == "__main__":
#     run_all_checks()
