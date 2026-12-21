N = 30000
def run(n):
    parts = []
    for i in range(n):
        parts.append("ab")
    s = "".join(parts)
    i = 0
    while i < len(s):
        i += 1
    return i
print(run(N))
