import re


# Special function to clean the manual supplied by Keep
def keep_manual_cleaning(text):
    return re.sub(r"mo110493\s+\d+\s+\d+", "", text, flags=re.IGNORECASE)
