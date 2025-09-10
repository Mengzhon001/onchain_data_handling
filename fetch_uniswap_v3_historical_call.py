
from web3 import Web3, HTTPProvider
import json

from pprint import pprint
import os
from dotenv import load_dotenv

from modules import sqrt_price_x96_to_price

load_dotenv()

url = os.getenv("ETH_URL", "")

web3 = Web3(HTTPProvider(url))

with open("abi_json/v3_pool", "r", encoding="utf-8") as f:
    pool_abi = json.load(f)

pool_address = Web3.to_checksum_address('0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640') #USDC/WETH pool
blockNo = 23306211

# Create contract instance
pool_contract = web3.eth.contract(address=pool_address, abi=pool_abi)

# Function to get the sqrtPriceX96 from the pool
slot0 = pool_contract.functions.slot0().call(block_identifier=(blockNo))
sqrt_price_x96 = slot0[0]  # The first element of the tuple is sqrtPriceX96

# convert the price
token0_decimals = 6  # USDC
token1_decimals = 18 # WETH


price = sqrt_price_x96_to_price(sqrt_price_x96, token0_decimals, token1_decimals)
print("Price (token1 per token0):", 1/price)
print("Price (token0 per token1):", price)