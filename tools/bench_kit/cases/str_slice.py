N = 30000
def run(n):
    parts = []
    for i in range(n):
        parts.append("ab")
    s = "".join(parts)
    hits = 0
    for i in range(len(s) - 1):
        if s[i:i + 2] == "ab":
            hits += 1
    return hits
print(run(N))
