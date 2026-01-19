# sap_fetch.py
import requests
import json
import time
from datetime import datetime, timedelta
from requests.exceptions import ReadTimeout, ChunkedEncodingError
from sap_config import (
    SAP_TOKEN_URL,
    SAP_PO_URL,
    SAP_CLIENT_ID,
    SAP_CLIENT_SECRET,
    SAP_CLIENT,
    REAL_PO_THRESHOLD,
)

PAGE_SIZE = 100   # MUST match ETL
MAX_RETRIES = 3


# -----------------------------
# AUTH
# -----------------------------
def get_sap_token() -> str:
    data = {"grant_type": "client_credentials"}
    resp = requests.post(
        SAP_TOKEN_URL,
        data=data,
        auth=(SAP_CLIENT_ID, SAP_CLIENT_SECRET),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


# -----------------------------
# SAP FETCH (ONE PAGE)
# -----------------------------
def fetch_po_page(from_cdate: str, to_cdate: str, skiptoken: int | None = None) -> dict:
    token = get_sap_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Cookie": f"sap-usercontext=sap-client={SAP_CLIENT}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    body = {
        "expand": "to_items",
        "from_cdate": from_cdate,
        "to_cdate": to_cdate,
    }

    if skiptoken is not None:
        body["skiptoken"] = str(skiptoken)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.post(
                SAP_PO_URL,
                headers=headers,
                json=body,
                timeout=180,
            )
            resp.raise_for_status()
            return resp.json()

        except (ReadTimeout, ChunkedEncodingError) as e:
            print(f"[WARN] {type(e).__name__} on attempt {attempt}, retrying...")
            if attempt == MAX_RETRIES:
                raise
            time.sleep(5)


# -----------------------------
# FILTER REAL PO
# -----------------------------
def is_real_po(row: dict) -> bool:
    po_id = row.get("purchase_order_id")
    if po_id is None:
        return False
    try:
        return int(po_id) >= REAL_PO_THRESHOLD
    except (TypeError, ValueError):
        return False


# -----------------------------
# CLEAN FOR STORAGE
# -----------------------------
def clean_row_for_storage(row: dict) -> dict:
    row.pop("__metadata", None)
    row.pop("to_invoices", None)

    to_items = (row.get("to_items") or {}).get("results") or []
    cleaned_items = []

    for it in to_items:
        it.pop("__metadata", None)
        cleaned_items.append(it)

    row["to_items"] = {"results": cleaned_items}
    return row


# -----------------------------
# FETCH ONE MONTH (ETL-STYLE PAGINATION)
# -----------------------------
def fetch_month(from_cdate: str, to_cdate: str, outfile):
    skiptoken = 0
    kept = 0
    skipped_dummy = 0
    seen_po_ids = set()

    while True:
        page = fetch_po_page(from_cdate, to_cdate, skiptoken)

        results = page.get("results") or page.get("d", {}).get("results", [])

        if not results:
            break

        for row in results:
            if not is_real_po(row):
                skipped_dummy += 1
                continue

            row = clean_row_for_storage(row)
            po_id = row.get("purchase_order_id")

            if po_id not in seen_po_ids:
                seen_po_ids.add(po_id)
                kept += 1

            outfile.write(json.dumps(row, ensure_ascii=False) + "\n")

        skiptoken += PAGE_SIZE

    print(f"[{from_cdate[:10]}–{to_cdate[:10]}] Unique POs: {len(seen_po_ids)}, Skipped dummy: {skipped_dummy}")
    return len(seen_po_ids), skipped_dummy


# -----------------------------
# MONTH RANGE GENERATOR
# -----------------------------
def month_ranges(start_date: str, end_date: str):
    start = datetime.fromisoformat(start_date)
    end = datetime.fromisoformat(end_date)

    current = start.replace(day=1)

    while current <= end:
        next_month = (current.replace(day=28) + timedelta(days=4)).replace(day=1)
        month_end = min(next_month - timedelta(seconds=1), end)

        yield (
            current.strftime("%Y-%m-%dT00:00:00"),
            month_end.strftime("%Y-%m-%dT23:59:59"),
        )

        current = next_month


# -----------------------------
# MAIN DRIVER
# -----------------------------
def fetch_sample():
    """
    Fetch SAP PO data from 2024-01-01 to 2024-04-01 (MONTH-WISE)
    """
    start_date = "2025-01-01"
    end_date = "2026-01-20"

    total_unique_pos = set()
    total_skipped = 0

    with open("po_raw_1_years_latest.jsonl", "w", encoding="utf-8") as f:
        for from_cdate, to_cdate in month_ranges(start_date, end_date):
            unique_count, skipped = fetch_month(from_cdate, to_cdate, f)
            total_skipped += skipped

    print("====================================")
    print(f"TOTAL Unique real POs: {len(total_unique_pos)}")
    print(f"TOTAL Skipped dummy/test POs: {total_skipped}")
    print("====================================")


# -----------------------------
# ENTRYPOINT
# -----------------------------
if __name__ == "__main__":
    fetch_sample()
