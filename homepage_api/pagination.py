from rest_framework.pagination import PageNumberPagination


class HomepageSectionPagination(PageNumberPagination):
    """Bosh sahifaning alohida bo'lim endpoint'lari uchun sahifalash."""

    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 50
