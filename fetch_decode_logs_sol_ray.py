from solana.rpc.api import Client
from solders.signature import Signature

import re
import os
from dotenv import load_dotenv

from modules import decode_ray_log

load_dotenv()

url = os.getenv("SOL_URL", "")

solana_client = Client(url)
print(solana_client.get_slot())

sig = Signature.from_string('2zwmvCeSxZ4ngrKHCvLWW9JhwvWEL35fPSXu3XBddNknMuQ8mEpnkXN4YMrw44UyM7PQTQmw71nvKXzzRWmBK3Go')
txn = solana_client.get_transaction(sig, max_supported_transaction_version=0)

logs = txn.value.transaction.meta.log_messages

pattern = re.compile(r'Program log: ray_log:\s*(\S+)')

hex_parts = [pattern.search(log).group(1) for log in logs if pattern.search(log)][0]

print(
    decode_ray_log(hex_parts)
)