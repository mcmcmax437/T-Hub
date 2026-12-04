class TGVCError(Exception):
    """Ошибка, которую нужно показать пользователю без трассировки."""


class NotLoggedIn(TGVCError):
    pass


class RemoteConflict(TGVCError):
    """Состояние проекта в Telegram изменилось с момента последнего чтения."""


class MissingObject(TGVCError):
    pass
