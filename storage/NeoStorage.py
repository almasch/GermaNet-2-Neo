from neo4j import GraphDatabase

from storage.Storage import Storage


class NeoStorage(Storage):

    def __init__(self, location) -> None:
        self.driver = GraphDatabase.driver(f"neo4j://{location}")
        self.session = self.driver.session()

    def store(self, value):
        self.session.run(value)

    def close(self):
        self.session.close()




