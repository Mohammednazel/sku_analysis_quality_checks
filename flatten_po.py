# flatten_po.py
import json
import pandas as pd

RAW_PATH = "po_raw_1_years_latest.jsonl"  # or po_raw_jan_2024.jsonl


def load_po_data():
    headers = []
    items = []

    with open(RAW_PATH, "r", encoding="utf-8") as f:
        for line in f:
            h = json.loads(line)
            headers.append(
                {
                    "purchase_order_id": h.get("purchase_order_id"),
                    "order_date": h.get("order_date"),
                    "buyer_company_name": h.get("buyer_company_name"),
                    "buyer_email": h.get("buyer_email"),
                    "supplier_company_name": h.get("supplier_company_name"),
                    "supplier_email": h.get("supplier_email"),
                    "subtotal": h.get("Subtotal"),
                    "tax": h.get("tax"),
                    "grand_amount": h.get("grand_amount"),
                    "currency": h.get("currency"),
                }
            )
            for it in (h.get("to_items") or {}).get("results") or []:
                items.append(
                    {
                        "purchase_order_id": it.get("purchase_order_id"),
                        "purchase_item_no": it.get("purchase_item_no"),
                        "item_id": it.get("item_id"),
                        "description": it.get("description"),
                        "quantity": it.get("quanity"),
                        "unit_of_measure": it.get("unit_of_measure"),
                        "unit_price": it.get("unit_price"),
                        "total": it.get("total"),
                        "status": it.get("status"),
                        "currency": it.get("currency"),
                    }
                )

    df_h = pd.DataFrame(headers)
    df_i = pd.DataFrame(items)
    return df_h, df_i


if __name__ == "__main__":
    df_h, df_i = load_po_data()
    print(df_h.head())
    print(df_i.head())
