N = 50000
def run(n):
    words = ["nash", "nim", "python", "dart", "js"]
    parts = []
    for i in range(n):
        parts.append(words[(i * 7) % len(words)] + str(i % 50))
    text = " ".join(parts)
    freq = {}
    for tok in text.split(" "):
        key = tok.upper()
        freq[key] = freq.get(key, 0) + 1
    return f"{len(text)} {len(freq)} {freq.get('NIM0', 0)}"
print(run(N))
