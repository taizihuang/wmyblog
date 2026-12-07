import hashlib
import re
import datetime
import pandas as pd

def comment2md(comment):
    return hashlib.md5((comment.replace("\r\n","").replace('\n','').replace('<br>','')).encode()).hexdigest()

def page2article(doc, art_id):

    if doc.find(class_="REPLY_LI"):
        doc.find(class_="REPLY_LI").decompose()

    # title
    title = doc.find(class_="article_topic").text

    # date
    if doc.find(class_="DATE"):
        art_date = doc.find(class_="DATE").text
        art_date = art_date.replace('发表日期 : ','').replace('-','/')
        doc.find(class_="DATE").decompose()
    else:
        art_date = doc.find(class_="article_datatime").text
    art_date = pd.to_datetime(art_date, format="%Y/%m/%d %H:%M")

    # post
    post = doc.find(id="article_show_content")

    # convert link
    for i in post.findAll('a',{'href': re.compile("MengyuanWang")}):
        t = i.attrs['href'].split('/')
        i.attrs['href'] = t[-1]+'.html'
    for i in post.findAll('a',{'href': re.compile("wmyblog")}):
        t = i.attrs['href'].split('/')
        i.attrs['href'] = t[-1]

    df_article = pd.DataFrame(data={'id': art_id, 
                                    'title': title,
                                    'art_date': art_date,
                                    'post':str(post)
                                    }, index=[0])

    return [df_article]

def rep2dict(rep, art_id):

    comment = rep(class_='rp5')[0].text.replace('\xa0','')
    nickname = rep(class_='rp2')[0].text#.split('\n')[1]
    comment_date = rep(class_='rp4')[0].text

    reply = ''
    if rep(class_='rp'):
        first_reply_date = rep(class_='prt')[-1].text.replace('王孟源 於 ','').replace('回覆','')
        for p in rep(class_='prt'):
            p.decompose()
        for irp in rep.findAll(class_='rp'):
            reply = reply + irp.text.replace("\r\n","<br>")
        reply.replace("\n\n","\n").replace("\n","<br>")
    else:
        first_reply_date = ''
    return {"comment": comment,
            "reply": reply,
            "nickname": nickname,
            "comment_date": comment_date,
            "first_reply_date": first_reply_date,
            "latest_reply_date": first_reply_date,
            "id": art_id,
            "md5": comment2md(comment),
            "deleted": False
            }

def page2comment(doc, art_id):

    if doc.find(id="response_head"):
        reply_list = []
        for rep in doc.findAll(id=re.compile(r"rep\d+")):
            reply_list.append(rep2dict(rep, art_id))
        df_comment = pd.DataFrame(data=reply_list)
    else:
        data_dict = {"comment": "",
                    "reply": "",
                    "nickname": "",
                    "comment_date": "",
                    "first_reply_date": "",
                    "latest_reply_date": "",
                    "id": art_id,
                    "md5": "",
                    "deleted": False
        }
        df_comment = pd.DataFrame(data=data_dict, index=[0])

    l = ['comment_date', 'first_reply_date', 'latest_reply_date']
    df_comment[l] = df_comment[l].apply(pd.to_datetime,format="%Y/%m/%d %H:%M")
    
    return [df_comment]

def guestbook2comment(doc):

    if doc.find("dt"):
        reply_list = []
        for rep in doc.find_all("dt"):
            reply_list.append(rep2dict(rep, "guestbook"))
        df_comment = pd.DataFrame(data=reply_list)
    else:
        data_dict = {"comment": "",
                    "reply": "",
                    "nickname": "",
                    "comment_date": "",
                    "first_reply_date": "",
                    "latest_reply_date": "",
                    "id": "guestbook",
                    "md5": "",
                    "deleted": False
        }
        df_comment = pd.DataFrame(data=data_dict, index=[0])

    l = ['comment_date', 'first_reply_date', 'latest_reply_date']
    df_comment["comment_date"] = df_comment["comment_date"].apply(pd.to_datetime, format="%Y/%m/%d %H:%M")
    df_comment["first_reply_date"] = df_comment["first_reply_date"].apply(pd.to_datetime, format="%Y/%m/%d %H:%M ")
    df_comment["latest_reply_date"] = df_comment["first_reply_date"]
    
    return [df_comment]

def format_guancha_date(date_str):
    if "小时" in date_str:
        hour_digit = int(date_str.split("小时")[0])
        true_date = datetime.datetime.now() + datetime.timedelta(hours=-hour_digit)
        true_date = true_date.strftime("%Y-%m-%d %H:%M")
    elif "昨天" in date_str:
        true_date = datetime.date.today() + datetime.timedelta(days=-1)
        true_date = true_date.strftime("%Y-%m-%d")
        true_date = date_str.replace("昨天", true_date)
    elif "分钟" in date_str:
        minute_digit = int(date_str.split("分钟")[0])
        true_date = datetime.datetime.now() + datetime.timedelta(minutes=-minute_digit)
        true_date = true_date.strftime("%Y-%m-%d %H:%M")
    elif len(date_str) == 11:
        true_date = "2026-" + date_str
    else:
        true_date = date_str
    return true_date

def guancha2comment(comment_dict):
    comments = comment_dict["data"]["comments"]
    reply_list = []
    for comment in comments:
        reply_str = comment["content"]
        first_reply_date = format_guancha_date(comment["created_at"])
        art_id = "guancha"
        art_url = comment["post_url"] 
        if comment["title"] == "":
            title = "此文章已被删除"
        else:
            title = f"<a href={art_url}>{comment["title"]}</a>"
        md5 = first_reply_date.replace(" ", "")
        if "parent_comment" in comment.keys():
            parent_comment = comment["parent_comment"]
            comment_str = parent_comment["content"]
            nickname = title + " | " + parent_comment["user_nick"]
            comment_date = format_guancha_date(parent_comment["created_at"])
        else:
            comment_str = "留言"
            nickname = title + " | " + "留言"
            comment_date = first_reply_date
        data_dict = {"comment": comment_str,
            "reply": reply_str,
            "nickname": nickname,
            "comment_date": comment_date,
            "first_reply_date": first_reply_date,
            "latest_reply_date": first_reply_date,
            "id": art_id,
            "url": art_url,
            "md5": md5,
            "deleted": False
            }
        reply_list.append(data_dict)

    df_comment = pd.DataFrame(data=reply_list)
    df_comment["comment_date"] = pd.to_datetime(df_comment["comment_date"]) #.apply(pd.to_datetime, format="%Y-%m-%d %H:%M")
    df_comment["first_reply_date"] = pd.to_datetime(df_comment["first_reply_date"]) #.apply(pd.to_datetime, format="%Y-%m-%d %H:%M ")
    df_comment["latest_reply_date"] = df_comment["first_reply_date"]
    
    return [df_comment]