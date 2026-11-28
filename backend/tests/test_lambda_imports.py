"""The Lambda package must work without the pipeline-only dependencies (jsonschema, sympy).

infra/build.sh stages app/ plus the few pipeline modules the live translator imports. These tests
check that those modules import without jsonschema/sympy and that build.sh ships them.
"""

from __future__ import annotations

import re
import subprocess
import sys

from app.config import BACKEND_DIR

BUILD_SH = BACKEND_DIR.parent / "infra" / "build.sh"
LAMBDA_PIPELINE_MODULES = ["__init__.py", "bedrock.py", "common.py", "schemas.py"]
LAMBDA_PROMPTS = ["translate_system.txt", "translate_user.txt"]

_IMPORT_CHECK = """
import sys

class Block:
    # jsonschema/sympy are installed in the dev venv; make importing them fail like on Lambda.
    def find_spec(self, name, path=None, target=None):
        if name.split('.')[0] in ('jsonschema', 'sympy'):
            raise ImportError(f'{name} is not in the Lambda package')
        return None

sys.meta_path.insert(0, Block())
import app.main, app.live_translator, pipeline.bedrock, pipeline.common, pipeline.schemas
from app.live_translator import _system_prompt, _user_prompt
assert _system_prompt()
bad = sorted(m for m in sys.modules if m.split('.')[0] in ('jsonschema', 'sympy'))
assert not bad, bad
print('ok')
"""


def test_live_translator_imports_without_jsonschema_or_sympy() -> None:
    result = subprocess.run(
        [sys.executable, "-c", _IMPORT_CHECK],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok"


def test_build_sh_stages_the_pipeline_files_the_lambda_needs() -> None:
    script = BUILD_SH.read_text(encoding="utf-8")
    modules = re.search(r"for f in ([^;]+); do\s+cp \"\$BACKEND_DIR/pipeline/\$f\"", script)
    prompts = re.search(r"for f in ([^;]+); do\s+cp \"\$BACKEND_DIR/pipeline/prompts/\$f\"", script)
    assert modules and prompts, "build.sh no longer stages pipeline modules/prompts"
    assert modules[1].split() == LAMBDA_PIPELINE_MODULES
    assert prompts[1].split() == LAMBDA_PROMPTS
    for name in LAMBDA_PIPELINE_MODULES:
        assert (BACKEND_DIR / "pipeline" / name).is_file(), name
    for name in LAMBDA_PROMPTS:
        assert (BACKEND_DIR / "pipeline" / "prompts" / name).is_file(), name
