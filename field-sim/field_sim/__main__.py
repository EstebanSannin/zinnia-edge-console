import asyncio
import logging
import os

from .server import serve


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    host = os.environ.get("MODBUS_HOST", "0.0.0.0")
    port = int(os.environ.get("MODBUS_PORT", "5020"))
    asyncio.run(serve(host, port))


if __name__ == "__main__":
    main()
