# BiteMePlz API (Django, WSGI). Threads suit Django's sync views + Postgres.
bind = "127.0.0.1:8101"
workers = 8            # processes (Python uses ~1 core per process)
threads = 6            # per process -> 48 requests at once (and at most 48 DB connections)
worker_class = "gthread"
backlog = 2048
timeout = 30           # kill a stuck request after 30 s
graceful_timeout = 20
keepalive = 5
max_requests = 20000   # recycle workers now and then (guards against slow memory growth)
max_requests_jitter = 2000
forwarded_allow_ips = "127.0.0.1"
accesslog = None
errorlog = "-"
loglevel = "warning"
