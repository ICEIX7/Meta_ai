from pydantic import BaseModel


class BrowserPage(BaseModel):

    title: str

    url: str

    browser: str
