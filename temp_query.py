from _DASHBOARD.models import Page
try:
    p = Page.objects.get(id=1333)
    print("Title:", p.title)
    print("Content:")
    print(p.content)
except Page.DoesNotExist:
    print("Page 1333 does not exist.")