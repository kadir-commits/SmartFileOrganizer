import os
import runpy
import sys
import traceback

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from core.paths import APP_DATA_DIR


LOG_PATH = APP_DATA_DIR / "startup.log"
def main():

    os.chdir(PROJECT_ROOT)

    log = LOG_PATH.open("a", encoding="utf-8", buffering=1)

    sys.stdout = log
    sys.stderr = log

    print("\n--- Engine startup ---", flush=True)

    try:
        runpy.run_module(
            "core.engine_server",
            run_name="__main__"
        )

    except BaseException:
        traceback.print_exc(file=log)

    finally:
        log.close()


if __name__ == "__main__":
    main()