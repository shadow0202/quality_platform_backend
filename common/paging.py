class Paging:
    # page_num为每页显示的数量，max_page_num为每页显示的总页码数
    def __init__(self, request):
        # 请求的页码
        try:
            # 获取url中的page值，并将默认值设置为1
            page = int(request.GET.get('page', 1))
            if page < 1:
                page = 1
        except Exception:
            page = 1

        # 每个页码的数据量
        try:
            # 获取url中的page值，并将默认值设置为1
            page_num = int(request.GET.get('page_num', 50))
            if page_num < 0:
                page_num = 50
        except Exception:
            page_num = 50

        # 起始
        self.start = (page - 1) * page_num
        # 终止
        self.end = page * page_num


class Scroll:
    def __init__(self, request):
        # 请求的页码
        try:
            # 获取url中的page值，并将默认值设置为1
            scroll_num = int(request.GET.get('scroll_num', 1))
            if scroll_num < 1:
                scroll_num = 1
        except Exception:
            scroll_num = 1


        # 起始
        self.start = (scroll_num - 1) * 100
        # 终止
        self.end = scroll_num * 100
