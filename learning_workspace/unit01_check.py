from dataclasses import dataclass
@dataclass
class Request:
    city: str
    days:int

def describe(request):
    if request.days<1:
        raise ValueError("days 必须是正数")

    labels=[]

    for day in range(1,request.days+1):
        labels.append(f"第{day}天")

    return{"city":request.city, "days":request.days, "labels":labels}

def main():

  request = Request(city="北京",days=3)
  result = describe(request)
  print(result)

  try:
    result1 = Request(city="北京",days=1)
    describe(result1)
  except ValueError as error:
    print("输入错误",error)

  print("程序结束")

if __name__ == "__main__":
    main()
