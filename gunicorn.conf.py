# Gunicorn 配置文件

# 监听地址和端口
bind = "0.0.0.0:5000"

# Worker 数量（一般为 CPU 核数 × 2 + 1，小工具 2-4 个就够了）
workers = 3

# 请求超时（微信抓取可能比较慢，设长一些）
timeout = 120

# 最大请求体大小（和 Flask 配置保持一致）
limit_request_line = 0
limit_request_field_size = 0

# 日志
accesslog = "-"
errorlog = "-"
loglevel = "info"

# 进程名
proc_name = "proofreading-tool"
