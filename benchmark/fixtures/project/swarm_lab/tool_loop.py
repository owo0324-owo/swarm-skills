"""Small deterministic runner used only by the isolated benchmark fixture."""

def run_until_progress(tool, attempts=6):
    """Return the first progressing response; stop after two identical stalls."""
    previous = object()
    stalls = 0
    for _ in range(attempts):
        response = tool()
        if response.get("progress"):
            return response
        if response == previous:
            stalls += 1
        else:
            stalls = 1
        previous = response
        if stalls >= 2:
            break
    return None
