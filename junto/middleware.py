from django.utils.cache import add_never_cache_headers


def workspace_no_store(get_response):
    def middleware(request):
        response = get_response(request)
        if request.path_info.startswith("/app/"):
            add_never_cache_headers(response)
        return response

    return middleware
