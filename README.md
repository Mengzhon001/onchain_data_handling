# On-chain Data Handling Examples

This repository contains small Python examples for reading Ethereum and Solana
on-chain data. The Ethereum examples focus on Uniswap event decoding, historical
contract calls, and time-to-block conversion. They make read-only RPC calls and
do not create or sign transactions.

## Requirements

- Python 3.12
- An Ethereum RPC endpoint with archive access for historical contract calls
- An Etherscan API key for converting timestamps to Ethereum block numbers
- A Solana RPC endpoint for the Raydium example

The repository includes a shared classroom `.env`. Treat its URLs and keys as
class credentials: apply provider rate limits, do not use them in production,
and rotate them after the course.

## Setup

Create and activate a Python 3.12 virtual environment:

```bash
python3.12 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
```

The scripts read these variables from `.env`:

```dotenv
ETH_URL=https://your-ethereum-rpc.example
SOL_URL=https://your-solana-rpc.example
ETHERSCAN_API_KEY=your-etherscan-api-key
```

Run commands from the repository root so the scripts can find `abi_json/`.

## Uniswap Event Logs

[`fetch_decode_events_eth_uniswap.py`](fetch_decode_events_eth_uniswap.py)
requests Uniswap swap logs over a five-block range and decodes the indexed and
non-indexed event fields.

```bash
python fetch_decode_events_eth_uniswap.py
```

The script runs the V2 example by default. Change the block range in
`fetch_decode_v2()`. To explore V3 events, call `fetch_decode_v3()` near the
bottom of the file. The event topic hashes are in `modules/config.py`, and the
ABI decoding logic is in `modules/uniswap_event_decoder.py`.

The query filters by event signature but not by pool address, so it is useful
for showing how topics work across all Uniswap pools. Add an `address` field to
the `web3.eth.get_logs()` filter when studying one pool.

## One-block Historical Prices

[`fetch_uniswap_v2_historical_call.py`](fetch_uniswap_v2_historical_call.py)
reads the USDC/WETH pair reserves at a historical block. The reserve ratio gives
the pool's spot price before fees and price impact.

```bash
python fetch_uniswap_v2_historical_call.py
```

[`fetch_uniswap_v3_historical_call.py`](fetch_uniswap_v3_historical_call.py)
reads `slot0()` from the Uniswap V3 0.05% USDC/WETH pool and converts its
`sqrtPriceX96` value into a human-readable spot price.

```bash
python fetch_uniswap_v3_historical_call.py
```

Both examples currently use block `23306211`. Change `blockNo` to study another
block. The configured Ethereum endpoint must retain historical state for that
block; a non-archive endpoint may reject older calls.

## Price Samples Over Time

[`fetch_uniswap_historical_prices.py`](fetch_uniswap_historical_prices.py)
is a command-line wrapper around
[`modules/uniswap_price_fetcher.py`](modules/uniswap_price_fetcher.py). It works
with any compatible Uniswap V2 or V3 pool instead of hardcoding one pool or
token pair.

The required address arguments are:

- `--pool`: the V2 pair or V3 pool contract.
- `--base-token`: the token being priced.
- `--quote-token`: the token used to express that price.

The base and quote addresses must match the pool's on-chain `token0` and
`token1`, but they may be supplied in either order. For example, using stETH as
the base and WETH as the quote produces WETH per stETH. Reversing the arguments
produces stETH per WETH. Token symbols, decimals, and pool order are discovered
and validated on-chain.

For each requested UTC timestamp the script:

1. Uses Etherscan to find the closest Ethereum block at or before that time.
2. Reads V2 reserves or the V3 `slot0()`, according to `--version`.
3. Converts the pool state into quote-token units per one base token.
4. Writes the observation and token metadata to CSV.

### Tested V2 example: stETH priced in WETH

```bash
python fetch_uniswap_historical_prices.py \
  --version v2 \
  --pool 0x4028DAAC072e492d34a3Afdbef0ba7e35D8b55C4 \
  --base-token 0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84 \
  --quote-token 0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2 \
  --start 2025-09-10T00:00:00Z \
  --end 2025-09-10T06:00:00Z \
  --interval-minutes 60 \
  --output steth_weth_v2.csv
```

### Tested V3 example: ezETH priced in WETH

The supplied V3 pool reports ezETH as
`0xbf5495Efe5DB9ce00f80364C8B423567e58d2110`.

```bash
python fetch_uniswap_historical_prices.py \
  --version v3 \
  --pool 0xBE80225f09645f172B079394312220637C440A63 \
  --base-token 0xbf5495Efe5DB9ce00f80364C8B423567e58d2110 \
  --quote-token 0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2 \
  --start 2025-09-10T00:00:00Z \
  --end 2025-09-10T06:00:00Z \
  --interval-minutes 60 \
  --output ezeth_weth_v3.csv
```

### Using the module directly

The module can also fetch one block without using the CSV script:

```python
import os

from dotenv import load_dotenv
from web3 import HTTPProvider, Web3

from modules import UniswapPoolPricer

load_dotenv()
web3 = Web3(HTTPProvider(os.environ["ETH_URL"]))

pricer = UniswapPoolPricer(
    web3=web3,
    pool_version="v2",
    pool_address="0x4028DAAC072e492d34a3Afdbef0ba7e35D8b55C4",
    base_token_address="0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
    quote_token_address="0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
)
price = pricer.get_price(23328981)
print(f"1 {price.base_token.symbol} = {price.quote_per_base} {price.quote_token.symbol}")
```

`get_price()` accepts an Ethereum block number or a Web3 block identifier such
as `"latest"`. It returns a `PoolPrice` dataclass with the pool, block, token
metadata, timestamp, and `Decimal` price.

### CSV output

| Column | Meaning |
| --- | --- |
| `requested_time_utc` | Requested sample time |
| `block_number` | Closest block at or before the requested time |
| `block_time_utc` | Actual timestamp of that block |
| `pool_version` | `v2` or `v3` |
| `pool_address` | Pool contract used for the observation |
| `base_symbol`, `base_address` | Token being priced |
| `quote_symbol`, `quote_address` | Token used to express the price |
| `quote_per_base` | Units of quote token per one base token |

The start and end are inclusive. If the end does not align with the interval,
the script adds one final sample exactly at the end time. Use longer intervals
for classroom demonstrations to stay within RPC and Etherscan rate limits.

These values are pool spot-price observations, not trade execution quotes.
Actual swaps include fees, price impact, and possibly MEV effects.

## Datetime to Block Number

[`get_blockno_by_time.py`](get_blockno_by_time.py) converts a UTC `datetime` to
the closest Ethereum block at or before that time using Etherscan:

```bash
python get_blockno_by_time.py
```

Change the `dt` value in the script to query another time. Use a timezone-aware
UTC `datetime` when extending the example.

## Solana Raydium Log Example

[`fetch_decode_logs_sol_ray.py`](fetch_decode_logs_sol_ray.py) fetches a Solana
transaction, extracts its Raydium `ray_log` message, and decodes the binary log:

```bash
python fetch_decode_logs_sol_ray.py
```

Change the transaction signature to inspect another Raydium transaction.

## Project Structure

```text
abi_json/                              Contract ABIs used by Web3.py
modules/                               Shared decoders and conversion helpers
modules/uniswap_price_fetcher.py       Generic V2/V3 pool pricing module
fetch_decode_events_eth_uniswap.py     Uniswap V2/V3 event-log example
fetch_uniswap_v2_historical_call.py    One-block V2 price example
fetch_uniswap_v3_historical_call.py    One-block V3 price example
fetch_uniswap_historical_prices.py     Generic pool time-range CSV wrapper
get_blockno_by_time.py                 Datetime-to-block example
fetch_decode_logs_sol_ray.py           Solana/Raydium log example
```

## Common Problems

- `ModuleNotFoundError`: activate `venv` and install `requirements.txt`.
- TLS or connection errors: replace the RPC URL with an active provider endpoint.
- Historical-state errors: use an Ethereum archive endpoint or choose a newer block.
- Etherscan errors: verify `ETHERSCAN_API_KEY` and reduce the request rate.
- Pool-token mismatch: pass exactly the two addresses returned by `token0()` and
  `token1()` for that pool.
- Empty log results: choose a block range containing matching swap events.
