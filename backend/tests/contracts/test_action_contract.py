from app.contracts.action import Action


def test_action():

    action = Action(
        type="browser.open_url",
        input={
            "url": "https://google.com",
        },
    )

    assert action.type == "browser.open_url"

    assert action.input["url"] == "https://google.com"
