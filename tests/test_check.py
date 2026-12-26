import unittest
from scripts.check import check


class ListingTests(unittest.TestCase):
    def test_limits(self):
        for field, limit in [('title', 140), ('tags', 20), ('alt_text', 250)]:
            for n in [0, limit, limit + 1]:
                value = 'a' * n
                data = {field: value if field == 'title' else [value]}
                self.assertEqual(bool(check(data)['errors']), n != limit)

    def test_slots(self):
        tags = ['tag ' + str(i) for i in range(14)]
        self.assertTrue(check({'tags': tags})['errors'])
        self.assertFalse(check({'tags': tags[:13]})['errors'])

    def test_advice(self):
        for pair in [['meal planner','planner meal'], ['meal planner','Meal Planner'],
                     ['meal planner', 'meal planner pdf']]:
            result = check({'tags': pair + [str(i) for i in range(11)]})
            self.assertTrue(result['advice'])
            self.assertFalse(result['errors'])
        self.assertFalse(check({'title': 'word ' * 15})['errors'])

    def test_tag_characters(self):
        self.assertTrue(check({'tags':['a&b']})['errors'])
        self.assertFalse(check({'tags':["mother's day", 'café', 't-shirt']})['errors'])

    def test_malformed(self):
        with self.assertRaises(ValueError):
            check({'tags':'one,two'})
