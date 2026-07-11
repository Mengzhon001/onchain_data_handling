"""Generic historical spot-price reads for Uniswap V2 and V3 pools."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, localcontext
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from web3 import Web3


PoolVersion = Literal["v2", "v3"]
BlockIdentifier = int | str
ABI_DIR = Path(__file__).resolve().parents[1] / "abi_json"

ERC20_METADATA_ABI = [
    {
        "inputs": [],
        "name": "decimals",
        "outputs": [{"internalType": "uint8", "name": "", "type": "uint8"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "symbol",
        "outputs": [{"internalType": "string", "name": "", "type": "string"}],
        "stateMutability": "view",
        "type": "function",
    },
]


@dataclass(frozen=True)
class TokenMetadata:
    address: str
    symbol: str
    decimals: int


@dataclass(frozen=True)
class PoolPrice:
    pool_version: PoolVersion
    pool_address: str
    block_number: int
    block_time: datetime
    base_token: TokenMetadata
    quote_token: TokenMetadata
    quote_per_base: Decimal


@lru_cache(maxsize=2)
def _load_pool_abi(pool_version: PoolVersion) -> list[dict[str, Any]]:
    filename = "v2_pool" if pool_version == "v2" else "v3_pool"
    with (ABI_DIR / filename).open(encoding="utf-8") as abi_file:
        return json.load(abi_file)


def _checksum_address(address: str, label: str) -> str:
    if not Web3.is_address(address):
        raise ValueError(f"{label} is not a valid Ethereum address: {address}")
    return Web3.to_checksum_address(address)


class UniswapPoolPricer:
    """Read a pool spot price in a caller-selected base/quote direction."""

    def __init__(
        self,
        web3: Web3,
        pool_version: PoolVersion,
        pool_address: str,
        base_token_address: str,
        quote_token_address: str,
    ) -> None:
        if pool_version not in ("v2", "v3"):
            raise ValueError("pool_version must be 'v2' or 'v3'")

        self.web3 = web3
        self.pool_version = pool_version
        self.pool_address = _checksum_address(pool_address, "pool_address")
        base_address = _checksum_address(base_token_address, "base_token_address")
        quote_address = _checksum_address(quote_token_address, "quote_token_address")
        if base_address == quote_address:
            raise ValueError("Base and quote token addresses must be different.")

        self.pool = web3.eth.contract(
            address=self.pool_address,
            abi=_load_pool_abi(pool_version),
        )
        self.token0_address = Web3.to_checksum_address(
            self.pool.functions.token0().call()
        )
        self.token1_address = Web3.to_checksum_address(
            self.pool.functions.token1().call()
        )

        supplied_tokens = {base_address.lower(), quote_address.lower()}
        pool_tokens = {self.token0_address.lower(), self.token1_address.lower()}
        if supplied_tokens != pool_tokens:
            raise ValueError(
                "The supplied base and quote tokens do not match the pool's "
                f"token0 ({self.token0_address}) and token1 ({self.token1_address})."
            )

        token0 = self._load_token_metadata(self.token0_address)
        token1 = self._load_token_metadata(self.token1_address)
        tokens = {token0.address.lower(): token0, token1.address.lower(): token1}
        self.token0 = token0
        self.token1 = token1
        self.base_token = tokens[base_address.lower()]
        self.quote_token = tokens[quote_address.lower()]

    def _load_token_metadata(self, address: str) -> TokenMetadata:
        token = self.web3.eth.contract(address=address, abi=ERC20_METADATA_ABI)
        symbol = token.functions.symbol().call()
        if isinstance(symbol, bytes):
            symbol = symbol.rstrip(b"\0").decode("utf-8")
        return TokenMetadata(
            address=address,
            symbol=str(symbol),
            decimals=int(token.functions.decimals().call()),
        )

    def _token1_per_token0(self, block_number: int) -> Decimal:
        with localcontext() as context:
            context.prec = 80
            if self.pool_version == "v2":
                reserve0, reserve1, _ = self.pool.functions.getReserves().call(
                    block_identifier=block_number
                )
                amount0 = Decimal(reserve0) / (Decimal(10) ** self.token0.decimals)
                amount1 = Decimal(reserve1) / (Decimal(10) ** self.token1.decimals)
                if amount0 == 0 or amount1 == 0:
                    raise ValueError(f"Pool reserves are zero at block {block_number}.")
                return amount1 / amount0

            sqrt_price_x96 = self.pool.functions.slot0().call(
                block_identifier=block_number
            )[0]
            if sqrt_price_x96 == 0:
                raise ValueError(f"Pool price is zero at block {block_number}.")
            raw_ratio = Decimal(sqrt_price_x96) ** 2 / Decimal(2**192)
            decimal_adjustment = Decimal(10) ** (
                self.token0.decimals - self.token1.decimals
            )
            return raw_ratio * decimal_adjustment

    def get_price(self, block_identifier: BlockIdentifier = "latest") -> PoolPrice:
        """Return quote-token units per one base token at a block."""
        block = self.web3.eth.get_block(block_identifier)
        block_number = int(block["number"])
        token1_per_token0 = self._token1_per_token0(block_number)
        if self.base_token.address.lower() == self.token0_address.lower():
            quote_per_base = token1_per_token0
        else:
            with localcontext() as context:
                context.prec = 80
                quote_per_base = Decimal(1) / token1_per_token0

        return PoolPrice(
            pool_version=self.pool_version,
            pool_address=self.pool_address,
            block_number=block_number,
            block_time=datetime.fromtimestamp(block["timestamp"], UTC),
            base_token=self.base_token,
            quote_token=self.quote_token,
            quote_per_base=quote_per_base,
        )
