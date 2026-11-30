from shop.notify import send_email
from shop.pricing import format_price, price_with_tax


def order_total(items):
    subtotal = sum(i["price"] * i["qty"] for i in items)
    return price_with_tax(subtotal)


def place_order(user, items):
    total = order_total(items)
    # tell the customer
    send_email(user["email"], f"Thanks! You paid {format_price(total)}")
    return {"user": user["id"], "total": total}
