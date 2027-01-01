"""Read a comma-separated list of nonempty, trimmed names."""

def parse_names(text):
    return [x.strip() for x in text.split(",") if x.strip()]
