
from web3 import Web3, HTTPProvider
import json

from pprint import pprint
import os
from dotenv import load_dotenv


load_dotenv()

url = os.getenv("ETH_URL", "")

web3 = Web3(HTTPProvider(url))

with open("abi_json/v2_factory", "r", encoding="utf-8") as f:
    abi_factory = json.load(f)

with open("abi_json/v2_pool", "r", encoding="utf-8") as f:
    abi_pair = json.load(f)

factory_address = '0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f'
token0_addr = Web3.to_checksum_address('0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48') # USDC
token1_addr = Web3.to_checksum_address('0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2') # WETH
blockNo = 23306211

token0_decimals = 6  # USDC
token1_decimals = 18 # WETH

contract_factory = web3.eth.contract(address=factory_address, abi=abi_factory)
pair_address = contract_factory.functions.getPair(token0_addr, token1_addr).call(block_identifier=(blockNo))
# get the pair contract
contract_pair = web3.eth.contract(address=pair_address, abi=abi_pair)

# get reserves
Reserves = contract_pair.functions.getReserves().call()

reserve0 = Reserves[0]/(10**token0_decimals)
reserve1 = Reserves[1]/(10**token1_decimals)

print(f'Price (token1 per token0): {reserve0/reserve1}')
print(f'Price (token0 per token1): {reserve1/reserve0}')

# this price is the average price if you buy all of the WETH in the pool