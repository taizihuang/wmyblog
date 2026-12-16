# 王孟源博客镜像

直接访问：https://wmyblog.site

网页搜索：https://wmyblog.site/search/

《文集》和《访谈》：https://book.wmyblog.site

模板来自：https://wmyblog.github.io

## 网站托管

`.github/workflows/main.yml` 使用 GitHub Actions 部署仓库中已生成的静态网站。推送到 `main` 后会自动发布；也可以在 Actions 页面手动运行 `Deploy GitHub Pages`。该工作流只托管静态页面，不会下载数据或向仓库提交更改。

首次使用时，在仓库 **Settings → Pages → Build and deployment** 中将 **Source** 设为 **GitHub Actions**。

## 环境

需要 Python 3.10 或更高版本。

```bash
pip install -r requirements.txt
```

## 更新网站

原来的入口保持不变，默认会更新 UDN 评论、文章页面，然后重新生成博客页面：

```bash
python main.py
```

常用命令：

```bash
# 只根据本地数据重新生成全部页面（文章、索引、留言、访谈、播客 RSS）
python main.py render

# 分别下载各类数据
python main.py fetch-comments
python main.py fetch-articles
python main.py fetch-guancha
python main.py fetch-guestbook

# 下载最新 10 篇访谈；--all 下载全部
python main.py fetch-transcripts
python main.py fetch-transcripts --all

# 更新所有数据源（访谈默认取最新 10 篇）并重新生成全部页面
python main.py all

# 启动本地服务，在页面中编辑标签并写回 data/tag.pkl
python main.py serve
```

查看所有参数：

```bash
python main.py --help
python main.py fetch-comments --help
```

`--root` 可以指定数据仓库根目录（默认是当前代码所在的仓库），`--proxy` 可以为下载请求设置代理，`--verbose` 会输出调试日志。

也可以使用模块入口：

```bash
python -m wmyblog render
```

## 本地编辑标签

标签表保存在 `data/tag.pkl`。本地服务启动后，打开 `http://127.0.0.1:8000`，在页面的标签输入框中按回车即可把标签写回本地表：

```bash
python main.py serve
```

该命令同时托管站点目录（`index.html`、`html/`、`search/`、`podcast/`）并提供标签 API，可以替代原来的 `python -m http.server 8000`；两者同时使用会占用同一端口。

不通过本地服务访问时，标签输入框无法保存修改。修改标签后运行 `python main.py render` 重新生成页面。默认不再从远端同步标签表。标签表包含 `created_date`：旧标签在迁移时写入同一个时间戳，之后提交的标签使用当前时间。

文章页、访谈页和搜索结果的标签默认显示为可点击的胶囊，点击会跳到搜索页并选中该标签；在对应页面地址后加上 `?edit=True`（地址已有查询参数时改用 `&edit=True`）会切换为可编辑的标签输入框。

## 目录结构

```text
wmyblog/
  config.py          路径、远端地址、请求头
  http.py            同步请求与可续传的异步下载器
  extractors.py      UDN / 观网 / 访谈数据解析
  comments.py        评论合并、标签关联与页面格式化
  article_merger.py  合并 CT 旧页面与 UDN 正文、拆分“后注”
  udn.py             UDN 评论与文章下载
  guancha.py         观网留言下载
  guestbook.py       访客簿下载
  tags.py            本地标签表读写
  server.py          本地站点与标签编辑服务
  transcripts.py     访谈下载与页面生成
  podcast.py         播客 RSS 生成
  site.py            博客页面、搜索数据和 RSS 生成
  cli.py             统一命令行入口
  templates/         Mako 模板
```

数据保存在 `data/`，生成的静态站点位于 `html/`、`search/`、`podcast/`、`index.html` 和 `rss.xml`。

## 测试

```bash
python -m unittest discover -s tests -v
```
