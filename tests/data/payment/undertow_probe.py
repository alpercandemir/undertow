from payment import calculate_fee

CASES = {
    "Zero amount": 0,
    "Small payment": 1,
    "Below threshold": 99,
    "At threshold": 100,
    "Above threshold": 101,
    "Large payment": 10000,
}


def probe(amount):
    return calculate_fee(amount)
