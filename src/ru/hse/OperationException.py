class OperationException(Exception):
    def __init__(self, resp):
        self.response = resp

    def __str__(self):
        return str(self.response)
