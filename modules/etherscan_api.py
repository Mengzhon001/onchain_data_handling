import requests
import datetime


def get_block_number_from_datetime(dt: datetime.datetime, api_key: str) -> int:
    """
    Get the Ethereum block number for a given datetime using Etherscan API.

    Args:
        dt (datetime.datetime): The datetime object (UTC) to query.
        api_key (str): Your Etherscan API key.

    Returns:
        int: The Ethereum block number.
    """
    if dt.tzinfo is None:
        raise ValueError("dt must include a timezone")

    # Convert the absolute time to a UNIX timestamp.
    timestamp = int(dt.timestamp())

    response = requests.get(
        "https://api.etherscan.io/v2/api",
        params={
            "chainid": 1,
            "module": "block",
            "action": "getblocknobytime",
            "timestamp": timestamp,
            "closest": "before",
            "apikey": api_key,
        },
        timeout=10,
    )
    response.raise_for_status()
    data = response.json()

    if data.get("status") != "1" or "result" not in data:
        message = data.get("message", "unknown error")
        raise ValueError(f"Etherscan request failed: {message}")

    return int(data["result"])
