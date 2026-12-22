import redis


class RedisService:
    VISITS_KEY = "visits"

    def __init__(self):
        self.connect = redis.Redis(
            host="localhost",
            port=6379,
            db=0,
            decode_responses=True,
            protocol=2,  # Redis 5 для Windows не поддерживает RESP3
            socket_connect_timeout=1,
            socket_timeout=1,
        )

    def is_available(self) -> bool:
        try:
            return self.connect.ping()
        except redis.RedisError:
            return False

    def get_redis_key(self, key):
        return self.connect.get(key)

    def set_redis_key(self, key, value):
        self.connect.set(key, value)

    def del_redis_key(self, key):
        self.connect.delete(key)

    def add_visit(self):
        try:
            self.connect.incr(self.VISITS_KEY)
        except redis.RedisError:
            pass

    def get_visits(self):
        try:
            return int(self.get_redis_key(self.VISITS_KEY) or 0)
        except redis.RedisError:
            return None
