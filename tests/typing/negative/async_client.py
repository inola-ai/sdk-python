import httpx2
from tenacity import Retrying

from inola_sdk import AsyncInolaClient, Image


async def invalid_arguments(client: AsyncInolaClient) -> None:
    await client.system_one(None, {})  # E: Argument `None` is not assignable to parameter `state`
    AsyncInolaClient(api_key="test", retry=Retrying())  # E: Argument `Retrying` is not assignable to parameter `retry`
    AsyncInolaClient(api_key="test", http_client=httpx2.Client())  # E: Argument `Client` is not assignable to parameter `http_client`
    await client.system_one("x", {}, retry=Retrying())  # E: Argument `Retrying` is not assignable to parameter `retry`
    await client.system_one("x", {}, response_model=int)  # E: No matching overload
    await client.system_one("x", {}, response_model=object())  # E: No matching overload
    await client.system_one("x", {}, assets={"<photo>": b"image"})  # E: No matching overload
    Image(iter([b"image"]))  # E: is not assignable to parameter `data`
    Image("photo.png")  # E: `Literal['photo.png']` is not assignable to parameter `data`
    Image(b"aGk=", encoding="base64")  # E: Unexpected keyword argument `encoding`
    await client.system_one("x", {}, assets={1: Image(b"image")})  # E: No matching overload
