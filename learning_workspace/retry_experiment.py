import httpx

count = 0


def handler(request):
    global count
    count += 1

    #if count == 1:
       # print("第一次请求，返回503")
       # return httpx.Response(status_code=503)
   # print(f"第{count}次请求，返回200")
    return httpx.Response(status_code=200, json={"status": "0", "geocodes": []})


url = "https://example.test/geocode"
transport = httpx.MockTransport(handler)
with httpx.Client(transport=transport) as client:
    response = client.get(url)
    if response.status_code == 503:
        response = client.get(url)

query_ok = response.status_code == 200 and response.json()["status"] == "1"
print("查询成功", query_ok)
print("请求次数", count)
