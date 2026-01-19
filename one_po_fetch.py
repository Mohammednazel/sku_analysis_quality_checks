# python one_po_fetch.py --po-id 4600002557 --from-date 2024-01-01T00:00:00 --to-date 2024-02-10T23:59:59
# python one_po_fetch.py --po-id 4500020825 --from-date 2025-02-24T00:00:00 --to-date 2025-02-28T23:59:59
 

import requests
import json
import logging
import argparse
from dataclasses import dataclass, asdict
from datetime import datetime
import os
import time

from requests.exceptions import ReadTimeout, ChunkedEncodingError
from sap_config import (
    SAP_TOKEN_URL,
    SAP_PO_URL,
    SAP_CLIENT_ID,
    SAP_CLIENT_SECRET,
    SAP_CLIENT,
)

PAGE_SIZE = 100
MAX_RETRIES = 3
TIMEOUT = 180

# -----------------------------
# LOGGING (Windows-safe)
# -----------------------------
os.makedirs("diagnostic_output", exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
)
logger = logging.getLogger(__name__)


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


def get_headers(token: str):
    return {
        "Authorization": f"Bearer {token}",
        "Cookie": f"sap-usercontext=sap-client={SAP_CLIENT}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }


# -----------------------------
# DATA STRUCT
# -----------------------------
@dataclass
class POScanResult:
    po_id: str
    found: bool
    page_found: int | None
    item_count: int
    header_total: float
    items_sum: float
    mismatch: float
    is_valid: bool
    possible_truncation: bool
    error: str | None = None


# -----------------------------
# PAGE FETCH
# -----------------------------
def fetch_po_page(from_cdate, to_cdate, skiptoken, token):
    headers = get_headers(token)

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
                timeout=TIMEOUT,
            )
            resp.raise_for_status()
            return resp.json()

        except (ReadTimeout, ChunkedEncodingError) as e:
            logger.warning(f"Timeout on attempt {attempt}, retrying...")
            if attempt == MAX_RETRIES:
                raise
            time.sleep(5)


# -----------------------------
# MAIN SCAN LOGIC
# -----------------------------
def find_one_po_in_range(po_id, from_cdate, to_cdate):
    try:
        token = get_sap_token()
        skiptoken = 0
        page = 1

        while True:
            logger.info(f"Scanning page {page} (skip={skiptoken})...")

            data = fetch_po_page(from_cdate, to_cdate, skiptoken, token)
            results = data.get("d", {}).get("results", []) or data.get("results", [])

            if not results:
                logger.info("No more results.")
                break

            for row in results:
                if row.get("purchase_order_id") == po_id:
                    logger.info(f"PO {po_id} FOUND on page {page}")

                    items = (row.get("to_items") or {}).get("results") or []

                    header_total = float(row.get("subtotal") or row.get("grand_total") or 0)
                    items_sum = sum(float(i.get("total", 0)) for i in items)
                    mismatch = abs(header_total - items_sum)

                    possible_truncation = len(items) >= 500  # heuristic

                    result = POScanResult(
                        po_id=po_id,
                        found=True,
                        page_found=page,
                        item_count=len(items),
                        header_total=header_total,
                        items_sum=items_sum,
                        mismatch=mismatch,
                        is_valid=(mismatch <= 1),
                        possible_truncation=possible_truncation,
                    )

                    output = {
                        "po_id": po_id,
                        "header": row,
                        "items": items,
                        "validation": asdict(result),
                        "timestamp": datetime.utcnow().isoformat(),
                    }

                    filename = f"diagnostic_output/po_{po_id}_scan.json"
                    with open(filename, "w", encoding="utf-8") as f:
                        json.dump(output, f, ensure_ascii=False, indent=2)

                    logger.info(f"Saved: {filename}")

                    return result

            skiptoken += PAGE_SIZE
            page += 1

        return POScanResult(
            po_id=po_id,
            found=False,
            page_found=None,
            item_count=0,
            header_total=0,
            items_sum=0,
            mismatch=0,
            is_valid=False,
            possible_truncation=False,
            error="PO not found in date range",
        )

    except Exception as e:
        return POScanResult(
            po_id=po_id,
            found=False,
            page_found=None,
            item_count=0,
            header_total=0,
            items_sum=0,
            mismatch=0,
            is_valid=False,
            possible_truncation=False,
            error=str(e),
        )


# -----------------------------
# CLI
# -----------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--po-id", required=True)
    parser.add_argument("--from-date", required=True, help="YYYY-MM-DDTHH:MM:SS")
    parser.add_argument("--to-date", required=True, help="YYYY-MM-DDTHH:MM:SS")

    args = parser.parse_args()

    res = find_one_po_in_range(args.po_id, args.from_date, args.to_date)

    logger.info("==== FINAL RESULT ====")
    logger.info(asdict(res))
