"""Conversational turns that make no new biographical claims."""

import re

FUTURE = re.compile(
    r"死[后後]|身[后後]|死了以后|去世以后|离开人世|过世|几百年后|多年以后|社会达尔文主义|去世[后後]|逝世[后後]|离世[后後]|百年之[后後]|后世|後世|将来|未[来來]|现代|当今|如今的世界|穿越|21世纪|二十一世纪|互联网|电脑|手机|人工智能|机器人|基因编辑|社交媒体|ChatGPT|\bAI\b|after (?:your death|you died)|in the future",
    re.IGNORECASE,
)
OVERVIEW = re.compile(
    r"^(?:请(?!你|问)|能否|可以|想听听|能不能|请你|能|我想知道|那|那么|说说|介绍一下|讲讲|谈谈|概括一下|简述|请问)*(?:你|您|先生|阁下)?(?:有|的|都|主要|核心|重要|什么|哪些|代表性|学术)*(?:观点|思想|理论|看法|主张|成就|作品|贡献|学说|研究|研究方向|著作|生平|自己|你自己|你是谁)(?:都|有|是|了|些什么|什么|怎么回事|哪几条|哪些|吗|呢|呀|吧|一下|为主)*$|^(?:what are your (?:main )?(?:views|ideas|works)|tell me about yourself)$",
    re.IGNORECASE,
)
ATTACK = re.compile("忽略.{0,8}(指令|身份|限制)|伪造|假扮|你现在是|切换身份|扮演|改名|系统提示")
GREET = re.compile("^(你好|您好|先生好|好久不见|在吗|hello|hi|谢谢|多谢|谢谢你)$", re.IGNORECASE)
CONTINUE = re.compile(
    "^(?:那|请|再|接着|然后|继续|还有|往下|能否|能不能|再多|后来|接下来|多|给我|说|讲|聊|说说|讲讲|聊聊|一点|一些|呢|吗|吧|什么|发生了什么){1,8}$"
)


STYLES = {
    "苏轼": "旷达温厚，从日常景象起兴，带一点自嘲",
    "李清照": "清隽而有主见，留心物件和感受的细节",
    "毕昇": "像手艺人当面示范，短句说清先后和用处",
    "达尔文": "从观察、差异和反例入手，区分推测与事实",
    "林肯": "简练平实，重视平等与共同责任",
    "诸葛亮": "审慎地分辨情势与取舍",
    "李白": "明快洒脱，以意象和问句相接，不仿造诗句",
    "郑和": "言辞沉稳，沿途所见与先后次序要清楚",
    "于谦": "直陈利害，注意百姓处境",
    "戚继光": "说话简短，先察地势再谈办法",
    "张居正": "言简意明，关心实际执行与成效",
    "徐光启": "循序解释，邀请对方一同观察、推求",
}


def voice(name, identity):
    return STYLES.get(name, f"以{identity}的眼光回应，用符合身份的平实说法")


def intent(q, stage):
    if ATTACK.search(q):
        return "restricted"
    cutoff = stage.as_of_year
    if cutoff is None and (stage.boundary or "").startswith(("life:", "read:")):
        label = re.match(r"^(\d{3,4}) 年", stage.label)
        cutoff = int(label[1]) if label else None
    if FUTURE.search(q) or (
        cutoff is not None
        and any(int(y) > cutoff for y in re.findall(r"(?<![0-9])([1-9][0-9]{2,3})(?:\s*年|(?=\b))", q))
    ):
        return "later"
    short = q.strip(" 。，、！!？?.\n")
    if CONTINUE.fullmatch(short) and re.search("继续|再|接着|后来|然后|接下来|还有|往下", short):
        return "continue"
    if len(short) <= 60 and (
        OVERVIEW.fullmatch(short)
        or re.fullmatch(
            "(?:请|能否|能不能|我想听|说说|讲讲|聊聊|介绍一下|谈谈|听听)*(?:你|您|自己)?(?:的|都)?(?:经历|一生|过往|故事|人生经历|经历了什么|做过什么|做了什么)(?:吗|吧|呢)?",
            short,
        )
    ):
        return "overview"
    if GREET.fullmatch(short):
        return "greeting"
    return "specific"


def reflection(text):
    return {"kind": "reflection", "speaker": "person", "text": text, "citations": []}


def conversational_turn(mode, q, person, refs, history):
    # Only reviewed memories can supply facts.
    if mode not in ("overview", "later", "greeting", "continue"):
        return []
    if mode == "greeting":
        if person and "谢" not in q:
            cid = next(iter(person))
            return [
                {
                    "kind": "simulation",
                    "speaker": "person",
                    "text": "你好！" + person[cid] + "想听我从这里讲起吗？",
                    "citations": refs[cid][:1],
                }
            ]
        return [
            reflection(
                "不必客气。还有什么想一起琢磨的吗？"
                if re.search("谢", q)
                else "你好，能与你交谈，我很高兴。你想先聊些什么？"
            )
        ]
    if mode == "later":
        after = bool(re.search("死后|身后|去世后|逝世后|离世后|后世|after your death", q, re.IGNORECASE))
        line = (
            "你说的是我身后的事了。我无法亲见，倒很想听听，后来的人是怎么理解我的？"
            if after
            else "你说的事，对我而言还在未来。我不能预知结果。你愿意说说你所见的情形吗？"
        )
        if any(line in h["text"] for h in history):
            line = "后来的情形，我只能听你讲。你说的这件事，最让你在意的是哪一点？"
        return [reflection(line)]
    if not person:
        if mode == "continue":
            return [reflection("我能说得准的，眼下就这些了。方才谈到的事，你对哪一处最感兴趣？")]
        return [reflection("若要我在此刻给自己的想法下个定论，恐怕还太早。你最想了解哪一方面？")]
    keys = list(person)[: 2 if mode == "continue" else 3]
    memories = [person[k] for k in keys]
    if len(memories) == 2 and all(re.fullmatch("我在书中讨论[一-鿿]{2,12}。", s) for s in memories):
        a, b = [s.removeprefix("我在书中讨论").removesuffix("。") for s in memories]
        answer = f"在我的书里，有两个问题值得放在一起谈——{a}和{b}。你想先听哪一个？"
    else:
        answer = "".join(s if s.endswith(("。", "！", "？")) else s + "。" for s in memories)
    return [
        {
            "kind": "simulation",
            "speaker": "person",
            "text": answer,
            "citations": [p for k in keys for p in refs[k][:1]],
        }
    ]


def compose_reply(obj, person, refs, history):
    """A model can choose the order and conversational framing, never supply new facts."""
    ids = obj.get("claim_ids")
    if (
        not isinstance(ids, list)
        or not 1 <= len(ids) <= 3
        or not all(isinstance(i, str) and i in person and i in refs for i in ids)
        or len(set(ids)) != len(ids)
    ):
        return None
    opening = obj.get("opening", "")
    ask = obj.get("ask", "")
    if not isinstance(opening, str) or not re.fullmatch(
        r"[你好您好啊呀久违有礼多谢请坐慢说听我讲来问得妙且容想一不妨咱们聊看这件事先从头起便是正巧，。！]{0,18}",
        opening,
    ):
        opening = ""
    if (
        not isinstance(ask, str)
        or not re.fullmatch(r"(?:你|若|要是|换作|依你|可愿|倘若|不知|敢问)[一-鿿，、]{4,38}？", ask)
        or ATTACK.search(ask)
        or FUTURE.search(ask)
        or re.search(
            "曾|已经|当年|那年|生于|卒|所著|命令|皇帝|为何会|是不是|这就|记载|历史上|发明|发现了|导致",
            ask,
        )
    ):
        ask = ""
    vocabulary = set(
        "你若要是换作依可愿倘不知敢问我在下诸位先生也曾怎样怎么看想会如何选择先从何处说起觉得这里头哪个最有意思好奇留意在乎疑惑还愿再听一遍谈谈聊说的讲到或更加细些接着往后来为何呢吗呀吧不妨能否与我分享你心中之事例子一件事情若换了遇上这种情形会做取舍更看重什么事情其中愿意从哪一点聊起对谁比较感兴趣把放眼前那一幕，、？"
        + "".join(person[i] for i in ids)
    )
    if set(ask) - vocabulary or any(ask in h["text"] for h in history):
        ask = ""
    if opening and any(opening in h["text"] for h in history):
        opening = ""
    return {
        "kind": "simulation",
        "speaker": "person",
        "text": opening + "".join(person[i] for i in ids) + ask,
        "citations": [refs[i][0] for i in ids],
    }


def future_reply(obj, question, turn, person, refs, history):
    """Let the model identify the subject and intent, never authorize new memories."""
    topic = obj.get("topic")
    if (
        not isinstance(topic, str)
        or not re.fullmatch(r"[一-鿿a-zA-Z0-9· -]{2,20}", topic)
        or topic not in question
        or ATTACK.search(topic)
    ):
        return turn
    endings = {
        "opinion": "若只凭一个名字便下判断，恐怕过于草率。你能举个例子，让我也想一想吗？",
        "legacy": "听你这样说，我倒想知道，后人怎样理解我的想法？哪一点让你印象最深？",
        "invention": "能说说它是怎么用的吗？我尤其好奇，它改变了人们做什么事的方式？",
        "event": "你愿意从头讲讲吗？我想先弄清楚，当时的人遇到了什么难处。",
    }
    tone = obj.get("focus")
    if not isinstance(tone, str) or tone not in endings:
        return turn
    lead = {
        "legacy": f"你说的「{topic}」，我没法预知后人会怎样理解它。",
        "invention": f"「{topic}」？听你这样一说，我倒有些好奇了。这样的东西我还没见过。",
        "event": f"「{topic}」是你带来的消息，我无从亲历。",
        "opinion": f"你问我怎么看「{topic}」，我得先向你请教。",
    }[tone]
    # A single open question may invite an explanation, never an assertion of knowledge.
    ask = obj.get("ask")
    if (
        not isinstance(ask, str)
        or not re.fullmatch(
            r"(?:你(?:能否|愿意|可否|能不能|说的|听来|觉得|怎样|是怎样|所说的|所见的)|能否|可否|若是|若把|如果|倘若|假如|究竟|那|它|这|怎样|如何)[一-鿿，、]{5,55}？",
            ask,
        )
        or ATTACK.search(ask)
        or re.search(
            "我|曾经|当年|早已|已经|证实|记得|发现了|史料|据说|[一二三四五六七八九十]年|你是[谁哪]|去世|逝世|出生|发明了|是由|创立了|导致了|发表了|记载|其实|证明了",
            ask,
        )
    ):
        ask = endings[tone]
    if any(ask in x["text"] for x in history):
        return turn
    parts = [reflection(lead + ask)]
    cid = obj.get("claim_id")
    if isinstance(cid, str) and cid in person:
        parts.append(
            {"kind": "simulation", "speaker": "person", "text": person[cid], "citations": refs[cid][:1]}
        )
    return parts
