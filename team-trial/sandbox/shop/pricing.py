def price_with_tax(amount_cents, rate=0.2):
    return round(amount_cents * (1 + rate))


def format_price(cents):
    return f"€{cents / 100:.2f}"
