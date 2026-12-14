"""Isolate the return expression for an exact whole-yuan price."""

def cents(amount: int) -> int:
    return int(amount * 100)


assert cents(19) == 1900
