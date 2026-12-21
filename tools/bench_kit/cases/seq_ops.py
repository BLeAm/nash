N = 300000
def run(n):
    xs = []
    for i in range(n):
        xs.append((i * 7919) % 10007)
    xs.sort()
    acc = 0
    for i in range(len(xs)):
        acc = (acc + xs[i] * (i % 10)) % 1000003
    return acc
print(run(N))
