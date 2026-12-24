class Cart:
    def __init__(self, items=[]):
        self.items = items

    def add(self, sku):
        self.items.append(sku)
