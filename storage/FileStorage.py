from storage.Storage import Storage


class FileStorage(Storage):

    def __init__(self, location) -> None:
        self.file = open(location, "w")

    def store(self, value):
        self.file.write(value + "\n")

    def close(self):
        self.file.close()

