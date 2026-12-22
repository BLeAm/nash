N = 30000
def run(n):
    parts = []
    for i in range(n):
        parts.append("ab")
    s = "".join(parts)
    hits = 0
    for c in s:
        if c == "a":
            hits += 1
    return hits
print(run(N))
