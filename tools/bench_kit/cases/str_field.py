N = 30000
class Doc:
    def __init__(self, text):
        self.text = text
def run(n):
    parts = []
    for i in range(n):
        parts.append("ab")
    d = Doc(text="".join(parts))
    hits = 0
    for i in range(len(d.text)):
        if d.text[i] == "a":
            hits += 1
    return hits
print(run(N))
