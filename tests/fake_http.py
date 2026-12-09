class FakeHTTPClient:
    def __init__(self, response):
        self.response = response
        self.requested = []
        self.sent = []
        self.tokens = []
        self.params = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, url, params=None):
        self.requested.append(url)
        self.params.append(params)
        return self.response

    def post(self, url, payload):
        self.requested.append(url)
        self.sent.append(payload)
        return self.response

    def put(self, url, payload):
        self.requested.append(url)
        self.sent.append(payload)
        return self.response

    def patch(self, url, payload):
        self.requested.append(url)
        self.sent.append(payload)
        return self.response

    def delete(self, url):
        self.requested.append(url)
        return self.response