from app.privacy.service import PrivacyService


def test_privacy_service_redacts_secrets_and_contact_data():
    value = PrivacyService().redact({
        "api_key": "secret-value",
        "message": "email me at person@example.com with Bearer abc.def",
    })
    assert value["api_key"] == "[redacted]"
    assert "person@example.com" not in value["message"]
    assert "abc.def" not in value["message"]
