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
