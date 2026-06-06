from typing import List, Dict, Any
from bs4 import BeautifulSoup

def parse_tables(soup: BeautifulSoup) -> List[Dict[str, Any]]:
    """
    Finds all HTML tables in a document and parses them into a list of structured JSON objects.
    Each table will contain headers, rows, and coordinate indexes.
    """
    parsed_tables = []
    
    for table_idx, table in enumerate(soup.find_all("table")):
        headers = []
        rows = []
        
        # 1. Parse table headers (th)
        thead = table.find("thead")
        if thead:
            header_elements = thead.find_all("th")
        else:
            # Check first row for th or td
            first_row = table.find("tr")
            header_elements = first_row.find_all("th") if first_row else []
            
        headers = [th.get_text().strip() for th in header_elements if th.get_text().strip()]
        
        # 2. Parse table rows (tr -> td)
        tbody = table.find("tbody") or table
        for row in tbody.find_all("tr"):
            cells = row.find_all(["td", "th"])
            # If this is the header row and we already parsed it, skip it
            if cells and all(cell.name == "th" for cell in cells) and len(headers) > 0:
                continue
                
            row_data = [cell.get_text().strip() for cell in cells]
            if row_data and any(row_data):  # Ensure it is not an empty row
                rows.append(row_data)

        # 3. Create a fallback header if none found
        if not headers and rows:
            headers = [f"column_{i}" for i in range(len(rows[0]))]

        # 4. Map rows to header keys for a semantic dict-like structure if column lengths match
        structured_rows = []
        for row in rows:
            if len(row) == len(headers):
                structured_rows.append(dict(zip(headers, row)))
            else:
                # Store row list directly if columns mismatched
                structured_rows.append({"raw_cells": row})

        if headers or rows:
            parsed_tables.append({
                "table_index": table_idx,
                "headers": headers,
                "rows": structured_rows,
                "raw_rows": rows
            })
            
    return parsed_tables
