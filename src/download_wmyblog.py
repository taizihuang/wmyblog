import requests
import time
import os
import glob
import pandas as pd
from bs4 import BeautifulSoup
from extractor import page2article, page2comment 

proxy_url = ""
proxies = {
    "http": proxy_url,
    "https": proxy_url
}

headers = {
            "pragma": "no-cache",
            "cache-control": "no-cache",
            "sec-ch-ua": "\"Chromium\";v=\"152\", \"Microsoft Edge\";v=\"152\", \"Not_A Brand\";v=\"24\"",
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": "\"Windows\"",
            "dnt": "1",
            "upgrade-insecure-requests": "1",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36 Edg/152.0.0.0",
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "sec-fetch-site": "same-origin",
            "sec-fetch-mode": "navigate",
            "sec-fetch-user": "?1",
            "sec-fetch-dest": "document",
            "referer": "https://blog.udn.com/MengyuanWang/article",
            "accept-encoding": "gzip, deflate, br, zstd",
            "accept-language": "en-US,en;q=0.9,zh-CN;q=0.8,zh-TW;q=0.7,zh;q=0.6,en-CA;q=0.5",
            "cookie": "_td=9505f9ed-d13b-4495-b48e-0b09e6caa60a",
            "priority": "u=0, i"
}

class ApiRequestError(RuntimeError):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(f"[{status_code}] {message}")
        status_code = status_code

def get_article_list():
    # id_list = []

    # # 新文章或者新后注都会置顶
    # url = "https://blog.udn.com/MengyuanWang/article"
    # response = requests.get(url, headers=headers, proxies=proxies)
    # status_code = response.status_code
    # if status_code == 200:
    #     doc = BeautifulSoup(response.content, features="lxml")
    #     for d in doc.findAll(class_='article_topic'):
    #         id_list.append(d('a')[0]['href'].split('/')[-1])
    #     id_list = id_list[:15]
    # else:
    #     logger.error(f"status {status_code} from {url}")
    # time.sleep(1)
    pass

def get_comment_list(data_dir="../data", date_after="20260901"):

    comment_file = f"{data_dir}/comment.pkl"
    df_comment = pd.read_pickle(comment_file)

    id_list = []
    # 最近有新评论的六篇文章
    url = f'https://blog.udn.com/blog/inc_2011/psn_article_ajax.jsp?uid=MengyuanWang&f_FUN_CODE=new_rep'
    response = requests.get(url, headers=headers, proxies=proxies)
    if response.status_code != 200:
        raise ApiRequestError(response.status_code, "最新评论的列表")
    else:
        pass

    doc = BeautifulSoup(response.content, features="lxml")
    id_list = [d('a')[0]['href'].split('/')[-1] for d in doc.findAll('dt')]

    # 评论时间更老但未回复的文章 
    df_comment_noreply = df_comment.loc[(df_comment["reply"] == "")
                                        & (df_comment["deleted"] == False)
                                        & (df_comment["comment_date"] > date_after)]
    id_list_noreply = list(df_comment_noreply["id"].iloc[:].drop_duplicates())
    print(f"获取到 {len(id_list)} 个 noreply_id")

    id_list += id_list_noreply
    id_list = list(set(id_list))

    print(f"获取到 {len(id_list)} 个 comment_id")

    return id_list

def fetch_comment(art_id):
    url = f'https://blog.udn.com/blog/article/article_reply_ajax.jsp?uid=MengyuanWang&f_ART_ID={art_id}&pno=0'
    print(f"获取 https://blog.udn.com/MengyuanWang/{art_id} 的评论")
    response = requests.get(url, headers=headers, proxies=proxies)
    if response.status_code != 200:
        raise ApiRequestError(response.status_code, response.text[:200])
    else:
        return response

def download_comment(data_dir="../data"):
    id_list = get_comment_list(data_dir)
    comment_list = []
    for art_id in id_list:
        response = fetch_comment(art_id)
        doc = BeautifulSoup(response.content, features="lxml")
        comment_list += page2comment(doc, art_id)
        time.sleep(1)

    # 更新评论
    comment_file = f"{data_dir}/comment.pkl"
    df_comment = pd.read_pickle(comment_file)
    df_comment_new = pd.concat(comment_list, ignore_index=True)
    df_comment_new = df_comment_new.loc[df_comment_new["comment_date"] > "20180101"]
    for art_id in id_list:
        d1 = df_comment_new.loc[df_comment_new["id"] == art_id]
        d2 = df_comment.loc[(df_comment["id"] == art_id) & (df_comment["comment_date"] > "20180101")]
        if d1.empty:
            if not d2.empty:
                df_comment.loc[df_comment["id"] == art_id, "deleted"] = True
            else:
                pass
        else:
            min_comment_date = d1["comment_date"].min()
            for idx in d2.index[::-1]:
                comment_date = d2.loc[idx, "comment_date"]
                md5 = d2.loc[idx, "md5"]
                if comment_date < min_comment_date:
                    break
                else:
                    if md5 not in d1["md5"].values:
                        df_comment.loc[idx, "deleted"] = True
    df_comment = pd.concat([df_comment, df_comment_new], ignore_index=True)
    agg_dict = {"comment": "last",
                "reply": "last",
                "nickname": "first",
                "first_reply_date": "min",
                "latest_reply_date": "max", 
                "deleted": "first"}
    df_comment = df_comment.groupby(["md5", "comment_date", "id"]).aggregate(agg_dict).reset_index()
    df_comment = df_comment.sort_values(by=["comment_date", "nickname", "comment"]).reset_index(drop=True)
    df_comment.to_pickle(comment_file)
    print("评论下载完毕")

def download_page(data_dir="../data", page_dir="../page", html_dir="../html"):
    article_file = f"{data_dir}/article.pkl"
    df_article = pd.read_pickle(article_file)

    article_list = [df_article]

    for html in glob.glob(f"{page_dir}/*.html"):
        art_id = html.split("/")[-1].split(".")[0]
        if art_id not in df_article["id"].to_list():
            raise RuntimeError(f"wrong art_id {art_id}")
        with open(html, "r") as f:
            content = f.read()
        doc = BeautifulSoup(content, features="lxml")

        # 下载图片，修改图片src为本地地址
        for img in doc.find(id="article_show_content").findAll('img'):
            if img.has_attr('src'):
                src = img.attrs['src'].replace('\r','').replace('\n','')
                imgID = src.split('/')[-1]
                img_file = f"{html_dir}/img/{imgID}"
                img_src = f"./img/{imgID}"
                if not os.path.exists(img_file):
                    img_content = requests.get(src, proxies=proxies).content
                    with open(img_file, "wb") as f:
                        f.write(img_content)
                img.attrs['src'] = img_src 
        article_list += page2article(doc, art_id)
        
    # 更新文章
    df_article = pd.concat(article_list, ignore_index=True)
    df_article = df_article.drop_duplicates(subset="id", keep="last")
    df_article = df_article.sort_values("id").reset_index(drop=True)

    df_article.to_pickle(article_file)
    print("文章下载完毕")

if __name__ == "__main__":
    data_dir = "../data"
    page_dir = "../page"
    html_dir = "../html"
    download_comment(data_dir)
    download_page(data_dir, page_dir, html_dir)
