"""Check that widening the guard to three tickets yields a counterexample."""


def accepts_quantity(quantity: int) -> bool:
    if not 1 <= quantity <= 3:
        return False
    return True


quantity: int = __VERIFIER_nondet_int()
__ESBMC_assume(quantity >= 0)
assert accepts_quantity(quantity) == (quantity == 1 or quantity == 2)
