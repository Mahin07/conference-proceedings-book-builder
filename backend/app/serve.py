"""Start the API in one process: migrations, then demo data (DEMO_MODE only), then the server.

    python -m app.serve        # listens on $PORT (default 10000), one worker

Used by the free demo on Render (render.yaml). There the service gets a tenth of a CPU and its disk
is erased whenever it sleeps, so every visit after a quiet spell starts the API from scratch.
Importing the application alone takes about 30 seconds at that speed; running ``alembic upgrade
head``, ``python -m app.demo ensure`` and ``uvicorn`` as three commands imported it three times.
One process imports it once, which roughly halves the wait for the first page.

The Docker Compose production setup keeps its separate ``migrate`` service and plain uvicorn command.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_migrations() -> None:
    from alembic import command
    from alembic.config import Config

    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "alembic"))
    command.upgrade(config, "head")


def main() -> int:
    run_migrations()

    from app.config import get_settings
    from app.main import app

    if get_settings().demo_mode:
        from app import demo

        code = demo.main(["app.demo", "ensure"])
        if code:
            return code

    import uvicorn

    # One worker: rate limits and the PDF generation limit are kept per process. Proxy headers are
    # read by the app itself (TRUST_PROXY_HEADERS / FORWARDED_FOR_MODE), not by uvicorn.
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "10000")), workers=1, proxy_headers=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
