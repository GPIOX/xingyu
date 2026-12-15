"""Handwritten symbolic readings constrained by date, transits and sign archetypes."""

from dataclasses import dataclass
from datetime import date

from .practice import NOTES
from .relating import portraits, vignette
from .sky import (
    PERIODS,
    date_range,
    lunar_aspect,
    period_label,
    period_samples,
    sign_pos,
    sky_card,
    snapshot,
)
from .zodiac import INDEX, SIGNS


@dataclass(frozen=True)
class Theme:
    title: str
    headline: str
    action: str
    love: str
    work: str
    money: str


# Indexed relative to the selected sun sign, treated as house one (whole sign).
THEMES = (
    Theme(
        "自我表达",
        "把自己的愿望放回第一位",
        "留十分钟写下自己最想做的事，在听别人意见前先做一次选择。",
        "喜欢谁、想怎么相处，都可以从一句简单的自我表达开始。比起揣测对方的标准，先让对方认识真实的你。",
        "主动提一个可以由自己负责的小目标。把交付时间写清楚，别人才能判断何时适合加入。",
        "在添置提升形象的物品前，看看衣柜或桌面上已经有什么可用的东西。",
    ),
    Theme(
        "价值与资源",
        "弄清什么值得你投入",
        "看看最近花时间最多的一件事，它带来的满足和你的付出相称吗？",
        "两个人都能感受到的照顾才容易持续。试着聊一聊，彼此最珍惜的是一起度过的时间、实际帮忙，还是一句肯定。",
        "把别人常来请教你的问题列在一起，那可能正是你已经熟练、却低估了的能力。",
        "核对一笔重复扣款和一项闲置服务。把经常使用与只是舍不得取消的项目分开。",
    ),
    Theme(
        "沟通与学习",
        "说清楚，比说得快更重要",
        "选一条一直没回的消息，先把最需要对方知道的一句话发出去。",
        "一段对话容易因为语气产生误会。遇到拿不准的字眼，换成语音或当面问一句，让表情和停顿补上文字的空白。",
        "开会或交接前，用三句话列出背景、卡点和需要确认的事。结束时记下双方说定的下一步。",
        "遇到优惠信息，比较同一规格、相同服务期的到手总价，也把运费和退换条件算进去。",
    ),
    Theme(
        "内在安定",
        "把熟悉的角落重新整理好",
        "只收拾眼前的一小块地方，给回家后的自己留一个舒服的位置。",
        "熟悉的地方能降低开口的压力。一起做顿简单的饭，或者去常走的路上散步，聊一件最近让你感到安心的小事。",
        "在接新任务前先看看基本条件是否齐全。把缺的材料一次说明，能少几次中途停下来等消息。",
        "家用物品可以先盘点再补货，把总忘记买和习惯性囤多的两类东西分开写。",
    ),
    Theme(
        "浪漫与创造",
        "让一点玩心回到日常",
        "用手边的材料做个小作品，完成以前先别急着评价它。",
        "轻松的共同体验比精心设计的考验更能打开话题。邀喜欢的人一起逛展、交换歌单，或者尝尝没吃过的点心。",
        "卡在熟悉的方案里时，允许自己画一版大胆的草图，再从中选一个细节放进实际计划。",
        "给兴趣和娱乐定一个愿意花的上限。第一次体验的项目可以先按次付费，看看自己会不会想去第二次。",
    ),
    Theme(
        "日常秩序",
        "小的调整也能带来松动",
        "找出一件反复被打断的事，给它留一个不看消息的短时段。",
        "一方总在安排见面，另一方只负责出现，很容易累积委屈。下次把选地点或定时间交给平时较少参与的人。",
        "把最常重复的一件事写成简短步骤。下一次照着做，你会更容易发现哪里可以简化。",
        "看看便利消费里哪一笔最频繁。为最常见的场景准备一个轻松的替代选项，试几次再做比较。",
    ),
    Theme(
        "一对一关系",
        "给彼此一次完整的回应",
        "找一个与你共同做事的人，先听完对方希望怎样配合，再说自己的条件。",
        "如果关系正停在猜测里，试着发出一次具体又允许拒绝的邀请。已有伴侣的话，交换各自对下一次相处的期待。",
        "合作开始前各自用一句话说说怎样算完成。把两句话放在一起看，能及早发现彼此想要的结果是否一致。",
        "共同消费前商量好如何分摊。约定里留一个双方都能提出调整的机会，比结账时临时决定更自在。",
    ),
    Theme(
        "信任与边界",
        "给难以开口的话一个入口",
        "圈出一件让你心里没底的事，区分已经知道的事实和还在猜的部分。",
        "亲近也可以保留各自的空间。聊到隐私、前任或共同支出时，先问对方愿意谈到哪里，也说明自己的界限。",
        "确认共享资料和关键任务由谁保管、谁来拍板。重要的交接留一份双方都能找到的记录。",
        "整理代付、押金或待报销的票据，标上日期和约定。涉及他人时，先把双方记得的数字核对一遍。",
    ),
    Theme(
        "视野与远行",
        "给旧问题换一个观察角度",
        "找一个与你经历不同的人，听听对方是怎么处理相似问题的。",
        "各自分享一个想去的地方，聊聊为什么被那里吸引。即使暂时不出发，也能从答案里认识彼此向往的生活。",
        "翻一份不同领域的案例，把其中可借鉴的办法缩小到自己能试一次的规模。",
        "课程或远行需要把时间成本也列出来。先看清有效期、改期规则和真正能参加的日期。",
    ),
    Theme(
        "目标与成就",
        "让真正重要的事露出轮廓",
        "写下希望这一阶段结束时能留下的一个成果，再删掉一件与它无关的忙碌。",
        "忙的时候尤其需要把能给出的时间说清。主动留出一个不被工作打断的小时，也给彼此聊聊各自目标的机会。",
        "把最近的成果整理为可以演示的片段。挑一个了解全局的人，问问哪部分最有价值、哪里还不够清楚。",
        "为了某个长远目标添置装备前，先明确它能替你省下哪一步。若答案模糊，不妨借来体验一下。",
    ),
    Theme(
        "朋友与社群",
        "一次分享可能带来新联结",
        "联系一位很久没说话的朋友，分享一件只有你们能立刻会意的小事。",
        "在熟悉的社交圈里，试着和某个人单独聊一会儿。有伴侣时也可以让彼此参与对方喜欢的活动，保留随时离场的自由。",
        "把尚未解决的小难题讲给同伴，附上你已经试过的办法。旁观者也许会注意到你默认跳过的环节。",
        "聚会、团购和人情往来很容易凑成一笔大开销。提前看一眼近期约定，挑真正期待的参加。",
    ),
    Theme(
        "休息与整理",
        "留一点空白，答案可以晚些出现",
        "把反复浮现的念头记在纸上，暂时离开屏幕，稍后再决定要不要处理。",
        "当心里已经很满，暂停比勉强继续聊更体贴。告诉对方你需要一点安静，也说好什么时候再回来聊。",
        "先关闭一条已经没有进展的支线。把重要资料归档并写下重启条件，不必一直靠记忆维持它。",
        "把未使用的会员、自动续订和长时间没动过的购物车看一遍，留意那些平时不容易察觉的花费。",
    ),
)

PACE = {
    "day": (("上午", "午后", "夜晚"), "今天", "月亮"),
    "week": (("周初", "周中", "周末"), "这一周", "水星"),
    "month": (("上旬", "中旬", "下旬"), "这个月", "太阳"),
}

PHASE_NOTE = {
    "新月": "用一句话给新计划定个方向，先别填满后面的日程。",
    "娥眉月": "让刚刚有轮廓的想法接受一次小小的试验。",
    "上弦月": "如果两件事都很重要，先挑出那件最怕被耽搁的。",
    "盈凸月": "回头看一眼进度，调整最费力却收效最少的环节。",
    "满月": "留意最近终于说清或做完的事，给它一次认真的回顾。",
    "亏凸月": "整理一条亲身验证过的经验，分享给正好需要的人。",
    "下弦月": "给不再适合的安排做一次减法，试着放下一项负担。",
    "残月": "把不急的决定暂时搁下，给下一个开始留出时间。",
}

REFLECTIONS = (
    "有哪件事是你自己很想做，之前却总在等别人点头的？",
    "回想一笔花得最开心的钱，当时真正打动你的是什么？",
    "一段对话过后，试着写下双方已经确认的那一句话。",
    "找一个能放松下来的角落，给自己留一小段不必回应任何人的时间。",
    "重温一件小时候乐在其中、长大后很久没有做过的事。",
    "看看日程表，哪项固定安排已经可以换一种更轻松的做法？",
    "和最常配合的人各说一个最近很感激对方的瞬间。",
    "想起一次说了「好」却很勉强的经历，练习下次怎样温和地拒绝。",
    "翻开一本不熟悉领域的书，记下一个想继续追问的问题。",
    "如果只能给人看一项近期的成果，你想拿出哪一项？",
    "挑一件你觉得有意思的作品，问问朋友会留意到什么不同的细节。",
    "把惦记的事情记下来，挑出一件可以安心搁到明天的。",
)
ASPECT_READING = {
    "合相": "把精力留给最想做的一件事，别让同时出现的小事分散注意。",
    "六分相": "找一个能和你互相补位的人，试着把一句提议变成具体约定。",
    "四分相": "当感受和计划打架时，先说清楚哪一步最让自己为难。",
    "三分相": "顺手的事可以再往前多走一步，把已有的好经验用到另一个场景里。",
    "对分相": "给两种看似相反的愿望各留一点位置，试着把它们安排在不同时间。",
}
PLANET_SYMBOLS = {
    "太阳": "自我认同",
    "水星": "沟通",
    "金星": "亲近与审美",
    "火星": "行动",
    "木星": "尝试与成长",
    "土星": "责任与界限",
}


def section(icon, title, tagline, *paragraphs):
    return {"icon": icon, "title": title, "tagline": tagline, "paragraphs": paragraphs}


def horoscope(sign: str, period: str, day: date) -> dict:
    i = INDEX[sign]
    s = SIGNS[i]
    start, end = date_range(period, day)
    marks, when, lead = PACE[period]
    samples = period_samples(period, start, end)
    center = snapshot(start) if period == "day" else samples[1]

    def house(p, sky=center):
        return (sign_pos(sky, p) - i) % 12

    def transit(p):
        return f"{p}在{SIGNS[sign_pos(center, p)].name} · {THEMES[house(p)].title}"

    focus = house(lead)
    topic, notes = THEMES[focus], NOTES[focus]
    # The Moon usually stays in one sign for two or three days. Use its
    # ten-degree segment to explore a different angle on each visit.
    accent = int(center["longitude"]["月亮"] % 30 // 10)
    headline = (topic.headline, notes.middle, notes.late)[accent]
    openings = (topic.action, REFLECTIONS[focus], notes.exercise)
    opening = openings[accent]
    aspect = lunar_aspect(samples + ([center] if period == "day" else []))
    if aspect:
        day_part = (
            aspect["time"][11:]
            if period == "day"
            else f"{int(aspect['time'][5:7])}月{int(aspect['time'][8:10])}日"
        )
        body, relation = aspect["planet"], aspect["aspect"]
        general = f"{day_part}，月亮与{body}接近{relation}。可以从{body}象征的「{PLANET_SYMBOLS[body]}」入手。{ASPECT_READING[relation]}"
    else:
        general = f"以{center['phase']}为记号，留意自己在「{topic.title}」这件事上最想改变的一个细节。{openings[(accent + 1) % 3]}"
    p_love, p_work, p_money = (
        ("金星", "火星", "水星"),
        ("月亮", "水星", "金星"),
        ("金星", "太阳", "木星"),
    )[accent]
    if period == "week":
        p_love, p_work, p_money = ("金星", "火星", "木星")
    if period == "month":
        p_love, p_work, p_money = ("金星", "土星", "水星")
    love_notes = NOTES[house("金星") if accent == 1 else house("月亮")]
    romance = THEMES[house(p_love)].love
    work = THEMES[house(p_work)].work
    work_tip = (
        s.work,
        NOTES[house(p_work)].work,
        NOTES[house("月亮", samples[0])].work,
    )[accent]
    money = THEMES[house(p_money)].money
    money_tip = (
        NOTES[house(p_money)].money,
        s.money,
        NOTES[house("月亮", samples[2])].money,
    )[accent]

    # Avoid repeating guidance when several sampled planets share a house.
    rhythm = []
    used = {opening, romance, work, work_tip, money, money_tip}
    if not aspect:
        used.add(openings[(accent + 1) % 3])
    for j, (mark, sky) in enumerate(zip(marks, samples)):
        p = "月亮" if period != "day" else ("水星", "火星", "月亮")[j]
        index = house(p, sky)
        item, note = THEMES[index], NOTES[index]
        actions = (item.action, REFLECTIONS[index], note.exercise)
        choices = (
            actions[accent:]
            + actions[:accent]
            + (
                note.work,
                note.money,
                item.work,
                item.love,
                item.money,
                s.love,
                s.work,
                s.money,
            )
        )
        action = next(x for x in choices if x not in used)
        used.add(action)
        rhythm.append(
            {
                "label": mark,
                "text": action,
                "detail": f"{sky['time'][5:]} · {p}在{SIGNS[sign_pos(sky, p)].name}",
            }
        )
    return {
        "title": f"{s.name} · {PERIODS[period]}",
        "subtitle": period_label(period, start, end),
        "headline": headline,
        "intro": f"以{s.name}为起点，{lead}落在第{focus + 1}宫，{when}可以多留心「{topic.title}」。{opening}",
        "facts": [
            [lead, SIGNS[sign_pos(center, lead)].name],
            ["月相", center["phase"]],
            ["月面照明", f"{center['lit']}%"],
        ],
        "sections": [
            section(
                "sparkles",
                "综合运势",
                transit(lead),
                general,
                PHASE_NOTE[center["phase"]] + s.practice,
            ),
            section(
                "heart",
                "感情运势",
                transit(p_love),
                romance,
                f"单身　{love_notes.single}",
                f"有伴　{love_notes.together}",
            ),
            section("case", "事业运势", transit(p_work), work, work_tip),
            section("coin", "财运", transit(p_money), money, money_tip),
        ],
        "rhythm": rhythm,
        "sky": {**sky_card(center), "aspect": aspect},
        "rhythm_title": f"{when}的节奏",
        "note": "星体位置按北京时间计算。每个太阳星座从自身算起为第一宫，文字与生活主题是象征性联想，供娱乐和自我观察。",
        "prompts": [
            f"{when}如何主动表达好感？",
            "工作里最值得优先做什么？",
            "有什么消费习惯值得留意？",
        ],
    }


ELEMENT = {
    "火": "行动常常比解释更早出现，热情需要及时的回音。",
    "土": "安全感常来自能被反复验证的行动，一次次兑现的小事尤其有分量。",
    "风": "需要先交换想法，才容易理解心里的感觉，交流本身就是一种亲近。",
    "水": "特别在意语气和气氛，先感到被接纳，才会愿意说得更多。",
}
MODES = {"基本": "愿意发起改变", "固定": "擅长把事情坚持下去", "变动": "善于随情况调整"}
PAIRINGS = (
    (
        "同座",
        "熟悉的默契，也有相似的盲点",
        "你们可能不用解释太多，就能认出对方在意的小事。两个人看待亲密感的方式相近，很容易发展出只属于彼此的习惯。",
        "太像的两个人容易以为对方和自己想的一样。如果双方恰好都在等另一人主动，小事也可能僵住。",
        "轮流负责一次约会，另一人只提一个希望被满足的小心愿。",
    ),
    (
        "相邻",
        "相互好奇，节奏需要慢慢磨合",
        "相邻星座常把注意力放在生活的不同细节上。你们容易被彼此身上自己不熟悉的部分吸引，日常里也有许多互补的机会。",
        "同一句「等一下」，有人觉得是几分钟，有人以为是改天。沉默和催促都可能来自对时间的不同理解。",
        "下一次见面前，分别写下理想的安排，从两份清单各挑一项。",
    ),
    (
        "六分",
        "越分享越合拍",
        "你们的交流很容易从一个话题延伸到一起做点什么。留出各自发挥的空间，一方提出的点子常能在另一方手里变得更有趣。",
        "轻松相处不代表重要的事已经谈妥。为避免破坏气氛而一直搁置分歧，可能让小遗憾反复出现。",
        "散步时各说一件希望继续、一件希望稍微改变的事，先从最容易的一件试起。",
    ),
    (
        "四分",
        "吸引力和分歧都很鲜明",
        "你们对如何开始、坚持或改变一件事有相似的执着，可着眼点并不一样。遇上共同目标时，这股劲能让彼此看见新的办法。",
        "两个人都想把事做好时，最容易争的是谁来定义「好」。把意见不同解读成不够在乎，会让争论越走越远。",
        "把分歧拆成两部分，先说双方都想保住的结果，再轮流提一个可以撤回的小尝试。",
    ),
    (
        "三分",
        "自然合拍，容易建立默契",
        "相同的元素给了你们熟悉的表达方式。许多快乐不需要很长的铺垫，做一件都喜欢的事，就能找到舒服的相处节奏。",
        "顺畅也会让人习惯走老路。要是两个人总把同一类难题留到最后，就需要有人主动把它提上日程。",
        "保留一次熟悉的约会，再轮流增加一个从未试过的小环节。",
    ),
    (
        "梅花",
        "各有世界，需要翻译彼此的心意",
        "你们很可能循着不同的线索感受爱意。愿意带对方看一眼自己的世界时，平时想不到的选择就会出现。",
        "一方费力准备的惊喜，另一方可能根本没有意识到。反复加大付出之前，要先确认对方到底希望收到什么。",
        "各自分享一个最近被照顾到的瞬间，讲清楚当时哪一个动作特别重要。",
    ),
    (
        "对宫",
        "互补的吸引，需要平等的空间",
        "这组星座处在黄道的两端。你们会在同一个问题上看到不同的价值，彼此恰好提醒对方还有另一种活法。",
        "容易固定成一个人总负责推动、另一个人总负责收拾的分工。久而久之，双方都可能觉得自己的用心没被看见。",
        "选一件简单的共同任务，交换一次平常的分工，结束后再分享各自最费力的部分。",
    ),
)


def personality(sign: str) -> dict:
    s = SIGNS[INDEX[sign]]
    return {
        "title": f"{s.name} · 性格解析",
        "subtitle": f"{s.start} – {s.end}  ·  {s.traits}",
        "headline": s.motto,
        "intro": f"在占星的象征体系里，{s.name}属于{s.element}象星座，{ELEMENT[s.element]}作为{s.mode}宫的一员，你也可能{MODES[s.mode]}。",
        "facts": [
            ["元素", s.element + "象"],
            ["模式", s.mode + "宫"],
            ["守护星", s.ruler],
        ],
        "sections": [
            section("sparkles", "性格优势", "你自然流露的力量", s.strength),
            section("moon", "容易忽略的盲点", "给自己一点提醒", s.blind, s.practice),
            section(
                "heart",
                "亲密关系",
                "你在感情中看重什么",
                f"你可能格外在意{s.need}。",
                s.love,
            ),
            section("case", "工作与生活", "适合你的做事方式", s.work, s.money),
        ],
        "note": "这里描绘的是太阳星座的传统性格原型。保留有共鸣的部分，你的实际经历比标签更重要。",
        "prompts": [
            "怎样发挥我的优势？",
            "感情中容易有什么误会？",
            "可以试试哪些工作习惯？",
        ],
    }


def compatibility(sign: str, partner: str, gender: str, partner_gender: str) -> dict:
    ai, bi = INDEX[sign], INDEX[partner]
    a, b = SIGNS[ai], SIGNS[bi]
    delta = min(abs(ai - bi), 12 - abs(ai - bi))
    aspect, title, chemistry, friction, practice = PAIRINGS[delta]
    scenario, script = vignette(a, b)

    def describe(s, g):
        return s.name + {"male": "男生", "female": "女生", "unspecified": ""}[g]

    if ai == bi:
        balance = f"同为{a.element}象，{ELEMENT[a.element]}你们可能也都重视{a.need}。试着问问，对方最需要的具体回应和你想象中的一样吗？"
        care = "可以各自分享一个想要被怎样关心的例子，尤其留意两个人相似之下的不同。"
    else:
        balance = f"你可能在意{a.need}，对方则可能更需要{b.need}。"
        care = f"从{b.name}的角度看，{ELEMENT[b.element]}可以问对方，什么时候最能感到被理解。"
    if a.mode == b.mode:
        modes = f"同属{a.mode}宫，你们都可能{MODES[a.mode]}。要把这种默契用好，可以轮流决定下一步。"
    else:
        modes = f"{a.name}{MODES[a.mode]}，{b.name}{MODES[b.mode]}。一起做计划前，先看看这个分工是否也符合你们的真实习惯。"
    return {
        "title": f"{a.name} × {b.name}",
        "subtitle": f"我 · {describe(a, gender)}　对方 · {describe(b, partner_gender)}",
        "headline": title,
        "intro": chemistry,
        "portraits": portraits(a, b),
        "facts": [
            ["双方元素", f"{a.element}象 × {b.element}象"],
            ["星座关系", aspect],
            ["星座间隔", f"{delta * 30}°"],
        ],
        "sections": [
            section("heart", "心动与默契", "你们可能怎样靠近", balance, modes),
            section("sparkles", "彼此的需要", "你可以怎样表达在意", a.love, care),
            section("moon", "磨合与盲点", "分歧可能出现在哪里", friction, scenario),
            section(
                "chat",
                "相处建议",
                "下一次见面可以试试",
                practice,
                f"可以这样开口：「{script}」",
            ),
        ],
        "note": "以太阳星座之间的整座间隔作象征性比较，不代表出生时两颗太阳的实际夹角。性别只用于称呼。关系走向取决于真实相处。",
        "prompts": [
            "我们吵架后怎么和好？",
            "适合我们俩的约会是什么样？",
            "对方可能需要什么安全感？",
        ],
    }


def build(spec: dict) -> dict:
    if spec["kind"] == "compatibility":
        return compatibility(
            spec["sign"], spec["partner"], spec["gender"], spec["partner_gender"]
        )
    if spec["kind"] == "personality":
        return personality(spec["sign"])
    return horoscope(spec["sign"], spec["period"], date.fromisoformat(spec["date"]))
