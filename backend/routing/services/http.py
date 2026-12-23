import requests

USER_AGENT = "weather-aware-truck-routing/1.0"


class ServiceError(Exception):
    """A map, route or weather service failed. The message is safe to show to the driver."""


def get_json(url: str, params: dict, service: str, timeout: float = 25):
    try:
        response = requests.get(url, params=params, timeout=timeout, headers={"User-Agent": USER_AGENT})
        body = response.json()
    except (requests.RequestException, ValueError) as error:
        raise ServiceError(f"The {service} service is not answering. Try again in a minute.") from error
    if response.status_code == 429:
        raise ServiceError(f"The free {service} service is at its limit. Try again in a minute.")
    return response.status_code, body
