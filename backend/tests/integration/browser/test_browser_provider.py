import asyncio

from app.providers.browser.apple_script import mac_browser_provider


async def main():

    page = await mac_browser_provider.current_page()

    print(page)


asyncio.run(main())
