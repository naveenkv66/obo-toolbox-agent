import logging
import os
from functools import partial

from dotenv import load_dotenv
from agent_framework_foundry_hosting import ResponsesHostServer

from agent import create_agent
from config import Settings

load_dotenv(override=False)
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))


def main() -> None:
    settings = Settings.from_env()
    ResponsesHostServer(agent=partial(create_agent, settings)).run()


if __name__ == "__main__":
    main()
