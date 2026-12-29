from ledger import subtotal, total_with_tax

def invoice(items):
    return total_with_tax(subtotal(items))
