# sap_config.py
import os
from dotenv import load_dotenv

# Load variables from .env in current folder
load_dotenv()

SAP_TOKEN_URL = os.getenv("SAP_TOKEN_URL")
SAP_PO_URL    = os.getenv("SAP_PO_URL")
SAP_CLIENT_ID = os.getenv("SAP_CLIENT_ID")
SAP_CLIENT_SECRET = os.getenv("SAP_CLIENT_SECRET")
SAP_CLIENT    = os.getenv("SAP_CLIENT", "300")
REAL_PO_THRESHOLD = int(os.getenv("REAL_PO_THRESHOLD", "4300000000"))
