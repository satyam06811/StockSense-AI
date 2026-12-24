"""Constants and standard field definitions for retail data ingestion."""

from typing import Dict, List, Set

ALLOWED_EXTENSIONS: Set[str] = {".csv", ".xlsx", ".xls"}

STANDARD_FIELDS: List[str] = [
    "InvoiceNo",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
    "CustomerID",
    "Country",
]

REQUIRED_STANDARD_FIELDS: List[str] = [
    "InvoiceNo",
    "StockCode",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
]

OPTIONAL_STANDARD_FIELDS: List[str] = [
    "Description",
    "CustomerID",
    "Country",
]

# Normalized alias strings (lowercase, alphanumeric only) -> Standard Field
FIELD_ALIASES: Dict[str, List[str]] = {
    "InvoiceNo": [
        "invoiceno",
        "invoicenumber",
        "invoiceid",
        "invoice",
        "orderid",
        "orderno",
        "ordernumber",
        "transactionid",
        "receiptno",
        "billno",
    ],
    "StockCode": [
        "stockcode",
        "sku",
        "skuid",
        "productcode",
        "productid",
        "itemcode",
        "itemid",
        "barcode",
    ],
    "Description": [
        "description",
        "productname",
        "itemname",
        "itemdescription",
        "productdescription",
        "title",
        "name",
    ],
    "Quantity": [
        "quantity",
        "qty",
        "quantitysold",
        "units",
        "unitssold",
        "itemqty",
        "count",
    ],
    "InvoiceDate": [
        "invoicedate",
        "orderdate",
        "transactiondate",
        "saledate",
        "date",
        "createdat",
        "timestamp",
    ],
    "UnitPrice": [
        "unitprice",
        "price",
        "sellingprice",
        "itemprice",
        "rate",
        "unitcost",
        "amountperunit",
    ],
    "CustomerID": [
        "customerid",
        "custid",
        "clientid",
        "buyerid",
        "memberid",
        "accountid",
        "customer",
    ],
    "Country": [
        "country",
        "region",
        "market",
        "nation",
        "location",
        "territory",
    ],
}
