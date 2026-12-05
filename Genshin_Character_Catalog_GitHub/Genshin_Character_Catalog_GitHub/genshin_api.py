"""Small HTTP client for the public genshin.dev static-data API.

Only standard-library modules are used so the project needs no extra
runtime dependencies.
"""

import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class GenshinAPIError(Exception):
    """Raised when the remote API cannot provide valid data."""


class GenshinAPI:
    BASE_URL = "https://genshin.jmp.blue"

    def __init__(self, base_url=None, timeout=10):
        self.base_url = (base_url or self.BASE_URL).rstrip("/")
        self.timeout = timeout

    def _get_json(self, path):
        url = f"{self.base_url}/{path.lstrip('/')}"
        request = Request(url, headers={"User-Agent": "Python-OOP-Course-Project/1.0"})

        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = response.read().decode("utf-8")
            return json.loads(payload)
        except HTTPError as error:
            raise GenshinAPIError(f"API returned HTTP {error.code} for {path}") from error
        except (URLError, TimeoutError, OSError) as error:
            raise GenshinAPIError(f"Could not connect to Genshin API: {error}") from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise GenshinAPIError("API returned invalid JSON data") from error

    def get_character_ids(self):
        """Return character slugs, e.g. ['albedo', 'amber']."""
        data = self._get_json("characters")
        if not isinstance(data, list) or not all(isinstance(value, str) for value in data):
            raise GenshinAPIError("Unexpected character list format")
        return data

    def get_character(self, slug):
        """Return full data for one character slug."""
        if not isinstance(slug, str) or not slug.strip():
            raise ValueError("Character slug cannot be empty")
        safe_slug = quote(slug.strip().lower(), safe="-")
        data = self._get_json(f"characters/{safe_slug}?lang=en")
        if not isinstance(data, dict) or not data.get("name"):
            raise GenshinAPIError("Unexpected character data format")
        return data


    def get_weapon_ids(self):
        """Return weapon slugs from the public API."""
        data = self._get_json("weapons")
        if not isinstance(data, list) or not all(isinstance(value, str) for value in data):
            raise GenshinAPIError("Unexpected weapon list format")
        return data

    def get_weapon(self, slug):
        """Return full data for one weapon slug."""
        if not isinstance(slug, str) or not slug.strip():
            raise ValueError("Weapon slug cannot be empty")
        safe_slug = quote(slug.strip().lower(), safe="-")
        data = self._get_json(f"weapons/{safe_slug}?lang=en")
        if not isinstance(data, dict) or not data.get("name"):
            raise GenshinAPIError("Unexpected weapon data format")
        return data
