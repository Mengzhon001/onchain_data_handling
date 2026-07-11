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
combines the earlier examples into a command-line workflow. For each requested
UTC timestamp it:

1. Uses Etherscan to find the closest Ethereum block at or before that time.
2. Reads Uniswap V2 USDC/WETH reserves at that block.
3. Reads the Uniswap V3 0.05% USDC/WETH pool's `slot0()` at that block.
4. Writes both prices, quoted as USDC per WETH, to CSV.

For example, fetch hourly samples over six hours:

```bash
python fetch_uniswap_historical_prices.py \
  --start 2025-09-10T00:00:00Z \
  --end 2025-09-10T06:00:00Z \
  --interval-minutes 60 \
  --output uniswap_prices.csv
```

The CSV contains:

| Column | Meaning |
| --- | --- |
| `requested_time_utc` | Requested sample time |
| `block_number` | Closest block at or before the requested time |
| `block_time_utc` | Actual timestamp of that block |
| `v2_usdc_per_weth` | Uniswap V2 reserve-ratio price |
| `v3_usdc_per_weth` | Uniswap V3 `slot0` spot price |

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
fetch_decode_events_eth_uniswap.py     Uniswap V2/V3 event-log example
fetch_uniswap_v2_historical_call.py    One-block V2 price example
fetch_uniswap_v3_historical_call.py    One-block V3 price example
fetch_uniswap_historical_prices.py     Time-range V2/V3 CSV sampler
get_blockno_by_time.py                 Datetime-to-block example
fetch_decode_logs_sol_ray.py           Solana/Raydium log example
```

## Common Problems

- `ModuleNotFoundError`: activate `venv` and install `requirements.txt`.
- TLS or connection errors: replace the RPC URL with an active provider endpoint.
- Historical-state errors: use an Ethereum archive endpoint or choose a newer block.
- Etherscan errors: verify `ETHERSCAN_API_KEY` and reduce the request rate.
- Empty log results: choose a block range containing matching swap events.
