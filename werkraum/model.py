"""HTTP-Adapter für die OpenAI-kompatible API von Docker Model Runner."""

import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen


class ModelUnavailable(RuntimeError):
    """Der Modell-Endpunkt ist nicht erreichbar."""


class ModelResponseError(RuntimeError):
    """Der Endpunkt oder das Modell hat keine nutzbare Antwort geliefert."""


class ModelClient:
    def __init__(self, name, base_url):
        self.name = name
        self.base_url = base_url.rstrip("/")

    def _request(self, path, body=None, timeout=180):
        data = None if body is None else json.dumps(body).encode()
        request = Request(self.base_url + path, data=data, headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=timeout) as response:
            return json.load(response)

    def is_available(self):
        def normalize(name):
            return name.removeprefix("docker.io/").removesuffix(":latest")

        try:
            models = self._request("/models", timeout=3)["data"]
            return any(normalize(model["id"]) == normalize(self.name) for model in models)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return False

    def complete(self, messages):
        try:
            return self._request(
                "/chat/completions",
                {
                    "model": self.name,
                    "messages": messages,
                    "temperature": 0.15,
                    "max_tokens": 1800,
                    "response_format": {"type": "json_object"},
                    "chat_template_kwargs": {"enable_thinking": False},
                },
            )
        except HTTPError as exc:
            with exc:
                raise ModelResponseError(
                    f"Docker konnte die Anfrage nicht verarbeiten (HTTP {exc.code}). Bitte erneut versuchen."
                ) from exc
        except OSError as exc:
            raise ModelUnavailable(
                "UNIT ist gerade nicht erreichbar. Prüfe den Docker Model Runner und versuche es erneut."
            ) from exc
        except ValueError as exc:
            raise ModelResponseError("Docker hat eine ungültige Antwort geliefert. Bitte erneut versuchen.") from exc
