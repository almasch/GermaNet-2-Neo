import unittest


from germanet2neo import format

class TestHelper(unittest.TestCase):

    def test_format(self):
        test_input = {"a": 'av "h"', "b": "bv 'h'", "c": 1, "d": None}
        result = format(test_input)

        self.assertEqual('{a: "av  h ", b: "bv  h ", c: 1}', result)




