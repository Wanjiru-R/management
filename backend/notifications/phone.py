import re


def normalize_phone(value):
    """0712345678 / 712345678 / +254712345678 -> +254712345678. Raises ValueError."""
    digits = re.sub(r"[\s\-()]", "", str(value or ""))
    if digits.startswith("+"):
        digits = digits[1:]
    if digits.startswith("0"):
        digits = "254" + digits[1:]
    elif re.fullmatch(r"[17]\d{8}", digits):
        digits = "254" + digits
    if not re.fullmatch(r"254[17]\d{8}", digits):
        raise ValueError("Invalid Kenyan phone number")
    return "+" + digits