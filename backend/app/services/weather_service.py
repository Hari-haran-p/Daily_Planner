import httpx
from datetime import date, timedelta
from app.config import get_settings

settings = get_settings()


def get_holidays(year: int, country: str = None) -> list[dict]:
    country = country or settings.country_code
    try:
        import holidays as hol
        h = hol.country_holidays(country, years=year)
        return [{"date": str(d), "name": name} for d, name in sorted(h.items())]
    except Exception:
        return []


def detect_disruptions(forecast: dict) -> list[dict]:
    disruptions = []
    daily = forecast.get("daily", {})
    dates = daily.get("time", [])
    rain_probs = daily.get("precipitation_probability_max", [])
    codes = daily.get("weathercode", [])

    for i, d in enumerate(dates):
        rain = rain_probs[i] if i < len(rain_probs) else 0
        code = codes[i] if i < len(codes) else 0
        if rain and rain > 60:
            disruptions.append({"date": d, "type": "heavy_rain", "severity": "high", "rain_probability": rain})
        elif rain and rain > 40:
            disruptions.append({"date": d, "type": "moderate_rain", "severity": "medium", "rain_probability": rain})

    return disruptions
