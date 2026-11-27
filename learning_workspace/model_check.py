from datetime import date
from learning_workspace.models import WeatherRequest

def echo_date(value: date) -> date:
    return value


raw_date = "2030-01-01"
result = echo_date(raw_date)
print(result, type(result).__name__)

request = WeatherRequest.model_validate({"target_date": raw_date})
print("字段校验通过", request.target_date, type(request.target_date).__name__)

weather_by_date = {date(2030, 1, 1): "晴（模拟）"}

weather = weather_by_date.get(request.target_date)
if weather is None:
    print("业务校验失败：当天没有天气数据")
else:
    print("业务校验通过", weather)