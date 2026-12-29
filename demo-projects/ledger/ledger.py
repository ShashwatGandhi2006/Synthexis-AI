"""Small invoice demo with one intentional logic defect."""
def total_with_tax(amount, tax_rate=0.1):
    return amount - amount * tax_rate

def subtotal(items):
    return sum(items)
