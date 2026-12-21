N = 20000
def peek(xs, i):
    return xs[i % len(xs)]
def run(n):
    xs = list(range(n))
    acc = 0
    for i in range(n):
        acc = (acc + peek(xs, i)) % 1000003
    return acc
print(run(N))
