N = 30000
def run(n):
    parts = []
    for i in range(n):
        parts.append("ab")
    lines = ["".join(parts)]
    hits = 0
    for i in range(len(lines[0])):
        if lines[0][i] == "a":
            hits += 1
    return hits
print(run(N))
