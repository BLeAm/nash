N = 30000
def at(s, i):
    return s[i]
def run(n):
    parts = []
    for i in range(n):
        parts.append("ab")
    s = "".join(parts)
    hits = 0
    for i in range(len(s)):
        if at(s, i) == "a":
            hits += 1
    return hits
print(run(N))
