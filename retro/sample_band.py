def band(n):
    return "small" if n<250_000 else "medium" if n<1_000_000 else "large"
