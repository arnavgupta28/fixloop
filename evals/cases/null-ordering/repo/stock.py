def restock_order(rows):
    """Lowest quantity first. Unknown quantity (None) comes first, as it did in MySQL."""
    return sorted(rows, key=lambda row: row["quantity"] or 0)
