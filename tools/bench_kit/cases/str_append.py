N = 30000
def run(n):
    parts = []
    for i in range(n):
        parts.append("ab")
    s = ""
    for p in parts:
        s += p
    return len(s)
print(run(N))
