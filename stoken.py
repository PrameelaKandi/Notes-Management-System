from itsdangerous import URLSafeTimedSerializer
secret_key='code#234'

def endata(data):
    serializer=URLSafeTimedSerializer(secret_key)
    return serializer.dumps(data)

def dndata(data):
    serializer=URLSafeTimedSerializer(secret_key)
    return serializer.loads(data)