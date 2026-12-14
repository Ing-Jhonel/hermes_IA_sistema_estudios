import ast
from pathlib import Path
import unittest


class IndependenceTest(unittest.TestCase):
    def test_scripts_do_not_reference_previous_workspace(self):
        scripts = Path(__file__).resolve().parents[1] / 'scripts'
        forbidden = {'hermes_workspace', 'moodle_mcp', 'subir_archivo', 'procesados.json'}
        for path in scripts.glob('*.py'):
            with self.subTest(script=path.name):
                for node in ast.walk(ast.parse(path.read_text(encoding='utf-8-sig'))):
                    tokens = []
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        tokens.append(node.value)
                    elif isinstance(node, ast.Import):
                        tokens.extend(name.name for name in node.names)
                    elif isinstance(node, ast.ImportFrom):
                        tokens.append(node.module or '')
                    self.assertFalse({word for word in forbidden for token in tokens if word in token}, path.name)
