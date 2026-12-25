"""Bilingual concept + token vectors. Store TF in PostgreSQL, compute IDF over visible rows only."""

import math
import re
from collections import Counter

from sqlalchemy import select

from .db import Claim, Document, Edition, Evidence, Passage, Person, Vector, Version
from .search import expand

GROUPS = [
    "风雨 雨天 雨水 暴雨 遇雨 淋湿 下雨 阴雨 rain storm weather",
    "胶泥 活版 活字 排版 印刷 排印 字模 printing typography typesetting",
    "校勘 校对 修订 整理书籍 proofreading editing",
    "成婚 出嫁 结婚 婚姻 婚事 marriage married wedding",
    "忧乐 寒士 天下之忧 民生 百姓 苍生 贫寒 贫苦 贫困 poor poverty welfare",
    "同僚 共事 同事 colleague colleagues",
    "分歧 政见 争论 不合 争执 disagree disagreement debate",
    "兄长 哥哥 手足 兄弟 brother sibling family",
    "自然选择 生存斗争 进化 物竞天择 适者生存 演化 selection evolution species",
    "平等 平权 生而平等 equality equal rights",
    "牺牲 纪念 悼念 阵亡 sacrifice memorial remembrance",
    "入洞 洞穴 探洞 山洞 cave caves exploration",
    "洞庭 巴陵 岳阳楼 湖水 湖泊 lake",
    "石碑 碑文 石刻 inscription tablet",
    "茅屋 茅草 房屋 草堂 cottage roof shelter",
]


def vector(text):
    text = expand(text.casefold())
    weights = Counter()
    tokens = re.findall(r"[一-鿿]+|[a-z]{2,}|[0-9]+", text)
    for word in tokens:
        if word.isascii():
            weights[word] += 1
        else:
            weights.update(word[i : i + 2] for i in range(len(word) - 1))
    for group in GROUPS:
        names = group.split()
        if any(w in (tokens if w.isascii() else text) for w in names):
            weights["#" + names[0]] = 5
    return {k: min(5, v) for k, v in weights.items()}


def index_claims(db):
    # No drafts. Publishing creates new claim ids; rebuilding a clean DB is idempotent.
    db.flush()
    rows = db.execute(
        select(Claim, Version)
        .join(Version, Version.id == Claim.version_id)
        .where(
            Version.state == "published",
            Claim.status == "verified",
            ~select(Vector).where(Vector.claim_id == Claim.id).exists(),
        )
    )
    for claim, version in rows:
        fields = [version.name, *version.aliases, claim.body, *claim.keywords]
        db.add(Vector(claim_id=claim.id, weights=vector(" ".join(fields))))


def matches(db, q, version_id=None):
    query = vector(q)
    if not query:
        return {}
    statement = (
        select(Claim.id, Vector.weights)
        .select_from(Vector)
        .join(Claim)
        .join(Version)
        .join(Person)
        .where(
            ~Person.archived,
            Claim.status == "verified",
            Version.state == "published" if version_id is None else Version.id == version_id,
            select(Evidence)
            .join(Passage)
            .join(Edition)
            .join(Document)
            .where(
                Evidence.claim_id == Claim.id,
                Evidence.relation == "supports",
                Edition.allowed,
                ~Document.withdrawn,
            )
            .exists(),
        )
    )
    rows = db.execute(statement).all()
    df = Counter(k for _, v in rows for k in v)
    scale = {k: 1 + math.log((len(rows) + 1) / (n + 1)) for k, n in df.items()}

    def norm(vec):
        return math.sqrt(sum((v * scale.get(k, 0)) ** 2 for k, v in vec.items())) or 1

    scores = {}
    length = norm(query)
    for cid, vec in rows:
        dot = sum(vec[k] * query[k] * scale[k] ** 2 for k in query.keys() & vec.keys())
        score = dot / (length * norm(vec))
        if score >= 0.09:
            scores[cid] = round(score, 5)
    return scores
