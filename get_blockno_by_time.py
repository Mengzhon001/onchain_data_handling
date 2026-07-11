import datetime

from modules import get_block_number_from_datetime

import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("ETHERSCAN_API_KEY", "")


# Example: Get block number for Jan 10, 2025 13:15:24 UTC
dt = datetime.datetime(2025, 1, 10, 13, 15, 24, tzinfo=datetime.UTC)
block_number = get_block_number_from_datetime(dt, api_key)
print("Block number:", block_number)
