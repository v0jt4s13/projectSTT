"""Pricing regressions without importing the app or accessing runtime data."""

import ast
from datetime import datetime, timezone
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import models_config


APP_SOURCE = Path(__file__).resolve().parents[1] / 'app.py'


def load_app_functions(*names, **dependencies):
    # Importing the monolith initializes users.db and external model clients.
    tree = ast.parse(APP_SOURCE.read_text(encoding='utf-8'))
    nodes = [node for node in ast.walk(tree)
             if isinstance(node, ast.FunctionDef) and node.name in names]
    if len(nodes) != len(names):
        raise AssertionError(f'Expected unique functions: {names}')
    for node in nodes:
        node.decorator_list = []
    namespace = {
        'datetime': datetime,
        'timezone': timezone,
        'resolve_pricing_key': models_config.resolve_pricing_key,
        'get_effective_model_pricing': models_config.get_effective_model_pricing,
        'get_audio_cost': models_config.get_audio_cost,
        **dependencies,
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(APP_SOURCE), 'exec'), namespace)
    return namespace


class PricingTests(unittest.TestCase):
    def setUp(self):
        # Fixture prices, not a statement about current provider rates.
        self.prices = {
            'gpt-5': {'input': 1.25, 'output': 10.0},
            'gpt-5.6-luna': {'input': 0.20, 'output': 1.20},
        }
        self.load_prices = self.enterContext(patch.object(
            models_config, 'load_pricing_data', return_value=(self.prices, None)
        ))

    def test_override_only_model_uses_exact_or_longest_prefix(self):
        for model in ('gpt-5.6-luna', 'gpt-5.6-luna-2026-09-30'):
            with self.subTest(model=model):
                self.assertEqual(models_config.resolve_pricing_key(model), 'gpt-5.6-luna')

    def test_base_models_and_unknown_models(self):
        self.assertEqual(models_config.resolve_pricing_key('gpt-4o-mini-2024-07-18'), 'gpt-4o-mini')
        self.assertIsNone(models_config.resolve_pricing_key('unknown-model'))
        self.assertIsNone(models_config.resolve_pricing_key(None))
        self.assertIsNone(models_config.resolve_pricing_key('gpt-5', {}))

    def test_no_overrides_preserves_base_pricing(self):
        self.load_prices.return_value = ({}, None)
        self.assertEqual(models_config.resolve_pricing_key('gpt-5.4-2026-01-01'), 'gpt-5.4')

    def test_token_summary_uses_override_prices_for_all_records(self):
        namespace = load_app_functions('compute_token_summary')
        records = [[
            {'model': 'gpt-5.6-luna', 'input_tokens': 1_000_000, 'output_tokens': 500_000},
            {'model': 'gpt-5.6-luna-2026-09-30', 'input_tokens': 1_000_000},
        ]]
        self.assertEqual(namespace['compute_token_summary'](records), {
            'input': 2_000_000, 'output': 500_000, 'cost_usd': 1.0,
        })
        self.load_prices.assert_called_once_with()

    def test_usage_history_uses_same_override_prices(self):
        namespace = load_app_functions('_eb', '_aggregate')
        result = namespace['_aggregate']([
            {'model': 'gpt-5.6-luna', 'input_tokens': 1_000_000, 'output_tokens': 500_000},
        ])
        self.assertAlmostEqual(result['totals']['cost'], 0.8)
        self.assertAlmostEqual(result['by_model']['gpt-5.6-luna']['cost'], 0.8)
        self.load_prices.assert_called_once_with()

    def test_audio_costs_remain_duration_based(self):
        namespace = load_app_functions('compute_token_summary')
        summary = namespace['compute_token_summary']([[{'model': 'whisper-1', 'seconds': 60}]])
        self.assertEqual(summary['cost_usd'], models_config.AUDIO_PRICING['whisper-1'])

    def run_price_update(self, payload):
        response = Mock()
        response.json.return_value = payload
        requests = Mock()
        requests.get.return_value = response
        save_prices = Mock()
        namespace = load_app_functions(
            'update_pricing_route', requests=requests,
            load_pricing_data=models_config.load_pricing_data,
            save_pricing_data=save_prices, jsonify=lambda data: data,
        )
        return namespace['update_pricing_route'](), save_prices

    def test_price_update_includes_override_only_models(self):
        for prefix in ('', 'openai/'):
            with self.subTest(prefix=prefix):
                result, save_prices = self.run_price_update({
                    prefix + 'gpt-5.6-luna': {
                        'input_cost_per_token': 0.3 / 1_000_000,
                        'output_cost_per_token': 1.5 / 1_000_000,
                    },
                })
                self.assertTrue(result['ok'])
                self.assertEqual(result['changes'], [{
                    'model': 'gpt-5.6-luna',
                    'old_input': 0.2, 'old_output': 1.2,
                    'new_input': 0.3, 'new_output': 1.5,
                }])
                save_prices.assert_called_once()
                saved = save_prices.call_args.args[0]
                self.assertEqual(saved['gpt-5.6-luna'], {'input': 0.3, 'output': 1.5})
                self.assertEqual(saved['gpt-5'], self.prices['gpt-5'])

    def test_price_update_without_changes_does_not_write(self):
        result, save_prices = self.run_price_update({
            'gpt-5.6-luna': {
                'input_cost_per_token': 0.2 / 1_000_000,
                'output_cost_per_token': 1.2 / 1_000_000,
            },
        })
        self.assertEqual(result, {'ok': True, 'changes': [], 'timestamp': None})
        save_prices.assert_not_called()


if __name__ == '__main__':
    unittest.main()
