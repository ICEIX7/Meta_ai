"""Inference boundaries, independent of tool/network permissions."""
from urllib.parse import urlsplit

from app.config.settings import settings, _base_settings


class LocalModelPolicyError(PermissionError):
    pass


def require_model_access(provider: str, endpoint: str = "") -> None:
    restricted = settings.desktop_cloud_text_only
    local_only = settings.local_models_only or (restricted and _base_settings.local_models_only)
    if not local_only and not restricted:
        return
    if restricted and provider != 'ollama' and provider != _base_settings.desktop_cloud_provider:
        raise LocalModelPolicyError('ผู้ให้บริการนี้ไม่ได้รับอนุญาตในโหมดคลาวด์ที่เลือกค่ะ')
    if not local_only and restricted and provider == settings.desktop_cloud_provider:
        host = {'typhoon':'api.opentyphoon.ai', 'openai':'api.openai.com', 'gemini':'generativelanguage.googleapis.com',
                'compatible':'api.groq.com'}.get(provider, '')
        if not host:
            raise LocalModelPolicyError('ผู้ให้บริการคลาวด์ยังไม่ได้รับอนุญาตค่ะ')
        if not endpoint:
            return
        target=urlsplit(endpoint)
        expected_path = '/v1beta' if provider == 'gemini' else '/openai/v1' if provider == 'compatible' else '/v1'
        if (target.scheme=='https' and target.hostname==host and target.port in {None,443}
                and target.path.rstrip('/')==expected_path and not target.username and not target.password
                and not target.query and not target.fragment):
            return
        raise LocalModelPolicyError('อนุญาตเฉพาะ API ทางการของผู้ให้บริการข้อความที่เลือกค่ะ')
    if provider != "ollama":
        raise LocalModelPolicyError("นีว่าใช้โมเดลในเครื่องเท่านั้น ไม่ได้ส่งข้อมูลให้โมเดลภายนอกค่ะ")
    address = urlsplit(endpoint)
    if (address.scheme != "http" or address.hostname not in {"localhost", "127.0.0.1", "::1"}
            or address.username or address.password or address.path not in {"", "/"}
            or address.query or address.fragment):
        raise LocalModelPolicyError("โมเดลต้องเชื่อมผ่าน loopback ของ Mac เครื่องนี้ค่ะ")
