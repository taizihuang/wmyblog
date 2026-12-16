var t2s;
var s2t;

var cat_dict = {
    "正文": 1,
    "后注": 1,
    "访谈": 1,
    "问答": 1,
    "仅回复": 0,
};

var tag_cat_dict = {
    "region": ["中国", "中国台湾", "中国香港", "美国", "俄罗斯", "乌克兰", "欧洲", "法国", "英国", "德国", "日本", "其他地区"],
    "stem": ["分析方法", "逻辑", "学术管理", "基础科研", "量子技术", "核聚变", "高能物理", "应用技术","AI技术", "工业", "能源", "气候", "生物", "医学", "其他理工"],
    "social": ["政治", "战略", "管理", "宣传", "经济", "金融", "外交", "历史", "教育", "宗教", "哲学", "艺术", "文化", "其他社科"],
    "military": ["军事战略", "军事装备", "军事战术", "其他军事"],
    "special": ["问答1000", "人生态度", "prognosis", "prescription", "博客建设", "其他", "empty"],
}
var tag_dict = {};
var count_dict = {};
var start_date = $("#startDate").val();
var end_date = $("#endDate").val();
var is_online = true;
var cdn_url = "https://cdn.jsdmirror.com/gh/taizihuang/wmyblog@main/search"; 
var search_dir = cdn_url;
var search_request_id = 0;
var tag_group_titles = {
    "region": "地区",
    "stem": "理工",
    "social": "社科",
    "military": "军事",
    "special": "专题",
};


function updateDate() {
    start_date = $("#startDate").val();
    end_date = $("#endDate").val();
}

function escapeHtml(value) {
    return String(value === null || value === undefined ? "" : value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function applyChipState(label, state) {
    if (!label) return;
    label.classList.remove("is-active", "is-excluded");
    if (state > 0) {
        label.classList.add("is-active");
    } else if (state < 0) {
        label.classList.add("is-excluded");
    }
}

function formatTagControl(tag, md5) {
    var rawTag = tag === null || tag === undefined ? "" : String(tag);
    var rawMd5 = md5 === null || md5 === undefined ? "" : String(md5);
    var parts = rawTag.split("/")
        .map(function (part) { return part.trim(); })
        .filter(function (part) { return part !== "" && part !== "empty"; });
    var pills;
    if (parts.length) {
        pills = parts.map(function (part) {
            return '<a class="tag-pill" href="../search/?include=' +
                encodeURIComponent(part) + '">' + escapeHtml(part) + '</a>';
        }).join("");
    } else {
        pills = '<span class="tag-pill tag-pill-empty">未分类</span>';
    }
    return '<span class="tag with-pills" data-md5="' + escapeHtml(rawMd5) +
        '" data-tag="' + escapeHtml(rawTag) + '">' +
        '<span class="tag-pills">' + pills + '</span>' +
        '<input type="search" class="tag-edit-input" value="' +
        escapeHtml(rawTag) + '" data-md5="' + escapeHtml(rawMd5) +
        '" onkeydown="enter(event,$(this))"></span>';
}

function resultAnchor(item, type) {
    if (type === "访谈章节") {
        // Chapter results are anchored by their title, which is the rendered
        // h2 id. The transcript-level record keeps its own chapter anchor.
        if (item.anchor && item.anchor !== item.title) {
            return item.anchor;
        }
        return item.title || item.anchor || item.md5 || "";
    }
    if (Object.prototype.hasOwnProperty.call(item, "anchor")) {
        return item.anchor || "";
    }
    return item.md5 || "";
}

function buildTag() {
    var groups = document.getElementById("search-tag-groups");
    if (!groups) return;

    var groups_str = "";
    for (var key in tag_cat_dict) {
        groups_str += '<div class="SEARCH_FILTER_ROW">';
        groups_str += '<span class="SEARCH_FILTER_TITLE">' +
            escapeHtml(tag_group_titles[key] || key) + '</span>';
        groups_str += '<div class="SEARCH_CHIPS ' + escapeHtml(key) + '">';
        for (var idx in tag_cat_dict[key]) {
            var tag = tag_cat_dict[key][idx];
            groups_str += '<label for="' + escapeHtml(tag) +
                '" id="' + escapeHtml(tag) +
                '-label" class="SEARCH_CHIP">' + escapeHtml(tag) + '</label>';
            groups_str += '<input type="checkbox" id="' + escapeHtml(tag) +
                '" onclick="switchTag(this.id)">';
            tag_dict[tag] = 0;
        }
        groups_str += "</div></div>";
    }
    groups.innerHTML = groups_str;
    formatLabel();
}

function formatLabel() {
    for (var key in cat_dict) {
        var cat_label = document.getElementById(key + '-label');
        if (cat_label === null) continue;
        cat_label.textContent = key;
        applyChipState(cat_label, cat_dict[key]);
    }
    for (var key in tag_dict) {
        var tag_label = document.getElementById(key + '-label');
        if (tag_label === null) continue;
        tag_label.textContent = key;
        applyChipState(tag_label, tag_dict[key]);
    }
}

function formatInfo() {
    var class_list = [".post_count",
                    ".annotation_count",
                    ".transcript_count",
                    ".comment_count",
                    ".POST_LI",
                    ".ANNOTATION_LI",
                    ".TRANSCRIPT_LI",
                    ".REPLY_LI"
                ]
    class_list.forEach(function(item){$(item).html("")});
}

function formatCount() {
    for (var key in count_dict) {
        var value = count_dict[key]
        var tag_label = document.getElementById(key + '-label');
        if (tag_label === null) continue;
        if (value > 0){
            tag_label.textContent = key+"["+String(value)+"]";
        }
    }
}

function switchCat(id) {
    cat_dict[id] = Math.abs(cat_dict[id]-1)
    formatLabel();
}

function switchTag(id) {
    switch (tag_dict[id]) {
        case -1:
            tag_dict[id] = 0;
            break;
        case 0:
            tag_dict[id] = 1;
            break;
        case 1:
            tag_dict[id] = -1;
            break;
    }
    // tag_dict[id] = Math.abs(tag_dict[id]-1)
    formatLabel();
}

function enter_search(e) {
    if (e.keyCode == 13) {
        search();
    }
};

function scrollToResults() {
    var results = document.getElementById("search-result");
    if (!results || typeof results.scrollIntoView !== "function") return;
    results.scrollIntoView({behavior: "smooth", block: "start"});
}

function search() {
    var request_id = ++search_request_id;
    count_dict = {};

    formatInfo();

    var requests = [];
    if (cat_dict["正文"] > 0) {
        requests.push(searchArticle());
    }
    if (cat_dict["后注"] > 0) {
        requests.push(searchAnnotation());
    }
    if (cat_dict["访谈"] > 0) {
        requests.push(searchTranscript());
    }
    if (cat_dict["问答"] > 0 | cat_dict["仅回复"] > 0) {
        requests.push(searchComment());
    }

    buildURL();
    formatLabel();
    // Show the loading state immediately, then align again once results render.
    scrollToResults();

    if (requests.length === 0) {
        return;
    }
    var pending = requests.length;
    requests.forEach(function (request) {
        request.always(function () {
            pending -= 1;
            if (pending === 0 && request_id === search_request_id) {
                scrollToResults();
            }
        });
    });
}

function tagCount(el) {
    if (el != '') {
        if (el in count_dict){
            count_dict[el] += 1;
        } else {
            count_dict[el] = 1;
        }
    }
}

function searchURL() {
    const sourceSelect = document.getElementById("source");
    var currentSource = sourceSelect.value; // 获取到的值为 "国内源" 或 "github源"
    if (currentSource == "cdn") {
        is_online = true;
        search_dir = cdn_url; 
    } else {
        is_online = false;
        search_dir = ".";
    }
}

function buildURL() {
    const urlParams = new URL(window.location.href);
    var input_str = $('#search-input').val().replace(" ", " ");
    urlParams.searchParams.set("q", input_str);

    var tag_in_list = [];
    var tag_out_list = [];
    for (var key in tag_dict) {
        switch (tag_dict[key]) {
            case -1:
                tag_out_list.push(key);
                break;
            case 1:
                tag_in_list.push(key);
        }
    }
    var include_str = tag_in_list.join(";");
    var exclude_str = tag_out_list.join(";");
    urlParams.searchParams.set("include", include_str)
    urlParams.searchParams.set("exclude", exclude_str)

    urlParams.searchParams.set("start_date", start_date)
    urlParams.searchParams.set("end_date", end_date)
    if (is_online) {
        urlParams.searchParams.set("online", "1");
    } else {
        urlParams.searchParams.set("online", "0");
    }

    var new_url = "?" + urlParams.searchParams.toString();
    new_url = new_url.replace("&include=&", "&");
    new_url = new_url.replace("&exclude=&", "&");
    new_url = new_url.replace("&start_date=2014-07-21", "");
    new_url = new_url.replace("&end_date=2027-01-01", "");
    new_url = new_url.replace("&online=1", "");
    history.pushState("", "", new_url);
}

function filterDate(item, start_date, end_date) {
    var matched = true;
    var date = item.date;
    date = date.substr(0, 10);
    date = date.replace("/", "-");

    if ((date < start_date) || (date > end_date)) {
        matched = false
    }
    return matched
}

function filterTag(item, tag_in_list, tag_out_list) {
    var matched = true;
    var index_tag = -1;
    tag_in_list.forEach(function(t,i){
        index_tag = item.tag.split('/').indexOf(t);
        if (index_tag < 0) {
            matched = false;
        }
    });
    tag_out_list.forEach(function(t,i){
        index_tag = item.tag.split('/').indexOf(t);
        if (index_tag >= 0) {
            matched = false;
        }
    });
    return matched
}

function filterKeyword(item, keywords) {
    var title = item.title.trim().toLowerCase();
    var content = item.content.trim().replace(/<[^>]+>/g, "").toLowerCase();
    var matched = true;

    keywords.forEach(function(keyword, i) {
        match_title_t = title.match(s2t(keyword));
        match_title_s = title.match(t2s(keyword));
        match_content_t = content.match(s2t(keyword));
        match_content_s = content.match(t2s(keyword));
        if (match_title_t == null 
            && match_title_s == null
            && match_content_t == null
            && match_content_s == null
        ) {
            matched = false;
        }
    });
    return matched
}

function formatKeyword(item, i, keywords, type) {
    var id = item.id;
    var title = item.title;
    var date = item.date;
    var tag = item.tag;
    var md5 = item.md5;
    var content = item.content.trim().replace(/<[^>]+>/g, "").toLowerCase();
    var anchor = resultAnchor(item, type);
    var result_url = `../html/${escapeHtml(id)}.html`;
    if (anchor) {
        result_url += `#${escapeHtml(anchor)}`;
    }
    var anchor_label = type === "后注" ? "复制后注链接" :
        (type === "访谈章节" ? "复制章节链接" : "复制正文链接");

    var content_str = "";
    var match_content = "";

    var new_keywords = [];
    for (var j = 0; j < keywords.length; j++) {
        if (keywords[j] != '') {
            new_keywords.push(t2s(keywords[j]));
            new_keywords.push(s2t(keywords[j]));
        }
    }

    var first_occur = -1;
    keywords.forEach(function(keyword, i) {
        match_content_s = content.match(t2s(keyword));
        match_content_t = content.match(s2t(keyword));
        if (match_content_s == null) {
            if (match_content_t == null) {
                index_content = 0;
            } else {
                index_content = match_content_t.index;
            }
        } else {
            index_content = match_content_s.index;
        }
        if (i == 0) {
            first_occur = index_content;
        }
    })
    if (first_occur >= 0) {
        var start = first_occur - 100;
        if (start < 0) {
            start = 0;
        }
        var len = content.length - start;
        if (len > 300) {
            len = 300;
        }
        match_content = content.substr(start, len);
        new_keywords.forEach(function(keyword) {
            var regS = new RegExp("("+keyword+")", "gi");
            match_content = match_content.replace(regS, '<b class="search-keyword">$1</b>');
        });
    }

    content_str += `<li class="SEARCH_RESULT">`;
    content_str += `<div class="TIME">${escapeHtml(date)}</div>`;
    content_str += `<a class="ANCHOR" href="${result_url}" aria-label="${anchor_label}" title="${anchor_label}">#</a>`;
    content_str += `<a href="${result_url}" target="_blank" class="title search-result-title">`;
    content_str += `${escapeHtml(title)}</a>`;
    content_str += `<div class="SEARCH_RESULT_META">`;
    content_str += `<span class="SEARCH_RESULT_KIND">${escapeHtml(type)} ${i+1}</span>`;
    content_str += `${formatTagControl(tag, md5)}</div>`;
    if (match_content) {
        content_str += `<p class="search-result">${match_content}...</p>`;
    }
    content_str += `</li>`;
    String(tag || "").split('/').forEach(tagCount);
    return content_str
}

function searchContent(type_dict) {
    var $input = $('#search-input')
    var $content_li = $(type_dict["li"])
    var $content_count = $(type_dict["count"])

    var tag_in_list = [];
    var tag_out_list = [];

    for (var key in tag_dict) {
        switch (tag_dict[key]) {
            case -1:
                tag_out_list.push(key);
                break;
            case 1:
                tag_in_list.push(key);
        }
    }

    return $.ajax({
        url: search_dir + `/${type_dict["type"]}.json`,
        method: 'GET',
        dataType: 'json',
        headers: {
            "accept": "application/json",
            // "Access-Control-Allow-Origin": "*"
        },
        beforeSend: function() {
            $content_count.html(`<div id="load"> ${type_dict["type_str"]} loading...</div>`);
        },
        complete: function() {
            $("#load").remove();
        },
        success: function(jsonResponse) {
            var jsonData = JSON.parse(JSON.stringify(jsonResponse));
            var keywords = $input.val().trim().toLowerCase().split(/[\s]+/);
            var data = jsonData[type_dict["type"]].filter(item => filterDate(item, start_date, end_date));
            data = data.filter(item => filterTag(item, tag_in_list, tag_out_list));
            data = data.filter(item => filterKeyword(item, keywords));

            var str_list = data.map((item, idx) => formatKeyword(item, idx, keywords, type_dict["type_str"]));
            var content_count = str_list.length; 
            var content_str = str_list.join("");

            $content_li.html(content_str);
            var anchor = type_dict["li"].replace(".", "").toLowerCase();
            $content_count.html(`<a href="#${anchor}">搜索到 ${content_count} 条${type_dict["type_str"]}</a>`);
            formatCount();
        }
    });
}


function searchArticle() {
    var type_dict = {
        "li": ".POST_LI",
        "count": ".post_count",
        "type": "article",
        "type_str": "正文"
    };
    return searchContent(type_dict);
}

function searchAnnotation() {
    var type_dict = {
        "li": ".ANNOTATION_LI",
        "count": ".annotation_count",
        "type": "annotation",
        "type_str": "后注"
    };
    return searchContent(type_dict);
}

function searchTranscript() {
    var type_dict = {
        "li": ".TRANSCRIPT_LI",
        "count": ".transcript_count",
        "type": "transcript",
        "type_str": "访谈章节"
    };
    return searchContent(type_dict);
}

function filterKeywordComment(item, tag_list, keywords) {
    var comment = item.comment.trim().toLowerCase();
    var reply   = item.reply.replace(/<[^>]+>/g, "").trim().toLowerCase();
    var nickname= item.nickname.toLowerCase();
    var md5     = item.md5;
    var deleted = item.deleted;
    var matched = true;

    keywords.forEach(function(keyword, i) {
        match_comment_s = comment.match(t2s(keyword));
        match_reply_s = reply.match(t2s(keyword));
        match_nickname_s = nickname.match(t2s(keyword))
        match_comment_t = comment.match(s2t(keyword));
        match_reply_t = reply.match(s2t(keyword));
        match_nickname_t = nickname.match(s2t(keyword))
        match_md5 = md5.match(keyword)
        if (cat_dict["仅回复"] == 0) {
            if (
                match_comment_t == null 
                && match_reply_t == null 
                && match_nickname_t == null 
                && match_comment_s == null 
                && match_reply_s == null 
                && match_nickname_s == null 
                && match_md5 == null
            ) {
                matched = false;
            }
        } else {
            if (
                match_reply_t == null 
                && match_reply_s == null 
            ) {
                matched = false;
            }
        }
    });

    if (reply.length == 0) {
        matched = false;
    }
    if ((tag_list.length == 0) && (keywords[0] == "") && (end_date == "2027-01-01")) {
        matched = false;
    }

    return matched
}

function formatKeywordComment(item, i, keywords) {
    var id = item.id;
    var md5 = item.md5;
    var nickname = item.nickname;
    var comment = item.comment;
    var reply = item.reply;
    var date = item.date;
    var tag = item.tag;
    var result_url = `../html/${escapeHtml(id)}.html#${escapeHtml(md5)}`;
    var reply_str = "";

    var new_keywords = [];
    for (var j = 0; j < keywords.length; j++) {
        if (keywords[j] != '') {
            new_keywords.push(t2s(keywords[j]));
            new_keywords.push(s2t(keywords[j]));
        }
    }

    new_keywords.forEach(function(keyword) {
        if (keyword != ""){
            var regS = new RegExp("("+keyword+")", "gi");
            comment = comment.replace(regS, "<b class=\"search-keyword\">$1</b>");
            reply = reply.replace(regS, "<b class=\"search-keyword\">$1</b>");
        }
    });
    comment = comment.replace('\n','<br><br>');
    reply = reply.replace("\n", '<br><br>');
    reply_str += "<div class='LI'><div class='USER'>";
    reply_str += `<a class="ANCHOR" href="${result_url}" aria-label="复制留言链接" title="复制留言链接">#</a>`;
    reply_str += `<span class='NAME'>问答 ${i+1}. `;
    reply_str += `<a href="${result_url}" target='_blank'>${escapeHtml(nickname)}</a></span>`;
    reply_str += `<div class='TIME'>${escapeHtml(date)}</div></div>`;
    reply_str += formatTagControl(tag, md5);
    reply_str += `<div class='SAY'>${comment}</div>`;
    if (reply.length) {
        reply_str += `<div class='REPLY'>${reply}</div>`;
    }
    reply_str += `</div>`;
    String(tag || "").split('/').forEach(tagCount);
    return reply_str
}

function searchComment() {
    var $input = $('#search-input')
    var $comment = $('.REPLY_LI')
    var $comment_count = $('.comment_count')

    var tag_in_list = [];
    var tag_out_list = [];

    for (var key in tag_dict) {
        switch (tag_dict[key]) {
            case -1:
                tag_out_list.push(key);
                break;
            case 1:
                tag_in_list.push(key);
        }
    }

    return $.ajax({
        url: search_dir + "/comment.json",
        method: 'GET',
        dataType: 'json',
        headers: {
            "accept": "application/json",
            // "Access-Control-Allow-Origin": "*"
        },
        beforeSend: function() {
            $comment_count.html('<div id="load"> 问答 loading...</div>');
        },
        complete: function() {
            $("#load").remove();
        },
        success: function(jsonResponse) {
            var jsonData = JSON.parse(JSON.stringify(jsonResponse));
            var keywords = $input.val().trim().toLowerCase().split(/[\s]+/);
            var commentData = jsonData.comment.filter(item => filterDate(item, start_date, end_date));
            commentData = commentData.filter(item => filterTag(item, tag_in_list, tag_out_list));
            commentData = commentData.filter(item => filterKeywordComment(item, tag_in_list, keywords));

            var reply_str_list = commentData.map((item, idx) => formatKeywordComment(item, idx, keywords));
            var comment_count = reply_str_list.length; 
            var reply_str = reply_str_list.join("");

            $comment.html(reply_str);
            $comment_count.html(`<a href="#reply_li">搜索到 ${comment_count} 条问答</a>`);
            formatCount();
        }
    });
}

window.onload = function() {
    buildTag();

    var has_param = false;

    const urlParams = new URL(window.location.href);
    if (urlParams.searchParams.has("q")) {
        var query = urlParams.searchParams.get("q");
        query = query.replace(";", " ");
        $('#search-input').val(query);
        has_param = true
    }
    if (urlParams.searchParams.has("include")) {
        var tagOn = urlParams.searchParams.get("include");
        tagOn.split(";").forEach(keyword => tag_dict[keyword] = 1);
        has_param = true
    }
    if (urlParams.searchParams.has("exclude")) {
        var tagOff = urlParams.searchParams.get("exclude");
        tagOff.split(";").forEach(keyword => tag_dict[keyword] = -1);
        has_param = true
    }
    if (urlParams.searchParams.has("start_date")) {
        var start_date = urlParams.searchParams.get("start_date");
        $("#startDate").val(start_date);
        has_param = true
    }
    if (urlParams.searchParams.has("end_date")) {
        var end_date = urlParams.searchParams.get("end_date");
        $("#endDate").val(end_date);
        has_param = true
    }
    if (urlParams.searchParams.has("online")) {
        var online = urlParams.searchParams.get("online");
        const select = document.getElementById("source");
        if (online == 0) {
            is_online = false;
            search_dir = ".";
            select.selectedIndex = 1;
        } else {
            is_online = true;
            search_dir = cdn_url; 
            select.selectedIndex = 0;
        }
    }

    updateDate();
    s2t = OpenCC.Converter({from: 'cn', to: 'tw'});
    t2s = OpenCC.Converter({from: 'tw', to: 'cn'});

    if (has_param) {
        search();
    } else {
        formatLabel();
    }
};
