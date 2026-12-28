_MAP = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫٬', '01234567890123456789.,')

def to_ascii(value):
    """تبدیل ارقام فارسی/عربی به لاتین."""
    return str(value if value is not None else '').translate(_MAP)
