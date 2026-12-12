import sys
sys.path.append("src")

from wmyblog import Wmyblog
from download_wmyblog import download_comment, download_page

data_dir = "./data"
page_dir = "./page"
html_dir = "./html"
template_dir = "./src/templates"
search_dir = "./search"

#download_comment(data_dir)
#download_page(data_dir, page_dir, html_dir)

wmyblog = Wmyblog(data_dir, html_dir, template_dir, search_dir) 
wmyblog.download_tag()
wmyblog.gen_article_pages()
wmyblog.gen_index_page()
wmyblog.gen_guancha_page()
