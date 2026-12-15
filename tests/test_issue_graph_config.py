import copy
import json
from pathlib import Path
import unittest

from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parents[1]


class SourceConfigTests(unittest.TestCase):
    def test_schema_and_inert_fixture(self):
        schema = json.loads((ROOT / 'governance/issue-graph.schema.json').read_text())
        fixture = json.loads((ROOT / 'tests/fixtures/issue-graph/source-config.json').read_text())
        Draft7Validator.check_schema(schema)
        validator = Draft7Validator(schema)
        self.assertEqual([], list(validator.iter_errors(fixture)))
        for key, value in [('disposition', 'unknown'), ('provenance', ''), ('type', 'mentions')]:
            invalid = copy.deepcopy(fixture)
            invalid['sources'][0]['relations'][0][key] = value
            self.assertTrue(list(validator.iter_errors(invalid)), key)
        invalid = copy.deepcopy(fixture)
        del invalid['sources'][0]['decision']
        self.assertTrue(list(validator.iter_errors(invalid)))


        missing_section = copy.deepcopy(fixture)
        del missing_section['sources'][0]['section']
        self.assertTrue(list(validator.iter_errors(missing_section)))
        missing_section['sources'][0]['kind'] = 'plan'
        self.assertEqual([], list(validator.iter_errors(missing_section)))
        aliases = {}
        for relation in fixture['sources'][0]['relations']:
            for endpoint in ('subject', 'target'):
                item = relation[endpoint]
                self.assertEqual(item['id'], aliases.setdefault(item['alias'], item['id']))

        for mutate in (lambda x: x.update(schema_version=2),
                       lambda x: x.update(extra=True),
                       lambda x: x['sources'][0]['relations'][0].update(extra=True),
                       lambda x: x['sources'][0].update(decision='   ')):
            invalid = copy.deepcopy(fixture)
            mutate(invalid)
            self.assertTrue(list(validator.iter_errors(invalid)))


if __name__ == '__main__':
    unittest.main()
