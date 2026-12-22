import idna


def fee(amount):
    return 0 if amount >= 100 else 5


def host(name):
    return idna.encode(name).decode()
