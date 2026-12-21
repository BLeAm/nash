N = 200000
class Item:
    __slots__ = ("id", "qty", "name")
    def __init__(self, id, qty, name):
        self.id, self.qty, self.name = id, qty, name
def run(n):
    items = []
    for i in range(n):
        items.append(Item(i, i % 9, "item"))
    total = 0
    for i in range(len(items)):
        items[i].qty += 1
        total += items[i].qty * len(items[i].name)
    return total
print(run(N))
