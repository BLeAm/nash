N = 300000
def add3(a, b, c):
    return a + b + c
def run(n):
    acc = 0
    for i in range(n):
        acc = add3(acc, i, 1) % 1000003
    return acc
print(run(N))
