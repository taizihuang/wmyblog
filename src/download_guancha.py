import datetime
import json
import pandas as pd
from downloader import Downloader
from extractor import guancha2comment

headers = {
            "pragma": "no-cache",
            "cache-control": "no-cache",
            "sec-ch-ua": "\"Chromium\";v=\"142\", \"Microsoft Edge\";v=\"142\", \"Not_A Brand\";v=\"99\"",
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": "\"Windows\"",
            "dnt": "1",
            "upgrade-insecure-requests": "1",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0",
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "sec-fetch-site": "same-origin",
            "sec-fetch-mode": "navigate",
            "sec-fetch-user": "?1",
            "sec-fetch-dest": "document",
            "referer": "https://blog.udn.com/MengyuanWang/article",
            "accept-encoding": "gzip, deflate, br, zstd",
            "accept-language": "en-US,en;q=0.9,zh-CN;q=0.8,zh-TW;q=0.7,zh;q=0.6,en-CA;q=0.5",
            "priority": "u=0, i"
}
data_dir = "../data"
guancha_file = f"{data_dir}/guancha.pkl"
guan_file = f"{data_dir}/guan.pkl"

today = datetime.date.today().strftime("%Y%m%d")
url_list = [f"https://user.guancha.cn/user/get-user-comments-v3?page_no={idx}&uid=220525&isSelf=0" for idx in range(1, 5)]

Downloader(url_list, headers=headers, tSleep=1, nCache=5, outFilename=guancha_file).run(njob=1)

df = pd.read_pickle(guancha_file)
df_list = []
for response in df["response"]:
    df_list += guancha2comment(json.loads(response))

df_guan_new = pd.concat(df_list).sort_values("first_reply_date", ascending=False).reset_index(drop=True)

df_guan = pd.read_pickle(guan_file)
df_guan = pd.concat([df_guan_new, df_guan]).drop_duplicates("first_reply_date", keep="last").reset_index(drop=True)
df_guan.to_pickle(guan_file)