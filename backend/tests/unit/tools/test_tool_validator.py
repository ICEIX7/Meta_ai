import pytest

from app.tools.metadata import ToolMetadata
from app.tools.validator import ToolValidator


def test_tool_validator_success():

    metadata = ToolMetadata(
        name="browser.open",
        capability="browser",
        description="Open website",
        input_schema={
            "url": "string",
        },
    )

    validator = ToolValidator()

    validator.validate(
        metadata,
        {
            "url": "https://google.com",
        },
    )


def test_tool_validator_missing_required():

    metadata = ToolMetadata(
        name="browser.open",
        capability="browser",
        description="Open website",
        input_schema={
            "url": "string",
        },
    )

    validator = ToolValidator()

    with pytest.raises(ValueError):

        validator.validate(
            metadata,
            {},
        )
