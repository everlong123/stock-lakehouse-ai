# Tệp __init__.py đánh dấu thư mục services là một gói Python.
# Gói chỉ cung cấp không gian tên; các dịch vụ được nhập trực tiếp từ mô-đun tương ứng.
# Cách tổ chức này tránh nạp toàn bộ ứng dụng ngay khi nhập gói services.
"""Application services.

The services are imported from their own modules (``app.services.auto_refresh``,
``app.services.dashboard_service``, ...) rather than re-exported here, so this
package stays a namespace instead of an import hub that pulls the whole
application in at import time.
"""
# Gói dịch vụ điều phối các thao tác nghiệp vụ mà API và tác vụ nền sử dụng.
