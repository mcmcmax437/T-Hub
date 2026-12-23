"""Привязка проектов на компьютере к аккаунтам Telegram.

В настройках (config.json):
  account_id        — id аккаунта, в который вошли последним; "" — вход не выполнен; нет ключа — ещё не входили
                      в версии с привязкой (тогда список проектов показывается как раньше);
  project_accounts  — {id проекта: id аккаунта}; "?" — проект отправлен в Telegram, но в аккаунте, под которым
                      его проверяли, его нет (значит, он из другого аккаунта).

config.known_projects() отдаёт только проекты текущего аккаунта. Папки на диске и данные в Telegram
привязка не меняет.
"""

from . import config

UNKNOWN = "?"


def sign_in(remote) -> dict:
    """Вход подтверждён: запомнить аккаунт и определить владельца проектов, у которых он ещё не записан.

    Возвращает remote.me(). Нужна сеть: при ошибке в настройках ничего не меняется.
    """
    me = remote.me()
    acc = str(me["id"])
    cfg = config.load_config()
    owners = cfg.get("project_accounts", {})
    unclear = {}
    for path in cfg.get("projects", []):
        p = config.project_config(path)
        if p and owners.get(p.get("project_id"), UNKNOWN) == UNKNOWN:
            unclear[p.get("project_id")] = p
    found = {}
    if unclear:
        mine = set()
        if any(p.get("head_msg") for p in unclear.values()):
            from .sync import list_projects
            mine = {x["id"] for x in list_projects(remote)}
        for pid, p in unclear.items():
            # не отправленный проект ни к чему в Telegram не привязан — он этого аккаунта
            found[pid] = acc if pid in mine or not p.get("head_msg") else UNKNOWN
    config.set_account(acc, found)
    hidden = sum(1 for pid, a in found.items() if a == UNKNOWN and pid not in owners)
    if hidden:
        config.update_config({"hidden_notice": hidden})
    return me


def sign_out() -> None:
    """Вход не выполнен: ни один проект не показывается, пока не войдут."""
    config.update_config({"account_id": ""})


def is_foreign(path) -> bool:
    """Проект точно принадлежит другому аккаунту."""
    cfg = config.load_config()
    p = config.project_config(path) or {}
    owner = cfg.get("project_accounts", {}).get(p.get("project_id"))
    return bool(cfg.get("account_id")) and owner not in (None, UNKNOWN, cfg["account_id"])
