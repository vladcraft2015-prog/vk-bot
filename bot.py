import hashlib
import json
import math
import os
import random
import re
import threading
import time
import traceback
from collections import Counter[Translate↓]
from datetime import datetime, timedelta, timezone[Translate↓]

import vk_api
from vk_api.longpoll import VkEventType, VkLongPoll[Translate↓][Translate↓]
from vk_api.utils import get_random_id[Translate↓][Translate↓]

# ==========================================
# ⚙️ НАСТРОЙКИ И ДАННЫЕ[Translate↓][Translate↓][Translate↓][Translate↓]
# ==========================================
# Токен VK (берётся из переменной окружения VK_TOKEN или подставьте свой вместо строки ниже)[Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓]
TOKEN = os.environ.get("VK_TOKEN", "ВАШ_ТОКЕН_ПОЛЬЗОВАТЕЛЯ")[Translate↓][Translate↓][Translate↓][Translate↓]

# ID администратора
ADMIN_ID = 550216110

# ID сообщества ИИ Авроры (события в общем чате и сброс алтаря)[Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓]
AURORA_ID = -235592858

# ID сообщества Атраксис (игра): от него принимаются руны, сборы и таймеры[Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓]
ATRAXIS_ID = -207204359

# Путь для сохранения данных[Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓]
DATA_DIR = os.environ.get("DATA_DIR", "/app/data")[Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓]
os.makedirs(DATA_DIR, exist_ok=True)
DATA_FILE = os.path.join(DATA_DIR, "runes_data.json")[Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓]
STATS_FILE = os.path.join(DATA_DIR, "stats_data.json")[Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓][Translate↓]
TIMERS_FILE = os.path.join(DATA_DIR, "timers_data.json")

# ID бесед
RESET_PEER_ID = 2000000012  # Общий чат (события и сбросы)
RUNES_PEER_IDS = [2000000011, 2000000013]  # Рабочие чаты сбора рун
# Куда бот сам присылает итоги недели и месяца (в чат, где за период не было сборов, ничего не придёт).
# Чтобы слать только игрокам, оставьте тут один ID, например [2000000013]
TOP_PEER_IDS = list(RUNES_PEER_IDS)

# --- Напоминание про конец «Фракционной войны» (событие идёт неделю, с пятницы на субботу сбрасывается) ---
WAR_REMINDER = True                    # False: напоминания выключены
WAR_REMINDER_PEERS = list(RUNES_PEER_IDS)   # куда слать с тегом @all
WAR_REMINDER_WEEKDAY = 4               # день недели: 0 — понедельник, 4 — пятница
WAR_REMINDER_TIMES = ["18:00"]         # время по Москве. Первое — полное напоминание, остальные — короткие
                                       # «последний звонок», например ["18:00", "22:00"]
WAR_REMINDER_GRACE = 30 * 60           # если бот был выключен, ещё слать в течение этих секунд после времени

# 5 аспектов рун Атраксиса
ASPECTS = ["Мутация", "Стабильность", "Память", "Забвение", "Очищение"]

RESET_TRIGGERS = [
    "рунический свет погас",
    "разгадал символы",
    "символы алтаря",
    "алтаря",
    "алтарь сброшен",
    "ритуал соверш",
    "ритуал заверш",
]

AURORA_TRIGGER = "✍ Введите все 5 руноблоков через пробел. Порядок не важен. Есть лишь один шанс..."

# --- Таймеры и автоудаление ---
TIMER_SECONDS = 3600      # до следующего удара по боссу / исследования всегда час
REMINDER_TTL = 30 * 60    # напоминание с тегом удаляется через 30 минут
NOTICE_TTL = 10           # короткие пометки бота удаляются через 10 секунд
WARNING_TTL = 30          # предупреждения об ошибках разбора
TIMER_STALE = 2 * 3600    # если бот был выключен дольше, напоминание уже не нужно
CUSTOM_MIN = 10           # свой таймер: минимум 10 секунд
CUSTOM_MAX = 24 * 3600    # свой таймер: максимум 24 часа
CUSTOM_LIMIT = 5          # не больше 5 своих таймеров на игрока в чате

# --- Шифр Цезаря (терминал ИИ Авроры приходит в личку с Атраксисом) ---
TOKEN_STATS = True        # пересланный «Жетон»: бот пишет, сколько родных статов добавилось с прошлого раза
ALTAR_SHARE_PCT = 10        # сколько процентов стоимости наград за каждую внесённую руну
REWARD_PRICES_FILE = os.path.join(DATA_DIR, "reward_prices.json")  # цены наград алтаря (фреймы), правятся командой /награда
TOKEN_TTL = None          # None: ничего не удалять. Число секунд: удалять ответ бота, жетон и «Показать жетон» (нужны права админа)
TOKEN_LIVE_PEERS = list(RUNES_PEER_IDS)   # чаты, где бот отвечает на жетон, выданный игрой прямо там (без пересылки)
TOKEN_CAP_PER_LEVEL = 20  # кап родных статов = уровень × 20
CIPHER_FORWARD = True     # игроки пересылают терминал в рабочий чат, бот отвечает расшифровкой
CIPHER_TTL = 60           # через сколько секунд удалять и ответ бота, и пересланный терминал
CIPHER_AUTO = False       # решать шифр сам, когда терминал приходит в личку аккаунту бота
CIPHER_GUESS = True       # если слова нет в словаре, отвечать «по звучанию», когда бот очень уверен
CIPHER_MARGIN = 8.0       # порог уверенности для CIPHER_GUESS (больше: отвечает реже, но точнее)
CIPHER_DELAY = (2, 4)     # пауза перед ответом в игру, секунд (от и до)
CIPHER_NOTIFY_ID = ADMIN_ID   # кому писать, когда бот не уверен или игра сказала «неверно»
CIPHER_WORDS_FILE = os.path.join(DATA_DIR, "cipher_words.json")  # слова, которые бот выучил сам
TIERS_FILE = os.path.join(DATA_DIR, "resource_tiers.json")        # тир каждого ресурса по названию
TOKEN_FILE = os.path.join(DATA_DIR, "token_stats.json")           # последний жетон каждого игрока (рост статов)
ROLES_FILE = os.path.join(DATA_DIR, "roles.json")                  # роли и права
BANS_FILE = os.path.join(DATA_DIR, "blocked_users.json")           # заблокированные игроки (команда /бан)
ALTAR_FILE = os.path.join(DATA_DIR, "altar_last.json")             # кто вносил руны в прошлый алтарь
PRICES_FILE = os.path.join(DATA_DIR, "prices.json")               # цены, обновлённые командами /цены и /цена

# Московское время (без перехода на летнее/зимнее)
MSK = timezone(timedelta(hours=3))

START_TIME = time.time()
last_reset_time = 0  # Время последнего сброса алтаря
RESET_TIME_FILE = os.path.join(DATA_DIR, "reset_time.json")


def load_reset_time():
    global last_reset_time
    try:
        last_reset_time = float(_load_json(RESET_TIME_FILE, {}).get("t", 0) or 0)
    except Exception:
        last_reset_time = 0
    # Первый запуск после обновления: берём время последнего вскрытия из архива алтаря
    try:
        last_reset_time = max(last_reset_time, float(altar_last.get("time", 0) or 0))
    except Exception:
        pass


def save_reset_time():
    _save_json(RESET_TIME_FILE, {"t": last_reset_time})
data_lock = threading.Lock()
api_lock = threading.Lock()
stats_lock = threading.Lock()
timers_lock = threading.RLock()

stats = {}        # {"peer_id": [запись, ...]}
stats_seen = {}   # {"peer_id": {ключи уже учтённых сборов}}
timers = []       # активные таймеры
deletions = []    # очередь сообщений бота на удаление
posted = {}       # за какие периоды уже отправлены итоги: {"week": "2026-10-05", "month": "2026-09"}
_post_state = {}  # попытки отправки итогов

# Виды таймеров
KINDS = {
    "boss": {
        "icon": "⚔️",
        "logged": "удар по боссу записан",
        "late": "можно бить босса",
        "remind": "пора бить босса! ⚔️",
        "title": "Босс",
    },
    "research": {
        "icon": "🔬",
        "logged": "исследование записано",
        "late": "можно исследовать",
        "remind": "пора на исследование! 🔬",
        "title": "Исследование",
    },
}

GRADE_LABELS = ["⚪ Серых (I)", "🔵 Синих (II)", "🟣 Фиолетовых (III)"]
ROMAN = {"I": 0, "II": 1, "III": 2}


# ==========================================
# 🛠 ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ==========================================
def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                raw_runes = data.get("runes", {})
                runes = {}
                for k, v in raw_runes.items():
                    if isinstance(v, str):
                        runes[k] = {"code": v, "time": 0}
                    else:
                        runes[k] = v
                return runes
        except Exception as e:
            print(f"⚠️ Ошибка загрузки базы рун: {e}")
            return {}
    return {}


def save_data(runes):
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump({"runes": runes}, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"⚠️ Ошибка сохранения базы рун: {e}")


def _load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Ошибка загрузки {os.path.basename(path)}: {e}")
    return default


def _save_json(path, payload):
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        os.replace(tmp, path)
        if path in _BACKUP_PATHS:
            _BACKUP_DIRTY_HOOK(path)
    except Exception as e:
        print(f"⚠️ Ошибка сохранения {os.path.basename(path)}: {e}")


def load_stats():
    global stats, stats_seen
    data = _load_json(STATS_FILE, {})
    raw = data.get("chats", {})
    stats = {str(k): list(v) for k, v in raw.items()}
    stats_seen = {k: {r.get("k") for r in v} for k, v in stats.items()}
    posted.clear()
    posted.update(data.get("posted", {}))


def save_stats():
    _save_json(STATS_FILE, {"chats": stats, "posted": posted})


def load_timers():
    global timers, deletions
    raw = _load_json(TIMERS_FILE, {})
    timers = list(raw.get("timers", []))
    deletions = list(raw.get("deletions", []))


def save_timers():
    _save_json(TIMERS_FILE, {"timers": timers, "deletions": deletions})


NO_TAG_PEERS = [2000000011]   # тестовый чат: сообщения приходят, но без @all и без тегов-упоминаний (никого не пингует)
_RE_ALL_TAG = re.compile(r"@(?:all|everyone|все)\b[ \t]*", re.I)
_RE_USER_TAG = re.compile(r"\[id(\d+)\|([^\]]+)\]")


def send_msg(peer_id, text, quiet=False):
    """Отправляет сообщение. Возвращает id отправленного сообщения или None.
    quiet=True: имена-ссылки [id|Имя] остаются ссылками, но никому не приходит уведомление."""
    if peer_id in NO_TAG_PEERS and not str(text).startswith(BACKUP_MARK):
        text = _RE_USER_TAG.sub(r"\2", _RE_ALL_TAG.sub("", text))
    try:
        params = {
            "peer_id": peer_id,
            "message": text,
            "random_id": get_random_id(),
        }
        if quiet:
            params["disable_mentions"] = 1
        with api_lock:
            res = vk.messages.send(**params)
        return res if isinstance(res, int) else None
    except Exception as e:
        print(f"⚠️ Ошибка отправки в {peer_id}: {e}")
        return None


def send_to_work_chats(text):
    for pid in RUNES_PEER_IDS:
        send_msg(pid, text)


def delete_msg(message_id):
    if not message_id:
        return False
    try:
        with api_lock:
            vk.messages.delete(message_ids=[message_id], delete_for_all=1)
        return True
    except Exception as e:
        print(f"⚠️ Не удалось удалить сообщение {message_id}: {e}")
        return False


def delete_by_cmid(peer_id, cmid):
    """Удаление по номеру сообщения внутри беседы (если у reply_message нет обычного id)."""
    if not cmid:
        return False
    try:
        with api_lock:
            vk.messages.delete(peer_id=peer_id, cmids=[cmid], delete_for_all=1)
        return True
    except Exception as e:
        print(f"⚠️ Не удалось удалить сообщение cmid={cmid} в {peer_id}: {e}")
        return False


DEL_WORDS = {"дел", "делл", "dell", "del", "/дел", "/del", "/dell"}


def handle_delete_command(msg, peer_id, user_id, clean_text):
    """Админ отвечает «дел» на любое сообщение: бот удаляет его и саму команду."""
    if not can(user_id, "дел") or clean_text.strip(" .!") not in DEL_WORDS:
        return False
    reply = msg.get("reply_message")
    if not reply:
        return False  # без ответа это просто слово, ничего не делаем
    if reply.get("id"):
        ok = delete_msg(reply["id"])
    else:
        ok = delete_by_cmid(peer_id, reply.get("conversation_message_id"))
    delete_msg(msg.get("id"))
    if not ok:
        schedule_delete(
            send_msg(peer_id, "⚠️ Не получилось удалить сообщение: нужны права администратора беседы."),
            WARNING_TTL,
        )
    return True


def schedule_delete(message_id, delay, now=None):
    """Ставит собственное сообщение бота в очередь на удаление через delay секунд."""
    if not message_id:
        return
    now = time.time() if now is None else now
    with timers_lock:
        deletions.append({"mid": message_id, "at": now + delay})
        save_timers()


_name_cache = {}


def get_name(user_id):
    if user_id in _name_cache:
        return _name_cache[user_id]
    name = "игрок"
    try:
        with api_lock:
            res = vk.users.get(user_ids=user_id)
        if res:
            name = res[0].get("first_name") or name
    except Exception as e:
        print(f"⚠️ Не удалось получить имя {user_id}: {e}")
        return name
    _name_cache[user_id] = name
    return name


def rune_owner(value):
    """Кто первым внёс руну (id) или None, если неизвестно (старые записи)."""
    return value.get("u") if isinstance(value, dict) else None


def get_status_text(runes):
    # Без имён: короткое «+/-» не разъезжается по строкам. Кто какую руну внёс, смотрите в /алтарь
    status_lines = [f"• {a}: {'+' if a in runes else '-'}" for a in ASPECTS]
    return f"📊 Статус рун ({len(runes)}/5):\n\n" + "\n".join(status_lines)


def store_rune(aspect, code, when, user_id):
    """Записывает руну. Код и время обновляются, как раньше, а авторство остаётся у ПЕРВОГО, кто внёс
    эту руну в текущий алтарь. Вызывать под data_lock. Возвращает (id первого, была ли руна уже)."""
    prev = runes.get(aspect)
    was_present = prev is not None
    first_u = rune_owner(prev) or user_id
    first_t = (prev.get("ut") if isinstance(prev, dict) else None) or when
    runes[aspect] = {"code": code, "time": when, "u": first_u, "ut": first_t}
    return first_u, was_present


altar_last = {}  # что было в алтаре на момент вскрытия: {"time": ..., "runes": {аспект: {"u": id, "code": ...}}}


def load_altar():
    raw = _load_json(ALTAR_FILE, {})
    if isinstance(raw, dict):
        altar_last.clear()
        altar_last.update(raw)


def snapshot_altar():
    """Запоминает вкладчиков перед очисткой базы рун при вскрытии алтаря. Вызывать под data_lock."""
    if not runes:
        return  # пустая база: не затираем прежний архив случайным срабатыванием
    snap = {}
    for a, v in runes.items():
        snap[a] = {"u": rune_owner(v), "code": v.get("code") if isinstance(v, dict) else str(v)}
    altar_last.clear()
    altar_last.update({"time": time.time(), "runes": snap})
    _save_json(ALTAR_FILE, dict(altar_last))


def contributors_text(title, runes_map, opened_at=None):
    """Красивый список «кто какую руну внёс» и сколько это рун у каждого."""
    lines = [title]
    if opened_at:
        lines[0] += " · вскрыт " + time.strftime("%d.%m в %H:%M", time.localtime(opened_at))
    lines.append("")
    per_user = {}
    for a in ASPECTS:
        v = runes_map.get(a)
        if v is None:
            lines.append(f"▫️ {a}: нет")
            continue
        owner = rune_owner(v)
        if owner:
            per_user[owner] = per_user.get(owner, 0) + 1
            lines.append(f"🔮 {a}: {get_full_name(owner)}")
        else:
            lines.append(f"🔮 {a}: неизвестно")
    if per_user:
        lines += ["", "Вложили:"]
        for u, n in sorted(per_user.items(), key=lambda kv: -kv[1]):
            lines.append(f"• {get_full_name(u)}: {n} из {len(ASPECTS)}")
    return "\n".join(lines)


# ==========================================
# 💸 ВСКРЫТИЕ АЛТАРЯ: НАГРАДЫ И ВЫПЛАТЫ ЗА РУНЫ
# ==========================================
# Игрок пересылает в рабочий чат лог «Ритуал завершён. Алтарь утихает.» от Атраксиса. Бот находит в нём
# награды, оценивает ценные (фреймы) по цене покупки из магазина, округляет и делит: каждому, кто внёс
# руну, по ALTAR_SHARE_PCT % стоимости за каждую внесённую им руну.
REWARD_PRICES_SEED = {
    "фрейм познания": 186269,
    "фрейм усиления": 178123,
    "фрейм инкрустации": 973098,
    "фрейм пробуждения": 2190789,
    "фрейм изменчивости": 171000,
}
reward_prices = dict(REWARD_PRICES_SEED)
reward_lock = threading.Lock()


def norm_item(name):
    """Название предмета для сравнения: русские слова, строчные, «ё» как «е»."""
    return " ".join(re.findall(r"[а-я]{2,}", name.lower().replace("ё", "е")))


def load_reward_prices():
    raw = _load_json(REWARD_PRICES_FILE, {})
    with reward_lock:
        reward_prices.update({k: int(v) for k, v in raw.get("prices", {}).items()})


def _save_reward_prices():
    _save_json(REWARD_PRICES_FILE, {"prices": reward_prices})


def money_round(n):
    """Округление «чтобы не было страшных цифр»: до тысяч, а мелкие суммы до сотен."""
    step = 1000 if n >= 10000 else 100
    return int(round(n / step)) * step


def money_fmt(n):
    return f"{int(n):,}".replace(",", "\u00a0")


def parse_altar_log(text):
    """Награды из лога ритуала: опыт и список предметов (название, грейд 0/1/2, штук)."""
    text = RE_QTY_ALONE.sub(r" \1", text)
    exp = None
    items = {}
    for raw in text.splitlines():
        line = raw.strip()
        m = re.search(r"опыт\s*\+?\s*([\d.,]+)\s*%", line, re.I)
        if m:
            exp = m.group(1).replace(".", ",")
            continue
        if "{" not in line:
            continue
        qty = 1
        qm = RE_QTY.search(line)
        if qm:
            qty = max(1, int(qm.group(1)))
            line = line[: qm.start()].strip()
        grade = 0 if "⚪" in line else 1 if "🔵" in line else 2 if "🟣" in line else None
        key = norm_item(re.sub(r"\{[^}]*\}", " ", line))
        if not key:
            continue
        items[(key, grade)] = items.get((key, grade), 0) + qty
    return {"exp": exp, "items": [(k, g, q) for (k, g), q in items.items()]}


def pick_altar_contributors(log_date):
    """Кто вносил руны: архив при вскрытии (если он рядом по времени с логом), иначе текущая база."""
    with data_lock:
        last = dict(altar_last)
        cur = dict(runes)
    snap_t = last.get("time") or 0
    if last.get("runes") and abs(snap_t - log_date) <= 3 * 3600:
        return last["runes"], ""
    if cur:
        return cur, "Аврора ещё не сообщила о вскрытии, поэтому взял руны, которые сейчас в базе."
    if last.get("runes"):
        return last["runes"], "⚠️ Список вкладчиков может быть от другого алтаря: слишком давно."
    return {}, ""


def build_altar_report(parsed, opener, contributors, note=""):
    with reward_lock:
        prices_map = dict(reward_prices)
    valued, unpriced = [], []
    total = 0
    for key, grade, qty in parsed["items"]:
        price = prices_map.get(key)
        if price is None:
            if grade == 2 or key.startswith("фрейм"):
                unpriced.append((key, qty))
            continue
        valued.append((key, grade, qty, price))
        total += price * qty

    lines = ["🏛 АЛТАРЬ ВСКРЫТ", "━━━━━━━━━━━━━━━━━━", f"👤 Вскрыл: {get_full_name(opener)}"]
    if parsed["exp"]:
        lines.append(f"✨ Опыт: +{parsed['exp']}%")

    if valued:
        lines += ["", "🏺 Ценные награды:"]
        for key, grade, qty, price in sorted(valued, key=lambda v: -v[3] * v[2]):
            mult = f" ×{qty}" if qty > 1 else ""
            lines.append(f"{GRADE_EMOJI.get(grade, '▫️')} {key.capitalize()}{mult}: {money_fmt(money_round(price * qty))}")
        lines += ["━━━━━━━━━━━━━━━━━━", f"💰 Стоимость: ≈ {money_fmt(money_round(total))}"]
    else:
        lines += ["", "Среди наград нет предметов с известной ценой, считать нечего."]

    if unpriced:
        names = ", ".join(f"{k.capitalize()}" + (f" ×{q}" if q > 1 else "") for k, q in unpriced)
        lines += ["", f"❓ Нет цены: {names}", "Добавить: /награда Название цена"]

    if valued:
        per_user = {}
        for a in ASPECTS:
            owner = rune_owner(contributors.get(a)) if a in contributors else None
            if owner:
                per_user[owner] = per_user.get(owner, 0) + 1
        orphan = len(ASPECTS) - sum(per_user.values())
        lines += ["", f"💸 Выплаты за руны (по {ALTAR_SHARE_PCT}% за каждую):"]
        if not per_user:
            lines.append("Не знаю, кто вносил руны: в базе нет данных об авторах.")
        to_pay = 0
        for u, n in sorted(per_user.items(), key=lambda kv: -kv[1]):
            if is_banned(u):
                lines.append(f"🚫 {get_full_name(u)}: {n} из {len(ASPECTS)}, без выплаты (заблокирован)")
                continue
            pct = ALTAR_SHARE_PCT * n
            amount = money_round(total * pct / 100)
            runes_word = "руна" if n == 1 else "руны" if n < 5 else "рун"
            if u == opener:
                lines.append(f"🔮 {get_full_name(u)} (вскрыл): {n} {runes_word}, {pct}%, себе")
            else:
                to_pay += amount
                lines.append(f"🔮 {get_full_name(u)}: {n} {runes_word}, {pct}%, {money_fmt(amount)}")
        if per_user:
            lines += ["━━━━━━━━━━━━━━━━━━", f"📤 К выплате: {money_fmt(to_pay)}"]
        if orphan > 0 and per_user:
            lines.append(f"❔ Без автора рун: {orphan}")
    if note:
        lines += ["", note]
    lines += ["", "Цены: по первому ценнику (покупка) из магазина, округлено."]
    return "\n".join(lines)


def handle_altar_log(msg, peer_id, user_id, fwd_messages):
    """Игрок переслал лог вскрытия алтаря от Атраксиса: считаем награды и выплаты."""
    for fwd in fwd_messages:
        if fwd.get("from_id") != ATRAXIS_ID:
            continue
        ftext = fwd.get("text") or ""
        low = ftext.lower()
        if "ритуал заверш" not in low or "алтарь утихает" not in low:
            continue
        parsed = parse_altar_log(ftext)
        log_date = fwd.get("date") or time.time()
        contributors, note = pick_altar_contributors(log_date)
        send_msg(peer_id, build_altar_report(parsed, user_id, contributors, note))
        print(f"🏛 Лог алтаря разобран для {user_id}: предметов {len(parsed['items'])}")
        return True
    return False


RE_SHOP_ROW = re.compile(
    r"([А-Яа-яЁё][А-Яа-яЁё ]*?)\s*[×xхX]\s*\d+\s*Покупка\s*/\s*продажа:\s*(\d[\d ]*)", re.I
)
RE_PRICE_LINE = re.compile(r"^\s*(.+?)\s*[-—–:=]*\s*(\d[\d ]*)\s*$")


def apply_reward_prices(text):
    """Цены из текста: строки «Название цена» или сообщения магазина «Название × 1 / Покупка/продажа: A / B»
    (берётся первое число, цена покупки). Возвращает список (название, цена)."""
    found = []
    flat = re.sub(r"\s+", " ", text)
    for m in RE_SHOP_ROW.finditer(flat):
        key = norm_item(m.group(1))
        if key:
            found.append((key, int(re.sub(r"\s", "", m.group(2)))))
    if not found:
        for raw in text.splitlines():
            m = RE_PRICE_LINE.match(raw)
            key = norm_item(m.group(1)) if m else ""
            if key:
                found.append((key, int(re.sub(r"\s", "", m.group(2)))))
    if found:
        with reward_lock:
            for key, price in found:
                reward_prices[key] = price
            _save_reward_prices()
    return found


def handle_reward_forward(msg, peer_id, user_id, fwd_messages):
    """Админ переслал сообщения магазина с ценами: обновляем цены разом."""
    if not can(user_id, "награды"):
        return False
    chunks = [f.get("text") or "" for f in fwd_messages if "покупка/продажа" in (f.get("text") or "").lower()]
    if not chunks:
        return False
    found = apply_reward_prices("\n".join(chunks))
    if not found:
        return False
    lines = [f"✅ Цены наград обновлены: {len(found)}"] + [f"• {k.capitalize()}: {money_fmt(p)}" for k, p in found]
    send_msg(peer_id, "\n".join(lines))
    return True


def handle_reward_price_command(peer_id, user_id, text):
    """/награда Название цена (админ): цена награды алтаря. /награды: список цен."""
    parts = text.strip().split(None, 1)
    head = parts[0].lower() if parts else ""
    if head not in ("/награда", "/награды"):
        return False
    if not can(user_id, "награды"):
        send_msg(peer_id, "⛔ У вас нет доступа к этой команде.")
        return True
    body = parts[1] if len(parts) > 1 else ""
    if head == "/награды" or not body.strip():
        with reward_lock:
            rows = sorted(reward_prices.items(), key=lambda kv: -kv[1])
        lines = ["🏺 Цены наград алтаря (покупка):"] + [f"• {k.capitalize()}: {money_fmt(v)}" for k, v in rows]
        lines += ["", "Изменить или добавить: /награда Название цена"]
        send_msg(peer_id, "\n".join(lines))
        return True
    found = apply_reward_prices(body)
    if not found:
        send_msg(peer_id, "⚠️ Формат: /награда Фрейм познания 186269 (можно несколько строк сразу)")
        return True
    if len(found) == 1:
        send_msg(peer_id, f"✅ {found[0][0].capitalize()}: {money_fmt(found[0][1])}")
    else:
        send_msg(peer_id, f"✅ Обновлено цен: {len(found)}\n" + "\n".join(f"• {k.capitalize()}: {money_fmt(p)}" for k, p in found))
    return True


# ==========================================
# 🗺 КАРТА: РЕГИОН И ГОРОД ПО КООРДИНАТАМ
# ==========================================
# Карта мира Atraxis: север (вверх) Мортем, юг Люменор, восток (вправо) Тэнебрис, запад Хром-Гарн.
# Границы идут примерно по диагоналям, но неровно, поэтому сначала смотрим точный список из
# проверенных клеток, а для остальных считаем по диагонали и у границы честно пишем, что это приблизительно.
REGION_INSTR = {"Мортем": "Мортемом", "Люменор": "Люменором", "Тэнебрис": "Тэнебрисом", "Хром-Гарн": "Хром-Гарном"}
KNOWN_REGION_CELLS = {
    "Мортем": [(6, 6), (-6, 6), (7, 7), (-8, 8), (-11, 11), (-12, 11)],
    "Тэнебрис": [(7, 6), (10, 9), (10, -9)],
    "Люменор": [(6, -6), (-6, -6), (7, -7), (-8, -8), (-9, -9), (11, -10), (-11, -10), (12, -12), (-12, -12)],
    "Хром-Гарн": [(-9, 7), (-9, -8), (-11, 9), (-11, -9), (-13, -10)],
}
KNOWN_CELL_REGION = {c: r for r, cells in KNOWN_REGION_CELLS.items() for c in cells}
# Города занимают по четыре клетки вокруг центра (нуля в координатах нет: после -1 идёт 1)
CITY_CELLS = {
    "Мортем": [(x, y) for x in (-1, 1) for y in (8, 9)],
    "Люменор": [(x, y) for x in (-1, 1) for y in (-8, -9)],
    "Хром-Гарн": [(x, y) for x in (-9, -8) for y in (-1, 1)],
    "Тэнебрис": [(x, y) for x in (8, 9) for y in (-1, 1)],
}
CITY_CELL_NAME = {c: r for r, cells in CITY_CELLS.items() for c in cells}
BORDER_BAND = 2  # если |x| и |y| различаются не больше, чем на столько, клетка у границы регионов


def region_by_diagonal(x, y):
    """Регион по диагоналям и соседний регион, с которым граница рядом."""
    if abs(y) >= abs(x):
        main = "Мортем" if y > 0 else "Люменор"
        side = "Тэнебрис" if x > 0 else "Хром-Гарн"
    else:
        main = "Тэнебрис" if x > 0 else "Хром-Гарн"
        side = "Мортем" if y > 0 else "Люменор"
    return main, side


def describe_place(coords):
    """Строка про регион и город по координатам вида «8:4». Пустая строка, если не разобрали."""
    m = re.fullmatch(r"\s*(-?\d+)\s*:\s*(-?\d+)\s*", coords or "")
    if not m:
        return ""
    x, y = int(m.group(1)), int(m.group(2))
    if x == 0 or y == 0:
        return ""
    city = CITY_CELL_NAME.get((x, y))
    if city:
        return f"🏙 В черте города {city}"
    known = KNOWN_CELL_REGION.get((x, y))
    if known:
        return f"🌍 Регион: {known}"
    main, side = region_by_diagonal(x, y)
    if abs(abs(x) - abs(y)) <= BORDER_BAND:
        return f"🌍 Регион: {main} (у границы с {REGION_INSTR[side]})"
    return f"🌍 Регион: {main}"


def broadcast_notification():
    message = (
        "@all 🏛 Алтарь готов к ритуалу! (Собрано 5/5)\n\n"
        "Найди алтарь в игре и перешли сюда системное сообщение:\n"
        "«✍ Введите все 5 руноблоков через пробел. Порядок не важен. Есть лишь один шанс...»\n\n"
        "Бот мгновенно выдаст тебе все руноблоки 📜"
    )
    send_to_work_chats(message)


def check_aurora_trigger(fwd_messages, current_time, user_id):
    for fwd in fwd_messages:
        # Только настоящее сообщение игры, пересланное от Атраксиса. Ответ на сообщение самого
        # бота (в рассылке «Алтарь готов» эта фраза процитирована) или чужой текст не считаются.
        if fwd.get("from_id") != ATRAXIS_ID:
            continue
        if AURORA_TRIGGER in fwd.get("text", ""):
            fwd_date = fwd.get("date", 0)
            # Устаревшим считается только сообщение, полученное до последнего сброса алтаря
            if fwd_date > last_reset_time:
                return "VALID"
            else:
                return "EXPIRED"
    return None


# ==========================================
# 🕒 ВРЕМЯ (МОСКВА)
# ==========================================
def fmt_dt_msk(ts):
    return datetime.fromtimestamp(ts, MSK).strftime("%d.%m %H:%M")


def hhmm(ts):
    return datetime.fromtimestamp(ts, MSK).strftime("%H:%M")


def fmt_left(seconds):
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    if h:
        return f"{h}ч {m}м"
    if m:
        return f"{m}м"
    return "меньше минуты"


def period_range(period, now_ts):
    """Возвращает (начало, конец или None, название) периода по Москве.
    Неделя начинается с понедельника 00:00, то есть сбрасывается с воскресенья на понедельник."""
    now = datetime.fromtimestamp(now_ts, MSK)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "today":
        return today.timestamp(), None, "Сегодня"
    if period == "yesterday":
        return (today - timedelta(days=1)).timestamp(), today.timestamp(), "Вчера"
    if period == "week":
        monday = today - timedelta(days=today.weekday())
        return monday.timestamp(), None, "Неделя"
    if period == "month":
        return today.replace(day=1).timestamp(), None, "Месяц"
    return 0, None, "Всё время"


# ==========================================
# ⛏ РАЗБОР СООБЩЕНИЙ ИГРЫ (СБОРЫ)
# ==========================================
RE_BRACKET = re.compile(r"\[\s*(III|II|I)\s*\]")
RE_TRAIL = re.compile(r"\s(III|II|I)\s*[.!]?\s*$")
RE_TIER = re.compile(r"\(\s*[TТtт]\s*(\d+)\s*\)")  # (T5), латиница или кириллица
# Количество в конце строки: «[×3]». Крестик бывает настоящим ×, латинской x или русской х.
RE_QTY = re.compile(r"\s*[\[(]\s*[×xXхХ]\s*(\d{1,4})\s*[\])]\s*$")
RE_QTY_ALONE = re.compile(r"\n[ \t]*([\[(]\s*[×xXхХ]\s*\d{1,4}\s*[\])])[ \t]*(?=\n|$)")


def tier_of(line):
    """Тир ресурса из строки вида «… (T5)». Нет тира — 0."""
    m = RE_TIER.search(line)
    return int(m.group(1)) if m else 0


# ==========================================
# 🧱 ТИРЫ РЕСУРСОВ ПО НАЗВАНИЮ (для материи с исследований)
# ==========================================
# В сборах тир написан в скобках: «Грубое волокно (Т3)». В исследованиях его нет: «Каменная крошка I».
# Поэтому бот помнит тир каждого ресурса по названию: запоминает сам, когда видит тир в скобках, и
# берёт из таблицы, когда его нет. Недостающие тиры админ добавляет командой /тир.
# Весь список можно вставить прямо сюда: "название ресурса": тир (строчными, «ё» писать как «е»).
RESOURCE_TIERS_SEED = {
    "грубое волокно": 3,
    "качественная руда": 4,
}
tiers_lock = threading.Lock()
resource_tiers = dict(RESOURCE_TIERS_SEED)
unknown_tiers = {}  # название -> сколько раз встретилось без тира


def load_tiers():
    raw = _load_json(TIERS_FILE, {})
    with tiers_lock:
        resource_tiers.update({k: int(v) for k, v in raw.get("tiers", {}).items()})
        unknown_tiers.update({k: int(v) for k, v in raw.get("unknown", {}).items()})
        for k in list(unknown_tiers):
            if k in resource_tiers:
                del unknown_tiers[k]


def _save_tiers():
    _save_json(TIERS_FILE, {"tiers": resource_tiers, "unknown": unknown_tiers})


def res_name(line):
    """Название ресурса из строки: только русские слова, без кружков, грейда, тира и количества."""
    clean = RE_TIER.sub(" ", line)
    words = re.findall(r"[А-Яа-яЁё]{2,}", clean)
    return " ".join(words).lower().replace("ё", "е")


def resolve_tier(line):
    """Тир ресурса: из скобок (и запоминаем), а если их нет, из таблицы по названию."""
    name = res_name(line)
    tr = tier_of(line)
    if tr:
        if name:
            with tiers_lock:
                if resource_tiers.get(name) != tr:
                    resource_tiers[name] = tr
                    unknown_tiers.pop(name, None)
                    _save_tiers()
        return tr
    if not name:
        return 0
    with tiers_lock:
        tr = resource_tiers.get(name, 0)
        if not tr:
            new = name not in unknown_tiers
            unknown_tiers[name] = unknown_tiers.get(name, 0) + 1
            if new:
                _save_tiers()
    return tr


RE_TIER_LINE = re.compile(r"^\s*(.+?)\s*[-—–:=]*\s*\(?\s*[TТtт]?\s*(\d{1,2})\s*\)?\s*$")


def handle_tier_command(peer_id, user_id, text):
    """/тир — какие ресурсы без тира; /тир Название 3 — записать (можно списком, по строке на ресурс)."""
    parts = text.strip().split(None, 1)
    if not parts or parts[0].lower() != "/тир":
        return False
    if not can(user_id, "тир"):
        send_msg(peer_id, "⛔ У вас нет доступа к этой команде.")
        return True
    body = parts[1] if len(parts) > 1 else ""
    if not body.strip():
        with tiers_lock:
            unk = sorted(unknown_tiers.items(), key=lambda kv: -kv[1])[:25]
            known = len(resource_tiers)
        lines = [f"🧱 Ресурсов с известным тиром: {known}"]
        if unk:
            lines.append("\n❓ Без тира (сколько раз встретились):")
            lines += [f"• {n} ×{c}" for n, c in unk]
            lines.append("\nЗапись: /тир Название 3 (можно списком, по строке на ресурс)")
        else:
            lines.append("Все встреченные ресурсы с тиром ✅")
        send_msg(peer_id, "\n".join(lines))
        return True
    done, bad = 0, []
    for raw in body.splitlines():
        if not raw.strip():
            continue
        m = RE_TIER_LINE.match(raw)
        name = res_name(m.group(1)) if m else ""
        if not m or not name or int(m.group(2)) <= 0:
            bad.append(raw.strip())
            continue
        with tiers_lock:
            resource_tiers[name] = int(m.group(2))
            unknown_tiers.pop(name, None)
        done += 1
    with tiers_lock:
        _save_tiers()
    msg = f"✅ Записано тиров: {done}"
    if bad:
        msg += "\n⚠️ Не разобрал: " + "; ".join(bad[:5])
    send_msg(peer_id, msg)
    return True


# ==========================================
# 💰 ЦЕНЫ РЕСУРСОВ (для команды /доход)
# ==========================================
# Прайс лавки в том виде, как его выдаёт игра: «Т3:» задаёт тир, дальше строки «Название I|II|III - цена».
# Из него бот берёт и цены, и тиры ресурсов. Цены меняются: обновляйте командой /цены (см. /помощь).
PRICE_LIST_SEED = """
Т1:
⚪️ Рваное волокно I - 855
⚪️ Дырявая шкура I - 879
⚪️ Каменная крошка I - 855
⚪️ Надтреснутый кристалл I - 855
⚪️ Рассыпчатая руда I - 855
🔵 Рваное волокно II - 9263
🔵 Дырявая шкура II - 12960
🔵 Каменная крошка II - 12518
🔵 Надтреснутый кристалл II - 11291
🔵 Рассыпчатая руда II - 12471
🟣 Рваное волокно III - 38658
🟣 Дырявая шкура III - 48050
🟣 Каменная крошка III - 46593
🟣 Надтреснутый кристалл III - 41947
🟣 Рассыпчатая руда III - 46555
Т2:
⚪️ Цельное волокно I - 1826
⚪️ Потрепанная шкура I - 1942
⚪️ Мутная руда I - 1862
⚪️ Цельный кристалл I - 1965
⚪️ Пористый камень I - 1933
🔵 Цельное волокно II - 19676
🔵 Потрепанная шкура II - 22909
🔵 Мутная руда II - 22308
🔵 Цельный кристалл II - 21863
🔵 Пористый камень II - 22347
🟣 Цельное волокно III - 78011
🟣 Потрепанная шкура III - 78221
🟣 Мутная руда III - 74223
🟣 Цельный кристалл III - 71584
🟣 Пористый камень III - 76988
Т3:
⚪️ Грубое волокно I - 2779
⚪️ Тонкая шкура I - 2838
⚪️ Твердый камень I - 2867
⚪️ Прочный кристалл I - 2796
⚪️ Насыщенная руда I - 2888
🔵 Грубое волокно II - 23070
🔵 Тонкая шкура II - 26417
🔵 Твердый камень II - 26543
🔵 Прочный кристалл II - 24343
🔵 Насыщенная руда II - 26099
🟣 Грубое волокно III - 86596
🟣 Тонкая шкура III - 96850
🟣 Твердый камень III - 96468
🟣 Прочный кристалл III - 84313
🟣 Насыщенная руда III - 96189
Т4:
⚪️ Плотное волокно I - 3855
⚪️ Плотная шкура I - 4067
⚪️ Плотный камень I - 3886
⚪️ Качественный кристалл I - 3943
⚪️ Качественная руда I - 3800
🔵 Плотное волокно II - 28759
🔵 Плотная шкура II - 33260
🔵 Плотный камень II - 32496
🔵 Качественный кристалл II - 29574
🔵 Качественная руда II - 30947
🟣 Плотное волокно III - 98188
🟣 Плотная шкура III - 109580
🟣 Плотный камень III - 117663
🟣 Качественный кристалл III - 98268
🟣 Качественная руда III - 109371
Т5:
⚪️ Крепкое волокно I - 4869
⚪️ Прочная шкура I - 4923
⚪️ Качественный камень I - 5069
⚪️ Усиленный кристалл I - 4869
⚪️ Чистая руда I - 4869
🔵 Крепкое волокно II - 33055
🔵 Прочная шкура II - 39034
🔵 Качественный камень II - 40578
🔵 Усиленный кристалл II - 33967
🔵 Чистая руда II - 36575
🟣 Крепкое волокно III - 109188
🟣 Прочная шкура III - 139817
🟣 Качественный камень III - 138973
🟣 Усиленный кристалл III - 127519
🟣 Чистая руда III - 129293
Т6:
⚪️ Усиленное волокно I - 6080
⚪️ Жесткая шкура I - 6154
⚪️ Усиленный камень I - 6080
⚪️ Заряженный кристалл I - 6080
⚪️ Закаленная руда I - 6080
🔵 Усиленное волокно II - 38698
🔵 Жесткая шкура II - 47414
🔵 Усиленный камень II - 49383
🔵 Заряженный кристалл II - 41672
🔵 Закаленная руда II - 44667
🟣 Усиленное волокно III - 123120
🟣 Жесткая шкура III - 156966
🟣 Усиленный камень III - 166480
🟣 Заряженный кристалл III - 138510
🟣 Закаленная руда III - 153900
Т7:
⚪️ Идеальное волокно I - 7875
⚪️ Усиленная шкура I - 7875
⚪️ Рунический камень I - 7875
⚪️ Рунический кристалл I - 7875
⚪️ Заряженная руда I - 7875
🔵 Идеальное волокно II - 52500
🔵 Усиленная шкура II - 60900
🔵 Рунический камень II - 60974
🔵 Рунический кристалл II - 51300
🔵 Заряженная руда II - 55100
🟣 Идеальное волокно III - 167924
🟣 Усиленная шкура III - 204750
🟣 Рунический камень III - 204750
🟣 Рунический кристалл III - 189000
🟣 Заряженная руда III - 194870
⛏️ Сфера трансформации - 12649
"""
RE_PRICE_TIER = re.compile(r"^\s*[TТтt]\s*(\d{1,2})\s*:?\s*$")
RE_PRICE_ROW = re.compile(r"^\W*?\s*([А-Яа-яЁё][А-Яа-яЁё ]+?)\s+(III|II|I)\s*[-–—]\s*(\d+)")
RE_PRICE_SPHERE = re.compile(r"[Сс]фера\s+трансформации\s*[-–—]\s*(\d+)")
ROMAN_TO_GRADE = {"I": 0, "II": 1, "III": 2}
GRADE_EMOJI = {0: "⚪", 1: "🔵", 2: "🟣"}
prices = {}              # "название|грейд" -> цена за штуку (грейд 0, 1, 2 = I, II, III)
sphere_price = [0]       # цена одной сферы трансформации


def apply_price_list(text, persist=True):
    """Разбирает прайс из текста. Возвращает (цен, тиров, цена сферы или None)."""
    n_prices = n_tiers = 0
    tier = 0
    sphere = None
    with tiers_lock:
        for line in text.splitlines():
            m = RE_PRICE_TIER.match(line)
            if m:
                tier = int(m.group(1))
                continue
            m = RE_PRICE_ROW.match(line)
            if m:
                name = res_name(m.group(1))
                if not name:
                    continue
                prices[f"{name}|{ROMAN_TO_GRADE[m.group(2)]}"] = int(m.group(3))
                n_prices += 1
                if tier and resource_tiers.get(name) != tier:
                    resource_tiers[name] = tier
                    unknown_tiers.pop(name, None)
                    n_tiers += 1
            ms = RE_PRICE_SPHERE.search(line)
            if ms:
                sphere = int(ms.group(1))
                sphere_price[0] = sphere
        if persist:
            _save_prices()
            _save_tiers()
    return n_prices, n_tiers, sphere


RE_FRAME_ROW = re.compile(r"(Фрейм[А-Яа-яЁё ]*?)\s*[-–—=:]\s*(\d[\d\u00a0 ]*\d|\d)")


def apply_frame_prices(text):
    """Цены фреймов (наград алтаря) из списка лавки: «📦 Фрейм познания - 190962 📦 [0/10]».
    Возвращает список (название, цена) обновлённых."""
    done = []
    with reward_lock:
        for line in text.splitlines():
            line = re.sub(r"\[[^\]]*\]", " ", line)   # «[0/10]» остаток в лавке нам не нужен
            m = RE_FRAME_ROW.search(line)
            if not m:
                continue
            key = norm_item(m.group(1))
            price = int(re.sub(r"\D", "", m.group(2)))
            if key.startswith("фрейм") and price > 0:
                reward_prices[key] = price
                done.append((key, price))
        if done:
            _save_reward_prices()
    return done


def _save_prices():
    _save_json(PRICES_FILE, {"prices": prices, "sphere": sphere_price[0]})


def load_prices():
    raw = _load_json(PRICES_FILE, {})
    with tiers_lock:
        prices.update({k: int(v) for k, v in raw.get("prices", {}).items()})
        if raw.get("sphere"):
            sphere_price[0] = int(raw["sphere"])


def fmt_money(n):
    return f"{int(n):,}".replace(",", "\u00a0")


apply_price_list(PRICE_LIST_SEED, persist=False)

RE_PRICE_ONE = re.compile(r"^\s*([А-Яа-яЁё][А-Яа-яЁё ]*?)\s+(III|II|I)\s*[-–—=:]?\s*(\d+)\s*$")
RE_PRICE_SPH_ONE = re.compile(r"^\s*сфер\w*\s*[-–—=:]?\s*(\d+)\s*$", re.I)
PRICE_USAGE = (
    "ℹ️ Цены ресурсов (админ):\n"
    "/цены + список лавки — обновить сразу много (если не влезает, двумя сообщениями)\n"
    "/цена Рваное волокно II 9300 — одна цена\n"
    "/цена сфера 13000 — цена сферы\n"
    "Фреймы (награды алтаря) обновляются из того же списка лавки: строки вида «Фрейм познания - 190962»"
)


def handle_price_command(peer_id, user_id, text):
    parts = text.strip().split(None, 1)
    head = parts[0].lower() if parts else ""
    if head not in ("/цена", "/цены"):
        return False
    if not can(user_id, "цены"):
        send_msg(peer_id, "⛔ У вас нет доступа к этой команде.")
        return True
    body = parts[1] if len(parts) > 1 else ""
    if not body.strip():
        send_msg(peer_id, PRICE_USAGE + f"\n\nСейчас в таблице цен: {len(prices)}, сфера: {fmt_money(sphere_price[0])}")
        return True
    if head == "/цены" or "\n" in body.strip() or RE_FRAME_ROW.search(body):
        # список из лавки: ресурсы и фреймы вперемешку (в /цена тоже, чтобы не мучиться с названием команды)
        frames = apply_frame_prices(body)
        n_p, n_t, sph = apply_price_list(body)
        if not n_p and sph is None and not frames:
            send_msg(peer_id, "⚠️ Не нашёл ни одной цены. Нужны строки вида: Рваное волокно I - 855 или Фрейм познания - 190962")
            return True
        if not frames:
            out = f"✅ Обновлено цен: {n_p}" + (f", тиров: {n_t}" if n_t else "") + \
                  (f", сфера: {fmt_money(sph)}" if sph is not None else "")
        else:
            parts_msg = ([f"ресурсов {n_p}"] if n_p else []) + [f"фреймов {len(frames)}"] + \
                        ([f"тиров {n_t}"] if n_t else []) + ([f"сфера {fmt_money(sph)}"] if sph is not None else [])
            out = "✅ Обновлено: " + ", ".join(parts_msg)
        if frames:
            out += "\n" + "\n".join(f"• {k.capitalize()}: {fmt_money(v)}" for k, v in frames)
        send_msg(peer_id, out)
        return True
    m = RE_PRICE_SPH_ONE.match(body)
    if m:
        with tiers_lock:
            sphere_price[0] = int(m.group(1))
            _save_prices()
        send_msg(peer_id, f"✅ Сфера: {fmt_money(sphere_price[0])}")
        return True
    m = RE_PRICE_ONE.match(body)
    name = res_name(m.group(1)) if m else ""
    if not m or not name:
        send_msg(peer_id, PRICE_USAGE)
        return True
    with tiers_lock:
        prices[f"{name}|{ROMAN_TO_GRADE[m.group(2)]}"] = int(m.group(3))
        _save_prices()
    send_msg(peer_id, f"✅ {name.capitalize()} {m.group(2)}: {fmt_money(m.group(3))}")
    return True


def is_gather_start(text):
    return "сбор начат" in text.lower()


def parse_gather(text):
    """Разбирает результат сбора. Возвращает None, если это не результат сбора.
    Грейд (серый/синий/фиолетовый) берётся по цифре I/II/III, а не по цвету кружка."""
    low = text.lower()
    if "собрано:" in low:
        mode = "v"  # Жилы (сбор с локации)
    elif "вы добыли ресурсы" in low:
        mode = "r"  # Исследование (жила, найденная в исследовании)
    else:
        return None

    res = []
    tiers = []
    names = []
    spheres = notes = signs = 0
    dup_line = None

    # «[×3]» бывает перенесено на отдельную строку: приклеиваем к предмету выше
    text = RE_QTY_ALONE.sub(r" \1", text)

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        # «[×3]» в конце строки: предмета выдано несколько штук (ресурсы, сферы, заметки, знаки)
        qty = 1
        qm = RE_QTY.search(line)
        if qm:
            qty = max(1, int(qm.group(1)))
            line = line[: qm.start()].strip()
        l = line.lower()

        if "бонусы дублируют" in l:
            dup_line = l
            continue

        m = RE_BRACKET.search(line)
        if m and "найден" not in l:
            res.extend([ROMAN[m.group(1)]] * qty)
            tiers.extend([resolve_tier(line)] * qty)
            names.extend([res_name(line)] * qty)
            continue

        if "{" in line:
            if "сфер" in l:
                spheres += qty
            elif "заметк" in l:
                notes += qty
            elif "знак" in l:
                signs += qty
            else:
                t = RE_TRAIL.search(line)
                if t:
                    res.extend([ROMAN[t.group(1)]] * qty)
                    tiers.extend([resolve_tier(line)] * qty)
                    names.extend([res_name(line)] * qty)

    bonus_res = bonus_sph = 0
    if dup_line is not None:
        if "сфер" in dup_line:
            target = "s"
        elif "ресурс" in dup_line:
            target = "r"
        else:
            target = "s" if spheres else "r"
        if target == "s":
            bonus_sph = spheres
        else:
            bonus_res = len(res)

    grades = [0, 0, 0]
    for g in res:
        grades[g] += 1
    if bonus_res:
        for g in res:
            grades[g] += 1

    # Материя: только серые (I), равна тиру; если бонус задвоил сам ресурс, то вдвое больше
    materia = sum(tr for g, tr in zip(res, tiers) if g == 0)
    if bonus_res:
        materia *= 2

    # Состав добычи для /доход: «название|грейд» -> штук (бонус-дубль удваивает)
    items = {}
    for nm, gr in zip(names, res):
        key = f"{nm}|{gr}"
        items[key] = items.get(key, 0) + (2 if bonus_res else 1)

    return {
        "mode": mode,
        "items": items,
        "g": grades,
        "bg": bonus_res,
        "s": spheres + bonus_sph,
        "bs": bonus_sph,
        "n": notes,
        "z": signs,
        "mt": materia,
        "ok": bool(res or spheres or notes or signs),
    }


def make_key(user_id, fdate, ftext):
    raw = f"{user_id}|{fdate}|{ftext}".encode("utf-8")
    return hashlib.md5(raw).hexdigest()[:16]


def add_stat_records(peer_id, recs):
    """Добавляет записи в статистику чата. Возвращает (список добавленных записей, число дубликатов)."""
    added = []
    dupes = 0
    key = str(peer_id)
    with stats_lock:
        bucket = stats.setdefault(key, [])
        seen = stats_seen.setdefault(key, set())
        for rec in recs:
            if rec["k"] in seen:
                dupes += 1
                continue
            seen.add(rec["k"])
            bucket.append(rec)
            added.append(rec)
        if added:
            save_stats()
    return added, dupes


def fmt_recorded(name, recs):
    """Короткая пометка о записанных сборах (без подробностей)."""
    return "✅ Ресурсы записаны"


def aggregate(recs):
    out = {}
    for mode in ("v", "r"):
        out[mode] = {"c": 0, "g": [0, 0, 0], "bg": 0, "s": 0, "bs": 0, "n": 0, "z": 0, "mt": 0}
    for r in recs:
        a = out.get(r.get("m"))
        if a is None:
            continue
        a["c"] += 1
        for i in range(3):
            a["g"][i] += r["g"][i]
        a["bg"] += r.get("bg", 0)
        a["s"] += r.get("s", 0)
        a["bs"] += r.get("bs", 0)
        a["n"] += r.get("n", 0)
        a["z"] += r.get("z", 0)
        a["mt"] += r.get("mt", 0)
    return out


def fmt_pct(part, total):
    pct = (part / total * 100) if total else 0
    return f"{pct:.1f}".replace(".", ",") + "%"


def format_stats(recs, scope_title, period_title):
    """Одна общая сводка. Строки короткие, чтобы не переносились в узком пузыре сообщения."""
    agg = aggregate(recs)
    v, r = agg["v"], agg["r"]
    c = v["c"] + r["c"]
    g = [v["g"][i] + r["g"][i] for i in range(3)]
    bonus = v["bg"] + r["bg"] + v["bs"] + r["bs"]
    sph = v["s"] + r["s"]
    notes = v["n"] + r["n"]
    signs = v["z"] + r["z"]
    materia = v["mt"] + r["mt"]
    total_res = sum(g)

    # Первая строка длинная и без эмодзи: VK тянет пузырь по самой длинной строке,
    # а строки с эмодзи считает уже, чем рисует, и переносит их.
    lines = [f"Стата · {scope_title} · {period_title}", ""]
    if c == 0:
        lines.append("Сборов пока нет.")
        return "\n".join(lines)

    lines += [f"🔢 Сборов: {c}", f"{PICK} Ресурсов: {total_res}", f"🔮 Материя: {materia}", ""]
    for emoji, i in (("⚪", 0), ("🔵", 1), ("🟣", 2)):
        lines.append(f"{emoji} {g[i]} — {fmt_pct(g[i], total_res)}")
    lines += ["", f"📦 Сферы: {sph}", f"📜 Заметки: {notes}", f"🎖 Знаки: {signs}"]
    if bonus:
        lines.append(f"🎁 Бонусных: {bonus}")
    return "\n".join(lines)


# ==========================================
# 📈 КОМАНДА /стата
# ==========================================
STATS_HEADS = ("/стата", "/стат", "/stats")
PERIOD_WORDS = {
    "сегодня": "today", "сег": "today", "today": "today",
    "вчера": "yesterday",
    "неделя": "week", "неделю": "week", "нед": "week", "week": "week",
    "месяц": "month", "мес": "month", "month": "month",
    "всё": "all", "все": "all", "всегда": "all", "all": "all",
}
SCOPE_WORDS = {"общая", "общую", "общий", "общее", "всех"}
EXTRA_WORDS = {"время", "сброс"}
STATS_USAGE = (
    "ℹ️ Формат: /стата [общая] [сегодня | вчера | неделя | месяц | всё]\n"
    "Примеры: /стата, /стата неделя, /стата общая месяц"
)


def parse_stats_command(clean_text, heads=STATS_HEADS):
    tokens = clean_text.split()
    if not tokens or tokens[0] not in heads:
        return None
    args = tokens[1:]

    cmd = {"scope": "me", "period": "today", "reset": False, "error": False}
    for a in args:
        if a in SCOPE_WORDS:
            cmd["scope"] = "all"
        elif a in PERIOD_WORDS:
            cmd["period"] = PERIOD_WORDS[a]
        elif a == "сброс":
            cmd["reset"] = True
        elif a == "время":
            continue
        else:
            cmd["error"] = True
    return cmd


def handle_stats_command(peer_id, user_id, clean_text):
    cmd = parse_stats_command(clean_text)
    if cmd is None:
        return False

    if cmd["error"]:
        send_msg(peer_id, STATS_USAGE)
        return True

    if cmd["reset"]:
        if not can(user_id, "статсброс"):
            send_msg(peer_id, "⛔ У вас нет доступа к этой команде.")
            return True
        with stats_lock:
            stats[str(peer_id)] = []
            stats_seen[str(peer_id)] = set()
            save_stats()
        send_msg(peer_id, "🗑 Статистика этого чата очищена.")
        return True

    start, end, period_title = period_range(cmd["period"], time.time())
    with stats_lock:
        recs = list(stats.get(str(peer_id), []))
    recs = [
        r for r in recs
        if r["t"] >= start and (end is None or r["t"] < end)
        and (cmd["scope"] == "all" or r["u"] == user_id)
    ]
    scope_title = "Общая" if cmd["scope"] == "all" else "Моя"
    send_msg(peer_id, format_stats(recs, scope_title, period_title))
    return True


# ==========================================
# 💰 КОМАНДА /доход
# ==========================================
INCOME_HEADS = ("/доход", "/income")
INCOME_USAGE = (
    "ℹ️ Формат: /доход [общая] [сегодня | вчера | неделя | месяц | всё]\n"
    "Примеры: /доход, /доход неделя, /доход общая месяц"
)


def format_income(recs, scope_title, period_title):
    """Сколько стоит добытое по ценам лавки, если всё продать."""
    by_grade = [0, 0, 0]
    rows = {}          # (название, грейд) -> [штук, сумма]
    no_price = {}      # (название, грейд) -> штук
    counted = 0
    sph = notes = signs = 0
    with tiers_lock:
        price_map = dict(prices)
        sph_price = sphere_price[0]
    for r in recs:
        sph += r.get("s", 0)
        notes += r.get("n", 0)
        signs += r.get("z", 0)
        items = r.get("i")
        if items is None:
            continue  # старая запись без названий: оценить ресурсы нельзя
        counted += 1
        for key, qty in items.items():
            name, _, gr = key.rpartition("|")
            gr = int(gr)
            p = price_map.get(key)
            if p is None:
                no_price[(name, gr)] = no_price.get((name, gr), 0) + qty
                continue
            by_grade[gr] += p * qty
            row = rows.setdefault((name, gr), [0, 0])
            row[0] += qty
            row[1] += p * qty
    sph_sum = sph * sph_price
    total = sum(by_grade) + sph_sum

    lines = [f"Доход · {scope_title} · {period_title} · если всё продать", ""]
    if not recs:
        lines.append("Сборов пока нет.")
        return "\n".join(lines)
    lines += [f"💰 Всего: {fmt_money(total)}", ""]
    for i in range(3):
        lines.append(f"{GRADE_EMOJI[i]} {fmt_money(by_grade[i])}")
    lines.append(f"📦 Сферы ×{sph}: {fmt_money(sph_sum)}")
    top = sorted(rows.items(), key=lambda kv: -kv[1][1])[:5]
    if top:
        lines += ["", "Больше всего принесли:"]
        for (name, gr), (qty, money) in top:
            lines.append(f"{GRADE_EMOJI[gr]} {name.capitalize()} ×{qty}: {fmt_money(money)}")
    extra = []
    if notes:
        extra.append(f"📜 Заметки: {notes}")
    if signs:
        extra.append(f"🎖 Знаки: {signs}")
    if extra:
        lines += ["", " · ".join(extra) + " (без цены)"]
    if no_price:
        lines += ["", f"❓ Нет цены: {sum(no_price.values())} шт."]
        lines += [f"• {n.capitalize()} {'I' * (g + 1)} ×{q}" for (n, g), q in list(no_price.items())[:5]]
    if counted < len(recs):
        lines += ["", f"ℹ️ Ресурсы оценены по {counted} из {len(recs)} сборов (в старых записях нет названий)."]
    return "\n".join(lines)


def handle_income_command(peer_id, user_id, clean_text):
    cmd = parse_stats_command(clean_text, INCOME_HEADS)
    if cmd is None:
        return False
    if cmd["error"] or cmd["reset"]:
        send_msg(peer_id, INCOME_USAGE)
        return True
    start, end, period_title = period_range(cmd["period"], time.time())
    with stats_lock:
        recs = list(stats.get(str(peer_id), []))
    recs = [
        r for r in recs
        if r["t"] >= start and (end is None or r["t"] < end)
        and (cmd["scope"] == "all" or r["u"] == user_id)
    ]
    scope_title = "Общая" if cmd["scope"] == "all" else "Моя"
    send_msg(peer_id, format_income(recs, scope_title, period_title))
    return True


# ==========================================
# 🏆 КОМАНДА /топ
# ==========================================
_full_cache = {}


def get_full_name(user_id):
    if user_id in _full_cache:
        return _full_cache[user_id]
    name = f"id{user_id}"
    try:
        with api_lock:
            res = vk.users.get(user_ids=user_id)
        if res:
            first = (res[0].get("first_name") or "").strip()
            last = (res[0].get("last_name") or "").strip()
            name = (first + " " + last).strip() or name
    except Exception as e:
        print(f"⚠️ Не удалось получить имя {user_id}: {e}")
        return name
    _full_cache[user_id] = name
    return name


PICK = "\u26cf\ufe0f"  # ⛏️ значок ресурсов
TOP_USAGE = (
    "ℹ️ Топ игроков по ресурсам:\n"
    "/топ — за неделю\n"
    "/топ месяц — за месяц\n"
    "/топ всё — за всё время\n"
    "Ещё: сегодня, вчера"
)
TOP_FILLER = {"за", "время"}
TOP_PERIOD_TITLES = {
    "today": "Сегодня",
    "yesterday": "Вчера",
    "week": "Неделя",
    "month": "Месяц",
    "all": "Всё время",
}
RU_MONTHS = [
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
]
RU_MONTHS_GEN = [
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]


NAME_FIT = 18  # столько символов помещается в строку узкого пузыря сообщения


def short_name(full):
    """Имя и фамилия целиком, если помещаются в строку. Длинные сокращаем: 'Анастасия Вербицкая' -> 'Анастасия В.'."""
    full = " ".join(full.split())
    if len(full) <= NAME_FIT:
        return full
    parts = full.split()
    if len(parts) > 1 and not full.startswith("id"):
        return f"{parts[0][:12]} {parts[1][0]}."
    return full[:NAME_FIT]


def top_rows(peer_id, start, end, limit=10):
    """Топ игроков чата за период: [(имя, всего ресурсов, фиолетовых, материя)].
    Сортировка по общему числу ресурсов, при равенстве по фиолетовым, затем по материи."""
    with stats_lock:
        recs = list(stats.get(str(peer_id), []))
    agg = {}
    for r in recs:
        if r["t"] < start or (end is not None and r["t"] >= end):
            continue
        a = agg.setdefault(r["u"], [0, 0, 0])
        a[0] += sum(r["g"])
        a[1] += r["g"][2]
        a[2] += r.get("mt", 0)
    rows = [(u, tot, vio, mat) for u, (tot, vio, mat) in agg.items() if tot > 0]
    rows.sort(key=lambda x: (-x[1], -x[2], -x[3], x[0]))
    # Имя-ссылка на профиль: подсвечивается, но (при quiet-отправке) никому не приходит уведомление
    return [(f"[id{u}|{short_name(get_full_name(u))}]", tot, vio, mat) for u, tot, vio, mat in rows[:limit]]


def format_top(rows, head):
    """Три строки на игрока, между игроками пустая строка:
    Иван Иванов
    🥇 ⛏️ 200 · 🟣 20
    🔮 Материя: 45"""
    lines = [head, ""]
    if not rows:
        lines.append("Пока нет ресурсов.")
        return "\n".join(lines)
    medals = ["🥇", "🥈", "🥉"]
    for i, (name, tot, vio, mat) in enumerate(rows):
        mark = medals[i] if i < 3 else f"{i + 1}."
        if i:
            lines.append("")
        lines.append(name)
        lines.append(f"{mark} {PICK} {tot} · 🟣 {vio}")
        lines.append(f"🔮 Материя: {mat}")
    return "\n".join(lines)


def handle_top_command(peer_id, user_id, clean_text):
    tokens = clean_text.split()
    if not tokens or tokens[0] not in ("/топ", "/top"):
        return False
    args = [a for a in tokens[1:] if a not in TOP_FILLER]

    period = "week"
    for a in args:
        if a in PERIOD_WORDS:
            period = PERIOD_WORDS[a]
        else:
            send_msg(peer_id, TOP_USAGE)
            return True

    start, end, _ = period_range(period, time.time())
    rows = top_rows(peer_id, start, end)
    send_msg(peer_id, format_top(rows, f"Топ игроков · {TOP_PERIOD_TITLES[period]}"), quiet=True)
    return True


def week_range_title(monday):
    sunday = monday + timedelta(days=6)
    if monday.month == sunday.month:
        return f"{monday.day}–{sunday.day} {RU_MONTHS_GEN[sunday.month - 1]}"
    return (
        f"{monday.day} {RU_MONTHS_GEN[monday.month - 1]} – "
        f"{sunday.day} {RU_MONTHS_GEN[sunday.month - 1]}"
    )


def send_period_top(start, end, head, footer):
    """Шлёт итоги периода в чаты, где за него были сборы. True, если отправлено или слать некуда."""
    sent_any = failed = False
    for pid in TOP_PEER_IDS:
        rows = top_rows(pid, start, end)
        if not rows:
            continue
        if send_msg(pid, format_top(rows, head) + "\n\n" + footer, quiet=True):
            sent_any = True
        else:
            failed = True
    return sent_any or not failed


def post_period_tops(now=None):
    """С воскресенья на понедельник присылает итоги недели, 1-го числа итоги месяца (по Москве).
    Какой период уже отправлен, помнит в файле, поэтому перезапуск не даёт дублей.
    При самом первом запуске ничего задним числом не шлёт."""
    now = time.time() if now is None else now
    today = datetime.fromtimestamp(now, MSK).replace(hour=0, minute=0, second=0, microsecond=0)
    this_monday = today - timedelta(days=today.weekday())
    prev_monday = this_monday - timedelta(days=7)
    this_month = today.replace(day=1)
    prev_month = (this_month - timedelta(days=1)).replace(day=1)

    jobs = [
        (
            "week",
            prev_monday.date().isoformat(),
            prev_monday.timestamp(),
            this_monday.timestamp(),
            f"Топ недели · {week_range_title(prev_monday)}",
            "🔄 Новая неделя — счётчик с нуля.",
        ),
        (
            "month",
            prev_month.strftime("%Y-%m"),
            prev_month.timestamp(),
            this_month.timestamp(),
            f"Топ месяца · {RU_MONTHS[prev_month.month - 1]}",
            "🔄 Новый месяц — счётчик с нуля.",
        ),
    ]
    for kind, key, start, end, head, footer in jobs:
        with stats_lock:
            last = posted.get(kind)
            if last is None:
                posted[kind] = key
                save_stats()
                continue
            if last == key:
                continue
        st = _post_state.get(kind)
        if st and now < st["next"]:
            continue

        if send_period_top(start, end, head, footer):
            with stats_lock:
                posted[kind] = key
                save_stats()
            _post_state.pop(kind, None)
        else:
            tries = (st["tries"] if st else 0) + 1
            if tries >= 5:
                with stats_lock:
                    posted[kind] = key
                    save_stats()
                _post_state.pop(kind, None)
            else:
                _post_state[kind] = {"tries": tries, "next": now + 60}


# ==========================================
# 📖 КОМАНДА /помощь
# ==========================================
HELP_USER = (
    "📖 Команды\n"
    "\n"
    "Пересылайте сюда сообщения от Атраксиса: бот сам запишет ресурсы, "
    "поставит таймер на босса и исследование и удалит ваше сообщение. "
    "Если приписать подпись или переслать вместе с логом начала сбора, сообщение останется.\n\n"
    "👥 /состав — кто админ и модераторы\n"
    "📊 /стата [общая] [сегодня | вчера | неделя | месяц | всё] — статистика сборов\n"
    "💰 /доход [общая] [сегодня | вчера | неделя | месяц | всё] — сколько стоит добытое, если всё продать\n"
    "🏆 /топ — топ по ресурсам за неделю, /топ месяц, /топ всё (за всё время)\n"
    "⏳ /таймеры — ваши активные таймеры\n"
    "⏰ /таймер 45м кузница — свой таймер (45м, 1ч30м, 90)\n"
    "🗑 /отмена [босс | исследование | свои] — отменить таймеры\n"
    "🧬 Жетон: бот сам ответит на выданный в чате (или на пересланный), напишет, сколько родных статов добавилось с прошлого раза и сколько осталось до капа\n"
    "🔐 Терминал с шифром просто перешлите сюда: бот пришлёт ответ и через минуту всё удалит\n"
    "📜 /статус — сколько рун собрано\n"
    "🏛 /алтарь — кто вносил руны в этот и в прошлый алтарь\n"
    "💸 Вскрыли алтарь? Перешлите сюда лог «Ритуал завершён»: бот посчитает награды и выплаты за руны\n"
    "🏓 /пинг — проверить, что бот жив"
)

HELP_ADMIN = (
    "🛠 Админ-команды\n"
    "\n"
    "🧽 дел — ответом на чужое сообщение: бот удалит его и вашу команду (нужны права админа беседы)\n"
    "💾 /код — все собранные коды рун\n"
    "🏺 /награда Фрейм познания 190000 — цена награды алтаря (можно списком, по строке на фрейм), /награды — список цен\n"
    "🏺 Цены магазина: перешлите сюда сообщения «Фрейм … × 1 / Покупка/продажа», бот обновит цены сам\n"
    "➕ /add <аспект> <код> — внести руну вручную\n"
    "➖ /удалить <аспект> — удалить одну руну\n"
    "🗑 /очистить — очистить базу рун\n"
    "🔐 /шифр+ <слово> — добавить слово в словарь шифра, /шифр- <слово> — убрать выученное\n"
    "⚔️ /война — показать напоминание про Фракционную войну (без тега)\n"
    "🧱 /тир — ресурсы без тира, /тир Название 3 — записать тир (списком: по строке на ресурс)\n"
    "💰 /цены + список лавки — обновить цены, /цена Название II 9300 — одна цена, /цена сфера 13000\n"
    "📢 /все <текст> — рассылка во все рабочие чаты\n"
    "🧹 /стата сброс — очистить статистику этого чата\n"
    "🔎 /кто — перешлите сообщение с этой командой, бот покажет его from_id\n"
    "🧹 /стереть — полностью стереть данные игрока (статистика, таймеры, жетон), блокировка остаётся\n"
    "👥 /роли — роли; /права — кто что может; /роль — управление (создать, дать, выдать…)\n"
    "💾 /бэкап — прислать бэкап данных (роли, блокировки, цены, тиры, слова шифра) в тестовый чат\n"
    "🔇 /мут 20 минут (или 2 часа), /размут, /муты — заглушить игрока: бот удаляет его сообщения\n"
    "👢 /кик или «!пошёл на хуй» (с «!» или «/») — убрать игрока из беседы (ответом на его сообщение или по id)\n"
    "🚫 /бан, /разбан, /баны — заблокировать игрока (ответом на его сообщение или по id): рунами пользоваться можно, но без выплат, всё остальное закрыто\n"
    "🆔 /id — ID этого чата"
)


def handle_help_command(peer_id, user_id, clean_text):
    tokens = clean_text.split()
    if not tokens:
        return False
    head = tokens[0]
    if head in ("/админ", "/адм"):
        admin = True
    elif head in ("/помощь", "/help", "/команды", "/хелп"):
        admin = len(tokens) > 1 and tokens[1].startswith("адм")
    else:
        return False

    if admin and not can(user_id, "помощь_адм"):
        send_msg(peer_id, "⛔ У вас нет доступа к этой команде.")
        return True
    send_msg(peer_id, HELP_ADMIN if admin else HELP_USER)
    return True


# ==========================================
# ⏳ ТАЙМЕРЫ (БОСС / ИССЛЕДОВАНИЕ)
# ==========================================
def timer_kind(text):
    low = text.lower()
    # Удар по колоссу («Урон по колоссу… Следующая атака через 1м») таймера не получает:
    # часовой таймер только на удар по мировому боссу.
    if "следующая атака" in low and "по колосс" not in low:
        return "boss"
    if "следующее исследование" in low:
        return "research"
    return None


def set_timer(peer_id, user_id, kind, start, name):
    """Ставит таймер. Возвращает (статус, время срабатывания).
    Статусы: new, dupe (такое сообщение уже учтено), expired (час уже прошёл)."""
    now = time.time()
    due = start + TIMER_SECONDS
    with timers_lock:
        existing = None
        for t in timers:
            if t["peer"] == peer_id and t["user"] == user_id and t["kind"] == kind:
                existing = t
                break
        if existing and start <= existing["start"]:
            return "dupe", existing["due"]
        if existing:
            timers.remove(existing)
        if due <= now:
            save_timers()
            return "expired", due
        timers.append({
            "peer": peer_id,
            "user": user_id,
            "kind": kind,
            "start": start,
            "due": due,
            "name": name,
        })
        save_timers()
    return "new", due


RE_DUR = re.compile(r"(\d+)\s*([чмсhms])[а-яёa-z]*")
UNIT_WORD = re.compile(r"^(ч|час\w*|м|мин\w*|сек\w*|h|hr|hour\w*|m|min\w*|sec\w*)$")
TIMER_USAGE = (
    "ℹ️ Формат: /таймер <время> [подпись]\n"
    "Время: 45м, 1ч30м, 2ч, 90 (минуты), 1:30\n"
    "Пример: /таймер 45м кузница"
)


def fmt_dur(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    parts = []
    if h:
        parts.append(f"{h}ч")
    if m:
        parts.append(f"{m}м")
    if s and not h:
        parts.append(f"{s}с")
    return " ".join(parts) or "0с"


def parse_duration_token(tok):
    """'45м', '1ч30м', '90' (минуты), '1:30' -> секунды, иначе None."""
    tok = tok.strip().lower()
    if not tok:
        return None
    if tok.isdigit():
        return int(tok) * 60
    m = re.fullmatch(r"(\d+):(\d{2})", tok)
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60
    pos = total = 0
    found = False
    for m in RE_DUR.finditer(tok):
        if m.start() != pos:
            return None
        n, u = int(m.group(1)), m.group(2)
        total += n * (3600 if u in "чh" else 60 if u in "мm" else 1)
        pos = m.end()
        found = True
    return total if found and pos == len(tok) else None


def merge_duration_args(args):
    """'5 минут' -> '5минут', '1ч 30 мин' -> '1ч', '30мин'. Одиночное «с» секундой не считается."""
    out = []
    i = 0
    while i < len(args):
        a = args[i]
        if a.isdigit() and i + 1 < len(args) and UNIT_WORD.match(args[i + 1].lower()):
            out.append(a + args[i + 1])
            i += 2
        else:
            out.append(a)
            i += 1
    return out


def timer_title(t):
    if t["kind"] == "custom":
        return f"⏰ {t.get('label') or 'Таймер'}"
    info = KINDS[t["kind"]]
    return f"{info['icon']} {info['title']}"


def handle_custom_timer(peer_id, user_id, text):
    args = merge_duration_args(text.split()[1:])
    total = None
    i = 0
    while i < len(args):
        tok = args[i].lower()
        if i > 0 and (tok.isdigit() or ":" in tok):
            break
        sec = parse_duration_token(tok)
        if sec is None:
            break
        total = (total or 0) + sec
        i += 1

    if total is None:
        send_msg(peer_id, TIMER_USAGE)
        return True
    if total < CUSTOM_MIN:
        send_msg(peer_id, f"⚠️ Минимальное время таймера — {CUSTOM_MIN} секунд.")
        return True
    if total > CUSTOM_MAX:
        send_msg(peer_id, "⚠️ Максимальное время таймера — 24 часа.")
        return True

    label = " ".join(args[i:]).strip()[:60]
    now = time.time()
    name = get_name(user_id)
    with timers_lock:
        mine = [
            t for t in timers
            if t["peer"] == peer_id and t["user"] == user_id and t["kind"] == "custom"
        ]
        if len(mine) >= CUSTOM_LIMIT:
            full = True
        else:
            full = False
            timers.append({
                "peer": peer_id,
                "user": user_id,
                "kind": "custom",
                "start": now,
                "due": now + total,
                "name": name,
                "label": label,
            })
            save_timers()
    if full:
        mid = send_msg(
            peer_id,
            f"⚠️ {name}, у вас уже {CUSTOM_LIMIT} своих таймеров. Освободите место: /отмена свои",
        )
        schedule_delete(mid, WARNING_TTL)
        return True

    what = f" «{label}»" if label else ""
    mid = send_msg(
        peer_id,
        f"⏰ {name}, таймер{what} на {fmt_dur(total)}. Напомню в {hhmm(now + total)}.",
    )
    schedule_delete(mid, NOTICE_TTL)
    return True


def handle_timer_commands(peer_id, user_id, clean_text, text=None):
    tokens = clean_text.split()
    if not tokens:
        return False
    head = tokens[0]
    text = text if text is not None else clean_text

    if head in ("/таймеры", "/timers"):
        now = time.time()
        with timers_lock:
            mine = [t for t in timers if t["peer"] == peer_id and t["user"] == user_id]
        if not mine:
            send_msg(peer_id, "⏳ У вас нет активных таймеров.")
            return True
        lines = ["Ваши активные таймеры:"]
        for t in sorted(mine, key=lambda x: x["due"]):
            lines.append(
                f"{timer_title(t)} · {hhmm(t['due'])} "
                f"({fmt_left(t['due'] - now)})"
            )
        send_msg(peer_id, "\n".join(lines))
        return True

    if head in ("/таймер", "/timer"):
        return handle_custom_timer(peer_id, user_id, text)

    if head in ("/отмена", "/cancel"):
        want = None
        if len(tokens) > 1:
            if tokens[1].startswith("бос"):
                want = "boss"
            elif tokens[1].startswith("исслед"):
                want = "research"
            elif tokens[1].startswith(("сво", "мои", "тайм")):
                want = "custom"
        with timers_lock:
            before = len(timers)
            timers[:] = [
                t for t in timers
                if not (
                    t["peer"] == peer_id and t["user"] == user_id
                    and (want is None or t["kind"] == want)
                )
            ]
            removed = before - len(timers)
            if removed:
                save_timers()
        send_msg(peer_id, f"🗑 Отменено таймеров: {removed}")
        return True

    return False


# ==========================================
# ⚔️ НАПОМИНАНИЕ: КОНЕЦ ФРАКЦИОННОЙ ВОЙНЫ
# ==========================================
WAR_TEXT = (
    "@all ⚔️ ФРАКЦИОННАЯ ВОЙНА: ПОСЛЕДНИЙ ДЕНЬ!\n\n"
    "Сегодня ночью, с пятницы на субботу, событие сбрасывается.\n"
    "Успейте до конца дня:\n\n"
    "🛒 выкупить нужные товары в магазине\n"
    "🚩 разместить знамёна на локациях\n"
    "💎 сдать кристалл накопления\n\n"
    "Завтра уже новая неделя, так что не забудьте сделать всё сегодня ⏳"
)
WAR_TEXT_LAST = (
    "@all ⏳ Фракционная война заканчивается совсем скоро!\n\n"
    "Если ещё не выкупили товары, не разместили знамёна на локациях "
    "и не сдали кристалл накопления, самое время."
)


def post_war_reminder(now=None):
    """В пятницу в заданное время (по Москве) тегает всех в рабочих чатах. Что уже отправлено, помнит
    в файле, поэтому перезапуск не даёт дублей."""
    if not WAR_REMINDER:
        return
    now = time.time() if now is None else now
    dt = datetime.fromtimestamp(now, MSK)
    if dt.weekday() != WAR_REMINDER_WEEKDAY:
        return
    for i, hm in enumerate(WAR_REMINDER_TIMES):
        try:
            h, m = (int(x) for x in hm.split(":"))
            slot_dt = dt.replace(hour=h, minute=m, second=0, microsecond=0)
        except ValueError:
            continue
        if not 0 <= now - slot_dt.timestamp() <= WAR_REMINDER_GRACE:
            continue
        slot = slot_dt.strftime("%Y-%m-%d %H:%M")
        with stats_lock:
            if slot in posted.get("war", []):
                continue
        retry_at = _post_state.get("war " + slot)
        if retry_at and now < retry_at:
            continue
        text = WAR_TEXT if i == 0 else WAR_TEXT_LAST
        sent_any = False
        for pid in WAR_REMINDER_PEERS:
            if send_msg(pid, text):
                sent_any = True
        if sent_any or not WAR_REMINDER_PEERS:
            with stats_lock:
                done = posted.setdefault("war", [])
                done.append(slot)
                del done[:-10]
                save_stats()
            _post_state.pop("war " + slot, None)
            print(f"⚔️ Напоминание про Фракционную войну отправлено ({slot})")
        else:
            _post_state["war " + slot] = now + 60


def handle_war_command(peer_id, user_id, clean_text):
    """/война (админ): показать текст напоминания в этом чате, без тега."""
    if clean_text.strip() not in ("/война", "/war"):
        return False
    if not can(user_id, "война"):
        send_msg(peer_id, "⛔ У вас нет доступа к этой команде.")
        return True
    when = ", ".join(WAR_REMINDER_TIMES) or "не задано"
    send_msg(
        peer_id,
        "👀 Так будет выглядеть напоминание (без тега, это просмотр):\n\n"
        + WAR_TEXT.replace("@all ", "", 1)
        + f"\n\nОтправка: по пятницам в {when} (МСК)."
        + ("" if WAR_REMINDER else "\n⚠️ Сейчас оно выключено (WAR_REMINDER = False)."),
    )
    return True


def scheduler_tick(now=None):
    """Один проход планировщика: срабатывают таймеры и удаляются старые сообщения бота."""
    now = time.time() if now is None else now
    backup_tick(now)

    due = []
    with timers_lock:
        keep = []
        for t in timers:
            (due if t["due"] <= now else keep).append(t)
        if due:
            timers[:] = keep
            save_timers()

    for t in due:
        if now - t["due"] > TIMER_STALE:
            continue
        who = f"[id{t['user']}|{t.get('name') or 'игрок'}]"
        if t["kind"] == "custom":
            label = t.get("label") or ""
            text = f"⏰ {who}, время вышло" + (f": {label}!" if label else "!")
        else:
            info = KINDS.get(t["kind"])
            if info is None:
                continue
            text = f"{who}, {info['remind']}"
        mid = send_msg(t["peer"], text)
        if mid:
            schedule_delete(mid, REMINDER_TTL, now)
        elif t.get("tries", 0) < 3:
            t["tries"] = t.get("tries", 0) + 1
            t["due"] = now + 15
            with timers_lock:
                timers.append(t)
                save_timers()

    ready = []
    with timers_lock:
        keep = []
        for d in deletions:
            (ready if d["at"] <= now else keep).append(d)
        if ready:
            deletions[:] = keep
            save_timers()
    for d in ready:
        delete_msg(d["mid"])

    try:
        post_period_tops(now)
    except Exception:
        print("⚠️ Ошибка публикации итогов:")
        traceback.print_exc()

    try:
        post_war_reminder(now)
    except Exception:
        print("⚠️ Ошибка напоминания про Фракционную войну:")
        traceback.print_exc()


def scheduler_loop():
    while True:
        try:
            scheduler_tick()
        except Exception:
            print("⚠️ Ошибка планировщика:")
            traceback.print_exc()
        time.sleep(2)


# ==========================================
# 📦 ОБРАБОТКА ПЕРЕСЛАННЫХ СООБЩЕНИЙ ИГРЫ (СБОРЫ И ТАЙМЕРЫ)
# ==========================================
def process_game_forwards(msg, peer_id, user_id, fwd_messages):
    """Обрабатывает пачку пересланных сообщений Атраксиса: сборы и таймеры.
    Возвращает True, если в сообщении было что-то распознано."""
    now = time.time()
    new_recs = []
    timer_events = []
    unparsed = 0
    recognized = False
    has_start = False

    for fwd in fwd_messages:
        if fwd.get("from_id") != ATRAXIS_ID:
            continue
        ftext = fwd.get("text") or ""
        fdate = int(fwd.get("date") or now)

        g = parse_gather(ftext)
        if g is not None:
            recognized = True
            if not g["ok"]:
                unparsed += 1
                continue
            new_recs.append({
                "k": make_key(user_id, fdate, ftext),
                "u": user_id,
                "t": fdate,
                "m": g["mode"],
                "g": g["g"],
                "bg": g["bg"],
                "s": g["s"],
                "bs": g["bs"],
                "n": g["n"],
                "z": g["z"],
                "mt": g["mt"],
                "i": g["items"],
            })
            continue

        kind = timer_kind(ftext)
        if kind:
            recognized = True
            timer_events.append((kind, fdate))
            continue

        if is_gather_start(ftext):
            has_start = True  # лог начала сбора: сам по себе ничего не значит, но и удалять его не нужно

    if not recognized:
        return False

    added, dupes = add_stat_records(peer_id, new_recs)
    name = get_name(user_id)

    notices = []   # короткие пометки без тега, исчезают через несколько секунд
    tagged = []    # сообщения с тегом (должны прийти уведомлением и повисеть)

    if added:
        text_ok = fmt_recorded(name, added)
        if dupes:
            text_ok += f"\n(уже было: {dupes})"
        notices.append(text_ok)
    elif dupes:
        notices.append(f"ℹ️ {name}, это уже учтено ({dupes})")
    if unparsed:
        notices.append(f"⚠️ Не смог разобрать сообщений: {unparsed}. Они остались в чате.")

    for kind, fdate in timer_events:
        info = KINDS[kind]
        status, due = set_timer(peer_id, user_id, kind, fdate, name)
        if status == "new":
            notices.append(f"{info['icon']} {name}, {info['logged']}. Напомню в {hhmm(due)}.")
        elif status == "dupe":
            notices.append(f"ℹ️ {name}, этот таймер уже стоит (в {hhmm(due)}).")
        else:
            tagged.append(f"{info['icon']} [id{user_id}|{name}], час уже прошёл — {info['late']}!")

    if notices:
        mid = send_msg(peer_id, "\n\n".join(notices))
        schedule_delete(mid, WARNING_TTL if unparsed else NOTICE_TTL)

    for line in tagged:
        mid = send_msg(peer_id, line)
        schedule_delete(mid, REMINDER_TTL)

    # Своё пересланное сообщение удаляем только если оно «голое»: без подписи, без лога начала сбора
    # и всё разобрано. Иначе сообщение остаётся (хвастаемся), но сбор всё равно записан.
    has_caption = bool((msg.get("text") or "").strip())
    if unparsed == 0 and not has_caption and not has_start:
        delete_msg(msg.get("id"))
    return True


# ==========================================
# 🔐 ШИФР ЦЕЗАРЯ (ТЕРМИНАЛ ИИ АВРОРЫ)
# ==========================================
# Как работает. Аврора в личке с Атраксисом присылает «Зашифрована фраза: «пёпэк»». Алфавит из 33 букв
# (с ё), сдвиг от 1 до 32 в любую сторону (сдвиг вперёд на k = сдвиг назад на 33-k, поэтому перебираем
# все 33 варианта). Дальше бот ищет настоящее слово по очереди так:
#   1) среди вариантов ответа (кнопки клавиатуры или строки под текстом), если они есть;
#   2) в словаре (встроенный список + слова, которые бот выучил после «Расшифровка верна»), с учётом
#      окончаний: «архив» и «архивы», «звезда» и «звёзды» считаются одним словом;
#   3) по «звучанию» (буквенные пары, обученные на словаре). Так бот отвечает, только если очень уверен.
# Если не уверен, ответ в игру НЕ отправляется, а CIPHER_NOTIFY_ID получает лучшие варианты.
CIPHER_ALPHA = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
CIPHER_N = len(CIPHER_ALPHA)
_C_IDX = {c: i for i, c in enumerate(CIPHER_ALPHA)}
_C_VOWELS = set("аеёиоуыэюя")
_C_ENDINGS = sorted(
    ["ами", "ями", "ов", "ев", "ей", "ом", "ем", "ам", "ям", "ах", "ях", "ою", "ею", "ые", "ие",
     "ых", "их", "ий", "ый", "ой", "ая", "яя", "ое", "ее", "ую", "юю", "ы", "и", "а", "я", "у",
     "ю", "е", "о", "ь", "й"],
    key=len, reverse=True,
)
_C_FREQ = {
    "о": 10.97, "е": 8.45, "а": 8.01, "и": 7.35, "н": 6.70, "т": 6.26, "с": 5.47, "р": 4.73,
    "в": 4.54, "л": 4.34, "к": 3.49, "м": 3.21, "д": 2.98, "п": 2.81, "у": 2.62, "я": 2.01,
    "ы": 1.90, "ь": 1.74, "г": 1.69, "з": 1.65, "б": 1.59, "ч": 1.45, "й": 1.21, "х": 0.97,
    "ж": 0.94, "ш": 0.72, "ю": 0.64, "ц": 0.49, "щ": 0.36, "э": 0.33, "ф": 0.26, "ъ": 0.04,
    "ё": 0.25,
}
_C_UNI = {c: math.log(f / 3.03) for c, f in _C_FREQ.items()}
_C_BIGRAMS = set(
    "ст но то на ен ов ни ра во ко не по ор ро ть ли ал ре ер ан ат от ел ти ка ий ри ва ин ес ол "
    "ис ие ль ла ик ем да ча ны ых ам ог ом ту ск ак ус ур ци он ия ир ит ап ар ос ей ки ед ож те "
    "му ве ше нн тр пр пе ое ая ый ой ма ме ми мо ну".split()
)

# Слова, которые реально встречались в игре. Дописывайте новые сюда (или командой /шифр+ в чате).
# Достаточно одной формы: «архивы» покрывает и «архив», «парсек» покрывает «парсеки».
CIPHER_GAME_WORDS = """
доступ луна парсек архивы масса пламя поле сетка черт ядро вирус титан мрак пульт модуль
полёт космос орбита
"""

# Необязательно: если на сервере стоит pymorphy3 (pip install pymorphy3 pymorphy3-dicts-ru),
# бот узнаёт настоящие русские существительные и без словаря. Без библиотеки этот шаг пропускается.
try:
    import pymorphy3
    _c_morph = pymorphy3.MorphAnalyzer()
except Exception:
    _c_morph = None

# Встроенный словарь (имена существительные и прилагательные в начальной форме).
# Можно спокойно дописывать свои слова: через пробел или с новой строки.
CIPHER_SEED_WORDS = """
авангард аврора агент агрегат адаптер азот акула алгоритм аллея алмаз алмазы алтарь альянс амбар
ангар андроид антенна антиматерия аппарат арена армия артефакт архив архивы аспект атака атом аура
аэродром база балка баррикада бастион батарея башни башня бесконечность бетон биомасса бита блок
болото бомба бронеплита броня бумага бункер буря бусина бутылка вагон вакуум вакцина вектор вентиль
вестник ветер вечность вилка вирус вихрь вишня вода воздух воин волк волна вопрос ворон ворота
восточный время вспышка высота выстрел вышка вьюга газета галактика гараж гарнизон гвоздь гелий
генератор гильза глина гнездо голем голограмма голос гора горн город гранат граница гром груша гряда
гусеница датчик дверь двигатель действие демон дерево детектор диапазон диск добыча дождь доклад
долина дорога доспех дракон дрейф дрон дроны дуга дым железо жетон жидкий жидкость жизнь жила жрец
жук журнал забвение заброшка завод загадка заглушка задание задача залив замки замок западный запас
заряд засада защита защёлка заяц звезда звено зверь звёзды здоровье земля зенит зеркало зерно змея
знак знание золото зона иглу излучение изумруд икона иллюзия имплант импульс инженер инструмент
интерфейс инфекция искра испытание источник кабели кабель кабина калибр камень камни канал канистра
каньон капитан капсула капуста карантин каркас карта картофель каталог катушка квадрат кварц киборг
кинжал клетка климат клинок клуб ключ ключи книга кнопка кнут код колба колесо колонист колонна
колосс командир комета компас конвой контейнер контроль контур копьё корабли корабль корень корпус
косяк кошка кран кратер крепость кристалл кристаллы кровать крыло кубок кузница купол курс лабиринт
лаборатория лавина лагерь лампа ландшафт лента лес линза линия лиса литий лифт ловкость ловушка
ложка локатор лось лук люк лёгкий лёд маг магистраль магнит мантия маршрут маска масло мастерская
материал маяк маяки маятник медведь медик медь мембрана металл метеорит механизм механик меч мина
минерал миссия мишень многоножка модификатор модуль молекула молния молоко молот монета монстр
монстры морковь мост мотор муравей мусор мутант мутация муфта мышь набор навигатор навык наноробот
наследие насос недра нефть нить новичок нож нуль обелиск обломок оболочка образец обрыв объект объём
огонь огурец окно олень оптика опыт орбита оружейная оружие орёл осколок остров острый ответ отряд
охотник охотники охрана очаг очищение палуба память панели панель паника пароль парус пассажир паук
пепел перевал передатчик периметр перо перчатки песок пещера пещеры пилон пилот письмо плазма пламя
планета планеты плащ плита пломба плоскость плотина площадка поверхность погрузчик подвал подземелье
подъезд поле полигон помидор порох порт портал порядок посох пост поток потолок предмет привод
призрак призраки приманка прицел пробирка провод провода проводник прожектор пропасть пространство
протез протокол процессор прыжок пулемёт пульт пункт пустошь пустыня пыль работа равнина радар
радары радиация разведчик раздел разлом разум ракета рана расселина реагент реактор реакторы ребро
регулятор резерв река реликвия рельеф ремень ресурс решение риф робот роботы рой рубеж рубин рубины
руда руды руна ручей рыцарь рычаг сад самолёт сапоги сапфир сварка свекла свет светлый свиток связь
северный секрет сектор семья семя сенсор сенсоры серверная серебро сетка сигнал сигналы сила символ
синтез система скала скафандр склад склон скорость след слива слиток смерть смесь снаряд снег собака
собор сова солдат сосуд спираль спора спутник средство стабильность сталь станции станция статья
ствол стелла стена стержень стол страж стрела стрелок струна стул ступень субстрат сундук сфера
схема схрон счётчик съёмка таблетка таймер тайна тайник танк тарелка твёрдый тень терминал терраса
тигель титан титаны токсин тоннель топливник топливо топор торговец торпеда трава тревога труба
туман туманность туннель турбина турель тьма тяжёлый тёмный угол уголь удача узел улей улика
ультиматум упаковка уровень урон усилитель установка учёный ущелье фабрика фараон фермент фильтр
флаг флот фонарь формула форпост фрагмент фронт хаос хижина хищник хлеб храм хранилище хребет
хрупкий цвет цель центр цепь цех цикл цирк цистерна часы чаша чашка чаща червь чертёж чип чудак
чудовище шаблон шахта шахты шестерня шип шифратор шкала шкаф шлем шлюз шнур шпиль штаб шторм штурм
щель щит щука щётка эвакуация экзамен экран экраны эксперимент электрон эмблема эмиттер энергия
энциклопедия эпицентр эпоха эскадра этаж этап эфир эхо юбка юг южный юла юнит яблоко яд ядро якорь
яма янтари янтарь ящик ёж ёлка
"""

_C_WORD_RE = re.compile(r"[а-яё]+")
_cipher_lock = threading.RLock()
_cipher_state = {"known": set(), "stems": set(), "scorer": None, "learned": []}
_cipher_pending = {}   # {peer_id: {"answer": ..., "words": [...], "at": ...}} ответ ждёт вердикта игры
_cipher_seen = []      # id уже обработанных сообщений терминала


def _c_shift(text, k):
    """Сдвиг каждой буквы вперёд на k по 33-буквенному алфавиту. Остальные символы не трогаем."""
    return "".join(
        CIPHER_ALPHA[(_C_IDX[c] + k) % CIPHER_N] if c in _C_IDX else c for c in text
    )


def _c_shift_label(k):
    if k == 0:
        return "без сдвига"
    return f"+{k}" if k <= CIPHER_N // 2 else f"−{CIPHER_N - k}"


def _c_fold(w):
    return w.replace("ё", "е")


def cipher_stem(w):
    """Слово без окончания: «архивы» и «архив» дают одну основу, «звёзды» и «звезда» тоже."""
    w = _c_fold(w)
    for e in _C_ENDINGS:
        if w.endswith(e) and len(w) - len(e) >= 3:
            return w[: -len(e)]
    return w


def _c_rules(w):
    """Очки «русскости» слова по правилам и число грубых нарушений (ыы, ьь, жы, 4 согласных подряд…)."""
    n = len(w)
    if not n:
        return 0.0, 0
    bad = 0
    sc = 0.0
    vow = sum(1 for c in w if c in _C_VOWELS)
    for c in w:
        sc += _C_UNI.get(c, -3.0)
    if w[0] in "ъыь":
        bad += 1
    if n >= 3 and vow == 0:
        bad += 1
    run_c = run_v = 0
    for i, c in enumerate(w):
        prev = w[i - 1] if i else ""
        nxt = w[i + 1] if i + 1 < n else ""
        if c in _C_VOWELS:
            run_v += 1
            run_c = 0
        elif c in "ьъ":
            run_c = run_v = 0
        else:
            run_c += 1
            run_v = 0
        if run_c >= 4 or run_v >= 4:
            bad += 1
        if c == "ь" and (prev in _C_VOWELS or prev in ("й", "ь", "ъ")):
            bad += 1
        if c == "ъ" and (nxt not in ("е", "ё", "ю", "я") or prev in _C_VOWELS):
            bad += 1
        if c in "ыяю" and prev in "жшчщ":
            bad += 1
        if c == "ы" and prev in "гкх":
            bad += 1
        if prev == c and c in "ыьъэюяё":
            bad += 1
        if c == "й" and prev and prev not in _C_VOWELS:
            bad += 1
        if prev and (prev + c) in _C_BIGRAMS:
            sc += 0.9
    ratio = vow / n
    if n >= 4 and (ratio < 0.2 or ratio > 0.75):
        bad += 1
    return sc - 6 * bad, bad


def _c_make_scorer(words):
    """Обучает модель буквенных пар и троек на словаре. Возвращает функцию слово -> (очки, нарушения)."""
    big, ctx, tri, tctx = Counter(), Counter(), Counter(), Counter()
    for w in words:
        s = "^" + w + "$"
        for a, b in zip(s, s[1:]):
            big[(a, b)] += 1
            ctx[a] += 1
        for a, b, c in zip(s, s[1:], s[2:]):
            tri[(a, b, c)] += 1
            tctx[(a, b)] += 1
    size = CIPHER_N + 1

    def score(w):
        s = "^" + w + "$"
        lp = 0.0
        for a, b, c in zip(s, s[1:], s[2:]):
            p2 = (big[(b, c)] + 0.3) / (ctx[b] + 0.3 * size)
            p3 = (tri[(a, b, c)] + 1.5 * p2) / (tctx[(a, b)] + 1.5)
            lp += math.log(p3)
        rs, bad = _c_rules(w)
        return lp + 0.25 * rs, bad

    return score


def _c_rebuild():
    """Пересобирает словарь и модель (после запуска и после каждого выученного слова)."""
    with _cipher_lock:
        words = (
            set(_C_WORD_RE.findall(CIPHER_SEED_WORDS.lower()))
            | set(_C_WORD_RE.findall(CIPHER_GAME_WORDS.lower()))
            | set(_cipher_state["learned"])
        )
        _cipher_state["known"] = {_c_fold(w) for w in words}
        _cipher_state["stems"] = {cipher_stem(w) for w in words if len(cipher_stem(w)) >= 4}
        _cipher_state["scorer"] = _c_make_scorer([w for w in words if len(w) >= 3])


def load_cipher_words():
    raw = _load_json(CIPHER_WORDS_FILE, {})
    with _cipher_lock:
        _cipher_state["learned"] = [w for w in raw.get("words", []) if isinstance(w, str)]
    _c_rebuild()


def learn_cipher_words(words):
    """Добавляет слова в выученные. Возвращает, сколько действительно новых."""
    added = 0
    with _cipher_lock:
        for w in words:
            w = w.lower().strip()
            if len(w) < 3 or not _C_WORD_RE.fullmatch(w):
                continue
            if _c_fold(w) in _cipher_state["known"]:
                continue
            _cipher_state["learned"].append(w)
            _cipher_state["known"].add(_c_fold(w))
            added += 1
        if added:
            _save_json(CIPHER_WORDS_FILE, {"words": _cipher_state["learned"]})
    if added:
        _c_rebuild()
    return added


def forget_cipher_words(words):
    removed = 0
    with _cipher_lock:
        for w in words:
            w = w.lower().strip()
            if w in _cipher_state["learned"]:
                _cipher_state["learned"].remove(w)
                removed += 1
        if removed:
            _save_json(CIPHER_WORDS_FILE, {"words": _cipher_state["learned"]})
    if removed:
        _c_rebuild()
    return removed


def _c_known_level(w):
    """2: слово есть в словаре, 1: есть с другим окончанием (мн. число, падеж), 0: неизвестно."""
    wf = _c_fold(w)
    with _cipher_lock:
        if wf in _cipher_state["known"]:
            return 2
        s = cipher_stem(wf)
        if len(s) >= 4 and s in _cipher_state["stems"]:
            return 1
    return 0


def _c_is_noun(w):
    """Настоящее русское существительное в именительном падеже (ед. или мн. число). Нужен pymorphy3."""
    if _c_morph is None or len(w) < 3:
        return False
    for p in _c_morph.parse(w):
        single = p.tag.number == "sing" and _c_fold(p.normal_form) == _c_fold(w)
        plural = p.tag.number == "plur"
        if p.is_known and p.tag.POS == "NOUN" and p.tag.case == "nomn" and (single or plural):
            return True
    return False


def cipher_candidates(phrase, scorer=None):
    """Все 33 варианта расшифровки, лучшие по «русскости» первыми."""
    phrase = phrase.lower().strip()
    with _cipher_lock:
        scorer = scorer or _cipher_state["scorer"]
    cands = []
    for k in range(CIPHER_N):
        dec = _c_shift(phrase, k)
        words = _C_WORD_RE.findall(dec)
        if not words:
            continue
        sc = 0.0
        bad = 0
        levels = []
        for w in words:
            s, b = scorer(w)
            sc += s
            bad += b
            levels.append(_c_known_level(w))
        cands.append({
            "k": k, "text": dec, "score": sc, "bad": bad,
            "exact": min(levels) == 2, "known": min(levels) >= 1,
            "noun": _c_morph is not None and all(_c_is_noun(w) for w in words),
        })
    cands.sort(key=lambda c: -c["score"])
    return cands


def solve_cipher(phrase, options=None, scorer=None):
    """Ищет расшифровку. Возвращает {"answer", "how", "sure", "cands", "note"}.
    sure=True означает, что бот готов отправить answer в игру без подтверждения."""
    cands = cipher_candidates(phrase, scorer)
    res = {"answer": None, "how": None, "sure": False, "cands": cands, "note": ""}
    if not cands:
        res["note"] = "в фразе нет русских букв"
        return res

    # 1) варианты ответа из самой игры
    if options:
        opt_map = {}
        for o in options:
            opt_map.setdefault(_c_fold(o.lower().strip()), o.strip())
        hits = [c for c in cands if _c_fold(c["text"]) in opt_map]
        if not hits:
            stems = {}
            for key, label in opt_map.items():
                st = cipher_stem(key)
                if len(st) >= 4:
                    stems.setdefault(st, label)
            hits = [c for c in cands if cipher_stem(_c_fold(c["text"])) in stems]
            if hits:
                key = cipher_stem(_c_fold(hits[0]["text"]))
                res.update(answer=stems[key], how="options", sure=len(hits) == 1, best=hits[0])
                return res
        else:
            best = hits[0]
            res.update(
                answer=opt_map[_c_fold(best["text"])], how="options", best=best,
                sure=len(hits) == 1 or best["score"] - hits[1]["score"] >= 3,
            )
            return res
        res["note"] = "ни один вариант из игры не совпал с расшифровкой"

    # 2) словарь
    pool = [c for c in cands if c["exact"]] or [c for c in cands if c["known"]]
    if pool:
        best = pool[0]
        sure = len(pool) == 1 or best["score"] - pool[1]["score"] >= 3
        res.update(answer=best["text"], how="dict", sure=sure, best=best)
        return res

    # 3) настоящие существительные по pymorphy3 (если библиотека установлена)
    nouns = [c for c in cands if c["noun"]]
    if nouns:
        best = nouns[0]
        sure = len(nouns) == 1 or best["score"] - nouns[1]["score"] >= CIPHER_MARGIN
        res.update(
            answer=best["text"], how="morph", sure=sure, best=best,
            cands=nouns + [c for c in cands if not c["noun"]],
        )
        return res

    # 4) «на слух»
    best = cands[0]
    margin = best["score"] - cands[1]["score"] if len(cands) > 1 else 99.0
    res.update(
        answer=best["text"], how="model", best=best,
        sure=CIPHER_GUESS and best["bad"] == 0 and margin >= CIPHER_MARGIN,
    )
    res["margin"] = margin
    return res


HOW_LABELS = {
    "options": "совпало с вариантом из игры",
    "dict": "слово есть в словаре",
    "morph": "настоящее существительное (pymorphy3)",
    "model": "угадано по звучанию",
}


def format_cipher_candidates(cands, limit=5):
    lines = []
    for i, c in enumerate(cands[:limit], 1):
        mark = "📗" if c["exact"] else ("📙" if c["known"] else ("📘" if c.get("noun") else "▫️"))
        lines.append(f"{i}) {mark} {c['text']} (сдвиг {_c_shift_label(c['k'])})")
    return "\n".join(lines)


def cipher_notify(text):
    """Пишет админу. Если ему написать нельзя (VK не пускает), дублирует в рабочий чат."""
    if send_msg(CIPHER_NOTIFY_ID, text) is None:
        send_msg(RUNES_PEER_IDS[-1], text)


def extract_cipher_options(msg, text):
    """Варианты ответа: кнопки клавиатуры сообщения, а если их нет, строки под «Выбери расшифровку»."""
    opts = []
    kb = msg.get("keyboard") or {}
    for row in kb.get("buttons") or []:
        for btn in row:
            act = btn.get("action", {}) if isinstance(btn, dict) else {}
            label = (act.get("label") or "").strip()
            if label:
                opts.append(label)
    if not opts:
        i = text.lower().find("выбери расшифровку")
        if i >= 0:
            for line in text[i:].split("\n")[1:]:
                line = re.sub(r"^[\s\-–•*\d.)]+", "", line).strip()
                if line:
                    opts.append(line)
    return opts


def _cipher_worker(peer_id, phrase, options):
    try:
        res = solve_cipher(phrase, options)
        cands = res["cands"]
        if res["answer"] and res["sure"]:
            time.sleep(random.uniform(*CIPHER_DELAY))
            if send_msg(peer_id, res["answer"]) is None:
                cipher_notify(f"⚠️ Шифр «{phrase}»: расшифровал как «{res['answer']}», но отправить в игру не вышло.")
                return
            words = _C_WORD_RE.findall(res["answer"].lower())
            _cipher_pending[peer_id] = {"answer": res["answer"], "words": words, "at": time.time()}
            print(f"🔐 Шифр «{phrase}» → «{res['answer']}» ({HOW_LABELS.get(res['how'], res['how'])})")
            return
        head = f"🔐 Шифр «{phrase}»: не уверен, в игру ничего не отправил."
        if res["note"]:
            head += f"\n({res['note']})"
        if options:
            head += "\nВарианты из игры: " + ", ".join(options)
        cipher_notify(head + "\n\nЛучшие расшифровки:\n" + format_cipher_candidates(cands)
                      + "\n\n📗 слово из словаря, 📙 то же слово с другим окончанием, 📘 настоящее существительное."
                      + "\nПравильное слово можно добавить: /шифр+ слово")
        print(f"🔐 Шифр «{phrase}»: не уверен, отправил варианты в {CIPHER_NOTIFY_ID}")
    except Exception:
        print("⚠️ Ошибка решателя шифра:")
        traceback.print_exc()


def handle_cipher_message(msg, peer_id, text):
    """Сообщения Атраксиса: терминал с шифром и вердикт игры. True, если сообщение наше."""
    low = text.lower()
    if "зашифрована фраза" in low:
        if not CIPHER_AUTO:
            return False
        mid = msg.get("id")
        with _cipher_lock:
            if mid in _cipher_seen:
                return True
            _cipher_seen.append(mid)
            del _cipher_seen[:-50]
        m = re.search(r"[«“\"]([^»”\"]+)[»”\"]", text)
        if not m:
            print("⚠️ Шифр: не нашёл фразу в «кавычках».")
            return True
        options = extract_cipher_options(msg, text)
        threading.Thread(
            target=_cipher_worker, args=(peer_id, m.group(1).strip(), options), daemon=True
        ).start()
        return True

    if "расшифровка" in low:
        pend = _cipher_pending.pop(peer_id, None)
        if not pend or time.time() - pend["at"] > 900:
            return True
        if "неверн" in low or "не верн" in low or "❌" in text:
            cipher_notify(
                f"❌ Шифр: я ответил «{pend['answer']}», но игра сказала, что это неверно. "
                f"Слово в словарь не добавлял."
            )
        elif "верна" in low or "✅" in text:
            if learn_cipher_words(pend["words"]):
                print(f"🔐 Выучил слово: {', '.join(pend['words'])}")
        return True
    return False


def handle_cipher_forward(msg, peer_id, user_id, fwd_messages):
    """Рабочий чат: игрок переслал терминал Авроры. Отвечаем расшифровкой и через минуту
    удаляем и ответ, и пересланное сообщение. True, если в пересылке был терминал с шифром."""
    if not CIPHER_FORWARD:
        return False
    found = False
    for fwd in fwd_messages:
        if fwd.get("from_id") != ATRAXIS_ID:
            continue
        ftext = fwd.get("text") or ""
        if "зашифрована фраза" not in ftext.lower():
            continue
        m = re.search(r"[«“\"]([^»”\"]+)[»”\"]", ftext)
        if not m:
            continue
        found = True
        phrase = m.group(1).strip()
        res = solve_cipher(phrase)
        if not res["cands"]:
            text = f"🔐 «{phrase}»: в фразе нет русских букв."
        elif res["sure"]:
            text = f"🔐 «{phrase}» → {res['answer']}"
            if res["how"] == "model":
                text += "\n(угадано по звучанию, слова нет в словаре)"
        else:
            text = (
                f"🔐 «{phrase}»: не уверен. Похожие варианты:\n"
                + format_cipher_candidates(res["cands"], 3)
            )
        schedule_delete(send_msg(peer_id, text), CIPHER_TTL)
        print(f"🔐 Шифр «{phrase}» → «{res['answer']}» ({res['how']}, sure={res['sure']}) для {user_id}")
    if found:
        schedule_delete(msg.get("id"), CIPHER_TTL)
    return found


def handle_cipher_command(peer_id, user_id, text):
    """/шифр <фраза> — показать расшифровки; /шифр+ и /шифр- <слова> — словарь (админ)."""
    tokens = text.split()
    if not tokens or tokens[0].lower() not in ("/шифр", "/шифр+", "/шифр-"):
        return False
    head, args = tokens[0].lower(), tokens[1:]

    if head in ("/шифр+", "/шифр-"):
        if not can(user_id, "шифр_правка"):
            send_msg(peer_id, "⛔ У вас нет доступа к этой команде.")
            return True
        if not args:
            send_msg(peer_id, f"⚠️ Формат команды: {head} <слово> [слово ...]")
            return True
        if head == "/шифр+":
            n = learn_cipher_words(args)
            send_msg(peer_id, f"✅ Добавлено новых слов: {n} (остальные уже были в словаре).")
        else:
            n = forget_cipher_words(args)
            send_msg(peer_id, f"🗑 Удалено выученных слов: {n} (встроенные слова не удаляются).")
        return True

    if not args:
        send_msg(peer_id, "⚠️ Формат команды: /шифр <зашифрованное слово>")
        return True
    res = solve_cipher(" ".join(args))
    if not res["cands"]:
        send_msg(peer_id, "⚠️ В тексте нет русских букв.")
        return True
    verdict = "✅ Уверен" if res["sure"] else "🤔 Не уверен"
    send_msg(
        peer_id,
        f"🔐 {verdict}: {res['answer']} ({HOW_LABELS.get(res['how'], '')})\n\n"
        + format_cipher_candidates(res["cands"]),
    )
    return True


# ==========================================
# 🧬 ЖЕТОН: РОСТ РОДНЫХ СТАТОВ
# ==========================================
# Игрок пересылает «Жетон». Бот берёт ТОЛЬКО цифры в скобках (родные статы без брони): ХП, интеллект, сила,
# ловкость. Первый жетон просто запоминается, следующие сравниваются с предыдущим. Кап = уровень × 20.
TOKEN_STATS_DEF = [
    ("hp", "❤️", "ХП"),
    ("int", "🧠", "Интеллект"),
    ("str", "💪", "Сила"),
    ("dex", "🖐", "Ловкость"),
]
TOKEN_EMOJI = {"❤": "hp", "🧠": "int", "💪": "str", "🖐": "dex", "✋": "dex", "🤚": "dex"}
RE_TOKEN_STAT = re.compile(r"([^\s\w:|()]+)\s*:\s*(\d+)\s*\(\s*(\d+)\s*\)")
RE_TOKEN_LEVEL = re.compile(r"Уровень\s*:\s*(\d+)", re.I)
RE_TOKEN_NAME = re.compile(r"Жетон[ \t]+([^\n]+)", re.I)
RU_MONTHS_SHORT = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]

token_lock = threading.Lock()
token_data = {}   # ключ игрока -> {"name", "t", "lvl", "s": {hp,int,str,dex}}


def load_tokens():
    raw = _load_json(TOKEN_FILE, {})
    with token_lock:
        token_data.clear()
        token_data.update(raw.get("users", {}))


def save_tokens():
    _save_json(TOKEN_FILE, {"users": token_data})


def parse_token(text):
    """Разбирает жетон. Возвращает {"name", "lvl", "s"} или None, если это не жетон."""
    if not text or "жетон" not in text.lower():
        return None
    lm = RE_TOKEN_LEVEL.search(text)
    if not lm:
        return None
    pairs = []
    for m in RE_TOKEN_STAT.finditer(text):
        sym = m.group(1).replace("️", "")
        pairs.append((sym, int(m.group(3))))  # берём число в скобках
    stats_map = {}
    for sym, val in pairs:
        key = TOKEN_EMOJI.get(sym)
        if key and key not in stats_map:
            stats_map[key] = val
    if len(stats_map) < 4:
        # смайлики незнакомые: в жетоне порядок всегда ХП, интеллект, сила, ловкость
        if len(pairs) < 4:
            return None
        stats_map = {k: pairs[i][1] for i, (k, _, _) in enumerate(TOKEN_STATS_DEF)}
    nm = RE_TOKEN_NAME.search(text)
    name = re.sub(r"\s+", " ", nm.group(1)).strip() if nm else ""
    return {"name": name, "lvl": int(lm.group(1)), "s": stats_map}


def token_dt(ts):
    d = datetime.fromtimestamp(ts, MSK)
    return f"{d.day} {RU_MONTHS_SHORT[d.month - 1]}, {d:%H:%M}"


def format_token_report(who, new, old, fdate):
    cap = new["lvl"] * TOKEN_CAP_PER_LEVEL
    total = sum(new["s"].values())
    left = max(0, cap - total)
    tail = (
        f"🎯 Всего {total} из {cap} (ур. {new['lvl']})\n"
        + ("🏁 Кап достигнут!" if left == 0 else f"⏳ До капа осталось {left}")
    )
    if old is None:
        lines = [f"🧬 {who}, жетон записан: с него начнём считать рост родных статов"]
        for key, emo, label in TOKEN_STATS_DEF:
            lines.append(f"{emo} {label}: {new['s'][key]}")
        lines.append(tail)
        return "\n".join(lines)

    lines = [f"🧬 {who}, с {token_dt(old['t'])} по {token_dt(fdate)}"]
    if new["lvl"] != old["lvl"]:
        lines.append(f"⭐ Уровень {old['lvl']} → {new['lvl']}")
    gained = 0
    changed = False
    for key, emo, label in TOKEN_STATS_DEF:
        d = new["s"][key] - old["s"].get(key, new["s"][key])
        if d:
            changed = True
            gained += d
            lines.append(f"{emo} {label} {d:+d}")
    if not changed:
        lines.append("Родные статы не менялись.")
    else:
        lines.append(f"📈 Всего {gained:+d}")
    lines.append(tail)
    return "\n".join(lines)


def find_token_requests(peer_id, before_ts):
    """Сообщения «Показать жетон», отправленные незадолго до выдачи жетона (свои и чужие)."""
    try:
        with api_lock:
            items = vk.messages.getHistory(peer_id=peer_id, count=10).get("items", [])
    except Exception as e:
        print(f"⚠️ Не удалось прочитать историю {peer_id}: {e}")
        return []
    ids = []
    for m in items:
        t = (m.get("text") or "").strip().lower()
        if t == "показать жетон" and before_ts - 180 <= int(m.get("date") or 0) <= before_ts + 5:
            ids.append(m.get("id"))
    return ids


def handle_token_forward(msg, peer_id, user_id, fwd_messages, live=False):
    """Рабочий чат: переслан жетон. Пишем, сколько родных статов добавилось с прошлого жетона."""
    if not TOKEN_STATS:
        return False
    found = False
    for fwd in fwd_messages:
        if fwd.get("from_id") not in (ATRAXIS_ID, AURORA_ID):
            continue
        if fwd.get("_is_reply"):
            continue   # ответ на старый жетон: это не новый жетон, обновлять нечего
        tok = parse_token(fwd.get("text") or "")
        if not tok:
            continue
        found = True
        fdate = int(fwd.get("date") or time.time())
        key = (tok["name"] or f"id{user_id}").lower()
        who = tok["name"] or get_name(user_id)
        with token_lock:
            old = token_data.get(key)
            if old and fdate <= old["t"]:
                text = f"ℹ️ {who}, этот жетон не новее записанного ({token_dt(old['t'])}), пропускаю."
            else:
                text = format_token_report(who, tok, old, fdate)
                token_data[key] = {"name": tok["name"], "t": fdate, "lvl": tok["lvl"], "s": tok["s"],
                                   "uid": user_id if user_id > 0 else (old or {}).get("uid")}
                save_tokens()
        mid = send_msg(peer_id, text)
        if TOKEN_TTL:
            schedule_delete(mid, TOKEN_TTL)
    if found and TOKEN_TTL:
        schedule_delete(msg.get("id"), TOKEN_TTL)  # пересланный жетон или сам жетон от Авроры
        if live:
            for rid in find_token_requests(peer_id, int(msg.get("date") or time.time())):
                schedule_delete(rid, TOKEN_TTL)      # «Показать жетон»
    return found


# ==========================================
# 👥 РОЛИ И ПРАВА (/роли, /роль) И БЭКАП В ТЕСТОВЫЙ ЧАТ
# ==========================================
# Админ (ADMIN_ID) всегда верховный: у него все права, его нельзя ни заблокировать, ни понизить.
# Остальные: роли с уровнем и набором прав на команды. По умолчанию у всех роль «игрок».
# Любая правка действует сразу. А через BACKUP_DELAY секунд после последней правки (ролей или блокировок)
# бот один раз присылает в тестовый чат бэкап всех этих данных, чтобы они не пропали при замене файлов.
# Если файлов данных нет (например, бота перенесли), при запуске он сам достанет последний бэкап из тестового чата.
BACKUP_PEER_ID = None   # бэкап в чат выключен: данные живут в DATA_DIR (/app/data)
BACKUP_DELAY = 10 * 60
BACKUP_QUIET = 6 * 3600   # мелкие данные (жетоны, слова шифра, цены) уходят в бэкап не чаще раза в 6 часов
BACKUP_FILE = os.path.join(DATA_DIR, "backup_state.json")   # служебное: когда слать и какой чат выбран командой
BACKUP_MARK = "💾 BOTBACKUP"
# что сохраняем в тестовый чат (имя в бэкапе -> файл). Большие и быстро меняющиеся данные (статистика, таймеры) не входят
BACKUP_FILES = {
    "roles": ROLES_FILE,
    "bans": BANS_FILE,
    "prices": PRICES_FILE,
    "reward_prices": REWARD_PRICES_FILE,
    "tiers": TIERS_FILE,
    "cipher_words": CIPHER_WORDS_FILE,
    "tokens": TOKEN_FILE,
}
BACKUP_CHUNK = 3500
ROLE_ADMIN, ROLE_MODER, ROLE_PLAYER = "админ", "модер", "игрок"
BUILTIN_ROLES = (ROLE_ADMIN, ROLE_MODER, ROLE_PLAYER)
# что можно выдавать ролям: право -> какие команды открывает
PERMS = {
    "бан": "/бан, /разбан, /баны",
    "сосать": "/сосать (бан с шуткой)",
    "мут": "/мут, /размут, /муты",
    "кик": "/кик",
    "стереть": "/стереть",
    "дел": "ответ «дел» удаляет сообщение",
    "кто": "/кто",
    "код": "/код, коды рун",
    "все": "/все, рассылка",
    "add": "/add, внести руну вручную",
    "удалить": "/удалить",
    "очистить": "/очистить",
    "награды": "/награда и пересылка цен магазина",
    "тир": "/тир",
    "цены": "/цены",
    "статсброс": "сброс статистики",
    "помощь_адм": "/помощь адм",
    "война": "/война",
    "шифр_правка": "/шифр+, /шифр-",
}


MODER_DEFAULT_PERMS = ["бан", "кик", "кто", "add", "мут"]
ROLES_VERSION = 2   # 2: у модера убраны «дел» и «сосать», добавлены «add» и «мут»


def _default_roles():
    return {
        "roles": {
            ROLE_ADMIN: {"level": 100, "perms": []},
            ROLE_MODER: {"level": 50, "perms": MODER_DEFAULT_PERMS},
            ROLE_PLAYER: {"level": 0, "perms": []},
        },
        "members": {},
        "ver": ROLES_VERSION,
    }


roles_lock = threading.RLock()
roles_live = _default_roles()
backup_state = {"due": 0, "peer": None}   # due: когда слать бэкап (0: нечего слать)


def load_roles():
    global roles_live
    raw = _load_json(ROLES_FILE, {})
    with roles_lock:
        roles_live = raw.get("live") or _default_roles()
        for name, lvl in ((ROLE_ADMIN, 100), (ROLE_MODER, 50), (ROLE_PLAYER, 0)):
            roles_live["roles"].setdefault(name, {"level": lvl, "perms": []})
        roles_live.setdefault("members", {})
        roles_live.setdefault("titles", {})
        if roles_live.get("ver", 1) < ROLES_VERSION:   # разовая миграция сохранённых ролей
            mp = roles_live["roles"][ROLE_MODER]["perms"]
            for gone in ("дел", "сосать"):
                if gone in mp:
                    mp.remove(gone)
            for new in ("add", "мут"):
                if new not in mp:
                    mp.append(new)
            roles_live["ver"] = ROLES_VERSION
            _save_json(ROLES_FILE, {"live": roles_live})
            mark_backup_dirty()
    st = _load_json(BACKUP_FILE, {})
    backup_state["due"] = st.get("due", 0)
    backup_state["peer"] = st.get("peer")


def mark_backup_dirty(path=None):
    """Данные поменялись. Роли и блокировки важны: бэкап уйдёт через BACKUP_DELAY после последней правки.
    Мелочи (жетоны, выученные слова шифра, цены, тиры) копятся: не чаще раза в BACKUP_QUIET."""
    now = time.time()
    if path is None or path in (ROLES_FILE, BANS_FILE):
        backup_state["due"] = now + BACKUP_DELAY
    elif not backup_state.get("due"):
        backup_state["due"] = max(now + BACKUP_DELAY, backup_state.get("sent", 0) + BACKUP_QUIET)
    _save_json(BACKUP_FILE, backup_state)


_BACKUP_PATHS = set(BACKUP_FILES.values())
_BACKUP_DIRTY_HOOK = mark_backup_dirty


def save_roles():
    _save_json(ROLES_FILE, {"live": roles_live})


def title(key):
    """Как роль называется в чате (можно переименовать командой /роль переименовать)."""
    t = roles_live.get("titles", {}).get(key, key)
    return t[:1].upper() + t[1:]


def cap(name):
    return (name or "")[:1].upper() + (name or "")[1:]


def resolve_role(name):
    """Роль по внутреннему ключу или по выставленному названию (регистр не важен). None, если нет такой."""
    name = (name or "").lower()
    with roles_lock:
        if name in roles_live["roles"]:
            return name
        for key, t in roles_live.get("titles", {}).items():
            if t.lower() == name and key in roles_live["roles"]:
                return key
    return None


def role_of(uid):
    if uid == ADMIN_ID:
        return ROLE_ADMIN
    with roles_lock:
        r = roles_live["members"].get(str(uid), ROLE_PLAYER)
        return r if r in roles_live["roles"] and r != ROLE_ADMIN else ROLE_PLAYER


def role_level(uid):
    if uid == ADMIN_ID:
        return 100
    with roles_lock:
        return roles_live["roles"].get(role_of(uid), {}).get("level", 0)


def can(uid, perm):
    """Есть ли у пользователя право на команду. Админ может всё, заблокированный игрок ничего."""
    if uid == ADMIN_ID:
        return True
    if not isinstance(uid, int) or uid <= 0 or is_banned(uid):
        return False
    with roles_lock:
        r = roles_live["roles"]
        return perm in r.get(role_of(uid), {}).get("perms", []) or perm in r.get(ROLE_PLAYER, {}).get("perms", [])


def outranks(actor, target):
    """Можно ли действовать на цель: админ неприкосновенен, остальные только на тех, у кого роль строго ниже."""
    if target == ADMIN_ID or not isinstance(target, int) or target <= 0:
        return False
    return role_level(actor) > role_level(target)


ROLE_ICONS = ["🛡", "⚜️", "🔹", "🔸", "🔷", "🔶", "💠", "✴️"]   # значки для ролей ниже админа по порядку старшинства


def format_roles():
    """Красивый список ролей и людей в них. Базовую роль («игрок») не показываем: там все остальные.
    Права и уровни тут не нужны, для них есть /права."""
    with roles_lock:
        by_role = {}
        for uid, r in roles_live["members"].items():
            by_role.setdefault(r, []).append(int(uid))
        lines = ["👥 Роли"]
        i = 0
        for name, info in sorted(roles_live["roles"].items(), key=lambda kv: -kv[1]["level"]):
            if name == ROLE_PLAYER:
                continue
            if name == ROLE_ADMIN:
                icon, names = "👑", [get_full_name(ADMIN_ID)]
            else:
                icon, names = ROLE_ICONS[i % len(ROLE_ICONS)], []
                i += 1
            names += [get_full_name(u) for u in by_role.get(name, [])]
            lines.append("")
            lines.append(f"{icon} {title(name)}")
            lines += [f"• {n}" for n in names] or ["—"]
    return "\n".join(lines)


def format_perms():
    """Команды по ролям: что доступно админу, модеру, каждой своей роли и игроку. Берётся из актуальных данных,
    так что созданные позже роли появляются сами."""
    with roles_lock:
        roles_sorted = sorted(roles_live["roles"].items(), key=lambda kv: -kv[1]["level"])
        base = roles_live["roles"].get(ROLE_PLAYER, {}).get("perms", [])
        lines = ["🔑 Команды по ролям"]
        i = 0
        for key, info in roles_sorted:
            if key == ROLE_PLAYER:
                continue
            if key == ROLE_ADMIN:
                icon = "👑"
                lines += ["", f"{icon} {title(key)}", "• все команды, плюс /роли, /роль, /права, /бэкап"]
                continue
            icon = ROLE_ICONS[i % len(ROLE_ICONS)]
            i += 1
            perms = [p for p in PERMS if p in info["perms"] or p in base]
            lines += ["", f"{icon} {title(key)}"]
            lines += [f"• {PERMS[p]}" for p in perms] or ["• только обычные команды, как у игрока"]
        lines += ["", f"🔹 {title(ROLE_PLAYER)}"]
        lines += [f"• {PERMS[p]}" for p in PERMS if p in base]
        lines.append("• обычные команды: /топ, /стата, /таймеры, /доход, /помощь и т. д.")
        lines.append("\nУ каждой роли есть и права роли «" + title(ROLE_PLAYER) + "». Изменить: /роль дать Название право, "
                     "/роль забрать Название право или /роль задать Название право право…")
    return "\n".join(lines)


STAFF_MENTIONS = True   # /состав: имена ссылками на профиль, без уведомления (disable_mentions). False: просто текст «Иван П.»


def staff_short_name(uid):
    parts = get_full_name(uid).split()
    return parts[0] + (f" {parts[-1][0]}." if len(parts) > 1 else "")


def format_staff():
    """Состав: все роли, кроме базовой, и только те, где кто-то есть. Обычных игроков не перечисляет."""
    with roles_lock:
        members = dict(roles_live["members"])
        order = sorted(roles_live["roles"].items(), key=lambda kv: -kv[1]["level"])
        titles = {k: title(k) for k, _ in order}
    lines = ["👥 Состав"]
    for key, info in order:
        if key == ROLE_PLAYER:
            continue
        uids = ([ADMIN_ID] if key == ROLE_ADMIN else []) + [int(u) for u, r in members.items() if r == key]
        if not uids:
            continue
        names = [f"[id{u}|{staff_short_name(u)}]" if STAFF_MENTIONS else staff_short_name(u) for u in uids]
        lines.append(f"{'👑' if key == ROLE_ADMIN else '🔹'} {titles[key]}: " + ", ".join(names))
    if len(lines) == 1:
        lines.append("Пока никого.")
    return "\n".join(lines)


def handle_staff_command(peer_id, clean_text):
    if clean_text.strip() not in ("/состав", "/staff"):
        return False
    send_msg(peer_id, format_staff(), quiet=True)
    return True


ROLE_USAGE = (
    "ℹ️ Роли (только админ), правки действуют сразу:\n"
    "/роли — список ролей, права, участники\n"
    "/роль создать Название [уровень 1–99]\n"
    "/роль уровень Название 1–99 — изменить старшинство\n"
    "/роль переименовать Старое Новое — поменять название (хоть «игрок»)\n"
    "/роль удалить Название\n"
    "/роль права или /права — кто что может, и что значит уровень\n"
    "/роль дать Название право [право…] (или «всё»)\n"
    "/роль забрать Название право [право…]\n"
    "/роль задать Название право право… — выставить набор целиком (заменяет прежний)\n"
    "/роль выдать Название — ответом на сообщение игрока или с id\n"
    "/роль снять — вернуть игрока в «игрок»\n"
    "Бэкап в тестовый чат уходит сам через 10 минут после последней правки. Вручную: /бэкап"
)


def handle_role_command(msg, peer_id, user_id, text, fwd_messages):
    parts = text.strip().split()
    if not parts or parts[0].lower() not in ("/роли", "/роль", "/права"):
        return False
    if user_id != ADMIN_ID:
        return True  # не админу молча
    head = parts[0].lower()
    if head == "/роли":
        send_msg(peer_id, format_roles())
        return True
    if head == "/права":
        send_msg(peer_id, format_perms())
        return True
    if len(parts) == 1:
        send_msg(peer_id, ROLE_USAGE)
        return True
    sub, args = parts[1].lower(), parts[2:]
    name = args[0].lower() if args else ""
    key = resolve_role(name)

    if sub == "права":
        send_msg(peer_id, format_perms())
    elif sub == "создать":
        if not name:
            send_msg(peer_id, ROLE_USAGE)
            return True
        lvl = 10
        if len(args) > 1 and args[1].isdigit():
            lvl = max(1, min(99, int(args[1])))
        with roles_lock:
            if key is not None:
                send_msg(peer_id, f"⚠️ Роль «{cap(name)}» уже есть.")
                return True
            roles_live["roles"][name] = {"level": lvl, "perms": []}   # свои права пустые: действуют права «игрока»
            save_roles()
        send_msg(peer_id, f"🆕 Роль «{cap(name)}» создана: права как у роли «{title(ROLE_PLAYER)}». "
                          f"Добавить: /роль дать {name} право")
    elif sub == "переименовать":
        new = args[1].lower() if len(args) > 1 else ""
        if key is None or not new:
            send_msg(peer_id, "⚠️ Формат: /роль переименовать Старое Новое (одно слово). Например: /роль переименовать игрок участник")
            return True
        with roles_lock:
            clash = resolve_role(new)
            if clash is not None and clash != key:
                send_msg(peer_id, f"⚠️ Название «{new}» уже занято другой ролью.")
                return True
            roles_live.setdefault("titles", {})[key] = new
            save_roles()
        send_msg(peer_id, f"✅ Роль «{cap(name)}» теперь называется «{cap(new)}». Работать можно с любым из двух названий.")
    elif sub == "уровень":
        lvl = int(args[1]) if len(args) > 1 and args[1].isdigit() else None
        with roles_lock:
            if key in (ROLE_ADMIN, ROLE_PLAYER) or key is None or lvl is None:
                send_msg(peer_id, "⚠️ Формат: /роль уровень Название 1–99. У админа и у «игрока» (базовой роли) уровень менять нельзя.")
                return True
            lvl = max(1, min(99, lvl))
            roles_live["roles"][key]["level"] = lvl
            save_roles()
        send_msg(peer_id, f"✅ Роль «{title(key)}»: уровень {lvl}")
    elif sub == "удалить":
        with roles_lock:
            if key is None:
                send_msg(peer_id, f"⚠️ Роли «{cap(name)}» нет. Список: /роли")
                return True
            if key == ROLE_PLAYER:
                send_msg(peer_id, "⚠️ Базовую роль удалить нельзя: она у всех, у кого нет другой. "
                                  "Её можно переименовать: /роль переименовать игрок участник. "
                                  "Любую другую роль можно удалить, её участники вернутся в базовую.")
                return True
            if key in BUILTIN_ROLES:
                send_msg(peer_id, f"⚠️ «{title(key)}» встроенная роль, её удалить нельзя (права ей менять можно).")
                return True
            roles_live["roles"].pop(key, None)
            roles_live.get("titles", {}).pop(key, None)
            roles_live["members"] = {u: r for u, r in roles_live["members"].items() if r != key}
            save_roles()
        send_msg(peer_id, f"🗑 Роль «{cap(name)}» удалена, её участники вернулись в «{title(ROLE_PLAYER)}».")
    elif sub == "задать":
        wanted = [a.lower() for a in args[1:]]
        if wanted in (["всё"], ["все"]):
            wanted = list(PERMS)
        if wanted in (["ничего"], ["ничего."]):
            wanted = []
        bad = [w for w in wanted if w not in PERMS]
        if key is None or key == ROLE_ADMIN or bad or (not wanted and (len(args) < 2)):
            send_msg(peer_id, ("⚠️ Неизвестное право: " + ", ".join(bad) + "\n" if bad else "") +
                     "Формат: /роль задать Название право право… (или «всё», «ничего»). "
                     "Заменяет весь набор. Права: /права")
            return True
        with roles_lock:
            roles_live["roles"][key]["perms"] = list(dict.fromkeys(wanted))
            save_roles()
        send_msg(peer_id, f"✅ Роль «{title(key)}»: теперь " + (", ".join(wanted) if wanted else "только права «игрока»"))
    elif sub in ("дать", "забрать"):
        wanted = [a.lower() for a in args[1:]]
        if wanted in (["всё"], ["все"]):
            wanted = list(PERMS)
        bad = [w for w in wanted if w not in PERMS]
        if key is None or not wanted or bad:
            send_msg(peer_id, ("⚠️ Неизвестное право: " + ", ".join(bad) + "\n" if bad else "") +
                     ("⚠️ Такой роли нет. Список: /роли\n" if key is None else "") +
                     "Список прав: /права")
            return True
        with roles_lock:
            if key == ROLE_ADMIN:
                send_msg(peer_id, "⚠️ У админа права не меняются: у него всегда всё.")
                return True
            r = roles_live["roles"][key]
            for w in wanted:
                if sub == "дать" and w not in r["perms"]:
                    r["perms"].append(w)
                if sub == "забрать" and w in r["perms"]:
                    r["perms"].remove(w)
            save_roles()
        send_msg(peer_id, f"✅ Роль «{title(key)}»: {'+' if sub == 'дать' else '−'} {', '.join(wanted)}")
    elif sub in ("выдать", "снять"):
        if sub == "выдать" and (key is None or key == ROLE_ADMIN):
            send_msg(peer_id, "⚠️ Укажите существующую роль (кроме админа): /роль выдать модер, ответом на сообщение игрока.")
            return True
        targets = [t for t in ban_targets(msg, " ".join(args[1:] if sub == "выдать" else args), fwd_messages)
                   if t != ADMIN_ID]
        if not targets:
            send_msg(peer_id, "⚠️ Не вижу, кому. Ответьте на его сообщение или добавьте id.")
            return True
        out = []
        with roles_lock:
            for uid in targets:
                nm = get_full_name(uid)
                if sub == "выдать":
                    roles_live["members"][str(uid)] = key
                    out.append(f"✅ {nm}: теперь «{title(key)}»")
                else:
                    roles_live["members"].pop(str(uid), None)
                    out.append(f"✅ {nm}: теперь «{title(ROLE_PLAYER)}»")
            save_roles()
        send_msg(peer_id, "\n".join(out))
    else:
        send_msg(peer_id, ROLE_USAGE)
    return True


# ---------- бэкап в тестовый чат ----------
def backup_peer():
    return BACKUP_PEER_ID


def backup_payload():
    """Содержимое всех файлов из BACKUP_FILES (то, что реально лежит на диске)."""
    out = {}
    for name, path in BACKUP_FILES.items():
        if os.path.exists(path):
            data = _load_json(path, None)
            if data is not None:
                out[name] = data
    return out


def send_backup(peer=None, force=False):
    """Шлёт в тестовый чат всё, что нужно сохранить. Если с прошлого бэкапа ничего не изменилось, молчит
    (force=True: отправить всё равно). Возвращает True при успехе."""
    peer = peer or backup_peer()
    if not peer:
        print("⚠️ Бэкап не отправлен: не задан тестовый чат (BACKUP_PEER_ID или /бэкап здесь).")
        return False
    data = json.dumps(backup_payload(), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    digest = hashlib.md5(data.encode("utf-8")).hexdigest()
    if not force and digest == backup_state.get("hash"):
        backup_state["due"] = 0
        _save_json(BACKUP_FILE, backup_state)
        return True
    chunks = [data[i:i + BACKUP_CHUNK] for i in range(0, len(data), BACKUP_CHUNK)] or [""]
    stamp = int(time.time() * 1000)  # миллисекунды: два бэкапа подряд не должны склеиться
    for i, ch in enumerate(chunks, 1):
        send_msg(peer, f"{BACKUP_MARK} {stamp} {i}/{len(chunks)}\n{ch}")
    backup_state["due"] = 0
    backup_state["hash"] = digest
    backup_state["sent"] = time.time()
    _save_json(BACKUP_FILE, backup_state)
    return True


def read_last_backup(peer):
    """Достаёт из истории тестового чата самый свежий полный бэкап. Возвращает словарь или None."""
    try:
        with api_lock:
            items = vk.messages.getHistory(peer_id=peer, count=200).get("items", [])
    except Exception as e:
        print(f"⚠️ Не удалось прочитать историю {peer}: {e}")
        return None
    sets = {}
    for m in items:
        t = m.get("text") or ""
        if not t.startswith(BACKUP_MARK):
            continue
        head, _, body = t.partition("\n")
        try:
            stamp, frac = head[len(BACKUP_MARK):].split()
            i, n = (int(x) for x in frac.split("/"))
        except ValueError:
            continue
        sets.setdefault(int(stamp), {"n": n, "parts": {}})["parts"][i] = body
    for stamp in sorted(sets, reverse=True):
        g = sets[stamp]
        if len(g["parts"]) == g["n"]:
            try:
                return json.loads("".join(g["parts"][i] for i in range(1, g["n"] + 1)))
            except ValueError:
                continue
    return None


def restore_backup(peer=None):
    """Возвращает данные из бэкапа в файлы и в память. True, если нашлось."""
    peer = peer or backup_peer()
    if not peer:
        return False
    data = read_last_backup(peer)
    if not data:
        return False
    for name, path in BACKUP_FILES.items():
        if name in data:
            _save_json(path, data[name])
    for loader in (load_roles, load_bans, load_prices, load_reward_prices, load_tiers, load_cipher_words, load_tokens):
        try:
            loader()
        except Exception:
            print(f"⚠️ Не удалось перечитать данные после восстановления ({loader.__name__}):")
            traceback.print_exc()
    backup_state["due"] = 0   # восстановили — заново слать то же самое не нужно
    _save_json(BACKUP_FILE, backup_state)
    print("♻️ Данные восстановлены из бэкапа в тестовом чате.")
    return True


def backup_tick(now=None):
    now = time.time() if now is None else now
    if not backup_peer():
        backup_state["due"] = 0
        return
    if backup_state.get("due") and now >= backup_state["due"]:
        try:
            send_backup()
        except Exception:
            print("⚠️ Ошибка отправки бэкапа:")
            traceback.print_exc()
            backup_state["due"] = now + 60


def handle_backup_command(msg, peer_id, user_id, text):
    parts = text.strip().split()
    if not parts or parts[0].lower() != "/бэкап":
        return False
    if user_id != ADMIN_ID:
        return True
    sub = parts[1].lower() if len(parts) > 1 else ""
    if sub == "здесь":
        backup_state["peer"] = peer_id
        _save_json(BACKUP_FILE, backup_state)
        send_msg(peer_id, f"✅ Этот чат теперь тестовый: бэкапы будут приходить сюда.\n"
                          f"Чтобы это пережило замену файлов, впишите в код: BACKUP_PEER_ID = {peer_id}")
    elif sub == "восстановить":
        ok = restore_backup(peer_id if peer_id >= 2000000000 else None)
        send_msg(peer_id, "♻️ Данные восстановлены из последнего бэкапа в этом чате." if ok
                 else "⚠️ Бэкап в этом чате не найден.")
    else:
        if send_backup(backup_peer() or (peer_id if peer_id >= 2000000000 else None), force=True):
            if backup_peer() and backup_peer() != peer_id:
                send_msg(peer_id, "✅ Бэкап отправлен в тестовый чат.")
        else:
            send_msg(peer_id, "⚠️ Тестовый чат не задан: напишите /бэкап здесь в нём.")
    return True


# ==========================================
# 🚫 БЛОКИРОВКА ИГРОКОВ (/бан, /разбан, /баны)
# ==========================================
# Заблокированный может только вносить руны (они записываются как обычно), но не получает выплат за алтарь
# и не получает коды руноблоков. На всё остальное (команды, пересланные ресурсы, таймеры, жетон, шифр)
# бот отвечает, что он заблокирован. Админа заблокировать нельзя.
BAN_TTL = None   # None: ответы «вы заблокированы» не удаляются. Число секунд: удалять через столько
bans_lock = threading.Lock()
banned = {}   # id игрока (строкой) -> {"t": когда, "name": имя на момент блокировки}
RE_BAN_ID = re.compile(r"\[id(\d+)\||vk\.com/id(\d+)|\bid(\d{3,})\b|(?<![\w.])(\d{5,12})(?![\w.])", re.I)


def load_bans():
    raw = _load_json(BANS_FILE, {})
    with bans_lock:
        banned.clear()
        banned.update({str(k): v for k, v in raw.get("users", {}).items()})


def save_bans():
    _save_json(BANS_FILE, {"users": banned})


def is_banned(user_id):
    return isinstance(user_id, int) and user_id > 0 and user_id != ADMIN_ID and str(user_id) in banned


def ban_targets(msg, args_text, fwd_messages):
    """Кого имеет в виду админ: id или упоминание в команде, иначе автор ответа / пересланного сообщения."""
    ids = []
    for m in RE_BAN_ID.finditer(args_text or ""):
        v = next(g for g in m.groups() if g)
        ids.append(int(v))
    if not ids:
        for f in fwd_messages:
            fid = f.get("from_id")
            if isinstance(fid, int) and fid > 0 and fid not in ids:
                ids.append(fid)
    return ids


BAN_USAGE = (
    "ℹ️ Блокировка (админ):\n"
    "/бан — ответом на сообщение игрока (или с пересланным сообщением)\n"
    "/бан id123456 или /бан @упоминание — по id\n"
    "/разбан — так же, снять блокировку\n"
    "/баны — список заблокированных"
)


def handle_ban_command(msg, peer_id, user_id, text, fwd_messages):
    parts = text.strip().split(None, 1)
    head = parts[0].lower() if parts else ""
    if head == "/стереть":
        return handle_wipe_command(msg, peer_id, user_id, parts, fwd_messages)
    if head not in ("/бан", "/разбан", "/баны"):
        return False
    if not can(user_id, "бан"):
        return True  # не админу молча: пусть не знает, что такая команда есть
    args = parts[1] if len(parts) > 1 else ""

    if head == "/баны":
        with bans_lock:
            rows = sorted(banned.items(), key=lambda kv: kv[1].get("t", 0))
        if not rows:
            send_msg(peer_id, "✅ Заблокированных нет.")
        else:
            lines = [f"🚫 Заблокированные ({len(rows)}):"]
            for uid, info in rows:
                when = datetime.fromtimestamp(info.get("t", 0), MSK).strftime("%d.%m")
                lines.append(f"• {info.get('name') or 'id' + uid} (id{uid}), с {when}")
            lines.append("")
            lines.append("Снять: /разбан id…")
            send_msg(peer_id, "\n".join(lines))
        return True

    targets = ban_targets(msg, args, fwd_messages)
    if not targets:
        send_msg(peer_id, BAN_USAGE)
        return True
    out = []
    for uid in targets:
        if not outranks(user_id, uid):
            out.append("⚠️ Этого игрока заблокировать нельзя: его роль не ниже вашей.")
            continue
        name = get_full_name(uid)
        if head == "/бан":
            with bans_lock:
                already = str(uid) in banned
                banned[str(uid)] = {"t": time.time(), "name": name}
                save_bans()
            removed = 0
            with timers_lock:
                for t in list(timers):
                    if t["user"] == uid:
                        timers.remove(t)
                        removed += 1
                if removed:
                    save_timers()
            out.append(f"{'ℹ️ Уже был в блокировке' if already else '🚫 Заблокирован'}: {name}"
                       + (f" (таймеров снято: {removed})" if removed else ""))
        else:
            with bans_lock:
                was = banned.pop(str(uid), None) is not None
                save_bans()
            out.append(f"✅ Разблокирован: {name}" if was else f"ℹ️ {name} и не был заблокирован")
    send_msg(peer_id, "\n".join(out))
    return True


def wipe_player_data(uid, dry=False):
    """Стирает всё про игрока: статистику сборов во всех чатах, таймеры, жетон, авторство рун.
    Сама блокировка остаётся. dry=True: только посчитать. Возвращает словарь с числами."""
    res = {"stats": 0, "timers": 0, "tokens": 0, "runes": 0}
    full = get_full_name(uid).lower()
    full_rev = " ".join(reversed(full.split()))
    with stats_lock:
        for pid, recs in stats.items():
            mine = [r for r in recs if r.get("u") == uid]
            res["stats"] += len(mine)
            if mine and not dry:
                recs[:] = [r for r in recs if r.get("u") != uid]
                stats_seen[pid] = {r.get("k") for r in recs}
        if not dry and res["stats"]:
            save_stats()
    with timers_lock:
        mine = [t for t in timers if t["user"] == uid]
        res["timers"] = len(mine)
        if mine and not dry:
            for t in mine:
                timers.remove(t)
            save_timers()
    with token_lock:
        keys = [k for k, v in token_data.items()
                if v.get("uid") == uid or (v.get("uid") is None and k in (full, full_rev))]
        res["tokens"] = len(keys)
        if keys and not dry:
            for k in keys:
                del token_data[k]
            save_tokens()
    with data_lock:
        mine = [a for a, v in runes.items() if rune_owner(v) == uid]
        res["runes"] = len(mine)
        if mine and not dry:
            for a in mine:
                runes[a]["u"] = None  # руна (код) остаётся для команды, автора нет: выплат не будет
            save_data(runes)
    return res


def handle_wipe_command(msg, peer_id, user_id, parts, fwd_messages):
    """/стереть <игрок> (админ): показывает, что будет стёрто; /стереть <игрок> подтвердить: стирает."""
    if not can(user_id, "стереть"):
        return True  # не админу молча: пусть не знает, что такая команда есть
    args = parts[1] if len(parts) > 1 else ""
    confirm = "подтверд" in args.lower()
    targets = ban_targets(msg, args, fwd_messages)
    targets = [t for t in targets if outranks(user_id, t)]
    if not targets:
        send_msg(peer_id, "ℹ️ Полная очистка данных игрока (админ):\n"
                          "/стереть — ответом на сообщение игрока или по id, покажет, что будет стёрто\n"
                          "/стереть id123456 подтвердить — стереть\n"
                          "Стирается: статистика сборов, таймеры, жетон, авторство рун. Блокировка остаётся.")
        return True
    out = []
    for uid in targets:
        res = wipe_player_data(uid, dry=not confirm)
        name = get_full_name(uid)
        body = (f"записей статистики {res['stats']}, таймеров {res['timers']}, "
                f"жетонов {res['tokens']}, рун с его авторством {res['runes']}")
        if confirm:
            out.append(f"🧹 {name}: стёрто. {body[0].upper() + body[1:]}")
        else:
            out.append(f"🧹 {name}: будет стёрто: {body}.\nПодтвердить: /стереть id{uid} подтвердить")
    send_msg(peer_id, "\n\n".join(out))
    return True


BAN_TRAP_REPLIES = [
    "{name}, помимо того, что вы опущены, так ещё и заблокированы в системе.",
]
BAN_TRAP_TTL = None   # None: ответ висит всегда, число секунд: удалить через столько
BAN_TRAP_COMMANDS = {"/сосать"}   # админ отвечает так на сообщение игрока: тот в блокировке (в /помощь не показывается)


def handle_ban_trap(msg, peer_id, user_id, text, fwd_messages):
    """/сосать (только админ): ответом на сообщение игрока (или по id) блокирует его и отвечает шуткой."""
    parts = text.strip().split(None, 1)
    if not parts or parts[0].lower() not in BAN_TRAP_COMMANDS:
        return False
    if not can(user_id, "сосать"):
        return True  # без права молча
    targets = [t for t in ban_targets(msg, parts[1] if len(parts) > 1 else "", fwd_messages) if outranks(user_id, t)]
    for uid in targets:
        name = get_full_name(uid)
        with bans_lock:
            banned[str(uid)] = {"t": time.time(), "name": name}
            save_bans()
        with timers_lock:
            mine = [t for t in timers if t["user"] == uid]
            for t in mine:
                timers.remove(t)
            if mine:
                save_timers()
        mid = send_msg(peer_id, random.choice(BAN_TRAP_REPLIES).format(name=name))
        if BAN_TRAP_TTL:
            schedule_delete(mid, BAN_TRAP_TTL)
        print(f"🚫 Бан командой {parts[0]}: {name} (id{uid}) в {peer_id}")
    return True


RE_KICK_PHRASE = re.compile(r"^[!/]\s*пошел\s+(?:на\s*хуй|нахуй)\b[\s.!,]*", re.I)


def handle_kick_command(msg, peer_id, user_id, text, fwd_messages):
    """/кик или «!пошёл на хуй» (право «кик»): убрать игрока из беседы. Ответом на его сообщение или по id.
    Нужны права админа беседы."""
    phrase = RE_KICK_PHRASE.match(text.strip().lower().replace("ё", "е"))
    parts = text.strip().split(None, 1)
    if phrase:
        parts = ["/кик", text.strip()[phrase.end():]]
    elif not parts or parts[0].lower() != "/кик":
        return False
    if not can(user_id, "кик"):
        return True  # не админу молча: пусть не знает, что такая команда есть
    if peer_id < 2000000000:
        send_msg(peer_id, "ℹ️ Кикать можно только из беседы.")
        return True
    targets = [t for t in ban_targets(msg, parts[1] if len(parts) > 1 else "", fwd_messages) if outranks(user_id, t)]
    if not targets:
        send_msg(peer_id, "ℹ️ /кик — ответом на сообщение игрока или /кик id123456: убрать из беседы.")
        return True
    out = []
    for uid in targets:
        name = get_full_name(uid)
        try:
            with api_lock:
                vk.messages.removeChatUser(chat_id=peer_id - 2000000000, member_id=uid)
            out.append(f"👢 {name} удалён из беседы.")
        except Exception as e:
            print(f"⚠️ Не удалось кикнуть {uid} из {peer_id}: {e}")
            out.append(f"⚠️ Не получилось убрать {name}: нужны права администратора беседы или его уже нет в чате.")
    send_msg(peer_id, "\n".join(out))
    return True


def is_rune_forward(fwd):
    low = (fwd.get("text") or "").lower()
    return fwd.get("from_id") == ATRAXIS_ID and "реликвия активна" in low and "аспект:" in low


def handle_banned_message(msg, peer_id, user_id, text, fwd_messages):
    """Для заблокированного: True (и ответ «вы заблокированы»), если сообщение что-то просило у бота.
    Простая болтовня и пересылка рун проходят дальше как обычно."""
    game = [f for f in fwd_messages if f.get("from_id") in (ATRAXIS_ID, AURORA_ID)]
    only_runes = bool(game) and all(is_rune_forward(f) for f in game)
    asks = text.startswith("/") or (game and not only_runes)
    if not asks:
        return False
    mid = send_msg(peer_id, f"🚫 {get_name(user_id)}, вы заблокированы в системе бота: команды, таймеры и учёт ресурсов вам недоступны.")
    if BAN_TTL:
        schedule_delete(mid, BAN_TTL)
    return True


# ==========================================
# 🔇 МУТ (/мут, /размут, /муты)
# ==========================================
# В ВК нельзя «заглушить» участника беседы через API, поэтому мут сделан так: пока он действует, бот сразу
# удаляет каждое сообщение этого игрока (нужны права админа беседы) и не выполняет его команды.
MUTES_FILE = os.path.join(DATA_DIR, "mutes.json")
MUTE_MAX = 30 * 24 * 3600
mutes_lock = threading.Lock()
mutes = {}   # id игрока (строкой) -> {"until": когда кончится, "name": имя}
RE_MUTE_PART = re.compile(r"(\d+)\s*(дн\w*|день|д|час\w*|ч|h|мин\w*|м|m|сек\w*|с|s)\b", re.I)


def load_mutes():
    raw = _load_json(MUTES_FILE, {})
    with mutes_lock:
        mutes.clear()
        mutes.update({str(k): v for k, v in raw.get("users", {}).items()})


def save_mutes():
    _save_json(MUTES_FILE, {"users": mutes})


def parse_mute_duration(text):
    """'20 минут', '2 часа', '1ч 30м', '3 дня', '15' (минуты) -> секунды, иначе None."""
    total = 0
    for m in RE_MUTE_PART.finditer(text):
        n, u = int(m.group(1)), m.group(2).lower()
        total += n * (86400 if u.startswith("д") else 3600 if u.startswith(("ч", "h")) else
                      1 if u.startswith(("с", "s")) else 60)
    if not total:
        m = re.search(r"(?<!\d)(\d{1,5})(?!\d)", text)
        if m:
            total = int(m.group(1)) * 60
    return min(total, MUTE_MAX) if total else None


def fmt_mute_left(sec):
    sec = int(max(1, sec))
    d, r = divmod(sec, 86400)
    h, r = divmod(r, 3600)
    mi = max(0, r // 60)
    def word(n, one, few, many):
        return one if n % 10 == 1 and n % 100 != 11 else few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many
    parts = []
    if d:
        parts.append(f"{d} {word(d, 'день', 'дня', 'дней')}")
    if h:
        parts.append(f"{h} {word(h, 'час', 'часа', 'часов')}")
    if mi and not d:
        parts.append(f"{mi} {word(mi, 'минуту', 'минуты', 'минут')}")
    return " ".join(parts) or "меньше минуты"


def is_muted(uid):
    if not isinstance(uid, int) or uid <= 0 or uid == ADMIN_ID:
        return False
    with mutes_lock:
        info = mutes.get(str(uid))
        if not info:
            return False
        if info["until"] <= time.time():
            mutes.pop(str(uid), None)
            save_mutes()
            return False
        return True


def handle_mute_command(msg, peer_id, user_id, text, fwd_messages):
    parts = text.strip().split(None, 1)
    head = parts[0].lower() if parts else ""
    if head not in ("/мут", "/размут", "/муты"):
        return False
    if not can(user_id, "мут"):
        return True  # без права молча
    args = parts[1] if len(parts) > 1 else ""
    if head == "/муты":
        with mutes_lock:
            rows = [(u, i) for u, i in mutes.items() if i["until"] > time.time()]
        if not rows:
            send_msg(peer_id, "✅ Сейчас никто не в муте.")
        else:
            lines = [f"🔇 В муте ({len(rows)}):"]
            lines += [f"• {i.get('name') or 'id' + u}: ещё {fmt_mute_left(i['until'] - time.time())}" for u, i in rows]
            send_msg(peer_id, "\n".join(lines))
        return True
    # id в тексте команды ищем отдельно от срока: берём только длинные числа (id) и ссылки/упоминания
    targets = ban_targets(msg, " ".join(re.findall(r"\[id\d+\|[^\]]*\]|vk\.com/id\d+|\bid\d{3,}\b|(?<![\w.])\d{7,12}(?![\w.])", args)), fwd_messages)
    targets = [t for t in targets if outranks(user_id, t)]
    if not targets:
        send_msg(peer_id, "ℹ️ /мут 20 минут или /мут 2 часа: ответом на сообщение игрока (или с его id).\n"
                          "/размут — снять мут, /муты — кто в муте. Сообщения игрока в муте бот удаляет (нужны права админа беседы).")
        return True
    if head == "/мут":
        # срок: всё, что осталось от аргументов после id/упоминаний
        rest = re.sub(r"\[id\d+\|[^\]]*\]|vk\.com/id\d+|\bid\d+\b|(?<![\w.])\d{7,12}(?![\w.])", " ", args)
        sec = parse_mute_duration(rest)
        if not sec:
            send_msg(peer_id, "⚠️ Не понял срок. Примеры: /мут 20 минут, /мут 2 часа, /мут 1д")
            return True
        out = []
        with mutes_lock:
            for uid in targets:
                name = get_full_name(uid)
                mutes[str(uid)] = {"until": time.time() + sec, "name": name}
                out.append(f"🔇 {name} в муте на {fmt_mute_left(sec)}. Его сообщения будут удаляться.")
            save_mutes()
        send_msg(peer_id, "\n".join(out))
    else:
        out = []
        with mutes_lock:
            for uid in targets:
                name = get_full_name(uid)
                was = mutes.pop(str(uid), None) is not None
                out.append(f"🔊 {name} размучен." if was else f"ℹ️ {name} и не был в муте.")
            save_mutes()
        send_msg(peer_id, "\n".join(out))
    return True


# ==========================================
# 📨 ОБРАБОТКА ОДНОГО СООБЩЕНИЯ
# ==========================================
def handle_message(msg):
    global last_reset_time

    text = msg.get("text", "").strip()
    user_id = msg.get("from_id")
    peer_id = msg.get("peer_id")

    if not user_id:
        return

    fwd_messages = list(msg.get("fwd_messages", []))
    if "reply_message" in msg:
        fwd_messages.append(dict(msg["reply_message"], _is_reply=True))   # помечаем: это ответ, а не пересылка

    clean_text = text.lower()

    # Мут: сообщения игрока в муте удаляем и не обрабатываем
    if is_muted(user_id):
        delete_msg(msg.get("id"))
        return

    # Жетон, выданный Авророй прямо в этом чате: отвечаем, а через TOKEN_TTL убираем всё (запрос, жетон, ответ)
    if TOKEN_STATS and peer_id in TOKEN_LIVE_PEERS and user_id in (AURORA_ID, ATRAXIS_ID):
        live = [{"from_id": user_id, "text": text, "date": msg.get("date")}]
        if handle_token_forward(msg, peer_id, user_id, live, live=True):
            return

    # «дел» ответом на сообщение (только админ): удалить его и саму команду
    if handle_delete_command(msg, peer_id, user_id, clean_text):
        return

    # /сосать (админ, ответом на сообщение игрока): бан с шуткой
    if handle_ban_trap(msg, peer_id, user_id, text, fwd_messages):
        return

    # Состав команды (для всех)
    if handle_staff_command(peer_id, clean_text):
        return

    # Роли и права, бэкап (админ)
    if handle_role_command(msg, peer_id, user_id, text, fwd_messages):
        return
    if handle_backup_command(msg, peer_id, user_id, text):
        return

    # Мут (по праву «мут»)
    if handle_mute_command(msg, peer_id, user_id, text, fwd_messages):
        return

    # Кик из беседы (админ)
    if handle_kick_command(msg, peer_id, user_id, text, fwd_messages):
        return

    # Блокировка игроков (админ): /бан, /разбан, /баны
    if handle_ban_command(msg, peer_id, user_id, text, fwd_messages):
        return
    # Заблокированному на любые просьбы к боту отвечаем отказом; пересылка рун проходит как обычно
    if is_banned(user_id) and handle_banned_message(msg, peer_id, user_id, text, fwd_messages):
        return

    # Терминал шифра от ИИ Авроры и вердикт игры приходят от Атраксиса (обычно в личке с ним)
    if user_id == ATRAXIS_ID and handle_cipher_message(msg, peer_id, text):
        return

    # ----------------------------------------------------
    # 1. ПОЛЬЗОВАТЕЛЬСКИЕ КОМАНДЫ В БЕСЕДАХ
    # ----------------------------------------------------
    if clean_text in ["/id", "/чат", "/chat"]:
        send_msg(peer_id, f"🆔 ID этого чата: {peer_id}")
        return

    if clean_text in [
        "/статус",
        "/прогресс",
        "/руны",
        "📊 статус рун",
        "статус рун",
    ]:
        with data_lock:
            status_msg = get_status_text(runes)
        send_msg(peer_id, status_msg)
        return

    if clean_text in ["/алтарь", "/altar"]:
        with data_lock:
            now_runes = dict(runes)
            last = dict(altar_last)
        parts = [contributors_text("🏛 Алтарь сейчас", now_runes)]
        if last.get("runes"):
            parts.append(contributors_text("🗂 Прошлый алтарь", last["runes"], last.get("time")))
        send_msg(peer_id, "\n\n".join(parts))
        return

    if clean_text in ["/пинг", "/ping"]:
        uptime_sec = int(time.time() - START_TIME)
        hours, remainder = divmod(uptime_sec, 3600)
        minutes, seconds = divmod(remainder, 60)
        uptime_str = f"{hours}ч {minutes}м {seconds}с"

        send_msg(
            peer_id,
            f"🏓 ПОНГ! Юзербот работает стабильно.\n⏱ Время онлайн: {uptime_str}",
        )
        return

    # Помощь, статистика, топ и таймеры работают только в рабочих чатах
    if peer_id in RUNES_PEER_IDS:
        if handle_help_command(peer_id, user_id, clean_text):
            return
        if handle_stats_command(peer_id, user_id, clean_text):
            return
        if handle_income_command(peer_id, user_id, clean_text):
            return
        if handle_top_command(peer_id, user_id, clean_text):
            return
        if handle_timer_commands(peer_id, user_id, clean_text, text):
            return
        if handle_cipher_command(peer_id, user_id, text):
            return
        if handle_tier_command(peer_id, user_id, text):
            return
        if handle_war_command(peer_id, user_id, clean_text):
            return
        if handle_price_command(peer_id, user_id, text):
            return
        if handle_reward_price_command(peer_id, user_id, text):
            return
        if handle_altar_log(msg, peer_id, user_id, fwd_messages):
            return
        if handle_reward_forward(msg, peer_id, user_id, fwd_messages):
            return
        if handle_cipher_forward(msg, peer_id, user_id, fwd_messages):
            return
        if handle_token_forward(msg, peer_id, user_id, fwd_messages):
            return

    # ----------------------------------------------------
    # 2. АДМИН-КОМАНДЫ (/код, /все, /add, /удалить, /очистить, /кто)
    # ----------------------------------------------------
    if clean_text.startswith(("/код", "/все", "/add", "/удалить", "/очистить", "/кто")):
        if not can(user_id, clean_text.split()[0].lstrip("/")):
            send_msg(peer_id, "⛔ У вас нет доступа к этой команде.")
            return

        if clean_text == "/кто":
            lines = [f"👤 Отправитель: {user_id}"]
            for i, fwd in enumerate(fwd_messages, 1):
                lines.append(f"📨 Пересланное {i}: from_id = {fwd.get('from_id')}")
            if len(lines) == 1:
                lines.append("Перешлите сообщение вместе с командой /кто, и я покажу, чьё оно.")
            send_msg(peer_id, "\n".join(lines))
            return

        if clean_text == "/код":
            lines = []
            with data_lock:
                for a in ASPECTS:
                    if a in runes:
                        val = runes[a]
                        code_val = val.get("code", "???") if isinstance(val, dict) else str(val)
                        t_val = val.get("time", 0) if isinstance(val, dict) else 0
                        t_str = time.strftime("%H:%M", time.localtime(t_val)) if t_val else "время не указано"
                        owner = rune_owner(val)
                        who = f", внёс {get_full_name(owner)}" if owner else ""
                        lines.append(f"• {a}: {code_val} (в {t_str}{who})")
                    else:
                        lines.append(f"• {a}: *нет*")
            msg_text = "💾 Все собранные коды (Админ):\n\n" + "\n".join(lines)
            send_msg(peer_id, msg_text)
            return

        if clean_text.startswith("/все"):
            broadcast_text = text[4:].strip()
            if broadcast_text:
                send_to_work_chats(f"📢 Общее сообщение:\n\n{broadcast_text}")
                send_msg(peer_id, "✅ Сообщение отправлено во все рабочие чаты.")
            else:
                send_msg(peer_id, "⚠️ Формат команды: /все <текст рассылки>")
            return

        if clean_text.startswith("/add"):
            parts = text.split()
            if len(parts) < 3:
                send_msg(
                    peer_id,
                    "⚠️ Формат команды: /add <аспект> <код>\n"
                    f"Аспекты: {', '.join(ASPECTS)}",
                )
                return

            aspect = parts[1].capitalize()
            code = parts[2]
            if aspect not in ASPECTS:
                send_msg(
                    peer_id,
                    f"⚠️ Неизвестный аспект «{parts[1]}».\n"
                    f"Доступные: {', '.join(ASPECTS)}",
                )
                return

            # Кому записать руну: если /add написан ответом на чужое сообщение, то автору этого сообщения,
            # иначе тому, кто написал /add. Если руну уже кто-то вносил, авторство остаётся у первого.
            reply_author = (msg.get("reply_message") or {}).get("from_id")
            credit_id = reply_author if isinstance(reply_author, int) and reply_author > 0 else user_id

            trigger_broadcast = False
            with data_lock:
                was_complete = len(runes) == len(ASPECTS)
                first_u, was_present = store_rune(aspect, code, time.time(), credit_id)
                save_data(runes)
                status_str = get_status_text(runes)

                if len(runes) == len(ASPECTS) and not was_complete:
                    trigger_broadcast = True

            response_msg = f"✅ Аспект «{aspect}» установлен вручную!\n\n{status_str}"
            if was_present and first_u != credit_id:
                response_msg += f"\n\nℹ️ Эту руну уже вносил(а) {get_full_name(first_u)}, авторство за ним(ней)."
            elif credit_id != user_id:
                response_msg += f"\n\n👤 Руна записана на {get_full_name(credit_id)}."
            send_msg(peer_id, response_msg)

            if trigger_broadcast:
                broadcast_notification()
            return

        if clean_text.startswith("/удалить"):
            parts = text.split()
            if len(parts) < 2:
                send_msg(
                    peer_id,
                    "⚠️ Формат команды: /удалить <аспект>\n"
                    f"Аспекты: {', '.join(ASPECTS)}",
                )
                return

            aspect = parts[1].capitalize()
            if aspect not in ASPECTS:
                send_msg(
                    peer_id,
                    f"⚠️ Неизвестный аспект «{parts[1]}».\n"
                    f"Доступные: {', '.join(ASPECTS)}",
                )
                return

            with data_lock:
                if aspect in runes:
                    del runes[aspect]
                    save_data(runes)
                    removed = True
                else:
                    removed = False
                status_str = get_status_text(runes)

            if removed:
                send_msg(peer_id, f"🗑 Аспект «{aspect}» удалён.\n\n{status_str}")
            else:
                send_msg(
                    peer_id,
                    f"ℹ️ Аспекта «{aspect}» и так нет в базе.\n\n{status_str}",
                )
            return

        if clean_text == "/очистить":
            with data_lock:
                runes.clear()
                last_reset_time = time.time()
                save_reset_time()
                save_data(runes)
            send_msg(peer_id, "🗑 База рун полностью очищена.")
            return

    # ----------------------------------------------------
    # 3. ОБРАБОТКА ТРИГГЕРА АВРОРЫ (ВЫДАЧА КОМБО ИГРОКУ)
    # ----------------------------------------------------
    current_time = time.time()
    trigger_status = check_aurora_trigger(fwd_messages, current_time, user_id)

    if trigger_status == "EXPIRED":
        send_msg(
            peer_id,
            "⚠️ Это сообщение от Авроры устарело!\n"
            "Оно получено до последнего сброса алтаря.",
        )
        return

    if trigger_status == "VALID":
        with data_lock:
            is_complete = len(runes) == len(ASPECTS)
            combo_str = " ".join(
                [
                    (runes[a]["code"] if isinstance(runes[a], dict) else str(runes[a]))
                    for a in ASPECTS
                    if a in runes
                ]
            )
            runes_len = len(runes)

        if is_complete:
            send_msg(
                peer_id,
                f"✅ Запрос принят! Вот все 5 руноблоков:\n\n{combo_str}",
            )
        else:
            send_msg(
                peer_id,
                f"⚠️ Собраны еще не все руны ({runes_len}/5). Ожидайте рассылки!",
            )
        return

    # ----------------------------------------------------
    # 4. ОБРАБОТКА ИВЕНТОВ, СБРОСА И СБОРА РУН
    # ----------------------------------------------------

    # --- А) ИВЕНТЫ И СБРОСЫ (Общий чат RESET_PEER_ID, ТОЛЬКО от Авроры) ---
    if peer_id == RESET_PEER_ID:
        if user_id != AURORA_ID:
            # Чужие сообщения игнорируем. Если пишет какое-то сообщество, оставляем след в логе
            if user_id < 0 and any(trigger in clean_text for trigger in RESET_TRIGGERS):
                print(
                    f"ℹ️ Триггер сброса найден, но отправитель не Аврора "
                    f"(from_id={user_id}) — игнорирую."
                )
            return

        # Сброс алтаря
        if any(trigger in clean_text for trigger in RESET_TRIGGERS):
            reset_time_str = time.strftime("%H:%M:%S", time.localtime())

            with data_lock:
                old_count = len(runes)
                snapshot_altar()
                runes.clear()
                last_reset_time = time.time()
                save_reset_time()
                save_data(runes)

            response = (
                f"🚨 Алтарь вскрыт! ({reset_time_str})\n\n"
                f"• База рун полностью очищена (удалено: {old_count})."
            )
            send_to_work_chats(response)
            return

        # Пробуждение колосса (@online)
        if (
            "пробудился" in clean_text
            and "колосс" in clean_text
            and "повержен" not in clean_text
            and "уничтожен" not in clean_text
            and "заверш" not in clean_text
        ):
            boss_match = re.search(r"Пробудился\s+([^.\n!]+)", text, re.IGNORECASE)
            coords_match = re.search(
                r"координаты:\s*([-\d]+:[-\d]+)", text, re.IGNORECASE
            )

            if boss_match and coords_match:
                boss_name = boss_match.group(1).strip()
                coords = coords_match.group(1).strip()

                colossus_msg = (
                    f"@online ☄️ ОБНАРУЖЕНА УГРОЗА!\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"👹 Существо: {boss_name}\n"
                    f"📍 Координаты: {coords}"
                )
                place = describe_place(coords)
                if place:
                    colossus_msg += f"\n{place}"
                send_to_work_chats(colossus_msg)

        # Разрыв пространства (@all): «Обнаружен новый разрыв пространства в секторе -9:-3…»
        elif (
            "разрыв пространства" in clean_text
            and "обнаружен" in clean_text
            and "заверш" not in clean_text
            and "закрыт" not in clean_text
            and "остановлен" not in clean_text
        ):
            rift_match = re.search(r"секторе?\s*:?\s*(-?\d+\s*:\s*-?\d+)", text, re.IGNORECASE)
            if rift_match:
                coords = re.sub(r"\s+", "", rift_match.group(1))
                rift_msg = (
                    f"@all ❄️ РАЗРЫВ ПРОСТРАНСТВА!\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"👹 Твари Инея прорываются в обжитые сектора\n"
                    f"📍 Координаты: {coords}"
                )
                place = describe_place(coords)
                if place:
                    rift_msg += f"\n{place}"
                send_to_work_chats(rift_msg)

        # Босс на стене (@all)
        elif (
            (
                "колоссальная сущность" in clean_text
                or "цель операции:" in clean_text
            )
            and "уничтожена" not in clean_text
            and "повержен" not in clean_text
            and "заверш" not in clean_text
        ):
            event_msg = (
                f"@all 🛑 БОЛЬШОЙ БОСС НА СТЕНЕ!\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"👾 В группе пробудился мировой босс!\n"
                f"⚔️ Переходите к посту на стене и вступайте в бой."
            )
            send_to_work_chats(event_msg)

        # Аномальные возмущения (@all)
        elif (
            "аномальные возмущения" in clean_text
            and "заверш" not in clean_text
            and "изучены" not in clean_text
        ):
            event_msg = (
                f"@all 🧪 НОВОЕ СОБЫТИЕ НА СТЕНЕ!\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"🔬 На стене группы появилось аномальное событие.\n"
                f"🚀 Пора отправляться на исследование!"
            )
            send_to_work_chats(event_msg)

        # Турнир на Арене (@all)
        elif (
            (
                "турнир на арене" in clean_text
                or "распорядителю арены" in clean_text
            )
            and "окончен" not in clean_text
            and "завершен" not in clean_text
        ):
            event_msg = (
                f"@all 🏟 ТУРНИР НА АРЕНЕ!\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"⚔️ Через 30 минут начинается турнир на арене Хром-Гарна!"
            )
            send_to_work_chats(event_msg)

    # --- Б) СБОРЫ И ТАЙМЕРЫ (Рабочие чаты, ТОЛЬКО пересланное от Атраксиса) ---
    if peer_id in RUNES_PEER_IDS:
        if process_game_forwards(msg, peer_id, user_id, fwd_messages):
            return

        # --- В) СБОР РУН ---
        stale_rune = 0
        for fwd in fwd_messages:
            # Принимаем только сообщения, пересланные от сообщества Атраксис
            if fwd.get("from_id") != ATRAXIS_ID:
                continue

            fwd_date = fwd.get("date", int(current_time))

            fwd_text = fwd.get("text", "")
            fwd_text_lower = fwd_text.lower()

            # Руна, найденная до последнего сброса алтаря, устарела (возраст сообщения не важен)
            if fwd_date <= last_reset_time:
                if "реликвия активна" in fwd_text_lower and "аспект:" in fwd_text_lower:
                    stale_rune = fwd_date
                continue

            if True:
                if (
                    "реликвия активна" in fwd_text_lower
                    and "аспект:" in fwd_text_lower
                ):
                    match = re.search(
                        r"Аспект:\s*([А-Яа-яЁё]+)", fwd_text, re.IGNORECASE
                    )
                    if not match:
                        continue

                    aspect = match.group(1).capitalize()
                    code = None

                    code_match = re.search(r"\((.*?)\)", fwd_text)
                    if code_match:
                        code = code_match.group(1).strip()
                    else:
                        lines = [
                            line.strip()
                            for line in fwd_text.splitlines()
                            if line.strip()
                        ]
                        for idx, line in enumerate(lines):
                            if "аспект:" in line.lower():
                                if idx + 1 < len(lines):
                                    code = lines[idx + 1]
                                break

                    if aspect in ASPECTS and code:
                        trigger_broadcast = False
                        with data_lock:
                            cur = runes.get(aspect)
                            cur_t = cur.get("time", 0) if isinstance(cur, dict) else 0
                            if cur and fwd_date < cur_t:
                                # Уже записана более свежая руна этого аспекта: старую не подставляем
                                send_msg(
                                    peer_id,
                                    f"ℹ️ Аспект «{aspect}» уже есть в базе, а эта руна старее "
                                    f"(получена {fmt_dt_msk(fwd_date)}). Не перезаписано.",
                                )
                                break
                        with data_lock:
                            was_complete = len(runes) == len(ASPECTS)
                            first_u, was_present = store_rune(aspect, code, fwd_date, user_id)
                            save_data(runes)
                            status_str = get_status_text(runes)

                            if len(runes) == len(ASPECTS) and not was_complete:
                                trigger_broadcast = True

                        response_msg = f"✅ Аспект «{aspect}» сохранен!\n\n{status_str}"
                        if was_present and first_u != user_id:
                            response_msg += f"\n\nℹ️ Эту руну уже вносил(а) {get_full_name(first_u)}, авторство за ним(ней)."
                        send_msg(peer_id, response_msg)
                        delete_msg(msg.get("id"))

                        if trigger_broadcast:
                            broadcast_notification()
                        break
        else:
            if stale_rune:
                send_msg(
                    peer_id,
                    "⚠️ Руна устарела: она получена до последнего сброса алтаря.\n"
                    f"🕒 Получена: {fmt_dt_msk(stale_rune)}\n"
                    f"♻️ Сброс алтаря: {fmt_dt_msk(last_reset_time)} (МСК)",
                )


# ==========================================
# 🚀 ИНИЦИАЛИЗАЦИЯ И ОСНОВНОЙ ЦИКЛ
# ==========================================
vk_session = vk_api.VkApi(token=TOKEN)
vk = vk_session.get_api()

with data_lock:
    runes = load_data()
load_stats()
load_timers()
load_cipher_words()
load_tiers()
load_altar()
load_reward_prices()
load_prices()
load_tokens()
load_reset_time()
if False:
    try:
        restore_backup(BACKUP_PEER_ID or _load_json(BACKUP_FILE, {}).get("peer"))
    except Exception:
        print("⚠️ Не удалось восстановить бэкап:")
        traceback.print_exc()
load_bans()
load_mutes()
load_roles()


def main():
    print(
        f"🤖 Юзербот запущен. Admin ID: {ADMIN_ID} | "
        f"Aurora ID: {AURORA_ID} | Atraxis ID: {ATRAXIS_ID}"
    )
    threading.Thread(target=scheduler_loop, daemon=True).start()

    while True:
        try:
            longpoll = VkLongPoll(vk_session)

            for event in longpoll.listen():
                if event.type != VkEventType.MESSAGE_NEW or event.from_me:
                    continue

                # Ошибка в одном сообщении не должна перезапускать весь longpoll
                try:
                    with api_lock:
                        msg_data = vk.messages.getById(message_ids=event.message_id)
                    if not msg_data.get("items"):
                        continue
                    handle_message(msg_data["items"][0])
                except Exception:
                    print(f"⚠️ Ошибка обработки сообщения {event.message_id}:")
                    traceback.print_exc()

        except Exception as e:
            print(f"⚠️ Ошибка VK / LongPoll: {e}")
            time.sleep(5)


if __name__ == "__main__":
    main()
