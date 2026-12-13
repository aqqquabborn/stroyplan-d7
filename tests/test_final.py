"""Regression cases from the final D7 audit."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from app import calculate
from engine import scenario

ROOT = Path(__file__).resolve().parents[1]


class CustomModelTests(unittest.TestCase):
    def setUp(self):
        self.model = json.loads((ROOT / 'data/project.json').read_text(encoding='utf-8'))
        self.model['deadline'] = 20
        self.model['resources']['finish']['capacity'] = 2

    def test_scenario_preserves_model_settings_without_overrides(self):
        original = deepcopy(self.model)
        selected = scenario(self.model)
        self.assertEqual(selected, original)
        self.assertEqual(self.model, original)

    def test_calculation_and_baseline_preserve_custom_capacity(self):
        result = calculate({'model': self.model, 'runs': 2})
        self.assertEqual(result['model']['deadline'], 20)
        self.assertEqual(result['plan']['duration'], 19)
        self.assertEqual(result['baseline']['duration'], 19)
        self.assertEqual(result['model']['resources']['finish']['capacity'], 2)

    def test_override_does_not_change_other_resources_or_baseline(self):
        result = calculate({'model': self.model, 'options': {'electrician_capacity': 2}, 'runs': 2})
        self.assertEqual(result['model']['resources']['finish']['capacity'], 2)
        self.assertEqual(result['model']['resources']['electric']['capacity'], 2)
        self.assertEqual(result['baseline']['duration'], 19)

    def test_domain_without_demo_resource_names(self):
        custom = {
            'name': 'Проверка проекта', 'deadline': 4,
            'resources': {'review': {'name': 'Эксперт', 'capacity': 2}},
            'tasks': [{'id': 'review', 'name': 'Проверка', 'duration': 2,
                       'resource': 'review', 'predecessors': []}],
        }
        result = calculate({'model': custom, 'runs': 2})
        self.assertEqual(result['plan']['duration'], 2)
        self.assertEqual(result['model']['deadline'], 4)
        with self.assertRaisesRegex(ValueError, 'B'):
            scenario(custom, delivery_delay=1)

    def test_delivery_delay_with_implicit_duration_bounds(self):
        custom = {'deadline': 10, 'resources': {}, 'tasks': [
            {'id': 'B', 'name': 'Поставка', 'duration': 2, 'predecessors': []},
        ]}
        selected = scenario(custom, delivery_delay=3)
        self.assertEqual(selected['tasks'][0]['duration'], 5)
        self.assertEqual(selected['tasks'][0]['optimistic'], 5)
        self.assertEqual(selected['tasks'][0]['pessimistic'], 5)


if __name__ == '__main__':
    unittest.main()
