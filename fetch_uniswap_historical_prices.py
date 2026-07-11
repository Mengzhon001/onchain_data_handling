"""Sample Uniswap V2 and V3 USDC/WETH prices over a UTC time range."""

import argparse
import csv
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from requests.exceptions import RequestException
from web3 import HTTPProvider, Web3

from modules import get_block_number_from_datetime, sqrt_price_x96_to_price


BASE_DIR = Path(__file__).resolve().parent
UNISWAP_V2_FACTORY = Web3.to_checksum_address(
    "0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f"
)
UNISWAP_V3_USDC_WETH_POOL = Web3.to_checksum_address(
    "0x88e6A0c2dDd26FEEb64F039a2c41296FcB3f5640"
)
USDC = Web3.to_checksum_address("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48")
WETH = Web3.to_checksum_address("0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2")
USDC_DECIMALS = 6
WETH_DECIMALS = 18


def parse_utc_datetime(value: str) -> datetime:
    """Parse an ISO-8601 datetime and normalize it to UTC."""
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "Use an ISO-8601 datetime such as 2025-09-10T00:00:00Z."
        ) from exc

    if parsed.tzinfo is None:
        raise argparse.ArgumentTypeError("Datetime values must include a timezone.")
    return parsed.astimezone(UTC)


def sample_times(start: datetime, end: datetime, interval: timedelta) -> list[datetime]:
    """Return interval-aligned samples and always include the end time."""
    samples = []
    current = start
    while current <= end:
        samples.append(current)
        current += interval
    if samples[-1] != end:
        samples.append(end)
    return samples


def load_abi(filename: str) -> list[dict]:
    with (BASE_DIR / "abi_json" / filename).open(encoding="utf-8") as abi_file:
        return json.load(abi_file)


def utc_text(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def validate_token_order(v2_pair, v3_pool, block_number: int) -> None:
    """Fail early if the configured pools are not USDC token0 and WETH token1."""
    expected = (USDC.lower(), WETH.lower())
    v2_tokens = (
        v2_pair.functions.token0().call(block_identifier=block_number).lower(),
        v2_pair.functions.token1().call(block_identifier=block_number).lower(),
    )
    v3_tokens = (
        v3_pool.functions.token0().call(block_identifier=block_number).lower(),
        v3_pool.functions.token1().call(block_identifier=block_number).lower(),
    )
    if v2_tokens != expected or v3_tokens != expected:
        raise RuntimeError("The configured pools do not use the expected USDC/WETH order.")


def v2_usdc_per_weth(pair_contract, block_number: int) -> float:
    reserve0, reserve1, _ = pair_contract.functions.getReserves().call(
        block_identifier=block_number
    )
    usdc_reserve = reserve0 / (10**USDC_DECIMALS)
    weth_reserve = reserve1 / (10**WETH_DECIMALS)
    if weth_reserve == 0:
        raise ValueError(f"The V2 WETH reserve is zero at block {block_number}.")
    return usdc_reserve / weth_reserve


def v3_usdc_per_weth(pool_contract, block_number: int) -> float:
    sqrt_price_x96 = pool_contract.functions.slot0().call(
        block_identifier=block_number
    )[0]
    weth_per_usdc = sqrt_price_x96_to_price(
        sqrt_price_x96, USDC_DECIMALS, WETH_DECIMALS
    )
    if weth_per_usdc == 0:
        raise ValueError(f"The V3 price is zero at block {block_number}.")
    return 1 / weth_per_usdc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch historical Uniswap V2 and V3 USDC/WETH price samples."
    )
    parser.add_argument(
        "--start",
        required=True,
        type=parse_utc_datetime,
        help="Inclusive ISO-8601 start time, for example 2025-09-10T00:00:00Z.",
    )
    parser.add_argument(
        "--end",
        required=True,
        type=parse_utc_datetime,
        help="Inclusive ISO-8601 end time.",
    )
    parser.add_argument(
        "--interval-minutes",
        type=int,
        default=60,
        help="Minutes between samples (default: 60).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("uniswap_prices.csv"),
        help="CSV output path (default: uniswap_prices.csv).",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.end < args.start:
        raise SystemExit("--end must be at or after --start.")
    if args.interval_minutes <= 0:
        raise SystemExit("--interval-minutes must be greater than zero.")

    load_dotenv(BASE_DIR / ".env")
    rpc_url = os.getenv("ETH_URL", "")
    etherscan_api_key = os.getenv("ETHERSCAN_API_KEY", "")
    if not rpc_url or not etherscan_api_key:
        raise SystemExit("ETH_URL and ETHERSCAN_API_KEY must be set in .env.")

    web3 = Web3(HTTPProvider(rpc_url, request_kwargs={"timeout": 30}))
    times = sample_times(
        args.start, args.end, timedelta(minutes=args.interval_minutes)
    )

    try:
        samples = [
            (timestamp, get_block_number_from_datetime(timestamp, etherscan_api_key))
            for timestamp in times
        ]

        factory = web3.eth.contract(
            address=UNISWAP_V2_FACTORY, abi=load_abi("v2_factory")
        )
        first_block = samples[0][1]
        pair_address = factory.functions.getPair(USDC, WETH).call(
            block_identifier=first_block
        )
        if int(pair_address, 16) == 0:
            raise RuntimeError(f"No Uniswap V2 USDC/WETH pair at block {first_block}.")

        v2_pair = web3.eth.contract(address=pair_address, abi=load_abi("v2_pool"))
        v3_pool = web3.eth.contract(
            address=UNISWAP_V3_USDC_WETH_POOL, abi=load_abi("v3_pool")
        )
        validate_token_order(v2_pair, v3_pool, first_block)

        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", newline="", encoding="utf-8") as output_file:
            writer = csv.DictWriter(
                output_file,
                fieldnames=[
                    "requested_time_utc",
                    "block_number",
                    "block_time_utc",
                    "v2_usdc_per_weth",
                    "v3_usdc_per_weth",
                ],
            )
            writer.writeheader()
            for index, (requested_time, block_number) in enumerate(samples, start=1):
                block = web3.eth.get_block(block_number)
                writer.writerow(
                    {
                        "requested_time_utc": utc_text(requested_time),
                        "block_number": block_number,
                        "block_time_utc": utc_text(
                            datetime.fromtimestamp(block["timestamp"], UTC)
                        ),
                        "v2_usdc_per_weth": f"{v2_usdc_per_weth(v2_pair, block_number):.8f}",
                        "v3_usdc_per_weth": f"{v3_usdc_per_weth(v3_pool, block_number):.8f}",
                    }
                )
                print(
                    f"Fetched {index}/{len(samples)} samples at block {block_number}",
                    file=sys.stderr,
                )
    except RequestException:
        raise SystemExit(
            "A remote API connection failed. Check the RPC and Etherscan credentials."
        ) from None

    print(f"Wrote {len(samples)} samples to {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
