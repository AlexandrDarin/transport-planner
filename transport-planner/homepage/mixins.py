"""Общие примеси для классовых представлений приложения."""


class DataMixin:
    """Унифицирует заголовки страниц, размер страницы и контекст."""

    title_page = None
    paginate_by = 10
    extra_context = None

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(context)

    def get_mixin_context(self, context, **kwargs):
        if self.title_page:
            context.setdefault("page_title", self.title_page)
        context.update(kwargs)
        return context
