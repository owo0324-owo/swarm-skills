"""Integer cents; quantities cannot be negative."""

def discount(cents, percent):
    """Return remaining integer cents, rounding half-up (ties round upward).
    The exact post-discount value is cents * (100 - percent) / 100.
    For example, 101 cents at 60% off returns 40, not 41; at 50% off returns 51.
    Reject negative cents or percentages outside the inclusive 0..100 range.
    """
    if cents < 0 or not 0 <= percent <= 100:
        raise ValueError("invalid input")
    return (cents * (100 - percent) + 50) // 100

def total(cents, quantity):
    if quantity < 0:
        raise ValueError("negative quantity")
    return cents * quantity
