# Suggested replies by order status. They never promise a refund or an exact date.
from db import is_overdue


def suggest(order):
    if order is None:
        return ("Hi! We couldn't find an order with this phone number. Could you share your order number "
                "(it starts with DB) or the phone number used for the order?")
    hi = f"Hi {order['customer_name'].split()[0]}, "
    what = f"your order {order['order_id']} ({order['items']})"
    track = f"{order['courier']}, tracking number {order['awb']}"
    if order["status"] == "packed":
        return hi + f"{what} is packed and waiting for courier pickup. We'll share the tracking number once it ships. Delivery usually takes 3–7 business days after that."
    if order["status"] == "shipped" and is_overdue(order):
        return hi + f"sorry for the delay. {what[0].upper() + what[1:]} is with {track}, and it's taking longer than it should. We're checking with the courier and will update you."
    if order["status"] == "shipped":
        return hi + f"{what} is on its way with {track}. Delivery usually takes 3–7 business days depending on your pin code."
    if order["status"] == "delivered":
        return hi + f"the courier has marked {what} as delivered ({track}). If you haven't received it, please reply here and we'll check with the courier."
    if order["status"] == "returned":
        return hi + f"{what} came back to us through {track}. Sorry about that. Would you like us to send it again, or should our team review a refund?"
    return hi + f"we're checking {what} and will update you."
