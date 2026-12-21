N = 2000000
def run(n):
    acc = 0
    for i in range(n):
        acc = (acc + i * 7 % 13) % 1000003
    return acc
print(run(N))
