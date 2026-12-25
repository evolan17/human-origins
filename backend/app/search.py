def search_terms(s):
    s = s.translate(
        str.maketrans(
            "膠燒書風靜蘇軾畢錄後趙樓陽遊禪憂記學淵國夢筆談",
            "胶烧书风静苏轼毕录后赵楼阳游禅忧记学渊国梦笔谈",
        )
    )
    terms = {
        "淋雨": "遇雨",
        "下雨": "遇雨",
        "雨具": "遇雨",
        "最后一句": "作结",
        "结尾": "作结",
        "末尾": "作结",
        "婚礼": "成婚",
        "出嫁": "成婚",
        "嫁人": "成婚",
        "校对": "校勘",
        "排字": "排版",
        "泥字": "胶泥",
        "制字": "刻字",
        "拆字": "拆版",
        "小时候": "童年",
    }
    return [s, *(v for k, v in terms.items() if k in s)]


def expand(s):
    return " ".join(search_terms(s))
