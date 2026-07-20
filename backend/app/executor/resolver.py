import re

from app.executor.context import ExecutionContext


class VariableResolver:

    VARIABLE_PATTERN = re.compile(r"\$\{([^}]+)\}")

    def __init__(
        self,
        context: ExecutionContext,
    ):
        self.context = context

    def resolve(
        self,
        data: dict,
    ) -> dict:

        return self._resolve_value(data)

    def _resolve_value(
        self,
        value,
    ):

        # ---------- String ----------
        if isinstance(value, str):

            # กรณีเป็นตัวแปรทั้งก้อน เช่น "${browser.tabs}"
            if self.VARIABLE_PATTERN.fullmatch(value):

                variable = value[2:-1]

                return self.context.get(variable)

            # กรณีมีข้อความผสม เช่น "Hello ${name}"
            def replace(match):

                variable = match.group(1)

                resolved = self.context.get(variable)

                if resolved is None:
                    return match.group(0)

                return str(resolved)

            return self.VARIABLE_PATTERN.sub(
                replace,
                value,
            )

        # ---------- Dict ----------
        if isinstance(value, dict):

            return {key: self._resolve_value(val) for key, val in value.items()}

        # ---------- List ----------
        if isinstance(value, list):

            return [self._resolve_value(item) for item in value]

        # ---------- Primitive ----------
        return value
