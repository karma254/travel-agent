from datetime import date

from pydantic import BaseModel


class WeatherRequest(BaseModel):
    target_date: date