"""Model the ticket-count guard in Ticketing.validate_requests."""


def accepts_quantity(quantity: int) -> bool:
    # quantity is len(requests); False models the guard raising RuleError.
    if not 1 <= quantity <= 2:
        return False
    return True


quantity: int = __VERIFIER_nondet_int()
__ESBMC_assume(quantity >= 0)
assert accepts_quantity(quantity) == (quantity == 1 or quantity == 2)
