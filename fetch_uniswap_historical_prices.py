"""Fetch historical prices for an arbitrary Uniswap V2 or V3 pool."""

import argparse
import csv
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from requests.exceptions import RequestException
from web3 import HTTPProvider, Web3

from modules import UniswapPoolPricer, get_block_number_from_datetime


BASE_DIR = Path(__file__).resolve().parent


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


def utc_text(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch historical quote-per-base prices from one Uniswap V2 or V3 pool."
        )
    )
    parser.add_argument("--version", required=True, choices=("v2", "v3"))
    parser.add_argument("--pool", required=True, help="Pool contract address.")
    parser.add_argument(
        "--base-token",
        required=True,
        help="Address of the token being priced.",
    )
    parser.add_argument(
        "--quote-token",
        required=True,
        help="Address of the token used to express the price.",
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
        pricer = UniswapPoolPricer(
            web3=web3,
            pool_version=args.version,
            pool_address=args.pool,
            base_token_address=args.base_token,
            quote_token_address=args.quote_token,
        )
        samples = [
            (timestamp, get_block_number_from_datetime(timestamp, etherscan_api_key))
            for timestamp in times
        ]

        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", newline="", encoding="utf-8") as output_file:
            fieldnames = [
                "requested_time_utc",
                "block_number",
                "block_time_utc",
                "pool_version",
                "pool_address",
                "base_symbol",
                "base_address",
                "quote_symbol",
                "quote_address",
                "quote_per_base",
            ]
            writer = csv.DictWriter(output_file, fieldnames=fieldnames)
            writer.writeheader()

            for index, (requested_time, block_number) in enumerate(samples, start=1):
                price = pricer.get_price(block_number)
                writer.writerow(
                    {
                        "requested_time_utc": utc_text(requested_time),
                        "block_number": price.block_number,
                        "block_time_utc": utc_text(price.block_time),
                        "pool_version": price.pool_version,
                        "pool_address": price.pool_address,
                        "base_symbol": price.base_token.symbol,
                        "base_address": price.base_token.address,
                        "quote_symbol": price.quote_token.symbol,
                        "quote_address": price.quote_token.address,
                        "quote_per_base": format(price.quote_per_base, ".18g"),
                    }
                )
                print(
                    f"Fetched {index}/{len(samples)}: "
                    f"1 {price.base_token.symbol} = "
                    f"{price.quote_per_base:.10g} {price.quote_token.symbol} "
                    f"at block {price.block_number}",
                    file=sys.stderr,
                )
    except RequestException:
        raise SystemExit(
            "A remote API connection failed. Check the RPC and Etherscan credentials."
        ) from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None

    print(f"Wrote {len(samples)} samples to {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
