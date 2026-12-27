"""Start the app: python -m innovation_index"""

from __future__ import annotations

import argparse
import logging
import socket
from pathlib import Path

from waitress import serve

from .api import create_app
from .config import (
    DEFAULT_DATA_DIR,
    DEFAULT_PORT,
    DEFAULT_RANK_THRESHOLD,
    DataFileError,
    Settings,
)
from .library import IntegrityError, Library

HOST = "127.0.0.1"


def port_is_free(port: int) -> bool:
    """Windows lets two servers share a port, and then only one of them gets the requests."""
    option = getattr(socket, "SO_EXCLUSIVEADDRUSE", socket.SO_REUSEADDR)
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, option, 1)
        try:
            probe.bind((HOST, port))
        except (OSError, OverflowError):
            return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(prog="innovation_index", description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument(
        "--threshold",
        type=int,
        default=DEFAULT_RANK_THRESHOLD,
        help="places an economy must move before the verdict is improved or declined",
    )
    parser.add_argument(
        "--reset", action="store_true", help="replace the stored editions with the demo data"
    )
    arguments = parser.parse_args()
    if arguments.threshold < 1:
        parser.error("--threshold must be at least 1")
    if not port_is_free(arguments.port):
        parser.error(f"port {arguments.port} cannot be used, choose another one with --port")

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("waitress").setLevel(logging.WARNING)
    library = Library(
        Settings(data_dir=arguments.data_dir.resolve(), rank_threshold=arguments.threshold)
    )
    if arguments.reset:
        library.build_demo()
    try:
        library.open()
    except (IntegrityError, DataFileError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Innovation Index Analytics is running at http://{HOST}:{arguments.port}")
    print("Press Ctrl+C to stop.", flush=True)
    serve(create_app(library), host=HOST, port=arguments.port, threads=8)


if __name__ == "__main__":
    main()
