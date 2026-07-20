import asyncio

from app.context.scanners.browser import BrowserScanner


async def main():

    scanner = BrowserScanner()

    state = await scanner.scan()

    print(state)


asyncio.run(main())
