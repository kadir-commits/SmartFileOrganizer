import ast
from pathlib import Path

runner_path = Path("core/startup_runner.py")
source = runner_path.read_text(encoding="utf-8")

ast.parse(source)

compile(source, str(runner_path), "exec")

print("Startup runner syntax: OK")