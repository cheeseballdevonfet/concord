"""GST-NOTE-1 (s107 follow-on 45): the AUD-E2E-001 class outside the
document path. The GST rate is versioned config; no sentence a user reads
may quote its current value as if it were a constant. Two sites survived
s98's sweep of the document builders: the Reports screen's GST & TDS note
and Partner.state_code's help text.

Proven here the way s98 proved the document builders: the module's real
STRING LITERALS are scanned via the AST (docstrings excluded - they may
describe the decision that set the rate), and the model field's help text
is read off the field."""
import ast
import inspect
import re

from django.test import SimpleTestCase

from core import models, reports

# A rate literal: the number is not part of a longer figure ('99%', '19%',
# '180 days' do not match) - anchored so the gate names only what it means.
RATE_LITERALS = (r'(?<![0-9.])18\s?%', r'@\s?18', r'at 18(?![:0-9])',
                 r'(?<![0-9.])9\s?%')


def string_literals(module):
    tree = ast.parse(inspect.getsource(module))
    docs = set()
    for node in ast.walk(tree):
        body = getattr(node, 'body', None)
        if (isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                              ast.AsyncFunctionDef))
                and body and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)):
            docs.add(id(body[0].value))
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and id(n) not in docs]


class NoRateLiteralOutsideTheDocumentsTests(SimpleTestCase):
    def test_the_reports_module_quotes_no_gst_rate(self):
        for text in string_literals(reports):
            for bad in RATE_LITERALS:
                self.assertIsNone(
                    re.search(bad, text),
                    'reports re-hardcodes the GST rate: %r matches %r'
                    % (text[:80], bad))

    def test_the_state_code_help_text_quotes_no_gst_rate(self):
        text = models.Partner._meta.get_field('state_code').help_text
        for bad in RATE_LITERALS:
            self.assertIsNone(re.search(bad, text), bad)
        self.assertIn('the same amount either way', text)

    def test_the_patterns_name_only_a_rate(self):
        for ok in ('99% of rows', '19% either way', 'at 180 days', 'at 18:00'):
            for bad in RATE_LITERALS:
                self.assertIsNone(re.search(bad, ok), (ok, bad))
        for hit in ('(18% on the gross', 'GST @18%', 'IGST at 18%', 'at 9% each'):
            self.assertTrue(any(re.search(bad, hit) for bad in RATE_LITERALS), hit)
