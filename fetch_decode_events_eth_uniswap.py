
from web3 import Web3, HTTPProvider
import json

from pprint import pprint
import os
from dotenv import load_dotenv

from modules import (
    decode_uniswap_v2_swap,
    decode_uniswap_v3_swap,
    EVENT_TOPICS
)

load_dotenv()

url = os.getenv("ETH_URL", "")

web3 = Web3(HTTPProvider(url))


def fetch_decode_v2():
    logs_v2 = web3.eth.get_logs(
        {
            "topics": [
                EVENT_TOPICS['uniswap_v2']
            ],
            "fromBlock": 23328926,
            "toBlock": int(23328926 + 5),
        }
    )
    print(logs_v2[0])
    decoded_event_v2 = decode_uniswap_v2_swap(logs_v2[0])
    print('Event of v2')
    pprint(decoded_event_v2)


def fetch_decode_v3():

    logs_v3 = web3.eth.get_logs(
        {
            "topics": [
                EVENT_TOPICS['uniswap_v3']
            ],
            "fromBlock": 23328916,
            "toBlock": int(23328916 + 5),
        }
    )

    decoded_event_v3 = decode_uniswap_v3_swap(logs_v3[0])
    print('Event of v3')
    pprint(decoded_event_v3)


fetch_decode_v2()
print(' ')
print('*'*30)
# fetch_decode_v3()