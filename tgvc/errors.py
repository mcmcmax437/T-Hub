class TGVCError(Exception):
    """Ошибка, которую нужно показать пользователю без трассировки."""


class NotLoggedIn(TGVCError):
    pass


class RemoteConflict(TGVCError):
    """Состояние проекта в Telegram изменилось с момента последнего чтения."""


class MissingObject(TGVCError):
    pass


class DirtyWorktree(TGVCError):
    """Чтобы слить новые версии, в папке не должно быть несохранённых изменений."""


class ProjectMissing(TGVCError):
    """Папки проекта (или её .tgvc/config.json) больше нет: удалили или переместили."""


class SessionLost(NotLoggedIn):
    """Telegram ответил, что вход на этом компьютере больше не действует (причина — в __cause__ и журнале)."""

    def __init__(self, dead_key: bool = False):
        super().__init__("Сессия Telegram не активна. Выполните: tgvc login")
        self.dead_key = dead_key   # ключ непригоден и для нового входа


def is_session_lost(e: BaseException) -> bool:
    return isinstance(e, SessionLost) or type(e).__name__ in (
        "AuthKeyUnregisteredError", "AuthKeyInvalidError", "AuthKeyDuplicatedError", "AuthKeyNotFound",
        "SessionRevokedError", "SessionExpiredError", "UserDeactivatedError", "UserDeactivatedBanError")
