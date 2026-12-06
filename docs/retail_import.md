# Online Retail dataset and preprocessing

## Source and scope

The import uses the `Online Retail` worksheet from Daqing Chen's *Online
Retail* dataset, distributed by the UCI Machine Learning Repository under
CC BY 4.0. It contains transaction lines from a UK-based online retailer.
The SQLite database is a reformatted copy of the worksheet. [UCI dataset and attribution](https://archive.ics.uci.edu/dataset/352/online%2Bretail) · [CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/)

## Import decisions

| Source column | SQLite column and type | Transformation |
| --- | --- | --- |
| InvoiceNo | `invoice_no TEXT` | Preserve invoice identifiers, including cancellation prefixes. |
| StockCode | `stock_code TEXT` | Preserve numeric-looking and alphanumeric stock identifiers. |
| Description | `description TEXT` | Preserve source text and store blank cells as SQL NULL. |
| Quantity | `quantity INTEGER` | Preserve the signed value. Negative quantities can represent returns or cancellations. |
| InvoiceDate | `invoice_date TEXT` | Serialize Excel timestamps as ISO 8601 `YYYY-MM-DDTHH:MM:SS`. No timezone is added. |
| UnitPrice | `unit_price REAL` | Preserve the GBP price, including zero and negative values. |
| CustomerID | `customer_id TEXT` | Treat customer IDs as identifiers and store blank cells as SQL NULL. |
| Country | `country TEXT` | Preserve source labels. |

The importer retains worksheet order. It appends every transaction row without
deduplication, because repeated rows cannot be assumed to be erroneous. There is
no imputation or dropping of rows with exceptional quantities, prices, or optional
missing values. It writes a staging database in batches, builds indexes on
`country`, `quantity`, and `unit_price`, then replaces the output only after a
successful import.

## Verification

| Statistic | Inspected source | Imported SQLite |
| --- | ---: | ---: |
| Rows | 541,909 | 541,909 |
| Columns | 8 | 8 |
| Unique country labels | 38 | 38 |
| Missing customer IDs | 135,080 | 135,080 |
| Missing descriptions | 1,454 | 1,454 |
| Duplicate rows beyond the first occurrence | 5,268 | 5,268 |
| Quantity below zero | 10,624 | 10,624 |
| Unit price equal to zero | 2,515 | 2,515 |
| Unit price below zero | 2 | 2 |

The row count difference is zero. The imported date range is
`2010-12-01T08:26:00` through `2011-12-09T12:50:00`, and SQLite
`PRAGMA integrity_check` returned `ok`.

## Rebuild and deployment

Put the source workbook at `data/Online Retail.xlsx`. From the project root,
install the import-time dependency and generate the database.

```powershell
.\.venv\Scripts\python.exe -m pip install -r database\requirements-import.txt
.\.venv\Scripts\python.exe -m database.import_retail
```

Choose **Online Retail** in Streamlit's dataset selector to enter a retail
question or use manual filters. Both modes bind values to SQL parameters and
apply a 100-row limit in SQLite before building a dataframe. The employee
benchmark and the [retail NLP evaluation](../evaluation/retail/evaluation_report.md)
remain separate.

The generated `database/retail.db` is **80,359,424 bytes (76.64 MiB)**. It
fits GitHub's 100 MiB limit for ordinary Git pushes and exceeds the 50 MiB
warning threshold. The workbook is excluded from Git and openpyxl is only
needed to build the database. Ship the SQLite file at `database/retail.db`
and use root-level `app.py` as the Streamlit entry point. Community Cloud
copies the repository files for the app. [GitHub file size limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github#file-size-limits) · [Streamlit file organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization)

A local smoke test during the import phase committed deployment files to a disposable Git repository
and launched Streamlit from its extracted Git archive without the source
workbook. The app and health endpoint returned HTTP 200, and AppTest verified
a 100-row retail preview. The import-phase local suite passed all 36 tests.
